#!/bin/sh
# One-time setup of the Claude Code plugins this project uses (official method: Anthropic's marketplace).
# .claude/settings.json already enables them for the project; this downloads them on your machine.
# Already-installed plugins are left as they are. Safe to re-run.
#
# Not installed here on purpose (already on the claude.ai account, they sync as <name>@synced):
#   code-review, skill-creator
set -eu
command -v claude >/dev/null 2>&1 || { echo "Claude Code CLI not found: https://code.claude.com/docs"; exit 1; }

# Registers the official marketplace on machines where no interactive session has run yet (no-op otherwise).
claude plugin marketplace list 2>/dev/null | grep -q claude-plugins-official \
  || claude plugin marketplace add anthropics/claude-plugins-official

installed="$(claude plugin list 2>/dev/null || true)"
for p in superpowers code-simplifier playwright context7 github; do
  if printf '%s\n' "$installed" | grep -q "^ *${p}@"; then
    echo "already installed: $p"
  else
    claude plugin install "${p}@claude-plugins-official" --scope project
  fi
done

echo
echo "Still to do yourself:"
echo " - github: export GITHUB_PERSONAL_ACCESS_TOKEN (fine-grained, this repository only) before starting claude"
echo " - playwright MCP: needs Node.js 18+ (it runs 'npx @playwright/mcp@latest')"
echo "Then start claude in this folder, trust it, and run /plugin to check the Installed tab."
