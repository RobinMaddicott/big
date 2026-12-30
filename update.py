"""Updates data.json (and data.js, the same data for opening index.html by double-click), history.js for Analytics,
and top.js: the most viewed video of each YouTube channel, the most played song of each Spotify artist, and the most viewed
video or post on TikTok, X and Twitch (1 SociaVault credit per account, once a week: Dad said yes on 29 December 2026).

YouTube comes from the official YouTube Data API, every day.
The other platforms come from SociaVault, which costs credits, so they are updated once a week.

Rules: a number is only shown when the service really gave it. When a platform fails, its last good
list and its old date stay. Keys are read from the environment and are never printed.

Run: python update.py            (what is due today)
     python update.py --all      (also the weekly lists; costs credits)
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOP = 100
WEEK = timedelta(days=6, hours=12)      # a little under 7 days, so a late start does not skip a day
TRY_AGAIN = timedelta(days=2, hours=12)  # after a failed weekly update
YOUTUBE_KEEP = timedelta(days=30)       # YouTube's rules: do not keep its numbers longer than this
# history.js: how long we remember old numbers. YouTube allows 30 days at most, and Analytics needs only a week.
REMEMBER = {"youtube": timedelta(days=9)}
# top.js. YouTube allows 100 searches a day, apart from its other questions. We use fewer, so a second run on one day still fits.
SEARCHES = 45                           # channels we ask about in one run. The whole list is done in three days
LOOK_AT = 25                            # videos we compare for one channel: the search is not always in perfect order
TOP_KEEP = timedelta(days=28)           # an older answer is removed (YouTube's rules say 30 days)
YOUTUBE_API = "https://www.googleapis.com/youtube/v3/"
PROBE = 5                               # when the first accounts give nothing usable we stop, so a changed answer cannot eat the credits
REMEMBER_OTHERS = timedelta(days=35)
APART = timedelta(hours=12)             # an extra update on the same day is not remembered
MAX_GONE = 5                            # this many accounts may be deleted before we distrust the list

# For each SociaVault platform: address, how to ask, where the number is, where the name is, and
# which field proves that we got the right account.
SOCIAVAULT = {
    "spotify": ("spotify/artist", "id", "{id}", "data.stats.monthlyListeners", "data.profile.name", "data.id"),
    "tiktok": ("tiktok/profile", "handle", "{id}", "data.stats.followerCount", "data.user.nickname", "data.user.uniqueId"),
    "instagram": ("instagram/profile", "handle", "{id}", "data.data.user.edge_followed_by.count", "data.data.user.full_name", "data.data.user.username"),
    "twitch": ("twitch/profile", "handle", "{id}", "data.followers", "data.displayName", "data.handle"),
    "x": ("twitter/profile", "handle", "{id}", "data.legacy.followers_count", "data.core.name", "data.core.screen_name"),
    "facebook": ("facebook/profile", "url", "https://www.facebook.com/{id}", "data.followerCount", "data.name", None),
}
# Where each platform's answer has the profile picture. Instagram is not here: it does not let other websites show its pictures.
PICTURE = {"spotify": "data.visuals.avatarImage.sources", "tiktok": "data.user.avatarMedium", "twitch": "data.profileImageURL",
           "x": "data.avatar.image_url", "facebook": "data.profilePicLarge"}
# Where the answer has the day the account started. It comes with the answer we already pay for. The others do not tell.
STARTED = {"tiktok": "data.user.createTime", "x": "data.core.created_at", "facebook": "data.creationDate"}
ORDER = ["youtube", "spotify", "tiktok", "instagram", "twitch", "x", "facebook"]


class Problem(Exception):
    """This platform cannot be updated now."""


class Gone(Exception):
    """This one account does not exist any more, or is private."""


def fetch(url, headers=None):
    """Returns (status, parsed JSON or None)."""
    request = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "big-top-lists/1.0", **(headers or {})})
    try:
        with urllib.request.urlopen(request, timeout=60) as reply:
            return reply.status, json.load(reply)
    except urllib.error.HTTPError as error:
        return error.code, None
    except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError):
        return 0, None


def dig(value, path):
    for part in path.split("."):
        value = value.get(part) if isinstance(value, dict) else None
    return value


def number(value):
    """A real, positive whole number, or None. Text such as '5.9M' is not accepted."""
    if isinstance(value, bool):
        return None
    if isinstance(value, str) and value.isdigit():
        value = int(value)
    return value if isinstance(value, int) and value > 0 else None


def started(value):
    """{"since": "2012-02-20"}, or nothing: the day an account started, in the different ways the platforms write it."""
    try:
        if isinstance(value, int) and not isinstance(value, bool):  # TikTok: seconds since 1970
            day = datetime.fromtimestamp(value, timezone.utc)
        elif re.fullmatch(r"\d{4}-\d\d-\d\dT.*", value):          # YouTube
            day = datetime.fromisoformat(value)
        else:                                                      # X, and then Facebook
            day = datetime.strptime(value, "%B %d, %Y" if "," in value else "%a %b %d %H:%M:%S %z %Y")
    except (TypeError, ValueError, OverflowError, OSError):
        return {}
    return {"since": day.date().isoformat()} if 2003 < day.year <= datetime.now(timezone.utc).year else {}


def picture(value):
    """{"pic": address}, or nothing. A picture is only an extra: without one the account still counts."""
    if isinstance(value, list):  # Spotify gives a few sizes
        sizes = [v for v in value if isinstance(v, dict) and isinstance(v.get("height"), int)]
        value = max(sizes, key=lambda v: v["height"]).get("url") if sizes else None
    if not isinstance(value, str) or not value.startswith("https://") or len(value) > 1000:
        return {}
    return {"pic": value.replace("_normal.", "_400x400.") if value.startswith("https://pbs.twimg.com/") else value}


def youtube(accounts, key, get=fetch, wait=time.sleep):
    """YouTube answers about 50 channels at a time."""
    found = []
    for start in range(0, len(accounts), 50):
        found += ask_youtube(accounts[start:start + 50], key, get, wait)
    if len(found) < len(accounts) - MAX_GONE:
        raise Problem(f"YouTube only knew {len(found)} of {len(accounts)} channels")
    return found


def ask_youtube(accounts, key, get, wait):
    query = urllib.parse.urlencode({"part": "snippet,statistics", "id": ",".join(a["id"] for a in accounts), "maxResults": 50})
    for turn in range(3):
        # The key goes in a header, so it can never end up in a logged address.
        status, reply = get("https://www.googleapis.com/youtube/v3/channels?" + query, {"X-Goog-Api-Key": key})
        if status == 200 or status in (400, 401, 403):
            break
        wait(5 * (turn + 1))
    if status != 200 or not isinstance(reply, dict):
        raise Problem(f"YouTube answered {status}")
    found = []
    for item in reply.get("items", []):
        stats = item.get("statistics", {})
        count = None if stats.get("hiddenSubscriberCount") else number(stats.get("subscriberCount"))
        if count:
            found.append({"id": item["id"], "name": item["snippet"]["title"], "count": count, "views": number(stats.get("viewCount")), **picture(dig(item, "snippet.thumbnails.medium.url")), **started(dig(item, "snippet.publishedAt"))})
    return found


def top_song(reply):
    """The most played song in Spotify's own list of an artist's popular songs, or None."""
    best = None
    for item in dig(reply, "data.discography.topTracks") or []:
        track = item.get("track") if isinstance(item, dict) else None
        if not isinstance(track, dict):
            continue
        plays, title, code = number(track.get("playcount")), track.get("name"), track.get("id")
        if plays and isinstance(title, str) and title.strip() and isinstance(code, str) and code.isalnum() and (not best or plays > best["count"]):
            cover = dig(track, "albumOfTrack.coverArt.sources")
            first = cover[0].get("url") if isinstance(cover, list) and cover and isinstance(cover[0], dict) else None
            best = {"title": title.strip()[:120], "count": plays, "url": "https://open.spotify.com/track/" + code, **picture(first)}
    return best


def ask_google(what, query, key, get, wait):
    for turn in range(3):
        status, reply = get(YOUTUBE_API + what + "?" + urllib.parse.urlencode(query), {"X-Goog-Api-Key": key})
        if status == 200 or status in (400, 401, 403, 404):
            break
        wait(5 * (turn + 1))
    if status != 200 or not isinstance(reply, dict):
        raise Problem(f"YouTube answered {status}")
    return reply


def youtube_tops(tops, channels, key, now, get=fetch, wait=time.sleep):
    """Finds the most viewed video of the channels whose answer is missing or a week old. Returns how many it found."""
    mine = tops.setdefault("youtube", {})
    age = {c["id"]: when(dig(mine, c["id"] + ".at")) for c in channels}
    todo = sorted((c["id"] for c in channels if not age[c["id"]] or now - age[c["id"]] >= WEEK), key=lambda i: (age[i] is not None, str(age[i])))[:SEARCHES]
    videos = {}
    try:
        for channel in todo:
            reply = ask_google("search", {"part": "snippet", "channelId": channel, "type": "video", "order": "viewCount", "maxResults": LOOK_AT}, key, get, wait)
            videos[channel] = [v for v in (dig(i, "id.videoId") for i in reply.get("items", [])) if isinstance(v, str)]
    except Problem as problem:  # probably today's 100 searches are used up. What we already found still counts.
        print(f"::warning::most viewed videos: stopped after {len(videos)} of {len(todo)} channels. Reason: {problem}")
    ids = [v for found in videos.values() for v in found]
    facts = {}
    for start in range(0, len(ids), 50):
        reply = ask_google("videos", {"part": "snippet,statistics", "id": ",".join(ids[start:start + 50]), "maxResults": 50}, key, get, wait)
        facts.update({i.get("id"): i for i in reply.get("items", []) if isinstance(i, dict)})
    done = 0
    for channel, found in videos.items():
        best = None
        for video in found:
            item = facts.get(video) or {}
            views, title = number(dig(item, "statistics.viewCount")), dig(item, "snippet.title")
            # The video must say itself that it belongs to this channel.
            if views and isinstance(title, str) and title.strip() and dig(item, "snippet.channelId") == channel and (not best or views > best["count"]):
                best = {"title": title.strip()[:120], "count": views, "url": "https://www.youtube.com/watch?v=" + urllib.parse.quote(video, safe=""),
                        **picture(dig(item, "snippet.thumbnails.medium.url"))}
        if best:
            mine[channel] = {**best, "at": now.isoformat(timespec="minutes")}
            done += 1
    return done


def items(value):
    """SociaVault sometimes gives a list as {"0": ..., "1": ...}."""
    value = list(value.values()) if isinstance(value, dict) else value
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


def urls(value):
    value = list(value.values()) if isinstance(value, dict) else value
    return [u for u in value if isinstance(u, str)] if isinstance(value, list) else []


def line(text, fallback):
    """One short line of text for a title."""
    text = " ".join(text.split()) if isinstance(text, str) else ""
    return (text[:117].rsplit(" ", 1)[0] + "..." if len(text) > 120 else text) or fallback


def is_same(a, b):
    return isinstance(a, str) and a.lower() == b.lower()


def top_tiktok(reply, handle):
    best = None
    for video in items(dig(reply, "data.aweme_list")):
        views, code = number(dig(video, "statistics.play_count")), video.get("aweme_id")
        if views and isinstance(code, str) and code.isdigit() and is_same(dig(video, "author.unique_id"), handle) and (not best or views > best["count"]):
            # Some of TikTok's pictures are in a format that browsers cannot show.
            covers = [u for where in ("origin_cover", "cover", "dynamic_cover") for u in urls(dig(video, f"video.{where}.url_list")) if ".heic" not in u]
            best = {"title": line(video.get("desc"), "A video without a title"), "count": views,
                    "url": f"https://www.tiktok.com/@{urllib.parse.quote(handle, safe='._')}/video/{code}", **picture(covers[0] if covers else None)}
    return best


def top_x(reply, handle):
    best = None
    for post in items(dig(reply, "data.tweets")):
        views, code = number(dig(post, "views.count")), post.get("rest_id")
        writer = dig(post, "core.user_results.result.legacy.screen_name") or dig(post, "core.user_results.result.core.screen_name")
        shared = dig(post, "legacy.retweeted_status_result") or dig(post, "legacy.retweeted") or str(dig(post, "legacy.full_text")).startswith("RT @")  # somebody else's post
        if views and isinstance(code, str) and code.isdigit() and is_same(writer, handle) and not shared and (not best or views > best["count"]):
            media = items(dig(post, "legacy.entities.media"))
            text = " ".join(w for w in str(dig(post, "legacy.full_text") or "").split() if not w.startswith("https://t.co/"))
            best = {"title": line(text, "A post without words"), "count": views, "url": f"https://x.com/{urllib.parse.quote(handle, safe='_')}/status/{code}",
                    **picture(media[0].get("media_url_https") if media else None)}
    return best


def top_twitch(reply, handle):
    best = None
    for video in items(dig(reply, "data.videos")):
        views, code = number(video.get("viewCount")), video.get("id")
        if views and isinstance(code, str) and code.isdigit() and is_same(dig(video, "owner.login"), handle) and (not best or views > best["count"]):
            best = {"title": line(video.get("title"), "A video without a title"), "count": views, "url": "https://www.twitch.tv/videos/" + code,
                    **picture(video.get("previewThumbnailURL"))}
    return best


# For each platform: address, what else to ask, and how to read the answer. 1 credit per account.
TOP_PATHS = {
    "tiktok": ("tiktok/videos", {"sort_by": "popular"}, top_tiktok),
    "x": ("twitter/user-tweets", {}, top_x),
    "twitch": ("twitch/user/videos", {"sort_by": "VIEWS"}, top_twitch),
}


def shape(value, deep=4):
    """The names in an answer, without what is in them. For the log, when an answer looks different than we expected."""
    if isinstance(value, dict) and deep:
        return "{" + ", ".join(f"{k}: {shape(v, deep - 1)}" for k, v in list(value.items())[:12]) + "}"
    if isinstance(value, list):
        return f"[{len(value)} x {shape(value[0], deep - 1) if value and deep else ''}]"
    return type(value).__name__


def ask_top(platform, account, key, get, wait):
    """Returns (the most viewed one or None, the answer)."""
    path, extra, read = TOP_PATHS[platform]
    url = f"https://api.sociavault.com/v1/scrape/{path}?" + urllib.parse.urlencode({"handle": account["id"], **extra})
    for turn in range(2):
        status, reply = get(url, {"X-API-Key": key})
        if status == 200:
            return read(reply, account["id"]), reply
        if status == 401:
            raise Problem("SociaVault does not accept the key")
        if status == 402:
            raise Problem("the SociaVault credits are used up")
        if status in (400, 403, 404):
            break
        wait(4 * 2 ** turn)
    return None, None


def sociavault_tops(tops, platform, people, key, now, get=fetch, wait=time.sleep):
    """The most viewed video or post of everybody in one list. Returns how many it found."""
    mine = tops.setdefault(platform, {})
    done = []

    def one(account):
        best, reply = ask_top(platform, account, key, get, wait)
        if best:
            mine[account["id"]] = {**best, "at": now.isoformat(timespec="minutes")}
            done.append(account["id"])
        return reply

    answers = [one(a) for a in people[:PROBE]]
    if not done:
        seen = next((shape(r) for r in answers if r is not None), "no answer at all")
        raise Problem(f"nothing usable for the first {len(answers)} accounts, so we stopped. The answer looked like: {seen}")
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(one, people[PROBE:]))
    return len(done)


def forget_tops(tops, data, now):
    """Removes answers that are too old, and of accounts that left the list."""
    for platform in [p for p in tops if p != "tried"]:
        listed = {a["id"] for a in dig(data, platform + ".list") or []}
        tops[platform] = {i: t for i, t in tops[platform].items() if i in listed and when(t.get("at")) and now - when(t["at"]) < TOP_KEEP}


def ask_sociavault(platform, account, key, get=fetch, wait=time.sleep):
    path, param, form, count_at, name_at, proof_at = SOCIAVAULT[platform]
    url = f"https://api.sociavault.com/v1/scrape/{path}?" + urllib.parse.urlencode({param: form.format(id=account["id"])})
    for turn in range(3):
        status, reply = get(url, {"X-API-Key": key})
        if status == 200:
            break
        if status == 401:
            raise Problem("SociaVault does not accept the key")
        if status == 402:
            raise Problem("the SociaVault credits are used up")
        if status in (403, 404):
            raise Gone(account["id"])
        if status == 400:
            raise Problem(f"SociaVault did not understand the question about {account['id']}")
        wait(4 * 2 ** turn)
    else:
        raise Problem(f"SociaVault answered {status} for {account['id']}")
    if proof_at:
        got = dig(reply, proof_at)
        if not isinstance(got, str) or got.lower() != account["id"].lower():
            raise Problem(f"we asked for {account['id']} and got a different account")
    count = number(dig(reply, count_at))
    if count is None:
        raise Problem(f"there was no number for {account['id']}")
    name = dig(reply, name_at) if name_at else None
    song = top_song(reply) if platform == "spotify" else None  # comes with the answer we already pay for
    return {"id": account["id"], "name": name.strip() if isinstance(name, str) and name.strip() else account["name"], "count": count,
            **picture(dig(reply, PICTURE.get(platform, "none"))), **started(dig(reply, STARTED.get(platform, "none"))), **({"top": song} if song else {})}


def sociavault(platform, accounts, key, get=fetch, wait=time.sleep):
    gone = []

    def one(account):
        try:
            return ask_sociavault(platform, account, key, get, wait)
        except Gone:
            gone.append(account["id"])
            return None

    # The first one goes alone: with a wrong key or no credits we stop straight away.
    found = [one(accounts[0])]
    with ThreadPoolExecutor(4) as pool:
        found += list(pool.map(one, accounts[1:]))
    if len(gone) > MAX_GONE:
        raise Problem(f"{len(gone)} accounts could not be found")
    if gone:
        print(f"  {platform}: not found, please check: {', '.join(sorted(gone))}")
    return [f for f in found if f]


def looks_wrong(new, old):
    """A count that is suddenly less than half is more likely a mistake than the truth."""
    before = {a["id"]: a["count"] for a in old}
    return [a["id"] for a in new if a["id"] in before and a["count"] * 2 < before[a["id"]]]


def when(text):
    try:
        return datetime.fromisoformat(text)
    except (TypeError, ValueError):
        return None


def due(platform, entry, now, everything):
    if platform == "youtube" or everything:
        return True
    updated, tried = when(entry.get("updated")), when(entry.get("tried"))
    if entry.get("failed") and tried and now - tried < TRY_AGAIN:
        return False
    return not updated or now - updated >= WEEK


def remember(history, platform, found, now):
    """Adds today's numbers to history: {platform: {account: [[time, count, views on YouTube], ...]}}, oldest first."""
    past = history.setdefault(platform, {})
    newest = max((when(readings[-1][0]) for readings in past.values() if readings), default=None)
    if newest and now - newest < APART:
        return
    for a in found:
        reading = [now.isoformat(timespec="minutes"), a["count"]]
        past.setdefault(a["id"], []).append(reading + [a["views"]] if a.get("views") else reading)


