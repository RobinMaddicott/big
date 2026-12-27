# How BIG was checked (27 December 2026)

## Services
| Platform | Service | Why |
| --- | --- | --- |
| YouTube | Official YouTube Data API | 2 of 10,000 daily units per update. Rounded to three digits by YouTube |
| Spotify | SociaVault | Spotify's own API stopped giving artist followers in February 2026, and never gave monthly listeners |
| Twitch | SociaVault | The official API can give the total, but only with a logged-in user's token that must be renewed |
| X | SociaVault | The official API costs 0.010 dollar per profile, about twice as much |
| TikTok, Instagram, Facebook | SociaVault | We did not look into their official APIs for this |
| Kick | SociaVault | The official channels page of the API lists no follower count |
| Threads | Not included | SociaVault can read it, but we found no trustworthy list of who is biggest, so a top 15 could be wrong |

SociaVault is not run by the platforms: it reads public profile pages.

## Accounts
- Who to compare: Wikipedia's lists of most-followed accounts and most monthly listeners. Kick: two lists from December 2026.
- YouTube: 99 channels from Wikipedia's page, for the top 50. Every channel ID was checked with YouTube's own channel feed.
- Spotify: every artist ID was checked with Spotify's own name lookup.
- TikTok, Instagram, Twitch, Facebook, Kick: Wikidata, or the name shown on the platform's own page.
- X: Wikidata, except `justinbieber`, `ladygaga` and `YouTube`. For those we only know that the account exists, and they come from Wikipedia's list.
- Left out: `easyliker`, `jadoreshayne`, `edu90`, `elspreen` (Twitch) and `nickiminaj` (Instagram). Their pages do not show an account any more.
- Samsung on Facebook: Wikipedia says 162 million, but the pages we found show 44.6 million (`SamsungGlobal`) and 4.8 million
  (`Samsung`), so it is not in our top 15. Netflix, Meta and Coca-Cola matched Facebook's own pages on 27 December 2026.
- At every update `update.py` also checks that the answer is about the account we asked for (not possible for Facebook and Kick).
