/* Finder: from a place and a few choices to pages of the directory. It points to pages and gives no advice. */
(function(){
  var root = document.documentElement.getAttribute('data-root') || '';
  var D = window.FINDER_DATA, box = document.getElementById('finder');
  if(!D || !box) return;
  var $ = function(id){ return document.getElementById(id); };
  var placeIn = $('place'), list = $('place-list'), chosen = $('place-chosen'), nationsEl = $('nations'), nationBox = $('nation-box');
  var topicsEl = $('topics'), wordIn = $('word'), probsEl = $('problems'), guidesEl = $('guide-picks'), kindsEl = $('kinds'), out = $('finder-results');
  var placeStatus = $('place-status'), resultStatus = $('finder-status'), timers = {};
  /* One short line for a screen reader, once the typing or ticking pauses. */
  function say(node, text, wait){ clearTimeout(timers[node.id]); timers[node.id] = setTimeout(function(){ node.textContent = text; }, wait || 0); }
  function count(n, one, many){ return n + ' ' + (n === 1 ? one : many); }
  var KIND_HEAD = {county:'Counties', city:'Cities', town:'Towns', village:'Villages', place:'Other places'};
  var KIND_WORD = {city:'city', town:'town', village:'village', place:'place'};
  var ORDER = ['county','city','town','village','place'], MAX = 40;
  /* noGuides: the guides left out of the booklet, by address. A guide is in unless its box is unchecked. */
  /* guides: whether the Basic Legal Concepts guides are among the kinds of help wanted. */
  /* nations: the Nations chosen, by their place in the list from Resources for Native Nations.
     all: For All Native Nations is chosen by itself; a Nation chosen brings that page with it either way. */
  var NATIONS = (nationsEl && D.nations && D.allNations) ? D.nations : [];
  var state = {places:[], nations:[], all:false, topics:[], word:'', probs:[], kinds:{}, guides:true, noGuides:{}};
  D.kinds.forEach(function(k){ state.kinds[k.digit] = true; });

  function el(tag, attrs, text){ var e = document.createElement(tag); for(var k in attrs) e.setAttribute(k, attrs[k]); if(text != null) e.textContent = text; return e; }
  function norm(s){ return s.toLowerCase().replace(/[‘’]/g, "'"); }
  function listOf(a){ return a.length < 2 ? a.join('') : a.slice(0, -1).join(', ') + ' and ' + a[a.length - 1]; }

  /* ---- 1. place ---- */
  function placeText(p){
    if(p.kind === 'county') return p.name === p.county ? p.name : p.name + ' (' + p.county.split(' (')[0] + ')';
    return p.name + ', ' + p.county;
  }
  function placeLine(p){
    if(p.kind === 'county') return p.county + '.';
    return p.name + ' is a ' + KIND_WORD[p.kind] + ' in ' + p.county + '.';
  }
  var active = -1, options = [];
  function renderPlaces(){
    var q = norm(placeIn.value.trim());
    list.innerHTML = ''; options = []; active = -1;
    placeIn.removeAttribute('aria-activedescendant');
    var groups = {};
    D.places.forEach(function(p, i){
      var n = norm(p.name), hit;
      if(state.places.some(function(x){ return same(x, p); })) return;
      if(!q) hit = p.kind === 'county' && p.name === p.county ? 1 : 0;
      else hit = n.indexOf(q) === 0 ? 2 : (n.indexOf(' ' + q) >= 0 || n.indexOf('(' + q) >= 0 ? 1 : 0);
      if(hit) (groups[p.kind] = groups[p.kind] || []).push([hit, i]);
    });
    var any = false;
    ORDER.forEach(function(kind){
      var g = groups[kind]; if(!g) return;
      any = true;
      g.sort(function(a, b){ return b[0] - a[0] || a[1] - b[1]; });
      var grp = el('div', {role:'group', 'aria-label':KIND_HEAD[kind]});
      grp.appendChild(el('div', {'class':'pick-head', 'aria-hidden':'true'}, KIND_HEAD[kind]));
      var cap = q ? MAX : g.length;
      g.slice(0, cap).forEach(function(h){
        var p = D.places[h[1]];
        var o = el('div', {role:'option', id:'place-opt-' + options.length, 'data-i':h[1], 'aria-selected':'false'}, placeText(p));
        options.push(o); grp.appendChild(o);
      });
      if(g.length > cap) grp.appendChild(el('div', {'class':'pick-more'}, (g.length - cap) + ' more; more letters shorten the list.'));
      list.appendChild(grp);
    });
    if(!any) list.appendChild(el('div', {'class':'pick-more'}, 'No county, city, town or village in the list starts with these letters.'));
    if(q) say(placeStatus, any ? count(options.length, 'place matches.', 'places match.') : 'No place matches.', 700);
  }
  function setActive(i){
    if(active >= 0 && options[active]) options[active].setAttribute('aria-selected', 'false');
    active = i;
    if(i >= 0 && options[i]){
      options[i].setAttribute('aria-selected', 'true');
      placeIn.setAttribute('aria-activedescendant', options[i].id);
      options[i].scrollIntoView({block:'nearest'});
    }
  }
  function same(a, b){ return a.name === b.name && a.kind === b.kind && a.county === b.county; }
  function renderChosen(){
    chosen.innerHTML = '';
    state.places.forEach(function(p, i){
      var li = el('li'); li.appendChild(el('span', {}, placeLine(p)));
      var rm = el('button', {type:'button', 'data-i':i, 'aria-label':'Remove ' + placeText(p)}, 'Remove');
      li.appendChild(rm); chosen.appendChild(li);
    });
  }
  function choosePlace(p, quiet){
    if(!state.places.some(function(x){ return same(x, p); })) state.places.push(p);
    placeIn.value = '';
    renderChosen();
    if(!quiet){ renderPlaces(); render(); say(placeStatus, 'Added ' + placeText(p) + '. ' + count(state.places.length, 'place chosen.', 'places chosen.')); }
  }
  chosen.addEventListener('click', function(e){
    var b = e.target.closest ? e.target.closest('button') : null; if(!b) return;
    var gone = state.places.splice(+b.getAttribute('data-i'), 1)[0];
    renderChosen(); renderPlaces(); render(); placeIn.focus();
    say(placeStatus, 'Removed ' + placeText(gone) + '. ' + count(state.places.length, 'place chosen.', 'places chosen.'));
  });
  placeIn.addEventListener('input', renderPlaces);
  placeIn.addEventListener('keydown', function(e){
    if(e.key === 'ArrowDown' || e.key === 'ArrowUp'){
      if(!options.length) return;
      e.preventDefault();
      var n = options.length, i = active + (e.key === 'ArrowDown' ? 1 : -1);
      setActive(i < 0 ? n - 1 : i >= n ? 0 : i);
    } else if(e.key === 'Enter'){
      e.preventDefault();
      var pick = active >= 0 ? options[active] : (placeIn.value.trim() && options.length ? options[0] : null);
      if(pick) choosePlace(D.places[+pick.getAttribute('data-i')]);
    } else if(e.key === 'Escape' && active >= 0){ e.preventDefault(); setActive(-1); } /* with nothing chosen in the list, Esc is Quick exit */
  });
  list.addEventListener('mousedown', function(e){ e.preventDefault(); });
  list.addEventListener('click', function(e){
    var o = e.target.closest ? e.target.closest('[role=option]') : null;
    if(o) choosePlace(D.places[+o.getAttribute('data-i')]);
  });

  /* ---- 1, also: a Nation, whose page in Resources for Native Nations joins the results ---- */
  var allBox = null;
  if(nationsEl && D.allNations){
    var labA = el('label', {'class':'check'}); allBox = el('input', {type:'checkbox', value:'all'});
    labA.appendChild(allBox); labA.appendChild(document.createTextNode(' ' + D.allNations.name));
    nationsEl.appendChild(labA);
  }
  /* With a Nation checked, the box for For All Native Nations shows checked and cannot be changed. */
  function syncAll(){
    if(!allBox) return;
    allBox.checked = state.all || state.nations.length > 0;
    allBox.disabled = state.nations.length > 0;
  }
  NATIONS.forEach(function(n, i){
    var lab = el('label', {'class':'check'}), cb = el('input', {type:'checkbox', value:String(i)});
    lab.appendChild(cb); lab.appendChild(document.createTextNode(' ' + n.name));
    nationsEl.appendChild(lab);
  });
  if(nationsEl) nationsEl.addEventListener('change', function(e){
    if(e.target === allBox){
      state.all = allBox.checked; render();
      say(placeStatus, (state.all ? 'Added ' : 'Removed ') + D.allNations.name + '.');
      return;
    }
    var i = +e.target.value, at = state.nations.indexOf(i);
    if(e.target.checked && at < 0) state.nations.push(i);
    if(!e.target.checked && at >= 0) state.nations.splice(at, 1);
    state.nations.sort(function(a, b){ return a - b; });
    syncAll(); render();
    say(placeStatus, (e.target.checked ? 'Added ' : 'Removed ') + NATIONS[i].name + '. ' + count(state.nations.length, 'Nation chosen.', 'Nations chosen.') + (state.nations.length ? ' ' + D.allNations.name + ' is included.' : ''));
  });

  /* ---- 3. problem ---- */
  D.topics.forEach(function(t, i){
    var b = el('button', {type:'button', 'aria-pressed':'false', 'data-t':i}, t.label);
    topicsEl.appendChild(b);
  });
  function wordHits(){
    var words = norm(state.word).split(/\s+/).filter(Boolean), hits = [];
    if(!words.length) return hits;
    D.problems.forEach(function(p, i){
      var text = norm(p.label + ' ' + p.guides.map(function(g){ return g.title; }).join(' '));
      if(words.every(function(w){ return text.indexOf(w) >= 0; })) hits.push(i);
    });
    return hits;
  }
  function renderProblems(){
    Array.prototype.forEach.call(topicsEl.children, function(b){
      b.setAttribute('aria-pressed', String(state.topics.indexOf(+b.getAttribute('data-t')) >= 0));
    });
    probsEl.innerHTML = '';
    var listed = {};
    function group(legend, ids, empty){
      var fs = el('fieldset'); fs.appendChild(el('legend', {}, legend));
      if(!ids.length && empty) fs.appendChild(el('p', {}, empty));
      ids.forEach(function(i){
        listed[i] = 1;
        var lab = el('label', {'class':'check'}), cb = el('input', {type:'checkbox', value:String(i)});
        cb.checked = state.probs.indexOf(i) >= 0;
        cb.indeterminate = cb.checked && partly(i);
        lab.appendChild(cb); lab.appendChild(document.createTextNode(' ' + D.problems[i].label));
        fs.appendChild(lab);
      });
      probsEl.appendChild(fs);
    }
    if(state.word.trim()) group('Problems with “' + state.word.trim() + '”', wordHits(), 'No problem in the list has these words.');
    state.topics.forEach(function(ti){ group('Problems under ' + D.topics[ti].label, D.topics[ti].problems); });
    var extra = state.probs.filter(function(i){ return !listed[i]; });
    if(extra.length) group('Also chosen', extra);
  }
  /* A problem whose guides are not all in the booklet shows a dash in its box, not a check. */
  function partly(i){ return state.guides && D.problems[i].guides.some(function(g){ return state.noGuides[g.href]; }); }
  function syncBoxes(){
    Array.prototype.forEach.call(probsEl.querySelectorAll('input'), function(cb){
      cb.checked = state.probs.indexOf(+cb.value) >= 0;
      cb.indeterminate = cb.checked && partly(+cb.value);
    });
  }
  function stem(href){ return href.replace(/^.*\//, '').replace(/\.html$/, ''); }
  /* A guide left out is remembered only while a checked problem still lists it. */
  function prune(){
    var live = {};
    state.probs.forEach(function(i){ D.problems[i].guides.forEach(function(g){ live[g.href] = 1; }); });
    Object.keys(state.noGuides).forEach(function(h){ if(!live[h]) delete state.noGuides[h]; });
  }
  /* The guides behind the problems checked, each with a box, so that a reader can leave some out. */
  function renderGuides(){
    guidesEl.innerHTML = '';
    var with_ = state.probs.filter(function(i){ return D.problems[i].guides.length; });
    if(!with_.length) return;
    var fs = el('fieldset'); fs.appendChild(el('legend', {}, 'Guides for the problems checked'));
    if(!state.guides){
      fs.appendChild(el('p', {}, 'The guides are left out: the box for Basic Legal Concepts guides in step 2 is unchecked.'));
      guidesEl.appendChild(fs); return;
    }
    fs.appendChild(el('p', {}, 'Each guide listed here goes into the booklet. Unchecking a guide leaves it out.'));
    with_.forEach(function(i, k){
      var p = D.problems[i], gid = 'guide-group-' + k;
      fs.appendChild(el('p', {'class':'also', id:gid}, p.label));
      var grp = el('div', {role:'group', 'aria-labelledby':gid});
      p.guides.forEach(function(g){
        var lab = el('label', {'class':'check'}), cb = el('input', {type:'checkbox', value:g.href});
        cb.checked = !state.noGuides[g.href];
        lab.appendChild(cb); lab.appendChild(document.createTextNode(' ' + g.title));
        grp.appendChild(lab);
      });
      fs.appendChild(grp);
    });
    guidesEl.appendChild(fs);
  }
  guidesEl.addEventListener('change', function(e){
    var h = e.target.value;
    if(e.target.checked) delete state.noGuides[h]; else state.noGuides[h] = true;
    /* A guide listed under two problems has two boxes; they move together. */
    Array.prototype.forEach.call(guidesEl.querySelectorAll('input'), function(cb){ if(cb.value === h) cb.checked = e.target.checked; });
    syncBoxes(); render();
  });
  topicsEl.addEventListener('click', function(e){
    var b = e.target.closest ? e.target.closest('button') : null; if(!b) return;
    var ti = +b.getAttribute('data-t'), at = state.topics.indexOf(ti);
    if(at >= 0) state.topics.splice(at, 1); else state.topics.push(ti);
    renderProblems(); render();
  });
  wordIn.addEventListener('input', function(){ state.word = wordIn.value; renderProblems(); render(); });
  probsEl.addEventListener('change', function(e){
    var i = +e.target.value, at = state.probs.indexOf(i);
    if(at >= 0 && partly(i)){
      /* A box with a dash: the first press puts all of the problem's guides back in. */
      D.problems[i].guides.forEach(function(g){ delete state.noGuides[g.href]; });
    } else {
      if(e.target.checked && at < 0) state.probs.push(i);
      if(!e.target.checked && at >= 0) state.probs.splice(at, 1);
    }
    prune(); syncBoxes(); renderGuides(); render();
  });

  /* ---- 2. kinds of help: the directory's four, and the guides ---- */
  D.kinds.forEach(function(k){
    var lab = el('label', {'class':'check'}), cb = el('input', {type:'checkbox', value:k.digit});
    cb.checked = true; lab.appendChild(cb);
    var codes = Object.keys(D.sections).filter(function(c){ return c.charAt(0) === k.digit; }).sort();
    lab.appendChild(document.createTextNode(' ' + k.label + ' (Sections ' + codes[0] + (codes.length === 2 ? ' and ' : ' to ') + codes[codes.length - 1] + ')'));
    kindsEl.appendChild(lab);
  });
  (function(){
    var lab = el('label', {'class':'check'}), cb = el('input', {type:'checkbox', value:'g'});
    cb.checked = true; lab.appendChild(cb); lab.appendChild(document.createTextNode(' Basic Legal Concepts guides'));
    kindsEl.appendChild(lab);
  })();
  kindsEl.addEventListener('change', function(e){
    if(e.target.value === 'g'){ state.guides = e.target.checked; syncBoxes(); renderGuides(); }
    else state.kinds[e.target.value] = e.target.checked;
    render();
  });

  /* ---- results ---- */
  function kept(codes){ return codes.filter(function(c){ return c === 'RNN' || state.kinds[c.charAt(0)]; }); }
  function query(){
    var q = new URLSearchParams();
    state.places.forEach(function(p){ q.append('place', p.name); q.append('pk', p.kind); q.append('pc', p.county); });
    if(state.probs.length) q.set('p', state.probs.join(','));
    if(state.topics.length) q.set('t', state.topics.join(','));
    var left = Object.keys(state.noGuides).map(stem);
    if(left.length) q.set('x', left.join(','));
    var off = D.kinds.filter(function(k){ return !state.kinds[k.digit]; });
    if(off.length) q.set('k', D.kinds.filter(function(k){ return state.kinds[k.digit]; }).map(function(k){ return k.digit; }).join(''));
    if(!state.guides) q.set('ng', '1');
    var ns = state.nations.map(function(i){ return stem(NATIONS[i].href); });
    if(state.all && allBox) ns.push(stem(D.allNations.href));
    if(ns.length) q.set('n', ns.join(','));
    return q;
  }
  function link(href, label){ return el('a', {href:root + href}, label); }
  var orderOpen = false;
  function render(){
    out.innerHTML = '';
    var counties = [];
    state.places.forEach(function(p){ if(counties.indexOf(p.county) < 0) counties.push(p.county); });
    var place = counties.length > 0;
    var probs = state.probs.map(function(i){ return D.problems[i]; });
    var q = query(), qs = q.toString();
    STATE.set(qs);
    var nats = state.nations.map(function(i){ return NATIONS[i]; });
    /* wholes: the pages from Resources for Native Nations in the result, each whole. */
    var wholes = (nats.length || (state.all && allBox)) ? nats.concat([D.allNations]) : [], nation = wholes.length > 0;
    if(!place && !nation && !probs.length){ out.appendChild(el('p', {}, 'No place or problem is chosen yet.')); say(resultStatus, '', 0); return; }
    out.appendChild(el('h2', {}, 'Pages for these choices'));
    if(place) out.appendChild(el('p', {}, state.places.map(placeLine).join(' ')));
    if(nation) out.appendChild(el('p', {}, 'From Resources for Native Nations: ' + listOf((nats.length ? nats : wholes).map(function(n){ return n.name; })) + '.'));
    var union = [], rnn = false, guides = [], seenG = {}, leftOut = 0, anyGuide = false;
    probs.forEach(function(p){
      kept(p.sections.concat.apply(p.sections, p.alt)).forEach(function(code){
        if(code === 'RNN') rnn = true; else if(union.indexOf(code) < 0) union.push(code);
      });
      p.guides.forEach(function(g){
        anyGuide = true;
        if(!state.guides || seenG[g.href]) return;
        seenG[g.href] = 1; if(state.noGuides[g.href]) leftOut++; else guides.push(g);
      });
    });
    /* A place with no problem: every section of the kinds of help checked in step 2. */
    if(!probs.length && place) union = kept(Object.keys(D.sections).sort());
    var pages = 0;
    function part(page, name, note){
      var have = union.filter(function(code){ return page.sections.indexOf(code) >= 0; });
      var li = el('li');
      if(!have.length){ li.appendChild(document.createTextNode(name + ': no entries in these sections.')); return li; }
      var u = new URLSearchParams(qs); u.set('s', union.join(','));
      pages++;
      li.appendChild(link(page.href + '#' + u.toString(), have.length === page.sections.length ? name + ': all sections' : name + ', cut down to ' + (have.length === 1 ? 'Section ' : 'Sections ') + listOf(have)));
      if(note) li.appendChild(document.createTextNode(' ' + note));
      return li;
    }
    out.appendChild(el('h3', {}, 'Booklet'));
    if(probs.length) out.appendChild(el('p', {}, probs.map(function(p){ return p.label; }).join(' · ')));
    var printable = el('ul', {'class':'booklet-one'}); out.appendChild(printable);
    var ol = el('ol', {'class':'booklet-parts'});
    /* A Nation's page and For All Native Nations come first, each whole. */
    wholes.forEach(function(n){ var ln = el('li'); ln.appendChild(link(n.href, n.name)); ol.appendChild(ln); pages++; });
    if(union.length){
      counties.forEach(function(name){ ol.appendChild(part(D.counties[name], name)); });
      ol.appendChild(part(D.statewide, 'Statewide'));
      ol.appendChild(part(D.national, 'National Services'));
    }
    if(rnn && !nation){ var lr = el('li'); lr.appendChild(link('native-nations/index.html', 'Resources for Native Nations')); ol.appendChild(lr); }
    if(guides.length){
      var lg = el('li', {}, 'Basic Legal Concepts guides:'), ug = el('ul');
      guides.forEach(function(g){ var li = el('li'); li.appendChild(link(g.href, g.title)); ug.appendChild(li); });
      lg.appendChild(ug); ol.appendChild(lg);
    }
    if(leftOut) ol.appendChild(el('li', {}, count(leftOut, 'guide is', 'guides are') + ' left out by the choices in step 3.'));
    if(anyGuide && !state.guides) ol.appendChild(el('li', {}, 'The guides are left out by the choice in step 2.'));
    out.appendChild(el('p', {'class':'booklet-head'}, 'Parts of the booklet, one at a time:'));
    out.appendChild(ol);
    if(pages || guides.length){
      var u1 = new URLSearchParams(qs); if(union.length) u1.set('s', union.join(','));
      var u2 = new URLSearchParams(u1.toString()); u2.set('g', '1');
      var l1 = el('li'), l2 = el('li');
      if(guides.length){ l1.appendChild(link('booklet.html#' + u2.toString(), pages ? 'Full printable booklet (with guides)' : 'Full printable booklet (guides only)')); printable.appendChild(l1); }
      if(pages){ l2.appendChild(link('booklet.html#' + u1.toString(), !guides.length ? 'Full printable booklet' : nation ? 'Full printable booklet (without guides)' : 'Full printable booklet (directory only)')); printable.appendChild(l2); }
    } else out.removeChild(printable);
    out.appendChild(STATE.copier(function(){ return query().toString(); }, 'these choices'));
    say(resultStatus, 'Results updated: ' + count(pages, 'booklet page', 'booklet pages') + ' and ' + count(guides.length, 'guide.', 'guides.'), 900);
    if(!place) out.appendChild(el('p', {}, nation ? 'With a county chosen as well, that county’s page joins the booklet.' : 'With a place chosen as well, the booklet starts with that county’s page.'));
    if(!probs.length) out.appendChild(el('p', {}, place ? 'With a problem chosen as well, the booklet is cut down to the sections for that problem and lists its guides.' : 'With a problem chosen as well, the booklet adds the Statewide and National sections for that problem and lists its guides.'));
    if(!union.length && !rnn && (place || probs.length)) out.appendChild(el('p', {}, 'No section is left with these kinds of help unchecked.'));

    function sectionItem(code){
      if(code === 'RNN'){ var r = el('li'); r.appendChild(link('native-nations/index.html', 'Resources for Native Nations')); return r; }
      var s = D.sections[code]; if(!s) return null;
      var li = el('li'), any = false, frag = '#s-' + code.replace('.', '-');
      li.appendChild(el('strong', {}, code + ' ' + s.label + ': '));
      function add(href, label){ if(any) li.appendChild(document.createTextNode(' · ')); li.appendChild(link(href, label)); any = true; }
      counties.forEach(function(name){ var c = D.counties[name]; if(c.sections.indexOf(code) >= 0) add(c.href + frag, name); });
      if(D.statewide.sections.indexOf(code) >= 0) add(D.statewide.href + frag, 'Statewide');
      if(D.national.sections.indexOf(code) >= 0) add(D.national.href + frag, 'National Services');
      if(!any) li.appendChild(document.createTextNode(place ? 'no entries on these pages' : 'no statewide or national entries'));
      return li;
    }
    function ordered(codes){ var o = el('ol'); kept(codes).forEach(function(code){ var li = sectionItem(code); if(li) o.appendChild(li); }); return o; }
    /* The order the book gives for each problem sits in a box that opens, so the results stay short. */
    var box = el('details', {'class':'order-box'}), any = false;
    if(orderOpen) box.setAttribute('open', '');
    box.appendChild(el('summary', {}, 'A possible approach: sections to try, in order'));
    box.appendChild(el('p', {}, 'The directory’s Sections by Problem table lists, for each problem, the sections to try, in order. These are the same pages as in the booklet above.'));
    probs.forEach(function(p){
      if(!kept(p.sections.concat.apply(p.sections, p.alt)).length) return;
      any = true;
      box.appendChild(el('h4', {}, p.label));
      if(kept(p.sections).length) box.appendChild(ordered(p.sections));
      p.alt.forEach(function(row){
        if(!kept(row).length) return;
        box.appendChild(el('p', {}, 'Another way in, also in order:'));
        box.appendChild(ordered(row));
      });
    });
    box.addEventListener('toggle', function(){ orderOpen = box.open; });
    if(any) out.appendChild(box);
    counties.forEach(function(name){ var pw = el('p'); pw.appendChild(link(D.counties[name].href, 'The whole ' + name + ' page')); out.appendChild(pw); });
  }

  /* ---- start, with any choices handed over by another page or a copied link ---- */
  (function(){
    var q = new URLSearchParams(STATE.get()), pks = q.getAll('pk'), pcs = q.getAll('pc');
    q.getAll('place').forEach(function(name, k){
      var n = norm(name), pk = pks[k], pc = pcs[k], hit = null;
      D.places.forEach(function(p){ if(!hit && norm(p.name) === n && (!pk || p.kind === pk) && (!pc || p.county === pc)) hit = p; });
      if(!hit) D.places.forEach(function(p){ if(!hit && (norm(p.name) === n || norm(p.name).indexOf(n + ' (') === 0 || norm(p.name + ' (' + p.county + ')') === n)) hit = p; });
      if(hit) choosePlace(hit, true); else placeIn.value = name;
    });
    (q.get('p') || q.get('issue') || '').split(',').forEach(function(x){
      if(/^\d+$/.test(x) && D.problems[+x] && state.probs.indexOf(+x) < 0) state.probs.push(+x);
    });
    (q.get('t') || '').split(',').forEach(function(x){
      if(/^\d+$/.test(x) && D.topics[+x] && state.topics.indexOf(+x) < 0) state.topics.push(+x);
    });
    var byStem = {};
    state.probs.forEach(function(i){ D.problems[i].guides.forEach(function(g){ byStem[stem(g.href)] = g.href; }); });
    (q.get('x') || '').split(',').forEach(function(x){ if(byStem[x]) state.noGuides[byStem[x]] = true; });
    (q.get('n') || '').split(',').forEach(function(x){
      NATIONS.forEach(function(n, i){ if(stem(n.href) === x && state.nations.indexOf(i) < 0) state.nations.push(i); });
      if(allBox && x === stem(D.allNations.href)) state.all = true;
    });
    state.nations.sort(function(a, b){ return a - b; });
    state.nations.forEach(function(i){ nationsEl.querySelector('input[value="' + i + '"]').checked = true; });
    syncAll();
    if((state.nations.length || state.all) && nationBox) nationBox.open = true;
    if(q.get('ng') === '1'){ state.guides = false; kindsEl.querySelector('input[value="g"]').checked = false; }
    if(q.get('k') !== null) D.kinds.forEach(function(k){
      state.kinds[k.digit] = q.get('k').indexOf(k.digit) >= 0;
      kindsEl.querySelector('input[value="' + k.digit + '"]').checked = state.kinds[k.digit];
    });
    renderPlaces(); renderProblems(); renderGuides(); render();
  })();
})();
