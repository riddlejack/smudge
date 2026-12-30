---
name: set-up
description: Install Smudge for someone and connect it to the AI apps they use. Use when asked to set up, install, fix or connect Smudge, or to start studying for the LSAT, GRE, GMAT, SAT or ACT with it.
---

# Set up Smudge

You run the commands. The person only answers questions and looks at the result. Records go in `~/.smudge` on their computer. Never ask for a prep site password.

**If you already have Smudge's `start` and `show` tools,** the plugin is installed and steps 1 to 5 are done. Ask which test they are taking and when, call `start` with it, then `show`. Call `start` with `page: true` to open the app in their browser: it starts the app if it is not running. Do not install anything.

1. **uv.** Run `uv --version`. If it is missing, tell them it is a small free tool that runs Python programs, then install it: macOS and Linux `curl -LsSf https://astral.sh/uv/install.sh | sh`, Windows `powershell -c "irm https://astral.sh/uv/install.ps1 | iex"`. Nothing else is needed, not even Python. If they have the plugin and its tools were missing, this is why. Once uv is in, they open a new terminal window and start Claude Code again, and you can skip the other steps.
2. **Start it** in the background, so it keeps running after your turn:
   ```sh
   uvx --from https://github.com/riddlejack/smudge/archive/refs/heads/main.tar.gz smudge
   ```
   It prints its address, usually http://127.0.0.1:8765, and opens the browser. Check with `curl -s <address>/api/health`.
3. **First run is theirs.** They pick a test, a date and where they are. Three taps, in the page. Do not fill it in for them unless they ask.
4. **Connect their apps.** `curl -s <address>/api/connect` lists each app, whether it is on this computer, and the exact command. Ask which they use, then run that command as printed. For the Claude app, save `<address>/api/connect/claude-desktop/file` as `smudge.mcpb` and open it; they press Install. Do not edit an app's settings file by hand.
5. **Prove it.** In Claude Code `claude mcp list`, in Codex `codex mcp list`. Then they open a new chat and type "quiz me". `last_used_at` in `/api/connect` is set once an app has really called.

Then ask what they have already: a results file goes to the `import-session` skill, a prep site to `add-site`, nothing yet is fine.

Say plainly: this works on this computer only, not on claude.ai, chatgpt.com or a phone. Their chats stay in those apps; answers and what they learned come here.

| Trouble | Do |
|---|---|
| Port in use | It picks another and prints it |
| An app says the server failed | Run the command after `--` yourself. Its error is on stderr |
| "No test is chosen yet" | Ask which test, then call `start` with it, or they pick it in the page |
| To remove it | `claude mcp remove --scope user smudge`, `codex mcp remove smudge`. Ask before you delete `~/.smudge`: it is their record |
