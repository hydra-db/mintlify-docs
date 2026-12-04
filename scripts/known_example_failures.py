"""Docs examples that fail today for a reason that a pull request still open decides.

The example tests (test_docs_examples.py, test_cookbooks.py) call `allowed()`
when a block fails. If an entry below names the same check and page, and the
error text contains the entry's `error`, the block is reported and does not fail
the run. Every other failure fails the run.

Rules:
- Add an entry only when the fix depends on a decision that is still open. Fix a
  plain doc bug in the doc.
- An entry that no failing block matches fails the run. When the fix lands,
  delete the entry in the same pull request.
- CI prints each allowed block as a GitHub warning, so the list stays visible.
"""

import sys

APP_KNOWLEDGE = (
    "app_knowledge is x-internal in the API but the docs still teach it; decision D9 in "
    "https://github.com/hydra-db/mintlify-docs/pull/400 (OSS-119)"
)
SPEC_SYNC = (
    "the checked-in openapi.json is older than the API (no acl_inherit); "
    "https://github.com/hydra-db/mintlify-docs/pull/400 syncs it (OSS-119)"
)
REQUEST_KWARG = (
    "hydradb-sdk 2.1.8 removed request= from update_resource_acl; "
    "https://github.com/hydra-db/mintlify-docs/pull/407 fixes the samples (OSS-118)"
)

# check: python (v2 page blocks), cookbook, curl, fields, typescript.
KNOWN = [
    {"check": "python", "page": "api-reference/v2/endpoint/ingest-context.mdx", "error": "app_knowledge", "why": APP_KNOWLEDGE},
    {"check": "python", "page": "essentials/v2/context.mdx", "error": "app_knowledge", "why": APP_KNOWLEDGE},
    {"check": "python", "page": "essentials/v2/metadata.mdx", "error": "app_knowledge", "why": APP_KNOWLEDGE},
    {"check": "python", "page": "api-reference/v2/endpoint/update-connector-resource.mdx", "error": "argument 'request'", "why": REQUEST_KWARG},
    {"check": "python", "page": "essentials/v2/connectors.mdx", "error": "argument 'request'", "why": REQUEST_KWARG},
    {"check": "cookbook", "page": "cookbooks/v2/chief-of-staff.mdx", "error": "app_knowledge", "why": APP_KNOWLEDGE},
    {"check": "cookbook", "page": "cookbooks/v2/competitive-intelligence.mdx", "error": "app_knowledge", "why": APP_KNOWLEDGE},
    {"check": "cookbook", "page": "cookbooks/v2/glean.mdx", "error": "app_knowledge", "why": APP_KNOWLEDGE},
    {"check": "cookbook", "page": "cookbooks/v2/personal-assistant.mdx", "error": "app_knowledge", "why": APP_KNOWLEDGE},
    {"check": "curl", "page": "AGENTS.mdx", "error": "app_knowledge", "why": APP_KNOWLEDGE},
    {"check": "curl", "page": "api-reference/v2/endpoint/ingest-context.mdx", "error": "app_knowledge", "why": APP_KNOWLEDGE},
    {"check": "curl", "page": "essentials/v2/context.mdx", "error": "app_knowledge", "why": APP_KNOWLEDGE},
    {"check": "curl", "page": "essentials/v2/metadata.mdx", "error": "app_knowledge", "why": APP_KNOWLEDGE},
    {"check": "curl", "page": "essentials/v2/connectors.mdx", "error": "acl_inherit", "why": SPEC_SYNC},
    {"check": "fields", "page": "api-reference/v2/endpoint/ingest-context.mdx", "error": "app_knowledge", "why": APP_KNOWLEDGE},
    {"check": "typescript", "page": "AGENTS.mdx", "error": "appKnowledge", "why": APP_KNOWLEDGE},
    {"check": "typescript", "page": "api-reference/v2/endpoint/ingest-context.mdx", "error": "appKnowledge", "why": APP_KNOWLEDGE},
    {"check": "typescript", "page": "essentials/v2/context.mdx", "error": "appKnowledge", "why": APP_KNOWLEDGE},
    {"check": "typescript", "page": "essentials/v2/metadata.mdx", "error": "appKnowledge", "why": APP_KNOWLEDGE},
]


class KnownFailures:
    """The allow-list entries for one check, and the blocks they matched in this run."""

    def __init__(self, check):
        self.check = check
        self.entries = [entry for entry in KNOWN if entry["check"] == check]
        self.hits = []  # (entry, "page:line", first line of the error)

    def allowed(self, where, error):
        """True when `where` ("page:line") failed with a known error. Records the hit."""
        page = where.split(":")[0]
        for entry in self.entries:
            if entry["page"] == page and entry["error"] in error:
                self.hits.append((entry, where, error.strip().split("\n")[0][:200]))
                return True
        return False

    def report(self, test, checked, unit="blocks"):
        """Print the allowed blocks and fail on entries that no block matched."""
        out = sys.__stdout__  # Workflow commands (::warning) are read from stdout.
        out.write(f"\n[{self.check}] {checked} {unit} checked, {len(self.hits)} known failures allowed\n")
        for entry, where, error in self.hits:
            page, _, line = where.partition(":")
            location = f"file={page},line={line}" if line.isdigit() else f"file={page}"
            out.write(f"::warning {location}::KNOWN FAILURE [{self.check}] {where}: {error} -- {entry['why']}\n")
        matched = {id(entry) for entry, _, _ in self.hits}
        stale = [f"{entry['page']} ({entry['error']})" for entry in self.entries if id(entry) not in matched]
        test.assertEqual([], stale, f"these [{self.check}] known failures now pass: "
                                    "delete them from scripts/known_example_failures.py")