def forget(history, now):
    """Removes numbers that are too old, also when an update failed."""
    for platform, past in history.items():
        oldest = now - REMEMBER.get(platform, REMEMBER_OTHERS)
        for account in list(past):
            past[account] = [r for r in past[account] if when(r[0]) >= oldest]
            if not past[account]:
                del past[account]


def update(data, accounts, keys, now, everything=False, get=fetch, wait=time.sleep, history=None, tops=None):
    """Returns the new data, and adds the new numbers to history and tops. Never changes a good list because of a failure."""
    history = {} if history is None else history
    look_for_tops, tops = tops is not None, {} if tops is None else tops
    result = {}
    for platform in ORDER:
        entry = dict(data.get(platform) or {})
        entry.setdefault("updated", None)
        entry.setdefault("list", [])
        entry.setdefault("failed", False)
        result[platform] = entry
        key = keys["youtube" if platform == "youtube" else "sociavault"]
        if not key:
            print(f"{platform}: no key yet, nothing changed")
        elif not due(platform, entry, now, everything):
            print(f"{platform}: not due yet")
        else:
            entry["tried"] = now.isoformat(timespec="seconds")
            try:
                people = accounts[platform]
                found = youtube(people, key, get, wait) if platform == "youtube" else sociavault(platform, people, key, get, wait)
                odd = looks_wrong(found, entry["list"])
                if odd:
                    raise Problem(f"the number for {', '.join(odd)} looks wrong")
                remember(history, platform, found, now)
                for a in found:
                    a.pop("views", None)  # only for history.js
                    song = a.pop("top", None)  # only for top.js
                    if song:
                        tops.setdefault(platform, {})[a["id"]] = {**song, "at": now.isoformat(timespec="minutes")}
                found.sort(key=lambda a: (-a["count"], a["name"]))
                entry.update(list=found[:TOP], updated=entry["tried"], failed=False)
                print(f"{platform}: updated, {len(entry['list'])} accounts")
            except Problem as problem:
                entry["failed"] = True
                print(f"::warning::{platform}: not updated, the old list stays. Reason: {problem}")
            except Exception as error:  # a strange answer on one platform must not stop the others
                entry["failed"] = True
                print(f"::warning::{platform}: not updated, the old list stays. Unexpected answer ({type(error).__name__})")
        last = when(entry["updated"])
        if platform == "youtube" and last and now - last > YOUTUBE_KEEP:
            entry.update(list=[], updated=None)
            print("youtube: the list was older than 30 days and is removed, as YouTube's rules ask")
    forget(history, now)
    if look_for_tops and keys["youtube"] and result["youtube"]["list"] and not result["youtube"]["failed"]:
        try:  # an extra: when it fails, the lists are still good
            print(f"most viewed videos: {youtube_tops(tops, result['youtube']['list'], keys['youtube'], now, get, wait)} channels updated")
        except Exception as error:
            print(f"::warning::most viewed videos: not updated ({error if isinstance(error, Problem) else type(error).__name__})")
    for platform in TOP_PATHS if look_for_tops and keys["sociavault"] else []:
        tried = when(dig(tops, "tried." + platform))
        if not result[platform]["list"] or tried and now - tried < WEEK:
            continue
        tops.setdefault("tried", {})[platform] = now.isoformat(timespec="seconds")  # also when it fails: never twice in a week
        try:
            print(f"most viewed on {platform}: {sociavault_tops(tops, platform, result[platform]['list'], keys['sociavault'], now, get, wait)} accounts updated")
        except Exception as error:
            print(f"::warning::most viewed on {platform}: stopped ({error if isinstance(error, Problem) else type(error).__name__})")
    forget_tops(tops, result, now)
    return result


