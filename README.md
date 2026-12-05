# TikTok Analytics

A small, dependency-free Python CLI that tracks public TikTok video stats
(plays, likes, comments, shares, saves) over time and reports growth.

> Documentation in Arabic: [README.ar.md](README.ar.md)

## Features

- `track`: fetch current stats for one or more video URLs and save a
  timestamped snapshot (append-only JSONL store).
- `account`: fetch account-level stats (followers, likes, videos) for one or
  more profiles.
- `report`: print a per-video growth report from stored snapshots.
- `export`: dump the summary to CSV or JSON.
- Official oEmbed fallback (`--oembed-only`) for metadata-only tracking when
  page scraping is unavailable.

## Usage

```bash
python -m tiktok_analytics track https://www.tiktok.com/@user/video/123...
python -m tiktok_analytics account @user
python -m tiktok_analytics report
python -m tiktok_analytics export stats.csv
```

Short links work too (`vm.tiktok.com/...`); they are resolved automatically.

Options:

```bash
python -m tiktok_analytics --store my.jsonl track <url>
python -m tiktok_analytics track --oembed-only <url>
```

## How it works

- Engagement stats are read from the JSON payload embedded in the public video
  page, using a browser-like User-Agent.
- Metadata (author, title, thumbnail) falls back to TikTok's official
  [oEmbed API](https://www.tiktok.com/oembed), which requires no
  authentication.
- Snapshots are appended to `snapshots.jsonl` next to where you run the tool;
  point `--store` elsewhere to keep multiple datasets.

## Notes

- Only public data is accessed. No login, no private endpoints, no API keys.
- Page scraping depends on TikTok's page structure and may break; if it does,
  `--oembed-only` keeps tracking metadata, and stats resume when the parser is
  updated.
- Respect TikTok's Terms of Service; track only videos you are authorized to
  analyze, and keep request volume low.

## Development

Tests use only the standard library:

```bash
python -m unittest discover -s tests
```
