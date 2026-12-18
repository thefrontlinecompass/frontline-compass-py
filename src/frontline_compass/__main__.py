"""Command line: ``frontline-compass latest`` / ``python -m frontline_compass latest``."""

from __future__ import annotations

import argparse
import json
import sys
import textwrap
from dataclasses import asdict
from typing import List, Optional

from . import DATASETS, SECTIONS, TYPES, Client, FrontlineCompassError, __version__


def _print_articles(items, as_json: bool) -> None:
    if as_json:
        print(json.dumps([asdict(a) for a in items], ensure_ascii=False, indent=2))
        return
    if not items:
        print("No reports found.")
    for a in items:
        print(f"{(a.published or '')[:16].replace('T', ' ')} GMT  [{a.section}]")
        print(f"  {a.title}")
        print(f"  {a.url}\n")


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(
        prog="frontline-compass",
        description="Sourced Russia-Ukraine war news, key facts and open data from thefrontlinecompass.com",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    p.add_argument("--json", action="store_true", help="print raw JSON")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("latest", help="latest reports")
    s.add_argument("-n", "--limit", type=int, default=10)
    s.add_argument("--section", choices=SECTIONS)
    s.add_argument("--type", choices=TYPES)

    s = sub.add_parser("search", help="search reports")
    s.add_argument("query")
    s.add_argument("-n", "--limit", type=int, default=10)

    s = sub.add_parser("article", help="key facts and sources of one report")
    s.add_argument("slug", help="article slug or URL")

    s = sub.add_parser("dataset", help="download a tracker dataset as CSV")
    s.add_argument("name", choices=DATASETS)
    s.add_argument("-o", "--output", help="file to write (default: stdout)")

    sub.add_parser("alerts", help="current air raid alerts in Ukraine")

    args = p.parse_args(argv)
    c = Client()
    try:
        if args.cmd == "latest":
            _print_articles(c.latest(limit=args.limit, section=args.section, type=args.type), args.json)
        elif args.cmd == "search":
            _print_articles(c.search(args.query, limit=args.limit), args.json)
        elif args.cmd == "article":
            a = c.article(args.slug)
            if args.json:
                print(json.dumps(asdict(a), ensure_ascii=False, indent=2))
            else:
                print(a.title)
                print(textwrap.fill(a.summary, 88))
                print("\nKey facts:")
                for k in a.key_facts:
                    print(f"  [{k.label}] {k.fact} ({k.source})")
                print("\nSources:")
                for src in a.sources:
                    print(f"  - {src.get('name')}: {src.get('url')}")
                print(f"\n{a.url}")
        elif args.cmd == "dataset":
            text = c.dataset_csv(args.name)
            if args.output:
                with open(args.output, "w", encoding="utf-8", newline="") as f:
                    f.write(text)
                print(f"Saved {args.output}", file=sys.stderr)
            else:
                sys.stdout.write(text)
        elif args.cmd == "alerts":
            a = c.air_raid_alerts()
            if args.json:
                print(json.dumps(a, ensure_ascii=False, indent=2))
            else:
                on = [s["name"] for s in a.get("states", []) if s.get("status") == "alert"]
                print(f"{a.get('active', len(on))} regions under an air raid alert (as of {a.get('updated')}).")
                if on:
                    print("Under alert: " + ", ".join(on))
                print("For information only - people in Ukraine should follow official alerts.")
    except FrontlineCompassError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
