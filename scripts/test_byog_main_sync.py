import json
import re
import unittest
from pathlib import Path
from unittest import mock

import test_docs_examples


ROOT = Path(__file__).resolve().parents[1]


class ManagedGraphMainSyncTest(unittest.TestCase):
    def test_reference_keeps_entity_identity_and_shared_node_limits(self):
        guide = (ROOT / "api-reference/v2/byog.mdx").read_text()
        normalized = re.sub(r"\s+", " ", guide)
        for fact in (
            "### Key entities by your own ID",
            "within a database and collection",
            "never merges an entity that has an `id` with another one by name",
            "256 bytes",
            "leading or trailing spaces or control characters",
            "With an `id`, `namespace` is not used",
            "32 lowercase hex digits",
            "their relations count together",
        ):
            with self.subTest(fact=fact):
                self.assertIn(fact, normalized)
        graphs = [json.loads(value) for value in re.findall(r"-F 'graph_payload=(\{.*?\})'", guide, re.S)]
        self.assertGreaterEqual(len(graphs), 2)
        for graph in graphs:
            self.assertEqual(graph["billing-policy-doc"]["entities"]["alice"]["id"], "emp-1001")

    def test_reference_keeps_source_graph_replacement_without_deleting_other_sources(self):
        guide = re.sub(r"\s+", " ", (ROOT / "api-reference/v2/byog.mdx").read_text())
        for fact in (
            "### Replace a graph",
            "Ingest upserts by default (`upsert=true`)",
            "you do not need to delete the source first",
            "The new graph replaces the old one",
            "Other sources keep theirs",
            "re-chunks and re-embeds",
            "`upsert=false` refuses it",
            'error_code: "E9003"',
        ):
            with self.subTest(fact=fact):
                self.assertIn(fact, guide)

    def test_ingest_reference_links_to_the_relocated_identity_and_replacement_sections(self):
        reference = (ROOT / "api-reference/v2/endpoint/ingest-context.mdx").read_text()
        for anchor in ("key-entities-by-your-own-id", "replace-a-graph"):
            with self.subTest(anchor=anchor):
                self.assertIn(f"(/api-reference/v2/byog#{anchor})", reference)
                self.assertNotIn(f"(/essentials/v2/bring-your-own-graph#{anchor})", reference)

    def test_relocated_raw_http_guide_runs_every_python_block_with_spec_checked_requests(self):
        fake = test_docs_examples.FakeHydraDB(self)
        namespace = {"__name__": "__main__"}
        page = ROOT / "api-reference/v2/byog.mdx"
        blocks = test_docs_examples.blocks("python", page)
        with mock.patch.dict("sys.modules", {
            "requests": test_docs_examples.fake_requests(fake),
            "neo4j": test_docs_examples.fake_neo4j(),
        }), mock.patch("builtins.print"):
            for line, source in blocks:
                exec(compile(source, f"{page.name}:{line}", "exec"), namespace)
        self.assertEqual(5, len(blocks))
        self.assertEqual([], fake.failures)
        self.assertEqual(["POST /byog/query"] * 9, fake.calls)

    def test_legacy_guide_anchor_is_retained_without_an_empty_link(self):
        guide = (ROOT / "api-reference/v2/byog.mdx").read_text()
        self.assertIn('<span id="using-byog-without-cypher" />', guide)
        self.assertNotIn('<a id="using-byog-without-cypher"></a>', guide)


if __name__ == "__main__":
    unittest.main()
