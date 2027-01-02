# BIG

A phone-first web app: the 100 biggest accounts on YouTube, Spotify, TikTok, Instagram, Twitch, X and Facebook. One tab per platform, a name search, and the date each list was last updated.

## Rules for this app
- **Never invent or estimate a number.** A list only changes when the service really answered. When an update fails, the
  last good list and its old date stay.
- Keys only live in GitHub Actions secrets: `YOUTUBE_API_KEY` and `SOCIAVAULT_API_KEY`. Never in the code, the chat or a log.
- **Cost:** YouTube every day (official API). The other lists once a week through SociaVault: 1 credit per
  account, 720 a week. Plus 300 a week for the most viewed video or post on TikTok, X and Twitch. Together about
  4,400 a month. Dad said yes to the lists on 27 December 2026 and to the extra 300 on 29 December 2026 (Isaac passed it on).
  Ask before making it cost more.
- **Live** at https://robinmaddicott.github.io/big/ since 27 December 2026. The repo is public (free GitHub Pages needs that),
  so never put anything private in it, and keep GitHub's private email address in this repo's git settings.
- Every account in `accounts.json` must be checked before it is added (see `SOURCES.md`).
- **Learn more** never guesses who somebody is: a description belongs to the exact account ID, or to a page checked by hand
  (`"wiki"` in `accounts.json`). Without one the app says so. Always show where the text and the picture come from.
- **Also on** (inside Learn more) shows where else somebody is: their other accounts and their shows on Netflix, Prime Video,
  Disney+ and Apple TV. It never matches on a name: everything hangs on the same checked page. Accounts and most shows come from
  Wikidata (free). A show Wikidata misses is added by hand as `"shows"` in `accounts.json`, only after reading the service's own page.
  Isaac asked for this on 29 December 2026.
- **Tags** (inside Learn more) say what somebody makes: genres for musicians, otherwise things like Gaming, Football or Comedy. Pressing one shows
  everybody else in BIG with that tag, each person once. They belong to the checked page, never to a name. `tags.json` says which Wikidata genre,
  sport or job becomes which tag, and holds the tags chosen by hand after reading the Wikipedia page (these win). Free. No page means no tags.
  Isaac asked for this on 30 December 2026.
- **How it started** (inside Learn more, Isaac asked on 30 December 2026). Everything we know about one person together, whichever platform you open them on, because the first
  version was too empty. It goes by the checked page, never by name. Career started or founded: Wikidata. "Joined X" comes from the platform's own answer (YouTube, and from
  the weekly answers TikTok, X and Facebook) or from Wikidata (YouTube, X, Twitch and TikTok). First video: the oldest one still on the YouTube channel, also for people outside our YouTube list, read by `first.py` from
  the official API (free, 2,000 pages a run at most). First single: Spotify, checked by hand on Wikipedia, `"first"` in `accounts.json`. Do not automate it: MusicBrainz
  and Wikidata both gave wrong ones. No first posts on Instagram, X and TikTok: the service cannot give them cheaply. A link to somebody's first year on X was tried and
  taken out: it only sent people away.
- **Three buttons under the title** (Isaac asked for them on 30 December 2026). *Tags*: every tag with how many people have it. *Favourites*: the star in
  Learn more, saved in `localStorage` (`big-favourites`) on the device only. *Climbers*: who gained (5) and lost (3) the most in a week per platform, worked
  out from `history.js`. No YouTube there, because its rules are unclear. The button is hidden until there is a real week of numbers.
- **Most viewed video / most played song** (inside Learn more, with its thumbnail). YouTube: the official API's search, free, but only
  100 searches a day, so the robot does 45 channels a run and each channel again after a week. Spotify: the song with the most plays
  in the artist's popular list, which comes with the weekly answer we already pay for. TikTok, X and Twitch: 1 SociaVault credit
  per account in the top 100, once a week, so 300 a week. Never twice in a week, also not after a failure. Instagram and Facebook
  cannot give an honest "most viewed ever", so they stay out.
