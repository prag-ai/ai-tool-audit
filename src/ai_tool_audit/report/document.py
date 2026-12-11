"""Markdown report (one language per run). The HTML report is ledger.py."""
from __future__ import annotations

from datetime import datetime

from .. import __version__
from ..checks import mcp_servers
from ..i18n import DEFAULT, render, ui
from ..model import SEVERITIES, Context, Finding
from ..redact import display_path
from . import _sorted, itext, rtext, scrub, server_how, sev, tool_name


def _loc(f: Finding, ctx: Context) -> str:
    if f.path is None:
        return f.pointer or "-"
    return display_path(f.path, ctx.home) + (f":{f.line}" if f.line else "")


def _top(findings, n=5):
    order = {s: i for i, s in enumerate(SEVERITIES)}
    seen, out = set(), []
    for f in sorted([f for f in findings if f.status == "confirmed"], key=lambda f: order[f.severity]):
        if f.rule in seen or f.severity == "info":
            continue
        seen.add(f.rule)
        out.append(f)
        if len(out) == n:
            break
    return out


def markdown(ctx: Context, findings: list[Finding], rules: dict, incidents: dict, lang: str = DEFAULT) -> str:
    t = ui(lang, "markdown")
    title = lambda f: rtext(rules.get(f.rule, {}), "title", lang) or f.title
    conf = [f for f in findings if f.status == "confirmed"]
    review = [f for f in findings if f.status != "confirmed"]
    cnt = {s: sum(1 for f in conf if f.severity == s) for s in SEVERITIES}
    now = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M")
    L = [f"# {t['title']}", "", f"- {t['when']}: {now}  ·  ai-tool-audit {__version__}", f"- {t['how']}", "",
         f"## {t['sum']}", "",
         "| " + " | ".join(sev(s, lang) for s in SEVERITIES) + f" | {t['review']} |", "|---|---|---|---|---|",
         "| " + " | ".join(str(cnt[s]) for s in SEVERITIES) + f" | {len(review)} |", ""]
    top = _top(findings)
    if top:
        L += [f"**{t['first']}**", ""]
        L += [f"{i}. [{sev(f.severity, lang)}] {title(f)} — `{_loc(f, ctx)}`" for i, f in enumerate(top, 1)]
        L.append("")
    L += [f"## {t['tools']}", "", f"| {t['tool']} | {t['ver']} | {t['where']} |", "|---|---|---|"]
    for x in ctx.tools:
        L.append(f"| {render(x.name, lang)}{t['inactive'] if not x.active else ''} | {x.version or '-'} | `{display_path(x.source, ctx.home)}` |")
    servers = list(mcp_servers(ctx))
    if servers:
        L += ["", f"## {t['mcp'].format(n=len(servers))}", "", f"| {t['name']} | {t['tool']} | {t['cfg']} | {t['cmd']} |", "|---|---|---|---|"]
        L += [f"| {n} | {tool_name(d.tool, lang)} | `{display_path(d.path, ctx.home)}` | `{render(server_how(s, ctx, 80), lang)}` |" for d, n, s, _ in servers]

    def block(f: Finding):
        r = rules.get(f.rule, {})
        L.extend(["", f"### [{sev(f.severity, lang)}] {title(f)}", "",
                  f"- {t['rule']}: `{f.rule}`  ·  {t['tool']}: {tool_name(f.tool, lang)}", f"- {t['where']}: `{_loc(f, ctx)}`"])
        if f.evidence:
            L.append(f"- {t['found']}: `{render(f.evidence, lang)}`")
        if f.note:
            L.append(f"- {t['note']}: {render(f.note, lang)}")
        L.append(f"- {t['why']}: {rtext(r, 'why', lang)}")
        L.append(f"- {t['fix']}: {rtext(r, 'fix', lang)}")
        for iid in r.get("incidents", []):
            inc = incidents.get(iid)
            if inc:
                L.append(f"- {t['inc']}: {inc['date']} [{itext(inc, 'title', lang)}]({inc['url']}) — {itext(inc, 'summary', lang)}")
        for u in r.get("refs", []):
            L.append(f"- {t['doc']}: <{u}>")

    if conf:
        L += ["", f"## {t['findings']}"]
        for f in _sorted(conf):
            block(f)
    if review:
        L += ["", f"## {t['review_h']}", "", t["review_p"]]
        for f in _sorted(review):
            block(f)
    L += ["", f"## {t['read']}", ""]
    L += [f"- `{display_path(p, ctx.home)}`" for p in sorted(set(ctx.read_files), key=str)]
    L += ["", t["foot1"], t["foot2"], ""]
    return scrub("\n".join(L), ctx)
