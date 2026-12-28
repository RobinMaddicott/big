"""Updates about.js: who the accounts on our lists are, for the Learn more button.

Everything comes from Wikipedia. Wikidata knows which page belongs to which account, by the exact account ID,
so we never guess from a name. An account can also have a page that we checked by hand ("wiki" in accounts.json).
An account without a page gets no text: the app then says that there is no description yet.
Free, no key needed. Runs once a week, or when somebody new is on a list.

Run: python about.py            (when it is due)
     python about.py --all      (now)
"""
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

from update import ORDER, Problem, dig, when

HERE = Path(__file__).resolve().parent
START = "window.BIG_ABOUT = "
WEEK = timedelta(days=6, hours=12)
LONGEST = 480                            # letters in a description
MAX_LOST = 0.2                           # losing more pages than this at once is a mistake, not the truth
WIKIPEDIA = "https://en.wikipedia.org/w/api.php?"
WIKIDATA = "https://query.wikidata.org/sparql?"
# The Wikidata property that holds the account ID of each platform.
PROPERTY = {"youtube": "P2397", "spotify": "P1902", "tiktok": "P7085", "instagram": "P2003", "twitch": "P5797", "x": "P2002", "facebook": "P2013"}
EXACT = ("youtube", "spotify")           # here capitals matter; everywhere else they do not
SHORT_WORDS = re.compile(r"(?:\b[A-Z]|\b(?:Jr|Sr|Dr|Mr|Mrs|Ms|St|Inc|Ltd|Co|Corp|No|vs|feat|lit|pronounced))\.$")


def fetch(url):
    """Returns (status, parsed JSON or None, seconds the service asks us to wait)."""
    request = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "big-top-lists/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=45) as reply:
            return reply.status, json.load(reply), 0
    except urllib.error.HTTPError as error:
        pause = error.headers.get("Retry-After") or ""
        return error.code, None, int(pause) if pause.isdigit() else 0
    except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError):
        return 0, None, 0


def ask(url, get, wait):
    for turn in range(4):
        status, reply, pause = get(url)
        if status == 200 and isinstance(reply, dict) and "error" not in reply:
            wait(1)  # Wikipedia is free for everybody, so we ask calmly
            return reply
        if pause > 120:
            break
        wait(max(pause, 5 * 2 ** turn))
    raise Problem(f"{urllib.parse.urlsplit(url).netloc} answered {status}")


def same(platform, account_id):
    return account_id if platform in EXACT else account_id.lower()


def find_pages(platform, ids, get, wait):
    """{account ID: Wikipedia title}. An account that could be two different pages is left out."""
    found = {}
    for start in range(0, len(ids), 50):
        part = ids[start:start + 50]
        ways = sorted({w for i in part for w in ([i] if platform in EXACT else [i, i.lower(), i.capitalize()])})
        # Old and wrong account names in Wikidata (deprecated, or with an end date) do not count.
        query = f"""SELECT ?id ?title WHERE {{ VALUES ?id {{ {' '.join(json.dumps(w) for w in ways)} }}
          ?item p:{PROPERTY[platform]} ?s . ?s ps:{PROPERTY[platform]} ?id .
          FILTER NOT EXISTS {{ ?s wikibase:rank wikibase:DeprecatedRank }} FILTER NOT EXISTS {{ ?s pq:P582 ?end }}
          ?page schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> ; schema:name ?title }}"""
        reply = ask(WIKIDATA + urllib.parse.urlencode({"query": query, "format": "json"}), get, wait)
        for row in reply["results"]["bindings"]:
            found.setdefault(same(platform, row["id"]["value"]), set()).add(row["title"]["value"])
    return {i: next(iter(found[same(platform, i)])) for i in ids if len(found.get(same(platform, i), ())) == 1}


def tidy(match):
    """Wikipedia puts how to say a name first: "( MY-lee; born 1992)". That is hard to read, so it goes."""
    parts = [p.strip() for p in match.group(1).split(";")]
    if match.group(1).startswith((" ", ";")) and not parts[0].startswith("born"):
        parts = parts[1:]
    parts = [p for p in parts if p and "[" not in p]
    return " (" + "; ".join(parts) + ")" if parts else ""


def shorten(text):
    """The first sentences of a text, whole sentences only."""
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    start = lines.pop(0) if lines else ""
    while lines and not re.search(r"[.!?][\"”')]?$", start):  # a line that stops in the middle of a sentence
        start += " " + lines.pop(0)
    text = re.sub(r"\s*\(([^()]*)\)", lambda m: tidy(m) if m.group(1)[:1] in " ;" or "[" in m.group(1) else m.group(0), start)
    text = re.sub(r"\s+", " ", text).replace(" ,", ",").replace("..", ".").strip()
    if len(text) <= LONGEST:
        return text
    ends = [m.end(1) for m in re.finditer(r"([.!?][\"”')]?)\s+(?=[A-Z0-9\"“])", text) if not SHORT_WORDS.search(text[:m.start() + 1])]
    good = [e for e in ends if e <= LONGEST]
    if good:
        return text[:good[-1]]
    return text[:LONGEST].rsplit(" ", 1)[0].rstrip(",;:") + "..."


