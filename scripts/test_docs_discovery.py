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
        self.assertEqual(expected - hidden - {"essentials/v2/connectors"}, set(links))
        self.assertEqual(len(links), len(set(links)))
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

    def test_agent_links_end_at_llms_txt_without_a_loop(self):
        # These addresses redirect to llms.txt or are gone. A page that still links to
        # one sends an agent in a circle, so nothing published may mention them.
        retired = re.compile(
            r"(?:docs\.hydradb\.com|\]\()/(?:AGENTS|auth\.md|skill\.md|llms-full\.txt)"
            r"|agents\.hydradb\.com|hydradb\.com/llm\.txt"
        )
        config = json.loads((ROOT / "docs.json").read_text())
        redirects = {redirect["source"]: redirect["destination"] for redirect in config["redirects"]}
        for source in ("/AGENTS", "/AGENTS.md"):
            # A full URL: Mintlify adds ".md" to a relative destination of a ".md" source.
            self.assertEqual("https://docs.hydradb.com/llms.txt", redirects[source])
        self.assertNotIn("/llms.txt", redirects)
        self.assertIsNone(retired.search(config["markdown"]["instructions"]))
        for path in [*ROOT.rglob("*.mdx"), ROOT / "llms.txt", ROOT / "skill.md", *(ROOT / "get-started").rglob("*.md")]:
            relative = path.relative_to(ROOT)
            if any(part.startswith(".") or part in {"node_modules", "archive"} for part in relative.parts):
                continue
            with self.subTest(page=str(relative)):
                self.assertIsNone(retired.search(path.read_text()))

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
