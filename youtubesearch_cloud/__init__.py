"""Drop-in replacement for youtube-search-python (youtubesearchpython), which no longer works.

youtube-search-python is archived and calls httpx with a `proxies=` argument that httpx 0.28 removed, so every
search fails with "TypeError: ... got an unexpected keyword argument 'proxies'". This package keeps the same
classes and result format and gets the data from a hosted YouTube search endpoint (an Apify Actor billed to
your Apify account), so your code only changes its import.

    from youtubesearch_cloud import VideosSearch        # instead of: from youtubesearchpython import VideosSearch
    print(VideosSearch("python tutorial", limit=5).result())
"""
import os
import re

import requests

__all__ = ["VideosSearch", "CustomSearch", "Search", "Video", "Playlist", "VideoSortOrder", "VideoUploadDateFilter",
           "VideoDurationFilter", "SearchMode", "ResultMode", "ENDPOINT"]
__version__ = "0.1.0"

ENDPOINT = "https://automationnation--youtube-search-scraper.apify.actor"
MIN_TIMEOUT = 60  # live YouTube requests usually take 2-6 s


class ResultMode:
    json = 0
    dict = 1


class VideoSortOrder:  # same filter strings as youtube-search-python
    relevance = "CAASAhAB"
    uploadDate = "CAISAhAB"
    viewCount = "CAMSAhAB"
    rating = "CAESAhAB"


class VideoUploadDateFilter:
    lastHour = "EgQIARAB"
    today = "EgQIAhAB"
    thisWeek = "EgQIAxAB"
    thisMonth = "EgQIBBAB"
    thisYear = "EgQIBRAB"


class VideoDurationFilter:
    short = "EgQQARgB"
    long = "EgQQARgC"


class SearchMode:
    videos = "EgIQAQ%3D%3D"
    channels = "EgIQAg%3D%3D"
    playlists = "EgIQAw%3D%3D"
    livestreams = "EgJAAQ%3D%3D"


_PREFS = {
    VideoSortOrder.relevance: {"sort": "relevance"}, VideoSortOrder.uploadDate: {"sort": "date"},
    VideoSortOrder.viewCount: {"sort": "views"}, VideoSortOrder.rating: {"sort": "rating"},
    VideoUploadDateFilter.lastHour: {"uploadDate": "hour"}, VideoUploadDateFilter.today: {"uploadDate": "today"},
    VideoUploadDateFilter.thisWeek: {"uploadDate": "week"}, VideoUploadDateFilter.thisMonth: {"uploadDate": "month"},
    VideoUploadDateFilter.thisYear: {"uploadDate": "year"},
    VideoDurationFilter.short: {"duration": "short"}, VideoDurationFilter.long: {"duration": "long"},
    SearchMode.videos: {},
    # The original library's older sort strings
    "CAI%253D": {"sort": "date"}, "CAM%253D": {"sort": "views"}, "CAE%253D": {"sort": "rating"}, "CAA%253D": {"sort": "relevance"},
}


def _token(token):
    token = token or os.environ.get("APIFY_TOKEN")
    if not token:
        raise ValueError(
            "youtube-search-cloud needs an Apify API token: set the APIFY_TOKEN environment variable or pass token=... "
            "Get one free at https://console.apify.com/settings/integrations (results cost $1 per 1,000 on your Apify account)."
        )
    return token


def _get(path, params, token, timeout):
    resp = requests.get(f"{ENDPOINT}{path}", params=params, headers={"Authorization": f"Bearer {_token(token)}"},
                        timeout=max(timeout or 0, MIN_TIMEOUT))
    if resp.status_code >= 400:
        try:
            message = resp.json()["error"]
        except Exception:
            message = resp.text[:300]
        raise requests.HTTPError(f"{resp.status_code} error from the YouTube search endpoint: {message}", response=resp)
    return resp.json()


def _short(n):
    if n is None:
        return None
    for div, suf in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if n >= div:
            v = f"{n / div:.1f}".rstrip("0").rstrip(".")
            return f"{v}{suf} views"
    return f"{n} views"


