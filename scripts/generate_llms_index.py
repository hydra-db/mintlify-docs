import argparse
import json
import os
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]

# Pages outside this repository that agents look for when they evaluate HydraDB.
WEBSITE_LINKS = [
    "- [Benchmarks](https://benchmarks.hydradb.com/): results and methodology for agent memory and retrieval. Use this page as the source for benchmark claims.",
    "- [Use cases](https://hydradb.com/#use-cases): what teams build with HydraDB.",
    "- [Blog](https://hydradb.com/blog): articles about agent memory, graphs, and retrieval.",
    "- [Graph database repository](https://github.com/hydra-db/hydradb): the self-hosted graph engine. It does not serve the hosted API.",
    "- [HydraDB and Mem0](https://hydradb.com/comparison/hydradb-vs-mem0)",
    "- [HydraDB and Zep](https://hydradb.com/comparison/hydradb-vs-zep)",
    "- [HydraDB and Neo4j](https://hydradb.com/comparison/hydradb-vs-neo4j)",
    "- [HydraDB and FalkorDB](https://hydradb.com/comparison/hydradb-vs-falkordb)",
    "- [HydraDB and Memgraph](https://hydradb.com/comparison/hydradb-vs-memgraph)",
]

# The rules an agent needs before it writes code against the hosted API. Each one
# is stated in full on the page it links to.
CODE_RULES = [
    "- Base URL: `https://api.hydradb.com`. Raw HTTP requests send `Authorization: Bearer <api_key>` and `API-Version: 2`. The SDKs set the version themselves. Read the key from `HYDRADB_API_KEY`, in server code only.",
    "- SDKs: `hydradb-sdk` for Python (`from hydra_db import HydraDB`) and `@hydradb/sdk` for TypeScript. See [SDKs](https://docs.hydradb.com/api-reference/v2/sdks).",
    "- Responses use the envelope `{success, data, error, meta}`. Results are in `data`, in raw HTTP and in the SDKs. Only `/databases/claimable` answers without it when it succeeds. `meta.request_id` identifies the request. See [Error responses](https://docs.hydradb.com/api-reference/v2/error-responses).",
    "- `POST /databases` is asynchronous. A database accepts data once `GET /databases/status` reports `infra.ready_for_ingestion` as `true`.",
    "- `POST /context/ingest` is asynchronous. A source is ready to query once `GET /context/status` reports `completed`. `errored` is a failure: `error_code` and `error_message` say why. See [Context](https://docs.hydradb.com/essentials/v2/context).",
    "- `POST /query` searches `type` `knowledge`, `memory`, or `all`. Pass `data.llm_prompt` or the ranked `data.chunks` to the model, not the raw JSON. See [Query](https://docs.hydradb.com/essentials/v2/query).",
    "- `database` is the hard isolation boundary and `collection` is a group inside it. Ingest, status, and query use the same `collection`. A user's memories go in a collection of their own. See [Databases and collections](https://docs.hydradb.com/essentials/v2/databases-and-collections).",
    "- A query for a signed-in user sends that user's identity as `acl`, taken from the authenticated session. A query without `acl` returns everything in scope. See [Query on behalf of a user](https://docs.hydradb.com/essentials/v2/query#6-query-on-behalf-of-a-user).",
    "- Fields to filter on are declared in the metadata schema when the database is created. See [Metadata](https://docs.hydradb.com/essentials/v2/metadata).",
    "- `tenant_id`, `sub_tenant_id`, and the v1 endpoints are deprecated. New code uses `database` and `collection`.",
    "- `POST /feedback` reports how well a query worked. See [Submit Feedback](https://docs.hydradb.com/api-reference/v2/endpoint/submit-feedback).",
    "- Machine-readable contract: [OpenAPI spec](https://docs.hydradb.com/api-reference/v2/openapi.json).",
]


def page_paths(value, *, include_hidden=True):
    if isinstance(value, str):
        return {value}
    if isinstance(value, list):
        return set().union(*(page_paths(item, include_hidden=include_hidden) for item in value))
    if isinstance(value, dict):
        if not include_hidden and value.get("hidden") and not value.get("searchable"):
            return set()
        return set().union(*(
            page_paths(item, include_hidden=include_hidden)
            for key, item in value.items()
            if key in {"pages", "groups", "tabs", "anchors", "dropdowns"}
        ))
    return set()


