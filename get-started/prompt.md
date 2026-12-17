---
title: "Set up HydraDB with your coding agent"
sidebarTitle: "Setup guide"
description: "Go from an empty project to a working HydraDB query. You don't need an account or an API key to start."
---

HydraDB gives your app or coding agent memory, and search over your documents. This guide takes you from nothing to a first query. Run the commands yourself, or let your coding agent run them for you.

You need Node.js 18 or later. You don't need an account: setup can create a **claimable database**, which is free, works right away, and can be moved into an account later.

The commands use HydraDB's official setup tool, `@hydradb/setup` ([npm](https://www.npmjs.com/package/@hydradb/setup), [source code](https://github.com/hydra-db/hydradb-setup)). It prints every change it makes to your project and to your coding agent's settings.

This guide is about the hosted service at hydradb.com. To run the open-source graph database yourself, see [its repository](https://github.com/hydra-db/hydradb).

## 1. Set up your project

In an empty folder, create the project first, for example with `npm init -y`, so that setup can install the HydraDB SDK. Then, in your project folder, run:

```bash
npx -y @hydradb/setup@latest init -y --agent claude-code --claimable
```

Change `claude-code` to the agent you use:

| Coding agent | `--agent` |
|---|---|
| Claude Code | `claude-code` |
| Codex | `codex` |
| Cursor | `cursor` |
| VS Code with GitHub Copilot | `vscode` |
| GitHub Copilot CLI | `copilot-cli` |
| GitHub Copilot coding agent | `copilot-agent` |
| Windsurf or Devin | `windsurf` |
| Gemini CLI or Antigravity | `gemini` |
| OpenClaw | `openclaw` |
| Any other | `generic` |

This creates the database and saves its name and key in `.env.local` (`.env` in a Python project), which it keeps out of git. It also installs the HydraDB SDK and connects your coding agent. If any step is left for you, it is printed at the end.

Then check that everything works:

```bash
npx -y @hydradb/setup@latest doctor
```

### What the Claude Code plugin saves

For Claude Code on your own computer, setup also installs the [HydraDB plugin](https://docs.hydradb.com/plugins/claude-code.md). In this project, the plugin saves your conversations and your Markdown files to your database, so that Claude can recall them later. It also sends each prompt you write to your database as a search, to find what is relevant. It does nothing in projects that have no HydraDB key.

It is your choice. If you don't want this, add a file called `.hydradb-plugin.json` to the project before you restart Claude Code:

```json
{ "captureMode": "off", "autoIngest": false, "autoRecall": false }
```

### Use your HydraDB account instead

Sign in first, then run `init` without `--claimable`:

```bash
npx -y @hydradb/setup@latest login
npx -y @hydradb/setup@latest init -y --agent claude-code
```

`login` opens your browser, where you sign in or sign up. On a machine without a browser, such as a remote server, it prints a link and a code that you can open on any device within 10 minutes. If the command ends with exit code 2, it is still waiting for you: approve in the browser, then run it again.

Your first database is called `my-first-db`. To use another one, add `--workspace <id> --database <name>` to both commands.

### Use a key you already have

Cloud agents usually get their key from the environment. `login` isn't needed when `HYDRADB_API_KEY` is already set:

```bash
npx -y @hydradb/setup@latest init -y --agent claude-code --key-from-env --database <name>
```

### Set up without a terminal

- **In a chat app** that supports connectors, such as Claude or ChatGPT, add `https://mcp.hydradb.com` as a connector and sign in. You can create a database on the approval page.
- **With web requests only,** [create a claimable database through the API](https://docs.hydradb.com/api-reference/v2/endpoint/create-claimable-database.md). It takes one request and no key.

## 2. Keep your database

A claimable database is deleted after 30 days, or after 10 days if you never add anything to it. The test that `doctor` runs doesn't count as adding something.

To keep it, open the claim link that setup prints, and sign in. Your data and your key stay the same. If an agent ran setup for you, you may not have seen that output, so the agent should pass the whole message on to you. If the agent has nowhere to save the key, claim the database right away.

**Lost the link?** Run this in the project folder to see it again, with the days you have left:

```bash
npx -y @hydradb/setup@latest status
```

If there is no link to show, run the same command with `claim` instead of `status`. You get a new link, and the old one stops working. If you created the database through the API, there is no project folder: [request a new link](https://docs.hydradb.com/api-reference/v2/endpoint/create-claim-link.md) with your API key instead. Without the link and the key, there is no way to get the database back.

**Make it yours only.** Anyone who has the link can claim the database, so keep it out of code and commits, like the key. If you add `--email <your address>` to `init` or `claim`, only you can claim it, and the link is emailed to you too.

You start with $25 of usage. After you claim the database, you can use what is left until the original 30 days are over. Then the database becomes read-only until you choose a plan. See [all limits](https://docs.hydradb.com/api-reference/v2/endpoint/create-claimable-database.md#limits).

## 3. Run your first query

This example stores one memory and finds it again. It needs the HydraDB SDK: if setup couldn't install it, run `npm install @hydradb/sdk`. Save the example as `first-query.mjs`:

```js
import { HydraDBClient } from "@hydradb/sdk";
import { buildString } from "@hydradb/sdk/helpers";

const client = new HydraDBClient({ token: process.env.HYDRADB_API_KEY });
const database = process.env.HYDRADB_DATABASE;
const collection = "getting_started";

// Store a memory.
const saved = await client.context.ingest({
  type: "memory",
  database,
  collection,
  memories: JSON.stringify([{ text: "Our refund window is 30 days." }]),
});
const id = saved.data.results[0].id;

// Indexing runs in the background: wait until it is done.
for (;;) {
  const { data } = await client.context.status({ database, collection, ids: [id] });
  const { indexingStatus, errorMessage } = data.statuses[0];
  if (indexingStatus === "completed") break;
  if (indexingStatus === "errored") throw new Error(errorMessage);
  await new Promise((resolve) => setTimeout(resolve, 2000));
}

// Query it.
const results = await client.query({ database, collection, type: "all", query: "How long do customers have to ask for a refund?" });
console.log(buildString(results));
```

Run it with Node.js 20.6 or later:

```bash
node --env-file=.env.local first-query.mjs
```

It prints the memory that it stored: "Our refund window is 30 days." If your key comes from the environment, set `HYDRADB_DATABASE` too and leave out `--env-file`.

For Python, and for searching documents, continue with the [quickstart](https://docs.hydradb.com/get-started/v2/quickstart.md). You already have a database, so skip the step that creates one. In Python, load the key first with `set -a; . ./.env; set +a`.

Your coding agent can use HydraDB too. Finish any steps that setup printed, then restart the agent, and its HydraDB tools appear. Windsurf gets them after you claim the database and run `init` again. If you use an account, approve the access once when it asks. In Codex, you do that with `codex mcp login hydradb`.

## Troubleshooting

Run `doctor` first. It finds most problems and says how to fix them.

- **No claimable databases left:** there is a limit on how many can be created in a day. The message says when you can try again, and has a link to sign up instead.
- **Blocked network:** some cloud agents only reach hosts that you allow. Allow `docs.hydradb.com`, `dashboard.hydradb.com`, `api.hydradb.com`, `mcp.hydradb.com` and the npm registry.
- **Behind a proxy:** setup handles it. For your own Node.js scripts, set `NODE_USE_ENV_PROXY=1`.
- **An API error:** look it up in the [error codes](https://docs.hydradb.com/api-reference/v2/error-responses.md).

You can also do the setup by hand, on the [welcome page](https://dashboard.hydradb.com/welcome) of the dashboard.
