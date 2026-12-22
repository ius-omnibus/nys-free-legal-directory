/* The Where Do I Start? search: which cards fit the words typed. It runs in the reader's own browser, on data
   the page already holds; nothing typed is sent, kept or put in the address.

   The order: a danger card written for the reader's own situation, then the danger card alone, then any other
   match. The rules:
   - Words are put in small letters, apostrophes dropped, accents folded, and endings trimmed (hurts = hurt).
   - One typo is forgiven in a word of six letters or more, unless it is an everyday word that only looks like
     one of the search's words (traffic is not trafficked).
   - A phrase of several words counts for more than one word.
   - A danger card comes first when the text has a danger word, or a phrase of that card. Everyday words
     (partner, son, kids) never bring one up on their own.
   - A danger word with no closer match brings up the general card, "Someone is hurt or in danger right now".
   - Words that only say who the reader is (lesbian, veteran) bring up no danger card on their own.
   - A word with an everyday meaning too (ice, Indian, vet) ranks its group's card below the general one.
   - With no match: the card for a problem that is hard to name.
   text/start/search/README.md explains the data. tools/check_start.js runs the tests. */
(function(root, make){
  if(typeof module === 'object' && module.exports) module.exports = make(); else root.START_RANK = make();
})(typeof self !== 'undefined' ? self : this, function(){
  var KEEP = {missing:'missing', missed:'missed', miss:'miss', rape:'rape', raped:'rape'}, SUFFIXES = ['ing', 'ed', 'es', 's'];
  var FOLD = {'á':'a', 'é':'e', 'í':'i', 'ó':'o', 'ú':'u', 'ñ':'n', 'ü':'u'};
  /* How much words shared with a card's phrases count, and how many of them make a danger card a match. */
  var SHARED = 2, DANGER_FIT = 2, DANGER_WORDS_BONUS = 1;

  function norm(text){
    return text.toLowerCase().replace(/[áéíóúñü]/g, function(c){ return FOLD[c]; })
      .replace(/['’‘]/g, '').replace(/[^a-z0-9\- ]+/g, ' ').replace(/\s+/g, ' ').trim();
  }
  function stem(w){
    if(KEEP[w]) return KEEP[w];
    for(var i = 0; i < SUFFIXES.length; i++){
      var s = SUFFIXES[i];
      if(w.length > s.length + 2 && w.slice(-s.length) === s){
        w = w.slice(0, -s.length);
        var a = w.charAt(w.length - 1);
        if(w.length > 3 && a === w.charAt(w.length - 2) && a !== 'l' && a !== 's') w = w.slice(0, -1);
        break;
      }
    }
    if(w.length >= 4 && w.charAt(w.length - 1) === 'e') w = w.slice(0, -1);
    return w;
  }
  function toks(text){ var n = norm(text); return n ? n.split(' ').map(function(w){ return [w, stem(w)]; }) : []; }
  /* One typo: a letter added, dropped, changed, or two swapped. */
  function close(a, b){
    if(Math.min(a.length, b.length) < 6 || Math.abs(a.length - b.length) > 1 || a.charAt(0) !== b.charAt(0)) return false;
    var i;
    if(a.length === b.length){
      var d = [];
      for(i = 0; i < a.length; i++) if(a.charAt(i) !== b.charAt(i)) d.push(i);
      return d.length === 1 || (d.length === 2 && d[1] === d[0] + 1 && a.charAt(d[0]) === b.charAt(d[1]) && a.charAt(d[1]) === b.charAt(d[0]));
    }
    if(a.length > b.length){ var t = a; a = b; b = t; }
    for(i = 0; i < a.length && a.charAt(i) === b.charAt(i); i++);
    return a.slice(i) === b.slice(i + 1);
  }
  function set(list){ var o = Object.create(null); list.forEach(function(x){ o[x] = 1; }); return o; }
  function agePoint(n){
    if(n < 13) return 'u13';
    var rows = [[15, '13-15'], [17, '16-17'], [20, '18-20'], [24, '21-24'], [59, '25-59'], [64, '60-64']];
    for(var i = 0; i < rows.length; i++) if(n <= rows[i][0]) return rows[i][1];
    return '65+';
  }
  var AGE = /\b(?:im|i am|aged?|my|is|turned|tengo)\s+(\d{1,3})\b|\b(\d{1,3})\s*(?:years?|yrs?|yo|anos)\b|\b(\d{1,3})-year-old\b/g;
  var SELF = ['i am', 'im', 'i am a', 'im a', 'as a', 'as an', 'because im', 'for being', 'shes', 'hes', 'she is', 'he is', 'were', 'we are'];

  /* data: {words, phrases: [[phrase, card]], danger: [card], needs: [{card, on, lenses: {lens: [points]}, word: [words]}]} */
  return function(data){
    var W = data.words, tags = W.tags, sids = Object.keys(tags);
    var danger = set(data.danger), stop = set(W.stop), never = set(W.never_typos), everyday = set(W.everyday_tags);
    var weak = set(W.weak_lens), alwaysWeak = set(W.always_weak), cache = Object.create(null);
    var kept = set(['no', 'not', 'dont', 'cant', 'wont']);
    var everydayStems = Object.create(null);
    W.everyday_tags.forEach(function(t){ norm(t).split(' ').forEach(function(w){ everydayStems[stem(w)] = 1; }); });
    function parts(phrase){ return cache[phrase] || (cache[phrase] = toks(phrase)); }
    function same(t, p, typos){
      if(t[1] === p[1] || t[0] === p[0]) return true;
      return typos && !never[t[0]] && (close(t[0], p[0]) || close(t[1], p[1]));
    }
    /* Where a phrase is in the words typed, or -1. */
    function find(ts, phrase, typos){
      var ps = parts(phrase), n = ps.length;
      for(var i = 0; i + n <= ts.length; i++){
        for(var k = 0; k < n && same(ts[i + k], ps[k], typos); k++);
        if(k === n) return i;
      }
      return -1;
    }
    /* The words that carry the meaning, and each pair of them, so that "ice fishing" is not "ice". */
    function content(text){
      var ws = [], out = Object.create(null);
      toks(text).forEach(function(t){ if(!stop[t[0]] || kept[t[0]]) ws.push(t[1]); });
      ws.forEach(function(w, i){
        if(w.length > 2 && !stop[w]) out[w] = 1;
        if(i) out[ws[i - 1] + '_' + w] = 1;
      });
      return out;
    }
    /* How much each word says about each card: common in that card's phrases, rare in the others'. */
    var weights = {};
    (function(){
      var docs = {}, df = Object.create(null), owner = {};
      data.needs.forEach(function(n){ if(!owner[n.card]) owner[n.card] = n.on; });
      function add(sid, text){ var d = docs[sid] = docs[sid] || Object.create(null); Object.keys(content(text)).forEach(function(w){ d[w] = (d[w] || 0) + 1; }); }
      sids.forEach(function(sid){ tags[sid].forEach(function(t){ add(sid, t); }); });
      data.phrases.forEach(function(r){ var sid = tags[r[1]] ? r[1] : owner[r[1]]; if(sid) add(sid, r[0]); });
      var ids = Object.keys(docs), n = ids.length;
      ids.forEach(function(sid){ Object.keys(docs[sid]).forEach(function(w){ df[w] = (df[w] || 0) + 1; }); });
      ids.forEach(function(sid){
        var total = 0, d = docs[sid], out = weights[sid] = Object.create(null);
        Object.keys(d).forEach(function(w){ total += d[w]; });
        Object.keys(d).forEach(function(w){ if(df[w] < n * 0.6) out[w] = d[w] / (total || 1) * Math.log((n + 1) / df[w]) * 10; });
      });
    })();
    var lensWords = W.lens.slice().sort(function(a, b){ return b[0].split(/\s+/).length - a[0].split(/\s+/).length; });

    /* What the words say about the person: {lens: {point: true when plainly said, false when it may mean something else}}. */
    function lenses(text){
      var ts = toks(text), found = {}, taken = {};
      lensWords.forEach(function(row){
        var phrase = row[0], lens = row[1], point = row[2], i = find(ts, phrase, phrase.length >= 7);
        if(i < 0) return;
        var used = taken[lens] = taken[lens] || {}, n = parts(phrase).length, k;
        for(k = i; k < i + n; k++) if(used[k]) return;
        for(k = i; k < i + n; k++) used[k] = 1;
        var before = ts.slice(Math.max(0, i - 3), i).map(function(t){ return t[0]; }).join(' ');
        var strong = !weak[phrase] || (!alwaysWeak[phrase] && SELF.some(function(c){ return before.slice(-c.length) === c; }));
        var d = found[lens] = found[lens] || {};
        d[point] = d[point] || strong;
      });
      var n = norm(text), m;
      AGE.lastIndex = 0;
      while((m = AGE.exec(n))){
        var age = +(m[1] || m[2] || m[3]);
        if(age > 0 && age < 110) (found.age = found.age || {})[agePoint(age)] = true;
      }
      return found;
    }
    /* The points chosen on the page ({lens: [points]}) count as plainly said. */
    function join(found, chosen){
      Object.keys(chosen || {}).forEach(function(lens){
        chosen[lens].forEach(function(point){ (found[lens] = found[lens] || {})[point] = true; });
      });
      return found;
    }
    /* Whether a group's card fits: null, or {n: how many lenses it joins, strong}. */
    function fits(need, ts, said){
      if(need.word && !need.word.some(function(w){ return ts && find(ts, w, false) >= 0; })) return null;
      var strong = true, n = 0, ok = Object.keys(need.lenses).every(function(lens){
        var got = {}, k;
        for(k in said[lens]) got[k] = said[lens][k];
        if(lens === 'nat' && said.natland && 'on' in said.natland && !('ns' in got)) got.ns = said.natland.on;
        var hit = Object.keys(got).filter(function(p){ return need.lenses[lens].indexOf(p) >= 0; });
        if(!hit.length) return false;
        n++; strong = strong && hit.some(function(p){ return got[p]; });
        return true;
      });
      return ok ? {n:n, strong:strong} : null;
    }

    /* The cards for the words typed, best first: {cards: [id], said: what the words say about the person}. */
    function rank(text, chosen, limit){
      var ts = toks(text), calm = norm(text);
      W.not_danger.forEach(function(p){ calm = calm.split(p).join(' '); });
      var cts = toks(calm), sign = W.danger.some(function(d){ return find(cts, d, d.length >= 6) >= 0; });
      var words = content(text), first = [], other = [];
      /* A phrase of an everyday card was typed: words merely shared with a danger card then don't bring it up. */
      var calmPhrase = sids.some(function(sid){ return !danger[sid] && tags[sid].some(function(t){ return t.split(/\s+/).length > 1 && find(ts, t, true) >= 0; }); });
      /* Only words for who the reader is ("lesbian", "a veteran") and no danger word: no danger card comes up on shared words. */
      var who = Object.create(null);
      lensWords.forEach(function(row){ var i = find(ts, row[0], false); if(i >= 0) parts(row[0]).forEach(function(x, k){ who[i + k] = 1; }); });
      var onlyWho = !sign && ts.length > 0 && ts.every(function(x, i){ return who[i] || stop[x[0]]; });
      sids.forEach(function(sid){
        var score = 0, real = false, tagged = false, w = weights[sid] || {}, shared = Object.keys(words).filter(function(x){ return w[x]; }), sum = 0;
        tags[sid].forEach(function(tag){
          if(find(ts, tag, true) < 0) return;
          var k = tag.split(/\s+/).length;
          score += k > 1 ? 3 + k : 1; real = real || !everyday[tag]; tagged = true;
        });
        if(onlyWho && danger[sid] && !tagged) return;
        shared.forEach(function(x){ sum += w[x]; });
        if(shared.length && !score) real = (sign || !danger[sid]) && (shared.length >= 2 || shared.some(function(x){ return !everydayStems[x]; }));
        score += SHARED * sum;
        if(!score) return;
        if(danger[sid] && (tagged ? (real || sign) : !calmPhrase && (real || (sign && sum > 0) || sum >= DANGER_FIT)))
          first.push({fit:tagged || sum >= DANGER_FIT, score:score, sid:sid});
        else other.push({score:score + (danger[sid] && sum && !tagged ? DANGER_WORDS_BONUS : 0), sid:sid});
      });
      if(sign && !first.some(function(c){ return c.fit; })) first.push({fit:true, score:1, sid:'g-hurt'});
      var fitting = first.filter(function(c){ return c.fit; }).length;
      first.forEach(function(c){ if(c.sid === 'g-hurt' && fitting > 1) c.score -= 0.5; });
      function order(a, b){ return (b.fit ? 1 : 0) - (a.fit ? 1 : 0) || b.score - a.score || (a.sid < b.sid ? 1 : a.sid > b.sid ? -1 : 0); }
      first.sort(order); other.sort(order);
      var at = {}, low = {};
      first.forEach(function(c){ at[c.sid] = c; });
      other.forEach(function(c){ if(danger[c.sid]) low[c.sid] = []; });
      var said = join(lenses(text), chosen), hits = [];
      data.needs.forEach(function(need){
        if(!at[need.on] && !low[need.on]) return;
        var f = fits(need, ts, said); if(!f) return;
        if(at[need.on]) hits.push({n:f.n, strong:f.strong, of:at[need.on], card:need.card}); else low[need.on].push({n:f.n, card:need.card});
      });
      hits.sort(function(a, b){ return (b.of.fit ? 1 : 0) - (a.of.fit ? 1 : 0) || b.n - a.n || b.of.score - a.of.score; });
      var seen = {}, out = [];
      function add(id){ if(!seen[id]){ seen[id] = 1; out.push(id); } }
      hits.forEach(function(h){ if(h.strong) add(h.card); });
      first.forEach(function(c){ add(c.sid); });
      hits.forEach(function(h){ if(!h.strong) add(h.card); });
      other.forEach(function(c){
        /* The closest card for a group, then the danger card itself, then any others for a group. */
        (low[c.sid] || []).sort(function(a, b){ return b.n - a.n; }).forEach(function(h, i){ add(h.card); if(!i) add(c.sid); });
        add(c.sid);
      });
      /* What the person said or chose about themselves never pushes the main danger card out of the cards shown. */
      var top = first.length ? out.indexOf(first[0].sid) : -1;
      if(top > 1) out.splice(1, 0, out.splice(top, 1)[0]);
      if(!out.length) out.push('g-unsure');
      return {cards:out.slice(0, limit || 6), said:said};
    }
    /* The cards for a situation picked from the list: those written for the points chosen, then its own. */
    function pick(sid, chosen){
      var said = join({}, chosen), hits = [];
      data.needs.forEach(function(need){ if(need.on === sid && !need.word){ var f = fits(need, null, said); if(f) hits.push({n:f.n, card:need.card}); } });
      hits.sort(function(a, b){ return b.n - a.n; });
      return hits.map(function(h){ return h.card; }).concat([sid]).filter(function(x, i, a){ return a.indexOf(x) === i; });
    }
    return {rank:rank, pick:pick, lenses:lenses};
  };
});
