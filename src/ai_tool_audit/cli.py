"""Command entry point: ai-tool-audit scan | baseline | files | rules | mcp"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from . import baseline as bl
from .discover import DISCOVERERS, discover_all
from .discover.common import SHELL_FILES
from .engine import load_incidents, load_rules, run_all
from .i18n import available, parse_lang, render, resolve_lang, ui
from .model import SEVERITIES, Context
from .redact import display_path
from .report import itext, rtext, sev, status_label, terminal, to_json
from .report.document import markdown as to_md
from .report.ledger import html as to_html

# --fail-on values from before the English ids; still accepted, not advertised.
_FAIL_ON_ALIASES = {"높음": "high", "중간": "medium", "낮음": "low"}


def _lang(a, ctx: Context | None = None) -> str:
    """The language of this run: --lang > AI_TOOL_AUDIT_LANG > system language (if a pack exists) > English."""
    ctx = ctx or Context.current()
    return resolve_lang(getattr(a, "lang", "auto"), ctx.env, ctx.home, ctx.os)


def _lang_arg(value: str) -> str:
    try:
        return parse_lang(value)
    except ValueError as e:
        raise argparse.ArgumentTypeError(str(e)) from None


def cmd_scan(a) -> int:
    ctx = Context.current(repos=a.repo, enterprise=a.enterprise)
    ctx.baseline_path = Path(a.baseline).expanduser() if a.baseline else None
    discover_all(ctx)
    rules = load_rules()
    findings = run_all(ctx, rules)
    rmap, incs = {r["id"]: r for r in rules}, load_incidents()
    lang = _lang(a, ctx)
    if a.md:
        Path(a.md).write_text(to_md(ctx, findings, rmap, incs, lang=lang), encoding="utf-8")
    if a.html:      # an explicit --lang pins the language the HTML report opens in
        Path(a.html).write_text(to_html(ctx, findings, rmap, incs, lang=lang, pin=a.lang != "auto"), encoding="utf-8")
    if a.json:
        out = to_json(ctx, findings)
        if a.json == "-":
            print(out)
        else:
            Path(a.json).write_text(out + "\n", encoding="utf-8")
    if a.json != "-":
        print(terminal(ctx, findings, rmap, incs, lang=lang))
    if a.fail_on:
        limit = SEVERITIES.index(a.fail_on)
        if any(f.status == "confirmed" and SEVERITIES.index(f.severity) <= limit for f in findings):
            return 1
    return 0


def cmd_baseline(a) -> int:
    ctx = Context.current(repos=a.repo)
    ctx.baseline_path = Path(a.file).expanduser() if a.file else None
    discover_all(ctx)
    lang = _lang(a, ctx)
    t = ui(lang, "cli")
    if a.action == "save":
        p = bl.save(ctx, ctx.baseline_path)
        print(t["bl_saved"].format(n=len(bl.snapshot(ctx)), p=display_path(p, ctx.home)))
        return 0
    base = bl.load(ctx, ctx.baseline_path)
    if not base:
        print(t["bl_none"])
        return 2
    d = bl.diff(ctx, base)
    print(t["bl_cmp"].format(t=base.get("saved_at", "?")))
    for kind in ("added", "changed", "removed"):
        for s in d[kind]:
            extra = f"  ← {t['before']}: {s['before']}" if kind == "changed" else ""
            print(f"  [{t[kind]}] {s['name']} ({s['file']}): {render(s['how'], lang)}{extra}")
    if not any(d.values()):
        print(t["bl_same"])
    return 1 if (d["added"] or d["changed"]) else 0


def cmd_files(a) -> int:
    """읽을 파일 목록만 보여 준다(아무 파일도 열지 않는다)."""
    ctx = Context.current(repos=a.repo, enterprise=a.enterprise)
    t = ui(_lang(a, ctx), "cli")
    h = lambda p: display_path(p, ctx.home)
    print(t["files_h"])
    for d in DISCOVERERS:
        for item in d.candidate_files(ctx):
            path = next(x for x in item if isinstance(x, Path))
            tool = getattr(d, "TOOL", None) or item[0]
            layer = item[2] if not hasattr(d, "TOOL") else item[1]
            print(f"  [{tool}/{layer}] {h(path)}")
    for n in SHELL_FILES:
        print(f"  [{t['shell']}] ~/{n}")
    print(t["files_1"])
    print(t["files_2"])
    return 0


def cmd_rules(a) -> int:
    lang = _lang(a)
    t = ui(lang, "cli")
    rules = load_rules()
    incidents = load_incidents()
    if a.id:
        r = next((r for r in rules if r["id"] == a.id.upper()), None)
        if not r:
            print(t["no_rule"].format(id=a.id), file=sys.stderr)
            return 2
        print(f"{r['id']} [{sev(r['severity'], lang)}·{status_label(r['status'], lang)}] {rtext(r, 'title', lang)}")
        print(f"{t['why']}: {rtext(r, 'why', lang)}")
        print(f"{t['fix']}: {rtext(r, 'fix', lang)}")
        for i in r.get("incidents", []):
            inc = incidents[i]
            print(f"{t['inc']}: {inc['date']} {itext(inc, 'title', lang)} — {itext(inc, 'summary', lang)} {inc['url']}")
        for u in r.get("refs", []):
            print(f"{t['doc']}: {u}")
        return 0
    for r in rules:
        flag = t["ent"] if r.get("enterprise") else ""
        st = "" if r["status"] == "confirmed" else t["rev"]
        print(f"{r['id']:13} {sev(r['severity'], lang):6} {rtext(r, 'title', lang)}{flag}{st}")
    print("\n" + t["n_rules"].format(n=len(rules)))
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="ai-tool-audit",
                                description="Read-only audit of AI coding tool settings on a developer machine.")
    p.add_argument("--version", action="version", version=f"ai-tool-audit {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp):
        sp.add_argument("--repo", action="append", default=[], metavar="PATH",
                        help="repository folder to include (repeatable)")
        sp.add_argument("--enterprise", action="store_true", help="also check managed-policy rules")

    def lang_opt(sp):
        sp.add_argument("--lang", type=_lang_arg, default="auto", metavar="LANG",
                        help=f"output language: auto, {', '.join(available())} "
                             "(auto: AI_TOOL_AUDIT_LANG, then the system language, then English)")

    s = sub.add_parser("scan", help="audit this machine")
    common(s)
    lang_opt(s)
    s.add_argument("--json", metavar="FILE", help="write the result as JSON ('-' for stdout)")
    s.add_argument("--md", metavar="FILE", help="write a Markdown report")
    s.add_argument("--html", metavar="FILE",
                   help="write an HTML report (all languages in one file; opens in --lang if given, else the browser's language)")
    s.add_argument("--fail-on", type=lambda v: _FAIL_ON_ALIASES.get(v, v), choices=SEVERITIES[:3],
                   help="exit with code 1 if a confirmed finding is at or above this severity")
    s.add_argument("--baseline", metavar="FILE", help="MCP baseline file (default ~/.ai-tool-audit/baseline.json)")
    s.set_defaults(fn=cmd_scan)

    b = sub.add_parser("baseline", help="save or diff the MCP server baseline")
    b.add_argument("action", choices=["save", "diff"])
    b.add_argument("--file", metavar="FILE", help="baseline file (default ~/.ai-tool-audit/baseline.json)")
    b.add_argument("--repo", action="append", default=[], metavar="PATH", help="repository folder to include (repeatable)")
    lang_opt(b)
    b.set_defaults(fn=cmd_baseline)

    f = sub.add_parser("files", help="list the files a scan would read")
    common(f)
    lang_opt(f)
    f.set_defaults(fn=cmd_files)

    r = sub.add_parser("rules", help="list or explain rules")
    r.add_argument("id", nargs="?", help="rule ID (e.g. CC-PERM-001)")
    lang_opt(r)
    r.set_defaults(fn=cmd_rules)

    m = sub.add_parser("mcp", help="run as an MCP server over stdio")
    m.set_defaults(fn=lambda a: __import__("ai_tool_audit.mcp_server", fromlist=["serve"]).serve())

    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
