"""Updates first.js: the first video of each YouTube channel, the first release of each Spotify artist, and since when
somebody is on X or Twitch. For the Learn more button.

YouTube: the official API gives a channel's uploads, newest first, so we read to the end once. After that we only check now
and then that the video is still there. A channel with more than about 20,000 videos does not show its oldest ones: then we say nothing.
Spotify: the first single (or EP, or album) of an artist never changes. We checked each one on Wikipedia by hand: "first" in accounts.json.
X and Twitch: the start date that Wikidata has for that exact account name.
All free. What we cannot find stays out: we never guess.

Run: python first.py
"""
import json
import os
import time
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path

import about
from update import Problem, ask_google, dig, fetch, picture, when

HERE = Path(__file__).resolve().parent
START = "window.BIG_FIRST = "
PAGES = 2000                     # pages of videos we read in one run. YouTube allows 10,000 questions a day, and the list needs some too
MOST_VIDEOS = 19900              # YouTube shows at most 20,000 videos of a channel
AGAIN = timedelta(days=25)       # YouTube's rules: do not keep things longer than 30 days without looking again
KEEP = timedelta(days=29)
WEEK = timedelta(days=6, hours=12)


def oldest_upload(channel, key, room, get, wait):
    """Returns (video ID or None, pages used). None when YouTube does not show everything."""
    oldest, token, used = None, None, 0
    while True:
        if used >= room:
            raise Problem("enough pages for today")
        query = {"part": "contentDetails", "playlistId": "UU" + channel[2:], "maxResults": 50, **({"pageToken": token} if token else {})}
        reply = ask_google("playlistItems", query, key, get, wait)
        used += 1
        if (dig(reply, "pageInfo.totalResults") or 0) > MOST_VIDEOS:
            return None, used
        for item in reply.get("items", []):
            made, video = dig(item, "contentDetails.videoPublishedAt"), dig(item, "contentDetails.videoId")
            if when(made) and isinstance(video, str) and (not oldest or when(made) < when(oldest[0])):
                oldest = (made, video)
        token = reply.get("nextPageToken")
        if not token:
            return oldest[1] if oldest else None, used


def video_facts(ids, key, get, wait):
    facts = {}
    for start in range(0, len(ids), 50):
        reply = ask_google("videos", {"part": "snippet", "id": ",".join(ids[start:start + 50]), "maxResults": 50}, key, get, wait)
        facts.update({i.get("id"): i.get("snippet") or {} for i in reply.get("items", []) if isinstance(i, dict)})
    return facts


def youtube_firsts(mine, channels, key, now, get=fetch, wait=time.sleep):
    def write(channel, video, snippet):
        title, made = snippet.get("title"), when(snippet.get("publishedAt"))
        if not (isinstance(title, str) and title.strip() and made and snippet.get("channelId") == channel):
            return False
        mine[channel] = {"title": title.strip()[:120], "date": made.date().isoformat(), "url": "https://www.youtube.com/watch?v=" + urllib.parse.quote(video, safe=""),
                         **picture(dig(snippet, "thumbnails.medium.url")), "at": now.isoformat(timespec="minutes")}
        return True

    # What we know already: is it still there?
    old = {c: mine[c]["url"].split("v=")[1] for c in channels if "url" in mine.get(c, {}) and now - when(mine[c]["at"]) >= AGAIN}
    facts = video_facts(list(old.values()), key, get, wait)
    for channel, video in old.items():
        if not write(channel, video, facts.get(video, {})):
            del mine[channel]
    room, found = PAGES, {}
    try:
        for channel in channels:
            if channel in mine and ("url" in mine[channel] or now - when(mine[channel]["at"]) < AGAIN):
                continue
            try:
                video, used = oldest_upload(channel, key, room, get, wait)
            except Problem as problem:
                if not str(problem).endswith(" 404"):
                    raise
                video, used = None, 1  # this channel does not show its uploads. The others still get their turn
            room -= used
            if video:
                found[channel] = video
            else:
                mine[channel] = {"at": now.isoformat(timespec="minutes")}  # looked, but YouTube does not show it
    except Problem as problem:  # the rest comes with the next run
        print(f"first videos: stopped for now ({problem})")
    facts = video_facts(list(found.values()), key, get, wait)
    return sum(write(channel, video, facts.get(video, {})) for channel, video in found.items())


