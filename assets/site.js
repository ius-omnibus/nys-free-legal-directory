/* Quick exit: leaves the site at once, by its button or the Esc key. The weather page takes this page's place in
   the tab's history, so the Back button does not return to it. Pages opened earlier stay in the browser's own
   history, without any choices made on them (state.js). */
(function(){
  var a = document.getElementById('quick-exit'); if(!a) return;
  function leave(){
    if(window.STATE) STATE.leave();
    /* The page goes blank first, for a slow connection. */
    document.body.hidden = true; document.title = 'Weather';
    location.replace(a.href);
  }
  a.addEventListener('click', function(e){ e.preventDefault(); leave(); });
  /* Esc first closes an open list a reader is moving through (the finder's list of places says so). */
  document.addEventListener('keydown', function(e){
    /* The key's own action, which stops a page that is loading, would stop the weather page too. */
    if(e.key === 'Escape' && !e.defaultPrevented && !e.isComposing){ e.preventDefault(); leave(); }
  });
  window.addEventListener('pageshow', function(){ document.body.hidden = false; });
})();
