---
title: "The HydraDB setup tool"
sidebarTitle: "Setup tool"
description: "Connect a project and a coding agent to HydraDB with one command: what to run, what it changes, and how to undo it."
---

`@hydradb/setup` ([npm](https://www.npmjs.com/package/@hydradb/setup), [source code](https://github.com/hydra-db/hydradb-setup)) saves a HydraDB key in your project, installs the SDK, and connects your coding agent. It prints every change it makes. It needs Node.js 18 or later.

If you only need a database and a key, [one request](https://docs.hydradb.com/agents.md) is enough. To run the open-source graph database yourself, see [its repository](https://github.com/hydra-db/hydradb).

## Run it

Run one of these in your project folder. In an empty folder, run `npm init -y` first, so that the SDK can be installed.

| Your situation | Command |
|---|---|
| You have no account | `npx -y @hydradb/setup@latest init --agent <id> --claimable` |
| You have an account | `npx -y @hydradb/setup@latest login`, then `npx -y @hydradb/setup@latest init -y --agent <id>` |
| The key is in `.env.local` or `.env` | `npx -y @hydradb/setup@latest init -y --agent <id>` |
| The key is in the environment, as in most cloud agents | `npx -y @hydradb/setup@latest init -y --agent <id> --key-from-env --database <name>` |

Without an account, you get a [claimable database](https://docs.hydradb.com/agents.md): it is free, and you keep it by claiming it later. If an agent ran setup for you, it should pass the claim message on to you.

A claimable database is made for one person, so setup asks for your email address: the claim link is emailed to you, and only you can claim the database. Without an address, none is made. HydraDB refuses one that could not receive the link, such as a placeholder or a misspelt domain.

An agent can't be asked at a terminal, so it asks you first and runs setup with `--email <address>`. Run with `-y` and no `--email`, setup makes nothing: it ends with exit code 2 and prints the command to run with your address.

`<id>` is your coding agent. Its link shows what is written, the manual setup, and how to undo it:

| Coding agent | `<id>` |
|---|---|
| [Claude Code](https://docs.hydradb.com/get-started/agents/coding-agents.md#claude-code) | `claude-code` |
| [Codex](https://docs.hydradb.com/get-started/agents/coding-agents.md#codex) | `codex` |
| [Cursor](https://docs.hydradb.com/get-started/agents/coding-agents.md#cursor) | `cursor` |
| [VS Code with GitHub Copilot](https://docs.hydradb.com/get-started/agents/coding-agents.md#vs-code) | `vscode` |
| [GitHub Copilot CLI](https://docs.hydradb.com/get-started/agents/coding-agents.md#copilot-cli) | `copilot-cli` |
| [GitHub Copilot coding agent](https://docs.hydradb.com/get-started/agents/cloud-agents.md) | `copilot-agent` |
| [Windsurf or Devin Desktop](https://docs.hydradb.com/get-started/agents/coding-agents.md#windsurf) | `windsurf` |
| [Gemini CLI](https://docs.hydradb.com/get-started/agents/coding-agents.md#gemini-cli) or [Antigravity](https://docs.hydradb.com/get-started/agents/coding-agents.md#antigravity) | `gemini` |
| [OpenClaw](https://docs.hydradb.com/plugins/openclaw.md) | `openclaw` |
| Any other. It adds a section to `AGENTS.md` and a skill, then prints the MCP settings to paste | `generic` |

Finish any steps that setup prints, then restart the agent. Its HydraDB tools appear.

For tools that don't run commands on your computer, see [cloud agents](https://docs.hydradb.com/get-started/agents/cloud-agents.md), [ChatGPT](https://docs.hydradb.com/get-started/agents/chatgpt.md), [app builders](https://docs.hydradb.com/get-started/agents/app-builders.md) and [other chat apps](https://docs.hydradb.com/plugins/mcp.md).

### Use your HydraDB account

`login` opens your browser, where you sign in or sign up. On a machine without a browser, such as a remote server, it prints a link and a code that you can open on any device within 10 minutes. If the command ends with exit code 2, it is still waiting for you: approve in the browser, then run it again.

Your first database is called `my-first-db`. To use another one, add `--workspace <id> --database <name>` to both commands. The agent asks you once to approve HydraDB in the browser. In Codex, you do that with `codex mcp login hydradb`.

## What it writes

Besides [your agent's settings](https://docs.hydradb.com/get-started/agents/coding-agents.md), `init`:

- writes `HYDRADB_API_KEY` and `HYDRADB_DATABASE` to `.env.local` (`.env` in a Python project) without printing the key, and adds that file to `.gitignore`. With `--key-from-env`, it writes no key;
- writes `.hydradb`, which names the workspace and the database. It has no secret and is safe to commit;
- installs `@hydradb/sdk` or `hydradb-sdk` with your package manager. `--no-sdk` skips this;
- with `--plugin`, for an agent that has a HydraDB plugin, also writes the key and database to `.hydradb-plugin.local.json`, the file those plugins read, and adds it to `.gitignore`. The plugin then saves this project's conversations and Markdown files, and searches HydraDB with each prompt. `"captureMode": "off"`, `"autoIngest": false` and `"autoRecall": false` in that file turn all three off.

With an account, each folder gets its own key, and `login` keeps your sign-in in `~/.hydradb/config.json`. Running `init` again keeps the folder's key.

No agent's MCP settings hold a key. With an account, most agents connect to `https://mcp.hydradb.com`. Without one, they use a local launcher, `npx -y @hydradb/setup@0 mcp`, which reads the folder's key when it starts.

Add `--json` for a machine-readable list of every change.

### What the Claude Code plugin saves

For Claude Code on your own computer, setup also installs the [HydraDB plugin](https://docs.hydradb.com/plugins/claude-code.md). In this project, the plugin saves your conversations and your Markdown files to your database, so that Claude can recall them later. It also sends each prompt you write to your database as a search, to find what is relevant. It does nothing in projects that have no HydraDB key.

It is your choice. If you don't want this, add a file called `.hydradb-plugin.json` to the project before you restart Claude Code:

```json
{ "captureMode": "off", "autoIngest": false, "autoRecall": false }
```

## Check and undo

Each command starts with `npx -y @hydradb/setup@latest`.

| Command | What it does |
|---|---|
| `doctor` | Checks the key and the database, then stores a test memory and finds it again. It says how to fix what is wrong |
| `status` | Shows the database, where the key came from, the connected agents and, if setup created the database, its claim link |
| `claim` | Makes a new claim link. The old one stops working. With `--email <address>`, only that person can claim the database |
| `unlink` | Revokes this folder's key and removes it from the env file. It changes nothing for a database that nobody has claimed: that key stops working when the database is deleted |
| `logout --revoke` | Revokes every folder key that this computer made, then the sign-in |

`unlink` and `logout` don't change your agent's settings. [Coding agents](https://docs.hydradb.com/get-started/agents/coding-agents.md) lists what to remove. To end an agent's MCP sign-in, disconnect it in the dashboard under **Settings**, then **Connected apps**.

## Troubleshooting

Run `doctor` first. It finds most problems.

- **No claimable databases left:** there is a limit on how many can be created in a day. The message says when you can try again, and has a link to sign up instead.
- **Blocked network:** some cloud agents only reach hosts that you allow. Allow `docs.hydradb.com`, `dashboard.hydradb.com`, `api.hydradb.com`, `mcp.hydradb.com` and the npm registry.
- **Behind a proxy:** setup handles it. For your own Node.js scripts, set `NODE_USE_ENV_PROXY=1`.
- **An API error:** look it up in the [error codes](https://docs.hydradb.com/api-reference/v2/error-responses.md).

You can also do the setup by hand, on the [welcome page](https://dashboard.hydradb.com/welcome) of the dashboard.
