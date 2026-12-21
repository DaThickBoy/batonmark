# Install the optional task skills

Use a trusted checkout of the matching release and a Python environment with Batonmark on PATH. Read the SKILL.md before copying it. The templates explain commands to an agent and do not install a hook.

From the checkout root, choose the block for your agent. These POSIX commands refuse to overwrite an existing skill.

## Codex

```sh
mkdir -p "$HOME/.agents/skills"
test ! -e "$HOME/.agents/skills/batonmark" && cp -R skills/codex/batonmark "$HOME/.agents/skills/"
```

## Claude Code

```sh
mkdir -p "$HOME/.claude/skills"
test ! -e "$HOME/.claude/skills/batonmark" && cp -R skills/claude/batonmark "$HOME/.claude/skills/"
```

Restart the agent and check that the Batonmark skill appears. Use the verification-only path with a synthetic receipt before recording real work. If using automatic hook closure, avoid also asking the agent to close the same task. To uninstall, remove only the copied batonmark skill directory after checking for local edits.
