/* Site search: word matching over the records in search-data.js, with OR, NOT, parentheses, phrases and
   name:, text: and page: before a word. The Advanced search boxes only write a search line; one reader
   of lines does all the matching. */
(function(){
  var root=document.documentElement.getAttribute('data-root')||'';
  var version=(document.currentScript.getAttribute('src').match(/\?.*/) || [''])[0];
  var form=document.getElementById('search'); if(!form) return;
  var qIn=document.getElementById('q'), scopeIn=document.getElementById('scope');
  var adv=document.getElementById('adv'), wholeIn=document.getElementById('whole'), fieldIn=document.getElementById('field');
  var advIn={all:document.getElementById('a-all'),phrase:document.getElementById('a-phrase'),any:document.getElementById('a-any'),none:document.getElementById('a-none'),page:document.getElementById('a-page')};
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
    var s=document.createElement('script'); s.src=root+'assets/search-data.js'+version;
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
  /* Accented letters count as plain ones; each stays one letter long, so places in the text don't move. */
  function norm(s){return s.replace(/[\u00C0-\u024F]/g,function(c){return c.normalize('NFD').charAt(0);}).toLowerCase().replace(/[‘’]/g,"'").replace(/[“”]/g,'"');}
  function el(tag,attrs,text){var e=document.createElement(tag);for(var k in attrs)e.setAttribute(k,attrs[k]);if(text!=null)e.textContent=text;return e;}
  /* For each record: its name, the page line under the name, its text, the page with its section (a part
     of a guide is itself a section, so its heading counts there), and the text without the name it begins with. */
  function prepare(){ if(low) return; low=D.recs.map(function(r){return [norm(r[2]),norm(r[3]),norm(r[4]),norm(D.pages[r[0]][1]+' · '+r[3]+(r[7]?' · '+r[2]:'')),norm(r[4].slice(r[6]||0))];}); }
  /* Only the words looked for in this part of a result (its name or its text) are marked there. `skip` is
     how much of the text is the result's own name, which a word looked for in the text alone passes over. */
  function marked(text,part,skip){
    var frag=document.createDocumentFragment(), l=norm(text), i=0;
    while(i<text.length){
      var best=-1,len=0;
      terms.forEach(function(t){ if(t.f&&t.f!==part) return; var f=find(l,t,t.f==='text'?Math.max(i,skip||0):i); if(f&&(best<0||f[0]<best)){best=f[0];len=f[1];}});
      if(best<0){frag.appendChild(document.createTextNode(text.slice(i)));break;}
      frag.appendChild(document.createTextNode(text.slice(i,best)));
      frag.appendChild(el('mark',{},text.slice(best,best+len)));
      i=best+len;
    }
    return frag;
  }
  /* The piece of a result's text shown under it: [the piece, how much of its start is the result's name]. */
  function snippet(text,off){
    var l=norm(text), p=-1;
    terms.forEach(function(t){ if(t.f&&t.f!=='text') return; var f=find(l,t,t.f==='text'?off:0); if(f&&(p<0||f[0]<p))p=f[0];});
    if(p<0)p=0;
    var a=Math.max(0,p-90), b=Math.min(text.length,p+210);
    if(a>0){var s=text.indexOf(' ',a); if(s>=0&&s<p)a=s+1;}
    if(b<text.length){var e=text.lastIndexOf(' ',b); if(e>p)b=e;}
    return [(a>0?'… ':'')+text.slice(a,b)+(b<text.length?' …':''), a>0?Math.max(0,off-a+2):off];
  }
  /* ---- reading a search line ----
     A line is words and "phrases" joined by AND (or nothing), OR and NOT, in capitals, with parentheses.
     A hyphen straight before a word or phrase means NOT. name:, text: or page: straight before a word or
     phrase says where to look for it (section: is read as page:). A line that cannot be read strictly is
     read as generously as it can be: a missing parenthesis is closed, an operator left hanging is dropped. */
  var FIELD=/^(name|text|page|section):(.*)$/i;
  function tokens(line){
    var out=[], m, re=/"([^"]*)"|(\()|(\))|([^\s()"]+)/g, field=null;
    function which(s){ s=s.toLowerCase(); return s==='section'?'page':s; }
    function word(w,quote){
      var f=FIELD.exec(w);
      if(f&&f[2]) out.push({t:'term',v:f[2],f:which(f[1])});
      else if(f&&quote) field=which(f[1]);
      else out.push({t:'term',v:w});
    }
    while((m=re.exec(line))){
      var quote=line.charAt(re.lastIndex)==='"';
      if(m[1]!=null){ if(m[1].trim()) out.push({t:'term',v:m[1].trim(),f:field}); field=null; }
      else if(m[2]) out.push({t:'('});
      else if(m[3]) out.push({t:')'});
      else if(m[4]==='OR'||m[4]==='AND'||m[4]==='NOT') out.push({t:m[4]});
      else if(m[4].charAt(0)==='-'&&m[4].length>1){ out.push({t:'NOT'}); word(m[4].slice(1),quote); }
      else if(m[4]==='-'&&quote) out.push({t:'NOT'});
      else word(m[4],quote);
    }
    return out;
  }
  function parse(line){
    var tk=tokens(line.replace(/[“”]/g,'"')), i=0;
    function peek(){ return tk[i]?tk[i].t:null; }
    function atom(){
      var k=tk[i];
      if(!k) return null;
      if(k.t==='('){ i++; var e=or(); if(peek()===')') i++; return e; }
      if(k.t==='term'){ i++; return term(k); }
      return null;
    }
    function not(){
      if(peek()==='NOT'){ i++; var a=not(); return a?{t:'not',a:a}:null; }
      return atom();
    }
    function and(){
      var kids=[];
      for(;;){
        while(peek()==='AND') i++;
        var p=peek(); if(p===null||p===')'||p==='OR') break;
        var n=not(); if(n) kids.push(n);
      }
      return kids.length===0?null:kids.length===1?kids[0]:{t:'and',kids:kids};
    }
    function or(){
      var kids=[], n=and(); if(n) kids.push(n);
      while(peek()==='OR'){ i++; n=and(); if(n) kids.push(n); }
      return kids.length===0?null:kids.length===1?kids[0]:{t:'or',kids:kids};
    }
    var tree=or();
    /* Anything left over, such as a stray closing parenthesis, is skipped and the rest joined on. */
    while(i<tk.length){ if(peek()===')'){ i++; continue; } var rest=or(); if(!rest){ i++; continue; } tree=tree?{t:'and',kids:[tree,rest]}:rest; }
    return tree;
  }
  /* One word or phrase, ready to look for. With whole words asked for, it must begin and end at the edge
     of a word; a star at its end lets the word go on (evict* finds eviction). */
  function term(k){
    var v=norm(k.v), star=/\*$/.test(v); if(star) v=v.replace(/\*+$/,'');
    /* f: where the word is looked for (null: name, page line and text); own: the line itself said where. */
    var t={v:v,re:null,f:k.f||(fieldIn&&fieldIn.value)||null,own:!!k.f};
    if(v&&wholeIn&&wholeIn.checked){
      var esc=v.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
      try{ t.re=new RegExp('(^|[^\\p{L}\\p{N}])('+esc+(star?'[\\p{L}\\p{N}]*)':')(?![\\p{L}\\p{N}])'),'gu'); }catch(e){ t.re=null; }
    }
    return v?{t:'term',w:t}:null;
  }
  /* Where a word is in a text, from a given place on: [start, length], or null. */
  function find(text,t,from){
    if(!t.re){ var p=text.indexOf(t.v,from); return p<0?null:[p,t.v.length]; }
    t.re.lastIndex=Math.max(0,from-1);
    for(var m;(m=t.re.exec(text));){
      var s=m.index+m[1].length;
      if(s>=from) return [s,m[2].length];
      t.re.lastIndex=m.index+1;
    }
    return null;
  }
  /* How well a record fits a line: -1 if it does not, otherwise a score. A name counts most. */
  function fit(n,L){
    if(n.t==='term'){
      var w=n.w, f=w.f;
      if(f==='page') return find(L[3],w,0)?0:-1;
      var inT=f!=='text'&&!!find(L[0],w,0), inH=!f&&!!find(L[1],w,0), inX=f!=='name'&&!!find(f==='text'?L[4]:L[2],w,0);
      return inT||inH||inX?(inT?12:0)+(inH?4:0)+(inX?1:0):-1;
    }
    if(n.t==='not') return fit(n.a,L)>=0?-1:0;
    var sum=0, any=false, k, s;
    for(k=0;k<n.kids.length;k++){
      s=fit(n.kids[k],L);
      if(s>=0){ sum+=s; any=true; } else if(n.t==='and') return -1;
    }
    return any?sum:-1;
  }
  /* The words to mark in the results: those the line asks for, not those it rules out. */
  function wanted(n,list){
    if(!n||n.t==='not') return list;
    if(n.t==='term') list.push(n.w); else n.kids.forEach(function(k){ wanted(k,list); });
    return list;
  }
  function plain(n){ return n.t==='term'?!n.w.own:(n.t==='and'&&n.kids.every(function(k){ return k.t==='term'&&!k.w.own; })); }
  function run(){
    out.innerHTML=''; shown=0; hits=[];
    var typed=qIn.value.trim(), q=norm(typed);
    if(!q){say('');return;}
    prepare();
    var tree=parse(typed), field=(fieldIn&&fieldIn.value)||'', whole=!!(wholeIn&&wholeIn.checked);
    if(!tree){ say('The search line has no word to look for.'); return; }
    /* A line of plain words is also tried as one phrase, which lifts the closest results. */
    var simple=plain(tree), phrase=simple?q.replace(/"/g,''):'';
    terms=wanted(tree,[]);
    var scope=scopeIn.value;
    for(var i=0;i<low.length;i++){
      var r=D.recs[i]; if(scope&&r[5]!==scope) continue;
      var L=low[i], score=fit(tree,L);
      if(score<0) continue;
      if(simple){
        if(field!=='text'){
          if(L[0]===phrase) score+=40; else if(L[0].indexOf(phrase)>=0) score+=15;
          if(r[5]==='Glossary'&&L[0].indexOf(phrase)===0) score+=10;
        }
        if(terms.length>1&&field!=='name'&&(field==='text'?L[4]:L[2]).indexOf(phrase)>=0) score+=6;
      }
      hits.push([score,i]);
    }
    hits.sort(function(a,b){return b[0]-a[0]||a[1]-b[1];});
    var places=[], seen={};
    if(F&&!scope&&simple){ F.places.forEach(function(p){ if(placeMatch(p,phrase)&&!seen[p.county]){seen[p.county]=1;places.push(p);} }); }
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
    if(n===0){ out.appendChild(el('p',{},whole?'With whole words only checked, each word must match a whole word. Without it, part of a word is enough.':'The search matches words, or parts of words, exactly as typed. Unless OR stands between them, every word typed must be in the same entry or the same part of a guide.')); }
    var list=el('ol',{'class':'results'}); out.appendChild(list);
    var more=el('button',{type:'button'},'Show more results');
    function page(e){
      var first=null;
      hits.slice(shown,shown+STEP).forEach(function(h){
        var r=D.recs[h[1]], pg=D.pages[r[0]];
        var li=el('li',{'class':'search-hit'});
        var a=el('a',{href:root+pg[0]+(r[1]?'#'+r[1]:'')}); a.appendChild(marked(r[2],'name')); li.appendChild(a);
        li.appendChild(el('div',{'class':'where'},r[5]+(r[3]?' · '+r[3]:(pg[1]!==r[2]?' · '+pg[1]:''))));
        var s=el('div',{'class':'snip'}); var sn=snippet(r[4],r[6]||0); s.appendChild(marked(sn[0],'text',sn[1])); li.appendChild(s);
        list.appendChild(li); if(!first) first=a;
      });
      shown=Math.min(shown+STEP,hits.length); more.hidden=shown>=hits.length;
      /* After "Show more results", reading carries on from the first new result. */
      if(e&&first){ first.focus(); say('Showing '+shown+' of '+n+' results.',true); }
    }
    page(); out.appendChild(more); more.addEventListener('click',page);
    say((n===0?'No results':n===1?'1 result':n+' results')+(places.length?' and '+(places.length===1?'1 county page':Math.min(places.length,8)+' county pages'):'')+' for '+shownQ+'.',true);
    /* The words are kept with this page in the tab's history, not in the address (state.js). */
    var u=new URLSearchParams(); u.set('q',qIn.value.trim()); if(scope)u.set('in',scope); if(whole)u.set('w','1'); if(field)u.set('f',field);
    STATE.set(u.toString());
    out.appendChild(STATE.copier(u.toString(),'this search'));
  }
  var below=false;
  function start(){ if(qIn.value.trim()) withData(function(){ run(); if(below){ below=false; if(out.firstChild) out.scrollIntoView(); } }); else { below=false; run(); } }
  var qs=new URLSearchParams(STATE.get());
  if(qs.get('in'))scopeIn.value=qs.get('in');
  if(wholeIn&&qs.get('w')==='1')wholeIn.checked=true;
  if(fieldIn&&(qs.get('f')==='name'||qs.get('f')==='text'))fieldIn.value=qs.get('f');
  if(adv&&((wholeIn&&wholeIn.checked)||(fieldIn&&fieldIn.value)))adv.open=true;
  /* ---- Advanced search: boxes that write the search line ---- */
  function words(s){ var o=[], m, re=/"[^"]+"|[^\s"]+/g; s=s.replace(/[“”]/g,'"'); while((m=re.exec(s))) o.push(m[0]); return o; }
  /* A word typed in a box is a word to look for, so one the line would read as an operator, or one with a
     hyphen in front or a parenthesis in it, goes into the line inside quotation marks. */
  function lit(w){ return w.charAt(0)!=='"'&&(/^(OR|AND|NOT)$/.test(w)||w.charAt(0)==='-'||/[()]/.test(w))?'"'+w+'"':w; }
  function compose(){
    var parts=words(advIn.all.value).map(lit), ph=advIn.phrase.value.replace(/["“”]/g,'').trim(), any=words(advIn.any.value).map(lit), none=words(advIn.none.value).map(lit);
    if(ph) parts.push('"'+ph+'"');
    if(any.length===1) parts.push(any[0]); else if(any.length>1) parts.push('('+any.join(' OR ')+')');
    none.forEach(function(w){ parts.push('NOT '+w); });
    var pg=advIn.page.value.replace(/["“”]/g,'').trim();
    if(pg) parts.push(/[\s()]/.test(pg)?'page:"'+pg+'"':'page:'+pg);
    return parts.join(' ');
  }
  var BOXES=['all','phrase','any','none','page'];
  function filled(){ return BOXES.some(function(k){ return advIn[k].value.trim(); }); }
  if(adv){
    /* The results are below the panel, so the page moves to them once they are there. */
    document.getElementById('a-go').addEventListener('click',function(){ if(filled()) qIn.value=compose(); below=true; start(); });
    document.getElementById('a-clear').addEventListener('click',function(){ BOXES.forEach(function(k){ advIn[k].value=''; }); advIn.all.focus(); });
  }
  if(qs.get('q')){qIn.value=qs.get('q');start();}
  form.addEventListener('submit',function(e){
    e.preventDefault();
    /* Enter in one of the Advanced boxes writes the line first, as its button does. */
    if(adv&&adv.contains(document.activeElement)){ if(filled()) qIn.value=compose(); below=true; }
    start();
  });
})();
