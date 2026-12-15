/* Site search: plain word matching over the records in search-data.js. */
(function(){
  var root=document.documentElement.getAttribute('data-root')||'';
  var form=document.getElementById('search'); if(!form) return;
  var qIn=document.getElementById('q'), scopeIn=document.getElementById('scope');
  var out=document.getElementById('search-results'), status=document.getElementById('search-status');
  var D=window.SEARCH_DATA, F=window.FINDER_DATA, low=null, shown=0, hits=[], terms=[];
  var loading=false, waiting=[];
  /* Result counts are spoken by a screen reader and already shown in the heading; other messages are shown too. */
  function say(text,spoken){ if(!status) return; status.className=spoken?'sr':''; status.textContent=text; }
  /* The search records are a large file, so they are fetched only when a search is made. */
  function withData(then){
    if(D){then();return;}
    waiting.push(then);
    if(loading) return;
    loading=true; say('Loading the search…');
    var s=document.createElement('script'); s.src=root+'assets/search-data.js';
    s.onload=function(){ D=window.SEARCH_DATA; loading=false; var w=waiting; waiting=[]; w.forEach(function(f){f();}); };
    s.onerror=function(){ loading=false; waiting=[]; say('The search could not be loaded. Reloading the page may help.'); };
    document.head.appendChild(s);
  }
  /* A place name matches as typed, or by the part before the county, as in "Brooklyn (Kings County)". */
  function placeMatch(p,phrase){
    var n=norm(p.name); if(n===phrase) return true;
    var i=n.indexOf(' ('); return i>0&&n.slice(0,i)===phrase;
  }
  var STEP=40;
  function norm(s){return s.toLowerCase().replace(/[‘’]/g,"'").replace(/[“”]/g,'"');}
  function el(tag,attrs,text){var e=document.createElement(tag);for(var k in attrs)e.setAttribute(k,attrs[k]);if(text!=null)e.textContent=text;return e;}
  function prepare(){ if(low) return; low=D.recs.map(function(r){return [norm(r[2]),norm(r[3]),norm(r[4])];}); }
  function marked(text){
    var frag=document.createDocumentFragment(), l=norm(text), i=0;
    while(i<text.length){
      var best=-1,len=0;
      terms.forEach(function(t){var p=l.indexOf(t,i); if(p>=0&&(best<0||p<best)){best=p;len=t.length;}});
      if(best<0){frag.appendChild(document.createTextNode(text.slice(i)));break;}
      frag.appendChild(document.createTextNode(text.slice(i,best)));
      frag.appendChild(el('mark',{},text.slice(best,best+len)));
      i=best+len;
    }
    return frag;
  }
  function snippet(text){
    var l=norm(text), p=-1;
    terms.forEach(function(t){var x=l.indexOf(t); if(x>=0&&(p<0||x<p))p=x;});
    if(p<0)p=0;
    var a=Math.max(0,p-90), b=Math.min(text.length,p+210);
    if(a>0){var s=text.indexOf(' ',a); if(s>=0&&s<p)a=s+1;}
    if(b<text.length){var e=text.lastIndexOf(' ',b); if(e>p)b=e;}
    return (a>0?'… ':'')+text.slice(a,b)+(b<text.length?' …':'');
  }
  function run(){
    out.innerHTML=''; shown=0; hits=[];
    var q=norm(qIn.value.trim());
    if(!q){say('');return;}
    prepare();
    var phrase=q.replace(/"/g,'');
    terms=[]; var m, re=/"([^"]+)"|(\S+)/g;
    while((m=re.exec(q))){var t=(m[1]||m[2]).trim(); if(t)terms.push(t);}
    var scope=scopeIn.value;
    for(var i=0;i<low.length;i++){
      var r=D.recs[i]; if(scope&&r[5]!==scope) continue;
      var L=low[i], score=0, ok=true;
      for(var j=0;j<terms.length;j++){
        var t=terms[j], inT=L[0].indexOf(t)>=0, inH=L[1].indexOf(t)>=0, inX=L[2].indexOf(t)>=0;
        if(!inT&&!inH&&!inX){ok=false;break;}
        score+=(inT?12:0)+(inH?4:0)+(inX?1:0);
      }
      if(!ok) continue;
      if(L[0]===phrase) score+=40; else if(L[0].indexOf(phrase)>=0) score+=15;
      if(terms.length>1&&L[2].indexOf(phrase)>=0) score+=6;
      if(r[5]==='Glossary'&&L[0].indexOf(phrase)===0) score+=10;
      hits.push([score,i]);
    }
    hits.sort(function(a,b){return b[0]-a[0]||a[1]-b[1];});
    var places=[], seen={};
    if(F&&!scope){ F.places.forEach(function(p){ if(placeMatch(p,phrase)&&!seen[p.county]){seen[p.county]=1;places.push(p);} }); }
    var n=hits.length, shownQ='“'+qIn.value.trim()+'”';
    if(places.length){
      out.appendChild(el('h2',{},'Places named '+shownQ));
      var ul=el('ul');
      places.slice(0,8).forEach(function(p){
        var li=el('li'); li.appendChild(document.createTextNode(p.kind==='county'?'County page: ':p.name+' is in '));
        li.appendChild(el('a',{href:root+F.counties[p.county].href},p.county)); ul.appendChild(li);
      });
      out.appendChild(ul);
    }
    out.appendChild(el('h2',{},n===0?'No entries or guides have '+shownQ:(n===1?'1 result':n+' results')+' for '+shownQ));
    if(n===0){ out.appendChild(el('p',{},'The search matches words, or parts of words, exactly as typed. Every word typed must be in the same entry or the same part of a guide.')); }
    var list=el('ol',{'class':'results'}); out.appendChild(list);
    var more=el('button',{type:'button'},'Show more results');
    function page(e){
      var first=null;
      hits.slice(shown,shown+STEP).forEach(function(h){
        var r=D.recs[h[1]], pg=D.pages[r[0]];
        var li=el('li',{'class':'search-hit'});
        var a=el('a',{href:root+pg[0]+(r[1]?'#'+r[1]:'')}); a.appendChild(marked(r[2])); li.appendChild(a);
        li.appendChild(el('div',{'class':'where'},r[5]+(r[3]?' · '+r[3]:(pg[1]!==r[2]?' · '+pg[1]:''))));
        var s=el('div',{'class':'snip'}); s.appendChild(marked(snippet(r[4]))); li.appendChild(s);
        list.appendChild(li); if(!first) first=a;
      });
      shown=Math.min(shown+STEP,hits.length); more.hidden=shown>=hits.length;
      /* After "Show more results", reading carries on from the first new result. */
      if(e&&first){ first.focus(); say('Showing '+shown+' of '+n+' results.',true); }
    }
    page(); out.appendChild(more); more.addEventListener('click',page);
    say((n===0?'No results':n===1?'1 result':n+' results')+(places.length?' and '+(places.length===1?'1 county page':Math.min(places.length,8)+' county pages'):'')+' for '+shownQ+'.',true);
    /* The words are kept after the # in the address, which is not sent to the server. */
    var u=new URLSearchParams(); u.set('q',qIn.value.trim()); if(scope)u.set('in',scope);
    history.replaceState(null,'',location.pathname+'#'+u.toString());
  }
  function start(){ if(qIn.value.trim()) withData(run); else run(); }
  var old=location.search.length>1&&location.hash.length<2;
  var qs=new URLSearchParams(old?location.search.slice(1):location.hash.slice(1));
  if(qs.get('in'))scopeIn.value=qs.get('in');
  if(qs.get('q')){qIn.value=qs.get('q');start();}
  else if(old){history.replaceState(null,'',location.pathname);}
  form.addEventListener('submit',function(e){e.preventDefault();start();});
})();