def generate():
    config = json.loads((ROOT / "docs.json").read_text())
    navigation = config["navigation"]["versions"]
    versions = {version["version"]: page_paths(version) for version in navigation}
    hidden = page_paths(navigation) - page_paths(navigation, include_hidden=False)
    legacy = versions["v1"] - versions["v2"] - {"continuity-assurance"}
    groups = {"Current v2 documentation": [], "Integration details": [], "Site information": [], "Legacy v1 reference (not maintained)": []}
    for directory, subdirs, files in os.walk(ROOT):
        subdirs[:] = sorted(name for name in subdirs if not name.startswith(".") and name not in {"node_modules", "archive", "snippets"})
        for filename in sorted(files):
            if not filename.endswith(".mdx"):
                continue
            path = Path(directory) / filename
            slug = path.relative_to(ROOT).with_suffix("").as_posix()
            source = path.read_text()
            frontmatter = re.match(r"^---\n(.*?)\n---(?:\n|$)", source, re.S)
            if slug in hidden or (frontmatter and re.search(r"^hidden:[ \t]*true[ \t]*$", frontmatter[1], re.M)):
                continue
            title = re.search(r'^title:\s*[\'\"]?(.*?)[\'\"]?\s*$', source, re.M)
            title = title.group(1) if title else slug
            title = title.replace("[", "\\[").replace("]", "\\]")
            if slug in legacy:
                group = "Legacy v1 reference (not maintained)"
            elif slug in versions["v2"] or "/v2/" in slug:
                group = "Current v2 documentation"
            elif slug.startswith("plugins/"):
                group = "Integration details"
            else:
                group = "Site information"
            groups[group].append((slug, f"- [{title}](https://docs.hydradb.com/{slug}.md)"))
    lines = ["# HydraDB Documentation", "", "> Documentation for HydraDB's supported v2 API, SDKs, integrations, and cookbooks. Legacy v1 pages are listed separately and aren't compatible with current SDK installs.", "", "This is the one entry point for agents: where to start for each task, the rules for code that calls the API, and every documentation page.", "", "## Where to start", "", "- Set up HydraDB with a coding agent, even with no account yet: have the agent follow https://docs.hydradb.com/get-started/prompt.md, which runs `npx -y @hydradb/setup@latest`. An agent can start at once on a claimable database, with no sign-up, and the user claims it later to keep it.", "- An agent that can only make web requests: `POST https://api.hydradb.com/databases/claimable`, with no body, creates a claimable database. Optionally send `{\"email\": \"<the user's address>\"}`, if they gave one: they get the claim link by email too, and only they can claim it. The answer holds `database`, `api_key`, `claim_url`, and `message` at the top level, not inside `data`. The key and the link are shown only once. `message` is for the user, to see right away as it is: it holds the claim link, which they open to keep the database. The key and the link do not belong in code or logs. Limits, MCP, and a new claim link: https://docs.hydradb.com/get-started/prompt.md#without-running-commands", "- Memory for a coding agent (Claude Code, Codex, Cursor, OpenCode and others): [Plugins](https://docs.hydradb.com/plugins/ecosystem). Needs a HydraDB API key.", "- Any MCP client, or a chat app with connectors: [MCP server](https://docs.hydradb.com/plugins/mcp) at `https://mcp.hydradb.com`. The user signs in, with no key and no database needed first. An API key, also a claimable database's, works through headers.", "- Terminal and scripts: [CLI](https://docs.hydradb.com/plugins/cli). Needs a HydraDB API key.", "- A local knowledge graph with no account: [SelfGraph](https://github.com/hydra-db/selfgraph), the open-source graph SDK (`uv tool install \"selfgraph[mcp,kuzu]\"`, then `selfgraph install`).", "- Application code against the hosted API: the rules below, the [Quickstart](https://docs.hydradb.com/get-started/v2/quickstart), and the [SDKs](https://docs.hydradb.com/api-reference/v2/sdks).", "", "## Rules for code that calls the API", "", *CODE_RULES]
    for heading, pages in groups.items():
        if not pages:
            continue
        if heading.startswith("Legacy"):
            lines.extend(["", "## Website and comparisons", "", *WEBSITE_LINKS])
        lines.extend(["", f"## {heading}", ""])
        lines.extend(line for _, line in sorted(pages))
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    destination = ROOT / "llms.txt"
    content = generate()
    if args.check:
        if not destination.exists() or destination.read_text() != content:
            raise SystemExit("llms.txt is stale; run python scripts/generate_llms_index.py")
        print("llms.txt matches the documentation index")
    else:
        destination.write_text(content)
