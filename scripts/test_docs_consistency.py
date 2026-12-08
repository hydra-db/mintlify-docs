"""Regression tests for canonical names and copy used across the live docs."""

from html import unescape
import json
from pathlib import Path
import re
import unittest
from urllib.parse import quote, unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
DEPRECATED_API_KEY = "HYDRA" + "_DB_API_KEY"


def hidden_pages():
    """Only hide pages absent from every visible navigation version."""
    def pages(value):
        if isinstance(value, str):
            return {value}
        if isinstance(value, list):
            return set().union(set(), *(pages(item) for item in value))
        if isinstance(value, dict):
            return set().union(set(), *(pages(item) for key, item in value.items() if key in {"pages", "groups", "tabs", "anchors", "dropdowns"}))
        return set()
    config = json.loads((ROOT / "docs.json").read_text())
    hidden, visible = set(), set()
    for version in config["navigation"]["versions"]:
        (hidden if version.get("hidden") else visible).update(pages(version))
    return {ROOT / f"{slug}.mdx" for slug in hidden - visible}


def live_files(pattern: str):
    hidden = hidden_pages()
    for path in ROOT.rglob(pattern):
        if path in hidden:
            continue
        relative = path.relative_to(ROOT)
        if not set(relative.parts).intersection({
            ".git",
            "__pycache__",
            "archive",
            "bin",
            "node_modules",
            "plugins",
        }):
            yield path


def prose(text):
    return re.sub(r"^[ \t]*```.*?^[ \t]*```", lambda m: "\n" * m[0].count("\n"), text, flags=re.M | re.S)


def heading_slug(heading):
    heading = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)
    heading = re.sub(r"<[^>]+>", "", heading)
    heading = re.sub(r"(?<!\w)(\*{1,3}|_{1,3})(\S.*?)\1(?!\w)", r"\2", heading)
    heading = unescape(heading.replace("`", "")).strip().lower()

    # Mirror @mintlify/common's getUnicodeId, slugify, and cleanHeadingId
    # for the Markdown headings scanned here.
    encoded = quote(re.sub(r"\s+", "-", heading), safe="-_.!~*'()")
    slug = re.sub(r"[^a-zA-Z0-9_%]+", "-", encoded)
    slug = re.sub(r"([a-zA-Z0-9]+)-([ts])(-|$)", r"\1\2\3", slug).strip("-")
    return re.sub(r"""[?,;:!'"()\[\]{}]""", "", unquote(slug))


def page_anchors(text):
    headings = {heading_slug(m[1]) for m in re.finditer(r"^#{1,6}[ \t]+(.+)$", text, re.M)}
    explicit = {
        m[2] for m in re.finditer(r"""<[a-zA-Z][\w.-]*\s+[^<>]*?(?<!\S)id\s*=\s*(["'])([^"']+)\1""", text)
    }
    return headings, headings | explicit


class DocsConsistencyTest(unittest.TestCase):
    def test_ci_runs_docs_consistency_suite(self):
        workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertIn("python scripts/test_docs_consistency.py", workflow)

    def test_live_docs_use_canonical_api_key_name(self):
        stale_files = [
            str(path.relative_to(ROOT))
            for path in live_files("*")
            if path.is_file()
            and DEPRECATED_API_KEY
            in path.read_text(encoding="utf-8", errors="ignore")
        ]
        self.assertEqual([], stale_files)

    def test_plugin_deprecation_notes_keep_old_api_key_name(self):
        matches = []
        for path in (ROOT / "plugins").rglob("*"):
            if not path.is_file():
                continue
            count = path.read_text(encoding="utf-8", errors="ignore").count(
                DEPRECATED_API_KEY
            )
            matches.extend([str(path.relative_to(ROOT))] * count)

        # The CLI and MCP pages name only the current variable. The Claude Code
        # page keeps one note for people upgrading from the old name.
        self.assertCountEqual(["plugins/claude-code.mdx"], matches)



    def test_recall_pages_use_correct_spelling(self):
        for relative in (
            "api-reference/endpoint/full-recall.mdx",
            "api-reference/endpoint/recall-preferences.mdx",
        ):
            text = (ROOT / relative).read_text(encoding="utf-8")
            self.assertNotIn("knoledge", text, relative)
            self.assertNotIn("strucutre", text, relative)


