import unittest
from types import SimpleNamespace
from unittest import mock

import test_docs_examples


class RequestFieldTableTest(unittest.TestCase):
    def test_markdown_and_html_rows_expose_the_same_fields(self):
        tables = (
            '| <Field name="database" type="string" required /> | Target database. |\n'
            '| <Field name="collection" type="string" /> | Target collection. |',
            '<table><tr><td><Field name="database" type="string" required /></td><td>Target database.</td></tr>'
            '<tr><td><Field name="collection" type="string" /></td><td>Target collection.</td></tr></table>',
            '<table>\n  <tr>\n    <td>\n      <Field name="database" type="string" required />\n    </td>\n  </tr>\n'
            '  <tr>\n    <td>\n      <Field name="collection" type="string" />\n    </td>\n  </tr>\n</table>',
        )
        for table in tables:
            with self.subTest(table=table):
                self.assertEqual(["database", "collection"], test_docs_examples.documented_field_names(table))

    def test_ingest_form_table_retains_all_eight_fields(self):
        page = test_docs_examples.ROOT / "api-reference/v2/endpoint/ingest-context.mdx"
        table = page.read_text().split("## Form fields", 1)[1].split("## ", 1)[0]
        self.assertEqual(
            ["type", "database", "collection", "upsert", "documents", "document_metadata", "graph_payload", "memories"],
            test_docs_examples.documented_field_names(table),
        )

    def test_html_rows_cannot_hide_invalid_request_fields(self):
        for name, message in (
            ("unpublished_request_field", "unpublished_request_field"),
            ("attributes", "internal field attributes"),
        ):
            source = (
                '---\nopenapi: "api-reference/v2/openapi.json POST /context/ingest"\n---\n'
                f'<table><tr><td><Field name="{name}" type="string" /></td><td>Invalid field.</td></tr></table>'
            )
            page = SimpleNamespace(name="synthetic-request.mdx", read_text=lambda: source)
            check = test_docs_examples.EndpointPages("test_documented_fields_exist_in_the_spec")
            with self.subTest(field=name), mock.patch.object(test_docs_examples.EndpointPages, "PAGES", [page]):
                with self.assertRaisesRegex(AssertionError, message):
                    check.test_documented_fields_exist_in_the_spec()


if __name__ == "__main__":
    unittest.main()
