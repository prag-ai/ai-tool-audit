"""Compile the hand-edited YAML into what the package ships, and generate the rule list docs.

  rules/*.yaml, data/incidents.yaml  →  src/ai_tool_audit/data/rules.json, incidents.json   (English source text)
  locales/<code>.yaml                →  src/ai_tool_audit/data/locales/<code>.json          (language packs)
  both                               →  docs/rules.md (English), docs/rules.<code>.md

The package itself uses only the standard library, so YAML is converted to JSON at development time.
  uv run python scripts/build_rules.py          # build
  uv run python scripts/build_rules.py --check  # verify the generated files are up to date (used by the tests)

A language pack may translate any subset of the English source; what it leaves out falls back to English.
Keys that do not exist in the source always fail the build. Packs listed in COMPLETE (ko) must translate everything:
every UI string, every rule, every incident and every check message template found in the code.
"""
import ast
import json
import re
import string
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src/ai_tool_audit"
OUT = SRC / "data"
DOCS = ROOT / "docs"
LOCALES = ROOT / "locales"

REQUIRED = ["id", "tool", "title", "severity", "detect", "why", "fix"]
SEVERITIES = {"high", "medium", "low", "info"}
STATUSES = {"confirmed", "review"}
RULE_FIELDS = ("title", "why", "fix")
INCIDENT_FIELDS = ("title", "summary")
PACK_KEYS = {"code", "name", "ui", "rules", "incidents", "messages"}
COMPLETE = {"ko"}                      # packs that must cover the whole English source
CODE_RE = re.compile(r"[a-z]{2,3}(-[A-Za-z0-9]{2,8})*")

sys.path.insert(0, str(ROOT / "src"))
from ai_tool_audit.i18n import UI_EN  # noqa: E402  (English UI strings; standard library only)


class BuildError(Exception):
    pass


# ── English source ────────────────────────────────
def load_source() -> tuple[list[dict], list[dict]]:
    incidents = yaml.safe_load((ROOT / "data/incidents.yaml").read_text(encoding="utf-8"))["incidents"]
    inc_ids = {i["id"] for i in incidents}
    rules, ids = [], set()
    for f in sorted((ROOT / "rules").glob("*.yaml")):
        for r in yaml.safe_load(f.read_text(encoding="utf-8"))["rules"]:
            missing = [k for k in REQUIRED if k not in r]
            assert not missing, f"{f.name} {r.get('id')}: missing fields {missing}"
            assert re.fullmatch(r"[A-Z]+-[A-Z]+-\d{3}", r["id"]), r["id"]
            assert r["id"] not in ids, f"duplicate ID {r['id']}"
            assert r["severity"] in SEVERITIES, f"{r['id']}: severity must be one of {sorted(SEVERITIES)}"
            for i in r.get("incidents", []):
                assert i in inc_ids, f"{r['id']}: unknown incident {i}"
            if r["detect"]["type"] == "shell_regex":
                re.compile(r["detect"]["regex"])
            r.setdefault("status", "confirmed")
            assert r["status"] in STATUSES, f"{r['id']}: status must be one of {sorted(STATUSES)}"
            r["source"] = f.name
            ids.add(r["id"])
            rules.append(r)
    return rules, incidents