# Facts stated on more than one page. Each entry names the pages that state the
# fact and a pattern whose captured groups must be identical on all of them, so
# the agent guide, the guides, and the API reference cannot drift apart.
SHARED_FACTS = {
    "max_results default and maximum": {
        "AGENTS.mdx": r"\| `max_results` \| [^|]*\| default (\d+); max (\d+) \|",
        "essentials/v2/query.mdx": r"`max_results`(?:</td>\s*<td>| \|)[^|<]*Default `(\d+)`, maximum `(\d+)`",
        "api-reference/v2/endpoint/query.mdx":
            r'name="max_results"[^|]*\|[^|]*to `(?P<max>\d+)`\. Defaults to `(?P<default>\d+)`',
    },
    "recency_bias default": {
        "essentials/v2/query.mdx": r"\*\*`recency_bias`:\*\*[^\n]*?Default `([\d.]+)`",
        "api-reference/v2/endpoint/query.mdx": r'name="recency_bias"[^\n]*\(default=`([\d.]+)`\)',
    },
    "metadata size limit": {
        "AGENTS.mdx": r"\| `metadata` \| [^|]*max (\d+ KiB)",
        "essentials/v2/context.mdx": r"\| `metadata` \| [^|]*Up to (\d+ KiB)",
        "essentials/v2/metadata.mdx": r"\| `metadata`(?: \(stored\))? \|(?: [^|]*\|)? (\d+ KiB)",
    },
    "additional_metadata size limit": {
        "AGENTS.mdx": r"\| `additional_metadata` \| [^|]*max (\d+ KiB)",
        "essentials/v2/context.mdx": r"\| `additional_metadata` \| [^|]*Up to (\d+ KiB)",
        "essentials/v2/metadata.mdx": r"\| `additional_metadata`(?: \(stored\))? \|(?: [^|]*\|)? (\d+ KiB)",
    },
    "collections per query": {
        "essentials/v2/query.mdx": r"\*\*Several collections:\*\*[^\n]*[Uu]p to (\d+)[; ]",
        "api-reference/v2/endpoint/query.mdx": r"at most (\d+) collections",
    },
}
INDEXING_STATUSES = ["queued", "processing", "graph_creation", "completed", "errored"]


