# OwnerEval for Red V3

Unzip into a directory containing `ownereval/`, then add that parent directory using `[p]addpath /absolute/path` and `[p]load ownereval`. Alternatively place `ownereval/` in your existing cog repository. If Red's Dev cog is loaded, unload it first to avoid an eval command name conflict.

Examples: `[p]eval 2 + 2`, `[p]eval print(bot.user)`, `[p]eval return len(bot.guilds)`.

Supports Python expressions, multiline code, imports, await, explicit return, a previous-result variable `_`, syntax errors and tracebacks. Direct print calls are captured; output from other libraries and subprocesses is not automatically captured. Output is delivered in the channel where the command was invoked, including DMs if invoked there. Anyone with access to that channel can read the output. Avoid evaluating secrets or sensitive data in shared channels. Long output is attached as a text file. The source command remains visible in the channel in which it was invoked. Only Red's configured bot owners can run this command. No extra dependencies beyond Red.

WARNING: This is arbitrary Python execution with the bot process's permissions, not a sandbox. Keep the bot on an unprivileged OS account. A cooperative timeout cannot stop blocking synchronous code, CPU loops, or detached tasks. Never evaluate code from untrusted sources. Token redaction is best-effort, not a general secret filter.
