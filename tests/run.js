// Automatic tests. Run with: node tests/run.js   (must end with ALL OK)
'use strict';
const fs = require('fs'), path = require('path'), { spawnSync } = require('child_process');
const root = path.join(__dirname, '..'), read = f => fs.readFileSync(path.join(root, f), 'utf8');
let failed = 0, passed = 0;
function check(name, ok) { if (ok) passed++; else { failed++; console.log('FAILED: ' + name); } }

const html = read('index.html'), people = JSON.parse(read('accounts.json')), data = JSON.parse(read('data.json'));
try { new Function(html.match(/<script>([\s\S]*)<\/script>/)[1]); check('the page code can be read', true); } catch (e) { check('the page code can be read: ' + e.message, false); }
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
const old = {}; new Function('window', read('history.js'))(old); const past = old.BIG_HISTORY;
Object.keys(past).forEach(p => {
  const all = Object.entries(past[p]);
  check(p + ' history belongs to accounts we know', people[p] && all.every(([id]) => people[p].some(a => a.id === id)));
  check(p + ' history is in order, with real numbers', all.every(([, l]) => l.length && l.every((r, i) => Date.parse(r[0]) > (i ? Date.parse(l[i - 1][0]) : 0) && r.slice(1).every(n => Number.isInteger(n) && n > 0))));
  if (p === 'youtube') check('YouTube history is shorter than 30 days', all.every(([, l]) => Date.parse(l[l.length - 1][0]) - Date.parse(l[0][0]) < 10 * 864e5));
});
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
const files = ['index.html', 'voice-test/index.html', 'update.py', 'about.py', 'accounts.json', 'data.json', 'history.js', '.github/workflows/daily.yml', 'CLAUDE.md', 'TODO.md', 'SOURCES.md', 'manifest.webmanifest'];
files.forEach(f => { const t = read(f); check('no key in ' + f, !/AIza[\w-]{20}|sk_live_\w/.test(t)); if (!/^(data.json|history.js)$/.test(f)) check('no emojis in ' + f, !/\p{Extended_Pictographic}/u.test(t)); });
check('the list itself cannot get the white outline', !/<main[^>]*tabindex/.test(html));
check('page never uses innerHTML', !/innerHTML/.test(html));

const tries = [process.env.PYTHON, 'python3', 'python', 'py'].filter(Boolean);
const python = tries.find(p => { const r = spawnSync(p, ['-c', 'print(42)'], { encoding: 'utf8' }); return r.status === 0 && /42/.test(r.stdout); });
if (python) ['update', 'about'].forEach(t => { const r = spawnSync(python, [path.join(__dirname, 'test_' + t + '.py')], { encoding: 'utf8' }); check(t + '.py tests\n' + r.stderr, r.status === 0); });
else console.log('Note: Python is not installed here, so the Python tests only run on GitHub.');
console.log(passed + ' checks passed, ' + failed + ' failed');
console.log(failed ? 'NOT OK' : 'ALL OK');
process.exit(failed ? 1 : 0);
