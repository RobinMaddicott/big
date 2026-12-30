# How BIG was checked (27 December 2026)

## Services
| Platform | Service | Why |
| --- | --- | --- |
| YouTube | Official YouTube Data API | 4 of 10,000 daily units per update. Rounded to three digits by YouTube |
| Spotify | SociaVault | Spotify's own API stopped giving artist followers in February 2026, and never gave monthly listeners |
| Twitch | SociaVault | The official API can give the total, but only with a logged-in user's token that must be renewed |
| X | SociaVault | The official API costs 0.010 dollar per profile, about twice as much |
| TikTok, Instagram, Facebook | SociaVault | We did not look into their official APIs for this |
| Threads | Not included | SociaVault can read it, but we found no trustworthy list of who is biggest, so a top 100 could be wrong |

SociaVault is not run by the platforms: it reads public profile pages.

## Accounts
We compare 120 accounts on each platform (more on YouTube, which is free) and show the top 100.
- Who to compare: Famadex's rankings for December 2026 (all platforms except Spotify), and Kworb's list of monthly listeners for
  Spotify. We looked for missing names in Social Blade (Instagram, TikTok), TwitchMetrics, Wikipedia and Wikidata.
- YouTube: every channel ID comes from YouTube itself (the older ones from its feed, the new ones from the channel's own page).
- Spotify: the IDs come from Kworb, which links every artist to Spotify.
- Instagram: the follower number on every account's own page was within 5% of the ranking.
- Facebook: the follower number was read from every page itself.
- TikTok, X, Twitch: the platform's own site says that every account exists.
- One Facebook page per brand: pages for different countries show the same total for the whole brand (National Geographic, Coca-Cola,
  Samsung, Candy Crush, Prime Video, The Fast Saga, FC Bayern, Xinhua). `SamsungNZ` shows Samsung's total of 162 million;
  `SamsungGlobal` shows only 44.6 million.
- Left out: `nickiminaj` and `justinbieber` (Instagram; Justin Bieber is `lilbieber`), `eooly` (TikTok) and `jadoreshayne` (Twitch) show
  no account any more. `mileycyrus` (Instagram) shows 0 followers. `riyaz.14` and `ox_zung` (TikTok) now show another name.
- Kick was removed on 27 December 2026, because Isaac did not want it any more.
- At every update `update.py` also checks that the answer is about the account we asked for (not possible for Facebook).

## Learn more (28 December 2026)
- Text: the first sentences of the English Wikipedia page (CC BY-SA 4.0, so the app names it and says it is shortened).
- Which page: Wikidata links account IDs to pages. When an ID leads to two pages we use neither, unless we checked one by hand.
- By hand: 67 accounts have `"wiki"` in `accounts.json`. We read the start of each page to see that it is the right one. For a second or
  fan-made channel it is the page of the person or company it is about.
- Picture: the free one from the Wikipedia page, with the maker and the license. A picture without a known license is not used.
- No free picture: the account's own profile picture, straight from the platform (we keep no copy). Those links come with the
  numbers, so they cost nothing extra. Instagram does not let other websites show its pictures, and TikTok's links stop working
  after a while. Then the app shows the first letter of the name.

## Also on (29 December 2026)
- Other accounts: the Wikidata item of somebody's Wikipedia page lists their accounts by exact ID. Old ones (with an end date) do not count.
  With more than two accounts on one platform we show none, because we cannot tell which is the main one (brands have one per country).
- On a platform where we already have a checked account of that person, Wikidata's accounts are not shown.
- Somebody's other accounts in our own lists are found the same way: they share the same checked page. Never by name.
- Shows: Wikidata items where the person is presenter, creator or main subject, and that Netflix, Prime Video, Disney+ or Apple TV made
  (original broadcaster), or where streaming services are the only distributors. "Cast member" is left out: that also lists everybody
  who is in a programme for a moment. Up to four shows are named, the rest is counted.
- The four services are Wikidata items Q907311, Q4740856, Q54958752 and Q62446736. We looked each one up.
- Wikidata misses shows. By hand so far: Stokes Twins on Netflix (netflix.com/title/82791053, read on 29 December 2026: "Stokes Twins",
  2026, starring Alan and Alex Stokes).
- We tried other ways first: asking for "cast member" gave hundreds of old films, and the film databases do not know most YouTubers.

## Tags (30 December 2026)
- Wikidata genres (P136), sports (P641), jobs (P106) and kinds (P31) of the same checked page. `tags.json` turns the exact codes into tags, so
  "dance-pop" and "electropop" both become Pop. The tags with the most matches come first, four at most.
- For a musician only the genres count, because Wikidata calls nearly every singer an actor too.
- By hand (`"pages"` in `tags.json`): the pages where Wikidata was wrong or too thin. It called IShowSpeed a hip-hop act and
  Joe Biden an American football player. We chose those tags from what the Wikipedia page says. These win from Wikidata.
- When a page does not say what somebody makes, there is no tag. Accounts without a Wikipedia page have no tags either.

## Most viewed video and most played song (29 December 2026)
- YouTube: `search.list` with the channel ID, `order=viewCount`, `type=video`. Since June 2026 searches have their own allowance of
  100 a day (1 each), apart from the 10,000 units. We look at the first 5 videos, ask `videos.list` for their real view counts, and
  take the highest one that says itself that it belongs to the channel. YouTube does not promise that the search is complete, so
  the page says where the answer comes from. Kept 28 days at most (YouTube allows 30), refreshed weekly.
- Spotify: SociaVault's `spotify/artist` answer has `data.discography.topTracks` with a `playcount` per song. We take the highest.
  It is Spotify's own list of the artist's popular songs (about ten), so a very old hit could be missing. No extra credits.
- TikTok: `tiktok/videos` with `sort_by=popular`. We take the video with the most plays that names the account as its author.
- X: `twitter/user-tweets`, which gives about 100 popular posts. We take the one with the most views that the account wrote itself
  (no reposts). Only newer posts have a number of views.
- Twitch: `twitch/user/videos` with `sort_by=VIEWS`, up to 100 videos. Old live streams are deleted by Twitch, so this is the most
  viewed video that is still there. Clips through Twitch's own free API could be added later, but need a new key.
- These three cost 1 credit per account, 300 a week. When the first 5 accounts of a platform give nothing usable the robot stops
  and writes in its log what the answer looked like (names only), and it does not try again for a week.
- Not possible: Instagram and Facebook only give the latest 10 or so posts per credit, with no "most viewed" order.
- All of this was read in the services' manuals on 29 December 2026. The keys only live at GitHub, so the first real answers
  come from the robot.

## Started, first video and first single (30 December 2026)
- YouTube: `snippet.publishedAt` of the channel, and the uploads list (`playlistItems`, 1 unit per 50 videos) read to the end. We take the oldest video that is still
  public. YouTube shows at most 20,000 videos of a channel, so a bigger channel gets no first video. Every 25 days we look if the video is still there.
- X, TikTok and Facebook: `core.created_at`, `user.createTime` and `creationDate` in the answers we already pay for (read in the manual, not seen for real yet).
- X and Twitch before that: the start date (P580) that Wikidata has at the exact account name, only when it is one exact day. 88 on X and 45 on Twitch.
- How it started, for the person behind a checked page: Wikidata's "work period (start)" (P2031) and "inception" (P571), and the start dates of their YouTube, X, Twitch and
  TikTok accounts. Two different answers for a career start means none is shown. A joined date can be of an account they had before. Not used: Instagram and Facebook
  dates in Wikidata, which were often of a new name. Counted on 30 December 2026: 590 of the 700 places on the lists have something. The rest mostly have no page.
- Spotify does not tell when an artist joined. First single: read by hand on the English Wikipedia page of the song or the artist, mostly where it says "debut single".
  For some the first release was an EP, a mixtape or an album. When only the year was sure, only the year is shown. Artists we were not sure about have none.
  Trying it automatically went wrong: MusicBrainz gave Eminem a leaked tape and missed "One Time" for Justin Bieber, and Wikidata dates covers by the old song.
- Covers: Cover Art Archive.
- Not possible: first posts. Instagram gives only the newest posts, X about 100 popular ones, and on TikTok we would pay for every page back.
  TikTok's `max_cursor` looks like a time, so jumping straight to the first videos may work. That needs a paid test, so Dad's yes first.

## Say a number (28 December 2026)
- Tool: vosk-browser 0.0.8 (Apache 2.0) with `vosk-model-small-en-us-0.15` from alphacephei.com. Together about 47 MB. The sound stays on the phone.
- `get-files.sh` downloads them when the website is made, and refuses a file that is not exactly the one we checked.
- Tried with two computer voices, normal and higher: 398 of 398 numbers right. Isaac's own voice in the iPhone app: 10 of 10.

## Analytics (28 December 2026)
- Views come with the subscribers from the YouTube API, so they cost nothing extra. The first numbers are the lists that were already saved
  in git on 27 and 28 December, without views.
- YouTube's rules: statistics may be kept for 30 days (III.E.4.b), we keep 9. Rule III.E.4.h forbids new or derived metrics, but the guide
  names "Number of subscribers gained or lost" as acceptable. So it is not certain that we may show it.
- Spotify gives monthly listeners only. From the others we only collect followers, so there is no chart of people watching.
