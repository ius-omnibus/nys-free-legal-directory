/* Finder: from a place and a few choices to pages of the directory. It points to pages and gives no advice. */
(function(){
  var root = document.documentElement.getAttribute('data-root') || '';
  var D = window.FINDER_DATA, box = document.getElementById('finder');
  if(!D || !box) return;
  var $ = function(id){ return document.getElementById(id); };
  var placeIn = $('place'), list = $('place-list'), chosen = $('place-chosen');
  var topicsEl = $('topics'), wordIn = $('word'), probsEl = $('problems'), kindsEl = $('kinds'), out = $('finder-results');
  var KIND_HEAD = {county:'Counties', city:'Cities', town:'Towns', village:'Villages', place:'Other places'};
  var KIND_WORD = {city:'city', town:'town', village:'village', place:'place'};
  var ORDER = ['county','city','town','village','place'], MAX = 40;
  var state = {place:null, topic:null, word:'', probs:[], kinds:{}};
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
    list.hidden = false; placeIn.setAttribute('aria-expanded', 'true');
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
  function choosePlace(p, quiet){
    state.place = p;
    placeIn.value = p ? placeText(p) : '';
    list.hidden = !!p; placeIn.setAttribute('aria-expanded', p ? 'false' : 'true');
    chosen.textContent = p ? placeLine(p) : '';
    if(!quiet) render();
  }
  placeIn.addEventListener('input', function(){ state.place = null; chosen.textContent = ''; renderPlaces(); render(); });
  placeIn.addEventListener('focus', function(){ if(state.place){ placeIn.select(); } else if(list.hidden) renderPlaces(); });
  placeIn.addEventListener('keydown', function(e){
    if(e.key === 'ArrowDown' || e.key === 'ArrowUp'){
      if(list.hidden) renderPlaces();
      if(!options.length) return;
      e.preventDefault();
      var n = options.length, i = active + (e.key === 'ArrowDown' ? 1 : -1);
      setActive(i < 0 ? n - 1 : i >= n ? 0 : i);
    } else if(e.key === 'Enter'){
      e.preventDefault();
      var pick = active >= 0 ? options[active] : (options.length === 1 ? options[0] : null);
      if(pick) choosePlace(D.places[+pick.getAttribute('data-i')]);
    } else if(e.key === 'Escape'){ setActive(-1); }
  });
  list.addEventListener('mousedown', function(e){ e.preventDefault(); });
  list.addEventListener('click', function(e){
    var o = e.target.closest ? e.target.closest('[role=option]') : null;
    if(o) choosePlace(D.places[+o.getAttribute('data-i')]);
  });

  /* ---- 2. problem ---- */
  D.topics.forEach(function(t, i){
    var b = el('button', {type:'button', 'aria-pressed':'false', 'data-t':i});
    if(t.star){ b.className = 'star'; b.appendChild(el('span', {'aria-hidden':'true'}, '★ ')); }
    b.appendChild(document.createTextNode(t.label));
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
      b.setAttribute('aria-pressed', String(state.topic !== null && +b.getAttribute('data-t') === state.topic));
    });
    probsEl.innerHTML = '';
    var ids, legend;
    if(state.word.trim()){ ids = wordHits(); legend = 'Problems with “' + state.word.trim() + '”'; }
    else if(state.topic !== null){ ids = D.topics[state.topic].problems; legend = 'Problems under ' + D.topics[state.topic].label; }
    else { ids = []; legend = ''; }
    var extra = state.probs.filter(function(i){ return ids.indexOf(i) < 0; });
    if(!legend && !extra.length){ probsEl.hidden = true; return; }
    probsEl.hidden = false;
    function boxes(list){
      list.forEach(function(i){
        var lab = el('label', {'class':'check'}), cb = el('input', {type:'checkbox', value:String(i)});
        cb.checked = state.probs.indexOf(i) >= 0;
        lab.appendChild(cb); lab.appendChild(document.createTextNode(' ' + D.problems[i].label));
        probsEl.appendChild(lab);
      });
    }
    probsEl.appendChild(el('legend', {}, legend || 'Problems chosen'));
    if(legend && !ids.length) probsEl.appendChild(el('p', {}, 'No problem in the list has these words.'));
    boxes(ids);
    if(legend && extra.length) probsEl.appendChild(el('p', {'class':'also'}, 'Also chosen:'));
    boxes(extra);
  }
  topicsEl.addEventListener('click', function(e){
    var b = e.target.closest ? e.target.closest('button') : null; if(!b) return;
    var t = +b.getAttribute('data-t');
    state.topic = state.topic === t ? null : t; state.word = ''; wordIn.value = '';
    renderProblems(); render();
  });
  wordIn.addEventListener('input', function(){ state.word = wordIn.value; if(state.word.trim()) state.topic = null; renderProblems(); render(); });
  probsEl.addEventListener('change', function(e){
    var i = +e.target.value, at = state.probs.indexOf(i);
    if(e.target.checked && at < 0) state.probs.push(i);
    if(!e.target.checked && at >= 0) state.probs.splice(at, 1);
    render();
  });

  /* ---- 3. kinds of help ---- */
  D.kinds.forEach(function(k){
    var lab = el('label', {'class':'check'}), cb = el('input', {type:'checkbox', value:k.digit});
    cb.checked = true; lab.appendChild(cb);
    var codes = Object.keys(D.sections).filter(function(c){ return c.charAt(0) === k.digit; }).sort();
    lab.appendChild(document.createTextNode(' ' + k.label + ' (Sections ' + codes[0] + (codes.length === 2 ? ' and ' : ' to ') + codes[codes.length - 1] + ')'));
    kindsEl.appendChild(lab);
  });
  kindsEl.addEventListener('change', function(e){ state.kinds[e.target.value] = e.target.checked; render(); });

  /* ---- results ---- */
  function kept(codes){ return codes.filter(function(c){ return c === 'RNN' || state.kinds[c.charAt(0)]; }); }
  function query(){
    var q = new URLSearchParams(), p = state.place;
    if(p){ q.set('place', p.name); q.set('pk', p.kind); q.set('pc', p.county); }
    if(state.probs.length) q.set('p', state.probs.join(','));
    if(state.topic !== null) q.set('t', String(state.topic));
    var off = D.kinds.filter(function(k){ return !state.kinds[k.digit]; });
    if(off.length) q.set('k', D.kinds.filter(function(k){ return state.kinds[k.digit]; }).map(function(k){ return k.digit; }).join(''));
    return q;
  }
  function link(href, label){ return el('a', {href:root + href}, label); }
  function render(){
    out.innerHTML = '';
    var place = state.place, c = place ? D.counties[place.county] : null;
    var probs = state.probs.map(function(i){ return D.problems[i]; });
    var q = query(), qs = q.toString();
    history.replaceState(null, '', qs ? '?' + qs : location.pathname);
    if(!place && !probs.length){ out.appendChild(el('p', {}, 'No place or problem is chosen yet.')); return; }
    out.appendChild(el('h2', {}, 'Pages for these choices'));
    if(place) out.appendChild(el('p', {}, placeLine(place)));
    if(!probs.length){
      var ul0 = el('ul'), li0 = el('li'); li0.appendChild(link(c.href, place.county + ': the whole county page')); ul0.appendChild(li0);
      out.appendChild(ul0);
      out.appendChild(el('p', {}, 'With a problem chosen as well, the finder cuts the county page down to the sections for that problem and lists the guides.'));
      return;
    }
    var union = [], rnn = false, guides = [], seenG = {};
    probs.forEach(function(p){
      kept(p.sections.concat.apply(p.sections, p.alt)).forEach(function(code){
        if(code === 'RNN') rnn = true; else if(union.indexOf(code) < 0) union.push(code);
      });
      p.guides.forEach(function(g){ if(!seenG[g.href]){ seenG[g.href] = 1; guides.push(g); } });
    });
    function part(page, name, note){
      var have = union.filter(function(code){ return page.sections.indexOf(code) >= 0; });
      var li = el('li');
      if(!have.length){ li.appendChild(document.createTextNode(name + ': no entries in these sections.')); return li; }
      var u = new URLSearchParams(qs); u.set('s', union.join(','));
      li.appendChild(link(page.href + '?' + u.toString(), name + ', cut down to ' + (have.length === 1 ? 'Section ' : 'Sections ') + listOf(have)));
      if(note) li.appendChild(document.createTextNode(' ' + note));
      return li;
    }
    out.appendChild(el('h3', {}, 'Booklet'));
    out.appendChild(el('p', {}, probs.map(function(p){ return p.label; }).join(' · ')));
    var ol = el('ol', {'class':'booklet-parts'});
    if(union.length){
      if(c) ol.appendChild(part(c, place.county));
      ol.appendChild(part(D.statewide, 'Statewide'));
      ol.appendChild(part(D.national, 'National Services'));
    }
    if(rnn){ var lr = el('li'); lr.appendChild(link('native-nations/index.html', 'Resources for Native Nations')); ol.appendChild(lr); }
    if(guides.length){
      var lg = el('li', {}, 'Basic Legal Concepts guides:'), ug = el('ul');
      guides.forEach(function(g){ var li = el('li'); li.appendChild(link(g.href, g.title)); ug.appendChild(li); });
      lg.appendChild(ug); ol.appendChild(lg);
    }
    out.appendChild(ol);
    if(!place) out.appendChild(el('p', {}, 'With a place chosen as well, the booklet starts with that county’s page.'));
    if(!union.length && !rnn) out.appendChild(el('p', {}, 'No section is left with these kinds of help unchecked.'));

    function sectionItem(code){
      if(code === 'RNN'){ var r = el('li'); r.appendChild(link('native-nations/index.html', 'Resources for Native Nations')); return r; }
      var s = D.sections[code]; if(!s) return null;
      var li = el('li'), any = false, frag = '#s-' + code.replace('.', '-');
      li.appendChild(el('strong', {}, code + ' ' + s.label + ': '));
      function add(href, label){ if(any) li.appendChild(document.createTextNode(' · ')); li.appendChild(link(href, label)); any = true; }
      if(c && c.sections.indexOf(code) >= 0) add(c.href + frag, place.county);
      if(D.statewide.sections.indexOf(code) >= 0) add(D.statewide.href + frag, 'Statewide');
      if(D.national.sections.indexOf(code) >= 0) add(D.national.href + frag, 'National Services');
      if(!any) li.appendChild(document.createTextNode(place ? 'no entries on these pages' : 'no statewide or national entries'));
      return li;
    }
    function ordered(codes){ var o = el('ol'); kept(codes).forEach(function(code){ var li = sectionItem(code); if(li) o.appendChild(li); }); return o; }
    probs.forEach(function(p){
      if(!kept(p.sections.concat.apply(p.sections, p.alt)).length) return;
      out.appendChild(el('h3', {}, 'Sections in the directory’s order for: ' + p.label));
      if(kept(p.sections).length) out.appendChild(ordered(p.sections));
      p.alt.forEach(function(row){
        if(!kept(row).length) return;
        out.appendChild(el('p', {}, 'Another way in, also in order:'));
        out.appendChild(ordered(row));
      });
    });
    if(c){ var pw = el('p'); pw.appendChild(link(c.href, 'The whole ' + place.county + ' page')); out.appendChild(pw); }
  }

  /* ---- start, with any choices carried in the address ---- */
  (function(){
    var q = new URLSearchParams(location.search), name = q.get('place');
    if(name){
      var n = norm(name), pk = q.get('pk'), pc = q.get('pc'), hit = null;
      D.places.forEach(function(p){ if(!hit && norm(p.name) === n && (!pk || p.kind === pk) && (!pc || p.county === pc)) hit = p; });
      if(!hit) D.places.forEach(function(p){ if(!hit && (norm(p.name) === n || norm(p.name).indexOf(n + ' (') === 0 || norm(p.name + ' (' + p.county + ')') === n)) hit = p; });
      if(hit) choosePlace(hit, true); else placeIn.value = name;
    }
    (q.get('p') || q.get('issue') || '').split(',').forEach(function(x){
      if(/^\d+$/.test(x) && D.problems[+x] && state.probs.indexOf(+x) < 0) state.probs.push(+x);
    });
    if(/^\d+$/.test(q.get('t') || '') && D.topics[+q.get('t')]) state.topic = +q.get('t');
    if(q.get('k') !== null) D.kinds.forEach(function(k){
      state.kinds[k.digit] = q.get('k').indexOf(k.digit) >= 0;
      kindsEl.querySelector('input[value="' + k.digit + '"]').checked = state.kinds[k.digit];
    });
    if(!state.place) renderPlaces();
    renderProblems(); render();
  })();
})();
