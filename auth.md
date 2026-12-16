---
title: "How an agent gets access to HydraDB"
description: "Start without an account on a temporary database that a person claims later, or connect a HydraDB account."
---

HydraDB is memory and search over documents for apps and agents. An agent can start in one of two ways.

| | Without an account | With a HydraDB account |
|---|---|---|
| Person needed to start | No | Yes, to approve a sign-in once |
| How | `npx -y @hydradb/setup@latest init -y --agent <id> --temporary` | `npx -y @hydradb/setup@latest login`, then `init -y --agent <id>` |
| Result | A temporary database and its key | A key for the project in the person's workspace |
| Lasts | Until its deadline, or 10 days if nothing is added to it, unless a person claims it | Until the key is revoked |

When a person is there, the choice is theirs. `init` without `--temporary` prints the question to ask. The [setup guide](https://docs.hydradb.com/get-started/prompt.md) lists every `--agent` id, the [limits of a temporary database](https://docs.hydradb.com/get-started/prompt.md#a-temporary-database) and a first query.

## Without running commands

An agent that can only make web requests can create a temporary database directly:

```bash
curl -X POST https://api.hydradb.com/temporary-databases \
  -H "Content-Type: application/json" \
  -d '{"agent": "generic", "database": "my-first-db"}'
```

The answer holds `database`, `api_key`, `claim_url`, `expires_at`, `delete_if_empty_at` and `limits`. The key and the claim link are shown only this once. The database takes a moment to get ready: `GET /databases/status` reports `infra.ready_for_ingestion`.

- `api_key` is the secret for every other request, sent as `Authorization: Bearer <api_key>`. It belongs in a secret store or an environment variable, not in a chat, code or a log.
- `claim_url` is for the person. Whoever opens it and signs in can become the owner, so it is as private as the key.
- A request whose answer was lost may still have created a database. One that nobody claims is deleted by itself.

| Answer | Meaning |
|---|---|
| 404 `TEMPORARY_DATABASES_OFF` | None are offered right now. An account still works. |
| 429 `TEMPORARY_DATABASES_FULL` | The limit is reached. `detail.limit` is `network` or `day` (try again tomorrow) or `live` (when others are claimed or expire). An account still works. |
| 401 `TEMPORARY_DATABASE_EXPIRED` | The database was deleted because nobody claimed it. `detail.deleted_empty` is true when nothing had been added to it either. |
| 403 `CLAIM_REQUIRED` | Connectors, webhooks and stored credentials need an owner. |

## Claiming

`GET /temporary-databases/current` shows whether the database is `live` or `claimed`, and its deadline. `POST /temporary-databases/claim-link` makes a new link and stops the old one. Both take the database's own key.

After a claim, the same key and data keep working in the person's workspace, and the database no longer expires.

## With an account

`login` opens the browser on the person's computer, or prints a link and a short code to approve on any device. MCP clients can connect to `https://mcp.hydradb.com`, which signs in with OAuth. API keys are made in the [dashboard](https://dashboard.hydradb.com/keys).