class UnifiedNarrativeTest(unittest.TestCase):
    def read(self, relative):
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_inference_opt_out_does_not_promise_no_graph_processing(self):
        for relative in ("essentials/v2/context.mdx", "api-reference/v2/endpoint/ingest-context.mdx"):
            text = self.read(relative)
            with self.subTest(page=relative):
                self.assertIn("additional memory enrichment", text)
                self.assertIn("entity/graph extraction may still run", text)
                self.assertNotIn("Explicit `false` stores the text verbatim", text)
                self.assertNotIn("without preprocessing", text)

    def test_query_method_and_alpha_defaults_do_not_confuse_auto_mode(self):
        text = self.read("essentials/v2/query.mdx")
        method = re.search(r"<td>`query_by`</td>\s*<td>(.*?)</td>", text, re.S)
        self.assertIsNotNone(method)
        values = set(re.findall(r'`"([^"]+)"`', method.group(1)))
        spec = json.loads(self.read("api-reference/v2/openapi.json"))
        self.assertEqual({"hybrid", "text"}, values)
        self.assertEqual(set(spec["components"]["schemas"]["search.QueryBy"]["enum"]), values)
        self.assertIn('`"hybrid"` (the default)', method.group(1))
        self.assertRegex(self.read("api-reference/v2/endpoint/query.mdx"), r'name="query_by"[^\n]*default=`"hybrid"`')
        self.assertNotIn("auto", method.group(1))
        alpha = next(line for line in text.splitlines() if line.startswith("- `alpha`"))
        self.assertIn("Default `0.8`", alpha)
        self.assertIn('`"auto"` also resolves to `0.8`', alpha)
        self.assertNotIn('which `"auto"`', alpha)
        self.assertIn('`"auto"` (the default)', text.split('<td>`mode`</td>', 1)[1].split('</td>', 1)[0])
        cli_mode = next(line for line in self.read("plugins/cli.mdx").splitlines() if line.startswith("| `--mode`"))
        self.assertIn("(`auto`)", cli_mode)

    def test_connector_enforcement_requires_a_human_session_even_for_false(self):
        text = self.read("essentials/v2/connectors.mdx")
        section = text.split("## 5. ACL", 1)[1].split("### Examples", 1)[0]
        for phrase in ("signed-in human", "owner or writer", "API-key clients must omit", "even `false`", "dashboard", "Enforce ACL", "`acl_supported: true`", "`false`", "hidden from search", "warning"):
            self.assertIn(phrase, section)
        self.assertIn("readable by everyone who can query the collection", section)
        self.assertNotIn("remains public", section)
        self.assertNotRegex(section, r"API.key[^.\n]*send[^.\n]*false")

    def test_memory_authorization_covers_mutations_and_adjacent_examples(self):
        text = self.read("essentials/v2/context.mdx")
        memory = text.split("## Ingesting memory", 1)[1].split("## Wait for indexing", 1)[0]
        self.assertIn("updates and deletes", memory)
        self.assertIn("authorize", memory)
        self.assertIn("source ID", memory)
        self.assertIn("verified session", memory)
        self.assertIn('collection=verified_session["memory_collection"]', memory)
        self.assertIn("collection: verifiedSession.memoryCollection", memory)
        self.assertIn('"collection=$SESSION_MEMORY_COLLECTION"', memory)

    def test_cli_shell_examples_do_not_recommend_api_keys_in_argv(self):
        text = self.read("plugins/cli.mdx")
        shell_blocks = re.findall(r"```(?:bash|sh|shell)[^\n]*\n(.*?)```", text, re.S)
        self.assertTrue(shell_blocks)
        for source in shell_blocks:
            commands = "\n".join(line for line in source.splitlines() if not line.lstrip().startswith("#"))
            commands = commands.replace("\\\n", " ")
            self.assertNotRegex(commands, r"\bhydradb\b[^\n]*--api-key(?:[=\s]|$)")
            self.assertNotRegex(commands, r"\bhydradb\s+config\s+set\s+api_key\b")
        self.assertIn("masked prompt", text)
        self.assertIn("`0600`", text)
        self.assertIn("inject `HYDRADB_API_KEY` through your environment or secret manager", text)

    def test_memory_scope_is_derived_from_the_signed_in_session(self):
        text = self.read("essentials/v2/context.mdx")
        memory = text.split("## Ingesting memory", 1)[1].split("## Wait for indexing", 1)[0]
        self.assertIn("signed-in session", memory)
        self.assertIn("does not authenticate", memory)
        self.assertIn("every ingest, status check, and query", memory)
        self.assertIn("`infer: true`:", memory)
        self.assertIn("`infer: false` (default)", memory)
        self.assertNotIn("`infer: true` (default)", memory)

    def test_legacy_memory_instructions_are_not_public_guidance(self):
        for relative in (
            "essentials/v2/context.mdx",
            "api-reference/v2/endpoint/ingest-context.mdx",
        ):
            self.assertNotIn("custom_instructions", self.read(relative), relative)
        guide = self.read("AGENTS.mdx")
        memories = guide.split("### Memories")[-1].split("## 7.", 1)[0]
        self.assertNotIn("custom_instructions", memories)
        self.assertNotIn("custom_instructions", guide)
        self.assertIn("custom_instructions", self.read("essentials/v2/connectors.mdx"))

    def test_query_names_and_defaults_match_the_canonical_contract(self):
        # The spec is the app's export, so the pages take their defaults from it.
        request = json.loads(self.read("api-reference/v2/openapi.json"))["components"]["schemas"]["search.QueryRequest"]
        type_default = request["properties"]["type"]["default"]
        recency_default = re.search(r"Default `([\d.]+)`", request["properties"]["recency_bias"]["description"]).group(1)
        stated = r'(?:Default|default|omitted means)[^\n|]*`(\d\.\d+)`'
        for relative in (
            "AGENTS.mdx",
            "essentials/v2/query.mdx",
            "api-reference/v2/endpoint/query.mdx",
        ):
            text = self.read(relative)
            with self.subTest(relative=relative):
                self.assertIn("query_explicit_relations", text)
                self.assertIn("additional_graph_context", text)
                self.assertIn("data.additional_graph_context", text)
                recency_lines = [line for line in text.splitlines() if "recency_bias" in line]
                defaults = {value for line in recency_lines for value in re.findall(stated, line)}
                self.assertEqual({recency_default}, defaults)
                self.assertNotRegex(text, r'[Dd]efaults to `"?all"?`')
        reference = self.read("api-reference/v2/endpoint/query.mdx")
        self.assertRegex(reference, rf'name="type"[^\n]*default=`"{type_default}"`')
        self.assertRegex(reference, rf'name="recency_bias"[^\n]*default=`{re.escape(recency_default)}`')
        self.assertIn('name="query_explicit_relations"', reference)
        self.assertIn('name="additional_graph_context"', reference)
        self.assertIn("request-time hint", reference)
        self.assertIn("response map", reference)
        context = self.read("essentials/v2/context.mdx")
        self.assertIn("`relations.ids`", context)
        self.assertNotIn("`explicit_relations`", context)

    def test_cli_authentication_does_not_require_a_database_or_key_in_argv(self):
        text = self.read("plugins/cli.mdx")
        self.assertIn("hydradb login\n", text)
        self.assertNotIn("hydradb login --", text)
        self.assertNotIn("--api-key", text)
        self.assertIn("`hydradb login` needs a terminal", text)
        self.assertRegex(text, r"\| `hydradb logout` \|[^\n]*every saved default")
        self.assertIn("masked prompt", text)
        self.assertIn("`0600`", text)
        self.assertIn("hydradb database list", text)
        self.assertIn("hydradb config set database my-db", text)
        self.assertIn("hydradb database create my-db", text)
        self.assertIn("### Deprecated aliases", text)
        self.assertIn("### Persistent configuration", text)
        # Flags and output are those of the released hydradb-cli (v0.2.3).
        self.assertIn("releases/download/v0.2.3/hydradb_cli-0.2.3-py3-none-any.whl", text)
        self.assertNotIn("0.2.0", text)
        self.assertNotIn("before the subcommand", text)
        for command in ("hydradb update ID", "hydradb subgraph SOURCE_ID", "hydradb feedback REQUEST_ID",
                        "hydradb database delete-collection COLLECTION", "hydradb graph query CYPHER"):
            self.assertIn(f"| `{command}` |", text)
        self.assertIn("For knowledge text only", text.split("| `--acl` |", 1)[1].split("\n", 1)[0])
        self.assertIn("for a memory or knowledge text", text.split("| `--infer` / `--no-infer`", 1)[1].split("\n", 1)[0])
        self.assertEqual(2, text.count("| `--kind` |"))
        self.assertIn("| `--context` |", text)
        self.assertIn("memory only", text.split("| `--markdown`", 1)[1].split("\n", 1)[0])
        for unreleased in ("--type", "--additional-graph-context", "--query-explicit-relations", "response_warnings", "cli_scope", "auto selector"):
            self.assertNotIn(unreleased, text)

    def test_context_defaults_match_the_released_clients(self):
        # hydradb-cli 0.2.3 and @hydradb/mcp 1.11 store text as a memory by default;
        # neither has an auto selector. The API defaults to knowledge.
        context = self.read("essentials/v2/context.mdx")
        self.assertIn("store text as a memory by default", context)
        self.assertIn("defaults to `type=knowledge`", context)
        self.assertNotIn("auto select", context)
        self.assertNotIn("`type=traces`", context)
        self.assertIn("default is `\"knowledge\"`", self.read("AGENTS.mdx"))
        self.assertIn('default=`"knowledge"`', self.read("api-reference/v2/endpoint/ingest-context.mdx"))

    def test_mcp_page_matches_the_released_server(self):
        # @hydradb/mcp needs a database to start, ships one binary, and prints a
        # Resolved scope line. Fields from unreleased branches stay off the page.
        text = self.read("plugins/mcp.mdx")
        quickstart = text.split("## Configuration", 1)[0]
        self.assertEqual(2, quickstart.count('"X-HydraDB-Database": "your-database"'))
        self.assertEqual(4, quickstart.count('"HYDRADB_DATABASE": "your-database"'))
        self.assertRegex(text, r"\| `HYDRADB_DATABASE`[^\n]*\*Required\*")
        self.assertIn("names no database is refused with `400`", text)
        self.assertIn("hydradb_databases", text)
        self.assertIn("hydradb_database_create", text)
        self.assertIn("`Resolved scope`", text)
        self.assertIn("hydradb-mcp http", text)
        for unreleased in ("hydradb-mcp-http", "scope_notice", "warnings_omitted", "No database is required"):
            self.assertNotIn(unreleased, text)
        # Upgrade step: a global copy shadows npx, and pins 1.2.2 to 1.9.3 do not start.
        self.assertIn("npm install -g @hydradb/mcp@latest", text)
        self.assertIn("npm error could not determine executable to run", text)
        self.assertNotIn("@0.0.1", text)
        # The self-hosting example must not tell readers to claim HydraDB's hostname.
        self.assertIn("ALLOWED_HOSTS=mcp.example.com", text)
        self.assertNotIn("ALLOWED_HOSTS=mcp.hydradb.com", text)
        # HYDRADB_MCP_CONNECTOR_TOOLS stays: the released server lists the connector tools unless it is 0.
        for variable in ("HYDRADB_MCP_GRAPH_TOOLS", "HYDRADB_MCP_DATABASE_TOOLS", "HYDRADB_MCP_CONNECTOR_TOOLS",
                         "HYDRADB_MCP_LEGACY_TOOLS", "HYDRADB_TELEMETRY", "POSTHOG_PROJECT_TOKEN", "POSTHOG_HOST"):
            self.assertIn(f"| `{variable}` |", text)
        # The hosted server has analytics on (prod sets POSTHOG_PROJECT_TOKEN), so the page says so.
        self.assertIn("**Hosted server:** `mcp.hydradb.com` sends this event for every tool call", text)
        self.assertIn("`DO_NOT_TRACK=1`", text)

    def test_reference_pages_state_what_production_does(self):
        # Rate limits are bucketed per organization, not per API key.
        index = self.read("api-reference/v2/index.mdx")
        errors = self.read("api-reference/v2/error-responses.mdx")
        self.assertIn("Limits apply per organization", index)
        self.assertNotIn("per API key", index)
        self.assertNotIn("The key exceeded", errors)
        # The 50 MB cap covers the whole upload request as well as each file.
        ingest = self.read("api-reference/v2/endpoint/ingest-context.mdx")
        self.assertIn("so can the whole request", ingest)
        # A deleting database leaves the list at once; only the status call shows the end.
        delete = self.read("api-reference/v2/endpoint/delete-database.mdx")
        self.assertNotIn("gone from `GET /databases`", delete)
        self.assertIn("returns `DATABASE_NOT_FOUND`. The database leaves `GET /databases` as soon as deletion starts", delete)
        self.assertIn("still deleting returns `202` or `200`", delete)
        # A schema field conflict is 409 CONFLICT.
        schema = self.read("api-reference/v2/endpoint/update-metadata-schema.mdx")
        conflict = schema.split("```json Conflict", 1)[1].split("```", 1)[0]
        self.assertIn('"code": "CONFLICT"', conflict)
        self.assertIn("`CONFLICT` for a field conflict", errors)
        # graph_context: false is honoured in every mode.
        for relative in ("api-reference/v2/endpoint/query.mdx", "api-reference/v2/endpoint/query-overview.mdx",
                         "essentials/v2/query.mdx", "plugins/cli.mdx", "AGENTS.mdx"):
            text = self.read(relative)
            with self.subTest(relative=relative):
                self.assertNotRegex(text, r"only takes effect in `?fast")
                self.assertNotIn("always includes", text)
                self.assertNotIn("always include the graph slice", text)

    def test_spreadsheet_postgres_and_sdk_claims_match_the_releases(self):
        # Typed tables come from CSV, TSV and .xlsx. Other spreadsheet formats are text.
        context = self.read("essentials/v2/context.mdx")
        self.assertIn("A CSV, TSV or Excel `.xlsx` file uploaded here is ingested two ways at once.", context)
        self.assertIn("(`.xls`, `.xlsm`, `.xlsb`, `.ods`) are indexed as text", context)
        # pg_hydradb is Elastic License 2.0, needs a superuser, and reports usage by default.
        postgres = self.read("plugins/postgres.mdx")
        self.assertNotIn("open source", postgres)
        self.assertIn("Elastic License 2.0", postgres)
        self.assertIn("Run this as a superuser.", postgres)
        self.assertIn("Usage reports are on by default.", postgres)
        self.assertIn("https://telemetry.hydradb.com/v1/pg-usage", postgres)
        # hydradb-sdk 2.1.8 has no request map on connector resource updates.
        sdks = self.read("api-reference/v2/sdks.mdx")
        self.assertNotIn("`request` map", sdks)
        self.assertNotIn("no class of their own", sdks)
        self.assertNotIn("Until your registry has them", sdks)

    def test_guides_keep_the_access_and_scoping_facts(self):
        # A file upload carries no acl; the public way to restrict one is the metadata PATCH.
        context = self.read("essentials/v2/context.mdx")
        self.assertNotIn("multi-tenancy features", context)
        self.assertIn("set its `acl` after upload with [`PATCH /context/{id}/metadata`]", context)
        self.assertNotIn("RBAC-aware connectors", context)
        query = self.read("essentials/v2/query.mdx")
        self.assertIn("a directly ingested source with no `acl` is unrestricted", query)
        self.assertIn("key on the database, the collections, the caller's `acl`", query)
        # Both spellings of a scope field must agree, and scope names should not change.
        scoping = self.read("essentials/v2/databases-and-collections.mdx")
        self.assertIn("If a request sends both with different values", scoping)
        self.assertIn("does not read the context written under the old one", scoping)
        # @hydradb/mcp 1.11 never repeats a write whose outcome is unknown; the token check is cached 30 s.
        mcp = self.read("plugins/mcp.mdx")
        self.assertIn("the error says the outcome is unknown", mcp)
        self.assertIn("https://dashboard.hydradb.com/keys?tab=sessions", mcp)
        self.assertIn("A bare value behaves as `equals`", self.read("essentials/v2/metadata.mdx"))

    def test_connectors_stay_out_of_the_public_pages(self):
        # `main` hid connectors in #398. Their pages stay reachable by URL; no public page names or links them.
        groups = []

        def walk(node):
            if isinstance(node, dict):
                if node.get("group") in {"Connectors", "Connector catalog"}:
                    groups.append((node["group"], node.get("hidden")))
                node = list(node.values())
            if isinstance(node, list):
                for item in node:
                    walk(item)

        walk(json.loads(self.read("docs.json"))["navigation"])
        self.assertEqual({("Connectors", True), ("Connector catalog", True)}, set(groups))
        self.assertRegex(self.read("essentials/v2/connectors.mdx"), r"\A---\n(?:[^-].*\n)*hidden: true\n")
        offenders = []
        for path in live_files("*.mdx"):
            relative = str(path.relative_to(ROOT))
            public = "/v2/" in relative or relative == "AGENTS.mdx" or relative.startswith("plugins/")
            if not public or "connector" in relative:
                continue
            for number, line in enumerate(path.read_text(encoding="utf-8").split("\n"), 1):
                # Claude's own settings menu is named Connectors, and the MCP server
                # registers its connector tools unless this variable turns them off.
                if re.search("connector", line, re.I) and "Add custom connector" not in line \
                        and "`HYDRADB_MCP_CONNECTOR_TOOLS`" not in line:
                    offenders.append(f"{relative}:{number}")
        self.assertEqual([], offenders)
        self.assertNotIn("connector", self.read("llms.txt").lower())

    def test_private_record_stores_its_acl_in_the_ingest_request(self):
        # A file cannot carry an acl, and the released SDKs (hydradb-sdk 2.1.8, @hydradb/sdk 2.1.9)
        # no longer send app_knowledge. A `context` item is the published way to store an acl at ingest.
        spec = json.loads(self.read("api-reference/v2/openapi.json"))
        item = spec["components"]["schemas"]["memories.IngestItem"]["properties"]
        for name in ("context_id", "title", "text", "enrich", "acl"):
            self.assertIn(name, item)
        form = spec["paths"]["/context/ingest"]["post"]["requestBody"]["content"]["multipart/form-data"]["schema"]
        self.assertIn("context", form["properties"])
        context = self.read("essentials/v2/context.mdx")
        self.assertIn("see [Send a private record](#send-a-private-record)", context)
        section = context[context.index("### Send a private record"):context.index("## Wait for indexing")]
        for language in ("python Python SDK", "typescript TypeScript SDK", "bash cURL"):
            block = section[section.index("```" + language):]
            self.assertIn('acl', block[:block.index("```", 3)])
            self.assertIn('company_docs', block[:block.index("```", 3)])
        # On a split database the item is a memory, so a query without `type` does not search it.
        self.assertIn('query it with `type: "memory"` or `type: "all"`', section)
        self.assertIn("only to a query that sends the caller in its own `acl`", section)
        self.assertIn("(/essentials/v2/context#send-a-private-record)", self.read("api-reference/v2/endpoint/ingest-context.mdx"))

    def test_context_guide_declares_people_by_id(self):
        # `main` added this section after the rewrite branched (#412); the limits come from the app's person key contract.
        context = self.read("essentials/v2/context.mdx")
        section = context[context.index("## Keep people who share a name apart"):]
        self.assertIn('<span id="7-keep-people-who-share-a-name-apart"></span>', context)
        self.assertIn('"entities": [{ "id": "contact_101", "name": "Daniel" }]', section)
        self.assertIn('{ "additional_metadata": { "entities.id": "contact_101" } }', section)
        self.assertIn("at most 50 people per source", section)
        self.assertIn("### Key entities by your own ID", self.read("api-reference/v2/byog.mdx"))
        self.assertIn("(/api-reference/v2/byog#key-entities-by-your-own-id)", section)

    def test_reference_rows_cover_shipped_request_and_status_fields(self):
        spec = json.loads(self.read("api-reference/v2/openapi.json"))
        schemas = spec["components"]["schemas"]
        # Every documented query field is a property of the published request.
        query = self.read("api-reference/v2/endpoint/query.mdx")
        for name in ("ids", "table_limit", "temporal_reasoning"):
            self.assertIn(name, schemas["search.QueryRequest"]["properties"])
            self.assertIn(f'<Field name="{name}"', query)
        # Connector health fields named on the pages exist in the published responses.
        status = self.read("api-reference/v2/endpoint/get-connector-status.mdx")
        for name in ("resources_retrying", "resources_failing"):
            self.assertIn(name, schemas["handler.connectorStatusResponse"]["properties"])
            self.assertIn(f"`{name}`", status)
        for name in ("sync_state", "next_attempt_at", "failing_since", "consecutive_failures", "backfill_status", "backfill_retrying", "backfill_last_error"):
            self.assertIn(name, schemas["handler.connectorResourceStatus"]["properties"])
            self.assertIn(f"`{name}", status)
        self.assertIn("health_counts", schemas["handler.connectorListResponse"]["properties"])
        self.assertIn("`include=health`", self.read("api-reference/v2/endpoint/list-connectors.mdx"))
        # The ingest endpoint takes JSON as well as a form, and a 202 can carry failed items.
        ingest = self.read("api-reference/v2/endpoint/ingest-context.mdx")
        self.assertIn("application/json", spec["paths"]["/context/ingest"]["post"]["requestBody"]["content"])
        self.assertNotIn("Multipart, not JSON", ingest)
        self.assertIn("also accepts a JSON body with a `context` list", ingest)
        self.assertIn('check `data.results` for `status: "failed"`', ingest)
        # Scoped keys, and the codes a failed source reports.
        self.assertIn("A call outside the key's scope returns `403 FORBIDDEN`.", self.read("api-reference/v2/index.mdx"))
        errors = self.read("api-reference/v2/error-responses.mdx")
        for code in ("E1001", "E1003", "E1005", "E1006", "E2003", "E7005", "E9001", "E9002"):
            self.assertIn(f"| `{code}` |", errors)
        # E6010 and E6011 are not in the app yet.
        for code in ("E6010", "E6011"):
            self.assertNotIn(code, errors)
        self.assertIn("503", spec["paths"]["/context/status"]["get"]["responses"])
        self.assertIn("`503 SERVICE_UNAVAILABLE` when the status could not be read", self.read("api-reference/v2/endpoint/source-status.mdx"))

    def test_repaired_local_links_have_stable_targets(self):
        links = {
            "essentials/v2/context.mdx": ("#link-sources-deterministically", "essentials/v2/context.mdx", "## Link sources deterministically"),
            "essentials/v2/connectors.mdx": ("#6-connect-several-accounts-from-one-provider", "essentials/v2/connectors.mdx", "## 6. Connect several accounts from one provider"),
            "api-reference/v2/endpoint/ingest-context.mdx": ("/essentials/v2/metadata#overview---two-layers", "essentials/v2/metadata.mdx", "## Overview - Two layers"),
            "plugins/cli.mdx": ("#persistent-configuration", "plugins/cli.mdx", "### Persistent configuration"),
            "plugins/mcp.mdx": ("#api-key-headers", "plugins/mcp.mdx", "### API key headers"),
        }
        for relative, (link, target, heading) in links.items():
            text = self.read(relative)
            with self.subTest(relative=relative):
                self.assertIn(f"]({link})", text)
                self.assertIn(heading, self.read(target))

    def test_byog_endpoints_have_navigable_reference_pages(self):
        routes = {
            "byog-query-managed": "POST /byog",
            "byog-query": "POST /byog/query",
            "byog-create-database": "POST /byog/databases",
            "byog-delete-database": "DELETE /byog/databases",
            "byog-list-collections": "GET /byog/collections",
            "byog-delete-collection": "DELETE /byog/collections",
        }
        config = self.read("docs.json")
        for page, operation in routes.items():
            relative = f"api-reference/v2/endpoint/{page}"
            text = self.read(f"{relative}.mdx")
            with self.subTest(operation=operation):
                self.assertIn(f'"{relative}"', config)
                self.assertIn(f'openapi: "api-reference/v2/openapi.json {operation}"', text)
                self.assertIn("<RequestExample>", text)
                self.assertIn("$HYDRADB_API_KEY", text)
                self.assertIn("## Related resources", text)


