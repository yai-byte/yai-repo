#!/usr/bin/env python3
"""Apply static package overrides to the generated yai repo index.

Usage: python3 scripts/apply-overrides.py <overrides.json> <index.json>

Each override entry is matched to the index package with the same id. Fields
present in the override replace the existing ones (source is replaced as a
whole); fields omitted keep the value from the generated index (name, summary,
license, ...). Override ids missing from the index are appended as new packages.
Resolver-generated fields are always stripped so a stale download_url from a
previous crawl run cannot survive a source-type change.

The file is written in the same JSON layout the yai resolver uses, so the
output stays byte-stable between daily runs.
"""

import json
import sys

RESOLVER_FIELDS = (
    "download_url",
    "download_urls",
    "resolved_at",
    "arch",
    "version",
    "source_origin",
)


def main() -> int:
    if len(sys.argv) != 3:
        print(
            "usage: apply-overrides.py <overrides.json> <index.json>",
            file=sys.stderr,
        )
        return 2

    overrides_path, index_path = sys.argv[1], sys.argv[2]

    with open(overrides_path, encoding="utf-8") as f:
        raw = json.load(f)
    rules = raw.get("packages", []) if isinstance(raw, dict) else raw
    if not isinstance(rules, list):
        print(
            f"apply-overrides: {overrides_path}: 'packages' must be a list",
            file=sys.stderr,
        )
        return 1

    with open(index_path, encoding="utf-8") as f:
        index = json.load(f)
    if index.get("schema_version") != 1 or not isinstance(
        index.get("packages"), list
    ):
        print(
            f"apply-overrides: {index_path}: not a schema_version 1 repo index",
            file=sys.stderr,
        )
        return 1

    packages = index["packages"]
    by_id = {pkg.get("id"): i for i, pkg in enumerate(packages)}

    for rule in rules:
        if not isinstance(rule, dict):
            print("apply-overrides: override entry must be an object", file=sys.stderr)
            return 1
        pkg_id = rule.get("id")
        if not isinstance(pkg_id, str) or not pkg_id:
            print("apply-overrides: override entry is missing a string 'id'", file=sys.stderr)
            return 1
        if "source" in rule and not isinstance(rule["source"], dict):
            print(
                f"apply-overrides: {pkg_id}: 'source' must be an object",
                file=sys.stderr,
            )
            return 1

        patch = dict(rule)
        for key in RESOLVER_FIELDS:
            patch.pop(key, None)

        if pkg_id in by_id:
            merged = dict(packages[by_id[pkg_id]])
            merged.update(patch)
            # Drop fields written by a previous resolve/crawl run: they belong
            # to the old source and must not shadow the overridden one.
            for key in RESOLVER_FIELDS:
                merged.pop(key, None)
            packages[by_id[pkg_id]] = merged
            action = "updated"
        else:
            packages.append(patch)
            by_id[pkg_id] = len(packages) - 1
            action = "added"

        source = packages[by_id[pkg_id]].get("source", {})
        source_type = source.get("type", "?") if isinstance(source, dict) else "?"
        print(f"apply-overrides: {action} {pkg_id} (source={source_type})")

    with open(index_path, "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
