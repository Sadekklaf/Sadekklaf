import json
import unittest

from tiktok_analytics.fetch import fetch_oembed
from tiktok_analytics.store import Store, export_csv, export_json, summarize
from tiktok_analytics.web import (
    _coerce_number,
    canonical_url,
    fetch_account,
    parse_account_page,
    parse_video_page,
    resolve,
)


SAMPLE_HTML = """
<html><body>
<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__" type="application/json">
{"__DEFAULT_SCOPE__":{"webapp.video-detail":{"itemInfo":{"itemStruct":{
  "desc":"My cool video #fyp",
  "author":{"uniqueId":"sadiko00"},
  "stats":{"playCount":1200,"diggCount":95,"commentCount":7,"shareCount":3},
  "statsV2":{"playCount":"1234","diggCount":"1.2K","commentCount":"7",
             "shareCount":"3","collectCount":"12"}
}}}}}
</script>
</body></html>
"""

NO_ITEM_HTML = '<html><script id="__UNIVERSAL_DATA_FOR_REHYDRATION__" type="application/json">{}</script></html>'


class TestWeb(unittest.TestCase):
    def test_canonical_url(self):
        canonical, video_id, author = canonical_url(
            "https://www.tiktok.com/@sadiko00/video/7300000000000000000?is_copy=1"
        )
        self.assertEqual(canonical, "https://www.tiktok.com/@sadiko00/video/7300000000000000000")
        self.assertEqual((video_id, author), ("7300000000000000000", "sadiko00"))

    def test_canonical_url_rejects_non_video(self):
        self.assertEqual(canonical_url("https://www.tiktok.com/@user"), (None, None, None))

    def test_parse_video_page_prefers_stats_v2(self):
        stats = parse_video_page(SAMPLE_HTML)
        self.assertEqual(stats["provider"], "web")
        self.assertEqual(stats["author"], "sadiko00")
        self.assertEqual(stats["title"], "My cool video #fyp")
        self.assertEqual(stats["plays"], 1234)
        self.assertEqual(stats["likes"], 1200)
        self.assertEqual(stats["comments"], 7)
        self.assertEqual(stats["shares"], 3)
        self.assertEqual(stats["saves"], 12)

    def test_parse_video_page_without_item(self):
        with self.assertRaises(Exception):
            parse_video_page(NO_ITEM_HTML)

    def test_coerce_number(self):
        self.assertEqual(_coerce_number("1.2K"), 1200)
        self.assertEqual(_coerce_number("3.5M"), 3_500_000)
        self.assertEqual(_coerce_number(42), 42)
        self.assertIsNone(_coerce_number("n/a"))
        self.assertIsNone(_coerce_number(None))


class FakeResponse:
    def __init__(self, body, url):
        self._body = body
        self._url = url

    def read(self):
        return self._body.encode("utf-8")

    def geturl(self):
        return self._url


class TestOembed(unittest.TestCase):
    def test_fetch_oembed(self):
        payload = {
            "author_unique_id": "sadiko00",
            "title": "hello",
            "thumbnail_url": "https://example.com/t.jpg",
        }
        original = fetch_oembed.__globals__["http_get_json"]
        fetch_oembed.__globals__["http_get_json"] = lambda url, timeout=15: payload
        try:
            metadata = fetch_oembed("https://www.tiktok.com/@sadiko00/video/123")
        finally:
            fetch_oembed.__globals__["http_get_json"] = original
        self.assertEqual(metadata["author"], "sadiko00")
        self.assertEqual(metadata["provider"], "oembed")


SAMPLE_PROFILE_HTML = (
    '<html><script id="__UNIVERSAL_DATA_FOR_REHYDRATION__" type="application/json">'
    '{"__DEFAULT_SCOPE__":{"webapp.user-detail":{"userInfo":{"user":{'
    '"uniqueId":"sadiko00","nickname":"Tom","signature":"bio"},"stats":{'
    '"followerCount":2525,"followingCount":4929,"heartCount":7962,'
    '"videoCount":38}}}}}'
    '</script></html>'
)


class TestAccount(unittest.TestCase):
    def test_parse_account_page(self):
        stats = parse_account_page(SAMPLE_PROFILE_HTML, handle="sadiko00")
        self.assertEqual(stats["author"], "sadiko00")
        self.assertEqual(stats["nickname"], "Tom")
        self.assertEqual(stats["followers"], 2525)
        self.assertEqual(stats["likes"], 7962)
        self.assertEqual(stats["videos"], 38)
        self.assertEqual(stats["provider"], "web-account")

    def test_parse_account_page_wrong_handle(self):
        with self.assertRaises(Exception):
            parse_account_page(SAMPLE_PROFILE_HTML, handle="other")

    def test_fetch_account_rejects_bad_handle(self):
        with self.assertRaises(Exception):
            fetch_account("not a handle!")


class TestStore(unittest.TestCase):
    def _records(self):
        return [
            {"video_id": "123", "url": "u1", "author": "sadiko00", "title": "t",
             "plays": 100, "likes": 10, "comments": 1, "shares": 0, "saves": 0,
             "tracked_at": "2025-01-01T00:00:00+00:00"},
            {"video_id": "123", "url": "u1", "author": "sadiko00", "title": "t",
             "plays": 250, "likes": 15, "comments": 3, "shares": 1, "saves": 2,
             "tracked_at": "2025-01-02T00:00:00+00:00"},
        ]

    def test_append_and_load(self):
        store = Store(self._tmp_path())
        for record in self._records():
            store.append(record)
        self.assertEqual(len(store.load()), 2)

    def test_summarize_growth(self):
        rows = summarize(self._records())
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["plays"], 250)
        self.assertEqual(row["plays_delta"], 150)
        self.assertEqual(row["likes_delta"], 5)
        self.assertEqual(row["snapshots"], 2)

    def test_export_json(self):
        path = self._tmp_path(suffix=".json")
        export_json(self._records(), path)
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        self.assertEqual(data[0]["plays"], 250)

    def test_export_csv(self):
        path = self._tmp_path(suffix=".csv")
        export_csv(self._records(), path)
        with open(path, encoding="utf-8") as handle:
            content = handle.read()
        self.assertIn("video_id,url,author,title", content)
        self.assertIn(",250,150,15,5", content)
        self.assertIn("sadiko00", content)

    def _tmp_path(self, suffix=".jsonl"):
        import os
        import tempfile

        handle, path = tempfile.mkstemp(suffix=suffix)
        os.close(handle)
        os.unlink(path)
        self.addCleanup(lambda: os.path.exists(path) and os.unlink(path))
        return path


if __name__ == "__main__":
    unittest.main()
