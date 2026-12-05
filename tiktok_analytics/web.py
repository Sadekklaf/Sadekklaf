"""Extract video metadata and engagement stats from a TikTok video page."""

import json
import re

from .fetch import FetchError, http_get, resolve_redirect

REHYDRATION_RE = re.compile(
    r'<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>', re.S
)
VIDEO_URL_RE = re.compile(r"/@([\w.\-]+)/video/(\d+)")

STATS_FIELDS = (
    ("playCount", "plays"),
    ("diggCount", "likes"),
    ("commentCount", "comments"),
    ("shareCount", "shares"),
    ("collectCount", "saves"),
)
STATS_V2_FIELDS = (
    ("playCount", "plays"),
    ("diggCount", "likes"),
    ("commentCount", "comments"),
    ("shareCount", "shares"),
    ("collectCount", "saves"),
)


class ParseError(FetchError):
    pass


def canonical_url(url):
    """Normalize any TikTok video URL to https://www.tiktok.com/@user/video/id."""
    path = url.split("?", 1)[0]
    match = VIDEO_URL_RE.search(path)
    if match:
        author, video_id = match.groups()
        return f"https://www.tiktok.com/@{author}/video/{video_id}", video_id, author
    return None, None, None


def resolve(url, timeout=15):
    """Follow short links (vm.tiktok.com) and canonicalize the result."""
    if VIDEO_URL_RE.search(url.split("?", 1)[0]):
        final_url = url
    else:
        final_url = resolve_redirect(url, timeout=timeout)
    canonical, video_id, author = canonical_url(final_url)
    if not video_id:
        raise FetchError(f"not a recognizable TikTok video URL: {url}")
    return canonical, video_id, author


def _coerce_number(value):
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value)
    text = str(value).strip()
    if not text:
        return None
    multipliers = {"k": 1_000, "m": 1_000_000, "b": 1_000_000_000}
    multiplier = multipliers.get(text[-1].lower())
    try:
        number = float(text[:-1]) if multiplier else float(text)
    except ValueError:
        return None
    return int(number * multiplier) if multiplier else int(number)


def parse_video_page(html):
    """Parse stats from the JSON blob embedded in a TikTok video page."""
    match = REHYDRATION_RE.search(html)
    if not match:
        raise ParseError("video page did not contain the expected JSON data")
    try:
        payload = json.loads(match.group(1))
    except json.JSONDecodeError as exc:
        raise ParseError("embedded JSON data is invalid") from exc

    item = None
    for container in (
        payload.get("__DEFAULT_SCOPE__", {}).get("webapp.video-detail", {}),
        payload,
    ):
        item = container.get("itemInfo", {}).get("itemStruct")
        if item:
            break
    if not item:
        raise ParseError("no video item found in embedded JSON data")

    result = {"provider": "web"}
    author_info = item.get("author") or {}
    result["author"] = author_info.get("uniqueId")
    result["title"] = item.get("desc")

    stats_v2 = item.get("statsV2") or {}
    for source_key, field in STATS_V2_FIELDS:
        value = _coerce_number(stats_v2.get(source_key))
        if value is not None:
            result[field] = value
    stats = item.get("stats") or {}
    for source_key, field in STATS_FIELDS:
        if field not in result and stats.get(source_key) is not None:
            value = _coerce_number(stats.get(source_key))
            if value is not None:
                result[field] = value
    return result


def fetch_stats(video_url, timeout=15):
    """Canonicalize a video URL and fetch its engagement stats from the page."""
    canonical, video_id, _ = resolve(video_url, timeout=timeout)
    html = http_get(canonical, timeout=timeout)
    stats = parse_video_page(html)
    stats["video_id"] = video_id
    stats["url"] = canonical
    return stats
