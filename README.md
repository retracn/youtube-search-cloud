# youtube-search-cloud

**A drop-in replacement for [youtube-search-python](https://github.com/alexmercerind/youtube-search-python) (`youtubesearchpython`) that works again.**

youtube-search-python is archived, and it passes a `proxies=` argument to httpx that httpx 0.28 removed. On any current install, every search fails with:

```
TypeError: post() got an unexpected keyword argument 'proxies'
TypeError: AsyncClient.__init__() got an unexpected keyword argument 'proxies'
```

Pinning `httpx<0.28` brings back the old library, along with its 2021 YouTube client that breaks whenever YouTube changes its pages. `youtube-search-cloud` keeps the same classes and the same result dictionaries, and gets the data from a hosted YouTube search endpoint that is kept up to date. Your code only changes its import.

```python
# pip install youtube-search-cloud      (or: pip install git+https://github.com/retracn/youtube-search-cloud)
# export APIFY_TOKEN=your_apify_token
from youtubesearch_cloud import VideosSearch, CustomSearch, VideoSortOrder, VideoUploadDateFilter, Video, Playlist
# was: from youtubesearchpython import ...

search = VideosSearch("python tutorial", limit=10)
for v in search.result()["result"]:
    print(v["title"], v["link"], v["viewCount"]["text"], v["channel"]["name"])

search.next()                      # the next 10 results

CustomSearch("ai news", VideoUploadDateFilter.today, limit=20).result()
CustomSearch("ai news", VideoSortOrder.viewCount).result()

Video.getInfo("https://youtu.be/UF8uR6Z6KLc")      # title, description, views, likes, upload date, channel
Playlist("https://www.youtube.com/playlist?list=PL...").videos   # also works with a channel URL or @handle
```

No YouTube Data API key and no daily quota. The official API allows about 100 searches a day, because `search.list` costs 100 of its 10,000 daily units.

## What's the same

| youtube-search-python | youtube-search-cloud |
|---|---|
| `VideosSearch(query, limit, language, region).result()` | Same. `result()` returns `{"result": [...]}` with `type`, `id`, `title`, `publishedTime`, `duration`, `viewCount{text,short}`, `thumbnails`, `descriptionSnippet`, `channel{name,id,link}`, `accessibility`, `link`. |
| `.next()` | Same: loads the next `limit` results. |
| `CustomSearch(query, VideoSortOrder.* / VideoUploadDateFilter.* / VideoDurationFilter.*)` | Same constants and values. |
| `Search(query)` | Returns videos. Channel and playlist rows from mixed results aren't included. |
| `Video.get(url)` / `Video.getInfo(url)` | Same keys, plus `likeCount` and `commentCount`. |
| `Playlist(url).videos`, `Playlist.getVideos(url)` | Same, up to 200 videos at once (`hasMoreVideos` is `False`). |
| `ResultMode.json` / `ResultMode.dict` | Same. |

Extra fields on every video: `viewCountExact` (an integer), `durationSeconds`, `isShort` and `isLive`.

Not covered yet: `ChannelsSearch`, `PlaylistsSearch`, `Comments`, `Transcript`, `Suggestions`, `Hashtag` and the `__future__` async classes. For transcripts, see [youtube-transcript-cloud](https://github.com/retracn/youtube-transcript-cloud). For comments, use the [YouTube Comments Scraper](https://apify.com/automationnation/youtube-comments-scraper).

**Sorting by upload date:** YouTube no longer honours its own "upload date" sort, so `VideoSortOrder.uploadDate` returns the most relevant results ordered newest first. For the latest uploads, combine it with `VideoUploadDateFilter.today` or `thisWeek`.

## What it costs

Results are billed to your Apify account at **$1 per 1,000 results** ($0.001 a video). `Video.getInfo` costs $0.0015 a video. Errors are free. A [free Apify account](https://console.apify.com/sign-up) includes monthly credit, which covers thousands of results. Your token is in [Settings → API & Integrations](https://console.apify.com/settings/integrations).

`.next()` re-reads the earlier results to reach the next page, and those are billed again. Asking for a bigger `limit` up front (up to 200) is cheaper than calling `.next()` many times.

## How it works

The package calls [YouTube Search & Channel Scraper](https://apify.com/automationnation/youtube-search-scraper), an Apify Actor with an instant HTTP API (`/search`, `/channel`, `/video`) that reads YouTube's own web client. You can call the same API from any language, or connect it to AI agents over MCP.

MIT licence. Not affiliated with YouTube or with the original youtube-search-python project.

## Related drop-ins

Other free, open-source fixes for popular libraries that broke, all by the same author:

| Fixes | Install |
|---|---|
| [pytrends without 429 errors](https://github.com/retracn/pytrends-cloud) | `pip install pytrends-apify` |
| [youtube-transcript-api that works on servers](https://github.com/retracn/youtube-transcript-cloud) | `pip install youtube-transcript-apify` |
| [googlesearch-python with results again](https://github.com/retracn/googlesearch-cloud) | `pip install googlesearch-cloud` |
| [JobSpy with Google Jobs working](https://github.com/retracn/jobspy-google) | `pip install jobspy-google` |
| [fast-flights without Google blocks](https://github.com/retracn/fast-flights-cloud) | `pip install fast-flights-cloud` |
| [youtube-transcript (npm) in production](https://github.com/retracn/youtube-transcript-cloud-js) | `npm install youtube-transcript-cloud` |
| [google-trends-api with dailyTrends working](https://github.com/retracn/google-trends-api-cloud) | `npm install google-trends-api-cloud` |
| [app-store-scraper reviews past 500](https://github.com/retracn/app-store-scraper-cloud) | `npm install app-store-scraper-cloud` |
| [Amadeus flight search after the shutdown](https://github.com/retracn/amadeus-cloud) | `npm install amadeus-cloud` |

Prefer one connection for AI agents? The [AutomationNation MCP server](https://github.com/retracn/automationnation-mcp) gives Claude, Cursor and ChatGPT the same data as tools.
