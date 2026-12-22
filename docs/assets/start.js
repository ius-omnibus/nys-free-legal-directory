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
  /* A point that says nothing needs to change: hearing, English is fine, no disability, no faith. */
  function says(point){ return !/^(hearing|english|none|ok)$/.test(point); }

  /* The sliders are radio buttons, so a click, a tap and the arrow keys need nothing here. This adds dragging: from
     anywhere on a line that runs across, and from the knob on one that runs down a phone's screen, where a finger
     anywhere else scrolls the page. */
  $('lens-form').addEventListener('pointerdown', function(e){
    var line = e.target.closest('.line'); if(!line || e.button) return;
    var down = getComputedStyle(line).flexDirection === 'column';
    if(down && e.pointerType !== 'mouse' && !e.target.classList.contains('knob')) return;
    var stops = Array.prototype.map.call(line.querySelectorAll('.stop'), function(s){
      var r = s.getBoundingClientRect(); return {at:down ? r.top + r.height / 2 : r.left + r.width / 2, input:s.parentNode.querySelector('input')};
    });
    var from = down ? e.clientY : e.clientX, moved = false;
    function move(ev){
      var at = down ? ev.clientY : ev.clientX;
      if(!moved && Math.abs(at - from) < 6) return;
      if(!moved){ moved = true; line.setPointerCapture(e.pointerId); }
      stops.reduce(function(a, b){ return Math.abs(b.at - at) < Math.abs(a.at - at) ? b : a; }).input.checked = true;
    }
    function end(){
      line.removeEventListener('pointermove', move); line.removeEventListener('pointerup', end); line.removeEventListener('pointercancel', end);
      if(moved){ var i = line.querySelector('input:checked'); if(i) i.focus({preventScroll:true}); }
    }
    line.addEventListener('pointermove', move); line.addEventListener('pointerup', end); line.addEventListener('pointercancel', end);
  });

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
  /* What can change for the points chosen, whatever the situation. */
  function lensBox(code, points){
    var L = START_CARDS.lenses[code], html = L.text;
    points = points.filter(function(p, i){ return says(p) && points.indexOf(p) === i && !(code === 'faith' && p === 'no'); });
    points.forEach(function(p){ html += L.extra[p] || ''; });
    function any(list){ return points.some(function(p){ return p === 'ns' || list.indexOf(p) >= 0; }); }
    L.lists.forEach(function(x){
      if(/under 25$/.test(x[0]) ? !any(['u13', '13-15', '16-17', '18-20', '21-24']) : /60 and older$/.test(x[0]) ? !any(['60-64', '65+']) : false) return;
      html += x[1];
    });
    if(!points.length || !html) return null;
    var d = el('details', {'class':'start-card lens'}), rows = Object.keys(named[code] || {});
    d.appendChild(el('summary', {}, L.name + ' (' + rows.map(function(r){ return (r === L.name ? '' : r + ': ') + named[code][r]; }).join('; ') + ')'));
    d.appendChild(box('note', html));
    return d;
  }

  function display(heading, ids, picked, max, said){
    out.textContent = '';
    var h = el('h2', {tabindex:'-1'}, heading); out.appendChild(h);
    var first = ids.slice(0, max);
    first.forEach(function(id, i){ out.appendChild(render(id, i === 0 || max === Infinity && first.length < 3, picked)); });
    var hints = Object.keys(said || {}).filter(function(l){ return !picked[l] && START_CARDS.lenses[l]; });
    if(hints.length){
      var p = el('p', {}, 'Some of these words can matter to help written for a group. More on each: ');
      hints.forEach(function(l, i){ if(i) p.appendChild(document.createTextNode(' · ')); p.appendChild(el('a', {href:'start-groups.html#lens-' + l, 'data-quiet':''}, START_CARDS.lenses[l].name)); });
      out.appendChild(p);
    }
    var lens = Object.keys(picked).map(function(l){ return lensBox(l, picked[l]); }).filter(Boolean);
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
    status.textContent = !first.length && lens.length ? 'What can change is shown for ' + (lens.length === 1 ? '1 choice.' : lens.length + ' choices.')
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
    if(!Object.keys(chosen()).length){ status.textContent = 'Every line is at “rather not say”.'; return; }
    ready(function(){ display('What can change with these choices', [], chosen(), SHOWN); });
  });
})();
