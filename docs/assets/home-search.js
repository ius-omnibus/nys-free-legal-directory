/* Home page search box: the words go after the # in the address, which is not sent to the server. */
(function(){
  var form = document.getElementById('home-search'); if(!form) return;
  form.addEventListener('submit', function(e){
    e.preventDefault();
    var q = document.getElementById('hq').value.trim();
    location.href = 'search.html' + (q ? '#q=' + encodeURIComponent(q) : '');
  });
})();
