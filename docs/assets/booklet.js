/* Booklet view: a directory page cut down to the sections the finder chose.
   The choices ride after the # in the address (#s=2.1,1.2&p=30), which is not sent to the server. */
(function(){
  var q = new URLSearchParams(location.hash.length > 1 ? location.hash.slice(1) : location.search), s = q.get('s');
  if(!s) return;
  var want = s.split(',').filter(function(x){ return /^\d\.\d$/.test(x); });
  var main = document.getElementById('main'); if(!main || !want.length) return;
  var root = document.documentElement.getAttribute('data-root') || '';
  var state = '#' + q.toString();
  if(location.search) history.replaceState(null, '', location.pathname + state);
  function el(tag, attrs, text){ var e = document.createElement(tag); for(var k in attrs) e.setAttribute(k, attrs[k]); if(text != null) e.textContent = text; return e; }
  function listOf(a){ return a.length < 2 ? a.join('') : a.slice(0, -1).join(', ') + ' and ' + a[a.length - 1]; }

  var here = [], names = {}, cut = [];
  (function(){
    var cur = null;
    Array.prototype.forEach.call(main.children, function(n){
      if(n.tagName === 'H2'){
        var m = /^s-(\d)-(\d)$/.exec(n.id || '');
        cur = m ? m[1] + '.' + m[2] : 'other';
        if(m){ here.push(cur); names[cur] = n.textContent; }
      }
      var cls = n.classList;
      if(cls.contains('page-note')) return;
      if(cls.contains('group-label') || (cur !== null && want.indexOf(cur) < 0)) cut.push(n);
    });
  })();
  var shown = want.filter(function(c){ return here.indexOf(c) >= 0; });
  var absent = want.filter(function(c){ return here.indexOf(c) < 0; });
  var whole = el('button', {type:'button'}, 'Show the whole page'), trimmed = true;
  function trim(on){
    trimmed = on;
    cut.forEach(function(n){ n.classList.toggle('trim-hide', on); });
    whole.textContent = on ? 'Show the whole page' : 'Show only the booklet sections';
  }
  trim(true);
  whole.addEventListener('click', function(){ trim(!trimmed); });

  /* A link to a place on this page moves there without changing the address, so the booklet's choices stay in it. */
  document.addEventListener('click', function(e){
    var a = e.target.closest ? e.target.closest('a[href^="#"]') : null; if(!a) return;
    var target = document.getElementById(a.getAttribute('href').slice(1)); if(!target) return;
    e.preventDefault();
    if(target.classList.contains('trim-hide') || (target.closest('.trim-hide'))) trim(false);
    if(!target.hasAttribute('tabindex')) target.setAttribute('tabindex', '-1');
    target.scrollIntoView(); target.focus({preventScroll:true});
  });

  var bar = el('div', {'class':'booklet', role:'region', 'aria-label':'Booklet'});
  var title = el('p', {'class':'booklet-title'}); title.appendChild(el('strong', {}, 'Booklet')); bar.appendChild(title);
  var line = el('p');
  if(shown.length && shown.length === here.length) line.appendChild(document.createTextNode('Every section of this page is in the booklet.'));
  else if(shown.length){
    line.appendChild(document.createTextNode('This page is cut down to: '));
    shown.forEach(function(c, i){
      if(i) line.appendChild(document.createTextNode(' · '));
      line.appendChild(el('a', {href:'#s-' + c.replace('.', '-')}, names[c]));
    });
    line.appendChild(document.createTextNode('.'));
  } else line.appendChild(document.createTextNode('This page has no entries in the sections chosen.'));
  if(absent.length && shown.length) line.appendChild(document.createTextNode(' No entries on this page in ' + (absent.length === 1 ? 'Section ' : 'Sections ') + listOf(absent) + '.'));
  bar.appendChild(line);
  var parts = el('div'); bar.appendChild(parts);
  var acts = el('p', {'class':'booklet-actions'});
  var print = el('button', {type:'button'}, 'Print');
  print.addEventListener('click', function(){ window.print(); });
  var back = new URLSearchParams(q.toString()); back.delete('s');
  acts.appendChild(whole); acts.appendChild(print);
  acts.appendChild(el('a', {href:root + 'finder.html#' + back.toString()}, 'Change the choices in the finder'));
  bar.appendChild(acts);
  var after = main.querySelector('.checked') || main.querySelector('h1');
  after.parentNode.insertBefore(bar, after.nextSibling);

  /* The rest of the booklet needs the finder's data: the problems, their guides, the other pages. */
  var sc = el('script', {src:root + 'assets/finder-data.js'});
  sc.onload = function(){
    var D = window.FINDER_DATA; if(!D) return;
    var probs = (q.get('p') || '').split(',').filter(function(x){ return /^\d+$/.test(x) && D.problems[+x]; }).map(function(x){ return D.problems[+x]; });
    var counties = [];
    q.getAll('pc').forEach(function(name){ if(D.counties[name] && counties.indexOf(name) < 0) counties.push(name); });
    var labels = probs.map(function(p){ return p.label; });
    /* n names the Nations chosen, by the file names of their pages in Resources for Native Nations. For All
       Native Nations goes with them, and its own file name there adds it by itself. */
    var wantN = (q.get('n') || '').split(','), nats = (D.allNations ? D.nations || [] : []).filter(function(n){ return wantN.indexOf(n.href.replace(/^.*\//, '').replace(/\.html$/, '')) >= 0; });
    var wholes = (nats.length || (D.allNations && wantN.indexOf(D.allNations.href.replace(/^.*\//, '').replace(/\.html$/, '')) >= 0)) ? nats.concat([D.allNations]) : [];
    title.appendChild(document.createTextNode(': ' + (nats.length ? nats : wholes).map(function(n){ return n.name; }).concat(counties, labels).join(' · ')));
    var path = location.pathname, ol = el('ol'), pages = 0;
    function item(href, label){
      var li = el('li'); pages++;
      if(path.slice(-href.length) === href){ li.appendChild(el('strong', {}, label)); li.appendChild(document.createTextNode(' (this page)')); }
      else li.appendChild(el('a', {href:root + href + state}, label));
      ol.appendChild(li);
    }
    wholes.forEach(function(n){ var ln = el('li'); ln.appendChild(el('a', {href:root + n.href}, n.name)); ol.appendChild(ln); });
    counties.forEach(function(name){ item(D.counties[name].href, name); });
    item(D.statewide.href, 'Statewide');
    item(D.national.href, 'National Services');
    if(!wholes.length && probs.some(function(p){ return p.sections.indexOf('RNN') >= 0; })){
      var lr = el('li'); lr.appendChild(el('a', {href:root + 'native-nations/index.html'}, 'Resources for Native Nations')); ol.appendChild(lr);
    }
    var seen = {}, guides = [], skip = (q.get('x') || '').split(',');
    /* ng=1: the reader left the guides out of the kinds of help. */
    if(q.get('ng') !== '1') probs.forEach(function(p){ p.guides.forEach(function(g){
      if(seen[g.href]) return; seen[g.href] = 1;
      if(skip.indexOf(g.href.replace(/^.*\//, '').replace(/\.html$/, '')) < 0) guides.push(g);
    }); });
    if(guides.length){
      var lg = el('li', {}, 'Basic Legal Concepts guides: ');
      guides.forEach(function(g, i){ if(i) lg.appendChild(document.createTextNode('; ')); lg.appendChild(el('a', {href:root + g.href}, g.title)); });
      ol.appendChild(lg);
    }
    parts.appendChild(el('p', {'class':'booklet-head'}, 'Parts of the booklet:'));
    parts.appendChild(ol);
    var one = el('ul', {'class':'booklet-one'}), plain = new URLSearchParams(q.toString()), withG = new URLSearchParams(q.toString());
    plain.delete('g'); withG.set('g', '1');
    function printable(u, label){ var li = el('li'); li.appendChild(el('a', {href:root + 'booklet.html#' + u.toString()}, label)); one.appendChild(li); }
    if(guides.length) printable(withG, 'Full printable booklet (with guides)');
    printable(plain, !guides.length ? 'Full printable booklet' : wholes.length ? 'Full printable booklet (without guides)' : 'Full printable booklet (directory only)');
    parts.appendChild(one);
  };
  document.head.appendChild(sc);
})();
