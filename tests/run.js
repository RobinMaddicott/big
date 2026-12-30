// Automatic tests. Run with: node tests/run.js   (must end with ALL OK)
'use strict';
const fs = require('fs'), path = require('path'), { spawnSync } = require('child_process');
const root = path.join(__dirname, '..'), read = f => fs.readFileSync(path.join(root, f), 'utf8');
let failed = 0, passed = 0;
function check(name, ok) { if (ok) passed++; else { failed++; console.log('FAILED: ' + name); } }

const html = read('index.html'), people = JSON.parse(read('accounts.json')), data = JSON.parse(read('data.json'));
try { new Function(html.match(/<script>([\s\S]*)<\/script>/)[1]); check('the page code can be read', true); } catch (e) { check('the page code can be read: ' + e.message, false); }
const helpers = (html.match(/^  function \w+/gm) || []).map(f => f.trim().slice(9));
check('no two helpers of the page have the same name: ' + helpers.filter((f, i) => helpers.indexOf(f) !== i).join(', '), helpers.length > 20 && new Set(helpers).size === helpers.length);
const box = {}; new Function('window', read('data.js'))(box);
check('data.js is the same as data.json', JSON.stringify(box.BIG_DATA) === JSON.stringify(data));
Object.keys(people).forEach(p => {
  check(p + ' has a tab', html.includes("id: '" + p + "'"));
  const e = data[p] || {}, list = e.list || [];
  check(p + ' list is in order and complete', list.length <= 100 && list.every((a, i) => Number.isInteger(a.count) && a.count > 0 && a.name && (!i || list[i - 1].count >= a.count)));
  check(p + ' compares more than 100 accounts', people[p].length > 105);
  check(p + ' has a date when it has a list', !list.length === !e.updated);
  check(p + ' only shows accounts we checked', list.every(a => people[p].some(b => b.id === a.id)));
});
const more = {}; new Function('window', read('about.js'))(more); const about = more.BIG_ABOUT;
const web = u => /^https:\/\/([\w-]+\.)+[a-z]+\//.test(u);
Object.keys(people).forEach(p => {
  const known = about.accounts[p] || {};
  check(p + ' descriptions belong to accounts we know', Object.keys(known).every(i => people[p].some(a => a.id === i)));
  check(p + ' descriptions all exist', Object.values(known).every(t => t === null || about.pages[t]));
  check(p + ' pictures have a safe address', (data[p].list || []).every(a => a.pic === undefined || web(a.pic)));
});
Object.values(about.pages).forEach(a => check('description of ' + a.title, a.text.length >= 30 && a.text.length < 490 && web(a.link) && !/<\w/.test(a.text) && (!a.img || web(a.img) && web(a.file) && a.by && a.license)));
const services = ['Netflix', 'Prime Video', 'Disney+', 'Apple TV'], goodShow = s => s.title && typeof s.title === 'string' && services.includes(s.on) && (s.link === undefined || web(s.link));
Object.values(about.pages).forEach(a => check('also on of ' + a.title, (a.item === undefined || /^Q\d+$/.test(a.item)) && (a.shows || []).every(goodShow)
  && Object.entries(a.also || {}).every(([p, ids]) => people[p] && ids.length && ids.length <= 2 && ids.every(i => typeof i === 'string' && i))));
