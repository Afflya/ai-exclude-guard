# AI Exclude Guard

A lightweight global plugin for **Google Antigravity** that enforces project-level `.aiexclude` files using `.gitignore`-style matching rules, interactive approval prompts (`ask` / `force_ask`), and alternative file redirect hints (`->`).

When installed, the plugin runs as a `PreToolUse` hook before `read_file` and `view_file` tool calls:
- If the active workspace contains a `.aiexclude` file, matching files are denied, gated behind an approval prompt, or redirected to an alternative file (e.g., an interface/API file).
- If a workspace does **not** have a `.aiexclude` file, all reads are allowed immediately.
- **Zero token overhead** on allowed reads — the hook runs locally outside the LLM context and uses only the Python standard library (no external dependencies).

## Requirements

- Google Antigravity
- Python 3 (`python3` available in `PATH`)

## Installation

### Option 1: Clone directly into the Antigravity plugins directory (recommended)

```bash
git clone https://github.com/Afflya/ai-exclude-guard.git ~/.gemini/config/plugins/aiexclude-guard
```

### Option 2: Symlink from an existing local clone

If you want to keep the repository in your projects folder and pull updates there:

```bash
mkdir -p ~/.gemini/config/plugins
ln -s /path/to/ai-exclude-guard ~/.gemini/config/plugins/aiexclude-guard
```

Antigravity automatically discovers plugins placed in `~/.gemini/config/plugins/`. You can enable or disable **AI Exclude Guard** at any time in Antigravity under **Settings → Plugins**.

## Usage

Create a `.aiexclude` file in the root of any project where you want to control agent file reads:

```gitignore
# Hard deny (block reads immediately)
setup.go
/config.go
*.env
*.key
secrets/
/internal/private/
**/keys/*.pem

# Ask for user approval before reading (respects "Always Allow" cache)
ask: database.go
ask: config/*.yaml

# Always ask for approval (ignores "Always Allow" cache)
force_ask: .env.production

# Deny implementation and redirect the agent to an interface/doc file
setup.go -> setup_interface.go
internal/auth/*.go -> docs/auth_api.md

# Exceptions / re-allow (last matching rule wins)
!secrets/public.txt
```

## Supported Pattern Syntax

| Pattern | Behavior |
| :--- | :--- |
| `file.txt` | Deny `file.txt` at any depth |
| `/file.txt` | Deny `file.txt` only at the repository root |
| `*.env` | Deny any file ending in `.env` |
| `dir/` | Deny all files inside `dir/` at any depth |
| `/dir/` | Deny all files inside `dir/` only at the repository root |
| `**/keys/*.pem` | Deny `.pem` files inside any `keys/` directory |
| `ask: <pattern>` | Prompt the user for permission before reading (respects cached approvals) |
| `force_ask: <pattern>` | Always prompt the user for permission before reading |
| `<pattern> -> <target>` | Deny reading and instruct the agent to read `<target>` instead |
| `!<pattern>` | Re-allow a previously matched path (last match wins) |
| `# comment` | Ignored comment line |

## Note on Terminal Commands

This hook guards the `read_file` and `view_file` tools. If you are protecting sensitive secrets, ensure your terminal permissions/sandbox also restrict shell commands (such as `cat` or `grep`) from reading those files.
