/* The choices a reader makes (a place, a problem, search words) stay out of the address bar and so out of the
   browser's list of pages. They are kept in this tab only: with the page's place in the tab's history, so that
   Back works, and for a moment in the tab's own storage while one page hands them to the next. Quick exit
   clears them.

   A link that carries choices has them after the # (booklet.html#p=eviction&s=2.1). An ordinary click hands them
   over without that part; a link opened in a new tab, or one made with "Copy a link", arrives with it, and the
   page takes it out of the address at once. A # with a plain name (#s-2-1) is a place on a page and is left alone,
   except on a link marked data-quiet, whose place is handed over the same way. */
window.STATE = (function(){
  var HAND = 'handoff', LEFT = 'left', now = Date.now();
  function read(key){ try { return sessionStorage.getItem(key); } catch(e){ return null; } }
  function write(key, value){ try { if(value === null) sessionStorage.removeItem(key); else sessionStorage.setItem(key, value); return true; } catch(e){ return false; } }
  function choices(hash){ return /^#[^#]*=/.test(hash); }
  function plain(){ return location.pathname; }
  function put(qs, at){ history.replaceState(qs || at ? {q:qs || '', at:at || '', t:Date.now()} : null, '', plain()); }

  /* What this page was opened with. */
  var given = '', at = '', left = +read(LEFT) || 0;
  (function(){
    var old = history.state, hand = null;
    try { hand = JSON.parse(read(HAND)); } catch(e){}
    write(HAND, null);
    if(choices(location.hash)){ given = location.hash.slice(1); put(given); }
    else if(location.search.length > 1){ given = location.search.slice(1); put(given); }
    else if(hand && hand.to === plain()){ given = hand.q || ''; at = hand.at || ''; put(given, at); }
    else if(old && typeof old.q === 'string'){ if(old.t > left){ given = old.q; } else put(''); }
  })();

  /* Goes to a page of this site with choices, or to a place on it, that the address does not show. */
  function go(url, qs, place){
    var to = new URL(url, location.href);
    if(location.protocol === 'file:' || !write(HAND, JSON.stringify({to:to.pathname, q:qs || '', at:place || ''}))){
      location.href = to.pathname + (qs ? '#' + qs : place ? '#' + place : ''); return;
    }
    if(to.pathname === plain()){ history.pushState(null, '', plain()); location.reload(); }
    else location.href = to.pathname;
  }
  document.addEventListener('click', function(e){
    if(e.defaultPrevented || e.button || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    var a = e.target.closest ? e.target.closest('a[href*="#"]') : null;
    if(!a || a.target || a.origin !== location.origin && location.protocol !== 'file:') return;
    if(choices(a.hash)){ e.preventDefault(); go(a.href, a.hash.slice(1)); }
    else if(a.hasAttribute('data-quiet') && a.pathname !== plain()){ e.preventDefault(); go(a.href, '', a.hash.slice(1)); }
  });
  /* Another link with choices pasted over this page makes the page again. */
  window.addEventListener('hashchange', function(){ if(choices(location.hash)) location.reload(); });
  /* Back or Forward between two versions of one page (the booklet with and without its guides). */
  window.addEventListener('popstate', function(e){ if(e.state && typeof e.state.q === 'string' && e.state.q !== given) location.reload(); });
  /* A page the browser kept whole and brings back after Quick exit is made again, without its choices. */
  window.addEventListener('pageshow', function(e){ if(e.persisted && (+read(LEFT) || 0) > now){ document.documentElement.hidden = true; location.reload(); } });

  return {
    get: function(){ return given; },
    /* A place on this page that a link asked for. */
    at: function(){ return at; },
    /* The rows of a list (the finder's problems or topics) that a link names, by their short names. A plain number is
       a row of the edition of December 11, 2026, whose links had numbers; "old" gives those rows' names. */
    rows: function(value, list, old){
      var at = {}, out = [];
      list.forEach(function(x, i){ at[x.key] = i; });
      (value || '').split(',').forEach(function(x){
        var i = at[/^\d+$/.test(x) ? old[+x] : x];
        if(i !== undefined && out.indexOf(i) < 0) out.push(i);
      });
      return out;
    },
    set: function(qs){ given = qs; put(qs); },
    go: go,
    leave: function(){ write(HAND, null); write(LEFT, String(Date.now())); try { history.replaceState(null, '', plain()); } catch(e){} },
    /* A button that copies a link holding the choices, with a line that says what the link holds. */
    copier: function(qs, what){
      var box = document.createElement('span'), b = document.createElement('button'), said = document.createElement('span');
      box.className = 'copy-link'; b.type = 'button'; b.className = 'plain'; b.textContent = 'Copy a link to ' + what;
      said.setAttribute('role', 'status');
      function shown(link){
        said.textContent = 'The link, which holds these choices: ';
        var i = document.createElement('input'); i.readOnly = true; i.value = link; i.setAttribute('aria-label', 'Link to ' + what);
        said.appendChild(i); i.focus(); i.select();
      }
      b.addEventListener('click', function(){
        var link = location.href.split('#')[0] + '#' + (typeof qs === 'function' ? qs() : qs);
        if(!navigator.clipboard){ shown(link); return; }
        navigator.clipboard.writeText(link).then(function(){ said.textContent = 'Copied. Anyone who opens the link sees these choices.'; }, function(){ shown(link); });
      });
      box.appendChild(b); box.appendChild(document.createTextNode(' ')); box.appendChild(said);
      return box;
    }
  };
})();