def words(value):
    """Plain text from the little bits of HTML that Wikimedia sends."""
    text = re.sub(r"<(style|script)\b.*?</\1>", "", value or "", flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", text))).strip()


def wikimedia(url):
    parts = urllib.parse.urlsplit(url or "")
    good = parts.scheme == "https" and (parts.hostname or "").endswith((".wikimedia.org", ".wikipedia.org"))
    return urllib.parse.urlunsplit(parts._replace(query="")) if good else None


def read_pages(titles, get, wait):
    """{title we asked for: {title, text, link, and when there is a free picture: img, file, by, license}}"""
    pages = {}
    for start in range(0, len(titles), 20):
        part = titles[start:start + 20]
        query = ask(WIKIPEDIA + urllib.parse.urlencode({
            "action": "query", "format": "json", "formatversion": 2, "redirects": 1, "titles": "|".join(part),
            "prop": "extracts|pageimages|pageprops|info", "inprop": "url", "ppprop": "disambiguation", "exintro": 1, "explaintext": 1, "exlimit": 20,
            "piprop": "thumbnail|name", "pithumbsize": 500, "pilicense": "free", "pilimit": 20}), get, wait)["query"]
        moved = {m["from"]: m["to"] for kind in ("normalized", "redirects") for m in query.get(kind, [])}
        known = {p["title"]: p for p in query["pages"]}
        for title in part:
            to = title
            for _ in range(3):
                to = moved.get(to, to)
            page = known.get(to, {})
            text = shorten(page.get("extract") or "")
            if len(text) < 30 or "disambiguation" in page.get("pageprops", {}):
                continue
            pages[title] = {"title": to, "text": text, "link": page["fullurl"]}
            img = wikimedia(dig(page, "thumbnail.source"))
            if img and page.get("pageimage"):
                pages[title].update(img=img, file="File:" + page["pageimage"].replace("_", " "))
    credit(pages, get, wait)
    return pages


def credit(pages, get, wait):
    """Adds who made each picture. A picture whose license we cannot name is not used."""
    files = sorted({p["file"] for p in pages.values() if "file" in p})
    facts = {}
    for start in range(0, len(files), 40):
        query = ask(WIKIPEDIA + urllib.parse.urlencode({
            "action": "query", "format": "json", "formatversion": 2, "prop": "imageinfo", "iiprop": "url|extmetadata", "iilimit": 1,
            "iiextmetadatafilter": "Artist|LicenseShortName|LicenseUrl", "titles": "|".join(files[start:start + 40])}), get, wait)["query"]
        for page in query["pages"]:
            info = (page.get("imageinfo") or [{}])[0]
            facts[page["title"]] = (wikimedia(info.get("descriptionurl")), info.get("extmetadata") or {})
    for page in pages.values():
        name = page.pop("file", None)
        if not name:
            continue
        link, meta = facts.get(name, (None, {}))
        license_name = words(dig(meta, "LicenseShortName.value"))
        if not link or not license_name:
            del page["img"]
            continue
        page.update(file=link, by=words(dig(meta, "Artist.value"))[:80] or "Unknown", license=license_name)
        address = dig(meta, "LicenseUrl.value") or ""
        if address.startswith("//"):
            address = "https:" + address
        if re.match(r"https?://", address):
            page["licenseLink"] = address


def due(old, data, now):
    updated = when(old.get("updated"))
    if not updated or now - updated >= WEEK:
        return True
    return any(a["id"] not in old["accounts"].get(p, {}) for p in ORDER for a in dig(data, p + ".list") or [])


def collect(old, data, accounts, now, get=fetch, wait=time.sleep):
    """Returns the new texts. Raises Problem when something is wrong, so the old ones can stay."""
    titles = {}
    with ThreadPoolExecutor(2) as pool:
        everybody = dict(zip(ORDER, pool.map(lambda p: find_pages(p, [a["id"] for a in dig(data, p + ".list") or []], get, wait), ORDER)))
    for platform in ORDER:
        ids = [a["id"] for a in dig(data, platform + ".list") or []]
        by_hand = {a["id"]: a["wiki"] for a in accounts[platform] if a.get("wiki")}
        found = {**everybody[platform], **by_hand}
        titles[platform] = {i: found.get(i) for i in ids}
    pages = read_pages(sorted({t for p in titles.values() for t in p.values() if t}), get, wait)
    result = {p: {i: t if t in pages else None for i, t in people.items()} for p, people in titles.items()}
    had = [(p, i) for p, people in old.get("accounts", {}).items() for i, t in people.items() if t and i in result.get(p, {})]
    lost = [pair for pair in had if not result[pair[0]][pair[1]]]
    if len(lost) > MAX_LOST * len(had):
        raise Problem(f"{len(lost)} of {len(had)} descriptions disappeared")
    return {"updated": now.isoformat(timespec="seconds"), "accounts": result, "pages": pages}


def load(path):
    return json.loads(path.read_text(encoding="utf-8").removeprefix(START).rstrip().rstrip(";")) if path.exists() else {}


def main():
    accounts, data = (json.loads((HERE / f).read_text(encoding="utf-8")) for f in ("accounts.json", "data.json"))
    path, now = HERE / "about.js", datetime.now(timezone.utc)
    old = load(path)
    if "--all" not in sys.argv and not due(old, data, now):
        print("descriptions: not due yet")
        return
    try:
        new = collect(old, data, accounts, now)
    except Exception as problem:  # the old descriptions stay, and the lists still go online
        print(f"::warning::descriptions: not updated, the old ones stay. Reason: {problem or type(problem).__name__}")
        return
    path.write_text(START + json.dumps(new, ensure_ascii=False, indent=1).replace("<", "\\u003c") + ";\n", encoding="utf-8", newline="\n")
    for p, people in new["accounts"].items():
        print(f"{p}: {sum(1 for t in people.values() if t)} of {len(people)} have a description")


if __name__ == "__main__":
    main()
