---
title: "Set up HydraDB with your coding agent"
sidebarTitle: "Instructions for your agent"
description: "Install and set up HydraDB in a project with Claude Code, Codex, Cursor or another coding agent. No account or API key needed first."
---

HydraDB gives an app or a coding agent memory and search over documents. This page covers setup from nothing to a first query. You don't need an account or an API key to start: setup can make a claimable database right away, and a person can claim it later to keep it.

Setup uses HydraDB's official tool, [`@hydradb/setup`](https://www.npmjs.com/package/@hydradb/setup). Its source is at https://github.com/hydra-db/hydradb-setup. It needs Node.js 18 or later and runs from the project's folder:

```bash
npx -y @hydradb/setup@latest init -y --agent <id>
npx -y @hydradb/setup@latest doctor
```

After these, the project has a database, a key and the SDK, and the coding agent is connected. [Run a first query](#4-run-a-first-query) then shows it working from code.

## 1. Choose how to start

`init` checks whether this computer is signed in to HydraDB.

| | What happens |
|---|---|
| Signed in already | It uses that account and says which one. There is no question. |
| Not signed in, and the user is there | It stops with one question for the user: try it now without signing up, or use a HydraDB account. Each answer comes with its command. |
| Not signed in, and nobody can answer | A claimable database is the way on: the same command with `--claimable`. The claim link then belongs in the final message to the user. |

If no claimable database is available, setup says so and points to the sign-in instead.

### Claimable HydraDB

A claimable database works at once, with no account. A person claims it later to keep it:

```bash
npx -y @hydradb/setup@latest init -y --agent <id> --claimable
```

- **What it includes:** 30 days, $25 of usage, 1,000 searches a day (100 of them in thinking mode) and one database. Connectors and code search need an owner. Setup prints the current numbers and the exact deadline.
- **Keeping it:** setup prints a claim link. The user opens it, signs in or signs up, and confirms. The database becomes a workspace in their account, with the same data and the same key. What is left of the $25 stays usable until the same date; claiming doesn't start a new credit. After that, the workspace is read-only until it has a plan. Each person gets free credit once: someone who already had theirs, or who signs in with a throwaway email address, keeps the data and the key but not the credit. The claim page says so before they confirm.
- **If nobody claims it:** it is deleted with its data at the deadline, and its key stops working. One that nothing was ever added to is deleted sooner, after 10 days. The test note that `doctor` stores doesn't count. Setup shows both dates.
- **The claim link is for the user,** to see right away in the chat with them, without having to ask for it. Setup prints a short message with the link and the dates, ready to show as it is. Anyone who has the link can claim the database, unless it was made for an email address, so it doesn't belong in code, a commit, a pull request or a log.
- **An email address is optional.** With `--email <address>`, the link is also emailed to the user, in the same words, and only that address can claim the database. Use an address the user gave, not one found on the computer. Without one, setup works the same. `claim --email <address>` adds an address later or corrects it.
- **Before deploying:** an app that runs on an unclaimed database stops working at the deadline, so it is best claimed first.

`status` shows the days left and the link. `claim` makes a new link, and the one before it stops working. It needs only the key in the project's env file, so a lost link can always be replaced while the key is there. Running `init` again keeps the same database.

### Without running commands

An agent that can only make web requests can create a claimable database with one call:

```bash
curl -X POST https://api.hydradb.com/databases/claimable
```

- **Every field and error** is in the API reference: [Create Claimable Database](https://docs.hydradb.com/api-reference/v2/endpoint/create-claimable-database).
- **The name** is `my-first-db`. For another one, send the JSON body `{"database": "<name>"}`.
- **The user's email** is optional, as `{"email": "<address>"}` in the same body. The link is then emailed to them too, and only that address can claim the database.
- **The answer** holds `database`, `api_key`, `claim_url`, `message`, `expires_at`, `delete_if_empty_at` and `limits` at the top level, not inside `data`. `message` is written for the user, with the link and the dates: show it to them as it is. `emailed` says whether the email was sent. The key and the claim link are shown only this once. The limits and the claim link work as described above.
- **The API:** the key goes in `Authorization: Bearer <api_key>`, with `API-Version: 2`. `GET /databases/status?database=<database>` reports `infra.ready_for_ingestion` when the database can take data. The [rules for code that calls the API](https://docs.hydradb.com/llms.txt) cover the rest.
- **MCP:** in apps that let an MCP server have custom headers, the key works on `https://mcp.hydradb.com` with no sign-in: `Authorization: Bearer <api_key>` and `X-HydraDB-Database: <database>`.
- **A new claim link:** [`POST /databases/claimable/link`](https://docs.hydradb.com/api-reference/v2/endpoint/create-claim-link) with the same key, and the link before it stops working. Its body can hold an `email` too. `GET /databases/claimable` shows the deadline, and whether the database is claimed.
- **Errors:** the [error codes](https://docs.hydradb.com/api-reference/v2/error-responses#common-error-codes) include the ones for claimable databases. When a limit is reached, the answer says when the next one can be created and gives a sign-up link: show the user both.

A chat app that can add connectors needs no claimable database: the user adds `https://mcp.hydradb.com`, signs in and approves. The approval page creates a database for someone who has none.

### A HydraDB account

```bash
npx -y @hydradb/setup@latest login
npx -y @hydradb/setup@latest init -y --agent <id>
```

`login` signs the user in one of two ways and picks the right one itself. The user approves once, and the approval is theirs to give.

- **On the user's computer:** it opens a browser window where they sign in or sign up, then approve. There is no code. If `login` exits with code 2, the window is still waiting: once the user has approved, run the same command again. It finishes without opening another window.
- **Where no browser can open, such as a cloud agent or an SSH session:** it prints a link and a short code and exits with code 2. Show the user both. They open the link on any device, their phone included, check that the page shows the same code, and approve. Then run the same command again to finish. The code works for 10 minutes.

Some cloud agents can only reach hosts the user has allowed. Setup needs `docs.hydradb.com`, `dashboard.hydradb.com`, `api.hydradb.com` and the npm registry. If one is blocked, the user adds it in the agent's network settings and starts a new session.

The page picks the user's workspace and creates a database named `my-first-db`. To use another one, add `--workspace <id> --database <name>` to both `login` and `init`.

`login` isn't needed when `HYDRADB_API_KEY` is already set, for example in a cloud agent. Use `init --key-from-env --database <name>` there.

## 2. Set up the project

`init` sets up the folder it runs in:

- **Key:** creates a key for this folder and saves it with the database name in `.env.local` (`.env` for Python). The key is never displayed, and the file is added to `.gitignore`. With `--key-from-env` it uses the existing key and writes no key file.
- **SDK:** installs `@hydradb/sdk` when there is a `package.json`, or `hydradb-sdk` when there is a `pyproject.toml` or `requirements.txt`. In an empty folder there is nothing to install into, so create the project first, for example with `npm init -y`.
- **Coding agent:** connects the agent named by `--agent` to HydraDB. The HydraDB plugin or MCP server doesn't need a separate install.

It prints every change it makes, and leaves other settings as they are.

| Agent | `--agent` |
|---|---|
| Claude Code | `claude-code` |
| Codex | `codex` |
| Cursor | `cursor` |
| VS Code agent mode (GitHub Copilot Chat) | `vscode` |
| GitHub Copilot CLI | `copilot-cli` |
| GitHub Copilot coding agent | `copilot-agent` |
| Windsurf / Devin | `windsurf` |
| Gemini CLI or Antigravity | `gemini` |
| OpenClaw | `openclaw` |
| Anything else (OpenCode, Cline, Roo, Zed, Goose, Amp, Kiro, Warp…) | `generic` |

`init` ends with any steps left for the user. Most agents show a browser page the first time they use HydraDB's tools, where the user approves access. For Codex, that is `codex mcp login hydradb`, run once. With a claimable database there is nothing to approve: the agent uses the folder's key.

## 3. Check it

`doctor` checks the key and the database, then stores a test memory and finds it again. If a check fails, it says what to fix.

## 4. Run a first query

There are three ways to use HydraDB. Pick by where the query comes from:

| Query from | Use | Install |
|---|---|---|
| The app's code | SDK | Done by `init` |
| The coding agent, in chat | HydraDB tools (MCP) | Done by `init`; restart the agent and approve access |
| A terminal or script | CLI (`hydradb`) | Separate, see below |

### From the app's code

Each example stores one memory, waits for it to be indexed, and queries it.

TypeScript or JavaScript: save as `first-query.mjs` and run `node --env-file=.env.local first-query.mjs` (Node.js 20.6 or later).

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

Python: save as `first_query.py`, then run `set -a; . ./.env; set +a; python3 first_query.py`.

```python
import json, os, time
from hydra_db import HydraDB
from hydra_db.helpers import build_string

client = HydraDB(token=os.environ["HYDRADB_API_KEY"])
database = os.environ["HYDRADB_DATABASE"]
collection = "getting_started"

# Store a memory.
saved = client.context.ingest(
    type="memory",
    database=database,
    collection=collection,
    memories=json.dumps([{"text": "Our refund window is 30 days."}]),
)
id = saved.data.results[0].id

# Indexing runs in the background: wait until it is done.
while True:
    status = client.context.status(database=database, collection=collection, ids=[id]).data.statuses[0]
    if status.indexing_status == "completed":
        break
    if status.indexing_status == "errored":
        raise RuntimeError(status.error_message)
    time.sleep(2)

# Query it.
results = client.query(database=database, collection=collection, type="all", query="How long do customers have to ask for a refund?")
print(build_string(results))
```

Both print the stored memory, "Our refund window is 30 days." With `--key-from-env` there is no env file to load: set `HYDRADB_DATABASE` as well, and run the file directly (`node first-query.mjs` or `python3 first_query.py`). Where the agent's traffic goes through a proxy (`HTTPS_PROXY` is set), start Node.js with `NODE_USE_ENV_PROXY=1`, or it won't use the proxy.

If `init` reported that it couldn't install the SDK, install it with `npm install @hydradb/sdk` or `pip install "hydradb-sdk>=2,<3"` (in a virtual environment if the system Python refuses).

For documents, user-level access and more, see the [quickstart](https://docs.hydradb.com/get-started/v2/quickstart) and the [rules for code that calls the API](https://docs.hydradb.com/llms.txt).

### From a terminal

The CLI is optional. Install it as described in the [CLI docs](https://docs.hydradb.com/plugins/cli), not from PyPI, where the version is out of date. With the key file loaded (`set -a; . ./.env.local; set +a`):

```bash
hydradb ingest --text "Our refund window is 30 days." --collection getting_started
hydradb query "How long do customers have to ask for a refund?" --collection getting_started
```

A new memory can take a few seconds to appear in queries.

## If something fails

Run `doctor` again: it explains most errors. The manual steps are at https://dashboard.hydradb.com/welcome. Keys belong in the env file, not in chat, code or a commit.
