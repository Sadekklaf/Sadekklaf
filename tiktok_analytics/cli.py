"""Command-line interface for TikTok Analytics."""

import argparse
import sys

from . import __version__
from .fetch import FetchError, fetch_oembed
from .store import Store, export_csv, export_json, summarize
from .web import fetch_account, fetch_stats


def build_parser():
    parser = argparse.ArgumentParser(
        prog="tiktok-analytics",
        description="Track public TikTok video stats over time.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument(
        "--store", default="snapshots.jsonl",
        help="path to the snapshots file (default: snapshots.jsonl)",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    track = subparsers.add_parser("track", help="fetch current stats for videos")
    track.add_argument("urls", nargs="+", help="TikTok video URLs")
    track.add_argument(
        "--oembed-only", action="store_true",
        help="use only the official oEmbed API (metadata, no engagement stats)",
    )

    account = subparsers.add_parser(
        "account", help="fetch account stats (followers, likes, videos)"
    )
    account.add_argument("handles", nargs="+", help="TikTok handles (with or without @)")

    report = subparsers.add_parser("report", help="show growth per video")
    report.add_argument("--top", type=int, default=None, help="limit output to N videos")

    export = subparsers.add_parser("export", help="export the summary to a file")
    export.add_argument("path", help="output file path (.csv or .json)")

    return parser


def cmd_track(args):
    store = Store(args.store)
    failures = 0
    for url in args.urls:
        try:
            snapshot = fetch_stats(url) if not args.oembed_only else {}
            if args.oembed_only:
                metadata = fetch_oembed(url)
                snapshot = dict(metadata)
                snapshot["url"] = url
                snapshot["video_id"] = url.rstrip("/").split("/")[-1]
            store.append(snapshot)
            counts = ", ".join(
                f"{field}={snapshot[field]}"
                for field in ("plays", "likes", "comments", "shares")
                if snapshot.get(field) is not None
            )
            print(f"{snapshot.get('url') or url}: {counts or 'metadata only'}")
        except FetchError as exc:
            failures += 1
            print(f"{url}: FAILED ({exc})", file=sys.stderr)
    return 1 if failures else 0


def cmd_account(args):
    store = Store(args.store)
    failures = 0
    for handle in args.handles:
        try:
            snapshot = fetch_account(handle)
            store.append(snapshot)
            print(
                f"@{snapshot['author']}: followers={snapshot.get('followers')}, "
                f"likes={snapshot.get('likes')}, videos={snapshot.get('videos')}"
            )
        except FetchError as exc:
            failures += 1
            print(f"@{handle.lstrip('@')}: FAILED ({exc})", file=sys.stderr)
    return 1 if failures else 0


def cmd_report(args):
    records = Store(args.store).load()
    rows = summarize(records)
    if args.top:
        rows = rows[: args.top]
    if not rows:
        print("No snapshots yet. Track some videos first:")
        print("  tiktok-analytics track <video-url>")
        return 0
    header = f"{'video':<20}{'plays':>12}{'likes':>10}{'comments':>10}{'shares':>8}{'snaps':>7}"
    print(header)
    print("-" * len(header))
    for row in rows:
        if row["video_id"].startswith("@"):
            print(
                f"{row['video_id']:<20}followers={row['followers']:,}  "
                f"likes={row['likes']:,}  videos={row['videos']:,}  "
                f"snaps={row['snapshots']}"
            )
            growth = ", ".join(
                f"{field}+{row[field + '_delta']:,}"
                for field in ("followers", "likes", "videos")
                if row[field + "_delta"]
            )
            if growth:
                print(f"  growth: {growth}")
            continue
        print(
            f"{(row.get('author') or row['video_id'])[:19]:<20}"
            f"{row['plays']:>12,}{row['likes']:>10,}"
            f"{row['comments']:>10,}{row['shares']:>8,}"
            f"{row['snapshots']:>7}"
        )
        growth = ", ".join(
            f"{field}+{row[field + '_delta']:,}"
            for field in ("plays", "likes", "comments", "shares")
            if row[field + "_delta"]
        )
        if growth:
            print(f"  growth: {growth}")
        if row.get("title"):
            print(f"  title: {row['title']}")
    return 0


def cmd_export(args):
    records = Store(args.store).load()
    path = args.path.lower()
    if path.endswith(".csv"):
        output = export_csv(records, args.path)
    else:
        output = export_json(records, args.path)
    print(f"Exported {len(records)} snapshots to {output}")
    return 0


COMMANDS = {"track": cmd_track, "account": cmd_account, "report": cmd_report, "export": cmd_export}


def main(argv=None):
    args = build_parser().parse_args(argv)
    return COMMANDS[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
