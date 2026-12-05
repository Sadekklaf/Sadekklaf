"""Append-only JSONL snapshot store for tracked videos."""

import csv
import json
import os
from datetime import datetime, timezone

FIELDS = ("video_id", "url", "author", "title", "plays", "likes",
          "comments", "shares", "saves", "followers", "following",
          "videos", "nickname", "provider", "tracked_at")
NUMERIC_FIELDS = ("plays", "likes", "comments", "shares", "saves",
                  "followers", "following", "videos")


class Store:
    def __init__(self, path):
        self.path = path

    def append(self, snapshot):
        directory = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(directory, exist_ok=True)
        record = {field: snapshot.get(field) for field in FIELDS}
        if not record.get("tracked_at"):
            record["tracked_at"] = datetime.now(timezone.utc).isoformat()
        with open(self.path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    def load(self):
        if not os.path.exists(self.path):
            return []
        records = []
        with open(self.path, encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if line:
                    records.append(json.loads(line))
        return records


def group_by_video(records):
    videos = {}
    for record in records:
        videos.setdefault(record.get("video_id"), []).append(record)
    for snapshots in videos.values():
        snapshots.sort(key=lambda item: item.get("tracked_at") or "")
    return videos


def summarize(records):
    """Summarize growth between the first and last snapshot per video."""
    rows = []
    for video_id, snapshots in group_by_video(records).items():
        if not video_id:
            continue
        first, last = snapshots[0], snapshots[-1]
        row = {
            "video_id": video_id,
            "url": last.get("url") or first.get("url"),
            "author": last.get("author") or first.get("author"),
            "title": (last.get("title") or first.get("title") or "")[:60],
            "snapshots": len(snapshots),
            "first_seen": first.get("tracked_at"),
            "last_seen": last.get("tracked_at"),
        }
        for field in NUMERIC_FIELDS:
            start = first.get(field) or 0
            end = last.get(field) or 0
            row[field] = end
            row[f"{field}_delta"] = end - start
        rows.append(row)
    rows.sort(key=lambda item: item.get("last_seen") or "")
    return rows


def export_csv(records, path):
    rows = summarize(records)
    fieldnames = list(rows[0].keys()) if rows else list(summarize([{
        "video_id": "x", "tracked_at": "x"}])[0].keys())
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    return path


def export_json(records, path):
    rows = summarize(records)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(rows, handle, ensure_ascii=False, indent=2)
    return path
