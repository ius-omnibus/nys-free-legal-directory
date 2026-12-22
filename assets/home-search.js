/* Home page search box: the words are handed to the search page without going into the address (state.js). */
(function(){
  var form = document.getElementById('home-search'); if(!form) return;
  form.addEventListener('submit', function(e){
    e.preventDefault();
    var q = document.getElementById('hq').value.trim();
    STATE.go('search.html', q ? 'q=' + encodeURIComponent(q) : '');
  });
})();