def songs(accounts, people):
    """The first songs that we checked ourselves, for the artists on the list. The cover comes from the Cover Art Archive."""
    found = {}
    for account in accounts:
        song = account.get("first")
        if song and account["id"] in people:
            found[account["id"]] = {"title": song["title"], "date": song["date"], "kind": song["kind"], "link": "https://en.wikipedia.org/wiki/" + urllib.parse.quote(song["wiki"].replace(" ", "_")),
                                    **({"pic": f"https://coverartarchive.org/release-group/{song['cover']}/front-250"} if song.get("cover") else {})}
    return found


def since(platform, ids, get=about.fetch, wait=time.sleep):
    """{account: the day it started}, only when Wikidata has one exact day for it."""
    names = " ".join(sorted({json.dumps(w) for i in ids for w in (i, i.lower())}))
    code = about.PROPERTY[platform]
    query = f"""SELECT ?id ?day WHERE {{ VALUES ?id {{ {names} }} ?item p:{code} ?s . ?s ps:{code} ?id ; pqv:P580 [ wikibase:timeValue ?day ; wikibase:timePrecision 11 ] .
      FILTER NOT EXISTS {{ ?s wikibase:rank wikibase:DeprecatedRank }} FILTER NOT EXISTS {{ ?s pq:P582 ?end }} }}"""
    days = {}
    for row in about.ask(about.WIKIDATA + urllib.parse.urlencode({"query": query, "format": "json"}), get, wait)["results"]["bindings"]:
        days.setdefault(row["id"]["value"].lower(), set()).add(row["day"]["value"][:10])
    return {i: next(iter(days[i.lower()])) for i in ids if len(days.get(i.lower(), ())) == 1}


def update(first, data, accounts, key, now, get=fetch, calm=about.fetch, wait=time.sleep):
    """Every part on its own: when one fails, the others and the old answers stay."""
    lists = {p: [a["id"] for a in dig(data, p + ".list") or []] for p in about.ORDER}
    videos, days = (first.setdefault(k, {}) for k in ("youtube", "since"))
    first["spotify"] = songs(accounts, lists["spotify"])
    parts = {}
    if key:
        parts["first videos"] = lambda: youtube_firsts(videos, lists["youtube"], key, now, get, wait)
    asked = when(first.get("asked"))
    if not asked or now - asked >= WEEK:
        def ask_days():
            new = {p: since(p, lists[p], calm, wait) for p in ("x", "twitch") if lists[p]}
            days.update({p: d for p, d in new.items() if d})
            first["asked"] = now.isoformat(timespec="minutes")
            return sum(map(len, new.values()))
        parts["start dates"] = ask_days
    for name, part in parts.items():
        try:
            print(f"{name}: {part()} new")
        except Exception as problem:
            print(f"::warning::{name}: stopped, the old ones stay. Reason: {problem if isinstance(problem, Problem) else type(problem).__name__}")
    first["youtube"] = {i: v for i, v in videos.items() if i in lists["youtube"] and now - when(v["at"]) < KEEP}
    return first


def main():
    path = HERE / "first.js"
    first = json.loads(path.read_text(encoding="utf-8").removeprefix(START).rstrip().rstrip(";")) if path.exists() else {}
    data = json.loads((HERE / "data.json").read_text(encoding="utf-8"))
    accounts = json.loads((HERE / "accounts.json").read_text(encoding="utf-8"))["spotify"]
    first = update(first, data, accounts, os.environ.get("YOUTUBE_API_KEY", "").strip(), datetime.now(timezone.utc))
    path.write_text(START + json.dumps(first, ensure_ascii=False, indent=1).replace("<", "\\u003c") + ";\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
