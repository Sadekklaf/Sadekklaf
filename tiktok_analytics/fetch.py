"""Fetch helpers and TikTok oEmbed client (stdlib only)."""

import json
import urllib.error
import urllib.parse
import urllib.request

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0 Safari/537.36"
)

OEMBED_ENDPOINT = "https://www.tiktok.com/oembed"


class FetchError(RuntimeError):
    pass


def http_get(url, timeout=15):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        raise FetchError(f"HTTP {exc.code} for {url}") from exc
    except urllib.error.URLError as exc:
        raise FetchError(f"network error for {url}: {exc.reason}") from exc


def http_get_json(url, timeout=15):
    text = http_get(url, timeout=timeout)
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise FetchError(f"invalid JSON from {url}") from exc


def resolve_redirect(url, timeout=15):
    """Return the final URL after following redirects (e.g. vm.tiktok.com links)."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.geturl()
    except urllib.error.HTTPError as exc:
        if exc.code in (301, 302, 303, 307, 308) and exc.headers.get("Location"):
            return resolve_redirect(exc.headers["Location"], timeout=timeout)
        raise FetchError(f"HTTP {exc.code} for {url}") from exc
    except urllib.error.URLError as exc:
        raise FetchError(f"network error for {url}: {exc.reason}") from exc


def fetch_oembed(video_url, timeout=15):
    """Fetch official oEmbed metadata for a video URL (no auth, no scraping)."""
    url = f"{OEMBED_ENDPOINT}?{urllib.parse.urlencode({'url': video_url})}"
    data = http_get_json(url, timeout=timeout)
    return {
        "author": data.get("author_unique_id") or data.get("author_name"),
        "title": data.get("title"),
        "thumbnail_url": data.get("thumbnail_url"),
        "provider": "oembed",
    }
