/* Quick exit: leaves the site at once. The weather page takes this page's place in the tab's history,
   so the Back button does not return to it. Pages opened earlier stay in the browser's own history. */
(function(){
  var a = document.getElementById('quick-exit'); if(!a) return;
  a.addEventListener('click', function(e){
    e.preventDefault();
    location.replace(a.href);
  });
})();
