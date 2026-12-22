/* Where Do I Start?: the search, the list of situations and the choices about the reader. The words typed and the
   choices made are used on this page only: they are not sent, kept or put in the address. The tables on the page
   hold every card already, so the page also works without this script. */
(function(){
  var root = document.documentElement.getAttribute('data-root') || '';
  var version = (document.currentScript.getAttribute('src').match(/\?.*/) || [''])[0];
  function $(id){ return document.getElementById(id); }
  function el(tag, attrs, text){ var e = document.createElement(tag); for(var k in attrs) e.setAttribute(k, attrs[k]); if(text != null) e.textContent = text; return e; }

  /* ---- a place on the page: its table opens, and the address stays as it is ---- */
  function show(id){
    var target = $(id); if(!target) return false;
    for(var d = target; d; d = d.parentElement) if(d.tagName === 'DETAILS') d.open = true;
    if(!target.hasAttribute('tabindex') && target.tagName !== 'DETAILS') target.setAttribute('tabindex', '-1');
    Array.prototype.forEach.call(document.querySelectorAll('.here'), function(x){ x.classList.remove('here'); });
    target.classList.add('here');
    target.scrollIntoView(); (target.tagName === 'DETAILS' ? target.firstElementChild : target).focus({preventScroll:true});
    return true;
  }
  document.addEventListener('click', function(e){
    if(e.defaultPrevented || e.button || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    var a = e.target.closest ? e.target.closest('a[href*="#"]') : null;
    if(!a || a.pathname !== location.pathname || /=/.test(a.hash)) return;
    if(show(decodeURIComponent(a.hash.slice(1)))) e.preventDefault();
  });
  (function(){
    var at = STATE.at() || decodeURIComponent(location.hash.slice(1));
    if(at && show(at) && location.hash) history.replaceState(null, '', location.pathname);
  })();

  var tools = $('start-tools'); if(!tools) return;
  tools.hidden = false;
  var out = $('start-results'), status = $('start-status'), rankIt = null, SHOWN = 3;

  /* The search's words and the cards for groups are fetched the first time they are needed. */
  var waiting = [], state = 0;
  function ready(then){
    if(state === 2){ then(); return; }
    waiting.push(then); if(state) return; state = 1;
    var files = ['start-rank.js', 'start-data.js', 'start-cards.js'];
    (function next(){
      if(!files.length){ rankIt = START_RANK(window.START_DATA); state = 2; waiting.splice(0).forEach(function(f){ f(); }); return; }
      var s = el('script', {src:root + 'assets/' + files.shift() + version});
      s.onload = next;
      s.onerror = function(){
        state = 0; waiting = []; out.textContent = '';
        out.appendChild(el('p', {}, 'The search could not be loaded. The tables below hold the same situations.'));
      };
      document.head.appendChild(s);
    })();
  }

  /* The points chosen, by lens: {mil: ['out', 'family']}. A slider can stand for points of two lenses, and two sliders
     for one lens. "Rather not say" has no point. "named" keeps the words of the stops, for the headings. */
  var named = {};
  function chosen(){
    var o = {}; named = {};
    Array.prototype.forEach.call($('lens-form').querySelectorAll('input:checked'), function(i){
      var name = i.closest('fieldset').querySelector('legend').textContent, words = i.parentNode.textContent;
      i.value.split(' ').filter(Boolean).forEach(function(v){
        var at = v.indexOf('.'), lens = v.slice(0, at), point = v.slice(at + 1);
        (o[lens] = o[lens] || []).push(point);
        if(says(point) && !(named[lens] || {})[name]) (named[lens] = named[lens] || {})[name] = words;
      });
    });
    return o;
  }
  /* A point that says nothing needs to change: hearing, legal words are fine, no disability, no faith. */
  function says(point){ return !/^(hearing|none|ok)$/.test(point); }

  /* The sliders are radio buttons, one for each stop and one for between each two, so the arrow keys and a screen reader
     need nothing here. This lets the knob rest wherever it is let go: close to a stop it means that stop, and anywhere
     else both stops beside it. It is dragged from anywhere on a line that runs across, and by the knob on one that runs
     down a phone's screen, where a finger anywhere else scrolls the page. A press on the track puts the knob there, and
     a press on a stop's words puts it at the stop. */
  var CLOSE = .2;
  function stopsOf(line){ return Array.prototype.filter.call(line.children, function(l){ return !l.classList.contains('between'); }); }
  function runsDown(line){ return getComputedStyle(line).flexDirection === 'column'; }
  /* Draws the knob at a place on the line: 0 is the first stop, 1.5 halfway from the second to the third. */
  function draw(line, at){
    var stops = stopsOf(line), i = Math.min(Math.floor(at), stops.length - 1), mid = line.querySelector('.between input:checked');
    stops.forEach(function(s, k){ s.classList.toggle('at', at >= 0 && k === i); });
    line.style.setProperty('--f', at >= 0 ? at - i : 0);
    line.parentNode.querySelector('.where').textContent = mid ? mid.parentNode.textContent.replace(/^b/, 'B') + '.' : '';
  }
  /* The knob where the radio button chosen stands. */
  function sync(line){
    var i = line.querySelector('input:checked');
    draw(line, i ? Array.prototype.indexOf.call(line.children, i.parentNode) / 2 : -1);
  }
  function syncAll(){ Array.prototype.forEach.call(document.querySelectorAll('.slider .line'), sync); Array.prototype.forEach.call(document.querySelectorAll('.years'), drawAge); }
  function spots(line, down){
    return stopsOf(line).map(function(s){ var r = s.querySelector('.stop').getBoundingClientRect(); return down ? r.top + r.height / 2 : r.left + r.width / 2; });
  }
  /* The knob to a point on the screen, and the radio button for that place chosen. */
  function rest(line, down, xy){
    var c = spots(line, down), i = 0, last = c.length - 1;
    while(i < last - 1 && xy > c[i + 1]) i++;
    var at = i + Math.max(0, Math.min(1, (xy - c[i]) / (c[i + 1] - c[i]))), near = Math.round(at);
    var input = line.children[Math.abs(at - near) <= CLOSE ? near * 2 : i * 2 + 1].querySelector('input');
    input.checked = true; draw(line, at);
    return input;
  }
  var dragged = false, onKnob = false;
  $('lens-form').addEventListener('pointerdown', function(e){
    dragged = onKnob = false;
    var line = e.target.closest('.line'); if(!line || e.button) return;
    var down = runsDown(line), from = down ? e.clientY : e.clientX, off = 0;
    onKnob = e.target.classList.contains('knob');
    if(down && e.pointerType !== 'mouse' && !onKnob) return;
    if(onKnob){ var r = e.target.getBoundingClientRect(); off = from - (down ? r.top + r.height / 2 : r.left + r.width / 2); }
    function move(ev){
      var xy = down ? ev.clientY : ev.clientX;
      if(!dragged && Math.abs(xy - from) < 6) return;
      if(!dragged){ dragged = true; line.setPointerCapture(e.pointerId); }
      rest(line, down, xy - off);
    }
    function end(ev){
      if(dragged && ev.type === 'pointerup') move(ev);
      line.removeEventListener('pointermove', move); line.removeEventListener('pointerup', end); line.removeEventListener('pointercancel', end);
      if(dragged){ var i = line.querySelector('input:checked'); if(i) i.focus({preventScroll:true}); counts(); }
    }
    line.addEventListener('pointermove', move); line.addEventListener('pointerup', end); line.addEventListener('pointercancel', end);
  });
  $('lens-form').addEventListener('click', function(e){
    var line = e.target.closest('.line'); if(!line || !e.detail || e.target.tagName === 'INPUT') return;
    if(dragged || onKnob){ e.preventDefault(); dragged = onKnob = false; return; }
    var down = runsDown(line), r = line.querySelector('.stop').getBoundingClientRect();
    if(down ? e.clientX > r.right + 4 : e.clientY > r.bottom + 2) return;
    e.preventDefault(); rest(line, down, down ? e.clientY : e.clientX).focus({preventScroll:true}); counts();
  });
  $('lens-form').addEventListener('change', function(e){
    var slider = e.target.closest('.slider'), line = slider.querySelector('.line'), years = slider.querySelector('.years');
    if(line) sync(line);
    if(years && e.target.type === 'radio'){ years.querySelector('[type=checkbox]').checked = false; drawAge(years); }
  });

  /* The line of years: any age, one year at a time. The browser's own slider takes the keys, and a hidden box, ticked once
     an age is chosen, holds the group the age falls in ("age.18-20") and its words. */
  function drawAge(years){
    var range = years.querySelector('[type=range]'), box = years.querySelector('[type=checkbox]'), n;
    if(!box.checked) range.value = range.defaultValue;
    n = +range.value;
    var words = !box.checked ? '' : n === +range.min ? years.dataset.first : n === +range.max ? years.dataset.last : String(n);
    box.nextElementSibling.textContent = years.querySelector('b').textContent = words;
    years.classList.toggle('at', box.checked);
    years.style.setProperty('--f', (n - range.min) / (range.max - range.min));
    range.setAttribute('aria-valuetext', words || 'no age chosen');
    return words;
  }
  function setAge(years, n){
    var range = years.querySelector('[type=range]'), box = years.querySelector('[type=checkbox]');
    range.value = n;
    years.dataset.groups.split(' ').forEach(function(g){ var at = g.indexOf(':'); if(+range.value >= +g.slice(0, at)) box.value = g.slice(at + 1).replace(/,/g, ' '); });
    box.checked = true;
    Array.prototype.forEach.call(years.parentNode.querySelectorAll('[type=radio]'), function(r){ r.checked = false; });
    counts();
    return drawAge(years);
  }
  Array.prototype.forEach.call(document.querySelectorAll('.years'), function(years){
    var range = years.querySelector('[type=range]'), track = years.querySelector('.track'), moved = false, off = 0;
    function to(x){
      var r = track.getBoundingClientRect(), half = years.querySelector('.knob').offsetWidth / 2 || r.height / 2;
      setAge(years, Math.round(+range.min + (x - off - r.left - half) / (r.width - 2 * half) * (range.max - range.min)));
    }
    range.addEventListener('input', function(){ setAge(years, range.value); });
    track.addEventListener('pointerdown', function(e){
      moved = false; off = 0; if(e.button) return;
      var from = e.clientX, onKnob = e.target.classList.contains('knob');
      if(onKnob){ var r = e.target.getBoundingClientRect(); off = from - r.left - r.width / 2; }
      function move(ev){
        if(!moved && Math.abs(ev.clientX - from) < 6) return;
        if(!moved){ moved = true; track.setPointerCapture(e.pointerId); }
        to(ev.clientX);
      }
      function end(ev){
        if(moved && ev.type === 'pointerup') move(ev);
        track.removeEventListener('pointermove', move); track.removeEventListener('pointerup', end); track.removeEventListener('pointercancel', end);
        if(moved) range.focus({preventScroll:true});
      }
      track.addEventListener('pointermove', move); track.addEventListener('pointerup', end); track.addEventListener('pointercancel', end);
    });
    track.addEventListener('click', function(e){ if(e.detail && !moved){ to(e.clientX); range.focus({preventScroll:true}); } moved = false; });
    /* The first press chooses the age the slider starts at; the next ones go up or down by a year. */
    years.addEventListener('click', function(e){
      var b = e.target.closest('button'); if(!b) return;
      status.textContent = 'Age: ' + setAge(years, +range.value + (years.classList.contains('at') ? +b.value : 0));
    });
    drawAge(years);
  });

  /* Each heading over the sliders says how many choices are made under it, so a closed one still shows them. */
  function counts(){
    Array.prototype.forEach.call(document.querySelectorAll('.slider-group'), function(g){
      var n = Array.prototype.filter.call(g.querySelectorAll('input:checked'), function(i){ return i.value; }).length;
      g.querySelector('.count').textContent = n ? '(' + n + ' chosen)' : '';
    });
  }
  $('lens-form').addEventListener('change', counts);
  $('lens-form').addEventListener('reset', function(){ setTimeout(function(){ syncAll(); counts(); }, 0); });
  window.addEventListener('pageshow', function(e){ if(!e.persisted) syncAll(); counts(); });

  /* A card: a general one is copied from its row in the tables, one for a group comes from start-cards.js. */
  function cardOf(id){
    var c = START_CARDS.cards[id];
    if(c) return {id:id, group:true, title:c[0], you:c[1], steps:c[2], help:c[3]};
    var row = $(id), head = row.cells[0].cloneNode(true), title = head.querySelector('.card-title');
    var name = title.textContent; title.remove();
    return {id:id, title:name, you:head.innerHTML, steps:row.querySelector('.steps').innerHTML, help:row.querySelector('.help').innerHTML};
  }
  function box(cls, html){ var d = el('div', {'class':cls}); d.innerHTML = html; return d; }
  function render(id, open, picked){
    var c = cardOf(id), d = el('details', {'class':'start-card'}); d.open = open;
    d.appendChild(el('summary', {}, c.title));
    if(c.you) d.appendChild(box('you', c.you));
    d.appendChild(el('p', {'class':'cell-title'}, 'Potential next steps: a few of many options'));
    d.appendChild(box('steps', c.steps));
    d.appendChild(el('p', {'class':'cell-title'}, 'Free legal help for this'));
    d.appendChild(box('help', c.help));
    (START_CARDS.notes[id] || []).forEach(function(n){
      if(!Object.keys(n.on).some(function(l){ return (picked[l] || []).some(function(p){ return n.on[l].indexOf(p) >= 0; }); })) return;
      d.appendChild(el('p', {'class':'cell-title'}, n.name + ': what can change')); d.appendChild(box('note', n.html));
    });
    return d;
  }
  /* A guide or a line that two choices share is listed once; a list left empty goes, with its heading. */
  function once(note){
    var seen = {};
    Array.prototype.forEach.call(note.querySelectorAll('ul'), function(ul){
      Array.prototype.slice.call(ul.children).forEach(function(li){ var t = li.textContent; if(seen[t]) li.remove(); seen[t] = 1; });
      if(!ul.children.length){ ul.previousElementSibling.remove(); ul.remove(); }
    });
  }
  /* The choices that say the person may be in danger: their part opens by itself, and brings up the card for it. */
  var URGENT = {mh:['now', ''], abuse:['now', 'g-abuse'], sex:['forced', 'g-forced']};
  function urgent(code, points){ return !!URGENT[code] && points.indexOf(URGENT[code][0]) >= 0; }
  /* What can change for the points chosen, whatever the situation. */
  function lensBox(code, points){
    var L = START_CARDS.lenses[code], html = L.text, lines = '', lists = '';
    points = points.filter(function(p, i){ return says(p) && points.indexOf(p) === i && !(code === 'faith' && p === 'no'); });
    points.forEach(function(p){ html += L.extra[p] || ''; });
    function any(list){ return points.some(function(p){ return p === 'ns' || list.indexOf(p) >= 0; }); }
    L.lists.forEach(function(x){
      if(/under 25$/.test(x[0]) ? !any(['u13', '13-15', '16-17', '18-20', '21-24']) : /60 and older$/.test(x[0]) ? !any(['60-64', '65+']) : false) return;
      if(L.linesFirst && !lines && !/^Guides/.test(x[0])) lines = x[1]; else lists += x[1];
    });
    html = lines + html + lists;
    if(!points.length || !html) return null;
    /* One slider: its name and the choice. Two sliders for one part: a short sentence each. A slider that brings
       up two parts (gender, Two-Spirit) has the part's name first, where that differs. */
    var d = el('details', {'class':'start-card lens'}), said = named[code] || {}, rows = Object.keys(said), note = box('note', html);
    d.appendChild(el('summary', {}, rows.length > 1 ? rows.map(function(r){ return r + ': ' + said[r] + '.'; }).join(' ')
      : (rows[0] !== L.name && Object.keys(named).filter(function(l){ return named[l][rows[0]]; }).length > 1 ? L.name + ' (' + rows[0] + ': ' + said[rows[0]] + ')' : rows[0] + ': ' + said[rows[0]])));
    once(note); d.appendChild(note);
    d.open = urgent(code, points);
    return d;
  }

  function display(heading, ids, picked, max, said, alone){
    out.textContent = '';
    var h = el('h2', {tabindex:'-1'}, heading); out.appendChild(h);
    var first = ids.slice(0, max), codes = Object.keys(picked), lens = [];
    /* "Hard right now" comes first of all when only choices were made, and first of the choices otherwise. */
    codes.sort(function(a, b){ return urgent(b, picked[b]) - urgent(a, picked[a]) || (urgent(a, picked[a]) ? (b === 'mh') - (a === 'mh') : 0); });
    codes.forEach(function(l){ var x = lensBox(l, picked[l]); if(x) lens.push(x); });
    var sliders = {}, count;
    codes.forEach(function(l){ for(var r in named[l]) sliders[r] = 1; });
    count = lens.length && Object.keys(sliders).length;
    if(alone && lens.length && urgent(codes[0], picked[codes[0]]) && codes[0] === 'mh') out.appendChild(lens.shift());
    first.forEach(function(id, i){
      if(i === 1 && max === SHOWN) out.appendChild(el('p', {'class':'cell-title'}, 'Other cards, in case one of these is closer'));
      out.appendChild(render(id, i === 0 || max === Infinity && first.length < 3, picked));
    });
    var hints = Object.keys(said || {}).filter(function(l){ return !picked[l] && START_CARDS.lenses[l]; });
    if(hints.length){
      var p = el('p', {}, 'Some of these words can matter to help written for a group. More on each: ');
      hints.forEach(function(l, i){ if(i) p.appendChild(document.createTextNode(' · ')); p.appendChild(el('a', {href:'start-groups.html#lens-' + l, 'data-quiet':''}, START_CARDS.lenses[l].name)); });
      out.appendChild(p);
    }
    if(lens.length){
      out.appendChild(el('p', {'class':'cell-title'}, 'About the choices made under “Anything about you”'));
      lens.forEach(function(x){ out.appendChild(x); });
    }
    var none = el('p', {}, first.length ? 'If none of these is close: ' : '');
    none.appendChild(el('a', {href:'finder.html'}, 'the finder, by place and problem')); 
    if(first.indexOf('g-unsure') < 0){ none.appendChild(document.createTextNode(' · ')); none.appendChild(el('a', {href:'#g-unsure'}, cardOf('g-unsure').title)); }
    none.appendChild(document.createTextNode(' · ')); none.appendChild(el('a', {href:'start-groups.html'}, 'cards written for particular groups'));
    none.appendChild(document.createTextNode(' · ')); none.appendChild(el('a', {href:'#all'}, 'all the situations, below'));
    out.appendChild(none);
    var acts = el('p', {'class':'adv-actions'}), print = el('button', {type:'button', 'class':'plain'}, first.length === 1 ? 'Print this card' : 'Print these cards'), clear = el('button', {type:'button', 'class':'plain'}, 'Clear these results');
    print.addEventListener('click', function(){
      Array.prototype.forEach.call(out.querySelectorAll('details'), function(d){ d.open = true; });
      document.body.classList.add('print-cards'); window.print();
    });
    clear.addEventListener('click', function(){ typed = ''; out.textContent = ''; $('start-form').reset(); $('pick-form').reset(); $('lens-form').reset(); $('happening').focus(); status.textContent = 'Cleared.'; });
    acts.appendChild(print); acts.appendChild(clear); out.appendChild(acts);
    status.textContent = !first.length && count ? 'What can change is shown for ' + (count === 1 ? '1 choice.' : count + ' choices.')
      : first.length === 1 ? '1 card shown.' : first.length + ' cards shown.';
    h.scrollIntoView(); h.focus({preventScroll:true});
  }
  window.addEventListener('afterprint', function(){ document.body.classList.remove('print-cards'); });

  /* A page brought back whole by the Back button has its cards, but Safari empties the box: the words go back in it.
     They are held in the page's memory only, and Quick exit makes the page again without them (state.js). */
  var typed = '';
  window.addEventListener('pageshow', function(e){ if(e.persisted && typed && !$('happening').value && !document.documentElement.hidden) $('happening').value = typed; });

  function search(){
    var text = $('happening').value.trim(); typed = text; if(!text) return false;
    ready(function(){ var c = chosen(), r = rankIt.rank(text, c, 6); display('Cards closest to these words', r.cards, c, SHOWN, r.said); });
    return true;
  }
  /* Every situation picked is shown, each with the cards for the points chosen just before it. */
  function picks(){
    var ids = Array.prototype.map.call($('pick-form').querySelectorAll('input:checked'), function(i){ return i.value; }); if(!ids.length) return false;
    ready(function(){
      var c = chosen(), all = [];
      ids.forEach(function(id){ rankIt.pick(id, c).forEach(function(x){ if(all.indexOf(x) < 0) all.push(x); }); });
      display(ids.length === 1 ? 'Cards for the situation picked' : 'Cards for the ' + ids.length + ' situations picked', all, c, Infinity);
    });
    return true;
  }
  /* Enter shows the cards, as in a one-line box. Shift and Enter start a new line. */
  $('happening').addEventListener('keydown', function(e){
    if(e.key === 'Enter' && !e.shiftKey && !e.isComposing){ e.preventDefault(); $('start-form').requestSubmit(); }
  });
  $('start-form').addEventListener('submit', function(e){ e.preventDefault(); if(!search()) picks(); });
  $('pick-form').addEventListener('submit', function(e){ e.preventDefault(); if(!picks()) status.textContent = 'No situation is picked yet.'; });
  /* The choices alone, with no words and no situation, show what can change for them. */
  $('lens-form').addEventListener('submit', function(e){
    e.preventDefault(); if(search() || picks()) return;
    var c = chosen(), ids = [];
    if(!Object.keys(c).length){ status.textContent = 'Every line is at “rather not say”.'; return; }
    ready(function(){
      Object.keys(c).forEach(function(l){
        if(urgent(l, c[l]) && URGENT[l][1]) rankIt.pick(URGENT[l][1], c).forEach(function(x){ if(ids.indexOf(x) < 0) ids.push(x); });
      });
      display('What can change with these choices', ids, c, Infinity, null, true);
    });
  });
})();
