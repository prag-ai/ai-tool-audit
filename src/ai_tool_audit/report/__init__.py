"""Output: terminal report (one language per run) and JSON (English, canonical)."""
from __future__ import annotations

import hashlib
import json
import platform
from datetime import datetime

from .. import __version__
from ..checks import mcp_servers
from ..model import SEVERITIES, Context, Finding
from ..i18n import DEFAULT, Msg, incident_text, join, map_text, render, rule_text, ui
from ..redact import display_path, redact_args, redact_url

TOOL_NAMES = {"claude-code": "Claude Code", "codex": "Codex CLI", "gemini": "Gemini CLI", "claude-desktop": "Claude Desktop",
              "vscode": "VS Code", "cursor": "Cursor"}


def sev(s: str, lang: str = DEFAULT) -> str:
    """Severity label (high → High, 높음 …)."""
    return ui(lang, "severity").get(s, s)


def status_label(s: str, lang: str = DEFAULT) -> str:
    return ui(lang, "status").get(s, s)


def rtext(rule: dict, field: str, lang: str = DEFAULT) -> str:
    return rule_text(rule, field, lang)


def itext(inc: dict, field: str, lang: str = DEFAULT) -> str:
    return incident_text(inc, field, lang)


def tool_name(t: str, lang: str = DEFAULT) -> str:
    base = t.split("-ext:")[0]
    if base == "common":
        return ui(lang, "tool")["common"]
    return TOOL_NAMES.get(base, t)


def server_how(srv: dict, ctx: Context, limit: int = 90) -> Msg:
    """MCP 서버 실행 방법(명령+인자 또는 주소). 비밀값·홈 경로를 먼저 가린 뒤 자른다."""
    # Returns a Msg (a masked value inside is translatable); render it with i18n.render(how, lang).
    from ..checks import server_url
    _, url = server_url(srv)
    how = redact_url(url) if url else join(" ", [str(srv.get("command", ""))] + redact_args(srv.get("args"))[:4])
    return join("", [map_text(how, lambda text: scrub(text, ctx))]).short(limit)


def _sorted(findings):
    order = {s: i for i, s in enumerate(SEVERITIES)}
    return sorted(findings, key=lambda f: (f.status != "confirmed", order.get(f.severity, 9), f.rule, str(f.path), f.line or 0))


def fingerprint(f: Finding, ctx: Context) -> str:
    raw = f"{f.rule}|{display_path(f.path, ctx.home)}|{f.pointer or f.line}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def scrub(text: str, ctx: Context) -> str:
    """출력 마지막 단계: 홈 경로(실제 경로·심볼릭 링크 해석 경로 모두)를 ~로 바꾼다."""
    pairs = []
    for r in ctx.repos:   # 홈 밖 저장소는 저장소 이름부터 보인다
        for form in {str(r), str(r.resolve())}:
            if not form.startswith(str(ctx.home)) and not form.startswith(str(ctx.home.resolve())):
                pairs.append((form, r.name))
    for h in {str(ctx.home), str(ctx.home.resolve())}:
        pairs.append((h, "~"))
    for old, new in sorted(pairs, key=lambda x: len(x[0]), reverse=True):
        text = text.replace(old, new)
    return text