class SharedFactsTest(unittest.TestCase):
    def read(self, relative):
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_shared_facts_agree_across_pages(self):
        for fact, pages in SHARED_FACTS.items():
            values = {}
            for relative, pattern in pages.items():
                match = re.search(pattern, self.read(relative))
                self.assertIsNotNone(match, f"{fact}: not stated on {relative}")
                named = match.groupdict()
                values[relative] = (named["default"], named["max"]) if named else match.groups()
            with self.subTest(fact=fact):
                self.assertEqual(1, len(set(values.values())), values)

    def test_indexing_statuses_are_the_same_everywhere(self):
        # The reference page is the one place that must list every status.
        reference = self.read("api-reference/v2/endpoint/source-status.mdx")
        for status in INDEXING_STATUSES:
            self.assertIn(f"`{status}`", reference)
        sentence = re.search(r"moves forward through ([^:]*):", self.read("essentials/v2/context.mdx"))
        if sentence:  # The guide may spell the sequence out; if it does, it must match.
            self.assertEqual(INDEXING_STATUSES, re.findall(r"`(\w+)`", sentence.group(1)))
        used = set()
        for path in live_files("*.mdx"):
            if "/v2/" in str(path) or path.name == "AGENTS.mdx":
                used |= set(re.findall(
                    r'indexing_?[sS]tatus["\s]*(?:===?|:|in)\s*[(\[]?"(\w+)"', path.read_text(encoding="utf-8")
                ))
        self.assertTrue(used)
        self.assertLessEqual(used, set(INDEXING_STATUSES))

    def test_app_sources_are_documented_only_under_connectors(self):
        """App content reaches HydraDB through connectors, so no other page teaches app_knowledge."""
        pattern = re.compile(r"app[_ ]knowledge|appKnowledge|app_relations|app[ -]sources?", re.I)
        offenders = []
        pages = [p for p in live_files("*.mdx") if "/v2/" in str(p) or p.name == "AGENTS.mdx"]
        pages += sorted((ROOT / "snippets").glob("*.mdx"))
        for path in pages:
            relative = str(path.relative_to(ROOT))
            if relative == "essentials/v2/connectors.mdx" or "connector" in path.name:
                continue
            for number, line in enumerate(path.read_text(encoding="utf-8").split("\n"), 1):
                if pattern.search(line):
                    offenders.append(f"{relative}:{number}")
        self.assertEqual([], offenders)

    def test_supported_file_formats_match_the_api_reference(self):
        def extensions(relative, start, end):
            text = self.read(relative)
            section = text[text.index(start):text.index(end, text.index(start))]
            return set(re.findall(r"`(\.\w+)`", section))

        reference = extensions("api-reference/v2/endpoint/ingest-context.mdx",
                               "## Supported file formats", "### Unsupported formats")
        guide = extensions("AGENTS.mdx", "Supported extensions:", "- Any other extension")
        self.assertEqual(reference, guide)

    def test_absolute_docs_links_point_at_real_pages(self):
        config = json.loads(self.read("docs.json"))
        redirects = {redirect["source"] for redirect in config["redirects"]}
        for path in live_files("*.mdx"):
            if "/v2/" not in str(path) and path.name != "AGENTS.mdx":
                continue
            for url in re.findall(r"https://docs\.hydradb\.com(/[^\s)`\"'<>]*)", path.read_text(encoding="utf-8")):
                target = url.split("#")[0].rstrip("/.,")
                if not target or target.endswith((".json", ".txt")):
                    target = target.lstrip("/")
                    self.assertTrue(not target or (ROOT / target).exists(), f"{path.name}: {url}")
                    continue
                self.assertNotRegex(url, r"#[\w-]+\.md", f"{path.name}: {url}")
                page = target.removesuffix(".md").lstrip("/")
                exists = (
                    (ROOT / f"{page}.mdx").exists()
                    or (ROOT / page / "index.mdx").exists()
                    or f"/{page}" in redirects
                )
                self.assertTrue(exists, f"{path.name}: {url} does not exist")

    def test_anchor_links_point_at_real_headings(self):
        # A same-page link must match a real heading (the hygiene check's rule).
        # A link from another page may also use an explicit anchor tag.
        texts = {path: prose(path.read_text(encoding="utf-8")) for path in live_files("*.mdx")}
        anchors = {path: page_anchors(text) for path, text in texts.items()}
        missing = []
        for path, text in texts.items():
            relative = str(path.relative_to(ROOT))
            if "/v2/" not in f"/{relative}" and relative != "AGENTS.mdx":
                continue
            for match in re.finditer(r"\]\((/[^)#\s]*)?#([^)\s]+)\)", text):
                target, anchor = match.groups(default="")
                line = text.count("\n", 0, match.start()) + 1
                if target and ROOT / f"{target.strip('/')}.mdx" not in anchors:
                    missing.append(f"{relative}:{line}: {target} is not a page")
                    continue
                known = anchors[ROOT / f"{target.strip('/')}.mdx"][1] if target else anchors[path][0]
                if unquote(anchor) not in known:
                    missing.append(f"{relative}:{line}: {target}#{anchor} is not an anchor")
        self.assertEqual([], missing, "\n".join(missing))

    def test_redirect_fragments_point_at_real_anchors(self):
        config = json.loads(self.read("docs.json"))
        for redirect in config["redirects"]:
            destination = redirect["destination"]
            target = urlsplit(destination)
            if not target.fragment:
                continue
            with self.subTest(source=redirect["source"], destination=destination):
                page = ROOT / unquote(target.path).strip("/")
                candidates = (ROOT / f"{page.relative_to(ROOT)}.mdx", page / "index.mdx")
                path = next((candidate for candidate in candidates if candidate.is_file()), None)
                self.assertIsNotNone(path, f"docs.json: {destination} does not point at a page")
                _, anchors = page_anchors(prose(path.read_text(encoding="utf-8")))
                self.assertIn(unquote(target.fragment), anchors, f"docs.json: {destination} is not an anchor")

    def test_guides_do_not_show_internal_query_fields(self):
        for path in live_files("*.mdx"):
            if "/v2/" in str(path) or path.name == "AGENTS.mdx":
                text = path.read_text(encoding="utf-8")
                self.assertNotRegex(text, r"\bdata\.sources\b(?!`, which the public result does not return)",
                                    path.relative_to(ROOT))