- **Say a number** uses Vosk, a listener that works on the device itself: free, no key, the sound goes nowhere. 47 MB, downloaded once
  and only after asking. Do not go back to the browser's own speech recognition: it went deaf in Isaac's iPhone app (WebKit bug
  321436). The microphone stays on for two minutes on purpose. When listening fails, a number box appears.
- YouTube's rules: numbers older than 30 days are removed, and the page links to the YouTube terms.
- **Analytics** is one sentence and one simple chart. Isaac found the first version hard to understand and too empty (28 December 2026), so
  keep it simple. The button only appears when there is a real week of numbers. Only real numbers, never a guess for a missing day.
  YouTube's rules are unclear about views per week (policy III.E.4.h against their own guide). Isaac chose to show them; if YouTube
  objects, set `YOUTUBE_CHANGES` in `index.html` to `false` and only YouTube's totals are shown. The other lists stay weekly.
- Bold blue and yellow, big "BIG". No platform logos. No emojis. Names go on the page with `textContent`.

## Files
| File | What it does |
| --- | --- |
| `index.html` | The whole page: look and code |
| `accounts.json` | The accounts we compare on each platform |
| `update.py` | Gets the numbers and writes `data.json` and `data.js`, and the most viewed videos and most played songs in `top.js` |
| `top.js` | The most viewed video per YouTube channel and most played song per Spotify artist. Loaded when somebody presses Learn more |
| `first.py` | Gets the first video of each YouTube channel and the start dates from Wikidata, copies the first singles from `accounts.json`, and writes `first.js` |
| `first.js` | First videos, first singles and start dates. Loaded when somebody presses Learn more |
| `about.py` | Gets the Learn more descriptions and pictures from Wikipedia, and the other accounts and shows for "Also on" from Wikidata (all free), and writes `about.js`, once a week or when somebody new is on a list |
| `tags.json` | Which Wikidata codes become which tag, and the tags chosen by hand per Wikipedia page |
| `about.js` | The descriptions. Loaded when somebody presses Learn more |
| `data.json`, `data.js` | The lists. `data.js` is the same data, for opening the page by double-click |
| `history.js` | Older numbers for Analytics: 9 days of YouTube, 35 days of the others. `update.py` writes it |
| `.github/workflows/daily.yml` | Runs the tests and the update every day, and puts the page online |
| `voice/get-files.sh` | Downloads the listener (Vosk) when the website is made. The files are too big for the repo |
| `voice-test/` | The page where Isaac tested the listener on his iPhone (10 out of 10). BIG does not need it |
| `manifest.webmanifest`, `icons/` | Lets a phone install BIG on the home screen |
| `SOURCES.md` | How the accounts and services were checked, and why Threads is not in it |
| `trailer/` | The trailer (34 seconds, upright), filmed in the real app with the real lists: `stage.html` is what you see and hear, `make.mjs` films it (`stills` = pictures, `sound` = only new music). BIG itself does not need it. No photos of people, no YouTube numbers (those may not be kept longer than 30 days), and the date of the numbers is on the last picture |
| `tests/test_update.py`, `tests/test_about.py`, `tests/test_first.py`, `tests/run.js` | Automatic tests |

## Session commands (used by /start-session and /close-session)
- Test: `node tests/run.js` (must end with `ALL OK`). It also runs the Python tests when Python is installed (or set
  `PYTHON` to a python.exe). GitHub always runs them before an update.
- How to test in the browser: double-click `index.html`, then Ctrl+F5
- Desktop copy: none (BIG is a website)
- Start extras: none
- Close extras: none
- GitHub: `RobinMaddicott/big` (public). One branch per task, PR, Isaac tests and merges. Only
  the daily robot saves `data.json`, `data.js`, `about.js`, `history.js`, `top.js` and `first.js` straight to `main`.
