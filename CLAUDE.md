# BIG

A phone-first web app: the 100 biggest accounts on YouTube, Spotify, TikTok, Instagram, Twitch, X and Facebook. One tab per platform, a name search, and the date each list was last updated.

## Rules for this app
- **Never invent or estimate a number.** A list only changes when the service really answered. When an update fails, the
  last good list and its old date stay.
- Keys only live in GitHub Actions secrets: `YOUTUBE_API_KEY` and `SOCIAVAULT_API_KEY`. Never in the code, the chat or a log.
- **Cost:** YouTube every day (official API). The other lists once a week through SociaVault: 1 credit per
  account, 720 a week, about 3,100 a month. Dad chose weekly and said yes to this
  amount (27 December 2026). Ask before making it cost more.
- **Live** at https://robinmaddicott.github.io/big/ since 27 December 2026. The repo is public (free GitHub Pages needs that),
  so never put anything private in it, and keep GitHub's private email address in this repo's git settings.
- Every account in `accounts.json` must be checked before it is added (see `SOURCES.md`).
- **Learn more** never guesses who somebody is: a description belongs to the exact account ID, or to a page checked by hand
  (`"wiki"` in `accounts.json`). Without one the app says so. Always show where the text and the picture come from.
- **Say a number** uses the browser's own speech recognition: free, no key, and BIG never gets the sound. It opens nothing when it is
  not sure of the number. Isaac wants it to listen directly, also in the iPhone app.
  There it works once per page load and is deaf after that (WebKit bug 321436), so the page reloads after each use (`renew`).
  Elsewhere it tries three times. After misses a number box appears.
- YouTube's rules: numbers older than 30 days are removed, and the page links to the YouTube terms.
- Bold blue and yellow, big "BIG". No platform logos. No emojis. Names go on the page with `textContent`.

## Files
| File | What it does |
| --- | --- |
| `index.html` | The whole page: look and code |
| `accounts.json` | The accounts we compare on each platform |
| `update.py` | Gets the numbers and writes `data.json` and `data.js` |
| `about.py` | Gets the Learn more descriptions and pictures from Wikipedia (free) and writes `about.js`, once a week or when somebody new is on a list |
| `about.js` | The descriptions. Loaded when somebody presses Learn more |
| `data.json`, `data.js` | The lists. `data.js` is the same data, for opening the page by double-click |
| `.github/workflows/daily.yml` | Runs the tests and the update every day, and puts the page online |
| `voice-test/` | A separate page to try a listener that works on the phone itself (Vosk). Dad said yes to the test. Not used by BIG yet |
| `manifest.webmanifest`, `icons/` | Lets a phone install BIG on the home screen |
| `SOURCES.md` | How the accounts and services were checked, and why Threads is not in it |
| `tests/test_update.py`, `tests/test_about.py`, `tests/run.js` | Automatic tests |

## Session commands (used by /start-session and /close-session)
- Test: `node tests/run.js` (must end with `ALL OK`). It also runs the Python tests when Python is installed (or set
  `PYTHON` to a python.exe). GitHub always runs them before an update.
- How to test in the browser: double-click `index.html`, then Ctrl+F5
- Desktop copy: none (BIG is a website)
- Start extras: none
- Close extras: none
- GitHub: `RobinMaddicott/big` (public). One branch per task, PR, Isaac tests and merges. Only
  the daily robot saves `data.json`, `data.js` and `about.js` straight to `main`.
