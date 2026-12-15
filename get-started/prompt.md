# Set up HydraDB in this project

You are a coding agent setting up HydraDB for the user. Follow these steps in order. This works for someone with no HydraDB account yet: the sign-in page in step 2 creates one.

1. If the user's prompt names a workspace or a database, use those ids. If it names none, leave `--workspace` and `--database` out everywhere below: the sign-in page picks the user's workspace and creates the database `my-first-db`. Never ask for an API key, and never print one.
2. If `--key-from-env` is given or `HYDRADB_API_KEY` is already set, skip `login`. Otherwise run `npx -y @hydradb/setup@latest login`. It opens a browser page where the user signs in (or signs up) and approves. If no browser can open, show the user the URL it prints and wait for them to approve.
3. Run `npx -y @hydradb/setup@latest init -y --agent <id>`, adding `--workspace <ws> --database <db>` when step 1 gave them. `<id>` is the agent you are:

   | You are | `--agent` |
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

   Add `--key-from-env` whenever you skipped `login` in step 2 (a cloud agent, or a local shell where `HYDRADB_API_KEY` is already set): init then uses that key and writes no key file. Otherwise it creates a key for this folder and writes it to `.env.local` (`.env` for Python) without showing it, and adds HydraDB's hosted MCP server to your settings. Don't install the HydraDB plugin or MCP server separately: `init` did.
4. Run `npx -y @hydradb/setup@latest doctor`. Then summarise every file and setting you changed, and say which existing settings you left alone.
5. Pass on the next steps `init` printed. If its summary shows the hosted MCP server (`https://mcp.hydradb.com`, "approve in the browser"), tell the user that the first time you use HydraDB's tools a browser page asks them to approve HydraDB (for Codex: run `codex mcp login hydradb` once); this applies even with `--key-from-env`. If it set up the local launcher (`npx -y @hydradb/setup@0 mcp`), there is nothing to approve. Either way there is no key to copy.
6. If anything fails, show the user the error and point them to https://dashboard.hydradb.com/welcome, which has the manual steps.
7. To write the app's own HydraDB code afterwards, read https://docs.hydradb.com/AGENTS.md.
