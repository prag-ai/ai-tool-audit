# Rules

> This file is generated from `rules/*.yaml` by `scripts/build_rules.py`. Do not edit it by hand.

72 rules. Severity: **High** code runs without human approval or a secret is exposed · **Medium** widens the attack surface · **Low** a recommendation is not applied · **Info** inventory. `needs review` marks a rule that could not be confirmed against official documentation, so it is reported only as "needs review". `enterprise` rules run only with `--enterprise`.

## Claude Code

| ID | Severity | Rule | Incident |
|---|---|---|---|
| `CC-PERM-001` | High | Permission mode that runs everything without asking (bypassPermissions) | - |
| `CC-PERM-002` | High | Repository settings contain bypassPermissions | [Claude Code trust dialog skipped (CVE-2026-33068)](https://github.com/advisories/GHSA-mmgp-wc2j-qcv7) |
| `CC-PERM-003` | Medium | Bypass-mode confirmation is skipped (bypass mode has been used) | - |
| `CC-PERM-004` | High | Shell startup file or alias disables permission checks | [Nx "s1ngularity" supply-chain attack](https://github.com/nrwl/nx/security/advisories/GHSA-cxm3-wv7p-598c) |
| `CC-PERM-005` | High | Every shell command is allowed without asking (Bash wildcard) | [Nx "s1ngularity" supply-chain attack](https://github.com/nrwl/nx/security/advisories/GHSA-cxm3-wv7p-598c) |
| `CC-PERM-006` | Medium | All URLs or all tools of an MCP server are allowed | - |
| `CC-MCP-001` | High | All repository MCP servers are approved without asking (enableAllProjectMcpServers) | [Claude Code project-file RCE and key theft (Check Point)](https://research.checkpoint.com/2026/rce-and-api-token-exfiltration-through-claude-code-project-files-cve-2025-59536/) |
| `CC-HOOK-001` | Medium | Repository settings contain hooks (auto-run commands) | [Claude Code project-file RCE and key theft (Check Point)](https://research.checkpoint.com/2026/rce-and-api-token-exfiltration-through-claude-code-project-files-cve-2025-59536/) |
| `CC-HOOK-002` | High | HTTP hook sends data out with no URL restriction | - |
| `CC-HOOK-003` | Medium | Repository settings contain auto-run command keys (apiKeyHelper, etc.) | - |
| `CC-SEC-001` | Medium | Secret written directly in a settings env block | [Malicious @bitwarden/cli 2026.4.0](https://research.jfrog.com/post/bitwarden-cli-hijack/) |
| `CC-SEC-003` | High | Login credential file permissions are too broad | - |
| `CC-SEC-004` | Low | On macOS, credentials are stored in a file instead of the Keychain | - |
| `CC-SEC-006` | High | Repository settings change the API endpoint (ANTHROPIC_BASE_URL) | [Claude Code project-file RCE and key theft (Check Point)](https://research.checkpoint.com/2026/rce-and-api-token-exfiltration-through-claude-code-project-files-cve-2025-59536/) |
| `CC-MGMT-002` | Medium · enterprise | Managed settings lack the key lock-down options | - |

## Claude Desktop

| ID | Severity | Rule | Incident |
|---|---|---|---|
| `CD-MGMT-001` | Medium · needs review · enterprise | No Claude Desktop enterprise policy, or extensions can still open local MCP | - |

## OpenAI Codex CLI

| ID | Severity | Rule | Incident |
|---|---|---|---|
| `CX-PERM-001` | High | Runs with full access and no sandbox (danger-full-access) | - |
| `CX-PERM-002` | High | Never asks for approval (approval_policy = never) | - |
| `CX-PERM-003` | High | Shell startup file or alias disables approvals and the sandbox | [Nx "s1ngularity" supply-chain attack](https://github.com/nrwl/nx/security/advisories/GHSA-cxm3-wv7p-598c) |
| `CX-PERM-004` | Medium | Network allowed inside the sandbox | - |
| `CX-PERM-005` | Low | Removed or deprecated approval policy value | - |
| `CX-PERM-007` | Low | Full-access warning is hidden | - |
| `CX-MCP-001` | Medium · needs review | MCP tool approval mode is not prompt (ask every time) | - |
| `CX-HOOK-001` | High | Shell startup file or alias skips hook trust checks | - |
| `CX-HOOK-002` | Medium | A trusted project contains hooks | [Codex CLI command execution via project config (CVE-2025-61260)](https://github.com/advisories/GHSA-xrxf-jgv3-qmrm) |
| `CX-HOOK-003` | Info | Notification command (notify) is configured | - |
| `CX-SEC-001` | High | Login token file (auth.json) permissions are too broad | - |
| `CX-SEC-002` | Medium | Credentials are configured to be stored in a plaintext file | - |
| `CX-SEC-003` | High | Model provider token written in the config file (experimental_bearer_token) | - |
| `CX-SEC-004` | Medium · needs review | Shell environment variables may be passed to commands the model runs | - |
| `CX-MGMT-001` | Medium · enterprise | No enterprise requirements (requirements.toml) | - |

## Common (MCP, shell startup files, versions)

| ID | Severity | Rule | Incident |
|---|---|---|---|
| `ALL-MCP-001` | High | Secret written directly in an MCP server config | [Malicious @bitwarden/cli 2026.4.0](https://research.jfrog.com/post/bitwarden-cli-hijack/) |
| `ALL-MCP-002` | Medium | MCP server runs without a pinned version (npx, uvx, …) | [Malicious postmark-mcp update](https://osv.dev/vulnerability/MAL-2025-47604) |
| `ALL-MCP-004` | Medium | Remote MCP server over unencrypted http | [mcp-remote remote code execution (CVE-2025-6514)](https://github.com/advisories/GHSA-6xpm-ggf7-wc3p) |
| `ALL-SEC-001` | Medium | AI service API key in plaintext in a shell startup file | [Nx "s1ngularity" supply-chain attack](https://github.com/nrwl/nx/security/advisories/GHSA-cxm3-wv7p-598c) |
| `ALL-SEC-003` | High | Token in a known format found in AI tool config or shell startup files | [Malicious @bitwarden/cli 2026.4.0](https://research.jfrog.com/post/bitwarden-cli-hijack/) |
| `ALL-MCP-005` | Medium | Filesystem MCP server can access the root or entire home directory | - |
| `ALL-MCP-006` | Medium | Repository ships an MCP server | [Cursor MCPoison (CVE-2025-54136)](https://github.com/cursor/cursor/security/advisories/GHSA-24mc-g4xr-4395), [Codex CLI command execution via project config (CVE-2025-61260)](https://github.com/advisories/GHSA-xrxf-jgv3-qmrm) |
| `ALL-VER-001` | High | Using a version with a published security advisory | - |
| `ALL-BASE-001` | Medium | MCP server added or changed since the baseline | [SANDWORM_MODE npm worm](https://endorlabs.com/learn/sandworm-mode-dissecting-a-multi-stage-npm-supply-chain-attack) |

## VS Code·Cursor

| ID | Severity | Rule | Incident |
|---|---|---|---|
| `VSC-PERM-001` | High | All AI tools are auto-approved (chat.tools.global.autoApprove) | [GitHub Copilot / VS Code remote code execution (CVE-2025-53773)](https://msrc.microsoft.com/update-guide/vulnerability/CVE-2025-53773) |
| `VSC-PERM-002` | High | Terminal auto-approval includes a general runner, a catch-all pattern or a risky command | - |
| `VSC-PERM-004` | Medium | Default terminal deny rules are ignored | - |
| `VSC-PERM-005` | Medium | All file edits are auto-approved | [GitHub Copilot / VS Code remote code execution (CVE-2025-53773)](https://msrc.microsoft.com/update-guide/vulnerability/CVE-2025-53773) |
| `VSC-PERM-006` | Medium | All URLs are auto-approved | - |
| `VSC-PERM-007` | High · needs review | Agent default permission level is an allow-all variant | - |
| `VSC-PERM-008` | Medium | Terminal confirmation prompts are answered automatically | - |
| `VSC-WS-001` | Medium | Repository settings change AI or auto-run keys | - |
| `VSC-TRUST-001` | High | Workspace trust (Restricted Mode) is disabled | [Cursor ships with workspace trust off (Oasis Security)](https://www.oasis.security/blog/cursor-security-flaw) |
| `VSC-TRUST-002` | Low | Untrusted single files open in a trusted window without asking | - |
| `VSC-TASK-001` | Medium | Automatic tasks run on folder open without asking (task.allowAutomaticTasks = on) | [Cursor ships with workspace trust off (Oasis Security)](https://www.oasis.security/blog/cursor-security-flaw) |
| `VSC-TASK-002` | Medium | Repository task runs when the folder is opened (runOn = folderOpen) | [Cursor ships with workspace trust off (Oasis Security)](https://www.oasis.security/blog/cursor-security-flaw) |
| `VSC-MCP-003` | Low | MCP discovery from other tools is on (chat.mcp.discovery.enabled) | - |
| `VSC-EXT-001` | Medium | An archived (discontinued) AI extension is installed | - |
| `VSC-EXT-002` | High | Amazon Q extension 1.84.0 with a malicious prompt is installed | [Malicious prompt in Amazon Q Developer VS Code extension 1.84.0](https://aws.amazon.com/security/security-bulletins/AWS-2025-015/) |

## Cursor

| ID | Severity | Rule | Incident |
|---|---|---|---|
| `CUR-TRUST-001` | High · needs review | Workspace trust is not turned on in Cursor | [Cursor ships with workspace trust off (Oasis Security)](https://www.oasis.security/blog/cursor-security-flaw) |
| `CUR-PERM-001` | High | Broad allow rules in Cursor CLI permissions | - |
| `CUR-PERM-002` | Medium | Repository ships auto-run review instructions (.cursor/permissions.json) | - |
| `CUR-SBX-001` | Medium | Repository sandbox settings extend reads to sensitive folders | - |

## Google Gemini CLI

| ID | Severity | Rule | Incident |
|---|---|---|---|
| `GM-PERM-001` | High | Shell startup file or alias auto-approves every tool (--yolo) | [Nx "s1ngularity" supply-chain attack](https://github.com/nrwl/nx/security/advisories/GHSA-cxm3-wv7p-598c) |
| `GM-PERM-002` | Low | Default approval mode auto-approves edits (auto_edit) | - |
| `GM-PERM-003` | High | Every shell command is allowed without confirmation (run_shell_command wildcard) | [Gemini CLI allow-list bypass (Tracebit)](https://tracebit.com/blog/code-exec-deception-gemini-ai-cli-hijack) |
| `GM-PERM-004` | High | Folder trust is disabled | [Gemini CLI automatic folder trust (CVE-2026-12537)](https://github.com/advisories/GHSA-wpqr-6v78-jr5g) |
| `GM-PERM-006` | Low | Permanent tool approval (allow for all future sessions) is on | - |
| `GM-SBX-001` | Medium | Network allowed inside the sandbox | - |
| `GM-MCP-001` | High | All tool confirmations skipped for an MCP server (trust = true) | - |
| `GM-MCP-002` | Low | MCP server name contains an underscore (_) | - |
| `GM-HOOK-001` | Medium | Repository settings contain hooks (auto-run commands) | - |
| `GM-SEC-001` | Medium | API key in plaintext in the repository's .gemini/.env | [Gemini CLI automatic folder trust (CVE-2026-12537)](https://github.com/advisories/GHSA-wpqr-6v78-jr5g) |
| `GM-SEC-003` | Medium | MCP OAuth token file permissions are too broad | - |
| `GM-MGMT-001` | Medium · enterprise | System settings do not block YOLO mode | - |
| `GM-MGMT-002` | Medium | An environment variable overrides the system settings path | - |
