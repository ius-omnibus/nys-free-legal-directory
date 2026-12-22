/* Checks the Where Do I Start? search. Usage: node tools/check_start.js [-v]
   1. text/start/search/tests.tsv: how often the first card is the right one, with the cards that must also show.
   2. text/start/search/phrases.tsv: a phrase about danger must bring up a danger card in the first three, always.
   3. Those phrases where a danger card comes first, with each place a slider can stand at, between two stops too: a main danger card stays in the first three, always.
   Exits 1 if a danger phrase misses, or if fewer tests pass than PASS (the count when the search was written). */
var fs = require('fs'), path = require('path'), run = require('child_process').execFileSync;
var here = path.join(__dirname, '..'), dir = path.join(here, 'text', 'start', 'search');
var data = JSON.parse(run('python3', [path.join(__dirname, 'start_cards.py')], {maxBuffer: 1 << 26}));
var S = require(path.join(here, 'assets', 'start-rank.js'))(data), PASS = 318, verbose = process.argv.indexOf('-v') > 0;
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
/* Where a danger card comes first, a choice about the person never pushes the main one out of the three shown. */
var points = {}, lost = 0, tried = 0, kinds = {};
function chosenOf(ps){ var c = {}; ps.forEach(function(p){ var at = p.indexOf('.'), l = p.slice(0, at); (c[l] = c[l] || []).push(p.slice(at + 1)); }); return c; }
data.needs.forEach(function(n){ Object.keys(n.lenses).forEach(function(l){ n.lenses[l].forEach(function(p){ (points[l + '.' + p] = points[l + '.' + p] || []).push(n.card + '>' + n.on); }); }); });
/* Choices whose points bring up the same cards rank the same, so one of them is tried. */
data.choices.forEach(function(c){
  var k = c[1].filter(function(p){ return points[p]; }).map(function(p){ return p.split('.')[0] + points[p].join(); }).sort().join('|');
  if(k) kinds[k] = c;
});
bank.forEach(function(r){
  if(!danger[r[1]] || !danger[S.rank(r[0]).cards[0]]) return;
  Object.keys(kinds).map(function(k){ return kinds[k]; }).forEach(function(c){
    var chosen = chosenOf(c[1]); tried++;
    if(!S.rank(r[0], chosen).cards.slice(0, 3).some(function(c){ return data.danger.indexOf(c) >= 0; })){ lost++; if(verbose) console.log('no main danger card: "' + r[0] + '" with ' + c[0]); }
  });
});
console.log(ok + ' of ' + tests.length + ' tests pass (at least ' + PASS + ' needed)');
console.log(first + ' of ' + bank.length + ' phrases bring up the right card first');
console.log(safe + ' of ' + all + ' danger phrases bring up a danger card in the first three (all needed)');
console.log((tried - lost) + ' of ' + tried + ' danger phrases with one choice about the person keep a main danger card in the first three (all needed)');
process.exit(ok < PASS || safe < all || lost ? 1 : 0);
