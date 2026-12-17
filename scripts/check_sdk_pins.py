"""Fail when the docs test the SDKs at a version older than the latest release.

The example tests run against the versions pinned in scripts/requirements-test.txt
(hydradb-sdk) and pnpm-lock.yaml (@hydradb/sdk). Users install the latest release,
so a pin that falls behind hides broken samples. The scheduled `sdk-drift`
workflow runs this script. Dependabot opens the bump pull request.

usage: python scripts/check_sdk_pins.py
"""

import json
from pathlib import Path
import re
import sys
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]


def latest(url, path):
    with urlopen(url, timeout=30) as response:
        data = json.load(response)
    for key in path:
        data = data[key]
    return data


def main():
    python_pin = re.search(r"^hydradb-sdk==(\S+)$", (ROOT / "scripts/requirements-test.txt").read_text(), re.M)
    lock = (ROOT / "pnpm-lock.yaml").read_text()
    node_pin = re.search(r"^  '@hydradb/sdk@([^']+)':$", lock, re.M)
    pins = {
        "hydradb-sdk (scripts/requirements-test.txt)": (
            python_pin and python_pin.group(1),
            latest("https://pypi.org/pypi/hydradb-sdk/json", ["info", "version"]),
        ),
        "@hydradb/sdk (pnpm-lock.yaml)": (
            node_pin and node_pin.group(1),
            latest("https://registry.npmjs.org/@hydradb%2fsdk", ["dist-tags", "latest"]),
        ),
    }
    behind = 0
    for name, (pinned, released) in pins.items():
        ok = pinned == released
        behind += not ok
        print(f"{'OK   ' if ok else 'DRIFT'} {name}: tested {pinned}, latest {released}")
        if not ok:
            print(f"::error::The docs examples test {name} {pinned}, but users install {released}. "
                  "Merge the Dependabot bump (or bump the pin) and fix the samples it breaks.")
    return 1 if behind else 0


if __name__ == "__main__":
    sys.exit(main())
