#!/usr/bin/env python3
"""Fetch the trunk theme.json schema into ``mirrors/``, against its sha256.

The mirrors pattern (ADR 0012) runs on two named parts: the artifact and the
manifest that records where it came from. For the handbooks the manifest is a
URL list and the sha is whatever upstream says today; a *spec* is different —
the generator validates every ``theme.json`` against this file, so a silent
upstream revision would change what the gate accepts without anything
noticing. This tool therefore refuses a fetch whose bytes do not match the
sha256 already recorded in the manifest: an upstream change is a deliberate
two-step (update the manifest, then fetch), never a surprise.

Run from a checkout, stdlib only, no arguments beyond the optional paths::

    python3 mirrors/tools/fetch_theme_json_schema.py
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

MIRRORS = Path(__file__).resolve().parent.parent
MANIFEST = MIRRORS / "manifests/theme-json-schema.json"
ARTIFACT = MIRRORS / "theme-json-schema.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--out", type=Path, default=ARTIFACT)
    args = parser.parse_args()

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    url = manifest["url"]
    expected = manifest["sha256"]

    print(f"fetching {url}")
    with urllib.request.urlopen(url, timeout=30) as response:
        body = response.read()

    digest = hashlib.sha256(body).hexdigest()
    if digest != expected:
        print(
            f"refused: the schema at {url} hashes to {digest}, but the "
            f"manifest records {expected}.\n"
            "Upstream has moved. Read the diff, update the manifest's sha256, "
            "then run this again — a spec the gate validates against does not "
            "change as a surprise.",
            file=sys.stderr,
        )
        return 1

    args.out.write_bytes(body)
    print(f"wrote {args.out} ({len(body)} bytes, sha256 {digest})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
