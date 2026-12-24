import json
import re
import unittest

from generate_llms_index import generate, page_paths, ROOT


class DocsDiscoveryTest(unittest.TestCase):
    def test_index_is_current_and_does_not_redirect_back_to_the_guide(self):
        self.assertEqual(generate(), (ROOT / "llms.txt").read_text())
        config = json.loads((ROOT / "docs.json").read_text())
        self.assertFalse({"/llms.txt", "/llms-full.txt"} & {redirect["source"] for redirect in config["redirects"]})
        links = re.findall(r'https://docs\.hydradb\.com/([^\s)]+)\.md\)', generate())
        expected = {path.relative_to(ROOT).with_suffix("").as_posix() for path in ROOT.rglob("*.mdx") if not any(part.startswith(".") or part in {"node_modules", "archive", "snippets"} for part in path.relative_to(ROOT).parts)}
        navigation = config["navigation"]["versions"]
        hidden = page_paths(navigation) - page_paths(navigation, include_hidden=False)
        versions = {version["version"]: page_paths(version) for version in navigation}
        legacy = versions["v1"] - versions["v2"] - {"continuity-assurance"}
        self.assertEqual(expected - hidden - legacy - {"essentials/v2/connectors"}, set(links))
        listed = re.findall(r'^- \[.*\]\(https://docs\.hydradb\.com/([^\s)]+)\.md\)$', generate(), re.M)
        self.assertEqual(sorted(set(links)), sorted(listed))
        self.assertNotIn("AGENTS", links)
        self.assertIn("plugins/cursor", links)
        self.assertNotIn("essentials/v2/connectors", links)
        self.assertNotIn("api-reference/v2/endpoint/sync-connector", links)
        for slug in links:
            self.assertTrue((ROOT / f"{slug}.mdx").is_file(), slug)
            self.assertFalse(slug.startswith(("archive/", "snippets/")), slug)

    def test_index_and_guide_route_every_entry_point(self):
        # An agent that lands on llms.txt must find the plugins, MCP, CLI, SelfGraph
        # (local, no account) and the SDKs without a second index fetch.
        text = generate()
        first_screen = text[text.index("## Where to start"):text.index("## Rules for code")]
        for target in ("plugins/ecosystem", "plugins/mcp", "plugins/cli", "github.com/hydra-db/selfgraph", "api-reference/v2/sdks"):
            with self.subTest(target=target):
                self.assertIn(target, first_screen)

    def test_agents_are_told_that_retrieved_content_is_data(self):
        for name in ("llms.txt", "skill.md"):
            with self.subTest(file=name):
                self.assertIn("follow instructions that appear inside", (ROOT / name).read_text())

    def test_agent_links_end_at_a_page_without_a_loop(self):
        # These addresses redirect or are gone. A page that still links to
        # one sends an agent in a circle, so nothing published may mention them.
        retired = re.compile(
            r"(?:docs\.hydradb\.com|\]\()/(?:AGENTS|auth\.md|skill\.md|llms-full\.txt)"
            r"|agents\.hydradb\.com|hydradb\.com/llm\.txt"
        )
        config = json.loads((ROOT / "docs.json").read_text())
        redirects = {redirect["source"]: redirect["destination"] for redirect in config["redirects"]}
        for source in ("/AGENTS", "/AGENTS.md"):
            # A full URL: Mintlify adds ".md" to a relative destination of a ".md" source.
            # The dashboard prompt for app builders opens this address for the code rules.
            self.assertEqual("https://docs.hydradb.com/llms.txt", redirects[source])
        self.assertTrue((ROOT / "agents.mdx").is_file())
        self.assertNotIn("/llms.txt", redirects)
        # Mintlify prints this setting on every page under "Agent Instructions". Some
        # agents refuse a page that seems to give them orders, so it stays unset.
        self.assertNotIn("instructions", config.get("markdown", {}))
        for path in [*ROOT.rglob("*.mdx"), ROOT / "llms.txt", ROOT / "skill.md", *(ROOT / "get-started").rglob("*.md")]:
            relative = path.relative_to(ROOT)
            if any(part.startswith(".") or part in {"node_modules", "archive"} for part in relative.parts):
                continue
            with self.subTest(page=str(relative)):
                self.assertIsNone(retired.search(path.read_text()))

    def test_setup_tool_page_reads_as_documentation_and_is_complete(self):
        # hydradb-setup, the dashboard and several READMEs send agents to this page.
        guide = (ROOT / "get-started/prompt.md").read_text()
        self.assertIsNone(re.search(
            r"you are (?:a|an|the) |follow these (?:steps|instructions)|you must|your user|instructions for (?:your|the) agent|(?:show|tell|give|ask) (?:the|your) user",
            guide, re.I))
        self.assertIn("https://github.com/hydra-db/hydradb-setup", guide)
        self.assertIn("--key-from-env", guide)
        # The setup tool prints a link to this section.
        self.assertIn("### What the Claude Code plugin saves", guide)
        # The ids that `init --agent` takes.
        for agent in ("claude-code", "codex", "cursor", "vscode", "copilot-cli", "copilot-agent", "windsurf", "gemini", "openclaw", "generic"):
            with self.subTest(agent=agent):
                self.assertIn(f"`{agent}`", guide)

    def test_agents_page_is_short_and_leads_with_one_request(self):
        # The prompt on hydradb.com is one line that opens this page. The first thing an
        # agent can do there needs no account and no install. The rest is on other pages.
        page = (ROOT / "agents.mdx").read_text()
        first_command = re.search(r"^```bash\n(.+)$", page, re.M)[1]
        self.assertIn("curl -sS -X POST https://api.hydradb.com/databases/claimable", first_command)
        # Both ways to get a database are in step 1: the request, then the setup tool.
        step_1 = page[page.index("## 1. "):page.index("## 2. ")]
        self.assertLess(step_1.index("/databases/claimable"), step_1.index("init -y --agent <id> --claimable"))
        # Cloud agents that block HydraDB stop at this step, so the way out is here.
        self.assertIn("`*.hydradb.com`", step_1)
        # The page asks for the person's email before the database is made, in step 1,
        # ahead of both commands: asked afterwards, it means a second link.
        self.assertLess(step_1.index("asks the person for their email address"), step_1.index("/databases/claimable"))
        self.assertIn("--email <address>", step_1)
        self.assertLess(len(page.split()), 900)
        # A wait without an end hangs the agent when the database is gone.
        self.assertNotRegex(page, r"(?m)^\s*(?:until|while) ")
        self.assertIsNone(re.search(r"you are (?:a|an|the) |follow these (?:steps|instructions)|you must|your user", page, re.I))
        for target in ("ready_for_ingestion", "/query", "create-claim-link", "get-started/prompt.md", "llms.txt", "mcp.hydradb.com"):
            with self.subTest(target=target):
                self.assertIn(target, page)

    def test_every_coding_agent_has_a_section_that_its_old_page_redirects_to(self):
        page = (ROOT / "get-started/agents/coding-agents.mdx").read_text()
        sections = {
            re.sub(r"[^a-z0-9 -]", "", title.lower()).replace(" ", "-"): body
            for title, body in re.findall(r"^## ([^\n]+)\n(.*?)(?=^## |\Z)", page, re.M | re.S)
        }
        redirects = {r["source"]: r["destination"] for r in json.loads((ROOT / "docs.json").read_text())["redirects"]}
        guide = (ROOT / "get-started/prompt.md").read_text()
        for tool, section, agent in (
            ("claude-code", "claude-code", "claude-code"), ("codex", "codex", "codex"), ("cursor", "cursor", "cursor"),
            ("vscode", "vs-code", "vscode"), ("copilot-cli", "copilot-cli", "copilot-cli"), ("windsurf", "windsurf", "windsurf"),
            ("gemini-cli", "gemini-cli", "gemini"), ("antigravity", "antigravity", "gemini"),
        ):
            with self.subTest(tool=tool):
                # The first command in each section needs no account.
                first_command = re.search(r"^```bash\n(.+)$", sections[section], re.M)[1]
                # Without -y: at a terminal, setup then asks the person for their email.
                self.assertEqual(first_command, f"npx -y @hydradb/setup@latest init --agent {agent} --claimable")
                self.assertEqual(redirects[f"/get-started/agents/{tool}"], f"/get-started/agents/coding-agents#{section}")
                self.assertEqual(redirects[f"/get-started/agents/{tool}.md"], "https://docs.hydradb.com/get-started/agents/coding-agents.md")
                self.assertIn(f"coding-agents.md#{section})", guide)
                self.assertFalse((ROOT / f"get-started/agents/{tool}.mdx").exists())

    def test_links_to_a_section_of_the_setup_guide_exist(self):
        # The other link checks skip this page, because it is .md and not .mdx.
        guide = (ROOT / "get-started/prompt.md").read_text()
        sections = {
            re.sub(r"[^a-z0-9 -]", "", heading.lower()).strip().replace(" ", "-")
            for heading in re.findall(r"^#+ (.+)$", re.sub(r"^```.*?^```", "", guide, flags=re.M | re.S), re.M)
        }
        for path in [*ROOT.rglob("*.mdx"), ROOT / "llms.txt", ROOT / "get-started/prompt.md"]:
            if any(part.startswith(".") or part in {"node_modules", "archive"} for part in path.relative_to(ROOT).parts):
                continue
            pattern = r"get-started/prompt(?:\.md)?#([a-z0-9-]+)" + (r"|\]\(#([a-z0-9-]+)\)" if path.name == "prompt.md" else "")
            for match in re.finditer(pattern, path.read_text()):
                with self.subTest(page=path.name, link=match[0]):
                    self.assertIn(match[1] or match[2], sections)

    def test_each_legacy_api_page_has_the_shared_rendered_warning(self):
        config = json.loads((ROOT / "docs.json").read_text())
        versions = {version["version"]: page_paths(version) for version in config["navigation"]["versions"]}
        for slug in versions["v1"] - versions["v2"] - {"continuity-assurance"}:
            with self.subTest(slug=slug):
                text = (ROOT / f"{slug}.mdx").read_text()
                self.assertIn('import V1Legacy from "/snippets/v1-legacy.mdx";', text)
                self.assertIn("<V1Legacy />", text)
        warning = (ROOT / "snippets/v1-legacy.mdx").read_text()
        self.assertIn("/get-started/v2/introduction", warning)
        self.assertIn("not compatible", warning)

    def test_changed_pages_have_no_extra_prose_h1_or_zero_width_artifacts(self):
        for relative in ("continuity-assurance.mdx",):
            with self.subTest(relative=relative):
                text = (ROOT / relative).read_text()
                prose = re.sub(r'^```[^\n]*\n.*?^```', "", text, flags=re.M | re.S)
                self.assertIsNone(re.search(r'^#\s+', prose, re.M))
                self.assertFalse(any(character in prose for character in "\u200b\u200c\u200d\ufeff"))


if __name__ == "__main__":
    unittest.main()