def save(data):
    text = json.dumps(data, ensure_ascii=False, indent=1)
    (HERE / "data.json").write_text(text + "\n", encoding="utf-8")
    (HERE / "data.js").write_text("window.BIG_DATA = " + text.replace("<", "\\u003c") + ";\n", encoding="utf-8")


def read_history(path):
    return json.loads(path.read_text(encoding="utf-8").split("=", 1)[1].strip().rstrip(";")) if path.exists() else {}


def save_history(history, path):
    lines = [json.dumps(p) + ": {\n" + ",\n".join(json.dumps(a) + ": " + json.dumps(r, separators=(",", ":")) for a, r in past.items()) + "\n}"
             for p, past in history.items()]
    path.write_text("window.BIG_HISTORY = {\n" + ",\n".join(lines).replace("<", "\\u003c") + "\n};\n", encoding="utf-8")


def read_tops(path):
    return json.loads(path.read_text(encoding="utf-8").split("=", 1)[1].strip().rstrip(";")) if path.exists() else {}


def save_tops(tops, path):
    path.write_text("window.BIG_TOP = " + json.dumps(tops, ensure_ascii=False, indent=1).replace("<", "\\u003c") + ";\n", encoding="utf-8", newline="\n")


def main():
    accounts = json.loads((HERE / "accounts.json").read_text(encoding="utf-8"))
    path = HERE / "data.json"
    # If data.json or history.js cannot be read we stop here, so good numbers are never overwritten by nothing.
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    keys = {"youtube": os.environ.get("YOUTUBE_API_KEY", "").strip(), "sociavault": os.environ.get("SOCIAVAULT_API_KEY", "").strip()}
    history, tops = read_history(HERE / "history.js"), read_tops(HERE / "top.js")
    save(update(data, accounts, keys, datetime.now(timezone.utc), "--all" in sys.argv, history=history, tops=tops))
    save_history(history, HERE / "history.js")
    save_tops(tops, HERE / "top.js")


if __name__ == "__main__":
    main()
