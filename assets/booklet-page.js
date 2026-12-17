/* The whole booklet on one page: any Nation pages chosen, whole, then the county, Statewide and National
   pages cut down to the sections the finder chose, joined so that they print in one piece. With g=1 in the address the guides are
   printed in full after them; without it they are a list of links.
   The choices ride after the # in the address, which is not sent to the server. */
(function(){
  var D = window.FINDER_DATA, top = document.getElementById('booklet-top'), body = document.getElementById('booklet-body');
  var status = document.getElementById('booklet-status');
  if(!D || !top || !body) return;
  var root = document.documentElement.getAttribute('data-root') || '';
  var q = new URLSearchParams(location.hash.length > 1 ? location.hash.slice(1) : location.search.slice(1));
  var state = '#' + q.toString();
  if(location.search) history.replaceState(null, '', location.pathname + state);
  /* Other choices typed or pasted into the address make another booklet. */
  window.addEventListener('hashchange', function(){ location.reload(); });
  function el(tag, attrs, text){ var e = document.createElement(tag); for(var k in attrs) e.setAttribute(k, attrs[k]); if(text != null) e.textContent = text; return e; }
  function say(text){ status.textContent = text; }
  function listOf(a){ return a.length < 2 ? a.join('') : a.slice(0, -1).join(', ') + ' and ' + a[a.length - 1]; }

  var want = (q.get('s') || '').split(',').filter(function(x){ return /^\d\.\d$/.test(x); });
  var back = new URLSearchParams(q.toString()); back.delete('s');
  var finderLink = root + 'finder.html' + (back.toString() ? '#' + back.toString() : '');
  var counties = [];
  q.getAll('pc').forEach(function(name){ if(D.counties[name] && counties.indexOf(name) < 0) counties.push(name); });
  var probs = (q.get('p') || '').split(',').filter(function(x){ return /^\d+$/.test(x) && D.problems[+x]; }).map(function(x){ return D.problems[+x]; });
  /* x names the guides the reader left out in the finder; ng=1 leaves all of them out. */
  var seen = {}, guides = [], skip = (q.get('x') || '').split(',');
  if(q.get('ng') !== '1') probs.forEach(function(p){ p.guides.forEach(function(g){
    if(seen[g.href]) return; seen[g.href] = 1;
    if(skip.indexOf(g.href.replace(/^.*\//, '').replace(/\.html$/, '')) < 0) guides.push(g);
  }); });
  /* n names the Nations chosen, by the file names of their pages; For All Native Nations goes with them,
     and its own file name there adds it by itself. */
  var wantN = (q.get('n') || '').split(','), nats = (D.allNations ? D.nations || [] : []).filter(function(n){ return wantN.indexOf(n.href.replace(/^.*\//, '').replace(/\.html$/, '')) >= 0; });
  var wholes = (nats.length || (D.allNations && wantN.indexOf(D.allNations.href.replace(/^.*\//, '').replace(/\.html$/, '')) >= 0)) ? nats.concat([D.allNations]) : [];
  if(!want.length && !guides.length && !wholes.length){
    var none = el('p', {}, 'No sections are chosen yet. The booklet is made from the choices in the '); none.appendChild(el('a', {href:finderLink}, 'finder')); none.appendChild(document.createTextNode('.'));
    top.appendChild(none); return;
  }
  /* With no section chosen the booklet is the Nation pages, the guides, or both. */
  var pages = [], empty = [];
  if(want.length){
    pages = counties.map(function(name){ return {name:name, page:D.counties[name]}; });
    pages.push({name:'Statewide', page:D.statewide}); pages.push({name:'National Services Available in NYS', page:D.national});
    pages = pages.filter(function(p){
      p.have = p.page.sections.filter(function(code){ return want.indexOf(code) >= 0; });
      if(!p.have.length) empty.push(p.name);
      return p.have.length > 0;
    });
  }
  var rnn = probs.some(function(p){ return p.sections.indexOf('RNN') >= 0; });
  var full = q.get('g') === '1' && guides.length > 0;
  function version(on){ var v = new URLSearchParams(q.toString()); if(on) v.set('g', '1'); else v.delete('g'); return root + 'booklet.html#' + v.toString(); }

  /* Each directory page, and each guide, comes as a small script file, so the booklet also works from a folder. */
  var got = {}, next = 0;
  function stem(href){ return href.replace(/^.*\//, '').replace(/\.html$/, ''); }
  var files = wholes.map(function(n){ return 'assets/parts/nations/' + stem(n.href) + '.js'; }).concat(pages.map(function(p){ return 'assets/parts/' + stem(p.page.href) + '.js'; }));
  if(full) guides.forEach(function(g){ files.push('assets/parts/guides/' + stem(g.href) + '.js'); });
  window.BOOKLET_PART = function(part){ got[part.href] = part; };
  say('Loading the booklet…');
  function load(){
    if(next >= files.length){ render(); return; }
    var s = el('script', {src:root + files[next++]});
    s.onload = load; s.onerror = load;
    document.head.appendChild(s);
  }
  load();

  function render(){
    var local = {}, failed = [], inFull = 0, wholeIn = 0;
    var summary = el('p', {'class':'booklet-summary'});
    summary.appendChild(el('strong', {}, (nats.length ? nats : wholes).map(function(n){ return n.name; }).concat(counties, probs.map(function(p){ return p.label; })).join(' · ') || 'Booklet'));
    top.appendChild(summary);
    var acts = el('p', {'class':'booklet-actions'}), print = el('button', {type:'button'}, 'Print the whole booklet');
    print.addEventListener('click', function(){ window.print(); });
    acts.appendChild(print);
    if(guides.length && (pages.length || wholes.length || !full)) acts.appendChild(el('a', {href:version(!full)}, !full ? 'The booklet with the guides in full' : wholes.length ? 'The booklet without the guides' : 'The booklet without the guides (directory only)'));
    acts.appendChild(el('a', {href:finderLink}, 'Change the choices in the finder'));
    top.appendChild(acts);
    var nav = el('nav', {'aria-label':'Parts of the booklet', 'class':'booklet-contents'}), ol = el('ol');
    nav.appendChild(el('h2', {}, 'Parts of the booklet')); nav.appendChild(ol); top.appendChild(nav);

    wholes.forEach(function(w, i){
      var part = got[w.href], id = 'nation-' + (i + 1);
      if(!part){ failed.push(w.name); return; }
      local[w.href] = id; wholeIn++;
      var li = el('li'); li.appendChild(el('a', {href:'#' + id}, w.name)); ol.appendChild(li);
      var sec = el('section', {'class':'booklet-part', 'aria-labelledby':id});
      sec.appendChild(el('h2', {id:id, tabindex:'-1'}, part.title));
      if(part.checked) sec.appendChild(el('p', {'class':'checked'}, part.checked));
      var box = el('div'); box.innerHTML = part.html; sec.appendChild(box);
      var own = el('p', {'class':'booklet-whole'}); own.appendChild(el('a', {href:root + w.href}, 'The ' + w.name + ' page in Resources for Native Nations')); sec.appendChild(own);
      body.appendChild(sec);
    });
    pages.forEach(function(p, i){
      var part = got[p.page.href], id = 'part-' + (i + 1);
      if(!part){ failed.push(p.name); return; }
      var li = el('li'); li.appendChild(el('a', {href:'#' + id}, p.name));
      li.appendChild(document.createTextNode(': ' + (p.have.length === p.page.sections.length ? 'all sections' : (p.have.length === 1 ? 'Section ' : 'Sections ') + listOf(p.have))));
      ol.appendChild(li);
      var sec = el('section', {'class':'booklet-part', 'aria-labelledby':id});
      sec.appendChild(el('h2', {id:id, tabindex:'-1'}, part.title));
      if(part.checked) sec.appendChild(el('p', {'class':'checked'}, part.checked));
      var pre = el('div', {'class':'booklet-pre'}); pre.innerHTML = part.pre; sec.appendChild(pre);
      part.sections.forEach(function(s){
        if(want.indexOf(s[0]) < 0) return;
        var sid = id + '-s-' + s[0].replace('.', '-');
        local[p.page.href + '#s-' + s[0].replace('.', '-')] = sid;
        sec.appendChild(el('h3', {id:sid, tabindex:'-1', 'class':'booklet-section'}, s[1]));
        var box = el('div'); box.innerHTML = s[2]; sec.appendChild(box);
      });
      var whole = el('p', {'class':'booklet-whole'}); whole.appendChild(el('a', {href:root + p.page.href}, 'The whole ' + p.name + ' page')); sec.appendChild(whole);
      body.appendChild(sec);
    });
    if(rnn && !wholes.length){
      var lr = el('li'); lr.appendChild(el('a', {href:root + 'native-nations/index.html'}, 'Resources for Native Nations')); ol.appendChild(lr);
    }
    if(guides.length){
      var lg = el('li'); lg.appendChild(el('a', {href:'#part-guides'}, 'Basic Legal Concepts guides')); ol.appendChild(lg);
      var gs = el('section', {'class':'booklet-part', 'aria-labelledby':'part-guides'});
      gs.appendChild(el('h2', {id:'part-guides', tabindex:'-1'}, 'Basic Legal Concepts guides'));
      var ug = el('ul');
      if(full){
        guides.forEach(function(g, i){
          var part = got[g.href], gid = 'guide-' + (i + 1);
          if(!part){ failed.push(g.title); return; }
          local[g.href] = gid; inFull++;
          var li = el('li'); li.appendChild(el('a', {href:'#' + gid}, part.title)); ug.appendChild(li);
          var art = el('article', {'class':'booklet-guide', 'aria-labelledby':gid});
          art.appendChild(el('h3', {id:gid, tabindex:'-1', 'class':'booklet-section'}, part.title));
          if(part.checked) art.appendChild(el('p', {'class':'checked'}, part.checked));
          var box = el('div'); box.innerHTML = part.html; art.appendChild(box);
          var own = el('p', {'class':'booklet-whole'}); own.appendChild(el('a', {href:root + g.href}, 'This guide on its own page')); art.appendChild(own);
          gs.appendChild(art);
        });
        lg.appendChild(ug);
      } else {
        guides.forEach(function(g){ var li = el('li'); li.appendChild(el('a', {href:root + g.href}, g.title)); ug.appendChild(li); });
        gs.appendChild(el('p', {}, 'This version lists the guides by title.'));
        gs.appendChild(ug);
        var more = el('p', {'class':'booklet-one'}); more.appendChild(el('a', {href:version(true)}, 'The booklet with the guides in full')); gs.appendChild(more);
      }
      body.appendChild(gs);
    }
    if(empty.length) top.appendChild(el('p', {}, 'No entries in the sections chosen: ' + listOf(empty) + '.'));
    if(failed.length) top.appendChild(el('p', {}, 'These parts could not be loaded: ' + listOf(failed) + '. Reloading the page may help.'));
    /* A link to a section that is in the booklet stays in the booklet. */
    Array.prototype.forEach.call(body.querySelectorAll('a[href]'), function(a){
      var h = a.getAttribute('href');
      if(/^([a-z][a-z0-9+.-]*:|#)/i.test(h)) return;
      var cut = h.indexOf('#'), page = cut < 0 ? h : h.slice(0, cut), frag = cut < 0 ? '' : h.slice(cut + 1);
      if(local[h]) a.setAttribute('href', '#' + local[h]);
      else if(frag && local[page] && /^guide-/.test(local[page]) && document.getElementById(frag)) a.setAttribute('href', '#' + frag);
      else a.setAttribute('href', root + h);
    });
    var shown = pages.filter(function(p){ return got[p.page.href]; }).length;
    function n(k, one, many){ return k === 1 ? '1 ' + one : k + ' ' + many; }
    var has = [];
    if(wholeIn) has.push(n(wholeIn, 'page', 'pages') + ' from Resources for Native Nations');
    if(shown) has.push(n(shown, 'directory page', 'directory pages'));
    if(full) has.push(n(inFull, 'guide', 'guides') + ' in full'); else if(guides.length) has.push('a list of ' + n(guides.length, 'guide', 'guides'));
    say('The booklet has ' + (listOf(has) || 'no pages') + '.');
  }

  /* A link to a place on this page moves there without changing the address, so the choices stay in it. */
  document.addEventListener('click', function(e){
    var a = e.target.closest ? e.target.closest('a[href^="#"]') : null; if(!a) return;
    var target = document.getElementById(a.getAttribute('href').slice(1)); if(!target) return;
    e.preventDefault();
    if(!target.hasAttribute('tabindex')) target.setAttribute('tabindex', '-1');
    target.scrollIntoView(); target.focus({preventScroll:true});
  });
})();
