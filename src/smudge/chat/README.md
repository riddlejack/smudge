# The chat back end

Python 3.11 standard library only. To use it in another app, copy the folder, delete `adapter.py` and write your own.

1. Write a host: its methods are listed on `Host` in `engine.py`. `adapter.py` is the example.
2. If your migrations do not make the tables, call `store.create(con)` once.
3. `Chat(host, [ClaudeCode(cwd, server), Codex(cwd), Antigravity(cwd, server), *direct(keys_file)])` with one `ToolServer()`. `cwd` is an empty folder.
4. Map your routes to its methods as `api/chat.py` does. Events and shapes are chatkit's `types.ts`.

Traps:
- agy: a bare agent loses our tools unless `session/new` carries `_meta.antigravity.eagerMcpServers`.
- Codex: newer models call tools through `code_mode_host`. Turn it off and every call fails silently.
- Claude Code: use `--no-chrome` and a clean environment, or 20 browser tools join the prompt.