def v2_pages():
    for path in live_files("*.mdx"):
        relative = path.relative_to(ROOT).as_posix()
        if "/v2/" in f"/{relative}" or relative == "AGENTS.mdx":
            yield relative, path.read_text(encoding="utf-8")


class PublishedQueryContractTest(unittest.TestCase):
    """The production query contract the guides teach (PRO-1618 review, 2026-11-16)."""

    def test_withdrawn_query_aliases_and_notices_are_not_documented(self):
        withdrawn = re.compile(
            r"enrichment_enabled_by_default|inference_enabled_by_default"
            r"|alias(?:es)?\b[^.\n]*`context`|> `context`"
        )
        offenders = [f"{relative}: {m.group(0)}" for relative, text in v2_pages() for m in withdrawn.finditer(text)]
        self.assertEqual([], offenders)

    def test_declared_links_use_the_deterministic_relations_name(self):
        offenders = [
            f"{relative}: {m.group(0)}"
            for relative, text in v2_pages()
            for m in re.finditer(r"(?i)forceful[ -]relations?\b", text)
        ]
        self.assertEqual([], offenders)

    def test_memory_ingest_path_is_not_called_legacy(self):
        offenders = [
            f"{relative}: {m.group(0)}"
            for relative, text in v2_pages()
            for m in re.finditer(r"(?i)legacy\s+`?memor", text)
        ]
        self.assertEqual([], offenders)


if __name__ == "__main__":
    unittest.main()
