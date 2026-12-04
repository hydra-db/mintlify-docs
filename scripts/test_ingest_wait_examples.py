"""Exercise the documented indexing waits with offline SDK stubs."""

from dataclasses import dataclass
from inspect import signature
import os
from pathlib import Path
import unittest
from unittest import mock

import httpx
import hydra_db
from hydra_db import types as sdk

from test_docs_examples import GUIDE, ROOT, blocks


QUICKSTART = ROOT / "get-started/v2/quickstart.mdx"
SDKS = ROOT / "api-reference/v2/sdks.mdx"
SOURCE_STATUS = ROOT / "api-reference/v2/endpoint/source-status.mdx"


def example_block(page, language, marker):
    (block,) = [(line, source) for line, source in blocks(language, page) if marker in source]
    return block


@dataclass
class Example:
    page: Path
    block: tuple[int, str]
    before: tuple[tuple[int, str], ...] = ()
    after: tuple[tuple[int, str], ...] = ()
    waits: int = 1
    queries: int = 0
    pending: str = "graph_creation"
    ready: tuple[str, ...] = ("completed",)

    @property
    def location(self):
        return f"{self.page.relative_to(ROOT)}:{self.block[0]}"


def checked(method, handler):
    sdk_signature = signature(method)

    def call(*args, **kwargs):
        sdk_signature.bind(*args, **kwargs)
        return handler(*args, **kwargs)

    return call


class IngestWaitExamples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        searchable, graph_complete = [
            block for block in blocks("python", SOURCE_STATUS) if "while True:" in block[1]
        ]
        cls.examples = (
            Example(QUICKSTART, example_block(QUICKSTART, "python", "client.context.status("),
                    before=(example_block(QUICKSTART, "python", "from hydra_db import HydraDB"),),
                    waits=2, queries=1),
            Example(SDKS, example_block(SDKS, "python", "client.context.status("),
                    after=(example_block(SDKS, "python", "knowledge = client.query("),),
                    waits=2, queries=3),
            Example(GUIDE, example_block(GUIDE, "python", "client.context.status("), queries=1),
            Example(SOURCE_STATUS, searchable, pending="processing", ready=("completed", "graph_creation")),
            Example(SOURCE_STATUS, graph_complete),
        )

    def run_example(self, example, states, events, *, allow_sleep=False):
        states = iter(states)

        def status(*, ids, **kwargs):
            state = next(states, None)
            self.assertIsNotNone(state, "the example polled after its final status")
            events.append(state)
            return sdk.HandlerEnvelopeIngestionV2BatchProcessingStatus(
                data=sdk.IngestionV2BatchProcessingStatus(statuses=[
                    sdk.IngestionV2ProcessingStatus(
                        id=id_, indexing_status=state,
                        error_message="No readable text" if state == "errored" else None,
                    )
                    for id_ in ids
                ]),
            )

        def sleep(seconds):
            events.append("sleep")
            self.assertTrue(allow_sleep, "the example slept after a terminal status")

        def query(**kwargs):
            events.append("query")
            return sdk.HandlerEnvelopeSearchV2RetrievalResult(
                data=sdk.SearchV2RetrievalResult(chunks=[]),
            )

        def no_network(request):
            self.fail(f"the example called an unstubbed API method: {request.method} {request.url.path}")

        with httpx.Client(transport=httpx.MockTransport(no_network)) as http_client:
            client = hydra_db.HydraDB(token="test", httpx_client=http_client)
            ready = sdk.HandlerEnvelopeTenantsInfraStatusResponseV2(
                data=sdk.TenantsInfraStatusResponseV2(
                    database="my_first_database",
                    infra=sdk.TenantsInfraV2(ready_for_ingestion=True),
                ),
            )
            queued = sdk.HandlerEnvelopeIngestionV2IngestResponse(
                data=sdk.IngestionV2IngestResponse(results=[
                    sdk.IngestionV2IngestResultItem(id="source_1", status="queued"),
                ]),
            )
            client.databases.create = checked(client.databases.create, lambda **kwargs: None)
            client.databases.status = checked(client.databases.status, lambda **kwargs: ready)
            client.context.ingest = checked(client.context.ingest, lambda **kwargs: queued)
            client.context.status = checked(client.context.status, status)
            client.query = checked(client.query, query)
            constructor = checked(hydra_db.HydraDB, lambda **kwargs: client)
            scope = {"client": client}
            with mock.patch.object(hydra_db, "HydraDB", constructor), \
                    mock.patch.dict(os.environ, {"HYDRADB_API_KEY": "test"}), \
                    mock.patch("builtins.open", mock.mock_open(read_data=b"# Refund policy\n")), \
                    mock.patch("builtins.print"), mock.patch("time.sleep", sleep):
                for line, source in (*example.before, example.block, *example.after):
                    exec(compile(source, f"{example.page.relative_to(ROOT)}:{line}", "exec"), scope)

    def test_errored_raises_without_sleeping_repolling_or_querying(self):
        for example in self.examples:
            with self.subTest(example=example.location):
                events = []
                with self.assertRaisesRegex(RuntimeError, "No readable text|Indexing failed|processing failed"):
                    self.run_example(example, ["errored"], events)
                self.assertEqual(["errored"], events)

    def test_pending_status_repolls_before_proceeding(self):
        for example in self.examples:
            with self.subTest(example=example.location):
                events = []
                states = [example.pending, "completed"] * example.waits
                self.run_example(example, states, events, allow_sleep=True)
                self.assertEqual([example.pending, "sleep", "completed"] * example.waits
                                 + ["query"] * example.queries, events)

    def test_ready_status_proceeds_without_sleeping(self):
        for example in self.examples:
            for state in example.ready:
                with self.subTest(example=example.location, state=state):
                    events = []
                    states = [state] * example.waits
                    self.run_example(example, states, events)
                    self.assertEqual(states + ["query"] * example.queries, events)

    def test_typescript_quickstart_returns_on_completed_and_throws_on_errored(self):
        _, source = example_block(QUICKSTART, "typescript", "client.context.status(")
        self.assertRegex(source, r'(?m)^\s*if \(status\.indexingStatus === "completed"\) return;')
        self.assertRegex(source, r'(?m)^\s*if \(status\.indexingStatus === "errored"\) throw new Error\(')


if __name__ == "__main__":
    unittest.main()
