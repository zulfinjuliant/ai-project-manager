# Installing on other agents

The skill is a standard `SKILL.md` folder. Paths below come from each tool's documentation as read in December 2026. These tools change often; check their current documentation if a skill does not appear.

Unzip `ai-project-manager.zip`, then run from the folder that contains `ai-project-manager/`:

```
python ai-project-manager/scripts/install.py --tool TOOL
```

Add `--project PATH` to install for one project, `--dry-run` to preview, `--force` to update. Use `python3` where `python` is not available.

| Tool | TOOL | User folder | Project folder | Call it |
|---|---|---|---|---|
| Claude (web, desktop) | no script | upload the ZIP in Customize > Skills | - | ask in chat |
| Claude Code | claude-code | ~/.claude/skills | .claude/skills | /ai-project-manager |
| OpenAI Codex | codex | ~/.agents/skills | .agents/skills | `$` or `/skills` |
| Cursor | cursor | ~/.agents/skills | .agents/skills | ask in chat |
| Grok Build | grok | ~/.agents/skills | .agents/skills | /ai-project-manager |
| OpenCode | opencode | ~/.agents/skills | .agents/skills | ask in chat |
| GitHub Copilot | copilot | ~/.agents/skills | .agents/skills | ask in agent mode |
| OpenClaw | openclaw | ~/.agents/skills | .agents/skills in the workspace | ask in chat |
| Windsurf (Devin Desktop) | windsurf | ~/.agents/skills | .agents/skills | /ai-project-manager |
| Qoder | qoder | ~/.qoder/skills | .qoder/skills | /ai-project-manager |

All tools at once: `--tool all` writes three copies. Some tools also read `~/.claude/skills`, so they may list the skill twice; install only for the tools you use.

OpenClaw can also install it itself: `openclaw skills install ./ai-project-manager --global`.

GitHub Copilot cloud agent works on a repository: use `--project` and commit `.agents/skills/`.

Remove: delete the `ai-project-manager` folder from the location above.

## Differences between tools
- The 18 `/project-*` plugin commands are for Claude hosts. Elsewhere, type the command text or ask in plain words.
- Scripts need Python 3.9+ and permission to run commands. DOCX, PDF and Excel need `python-docx`, `reportlab` and `openpyxl`.
- Review any skill's scripts before allowing an agent to run them.