def message_templates(src: Path = SRC) -> dict[str, str]:
    """Every English template passed to L() in the code → where it is (for error messages)."""
    found: dict[str, str] = {}
    for path in sorted(src.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            fn = node.func
            if not ((isinstance(fn, ast.Name) and fn.id == "L") or (isinstance(fn, ast.Attribute) and fn.attr == "L")):
                continue
            where = f"{path.relative_to(ROOT) if path.is_relative_to(ROOT) else path}:{node.lineno}"
            arg = node.args[0] if node.args else None
            if len(node.args) != 1 or not (isinstance(arg, ast.Constant) and isinstance(arg.value, str)):
                raise BuildError(f"{where}: L() takes one literal English template (no f-string, no variable) plus named parameters")
            found.setdefault(arg.value, where)
    return found


def placeholders(text: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(text) if name is not None}


def source_tables(rules: list[dict], incidents: list[dict], templates: dict[str, str]) -> dict:
    """The English source as {section: {key: text}} tables, in the shape a pack translates."""
    return {
        "ui": {sec: dict(table) for sec, table in UI_EN.items()},
        "rules": {r["id"]: {k: r[k] for k in RULE_FIELDS} for r in rules},
        "incidents": {i["id"]: {k: i[k] for k in INCIDENT_FIELDS} for i in incidents},
        "messages": {t: t for t in templates},
    }


# ── Language packs ────────────────────────────────
def check_pack(pack, stem: str, src: dict, complete: bool) -> list[str]:
    """Problems in one pack. Unknown keys are always errors; missing keys only if `complete`."""
    if not isinstance(pack, dict):
        return ["the file must be a mapping with code, name, ui, rules, incidents, messages"]
    errs = []
    if pack.get("code") != stem:
        errs.append(f"code must be {stem!r} (the file name), got {pack.get('code')!r}")
    if not CODE_RE.fullmatch(stem) or stem == "en":
        errs.append(f"{stem!r} is not a usable language code (en is the source language and has no pack)")
    if not isinstance(pack.get("name"), str) or not pack["name"].strip():
        errs.append("name is required: the language's own name, e.g. 한국어")
    errs += [f"unknown top-level key {k!r}" for k in pack if k not in PACK_KEYS]

    def text(where: str, value, source: str | None) -> None:
        if not isinstance(value, str) or not value:
            errs.append(f"{where}: must be non-empty text")
        elif source is not None:
            try:
                got = placeholders(value)
            except ValueError as e:
                errs.append(f"{where}: bad placeholder syntax ({e})")
                return
            if got != placeholders(source):
                errs.append(f"{where}: placeholders {sorted(got)} differ from the English {sorted(placeholders(source))}")

    def two_level(section: str, kind: str, with_placeholders: bool) -> None:
        part = pack.get(section) or {}
        if not isinstance(part, dict):
            errs.append(f"{section}: must be a mapping")
            return
        for key, fields in part.items():
            if key not in src[section]:
                errs.append(f"{section}.{key}: no such {kind} in the English source")
                continue
            if not isinstance(fields, dict):
                errs.append(f"{section}.{key}: must be a mapping")
                continue
            for f, v in fields.items():
                if f not in src[section][key]:
                    errs.append(f"{section}.{key}.{f}: no such key in the English source")
                else:
                    text(f"{section}.{key}.{f}", v, src[section][key][f] if with_placeholders else None)
        if complete:
            for key, fields in src[section].items():
                have = part.get(key) if isinstance(part.get(key), dict) else {}
                errs.extend(f"{section}.{key}.{f}: missing" for f in fields if f not in have)

    two_level("ui", "UI section", True)
    two_level("rules", "rule", False)
    two_level("incidents", "incident", False)

    messages = pack.get("messages") or {}
    if not isinstance(messages, dict):
        errs.append("messages: must be a mapping of English template → translation")
        messages = {}
    for tpl, tr in messages.items():
        if tpl not in src["messages"]:
            errs.append(f"messages: {tpl!r} is not a template in the code (was the English text changed or removed?)")
        else:
            text(f"messages[{tpl!r}]", tr, tpl)
    if complete:
        errs.extend(f"messages: missing translation for {t!r}" for t in src["messages"] if t not in messages)
    return errs


def compile_pack(pack: dict) -> dict:
    return {"code": pack["code"], "name": pack["name"], "ui": pack.get("ui") or {}, "rules": pack.get("rules") or {},
            "incidents": pack.get("incidents") or {}, "messages": pack.get("messages") or {}}


def load_packs(src: dict, locales: Path = LOCALES, complete: set[str] = COMPLETE) -> dict[str, dict]:
    packs, errors = {}, []
    files = sorted(locales.glob("*.yaml")) if locales.is_dir() else []
    for code in sorted(complete - {f.stem for f in files}):
        errors.append(f"locales/{code}.yaml: missing (this pack must exist and be complete)")
    for f in files:
        try:
            pack = yaml.safe_load(f.read_text(encoding="utf-8"))
        except yaml.YAMLError as e:
            errors.append(f"locales/{f.name}: not valid YAML ({e})")
            continue
        errs = check_pack(pack, f.stem, src, f.stem in complete)
        errors += [f"locales/{f.name}: {e}" for e in errs]
        if not errs:
            packs[f.stem] = compile_pack(pack)
    if errors:
        raise BuildError("\n".join(errors))
    return packs


# ── docs/rules*.md ────────────────────────────────
TOOL_TITLE = {"claude-code": "Claude Code", "codex": "OpenAI Codex CLI", "gemini": "Google Gemini CLI",
              "claude-desktop": "Claude Desktop", "vscode": "VS Code·Cursor", "cursor": "Cursor"}


def rules_doc(rules: list[dict], incidents: dict[str, dict], pack: dict | None = None) -> str:
    """docs/rules.md (pack=None, English) or docs/rules.<code>.md. Generated: do not edit by hand."""
    pack = pack or {}

    def ui(section: str) -> dict:
        return UI_EN[section] | (pack.get("ui", {}).get(section) or {})

    def tr(section: str, item: dict, field: str) -> str:
        return (pack.get(section, {}).get(item["id"]) or {}).get(field) or item[field]

    d, sev = ui("docs"), ui("severity")
    L = [f"# {d['title']}", "", f"> {d['generated']}", "", d["intro"].format(n=len(rules)), ""]
    groups: dict[str, list[dict]] = {}
    for r in rules:
        groups.setdefault(r["tool"], []).append(r)
    for tool, rs in groups.items():
        title = d["common"] if tool == "common" else TOOL_TITLE.get(tool, tool)
        L += [f"## {title}", "", f"| ID | {d['severity']} | {d['rule']} | {d['incident']} |", "|---|---|---|---|"]
        for r in rs:
            flags = (f" · {d['review']}" if r["status"] != "confirmed" else "") + (f" · {d['enterprise']}" if r.get("enterprise") else "")
            incs = ", ".join(f"[{tr('incidents', incidents[i], 'title')}]({incidents[i]['url']})" for i in r.get("incidents", []))
            L.append(f"| `{r['id']}` | {sev[r['severity']]}{flags} | {tr('rules', r, 'title')} | {incs or '-'} |")
        L.append("")
    return "\n".join(L)


# ── Build ─────────────────────────────────────────
def build() -> dict[Path, str]:
    """Every generated file → its content."""
    rules, incidents = load_source()
    packs = load_packs(source_tables(rules, incidents, message_templates()))
    by_id = {i["id"]: i for i in incidents}
    dump = lambda o: json.dumps(o, ensure_ascii=False, indent=1) + "\n"
    files = {OUT / "rules.json": dump({"rules": rules}), OUT / "incidents.json": dump({"incidents": incidents}),
             DOCS / "rules.md": rules_doc(rules, by_id)}
    for code, pack in packs.items():
        files[OUT / "locales" / f"{code}.json"] = dump(pack)
        files[DOCS / f"rules.{code}.md"] = rules_doc(rules, by_id, pack)
    return files


def leftovers(files: dict[Path, str]) -> list[Path]:
    """Generated files of a pack that no longer exists."""
    old = list((OUT / "locales").glob("*.json")) + list(DOCS.glob("rules.*.md"))
    return sorted(p for p in old if p not in files)


def main(argv: list[str]) -> int:
    try:
        files = build()
    except (BuildError, AssertionError) as e:
        print(f"build failed:\n{e}", file=sys.stderr)
        return 1
    rel = lambda p: str(p.relative_to(ROOT))
    if "--check" in argv:
        stale = [rel(p) for p, t in files.items() if not p.exists() or p.read_text(encoding="utf-8") != t]
        extra = [rel(p) for p in leftovers(files)]
        if stale or extra:
            print(f"generated files are out of date: {stale + extra} → run scripts/build_rules.py", file=sys.stderr)
            return 1
        print("generated files are up to date")
        return 0
    for p, t in files.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t, encoding="utf-8")
    for p in leftovers(files):
        p.unlink()
    n = len(json.loads(files[OUT / "rules.json"])["rules"])
    packs = sorted(p.stem for p in files if p.parent == OUT / "locales")
    print(f"{n} rules, language packs: {', '.join(packs) or '(none)'} → {rel(OUT)}, {rel(DOCS)}/rules*.md")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
