/* Finder: points from a place and an issue to pages of the directory. It gives no advice. */
(function(){
  var root = document.documentElement.getAttribute('data-root') || '';
  var form = document.getElementById('finder');
  if(!form) return;
  var out = document.getElementById('finder-results');
  var placeIn = document.getElementById('place');
  var issueIn = document.getElementById('issue');
  var list = document.getElementById('places');
  var data;
  function el(tag, attrs, text){var e=document.createElement(tag);for(var k in attrs)e.setAttribute(k,attrs[k]);if(text)e.textContent=text;return e;}
  function link(href,label){var li=el('li');li.appendChild(el('a',{href:root+href},label));return li;}
  (function(d){
    data=d;
    d.places.forEach(function(p){list.appendChild(el('option',{value:p.label}));});
    d.problems.forEach(function(p,i){issueIn.appendChild(el('option',{value:String(i)},p.label));});
    var q=new URLSearchParams(location.search);
    if(q.get('place'))placeIn.value=q.get('place');
    if(q.get('issue'))issueIn.value=q.get('issue');
    if(q.get('place')||q.get('issue'))show();
  })(window.FINDER_DATA);
  function findPlace(v){
    v=(v||'').trim().toLowerCase(); if(!v) return null;
    var hit=null;
    data.places.forEach(function(p){ if(!hit && p.label.toLowerCase()===v) hit=p; });
    if(!hit) data.places.forEach(function(p){ if(!hit && p.name.toLowerCase()===v) hit=p; });
    return hit;
  }
  function show(){
    out.innerHTML='';
    var place=findPlace(placeIn.value);
    var prob=issueIn.value===''?null:data.problems[+issueIn.value];
    if(placeIn.value.trim() && !place){
      out.appendChild(el('p',{},'No county, city, town or village by that name is in the list. The list of counties is on the Directory page.'));
      out.appendChild(link('directory/index.html','Directory: all counties'));
      return;
    }
    var h=el('h2',{},'Pages found');out.appendChild(h);
    var c=place?data.counties[place.county]:null;
    if(place){
      out.appendChild(el('h3',{},place.county));
      var ul=el('ul');ul.appendChild(link(c.href,place.county+': the county page'));
      if(place.kind!=='county' && place.county.indexOf(place.name)!==0) ul.appendChild(el('li',{},place.name+' is in '+place.county+'.'));
      out.appendChild(ul);
      out.appendChild(el('p',{},'For help with a court case, the directory uses the page for the county where the court is, which may not be the county where the person lives.'));
    }
    function sectionItem(code){
      if(code==='RNN'){ var r=el('li'); r.appendChild(el('a',{href:root+'native-nations/index.html'},'Resources for Native Nations')); return r; }
      var s=data.sections[code]; if(!s) return null;
      var li=el('li'); li.appendChild(el('strong',{},code+' '+s.label+': '));
      var any=false;
      function add(href,label){ if(any) li.appendChild(document.createTextNode(' · ')); li.appendChild(el('a',{href:root+href},label)); any=true; }
      if(c && c.sections.indexOf(code)>=0) add(c.href+'#s-'+code.replace('.','-'), place.county);
      if(data.statewide.sections.indexOf(code)>=0) add(data.statewide.href+'#s-'+code.replace('.','-'),'Statewide');
      if(data.national.sections.indexOf(code)>=0) add(data.national.href+'#s-'+code.replace('.','-'),'National Services');
      if(!any) li.appendChild(document.createTextNode(place?'no entries on these pages':'no statewide or national entries'));
      return li;
    }
    if(prob){
      out.appendChild(el('h3',{},'Directory sections for: '+prob.label));
      out.appendChild(el('p',{},'In the order the directory gives them.'));
      var ol=el('ol');
      prob.sections.forEach(function(code){var li=sectionItem(code); if(li) ol.appendChild(li);});
      out.appendChild(ol);
      prob.alt.forEach(function(row){
        out.appendChild(el('p',{},'Another way in, also in order:'));
        var ol2=el('ol'); row.forEach(function(code){var li=sectionItem(code); if(li) ol2.appendChild(li);}); out.appendChild(ol2);
      });
      if(prob.guides.length){
        out.appendChild(el('h3',{},'Basic Legal Concepts guides'));
        var ul3=el('ul');prob.guides.forEach(function(g){ul3.appendChild(link(g.href,g.title));});
        out.appendChild(ul3);
      }
    } else if(place){
      out.appendChild(el('p',{},'With a problem picked as well, the finder lists the sections to look in.'));
    }
    if(!place && !prob) out.appendChild(el('p',{},'No place or problem is chosen yet.'));
    out.setAttribute('tabindex','-1'); out.focus();
    var q=new URLSearchParams();if(placeIn.value.trim())q.set('place',placeIn.value.trim());if(issueIn.value!=='')q.set('issue',issueIn.value);
    history.replaceState(null,'','?'+q.toString());
  }
  form.addEventListener('submit',function(e){e.preventDefault();show();});
})();
