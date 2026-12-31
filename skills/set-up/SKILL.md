---
name: set-up
description: Install Smudge for someone and connect it to the AI apps they use. Use when asked to set up, install, fix or connect Smudge. To practise once it is installed, use quiz-me.
---

# Set up Smudge

You run the commands. The person only answers questions and looks at the result. Records go in `~/.smudge` on their computer. Never ask for a prep site password.

**If you already have Smudge's `start` and `show` tools,** the plugin is installed and steps 1 to 5 are done. Ask which test they are taking and when, call `start` with it, then `show`. Call `start` with `page: true` to open the app in their browser: it starts the app if it is not running. Do not install anything.

**If you are running inside ChatGPT, Codex, Claude Code or Antigravity,** add Smudge to that app as a plugin. It needs nothing else: no uv, no Python, no git. Run the lines for the app you are in, as they are. They download Smudge and add it. Nothing already set up is changed.

```sh
# ChatGPT desktop app or Codex, on a Mac. On Windows or with codex already on the path, use `codex` for $CODEX.
mkdir -p ~/.smudge/plugin && curl -LsSf https://github.com/riddlejack/smudge/archive/refs/heads/main.tar.gz | tar xz --strip-components 1 -C ~/.smudge/plugin
CODEX=$(command -v codex || echo /Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex)
"$CODEX" plugin marketplace add ~/.smudge/plugin && "$CODEX" plugin add smudge@smudge
```

```sh
# Antigravity (Gemini), app or CLI
mkdir -p ~/.gemini/config/plugins/smudge && curl -LsSf https://github.com/riddlejack/smudge/archive/refs/heads/main.tar.gz | tar xz --strip-components 1 -C ~/.gemini/config/plugins/smudge
```

On Windows, in PowerShell, with `$to` set to `"$HOME\.smudge\plugin"` for ChatGPT and Codex (then the same two `codex plugin` commands) or `"$HOME\.gemini\config\plugins\smudge"` for Antigravity:

```powershell
mkdir $to -Force; curl.exe -LsSf https://github.com/riddlejack/smudge/archive/refs/heads/main.tar.gz -o "$env:TEMP\smudge.tgz"; tar.exe xzf "$env:TEMP\smudge.tgz" --strip-components 1 -C $to
```

Claude Code: they type `/plugin install smudge --marketplace riddlejack/smudge` themselves.

Then they quit the app fully, open it again, start a new chat and type "quiz me with Smudge". The app asks once if Smudge may be used: they allow it. The very first start fetches a small tool into `~/.smudge/tools` and can take half a minute. If Smudge's tools are not there yet, a second new chat has them. Stop here unless they want the app on its own as well.

**To run the app on its own,** go on:

1. **uv.** Run `uv --version`. If it is missing, tell them it is a small free tool that runs Python programs, then install it: macOS and Linux `curl -LsSf https://astral.sh/uv/install.sh | sh`, Windows `powershell -c "irm https://astral.sh/uv/install.ps1 | iex"`. Nothing else is needed, not even Python.
2. **Start it** in the background, so it keeps running after your turn:
   ```sh
   uvx --from https://github.com/riddlejack/smudge/archive/refs/heads/main.tar.gz smudge
   ```
   It prints its address, usually http://127.0.0.1:8765, and opens the browser. Check with `curl -s <address>/api/health`.
3. **First run is theirs.** They pick a test, a date and where they are. Three taps, in the page. Do not fill it in for them unless they ask.
4. **Connect their apps.** `curl -s <address>/api/connect` lists each app, whether it is on this computer, and the exact command. Ask which they use, then run that command as printed. For the Claude app, save `<address>/api/connect/claude-desktop/file` as `smudge.mcpb` and open it; they press Install. Do not edit an app's settings file by hand.
5. **Prove it.** In Claude Code `claude mcp list`, in Codex `codex mcp list`. Then they open a new chat and type "quiz me". `last_used_at` in `/api/connect` is set once an app has really called.

Then ask what they have already: a results file goes to the `import-session` skill, a prep site to `add-site`, nothing yet is fine.

Say plainly: this works on this computer only, in the desktop apps, not on claude.ai, chatgpt.com, gemini.google.com or a phone. Their chats stay in those apps; answers and what they learned come here.

| Trouble | Do |
|---|---|
| Port in use | It picks another and prints it |
| An app says the server failed | Run the command after `--` yourself. Its error is on stderr |
| "No test is chosen yet" | Ask which test, then call `start` with it, or they pick it in the page |
| The plugin's tools never show up | Read `~/.smudge/tools/first-start.log` |
| To remove the plugin | ChatGPT and Codex: `codex plugin remove smudge@smudge`. Antigravity: Plugins, Installed, or `agy plugin uninstall smudge`. Claude Code: `/plugin` |
| To remove a connected app | `claude mcp remove --scope user smudge`, `codex mcp remove smudge`. Ask before you delete `~/.smudge`: it is their record |
