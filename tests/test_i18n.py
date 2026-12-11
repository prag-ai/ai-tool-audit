"""Language handling: English is the source and the default, other languages are packs with per-key fallback."""
import importlib.util
import json
import re
from pathlib import Path

import pytest
import yaml

from ai_tool_audit import cli, i18n
from ai_tool_audit.engine import load_incidents, load_rules
from ai_tool_audit.i18n import L, cat, has_secret, join
from ai_tool_audit.model import Context
from ai_tool_audit.redact import mask, redact_args, redact_url
from ai_tool_audit.report import terminal, to_json
from ai_tool_audit.report.document import markdown
from ai_tool_audit.report.ledger import html
from conftest import FAKE, make_risky, scan

ROOT = Path(__file__).resolve().parent.parent
HANGUL = re.compile(r"[가-힣]")


def _build_module():
    spec = importlib.util.spec_from_file_location("build_rules", ROOT / "scripts/build_rules.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def build():
    mod = _build_module()
    rules, incidents = mod.load_source()
    return mod, mod.source_tables(rules, incidents, mod.message_templates())


@pytest.fixture
def scanned(tmp_path):
    ctx, findings = scan(*make_risky(tmp_path))
    return ctx, findings, {r["id"]: r for r in load_rules()}, load_incidents()


@pytest.fixture
def partial_pack(monkeypatch):
    """A made-up language that translates one string of each kind and nothing else."""
    pack = {"code": "xx", "name": "Xx-lang",
            "ui": {"terminal": {"tools": "XX-TOOLS"}, "severity": {"high": "XX-HIGH"}},
            "rules": {"CC-PERM-001": {"title": "XX-TITLE"}},
            "incidents": {"nx-s1ngularity-2025": {"title": "XX-INCIDENT"}},
            "messages": {"file exists": "XX-EXISTS", "{head}…(masked)": "{head}…(XX-HIDDEN)"}}
    monkeypatch.setitem(i18n._packs(), "xx", pack)
    return pack


@pytest.fixture
def cli_ctx(tmp_path, monkeypatch):
    """CLI commands run against the risky fixture, with an environment that selects no language."""
    home, repo = make_risky(tmp_path / "cli")
    monkeypatch.setattr(Context, "current", classmethod(lambda cls, repos=None, enterprise=False: Context(
        home=home, env={}, os="linux", repos=[repo], enterprise=enterprise, isolated=True)))
    return home, repo


# ── English is the default ────────────────────────
def test_english_is_default_when_nothing_selects_a_language(scanned, cli_ctx, capsys):
    assert i18n.resolve_lang("auto", {}, None, "linux") == "en"
    assert i18n.resolve_lang(None, {"LANG": "de_DE.UTF-8"}, None, "linux") == "en"       # no pack for the system language
    ctx, findings, rules, incs = scanned
    for out in (terminal(ctx, findings, rules, incs), markdown(ctx, findings, rules, incs)):
        assert not HANGUL.search(out)
    assert "<html lang='en' data-lang='en'>" in html(ctx, findings, rules, incs)
    assert cli.main(["rules", "CC-PERM-001"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("CC-PERM-001 [High·confirmed]") and "Why:" in out and not HANGUL.search(out)


def test_resolution_order():
    ko_system = {"LANG": "ko_KR.UTF-8"}
    assert i18n.resolve_lang("auto", ko_system) == "ko"                                  # system language
    assert i18n.resolve_lang("auto", ko_system | {"AI_TOOL_AUDIT_LANG": "en"}) == "en"   # env var beats the system language
    assert i18n.resolve_lang("ko", {"AI_TOOL_AUDIT_LANG": "en", "LANG": "en_US.UTF-8"}) == "ko"   # --lang beats both
    assert i18n.resolve_lang("en", ko_system) == "en"
    assert i18n.resolve_lang("ko-KR", {}) == "ko" and i18n.resolve_lang("KO", {}) == "ko"          # primary subtag
    assert i18n.resolve_lang("auto", ko_system | {"AI_TOOL_AUDIT_LANG": "zz"}) == "ko"   # an unknown env value is ignored


def test_unknown_lang_is_an_error(capsys):
    with pytest.raises(ValueError) as e:
        i18n.resolve_lang("zz", {})
    assert "zz" in str(e.value) and "en, ko" in str(e.value)
    for argv in (["rules", "--lang", "zz"], ["scan", "--lang", "zz"], ["files", "--lang", "zz"], ["baseline", "diff", "--lang", "zz"]):
        with pytest.raises(SystemExit) as ex:
            cli.main(argv)
        assert ex.value.code == 2
        err = capsys.readouterr().err
        assert "unknown language 'zz'" in err and "available: auto, en, ko" in err


# ── Korean pack ───────────────────────────────────
def test_korean_pack_is_complete(build):
    mod, src = build
    pack = yaml.safe_load((ROOT / "locales/ko.yaml").read_text(encoding="utf-8"))
    assert mod.check_pack(pack, "ko", src, complete=True) == []
    assert "ko" in mod.COMPLETE and i18n.available() == ["en", "ko"]
    shipped = json.loads((ROOT / "src/ai_tool_audit/data/locales/ko.json").read_text(encoding="utf-8"))
    assert shipped == mod.compile_pack(pack) and shipped["name"] == "한국어"
    # rule and incident text is really Korean, not a copy of the English (an incident title can be a bare product name)
    for r in load_rules():
        assert all(HANGUL.search(i18n.rule_text(r, f, "ko")) for f in ("title", "why", "fix")), r["id"]
    for inc in load_incidents().values():
        assert HANGUL.search(i18n.incident_text(inc, "summary", "ko")) and i18n.incident_text(inc, "title", "ko"), inc["id"]
    assert set(shipped["messages"]) == set(src["messages"]) and len(src["messages"]) > 50


def test_build_fails_when_korean_pack_misses_something(build):
    mod, src = build
    pack = yaml.safe_load((ROOT / "locales/ko.yaml").read_text(encoding="utf-8"))
    for section, key in (("messages", "file exists"), ("rules", "CC-PERM-001"), ("incidents", "nx-s1ngularity-2025")):
        broken = dict(pack) | {section: {k: v for k, v in pack[section].items() if k != key}}
        errs = mod.check_pack(broken, "ko", src, complete=True)
        assert errs and all("missing" in e for e in errs), (section, errs)
    broken = dict(pack) | {"ui": pack["ui"] | {"terminal": {k: v for k, v in pack["ui"]["terminal"].items() if k != "head"}}}
    assert mod.check_pack(broken, "ko", src, complete=True) == ["ui.terminal.head: missing"]
    # a pack file for ko must exist at all
    with pytest.raises(mod.BuildError):
        mod.load_packs(src, locales=ROOT / "no-such-folder")


def test_build_rejects_unknown_keys_and_bad_placeholders(build, partial_pack):
    mod, src = build
    assert mod.check_pack(partial_pack, "xx", src, complete=False) == []          # a partial pack is fine
    assert mod.check_pack(partial_pack, "xx", src, complete=True)                 # …unless it must be complete
    bad = {"code": "xx", "name": "Xx", "extra": 1,
           "ui": {"terminal": {"nope": "x", "mcp": "no placeholder"}, "nosuch": {"a": "b"}},
           "rules": {"ZZ-NOPE-001": {"title": "x"}, "CC-PERM-001": {"summary": "x"}},
           "incidents": {"no-such-incident": {"title": "x"}},
           "messages": {"no such template": "x", "{key} is set": "{clef} is set"}}
    errs = "\n".join(mod.check_pack(bad, "xx", src, complete=False))
    for needle in ("'extra'", "ui.terminal.nope", "ui.terminal.mcp: placeholders", "ui.nosuch", "rules.ZZ-NOPE-001",
                   "rules.CC-PERM-001.summary", "incidents.no-such-incident", "'no such template'", "placeholders ['clef']"):
        assert needle in errs, needle
    assert mod.check_pack({"code": "yy", "name": "Xx"}, "xx", src, False)         # code must match the file name
    assert mod.check_pack({"code": "en", "name": "English"}, "en", src, False)    # en is the source, not a pack


def test_every_message_template_is_a_literal(build, tmp_path):
    mod, src = build
    assert "server {name}: {key} = {value}" in src["messages"] and "{head}…(masked)" in src["messages"]
    (tmp_path / "bad.py").write_text('from x import L\nname = "a"\nL(f"server {name}")\n', encoding="utf-8")
    with pytest.raises(mod.BuildError) as e:                                      # an f-string cannot be looked up in a pack
        mod.message_templates(tmp_path)
    assert "bad.py:3" in str(e.value)
    (tmp_path / "bad.py").write_text('from x import L\nL("server {name}", name="a")\n', encoding="utf-8")
    assert list(mod.message_templates(tmp_path)) == ["server {name}"]


# ── Per-key fallback ──────────────────────────────
def test_partial_pack_falls_back_to_english_per_key(partial_pack, scanned):
    assert "xx" in i18n.available() and i18n.resolve_lang("xx", {}) == "xx" and i18n.lang_name("xx") == "Xx-lang"
    t = i18n.ui("xx", "terminal")
    assert t["tools"] == "XX-TOOLS" and t["result"] == "Result"                   # translated key / missing key
    assert i18n.ui("xx", "markdown") == i18n.UI_EN["markdown"]                    # missing section
    rule = next(r for r in load_rules() if r["id"] == "CC-PERM-001")
    assert i18n.rule_text(rule, "title", "xx") == "XX-TITLE" and i18n.rule_text(rule, "why", "xx") == rule["why"]
    other = next(r for r in load_rules() if r["id"] == "CC-PERM-002")
    assert i18n.rule_text(other, "title", "xx") == other["title"]
    inc = load_incidents()["nx-s1ngularity-2025"]
    assert i18n.incident_text(inc, "title", "xx") == "XX-INCIDENT" and i18n.incident_text(inc, "summary", "xx") == inc["summary"]
    assert L("file exists").render("xx") == "XX-EXISTS" and L("{key} is set", key="hooks").render("xx") == "hooks is set"

    ctx, findings, rules, incs = scanned
    out = terminal(ctx, findings, rules, incs, lang="xx")
    assert "■ XX-TOOLS" in out and "■ Result: XX-HIGH " in out and " · Medium " in out
    assert "XX-TITLE" in out and rules["CC-PERM-002"]["title"] in out
    assert "FAKE…(XX-HIDDEN)" in out and "(masked)" not in out                   # a translated parameter inside an English template
    assert not HANGUL.search(out)
    h = html(ctx, findings, rules, incs)                                          # a new pack shows up in the HTML switch by itself
    assert "data-l='xx'" in h and ">Xx-lang</button>" in h and h.count("<div class='row'>") == 3 * len(findings)


def test_broken_translation_falls_back_to_english(monkeypatch):
    monkeypatch.setitem(i18n._packs(), "xx", {"code": "xx", "name": "Xx", "messages": {"{key} is set": "{nope} !", "file exists": ""}})
    assert L("{key} is set", key="hooks").render("xx") == "hooks is set"
    assert L("file exists").render("xx") == "file exists"
    assert L("file exists").render("no-such-language") == "file exists"


# ── Korean and English output ─────────────────────
def test_korean_output_is_korean(scanned):
    ctx, findings, rules, incs = scanned
    for out in (terminal(ctx, findings, rules, incs, lang="ko"), markdown(ctx, findings, rules, incs, lang="ko")):
        assert "찾은 AI 도구" in out                                                # UI
        assert "MCP 서버 설정에 비밀값이 직접 적혀 있음" in out                       # rule title
        assert "MCP 설정 파일은 악성 패키지의 파일 수집기가 노리는 곳이다." in out    # rule why
        assert "Nx s1ngularity 공급망 공격" in out                                  # incident
        assert "서버 remote: Authorization = Bear…(가림)" in out                    # check message with a masked secret inside
        assert "OPENAI_API_KEY=FAKE…(가림)" in out and "GitHub 토큰: ghp_…(가림)" in out
        assert "VS Code 확장 · Roo Code" in out                                    # inventory name
        assert "(masked)" not in out and "is set" not in out and "server remote" not in out
        for v in FAKE.values():
            assert v not in out
    out = terminal(ctx, findings, rules, incs, lang="ko")
    assert "■ 결과: 높음 " in out and "[높음] ALL-MCP-001 " in out and "  내용: " in out and "  이유: " in out


def test_json_is_english_v2(scanned):
    ctx, findings, _, _ = scanned
    text = to_json(ctx, findings)
    assert not HANGUL.search(text)
    doc = json.loads(text)
    assert doc["schema"] == "ai-tool-audit/result/v2"
    f0 = doc["findings"][0]
    assert set(f0) == {"rule", "severity", "status", "tool", "title", "file", "line", "pointer", "evidence", "note", "fingerprint"}
    assert {f["severity"] for f in doc["findings"]} <= {"high", "medium", "low", "info"}
    assert {f["status"] for f in doc["findings"]} == {"confirmed", "review"}
    assert "common" in {f["tool"] for f in doc["findings"]}
    assert not any(k.endswith("_en") for item in doc["findings"] + doc["inventory"] for k in item)
    sec = next(f for f in doc["findings"] if f["rule"] == "ALL-MCP-001")
    assert sec["title"] == "Secret written directly in an MCP server config" and "…(masked)" in sec["evidence"]
    assert "VS Code extension · Roo Code" in {t["name"] for t in doc["inventory"]}


def test_fail_on_accepts_english_and_old_korean_values(cli_ctx, capsys):
    assert cli.main(["scan", "--fail-on", "high", "--json", "-"]) == 1
    assert cli.main(["scan", "--fail-on", "높음", "--json", "-"]) == 1            # silent alias
    capsys.readouterr()
    with pytest.raises(SystemExit):
        cli.main(["scan", "--fail-on", "critical"])
    capsys.readouterr()
    with pytest.raises(SystemExit):
        cli.main(["scan", "--help"])
    out = capsys.readouterr().out
    assert "{high,medium,low}" in out and not HANGUL.search(out)                  # help is English only


def test_cli_reports_follow_lang(cli_ctx, tmp_path, capsys):
    md, ht = tmp_path / "r.md", tmp_path / "r.html"
    assert cli.main(["scan", "--lang", "ko", "--md", str(md), "--html", str(ht)]) == 0
    assert "■ 결과" in capsys.readouterr().out and "## 요약" in md.read_text(encoding="utf-8")
    page = ht.read_text(encoding="utf-8")
    assert "<html lang='ko' data-lang='ko'>" in page and 'pinned="ko"' in page      # --lang pins the HTML language
    assert cli.main(["scan", "--html", str(ht)]) == 0
    page = ht.read_text(encoding="utf-8")
    assert "■ Result" in capsys.readouterr().out
    assert "<html lang='en' data-lang='en'>" in page and "pinned=null" in page      # no --lang: the browser language decides


# ── Messages ──────────────────────────────────────
def test_msg_renders_parameters_recursively():
    inner = mask("abcdefghijkl")
    m = L("server {name}: {key} = {value} [{kinds} format]", name="db", key="TOKEN", value=inner,
          kinds=join(", ", [L("GitHub token"), L("AWS access key")]))
    assert m == "server db: TOKEN = abcd…(masked) [GitHub token, AWS access key format]"     # the str value is English
    assert m.render("ko") == "서버 db: TOKEN = abcd…(가림) [GitHub 토큰, AWS 액세스 키 형식]"
    assert json.dumps({"e": m}, ensure_ascii=False) == '{"e": "server db: TOKEN = abcd…(masked) [GitHub token, AWS access key format]"}'
    assert m.short(12) == "server db: …" and m.short(8).render("ko") == "서버 db: …"
    assert cat("KEY", "=", inner).render("ko") == "KEY=abcd…(가림)"
    assert i18n.render(None, "ko") is None and i18n.render("plain", "ko") == "plain"
    scrubbed = m.map_text(lambda s: s.replace("db", "DB"))
    assert scrubbed.render("ko").startswith("서버 DB: TOKEN") and has_secret(scrubbed)


def test_masked_secret_is_detected_structurally():
    assert has_secret(mask("abcdefghijkl"))
    assert has_secret(L("server {name}: {key} = {value}", name="a", key="b", value=mask("abcdefghijkl")))
    assert has_secret(cat("K", "=", mask("abcdefghijkl")).short(5))
    assert has_secret(redact_url("https://h.example.com/p?api_key=SECRET12345&v=2"))
    assert has_secret(join(" ", redact_args(["--token", "abcd1234efgh"])))
    # text that merely looks masked is not a secret, in any language
    assert not has_secret("abcd…(masked)") and not has_secret("abcd…(가림)")
    assert not has_secret(L("server name {name}", name="abcd…(가림)"))
    assert not has_secret(redact_url("https://h.example.com/p?v=2")) and not has_secret(None)


def test_known_token_on_a_line_another_secret_rule_caught_is_not_repeated(scanned):
    """ALL-SEC-003 is dropped where another rule already reported a masked secret on the same line."""
    _, findings, _, _ = scanned
    masked = {(str(f.path), f.line) for f in findings if f.rule != "ALL-SEC-003" and has_secret(f.evidence)}
    known = {(str(f.path), f.line) for f in findings if f.rule == "ALL-SEC-003"}
    assert masked and known and not (masked & known)
    gemini = [f for f in findings if f.rule == "ALL-MCP-001" and "my_db" in f.evidence]
    assert len(gemini) == 1 and "GitHub token format" in gemini[0].evidence        # caught here, so not again as ALL-SEC-003
    assert (str(gemini[0].path), gemini[0].line) not in known


def test_unreadable_file_message_is_translated(tmp_path):
    """A settings file that does not parse is reported with a reason in the report's language."""
    home, repo = make_risky(tmp_path)
    (home / ".claude/settings.json").write_text('{\n  "permissions": {"allow": ["Read"]\n  "env": {}\n}', encoding="utf-8")
    ctx, findings = scan(home, repo)
    rules, incs = {r["id"]: r for r in load_rules()}, load_incidents()
    en, ko = terminal(ctx, findings, rules, incs), terminal(ctx, findings, rules, incs, lang="ko")
    assert "~/.claude/settings.json: expected ',' or '}' (line 3)" in en and not HANGUL.search(en)
    assert "~/.claude/settings.json: ',' 또는 '}'가 와야 합니다 (줄 3)" in ko
    assert json.loads(to_json(ctx, findings))["unreadable"] == [{"file": "~/.claude/settings.json", "error": "expected ',' or '}' (line 3)"}]
