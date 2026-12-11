"""Internationalisation. English is the source text and the fallback; other languages are packs.

- Source text is English: rule and incident text (rules/*.yaml, data/incidents.yaml), UI strings (UI_EN below)
  and check messages (the templates passed to L()).
- A language pack is one file, locales/<code>.yaml, compiled by scripts/build_rules.py to
  data/locales/<code>.json. Any key a pack does not have falls back to English, key by key.
- Msg: a check message kept language-neutral until output time (English template + parameters).
- resolve_lang / detect_lang: which language a run uses.

Adding a language needs no Python change: add locales/<code>.yaml and rebuild.
"""
from __future__ import annotations

import json
import os
import re
from importlib import resources
from pathlib import Path

DEFAULT = "en"
ENGLISH_NAME = "English"

# English UI strings, by section. A pack's `ui` section has the same shape.
UI_EN = {
    "severity": {"high": "High", "medium": "Medium", "low": "Low", "info": "Info"},
    "status": {"confirmed": "confirmed", "review": "needs review"},
    "tool": {"common": "Common"},
    "terminal": {
        "head": "AI tool configuration audit (read-only, nothing sent anywhere)",
        "tools": "AI tools found",
        "none": "(none)",
        "nover": "(version unknown)",
        "inactive": "(another install, not on PATH)",
        "mcp": "{n} MCP servers registered",
        "unread": "Config files that could not be parsed",
        "result": "Result",
        "review_n": "needs review {n}",
        "review": "Settings that need review (rules not confirmed by official docs)",
        "loc": "Where",
        "ev": "Found",
        "note": "Note",
        "why": "Why",
        "fix": "Fix",
        "inc": "Incident",
        "files_n": "Read {n} files — the full list is in read_files of the --json output.",
        "foot": "Chat logs, shell history and project source were not read. Secrets show only their first 4 characters.",
    },
    "markdown": {
        "title": "AI Tool Configuration Audit",
        "when": "Scanned at",
        "how": "Method: configuration files were only read. Nothing was changed or sent anywhere.",
        "sum": "Summary",
        "review": "Needs review",
        "first": "Fix these first",
        "tools": "AI tools found",
        "tool": "Tool",
        "ver": "Version",
        "where": "Location",
        "inactive": " (another install, not on PATH)",
        "mcp": "MCP servers registered ({n})",
        "name": "Name",
        "cfg": "Config file",
        "cmd": "Command / URL",
        "rule": "Rule",
        "found": "Found",
        "note": "Note",
        "why": "Why it matters",
        "fix": "How to fix",
        "inc": "Incident",
        "doc": "Docs",
        "findings": "Findings",
        "review_h": "Settings that need review",
        "review_p": "These rules could not be confirmed against official documentation, so they are not reported as risks. Please review them.",
        "read": "Files read by this scan",
        "foot1": "Chat logs, shell history and project source were not read. Secrets show only their first 4 characters.",
        "foot2": "This report lists where the machine is weak. Keep it where only the people who need it can see it.",
    },
    "html": {
        "title": "AI Tool Configuration Audit",
        "found": "AI tools found on this machine",
        "none": "none",
        "ro": "read-only · nothing sent anywhere",
        "strip": "severity mix",
        "legend": "{n} {label}",
        "review_n": "{n} needs review",
        "files_n": "{n} files",
        "first": "Fix these first",
        "byfile": "Findings by file",
        "filelist": "File list",
        "count": "{n}",
        "whyfix": "Why it matters · how to fix",
        "why": "Why it matters",
        "fix": "How to fix",
        "inc": "Incident",
        "doc": "Docs",
        "review": "Settings that need review",
        "review_p": "These rules could not be confirmed against official documentation, so they are not reported as risks. Please review them.",
        "tools": "AI tools found",
        "tool": "Tool",
        "ver": "Version",
        "where": "Location",
        "inactive": " (another install, not on PATH)",
        "mcp": "{n} MCP servers registered",
        "name": "Name",
        "cfg": "Config file",
        "how": "Command / URL",
        "whole": "whole configuration",
        "read": "Files read",
        "foot": "Chat logs, shell history and project source were not read. Secrets show only their first 4 characters. "
                "This record lists where the machine is weak — keep it where only the people who need it can see it.",
    },
    "cli": {
        "bl_saved": "Saved a baseline of {n} MCP servers: {p}",
        "bl_none": "No saved baseline. Run ai-tool-audit baseline save first.",
        "bl_cmp": "Compared with the baseline saved at {t}",
        "added": "added",
        "changed": "changed",
        "removed": "removed",
        "before": "before",
        "bl_same": "  No MCP server has changed.",
        "files_h": "Files read during a scan (only if they exist):",
        "shell": "shell startup file, pattern match only",
        "files_1": "It also reads package.json in global npm folders and install folder names, to determine versions.",
        "files_2": "Not read: chat/command logs, shell history, project source, credential file contents (permissions only).",
        "no_rule": "No such rule: {id}",
        "why": "Why",
        "fix": "Fix",
        "inc": "Incident",
        "doc": "Docs",
        "ent": " (enterprise)",
        "rev": " (needs review)",
        "n_rules": "{n} rules",
    },
    # docs/rules.md and docs/rules.<code>.md, generated by scripts/build_rules.py
    "docs": {
        "title": "Rules",
        "generated": "This file is generated from `rules/*.yaml` by `scripts/build_rules.py`. Do not edit it by hand.",
        "intro": "{n} rules. Severity: **High** code runs without human approval or a secret is exposed · **Medium** widens the "
                 "attack surface · **Low** a recommendation is not applied · **Info** inventory. `needs review` marks a rule that "
                 "could not be confirmed against official documentation, so it is reported only as \"needs review\". "
                 "`enterprise` rules run only with `--enterprise`.",
        "common": "Common (MCP, shell startup files, versions)",
        "severity": "Severity",
        "rule": "Rule",
        "incident": "Incident",
        "review": "needs review",
        "enterprise": "enterprise",
    },
}


