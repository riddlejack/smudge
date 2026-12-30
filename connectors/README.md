# Connectors

**Inside other apps.** The app's Sources page has the steps for this computer. From a terminal: `smudge connect steps`.

| App | How | Draws cards | Where |
|---|---|---|---|
| Claude app | `.mcpb` file from Sources | yes | this computer |
| Claude Code | one command, or the plugin below | no, text | this computer |
| Codex, ChatGPT desktop app | one command or Settings, MCP servers | no, text | this computer |

claude.ai, chatgpt.com and the phone apps need a server with a public address and sign-in. That is not built.
Your chats stay in those apps. What comes here is your answers and what you learned.

**Claude Code plugin** (the connector and the skills): type `/plugin install smudge --marketplace riddlejack/smudge` in Claude Code. It needs `uv`. Use this or the one command, not both.

**Release file.** `smudge connect bundle smudge.mcpb`

**The card** is `web/card`. After changing it or chatkit: `cd web && npx vite build -c card/vite.config.ts`. Keep it under 1 MB.

**Prep sites.** Most need no connector: see [docs/IMPORT.md](../docs/IMPORT.md). `browser` is the optional extension. For a site with an export or an API you may use, `sites/example` is a made-up site. Copy the folder, change `site.json` and `connector.py`, then:

```sh
smudge connect site check my-site    # shows what it would add
smudge connect site pull my-site     # adds it
```

A connector sends results only: which question, right or wrong, how long. Question text is refused by the code. It reads from the student's own account and never answers or marks anything there. Check the site's terms before you share one.
