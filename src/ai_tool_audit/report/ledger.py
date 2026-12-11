"""B안 HTML 보고서 — '점검 기록지'. 발견 항목을 파일 단위로 묶는다(고치는 단위가 파일이므로).

외부 글꼴·스크립트를 불러오지 않는다(보고서를 여는 순간에도 외부 요청이 생기지 않게).
"""
from __future__ import annotations

import html as H
import json
import re
from collections import OrderedDict
from datetime import datetime

from .. import __version__
from ..checks import mcp_servers
from ..model import SEVERITIES, Context, Finding
from ..redact import display_path
from ..i18n import DEFAULT, available, lang_name, render, ui
from . import _sorted, itext, rtext, scrub, server_how, sev, tool_name

CSS = """
:root{
  --paper:#f6f6f4; --sheet:#ffffff; --ink:#15171a; --sub:#5d636c; --faint:#8a9098; --rule:#dcdedf; --rule2:#ecedee;
  --hi:#c23a22; --mid:#a8610a; --lo:#3d5b8a; --info:#7a8089;
  --mono: ui-monospace, "SF Mono", "D2Coding", Menlo, Consolas, monospace;
  --sans: Pretendard, "Apple SD Gothic Neo", "Malgun Gothic", "Noto Sans KR", system-ui, sans-serif;
}
*{box-sizing:border-box} html{background:var(--paper)} body{margin:0;color:var(--ink);font:15px/1.6 var(--sans)}
.sheet{max-width:1120px;margin:28px auto;background:var(--sheet);border:1px solid var(--rule);padding:40px 44px 56px}
header{display:grid;grid-template-columns:1fr auto;gap:24px;align-items:end;padding-bottom:20px;border-bottom:2px solid var(--ink)}
h1{font-size:28px;line-height:1.2;margin:0;font-weight:700;letter-spacing:-.01em}
.lead{margin:6px 0 0;color:var(--sub)}
.meta{font:12.5px/1.7 var(--mono);color:var(--sub);text-align:right;white-space:nowrap}
.strip{margin:22px 0 6px;display:flex;height:10px;border:1px solid var(--rule)}
.strip i{display:block;height:100%}
.legend{display:flex;gap:22px;flex-wrap:wrap;font-size:13.5px;color:var(--sub)}
.legend b{color:var(--ink);font-weight:700;margin-right:4px;font-variant-numeric:tabular-nums}
.sw{display:inline-block;width:9px;height:9px;margin-right:6px;vertical-align:1px}
h2{font-size:17px;margin:38px 0 12px;font-weight:700}
.first{margin:0;padding:0;list-style:none;counter-reset:n;border-top:1px solid var(--rule)}
.first li{counter-increment:n;display:grid;grid-template-columns:28px 70px 1fr;gap:10px;padding:10px 0;border-bottom:1px solid var(--rule2)}
.first li::before{content:counter(n);font:600 13px var(--mono);color:var(--faint);padding-top:2px}
.sev{font-weight:700;font-size:13.5px}
.s-hi{color:var(--hi)}.s-mid{color:var(--mid)}.s-lo{color:var(--lo)}.s-info{color:var(--info)}
.path{font:13px var(--mono);color:var(--sub);word-break:break-all}
.grid{display:grid;grid-template-columns:270px 1fr;gap:36px;margin-top:8px}
nav{position:sticky;top:16px;align-self:start;font-size:13.5px;max-height:calc(100vh - 32px);overflow:auto}
nav a{display:grid;grid-template-columns:1fr auto;gap:8px;padding:5px 0;color:var(--ink);text-decoration:none;border-bottom:1px solid var(--rule2)}
nav a:hover .f{text-decoration:underline}
nav .f{font:12.5px var(--mono);word-break:break-all}
nav .c{font:600 12.5px var(--mono)}
.file{margin:0 0 30px}
.file h3{font:600 14px var(--mono);margin:0;padding:8px 0;border-bottom:1px solid var(--ink);display:flex;justify-content:space-between;gap:12px;word-break:break-all}
.file h3 span{color:var(--sub);font-weight:400;white-space:nowrap}
.row{display:grid;grid-template-columns:52px 58px 1fr;gap:12px;padding:12px 0 10px;border-bottom:1px solid var(--rule2)}
.ln{font:12.5px var(--mono);color:var(--faint);text-align:right;padding-top:2px}
.t{font-weight:600}
.id{font:12px var(--mono);color:var(--faint);margin-left:8px;font-weight:400}
.ev{font:13px var(--mono);background:#f3f4f5;padding:2px 6px;display:inline-block;margin-top:4px;word-break:break-all}
.note{margin-top:6px;font-size:14px;color:var(--ink);border-left:2px solid var(--mid);padding-left:10px}
details{margin-top:6px;font-size:14px;color:var(--sub)}
summary{cursor:pointer;color:var(--sub);font-size:13px;list-style:none}
summary::before{content:"＋ ";font-family:var(--mono)} details[open] summary::before{content:"－ "}
details p{margin:6px 0}
details b{color:var(--ink);font-weight:600}
details a{color:var(--lo)}
table{width:100%;border-collapse:collapse;font-size:13.5px}
th,td{text-align:left;padding:7px 10px 7px 0;border-bottom:1px solid var(--rule2);vertical-align:top}
th{font-weight:600;color:var(--sub);border-bottom:1px solid var(--ink)}
td.m{font:12.5px var(--mono);color:var(--sub);word-break:break-all}
.review{color:var(--sub);font-size:14px}
footer{margin-top:40px;padding-top:14px;border-top:1px solid var(--rule);font-size:13px;color:var(--sub)}
footer .m{font:12.5px var(--mono)}
a:focus-visible,summary:focus-visible,button:focus-visible{outline:2px solid var(--lo);outline-offset:2px}
[data-l]{display:none}
.langbar{max-width:1120px;margin:16px auto -12px;display:flex;flex-wrap:wrap;justify-content:flex-end;gap:2px}
.langbar button{font:13px var(--sans);background:transparent;border:1px solid var(--rule);color:var(--sub);padding:4px 12px;cursor:pointer}
@media (max-width:820px){.sheet{margin:0;border:0;padding:24px 16px}.grid{grid-template-columns:1fr}nav{position:static;max-height:none}
  header{grid-template-columns:1fr}.meta{text-align:left}.row{grid-template-columns:44px 1fr}.row .ln{display:none}}
@media print{.langbar{display:none}html{background:#fff}.sheet{border:0;margin:0}details{display:block}nav{display:none}.grid{grid-template-columns:1fr}}
"""