def _thumbs(video_id):
    return [{"url": f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg", "width": 480, "height": 360},
            {"url": f"https://i.ytimg.com/vi/{video_id}/hq720.jpg", "width": 1280, "height": 720}]


def _video(r, shelf=None):
    """One row of our API -> one youtube-search-python video result."""
    vid = r.get("videoId")
    channel_link = f"https://www.youtube.com/channel/{r['channelId']}" if r.get("channelId") else r.get("channelUrl")
    text = r.get("viewCountText") or (f"{r['viewCount']:,} views" if r.get("viewCount") is not None else None)
    return {
        "type": "video",
        "id": vid,
        "title": r.get("title"),
        "publishedTime": r.get("publishedTimeText"),
        "duration": r.get("duration"),
        "viewCount": {"text": text, "short": _short(r.get("viewCount"))},
        "thumbnails": _thumbs(vid) if vid else [],
        "richThumbnail": None,
        "descriptionSnippet": [{"text": r["descriptionSnippet"]}] if r.get("descriptionSnippet") else None,
        "channel": {"name": r.get("channelName"), "id": r.get("channelId"), "thumbnails": [], "link": channel_link},
        "accessibility": {"title": r.get("title"), "duration": r.get("duration")},
        "link": r.get("url") or (f"https://www.youtube.com/watch?v={vid}" if vid else None),
        "shelfTitle": shelf,
        # Extra fields youtube-search-python didn't have
        "viewCountExact": r.get("viewCount"),
        "durationSeconds": r.get("durationSeconds"),
        "isShort": r.get("isShort"),
        "isLive": r.get("isLive"),
    }


class _SearchBase:
    """Shared by VideosSearch, CustomSearch and Search. result() returns {'result': [...]}; next() loads the next page."""

    def __init__(self, query, limit=20, language="en", region="US", timeout=None, token=None, **params):
        self.query, self.limit, self.timeout, self.token = query, max(1, min(int(limit), 200)), timeout, token
        self.language, self.region = language, region
        self._params = {k: v for k, v in params.items() if v is not None}
        self._seen = 0
        self.response = None
        self.resultComponents = []
        self._load()

    def _load(self):
        # The endpoint has no page tokens: the next page asks for the first (seen + limit) results and keeps the new ones.
        want = min(self._seen + self.limit, 200)
        if want <= self._seen:
            self.resultComponents = []
            return False
        data = _get("/search", {"q": self.query, "limit": want, **self._params}, self.token, self.timeout)
        self.response = data
        rows = data.get("results") or []
        self.resultComponents = [_video(r) for r in rows[self._seen:] if r.get("videoId")]
        self._seen = len(rows)
        return bool(self.resultComponents)

    def result(self, mode=ResultMode.dict):
        out = {"result": self.resultComponents}
        if mode == ResultMode.json:
            import json
            return json.dumps(out, indent=4)
        return out

    def next(self):
        """Loads the next `limit` results into result(). Returns False when there are no more.

        Cost note: the endpoint re-reads the earlier results to reach the next page, and they are billed again.
        Asking for a bigger limit up front (up to 200) is cheaper than calling next() many times."""
        return self._load()


class VideosSearch(_SearchBase):
    """VideosSearch(query, limit=20, language='en', region='US') - same as youtubesearchpython.VideosSearch."""

    def __init__(self, query, limit=20, language="en", region="US", timeout=None, token=None):
        super().__init__(query, limit, language, region, timeout, token)


class CustomSearch(_SearchBase):
    """CustomSearch(query, searchPreferences, limit=20) - sort and filter with VideoSortOrder, VideoUploadDateFilter
    or VideoDurationFilter, as in youtube-search-python."""

    def __init__(self, query, searchPreferences, limit=20, language="en", region="US", timeout=None, token=None):
        prefs = _PREFS.get(searchPreferences)
        if prefs is None:
            raise ValueError(f"youtube-search-cloud doesn't support the filter {searchPreferences!r} yet; use VideoSortOrder, "
                             "VideoUploadDateFilter or VideoDurationFilter.")
        super().__init__(query, limit, language, region, timeout, token, **prefs)


class Search(_SearchBase):
    """Search(query, limit=20) - returns videos (youtube-search-python's mixed results also held channels and playlists)."""

    def __init__(self, query, limit=20, language="en", region="US", timeout=None, token=None):
        super().__init__(query, limit, language, region, timeout, token)


def _video_id(ref):
    m = re.search(r"(?:v=|youtu\.be/|/shorts/|/live/|/embed/)([\w-]{11})", ref or "") or re.fullmatch(r"([\w-]{11})", ref or "")
    if not m:
        raise ValueError(f"Not a YouTube video URL or ID: {ref!r}")
    return m.group(1)


class Video:
    @staticmethod
    def get(videoLink, mode=ResultMode.dict, timeout=None, token=None):
        """Video information in youtube-search-python's Video.get() format."""
        vid = _video_id(videoLink)
        d = _get("/video", {"url": vid}, token, timeout)
        secs = d.get("durationSeconds")
        out = {
            "id": vid,
            "title": d.get("title"),
            "duration": {"secondsText": str(secs) if secs is not None else None},
            "viewCount": {"text": str(d["viewCount"]) if d.get("viewCount") is not None else None},
            "thumbnails": _thumbs(vid),
            "description": d.get("description"),
            "channel": {"name": d.get("channelName"), "id": d.get("channelId"),
                        "link": f"https://www.youtube.com/channel/{d['channelId']}" if d.get("channelId") else d.get("channelUrl")},
            "allowRatings": True,
            "averageRating": None,
            "keywords": d.get("keywords") or d.get("tags") or [],
            "isLiveContent": d.get("isLive"),
            "publishDate": d.get("uploadDate"),
            "uploadDate": d.get("uploadDate"),
            "isFamilySafe": None,
            "category": d.get("category"),
            "link": f"https://www.youtube.com/watch?v={vid}",
            # Extra fields
            "likeCount": d.get("likeCount"),
            "commentCount": d.get("commentCount"),
            "channelSubscribers": d.get("channelSubscribers"),
        }
        if mode == ResultMode.json:
            import json
            return json.dumps(out, indent=4)
        return out

    getInfo = get


class Playlist:
    """Playlist(url) - .videos holds the playlist's videos (up to 200); also works with a channel URL or @handle."""

    def __init__(self, playlistLink, limit=200, timeout=None, token=None):
        data = _get("/channel", {"url": playlistLink, "limit": max(1, min(int(limit), 200))}, token, timeout)
        self.info = {"id": data.get("playlistId"), "channel": data.get("channel")}
        self.videos = [_playlist_video(r) for r in data.get("videos") or [] if r.get("videoId")]
        self.hasMoreVideos = False

    def getNextVideos(self):
        return None

    @staticmethod
    def getVideos(playlistLink, limit=200, timeout=None, token=None):
        return {"videos": Playlist(playlistLink, limit, timeout, token).videos}


def _playlist_video(r):
    v = _video(r)
    return {"id": v["id"], "title": v["title"], "thumbnails": v["thumbnails"], "channel": v["channel"],
            "duration": v["duration"], "accessibility": v["accessibility"], "link": v["link"], "isPlayable": True,
            "viewCount": v["viewCount"], "publishedTime": v["publishedTime"]}
