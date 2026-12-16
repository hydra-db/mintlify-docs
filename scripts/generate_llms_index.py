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
    lines = ["# HydraDB Documentation", "", "> Documentation for HydraDB's supported v2 API, SDKs, integrations, and cookbooks. Legacy v1 pages are listed separately and aren't compatible with current SDK installs.", "", "Start with the v2 quickstart. The Agent Integration Guide explains the API contract. This index includes detail pages linked from the documentation.", "", "## Where to start", "", "- Set up HydraDB with a coding agent, even with no account yet: have the agent follow https://docs.hydradb.com/get-started/prompt.md, which runs `npx -y @hydradb/setup@latest`. An agent can start at once on a temporary database, with no sign-up, and the user claims it later to keep it.", "- How an agent gets access, with or without an account: https://docs.hydradb.com/auth.md", "- Memory for a coding agent (Claude Code, Codex, Cursor, OpenCode and others): [Plugins](https://docs.hydradb.com/plugins/ecosystem). Needs a HydraDB API key.", "- Any MCP client: [MCP server](https://docs.hydradb.com/plugins/mcp). Needs a HydraDB API key.", "- Terminal and scripts: [CLI](https://docs.hydradb.com/plugins/cli). Needs a HydraDB API key.", "- A local knowledge graph with no account: [SelfGraph](https://github.com/hydra-db/selfgraph), the open-source graph SDK (`uv tool install \"selfgraph[mcp,kuzu]\"`, then `selfgraph install`).", "- Application code against the hosted API: [Agent Integration Guide](https://docs.hydradb.com/AGENTS) and [SDKs](https://docs.hydradb.com/api-reference/v2/sdks)."]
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