Object.keys(people).forEach(p => {
  check(p + ' shows by hand are complete', people[p].every(a => (a.shows || []).every(s => goodShow(s) && s.link)));
  check(p + ' shows without a page belong to accounts we know', Object.entries((about.shows || {})[p] || {}).every(([i, l]) => people[p].some(a => a.id === i) && l.every(goodShow)));
});
{
  const P = [{ id: 'youtube', name: 'YouTube', unit: 'subscribers', url: 'https://y/' }, { id: 'tiktok', name: 'TikTok', unit: 'followers', url: 'https://t/@' }, { id: 'x', name: 'X', unit: 'followers', url: 'https://x/' }];
  const lists = { youtube: [{ id: 'UCa', name: 'Ann', count: 9e6 }, { id: 'UCb', name: 'Ann Plays', count: 5e6 }, { id: 'UCc', name: 'Ann', count: 4e6 }], tiktok: [{ id: 'bob', name: 'Bob', count: 3 }, { id: 'Ann', name: 'Ann', count: 2 }], x: [] };
  const all = { accounts: { youtube: { UCa: 'Ann A', UCb: 'Ann A', UCc: null }, tiktok: { bob: 'Bob', Ann: 'Ann A' } }, shows: { youtube: { UCc: [{ title: 'Alone', on: 'Netflix', link: 'javascript:x' }] } },
    pages: { 'Ann A': { item: 'Q1', also: { youtube: ['UCa', 'UCz'], tiktok: ['ann'], x: ['AnnX'] }, shows: [{ title: 'Ann Show', on: 'Netflix', link: 'https://n/1' }], moreShows: 2 }, Bob: {} } };
  const alsoOn = new Function('P', 'entry', 'short', html.match(/  function alsoOn\([\s\S]*?\n  }\n/)[0] + 'return alsoOn;')(P, q => ({ list: lists[q.id] }), n => String(n));
  const lines = (p, a) => alsoOn(all, P.find(q => q.id === p), a).map(x => [x.where, x.text, x.url].join('|'));
  check('also on: other lists, other accounts and shows', JSON.stringify(lines('youtube', lists.youtube[0])) === JSON.stringify(['YouTube|Ann Plays, number 2, 5000000 subscribers|https://y/UCb',
    'TikTok|number 2, 2 followers|https://t/@Ann', 'X|@AnnX|https://x/AnnX', 'Netflix|Ann Show|https://n/1', '|and 2 more shows|']));
  check('also on: Wikidata fills in where we have nobody', lines('tiktok', lists.tiktok[1]).join() === 'YouTube|number 1, 9000000 subscribers|https://y/UCa,YouTube|Ann Plays, number 2, 5000000 subscribers|https://y/UCb,X|@AnnX|https://x/AnnX,Netflix|Ann Show|https://n/1,|and 2 more shows|');
  check('also on: nothing without a checked page, even with the same name', lines('tiktok', lists.tiktok[0]).length === 0 && JSON.stringify(lines('youtube', lists.youtube[2])) === '["Netflix|Alone|"]');
}
{
  const rules = JSON.parse(read('tags.json')), names = Object.values(rules.pages).flat().concat(Object.keys(rules.music), Object.keys(rules.other)), all = [...new Set(names)];
  check('no tag is written in two ways', new Set(all.map(t => t.toLowerCase())).size === all.length);
  check('tags use real Wikidata codes', Object.values({ ...rules.music, ...rules.other }).every(c => c.length && c.every(q => /^Q\d+$/.test(q))));
  Object.entries(rules.pages).forEach(([t, l]) => check('tags by hand of ' + t, Array.isArray(l) && l.length <= 4 && new Set(l).size === l.length && l.every(x => typeof x === 'string' && x)));
  Object.values(about.pages).forEach(a => check('tags of ' + a.title, a.tags === undefined || a.tags.length > 0 && a.tags.length <= 4 && a.tags.every(t => all.includes(t))));
  check('the tags are there', Object.values(about.pages).filter(a => a.tags).length > 300);
  const P = [{ id: 'youtube' }, { id: 'x' }], ann = { tags: ['Pop', 'Dance'] }, bob = { tags: ['Pop'] }, cat = { tags: ['Films'] }, dan = { tags: ['Pop'] };
  const lists = { youtube: [{ id: 'c', count: 9 }, { id: 'a', count: 8 }, { id: 'none', count: 7 }, { id: 'd', count: 6 }], x: [{ id: 'b', count: 5 }, { id: 'd2', count: 4 }, { id: 'a2', count: 3 }] };
  const facts = { accounts: { youtube: { a: 'Ann', c: 'Cat', d: 'Dan', none: null }, x: { b: 'Bob', a2: 'Ann', d2: 'Dan' } }, pages: { Ann: ann, Bob: bob, Cat: cat, Dan: dan } };
  const withTag = new Function('P', 'entry', html.match(/  function pageOf\(.*\n/)[0] + html.match(/  function withTag\([\s\S]*?\n  }\n/)[0] + 'return withTag;')(P, q => ({ list: lists[q.id] }));
  const got = (t, not) => withTag(facts, t, not).map(o => o.map(x => x.a.id + x.rank).join('+')).join();
  check('a tag shows everybody else once, the highest place first', got('Pop', ann) === 'b1,d22+d4' && got('Pop') === 'b1,a2+a23,d22+d4');
  check('a tag that nobody else has', got('Dance', ann) === '' && got('Films', ann) === 'c1');
}
const topBox = {}; new Function('window', read('top.js'))(topBox); const top = topBox.BIG_TOP;
const topLink = /^https:\/\/(www\.youtube\.com\/watch\?v=[\w-]+|open\.spotify\.com\/track\/\w+|www\.tiktok\.com\/@[\w.]+\/video\/\d+|x\.com\/\w+\/status\/\d+|www\.twitch\.tv\/videos\/\d+)$/, tried = top.tried || {};
check('top.js only has platforms we know', Object.keys(top).every(p => p === 'tried' || ['youtube', 'spotify', 'tiktok', 'x', 'twitch'].includes(p)) && Object.entries(tried).every(([p, t]) => people[p] && Date.parse(t)));
check('the page and the tests use the same links', html.includes(String(topLink)));
Object.keys(top).filter(p => p !== 'tried').forEach(p => Object.entries(top[p]).forEach(([id, t]) => check('most viewed of ' + id, people[p].some(a => a.id === id) && t.title && Number.isInteger(t.count) && t.count > 0
  && topLink.test(t.url) && (t.pic === undefined || web(t.pic)) && Date.parse(t.at) && Date.now() - Date.parse(t.at) < 30 * 864e5)));
{
  const best = new Function('BEST', 'short', 'day', html.match(/  function mostViewed\([\s\S]*?\n  }\n/)[0] + 'return mostViewed;')({ youtube: ['Most viewed video', 'views', 'YouTube'], spotify: ['Most played song', 'plays', 'Spotify'], tiktok: ['Most viewed video', 'views', 'TikTok'],
    x: ['Most viewed post', 'views', 'X'], twitch: ['Most viewed video', 'views', 'Twitch'] }, n => n + '!', t => 'DAY');
  const good = { title: 'A video', count: 1200, url: 'https://www.youtube.com/watch?v=abc-_1', pic: 'https://i.ytimg.com/x.jpg', at: '2026-12-29T05:17+00:00' };
  const one = (t, p) => best({ [p || 'youtube']: { a: t } }, { id: p || 'youtube' }, { id: 'a' });
  check('most viewed: what is shown', JSON.stringify(one(good)) === JSON.stringify({ head: 'Most viewed video', title: 'A video', views: '1200! views', exact: '1,200 views', url: good.url, pic: good.pic, from: 'Most viewed video: YouTube, on DAY.' }));
  check('most played song', one({ ...good, url: 'https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC' }, 'spotify').views === '1200! plays');
  check('most viewed: nothing strange gets on the page', [{ ...good, url: 'javascript:alert(1)' }, { ...good, url: 'https://evil.example/watch?v=abc' }, { ...good, count: '1200' }, { ...good, count: 0 }, { ...good, title: '' }, undefined].every(t => one(t) === null)
    && one(good, 'facebook') === null && one({ ...good, url: 'https://www.tiktok.com/@a.b_c/video/7012' }, 'tiktok').head === 'Most viewed video' && one({ ...good, url: 'https://x.com/a_b/status/9' }, 'x').head === 'Most viewed post' && one({ ...good, pic: 'http://x/y.jpg' }).pic === '' && best({}, { id: 'youtube' }, { id: 'a' }) === null);
}
const firstBox = {}; new Function('window', read('first.js'))(firstBox); const first = firstBox.BIG_FIRST, dateLike = /^\d{4}(-\d\d){0,2}$/;
['youtube', 'spotify'].forEach(p => Object.entries(first[p]).forEach(([id, t]) => check('first of ' + id, people[p].some(a => a.id === id) && (p === 'spotify' || Date.parse(t.at))
  && (t.title === undefined || t.title && dateLike.test(t.date) && (t.pic === undefined || web(t.pic)) && (p === 'youtube' ? topLink.test(t.url) : /^https:\/\/en\.wikipedia\.org\/wiki\/\S+$/.test(t.link) && t.kind)))));
Object.entries(first.since).forEach(([p, l]) => check(p + ' start dates', Object.entries(l).every(([id, d]) => people[p].some(a => a.id === id) && /^20\d\d-\d\d-\d\d$/.test(d))));
Object.keys(people).forEach(p => check(p + ' start days in the list', data[p].list.every(a => a.since === undefined || /^20\d\d-\d\d-\d\d$/.test(a.since))));
{
  const f = new Function(html.match(/  function when\([\s\S]*?\n  }\n/)[0] + html.match(/  function firstOne\([\s\S]*?\n  }\n/)[0] + 'return { when, firstOne };')();
  check('dates in words', f.when('2009') === '2009' && f.when('2009-07') === 'July 2009' && f.when('2009-07-07') === '7 July 2009' && f.when('') === '' && f.when('July') === '');
  const song = { title: 'One', date: '2009', kind: 'Single', link: 'https://en.wikipedia.org/wiki/One', pic: 'https://coverartarchive.org/x' }, clip = { title: 'Hi', date: '2012-02-20', url: 'https://www.youtube.com/watch?v=a-_1' };
  const one = (t, p) => f.firstOne({ [p]: { a: t } }, { id: p }, { id: 'a', name: 'Ann & Bo' });
  check('first song', one(song, 'spotify').head === 'First single' && one(song, 'spotify').line === 'Single, 2009' && one(song, 'spotify').url === 'https://open.spotify.com/search/Ann%20%26%20Bo%20One' && one({ ...song, kind: 'EP' }, 'spotify').head === 'First release');
  check('first video', one(clip, 'youtube').head === 'First video' && one(clip, 'youtube').line === '20 February 2012' && one(clip, 'youtube').pic === '');
  check('first: nothing strange gets on the page', [one({ ...clip, url: 'javascript:x' }, 'youtube'), one({ ...song, link: 'javascript:x' }, 'spotify'), one({ at: 'x' }, 'youtube'), one({ ...clip, date: 'soon' }, 'youtube'), one(clip, 'x'), f.firstOne({}, { id: 'youtube' }, { id: 'a' })].every(x => x === null));
}
people.spotify.forEach(a => { if (a.first) check('first single by hand of ' + a.name, a.first.title && dateLike.test(a.first.date) && ['Single', 'EP', 'Album', 'Mixtape'].includes(a.first.kind) && a.first.wiki && (!a.first.cover || /^[0-9a-f-]{36}$/.test(a.first.cover))); });
Object.entries(first.people).forEach(([t, l]) => check('how it started: ' + t, Object.entries(l).every(([k, d]) => ['active', 'founded', 'youtube', 'x', 'twitch', 'tiktok'].includes(k) && dateLike.test(d))));
check('nearly everybody with a page has something', Object.values(about.accounts).flatMap(Object.values).filter(Boolean).filter(t => !first.people[t]).length < 60);
{
  const P = [{ id: 'youtube', name: 'YouTube' }, { id: 'spotify', name: 'Spotify' }, { id: 'instagram', name: 'Instagram' }, { id: 'x', name: 'X' }], lists = { youtube: [], spotify: [{ id: 's', name: 'Ann' }], instagram: [{ id: 'i', name: 'Ann' }, { id: 'j', name: 'Ann' }], x: [{ id: 'z', name: 'Ann', since: '2009-06-02' }] };
  const beginning = new Function('P', 'entry', ['when', 'firstOne', 'beginning'].map(f => html.match(new RegExp('  function ' + f + '\\([\\s\\S]*?\\n  }\\n'))[0]).join('') + 'return beginning;')(P, q => ({ list: lists[q.id] }));
  const all = { accounts: { spotify: { s: 'Ann' }, instagram: { i: 'Ann', j: null }, x: { z: 'Ann' } }, pages: { Ann: { also: { youtube: ['UCa'] } } } };
  const f = { people: { Ann: { active: '2007', x: '2001-01-01', youtube: '2008-02-03' } }, since: {}, spotify: { s: { title: 'One', date: '2010', kind: 'Single', link: 'https://en.wikipedia.org/wiki/One' } }, youtube: { UCa: { title: 'Hi', date: '2008-05-05', url: 'https://www.youtube.com/watch?v=a' } } };
  const got = beginning(all, f, P[2], lists.instagram[0]);
  check('how it started: everything of one person, on every platform, oldest first', JSON.stringify(got.lines) === '[["2007","Career started"],["3 February 2008","Joined YouTube"],["2 June 2009","Joined X"]]' && got.cards.map(c => c.title).join() === 'Hi,One');
  const none = beginning(all, f, P[2], lists.instagram[1]);
  check('how it started: never by name, and fine without files', none.lines.length === 0 && none.cards.length === 0 && beginning(null, {}, P[3], lists.x[0]).lines.length === 1);
}
const old = {}; new Function('window', read('history.js'))(old); const past = old.BIG_HISTORY;
Object.keys(past).forEach(p => {
  const all = Object.entries(past[p]);
  check(p + ' history belongs to accounts we know', people[p] && all.every(([id]) => people[p].some(a => a.id === id)));
  check(p + ' history is in order, with real numbers', all.every(([, l]) => l.length && l.every((r, i) => Date.parse(r[0]) > (i ? Date.parse(l[i - 1][0]) : 0) && r.slice(1).every(n => Number.isInteger(n) && n > 0))));
  if (p === 'youtube') check('YouTube history is shorter than 30 days', all.every(([, l]) => Date.parse(l[l.length - 1][0]) - Date.parse(l[0][0]) < 10 * 864e5));
});
const take = f => html.match(new RegExp('  function ' + f + '\\([\\s\\S]*?\\n  }\\n'))[0], DAY = 864e5;
const calc = new Function('var DAY = 86400000, YOUTUBE_CHANGES = true, past = null;' + html.match(/  function days\(.*\n/)[0] + ['lastWeek', 'viewsPerDay', 'week', 'names'].map(take).join('') + 'return { lastWeek, viewsPerDay, names, week: function (p, a, all) { past = all; return week(p, a); } };')();
const now = Date.now(), ago = d => new Date(now - d * DAY).toISOString();
const span = l => { const w = calc.lastWeek(l.map(d => [ago(d), 1]), now); return w && w.length; };
check('no week without a week of numbers', span([]) === null && span([0]) === null && span([5, 4, 3, 2, 1, 0]) === null && span([10, 0]) === null);
check('a week is seven days, not eight', span([8, 7, 6, 5, 4, 3, 2, 1, 0]) === 8 && span([7.6, 7, 6, 5, 4, 3, 2, 1, 0]) === 8);
check('a week with a late robot', span([7.8, 0]) === 2 && span([6.6, 5, 0]) === 3);
check('old numbers are not the last week', span([16, 9]) === null);
const tell = (id, l) => calc.week({ id }, { id: 'a' }, { [id]: { a: l } });
check('gained and lost', tell('x', [[ago(7), 100], [ago(0), 90]]).by === -10 && tell('x', [[ago(7), 100], [ago(0), 130]]).by === 30);
check('no button when nothing changed or nobody is there', tell('x', [[ago(7), 100], [ago(0), 100]]) === null && tell('x', []) === null);
check('views in a week', tell('youtube', [[ago(7), 5, 1000], [ago(0), 5, 1700]]).views === 700 && tell('youtube', [[ago(7), 5], [ago(0), 6, 1700]]) === null);
check('views per day', JSON.stringify(calc.viewsPerDay([[ago(7), 1, 1000], [ago(6), 1, 1500], [ago(4), 1, 2500], [ago(3), 1, 2400], [ago(2.5), 1, 2500]]).map(v => [v.n, v.days])) === '[[500,1],[500,2],[200,1]]');
check('numbers at the dots', calc.names([133372134, 133638878]).join() === '133.3M,133.6M' && calc.names([161e6, 162e6]).join() === '161M,162M' && calc.names([5, 5]).join() === '5,5');
{
  const P = [{ id: 'youtube' }, { id: 'x', unit: 'followers', name: 'X' }], lists = { youtube: [{ id: 'a', count: 5 }], x: [{ id: 'b', count: 300 }, { id: 'a', count: 200 }, { id: 'c', count: 90 }, { id: 'new', count: 80 }] }, from = ago(7), to = ago(0);
  const old = { youtube: { a: [[from, 4, 1000], [to, 5, 2000]] }, x: { a: [[from, 210], [to, 200]], b: [[from, 100], [to, 300]], c: [[from, 90], [to, 90]], new: [[to, 80]], left: [[from, 150], [to, 10]] } };
  const make = new Function('P', 'entry', 'past', 'short', 'var DAY = 86400000, YOUTUBE_CHANGES = true;' + html.match(/  function days\(.*\n/)[0] + ['lastWeek', 'week', 'climbers', 'climbText'].map(take).join('') + 'return { climbers, climbText };');
  const c = make(P, q => ({ list: lists[q.id] }), old, String), x = c.climbers(P[1]);
  check('climbers: the biggest gain first, with the places', JSON.stringify(x.map(y => [y.a.id, y.by, y.places, y.rank])) === '[["b",200,2,1],["a",-10,-1,2]]');
  check('climbers: the words', c.climbText(x[0]) === 'Gained 200 followers, up 2 places to number 1' && c.climbText(x[1]) === 'Lost 10 followers, down 1 place to number 2' && c.climbText({ ...x[0], places: 0 }) === 'Gained 200 followers, still number 1');
  check('climbers: never YouTube, and nothing without older numbers', c.climbers(P[0]).length === 0 && make(P, q => ({ list: lists[q.id] }), null, String).climbers(P[1]).length === 0 && make(P, q => ({ list: lists[q.id] }), { x: { a: [[to, 200]] } }, String).climbers(P[1]).length === 0);
  const facts = { accounts: { youtube: { a: 'Ann' }, x: { a: 'Ann', b: 'Bob', c: 'Cat', new: null } }, pages: { Ann: { tags: ['Pop', 'Dance'] }, Bob: { tags: ['Pop'] }, Cat: {} } };
  const count = new Function('P', 'entry', html.match(/  function pageOf\(.*\n/)[0] + take('countTags') + 'return countTags;')(P, q => ({ list: lists[q.id] }));
  check('all tags with how many people, each person once', JSON.stringify(count(facts)) === '[["Pop",2],["Dance",1]]');
  let saved = '[{"p":"x","id":"a","name":"Ann"},{"p":"gone","id":"b","name":"B"},null,7]', broken = false;
  const store = { getItem: () => { if (broken) throw new Error(); return saved; }, setItem: (k, v) => { if (broken) throw new Error(); saved = v; } };
  const fav = () => new Function('P', 'localStorage', 'var favs = null;' + take('getFavs') + html.match(/  function isFav\(.*\n/)[0] + take('setFav') + 'return { getFavs, isFav, setFav };')(P, store);
  let f = fav(); check('favourites: strange saved things are skipped', f.getFavs().length === 1 && f.isFav(P[1], 'a') && !f.isFav(P[0], 'a'));
  f.setFav(P[1], 'b', 'Bob', true); f.setFav(P[1], 'b', 'Bob', true); f.setFav(P[1], 'a', 'Ann', false);
  check('favourites: add and remove, and still there next time', saved === '[{"p":"x","id":"b","name":"Bob"}]' && fav().isFav(P[1], 'b'));
  saved = 'not json'; check('favourites: broken data does not stop BIG', fav().getFavs().length === 0);
  broken = true; f = fav(); f.setFav(P[1], 'a', 'Ann', true); check('favourites: without storage they work until BIG closes', f.isFav(P[1], 'a'));
}
const spoken = new Function(html.match(/function spokenNumber[\s\S]*?\n  }\n/)[0] + 'return spokenNumber;')();
const small = 'one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split(' ');
const big = 'twenty thirty forty fifty sixty seventy eighty ninety'.split(' ');
for (let n = 1; n <= 100; n++) {
  const word = n === 100 ? 'one hundred' : n < 20 ? small[n - 1] : big[Math.floor(n / 10) - 2] + (n % 10 ? '-' + small[n % 10 - 1] : '');
  check('hears ' + n, [String(n), n + '.', 'Number ' + n, word, word.replace('-', ' '), 'number ' + word + ' please'].every(s => spoken(s) === n));
}
[['for', 4], ['Too', 2], ['won', 1], ['ate', 8], ['a hundred', 100], ['20 1', 21], ['four two', 42], ['two hundred', 200], ['1,000', 1000], ['one hundred and five', 105], ['zero', 0],
  ['', null], ['hello', null], ['Mr Beast', null], ['4.5', null], ['fifty sixty', null], ['one two three', null], ['constructor', null]].forEach(t => check('hears "' + t[0] + '" as ' + t[1], spoken(t[0]) === t[1]));
const voice = read('voice-test/index.html');
try { new Function(voice.match(/<script>([\s\S]*)<\/script>/)[1]); check('the voice test code can be read', true); } catch (e) { check('the voice test code can be read: ' + e.message, false); }
check('voice test never uses innerHTML', !/innerHTML/.test(voice));
check('the browser listener stays out', !/SpeechRecognition/.test(html));
const manifest = JSON.parse(read('manifest.webmanifest'));
manifest.icons.concat({ src: 'icons/apple-touch-icon.png', sizes: '180x180' }).forEach(i => {
  const png = fs.readFileSync(path.join(root, i.src)); check(i.src + ' is ' + i.sizes, png.readUInt32BE(16) + 'x' + png.readUInt32BE(20) === i.sizes);
});
const files = ['index.html', 'voice-test/index.html', 'update.py', 'about.py', 'first.py', 'accounts.json', 'tags.json', 'data.json', 'history.js', 'top.js', '.github/workflows/daily.yml', 'CLAUDE.md', 'TODO.md', 'SOURCES.md', 'manifest.webmanifest'];
files.forEach(f => { const t = read(f); check('no key in ' + f, !/AIza[\w-]{20}|sk_live_\w/.test(t)); if (!/^(data.json|history.js|top.js)$/.test(f)) check('no emojis in ' + f, !/\p{Extended_Pictographic}/u.test(t)); });
check('the list itself cannot get the white outline', !/<main[^>]*tabindex/.test(html));
check('page never uses innerHTML', !/innerHTML/.test(html));

const tries = [process.env.PYTHON, 'python3', 'python', 'py'].filter(Boolean);
const python = tries.find(p => { const r = spawnSync(p, ['-c', 'print(42)'], { encoding: 'utf8' }); return r.status === 0 && /42/.test(r.stdout); });
if (python) ['update', 'about', 'first'].forEach(t => { const r = spawnSync(python, [path.join(__dirname, 'test_' + t + '.py')], { encoding: 'utf8' }); check(t + '.py tests\n' + r.stderr, r.status === 0); });
else console.log('Note: Python is not installed here, so the Python tests only run on GitHub.');
console.log(passed + ' checks passed, ' + failed + ' failed');
console.log(failed ? 'NOT OK' : 'ALL OK');
process.exit(failed ? 1 : 0);
