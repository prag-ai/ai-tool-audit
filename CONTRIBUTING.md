# Contributing

**English** · [한국어](https://github.com/prag-ai/ai-tool-audit/blob/main/CONTRIBUTING.ko.md)

## Development setup

```bash
uv sync                                  # dev dependencies (pytest, pyyaml)
uv run python scripts/build_rules.py     # rules/*.yaml, locales/*.yaml → JSON, docs/rules*.md
uv run pytest -q                         # tests
```

English is the source language. Rule text, incident notes and messages in the code are written in English; every other language is a pack in `locales/`.

## Adding a language

1. Copy `locales/ko.yaml` to `locales/<code>.yaml` (for example `ja.yaml`) and set `code` and `name` at the top.
2. Translate the values. Leave the keys and every `{placeholder}` exactly as they are.
3. Run `uv run python scripts/build_rules.py`, then `uv run pytest -q`.

That is all: no Python changes. `--lang <code>`, the MCP `lang` argument and the language switch in the HTML report pick the new pack up on their own. A key you leave out falls back to English, so a partial translation is fine. A key that does not exist in the English source fails the build.

## Adding a rule

1. Write the rule in `rules/<tool>.yaml`, in English.

```yaml
- id: CC-PERM-005                 # TOOL-AREA-number (three digits)
  tool: claude-code               # if several tools share the key, use tools: [vscode, cursor]
  title: Every shell command allowed without asking (all of Bash)
  severity: high                  # high, medium, low, info
  status: confirmed               # use review if official docs do not confirm it
  docs: {kind: [settings]}        # which config files the rule applies to
  detect: {type: list_match, pointer: /permissions/allow, equals: [Bash], regex: ['Bash\(\s*\*\s*\)']}
  why: One or two sentences on why it is risky
  fix: How to fix it
  incidents: [nx-s1ngularity-2025]   # an ID from data/incidents.yaml
  refs: [https://link.to/official/docs]
```

2. Pick `detect.type` from `equals`, `present`, `list_match`, `file_mode`, `file_exists`, `shell_regex`, `check`. If none fits, write a function in `src/ai_tool_audit/checks/` and connect it with `type: check`, `name: function_name`.
3. If there is a public incident behind the rule, add it to `data/incidents.yaml` with its date, source URL and a one-line summary. **Write only what you have confirmed in the source itself.**
4. Add a case that must be caught to the risky fixture (`make_risky` in `tests/conftest.py`), a case that must not be caught to the safe fixture (`make_safe`), and a test.
5. Add the Korean text to `locales/ko.yaml`: the rule's `title`, `why`, `fix` under `rules`, and the incident's `title`, `summary` under `incidents`. The Korean pack must stay complete; the build fails if anything is missing. If you cannot write Korean, say so in the pull request and a maintainer will add it.
6. Messages built in a check function use `L("server {name}: version not pinned", name=name)`: one whole English sentence with named placeholders, never glued together from pieces. Each such template also needs a line under `messages` in `locales/ko.yaml`.
7. Run `scripts/build_rules.py` to regenerate the JSON and the rule lists. If Korean leaks into English output, `test_english_output_has_no_korean` fails.

## Rules for every change

- The auditor does not change files, does not use the network and does not run other programs. Changes that break this are not accepted.
- Secrets and the home path must never reach the output. Do not write a fake token whole in the source; assemble it (see `tests/conftest.py`).
- A setting that official documentation does not confirm stays `status: review`.
