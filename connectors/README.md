# Connectors

**Inside other apps.** The app's Sources page has the steps for this computer. From a terminal: `smudge connect steps`.

| App | How | Draws cards | Where |
|---|---|---|---|
| Claude app | `.mcpb` file from Sources | yes | this computer |
| Claude Code | one command, or the plugin below | no, text | this computer |
| ChatGPT desktop app, Codex | the plugin below, or one command | no, text | this computer |
| Gemini, in Google's Antigravity app or CLI | the plugin below, or one command | no, text | this computer |

claude.ai, chatgpt.com, gemini.google.com and the phone apps need a server with a public address and sign-in. That is not built.
Your chats stay in those apps. What comes here is your answers and what you learned.

**The plugin** is the connector and the skills together, and this repository is it. It needs nothing installed first: `plugin/start` looks for uv or Python 3.11, and if there is neither it fetches uv for Smudge alone into `~/.smudge/tools`. Use the plugin or the one command, not both.

| App | Add it |
|---|---|
| Any of them | Paste into a new chat: `Set up Smudge for me. Read https://raw.githubusercontent.com/riddlejack/smudge/main/skills/set-up/SKILL.md and follow it.` |
| Claude Code | `/plugin install smudge --marketplace riddlejack/smudge` |
| Codex | `codex plugin marketplace add riddlejack/smudge`, then `codex plugin add smudge@smudge` |
| Antigravity | `agy plugin install https://github.com/riddlejack/smudge` |

`plugin.json` and `mcp.json` are the shared plugin format ChatGPT and Codex read, `mcp_config.json` is Antigravity's, and `.claude-plugin` is Claude Code's. All three start the same file.

**Release file.** `smudge connect bundle smudge.mcpb`

**The card** is `web/card`. After changing it or chatkit: `cd web && npx vite build -c card/vite.config.ts`. Keep it under 1 MB.

**Prep sites.** Most need no connector: see [docs/IMPORT.md](../docs/IMPORT.md). `browser` is the optional extension. For a site with an export or an API you may use, `sites/example` is a made-up site. Copy the folder, change `site.json` and `connector.py`, then:

```sh
smudge connect site check my-site    # shows what it would add
smudge connect site pull my-site     # adds it
```

A connector sends results only: which question, right or wrong, how long. Question text is refused by the code. It reads from the student's own account and never answers or marks anything there. Check the site's terms before you share one.