SEVCLS = {"high": "hi", "medium": "mid", "low": "lo", "info": "info"}
COLOR = {"high": "var(--hi)", "medium": "var(--mid)", "low": "var(--lo)", "info": "var(--info)"}

# One sheet per embedded language; the page shows the sheet whose language is selected.
_SWITCH = """(function(){var d=document.documentElement,langs=__LANGS__,titles=__TITLES__,pinned=__PINNED__;
function set(l){d.setAttribute('data-lang',l);d.setAttribute('lang',l);if(titles[l])document.title=titles[l];}
function browser(){var n=(navigator.languages&&navigator.languages.length)?navigator.languages:[navigator.language||''];
for(var i=0;i<n.length;i++){var t=String(n[i]).toLowerCase(),p=t.split('-')[0],j;
for(j=0;j<langs.length;j++){if(langs[j].toLowerCase()===t)return langs[j];}
for(j=0;j<langs.length;j++){if(langs[j].toLowerCase()===p)return langs[j];}}
return 'en';}
set(pinned||browser());
document.querySelectorAll('.langbar button').forEach(function(b){b.addEventListener('click',function(){set(b.getAttribute('data-set'));});});})();"""


def _js(value) -> str:
    """JSON for an inline <script>: ASCII only, and no '</' that could end the script element."""
    return json.dumps(value, ensure_ascii=True).replace("</", "<\\/")


def _lang_css(codes: list[str]) -> str:
    show = ",".join(f"html[data-lang='{c}'] [data-l='{c}']" for c in codes)
    on = ",".join(f"html[data-lang='{c}'] .langbar [data-set='{c}']" for c in codes)
    return f"{show}{{display:block}}\n{on}{{background:var(--ink);color:#fff;border-color:var(--ink)}}\n"


