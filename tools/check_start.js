/* Checks the Where Do I Start? search. Usage: node tools/check_start.js [-v]
   1. text/start/search/tests.tsv: how often the first card is the right one, with the cards that must also show.
   2. text/start/search/phrases.tsv: a phrase about danger must bring up a danger card in the first three, always.
   Exits 1 if a danger phrase misses, or if fewer tests pass than PASS (the count when the search was written). */
var fs = require('fs'), path = require('path'), run = require('child_process').execFileSync;
var here = path.join(__dirname, '..'), dir = path.join(here, 'text', 'start', 'search');
var data = JSON.parse(run('python3', [path.join(__dirname, 'start_cards.py')], {maxBuffer: 1 << 26}));
var S = require(path.join(here, 'assets', 'start-rank.js'))(data), PASS = 257, verbose = process.argv.indexOf('-v') > 0;
function rows(name){ return fs.readFileSync(path.join(dir, name), 'utf8').split('\n').slice(1).filter(Boolean).map(function(l){ return l.split('\t'); }); }
function list(s){ return (s || '').split(',').filter(Boolean); }
var danger = {}; data.danger.forEach(function(d){ danger[d] = 1; }); data.needs.forEach(function(n){ danger[n.card] = 1; });
var tests = rows('tests.tsv'), ok = 0;
tests.forEach(function(t){
  var got = S.rank(t[0]).cards, good = got[0] === t[1] && list(t[2]).every(function(c){ return got.indexOf(c) >= 0; });
  if(good) ok++; else if(verbose) console.log('test: "' + t[0] + '" wants ' + t[1] + ', gets ' + got.slice(0, 4).join(' '));
});
var bank = rows('phrases.tsv'), first = 0, all = 0, safe = 0;
bank.forEach(function(r){
  var got = S.rank(r[0]).cards;
  if(got[0] === r[1] || list(r[2]).indexOf(got[0]) >= 0) first++;
  if(!danger[r[1]]) return;
  all++;
  if(got.slice(0, 3).some(function(c){ return danger[c]; })) safe++; else console.log('no danger card: "' + r[0] + '" gets ' + got.slice(0, 3).join(' '));
});
console.log(ok + ' of ' + tests.length + ' tests pass (at least ' + PASS + ' needed)');
console.log(first + ' of ' + bank.length + ' phrases bring up the right card first');
console.log(safe + ' of ' + all + ' danger phrases bring up a danger card in the first three (all needed)');
process.exit(ok < PASS || safe < all ? 1 : 0);
