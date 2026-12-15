/* Booklet view: a directory page cut down to the sections the finder chose (?s=2.1,1.2). */
(function(){
  var q = new URLSearchParams(location.search), s = q.get('s');
  if(!s) return;
  var want = s.split(',').filter(function(x){ return /^\d\.\d$/.test(x); });
  var main = document.getElementById('main'); if(!main || !want.length) return;
  var root = document.documentElement.getAttribute('data-root') || '';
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
  function trim(on){ cut.forEach(function(n){ n.classList.toggle('trim-hide', on); }); }
  trim(true);

  var bar = el('div', {'class':'booklet', role:'region', 'aria-label':'Booklet'});
  var title = el('p', {'class':'booklet-title'}); title.appendChild(el('strong', {}, 'Booklet')); bar.appendChild(title);
  var line = el('p');
  if(shown.length){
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
  var whole = el('button', {type:'button', 'aria-pressed':'false'}, 'Show the whole page');
  whole.addEventListener('click', function(){
    var on = whole.getAttribute('aria-pressed') !== 'true';
    whole.setAttribute('aria-pressed', String(on)); trim(!on);
  });
  var print = el('button', {type:'button'}, 'Print');
  print.addEventListener('click', function(){ window.print(); });
  var back = new URLSearchParams(location.search); back.delete('s');
  acts.appendChild(whole); acts.appendChild(print);
  acts.appendChild(el('a', {href:root + 'finder.html?' + back.toString()}, 'Change the choices in the finder'));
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
    title.appendChild(document.createTextNode(': ' + counties.concat(labels).join(' · ')));
    var path = location.pathname, ul = el('ul'), search = location.search;
    function item(href, label){
      var li = el('li');
      if(path.slice(-href.length) === href){ li.appendChild(el('strong', {}, label)); li.appendChild(document.createTextNode(' (this page)')); }
      else li.appendChild(el('a', {href:root + href + search}, label));
      ul.appendChild(li);
    }
    counties.forEach(function(name){ item(D.counties[name].href, name); });
    item(D.statewide.href, 'Statewide');
    item(D.national.href, 'National Services');
    if(probs.some(function(p){ return p.sections.indexOf('RNN') >= 0; })){
      var lr = el('li'); lr.appendChild(el('a', {href:root + 'native-nations/index.html'}, 'Resources for Native Nations')); ul.appendChild(lr);
    }
    var seen = {}, guides = [];
    probs.forEach(function(p){ p.guides.forEach(function(g){ if(!seen[g.href]){ seen[g.href] = 1; guides.push(g); } }); });
    if(guides.length){
      var lg = el('li', {}, 'Basic Legal Concepts guides: ');
      guides.forEach(function(g, i){ if(i) lg.appendChild(document.createTextNode('; ')); lg.appendChild(el('a', {href:root + g.href}, g.title)); });
      ul.appendChild(lg);
    }
    parts.appendChild(el('p', {'class':'booklet-head'}, 'Parts of the booklet:'));
    parts.appendChild(ul);
  };
  document.head.appendChild(sc);
})();
