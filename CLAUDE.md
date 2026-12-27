# BIG

A phone-first web app: the 50 biggest channels on YouTube, the 15 biggest accounts on Spotify, TikTok, Instagram, Twitch,
X and Facebook, and the top 10 on Kick. One tab per platform, a name search, and the date each list was last updated.

## Rules for this app
- **Never invent or estimate a number.** A list only changes when the service really answered. When an update fails, the
  last good list and its old date stay.
- Keys only live in GitHub Actions secrets: `YOUTUBE_API_KEY` and `SOCIAVAULT_API_KEY`. Never in the code, the chat or a log.
- **Cost:** YouTube every day (official API). The other lists once a week through SociaVault: 1 credit per
  account, about 134 a week, about 580 a month. Dad chose weekly, and chose a top 50 for
  YouTube only (27 December 2026). Ask before making it cost more.
- **Live** at https://robinmaddicott.github.io/big/ since 27 December 2026. The repo is public (free GitHub Pages needs that),
  so never put anything private in it, and keep GitHub's private email address in this repo's git settings.
- Every account in `accounts.json` must be checked before it is added (see `SOURCES.md`).
- YouTube's rules: numbers older than 30 days are removed, and the page links to the YouTube terms.
- Bold blue and yellow, big "BIG". No platform logos. No emojis. Names go on the page with `textContent`.

## Files
| File | What it does |
| --- | --- |
| `index.html` | The whole page: look and code |
| `accounts.json` | The accounts we compare on each platform |
| `update.py` | Gets the numbers and writes `data.json` and `data.js` |
| `data.json`, `data.js` | The lists. `data.js` is the same data, for opening the page by double-click |
| `.github/workflows/daily.yml` | Runs the tests and the update every day, and puts the page online |
| `manifest.webmanifest`, `icons/` | Lets a phone install BIG on the home screen |
| `SOURCES.md` | How the accounts and services were checked, and why Threads is not in it |
| `tests/test_update.py`, `tests/run.js` | Automatic tests |

## Session commands (used by /start-session and /close-session)
- Test: `node tests/run.js` (must end with `ALL OK`). It also runs the Python tests when Python is installed (or set
  `PYTHON` to a python.exe). GitHub always runs them before an update.
- How to test in the browser: double-click `index.html`, then Ctrl+F5
- Desktop copy: none (BIG is a website)
- Start extras: none
- Close extras: none
- GitHub: `RobinMaddicott/big` (public). One branch per task, PR, Isaac tests and merges. Only
  the daily robot saves `data.json` and `data.js` straight to `main`.