def html(ctx: Context, findings: list[Finding], rules: dict, incidents: dict, lang: str = DEFAULT, pin: bool = False,
         langs: list[str] | None = None) -> str:
    """One self-contained file that embeds English and every shipped language pack, with a switch at the top.

    Which sheet is shown first: `lang` if pin is set (an explicit --lang), otherwise the browser's language if it
    is embedded, otherwise English. Without JavaScript the page shows `lang`.
    """
    e = H.escape
    codes = [c for c in (langs or available()) if re.fullmatch(r"[A-Za-z0-9-]+", c)]
    if DEFAULT not in codes:
        codes.insert(0, DEFAULT)
    if lang not in codes:
        lang = DEFAULT
    titles = {c: ui(c, "html")["title"] for c in codes}
    buttons = "".join(f"<button type='button' data-set='{c}' lang='{c}'>{e(lang_name(c))}</button>" for c in codes)
    head = (f"<!doctype html><html lang='{lang}' data-lang='{lang}'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{e(titles[lang])}</title><style>{CSS}{_lang_css(codes)}</style></head><body>"
            f"<div class='langbar' role='group' aria-label='Language'>{buttons}</div>")
    body = "".join(_sheet(ctx, findings, rules, incidents, c) for c in codes)
    script = (_SWITCH.replace("__LANGS__", _js(codes)).replace("__TITLES__", _js(titles))
              .replace("__PINNED__", _js(lang if pin else None)))
    return scrub(f"{head}{body}<script>{script}</script></body></html>", ctx)