def terminal(ctx: Context, findings: list[Finding], rules: dict[str, dict], incidents: dict[str, dict],
             lang: str = DEFAULT) -> str:
    h = lambda p: display_path(p, ctx.home)
    t = ui(lang, "terminal")
    u = lambda k, **kw: t[k].format(**kw)
    L: list[str] = []
    L.append(f"ai-tool-audit {__version__} — {u('head')}")
    L.append("")
    L.append(f"■ {u('tools')}")
    if not ctx.tools:
        L.append(f"  {u('none')}")
    for x in ctx.tools:
        mark = "" if x.active else f"  {u('inactive')}"
        L.append(f"  - {render(x.name, lang)} {x.version or u('nover')}  [{h(x.source)}]{mark}")
    servers = list(mcp_servers(ctx))
    if servers:
        L.append("")
        L.append(f"■ {u('mcp', n=len(servers))}")
        for doc, name, srv, _ in servers:
            L.append(f"  - {name} ({tool_name(doc.tool, lang)}, {h(doc.path)}): {render(server_how(srv, ctx, 70), lang)}")
    errs = [d for d in ctx.docs if d.error]
    if errs:
        L.append("")
        L.append(f"■ {u('unread')}")
        for d in errs:
            L.append(f"  - {h(d.path)}: {render(d.error, lang)}")

    confirmed = [f for f in findings if f.status == "confirmed"]
    review = [f for f in findings if f.status != "confirmed"]
    counts = {s: sum(1 for f in confirmed if f.severity == s) for s in SEVERITIES}
    L.append("")
    L.append(f"■ {u('result')}: " + " · ".join(f"{sev(s, lang)} {counts[s]}" for s in SEVERITIES) + f" · {u('review_n', n=len(review))}")

    def block(f: Finding):
        r = rules.get(f.rule, {})
        loc = (h(f.path) + (f":{f.line}" if f.line else "")) if f.path else (f.pointer or "-")
        L.append("")
        L.append(f"[{sev(f.severity, lang)}] {f.rule} {rtext(r, 'title', lang) or f.title}")
        L.append(f"  {u('loc')}: {loc}")
        if f.evidence:
            L.append(f"  {u('ev')}: {render(f.evidence, lang)}")
        if f.note:
            L.append(f"  {u('note')}: {render(f.note, lang)}")
        L.append(f"  {u('why')}: {rtext(r, 'why', lang)}")
        L.append(f"  {u('fix')}: {rtext(r, 'fix', lang)}")
        for iid in r.get("incidents", []):
            inc = incidents.get(iid)
            if inc:
                L.append(f"  {u('inc')}: {inc['date']} {itext(inc, 'title', lang)} — {inc['url']}")

    for f in _sorted(confirmed):
        block(f)
    if review:
        L.append("")
        L.append(f"■ {u('review')}")
        for f in _sorted(review):
            block(f)

    L.append("")
    L.append(u("files_n", n=len(set(ctx.read_files))))
    L.append(u("foot"))
    return scrub("\n".join(L), ctx)


def to_json(ctx: Context, findings: list[Finding]) -> str:
    """Machine-readable result. English is canonical here: ids for severity/status/tool, English text."""
    h = lambda p: display_path(p, ctx.home)
    host_raw = f"{platform.node()}|{ctx.home.name}"
    doc = {
        "schema": "ai-tool-audit/result/v2",
        "tool_version": __version__,
        "scanned_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "host": {"id": hashlib.sha256(host_raw.encode()).hexdigest()[:16], "os": ctx.os,
                 "os_version": platform.release()},
        "options": {"enterprise": ctx.enterprise, "repos": [h(r) for r in ctx.repos]},
        "inventory": [{"tool": t.tool, "name": render(t.name), "version": t.version,
                       "source": h(t.source), "active": t.active} for t in ctx.tools],
        "mcp_servers": [{"tool": d.tool, "name": n, "file": h(d.path),
                         "transport": "http" if s.get("url") else "stdio",
                         "how": render(server_how(s, ctx, 200))} for d, n, s, _ in mcp_servers(ctx)],
        "findings": [{"rule": f.rule, "severity": f.severity, "status": f.status,
                      "tool": f.tool, "title": f.title, "file": h(f.path) if f.path else f.pointer, "line": f.line,
                      "pointer": f.pointer, "evidence": render(f.evidence), "note": render(f.note),
                      "fingerprint": fingerprint(f, ctx)} for f in _sorted(findings)],
        "unreadable": [{"file": h(d.path), "error": render(d.error)} for d in ctx.docs if d.error],
        "read_files": sorted({h(p) for p in ctx.read_files}),
    }
    return scrub(json.dumps(doc, ensure_ascii=False, indent=2), ctx)