# ── Language packs ────────────────────────────────
_PACKS: dict[str, dict] | None = None      # code -> pack, filled on first use


def _packs() -> dict[str, dict]:
    """Shipped packs, read once from data/locales/*.json."""
    global _PACKS
    if _PACKS is None:
        found: dict[str, dict] = {}
        try:
            entries = sorted(resources.files("ai_tool_audit.data").joinpath("locales").iterdir(), key=lambda p: p.name)
        except (OSError, ModuleNotFoundError):
            entries = []
        for entry in entries:
            if not entry.name.endswith(".json"):
                continue
            try:
                pack = json.loads(entry.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            code = pack.get("code") if isinstance(pack, dict) else None
            if isinstance(code, str) and code and code != DEFAULT:
                found[code] = pack
        _PACKS = found
    return _PACKS


def available() -> list[str]:
    """Language codes a run can use: English first, then every shipped pack."""
    return [DEFAULT] + sorted(_packs())


def lang_name(code: str) -> str:
    """The language's own name, for a language switch (e.g. 한국어)."""
    if code == DEFAULT:
        return ENGLISH_NAME
    return str(_packs().get(code, {}).get("name") or code)


def _section(lang: str, section: str) -> dict:
    part = _packs().get(lang, {}).get(section)
    return part if isinstance(part, dict) else {}


def ui(lang: str, section: str) -> dict[str, str]:
    """One section of UI strings in `lang`: English, overlaid key by key with what the pack has."""
    base = UI_EN[section]
    over = _section(lang, "ui").get(section)
    if not isinstance(over, dict):
        return base
    return {k: (over[k] if isinstance(over.get(k), str) else v) for k, v in base.items()}


def rule_text(rule: dict, field: str, lang: str) -> str:
    """A rule's title / why / fix in `lang` (English when the pack has no text for it)."""
    tr = _section(lang, "rules").get(rule.get("id"))
    text = tr.get(field) if isinstance(tr, dict) else None
    return text if isinstance(text, str) and text else rule.get(field, "")


def incident_text(inc: dict, field: str, lang: str) -> str:
    """An incident's title / summary in `lang` (English when the pack has no text for it)."""
    tr = _section(lang, "incidents").get(inc.get("id"))
    text = tr.get(field) if isinstance(tr, dict) else None
    return text if isinstance(text, str) and text else inc.get(field, "")


# ── Check messages ────────────────────────────────
def _cut(text: str, limit: int | None) -> str:
    return text if limit is None or len(text) <= limit else text[: limit - 1] + "…"


class Msg(str):
    """A check message that stays language-neutral until it is printed.

    It holds an English template and its parameters (or a list of parts to glue together). A pack translates
    it by looking the English template up, gettext style, and parameters are rendered recursively, so a
    parameter may itself be a Msg (a masked secret, a list of token kinds …).

    The str value is the English rendering: code that treats a Msg as plain text gets English.
    """

    template: str | None
    params: dict
    parts: tuple
    sep: str
    limit: int | None
    secret: bool

    def __new__(cls, template: str | None = None, params: dict | None = None, *, parts=(), sep: str = "",
                limit: int | None = None, secret: bool = False):
        params, parts = dict(params or {}), tuple(parts)
        obj = str.__new__(cls, cls._text(template, params, parts, sep, limit, DEFAULT))
        obj.template, obj.params, obj.parts, obj.sep, obj.limit, obj.secret = template, params, parts, sep, limit, secret
        return obj

    @staticmethod
    def _text(template, params, parts, sep, limit, lang) -> str:
        if template is None:
            return _cut(sep.join(render(p, lang) for p in parts), limit)
        values = {k: render(v, lang) for k, v in params.items()}
        translated = _section(lang, "messages").get(template) if lang != DEFAULT else None
        if isinstance(translated, str) and translated:
            try:
                return _cut(translated.format(**values), limit)
            except (LookupError, ValueError):       # a broken translation must not break a report
                pass
        return _cut(template.format(**values), limit)

    def render(self, lang: str = DEFAULT) -> str:
        return self._text(self.template, self.params, self.parts, self.sep, self.limit, lang)

    def _copy(self, **changes) -> "Msg":
        kw = {"template": self.template, "params": self.params, "parts": self.parts, "sep": self.sep,
              "limit": self.limit, "secret": self.secret}
        kw.update(changes)
        return Msg(kw.pop("template"), kw.pop("params"), **kw)

    def short(self, limit: int) -> "Msg":
        """The same message, cut to `limit` characters after it is rendered (in whichever language)."""
        return self._copy(limit=limit)

    def as_secret(self) -> "Msg":
        """Mark this message as standing in for a hidden secret value (see has_secret)."""
        return self._copy(secret=True)

    def map_text(self, fn) -> "Msg":
        """Apply fn to every plain-text parameter, recursively. The template itself is not touched."""
        return self._copy(params={k: map_text(v, fn) for k, v in self.params.items()},
                          parts=tuple(map_text(p, fn) for p in self.parts))


def L(template: str, /, **params) -> Msg:
    """A translatable message. `template` is English, written as one whole literal with {named} parameters.

    scripts/build_rules.py collects every template passed to L() and requires a Korean translation for it,
    so do not build the template from pieces: write each variant out in full.
    """
    return Msg(template, params)


def join(sep: str, parts) -> Msg:
    """Glue values (plain text or Msg) with a separator, keeping each part translatable."""
    return Msg(None, parts=parts, sep=sep)


def cat(*parts) -> Msg:
    """Glue values (plain text or Msg) together. For compositions with no words of their own, e.g. KEY = value."""
    return Msg(None, parts=parts)


def render(x, lang: str = DEFAULT):
    """The text of x in `lang`. Plain values are returned as text unchanged; None stays None."""
    if x is None:
        return None
    return x.render(lang) if isinstance(x, Msg) else str(x)


def map_text(x, fn):
    """fn applied to x if it is plain text, or to every plain-text parameter inside it if it is a Msg."""
    if isinstance(x, Msg):
        return x.map_text(fn)
    return fn(x) if isinstance(x, str) else x


def has_secret(x) -> bool:
    """True if x is, or contains, a masked secret. Structural: it does not look at the rendered text."""
    if not isinstance(x, Msg):
        return False
    return x.secret or any(has_secret(v) for v in x.params.values()) or any(has_secret(p) for p in x.parts)


# ── Choosing the language ─────────────────────────
def match_lang(tag: str | None) -> str | None:
    """Map a language tag (ko, ko-KR, ko_KR.UTF-8, EN …) to an available code: exact match, then primary subtag."""
    if not tag or not isinstance(tag, str):
        return None
    t = re.split(r"[.@:]", tag.strip(), maxsplit=1)[0].replace("_", "-").lower()
    if not t:
        return None
    codes = {c.lower(): c for c in available()}
    return codes.get(t) or codes.get(t.split("-", 1)[0])


def detect_lang(env: dict | None = None, home: Path | None = None, os_name: str | None = None) -> str:
    """Language when none was asked for: AI_TOOL_AUDIT_LANG, then the system language, then English.

    The system language counts only if a pack exists for it. macOS: the preferred-languages file (read only).
    Elsewhere: the first of LC_ALL, LC_MESSAGES, LANGUAGE, LANG that is set.
    """
    env = env if env is not None else dict(os.environ)
    explicit = match_lang(env.get("AI_TOOL_AUDIT_LANG"))
    if explicit:
        return explicit
    if os_name == "macos" and home is not None:
        import plistlib
        try:
            with (home / "Library/Preferences/.GlobalPreferences.plist").open("rb") as fh:
                langs = plistlib.load(fh).get("AppleLanguages") or []
            if langs:
                return match_lang(str(langs[0])) or DEFAULT
        except (OSError, ValueError, plistlib.InvalidFileException):
            pass
    for k in ("LC_ALL", "LC_MESSAGES", "LANGUAGE", "LANG"):
        v = env.get(k)
        if v:
            return match_lang(v) or DEFAULT
    return DEFAULT


def parse_lang(value) -> str:
    """Validate a --lang / MCP `lang` value: 'auto' or an available code. Raises ValueError otherwise."""
    if value is None or value == "auto":
        return "auto"
    code = match_lang(value) if isinstance(value, str) else None
    if code is None:
        raise ValueError(f"unknown language {value!r} (available: auto, {', '.join(available())})")
    return code


def resolve_lang(choice: str | None = "auto", env: dict | None = None, home: Path | None = None,
                 os_name: str | None = None) -> str:
    """explicit choice > AI_TOOL_AUDIT_LANG > system language (if a pack exists) > English."""
    code = parse_lang(choice)
    return detect_lang(env, home, os_name) if code == "auto" else code
