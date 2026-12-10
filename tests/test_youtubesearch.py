import os
import unittest
from unittest import mock

os.environ.setdefault("APIFY_TOKEN", "test-token")
try:  # the tests mock every HTTP call, so they also run where requests isn't installed
    import requests  # noqa: F401
except ImportError:
    import sys
    import types
    stub = types.ModuleType("requests")
    stub.get = lambda *a, **k: None

    class HTTPError(Exception):
        def __init__(self, *a, response=None):
            super().__init__(*a)
            self.response = response
    stub.HTTPError = HTTPError
    sys.modules["requests"] = stub
import youtubesearch_cloud as ys  # noqa: E402

ROW = {"type": "video", "videoId": "EH5jx5qPabU", "url": "https://www.youtube.com/watch?v=EH5jx5qPabU",
       "title": "First AI Agent", "channelName": "Futurepedia", "channelId": "UC_Rov", "viewCount": 4746998,
       "viewCountText": "4,746,998 views", "duration": "25:58", "durationSeconds": 1558, "publishedTimeText": "1 year ago",
       "descriptionSnippet": "Free resources", "isShort": False, "isLive": False}


def resp(body, status=200):
    m = mock.Mock(status_code=status)
    m.json.return_value = body
    m.text = str(body)
    return m


class Tests(unittest.TestCase):
    def test_videos_search_format(self):
        with mock.patch("requests.get", return_value=resp({"results": [ROW]})) as g:
            r = ys.VideosSearch("ai agents", limit=1).result()
        v = r["result"][0]
        self.assertEqual(v["id"], "EH5jx5qPabU")
        self.assertEqual(v["viewCount"], {"text": "4,746,998 views", "short": "4.7M views"})
        self.assertEqual(v["channel"]["link"], "https://www.youtube.com/channel/UC_Rov")
        self.assertEqual(v["descriptionSnippet"], [{"text": "Free resources"}])
        self.assertEqual(g.call_args.kwargs["params"], {"q": "ai agents", "limit": 1})
        self.assertEqual(g.call_args.kwargs["headers"]["Authorization"], "Bearer test-token")

    def test_custom_search_maps_filters(self):
        with mock.patch("requests.get", return_value=resp({"results": [ROW]})) as g:
            ys.CustomSearch("news", ys.VideoSortOrder.uploadDate, limit=5)
            self.assertEqual(g.call_args.kwargs["params"]["sort"], "date")
            ys.CustomSearch("news", ys.VideoUploadDateFilter.thisWeek)
            self.assertEqual(g.call_args.kwargs["params"]["uploadDate"], "week")
        with self.assertRaises(ValueError):
            ys.CustomSearch("news", "unknown")

    def test_next_returns_only_new(self):
        rows = [dict(ROW, videoId=f"{i:011d}") for i in range(4)]
        with mock.patch("requests.get", side_effect=[resp({"results": rows[:2]}), resp({"results": rows}), resp({"results": rows})]):
            s = ys.VideosSearch("x", limit=2)
            self.assertEqual([v["id"] for v in s.result()["result"]], ["00000000000", "00000000001"])
            self.assertTrue(s.next())
            self.assertEqual([v["id"] for v in s.result()["result"]], ["00000000002", "00000000003"])
            self.assertFalse(s.next())

    def test_video_get(self):
        body = {"title": "Talk", "viewCount": 10, "likeCount": 2, "uploadDate": "2008-03-07", "channelName": "S", "channelId": "UC1"}
        with mock.patch("requests.get", return_value=resp(body)) as g:
            d = ys.Video.getInfo("https://youtu.be/UF8uR6Z6KLc")
        self.assertEqual(g.call_args.kwargs["params"], {"url": "UF8uR6Z6KLc"})
        self.assertEqual((d["id"], d["uploadDate"], d["likeCount"]), ("UF8uR6Z6KLc", "2008-03-07", 2))

    def test_playlist(self):
        with mock.patch("requests.get", return_value=resp({"playlistId": "PL1", "videos": [ROW]})):
            p = ys.Playlist("https://www.youtube.com/playlist?list=PL1")
        self.assertEqual(p.videos[0]["id"], "EH5jx5qPabU")
        self.assertFalse(p.hasMoreVideos)

    def test_error_message(self):
        with mock.patch("requests.get", return_value=resp({"error": "Pass ?q="}, 400)):
            with self.assertRaises(Exception) as e:
                ys.VideosSearch("x")
        self.assertIn("400", str(e.exception))


if __name__ == "__main__":
    unittest.main()