def _sheet(ctx: Context, findings: list[Finding], rules: dict, incidents: dict, lang: str) -> str:
    e = H.escape
    raw = ui(lang, "html")
    t = {k: e(v) for k, v in raw.items()}       # UI strings come from a language pack: escape them like any other text
    sv = lambda s: e(sev(s, lang))
    conf = [f for f in findings if f.status == "confirmed"]
    review = [f for f in findings if f.status != "confirmed"]
    cnt = {s: sum(1 for f in conf if f.severity == s) for s in SEVERITIES}
    total = max(1, sum(cnt.values()))
    now = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M")
    loc = lambda f: display_path(f.path, ctx.home) if f.path else (f.pointer or raw["whole"])
    title = lambda f: rtext(rules.get(f.rule, {}), "title", lang) or f.title
    num = lambda n: f"<b>{n}</b>"

    P = [f"<div class='sheet' data-l='{lang}' lang='{lang}'>"]
    tools = ", ".join(sorted({tool_name(x.tool, lang) for x in ctx.tools if "-ext:" not in x.tool}))
    P.append(f"<header><div><h1>{t['title']}</h1><p class='lead'>{t['found']}: {e(tools or raw['none'])}</p></div>"
             f"<div class='meta'>{e(now)}<br>ai-tool-audit {e(__version__)}<br>{t['ro']}</div></header>")
    P.append(f"<div class='strip' role='img' aria-label='{t['strip']}'>" + "".join(
        f"<i style='width:{cnt[s]*100/total:.2f}%;background:{COLOR[s]}'></i>" for s in SEVERITIES if cnt[s]) + "</div>")
    P.append("<div class='legend'>" + "".join(
        f"<span><span class='sw' style='background:{COLOR[s]}'></span>{t['legend'].format(n=num(cnt[s]), label=sv(s))}</span>"
        for s in SEVERITIES)
        + f"<span>{t['review_n'].format(n=num(len(review)))}</span>"
          f"<span>{t['files_n'].format(n=num(len({str(f.path) for f in conf})))}</span></div>")

    # 먼저 고칠 것: 규칙이 겹치지 않게 심각도 순 5개
    order = {s: i for i, s in enumerate(SEVERITIES)}
    seen, first = set(), []
    for f in sorted(conf, key=lambda f: order[f.severity]):
        if f.rule not in seen and f.severity != "info":
            seen.add(f.rule); first.append(f)
        if len(first) == 5:
            break
    if first:
        P.append(f"<h2>{t['first']}</h2><ol class='first'>" + "".join(
            f"<li><span class='sev s-{SEVCLS[f.severity]}'>{sv(f.severity)}</span><span><span class='t'>{e(title(f))}</span><br>"
            f"<span class='path'>{e(loc(f))}{':' + str(f.line) if f.line else ''}</span></span></li>" for f in first) + "</ol>")

    # 파일별 묶음
    groups: "OrderedDict[str, list[Finding]]" = OrderedDict()
    for f in _sorted(conf):
        groups.setdefault(loc(f), []).append(f)
    files = sorted(groups.items(), key=lambda kv: (min(order[f.severity] for f in kv[1]), -len(kv[1]), kv[0]))
    P.append(f"<h2>{t['byfile']}</h2><div class='grid'><nav aria-label='{t['filelist']}'>")
    for i, (path, fs) in enumerate(files):
        worst = min(fs, key=lambda f: order[f.severity]).severity
        P.append(f"<a href='#{lang}f{i}'><span class='f'>{e(path)}</span><span class='c s-{SEVCLS[worst]}'>{len(fs)}</span></a>")
    P.append("</nav><div>")

    def row(f: Finding) -> str:
        r = rules.get(f.rule, {})
        inc = "".join(f"<p><b>{t['inc']}</b> {e(incidents[i]['date'])} <a href='{e(incidents[i]['url'])}'>{e(itext(incidents[i], 'title', lang))}</a>"
                      f" — {e(itext(incidents[i], 'summary', lang))}</p>" for i in r.get("incidents", []) if i in incidents)
        refs = "".join(f"<p><b>{t['doc']}</b> <a href='{e(u)}'>{e(u)}</a></p>" for u in r.get("refs", []))
        note = f"<div class='note'>{e(render(f.note, lang))}</div>" if f.note else ""
        ev = f"<div class='ev'>{e(render(f.evidence, lang))}</div>" if f.evidence else ""
        return (f"<div class='row'><div class='ln'>{':' + str(f.line) if f.line else ''}</div>"
                f"<div class='sev s-{SEVCLS[f.severity]}'>{sv(f.severity)}</div>"
                f"<div><span class='t'>{e(title(f))}</span><span class='id'>{e(f.rule)}</span><br>{ev}{note}"
                f"<details><summary>{t['whyfix']}</summary><p><b>{t['why']}</b> {e(rtext(r, 'why', lang))}</p>"
                f"<p><b>{t['fix']}</b> {e(rtext(r, 'fix', lang))}</p>{inc}{refs}</details></div></div>")

    for i, (path, fs) in enumerate(files):
        P.append(f"<section class='file' id='{lang}f{i}'><h3>{e(path)}<span>{t['count'].format(n=len(fs))}</span></h3>"
                 + "".join(row(f) for f in fs) + "</section>")
    P.append("</div></div>")

    if review:
        P.append(f"<h2>{t['review']}</h2><p class='review'>{t['review_p']}</p>" + "".join(row(f) for f in _sorted(review)))

    P.append(f"<h2>{t['tools']}</h2><table><tr><th>{t['tool']}</th><th>{t['ver']}</th><th>{t['where']}</th></tr>" + "".join(
        f"<tr><td>{e(render(x.name, lang))}{t['inactive'] if not x.active else ''}</td><td class='m'>{e(x.version or '-')}</td>"
        f"<td class='m'>{e(display_path(x.source, ctx.home))}</td></tr>" for x in ctx.tools) + "</table>")
    servers = list(mcp_servers(ctx))
    if servers:
        P.append(f"<h2>{t['mcp'].format(n=len(servers))}</h2><table><tr><th>{t['name']}</th><th>{t['tool']}</th><th>{t['cfg']}</th>"
                 f"<th>{t['how']}</th></tr>" + "".join(
            f"<tr><td>{e(n)}</td><td>{e(tool_name(d.tool, lang))}</td><td class='m'>{e(display_path(d.path, ctx.home))}</td>"
            f"<td class='m'>{e(render(server_how(s, ctx), lang))}</td></tr>" for d, n, s, _ in servers) + "</table>")
    P.append(f"<footer><p>{t['read']}: <span class='m'>" + e(", ".join(display_path(p, ctx.home) for p in sorted(set(ctx.read_files), key=str)))
             + f"</span></p><p>{t['foot']}</p></footer></div>")
    return "\n".join(P)
