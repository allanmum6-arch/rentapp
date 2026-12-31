(function(){
var D=document,K=D.body.dataset.csrf,dirty=false,busy=0,m=D.getElementById('mb');
if(m)m.onclick=function(){var o=D.querySelector('.menu').classList.toggle('on');m.setAttribute('aria-expanded',o)};
var F=D.querySelector('form.ed .sv')&&D.querySelector('form.ed'),un=D.getElementById('un');
function touch(){dirty=true;if(un)un.hidden=false}
if(F){F.addEventListener('input',touch);F.addEventListener('change',touch);
  F.addEventListener('submit',function(e){if(busy){e.preventDefault();alertIn('Wait until the file is in, then save.');return}if(F.dataset.sent){e.preventDefault();return}F.dataset.sent=1;dirty=false;setTimeout(function(){delete F.dataset.sent},9000)});
  addEventListener('beforeunload',function(e){if(dirty)e.preventDefault()});
  if(D.querySelector('.flash.bad'))touch()}
function alertIn(t){if(un){un.hidden=false;un.textContent=t}}
// lists: number, move, remove, add
function count(l){var n=l.dataset.one,L=l.querySelectorAll(':scope>ol>li');L.forEach(function(x,i){x.querySelector('.ih b').textContent=n.charAt(0).toUpperCase()+n.slice(1)+' '+(i+1);x.querySelector('[data-do=up]').disabled=!i;x.querySelector('[data-do=down]').disabled=i==L.length-1})}
var N=500000;
D.querySelectorAll('.ls').forEach(function(l){count(l);
  l.addEventListener('click',function(e){var b=e.target.closest('button');if(!b||!l.contains(b))return;var x=b.closest('.it'),d=b.dataset.do;
    if(b.classList.contains('add')){var c=l.querySelector('template').content.cloneNode(true);
      c.querySelectorAll('[id]').forEach(function(q){var o=q.id,w='f'+(++N);c.querySelectorAll('[for="'+o+'"]').forEach(function(z){z.htmlFor=w});c.querySelectorAll('[aria-labelledby="'+o+'"]').forEach(function(z){z.setAttribute('aria-labelledby',w)});q.id=w});
      l.querySelector('ol').appendChild(c);count(l);touch();var y=l.querySelector('ol>li:last-child');y.scrollIntoView({block:'nearest'});y.querySelector('input:not([type=hidden]),textarea').focus()}
    else if(d=='up'&&x.previousElementSibling){x.parentNode.insertBefore(x,x.previousElementSibling);count(l);touch();b.disabled||b.focus()}
    else if(d=='down'&&x.nextElementSibling){x.parentNode.insertBefore(x.nextElementSibling,x);count(l);touch();b.disabled||b.focus()}
    else if(d=='del'){x.remove();count(l);touch()}})});
// pictures: made smaller on this device, which also takes out the place where they were taken
function shrink(f,most,png){return new Promise(function(ok,no){var i=new Image,u=URL.createObjectURL(f);i.onerror=function(){URL.revokeObjectURL(u);no('This picture cannot be opened here. Choose a JPG or PNG.')};
  i.onload=function(){var k=Math.min(1,most/Math.max(i.naturalWidth,i.naturalHeight)),c=D.createElement('canvas');c.width=Math.max(1,Math.round(i.naturalWidth*k));c.height=Math.max(1,Math.round(i.naturalHeight*k));var x=c.getContext('2d');if(!png){x.fillStyle='#fff';x.fillRect(0,0,c.width,c.height)}x.drawImage(i,0,0,c.width,c.height);URL.revokeObjectURL(u);
    c.toBlob(function(b){b?ok(b):no('This picture is too large for this device.')},png?'image/png':'image/jpeg',.85)};i.src=u})}
function post(u,b,say){return new Promise(function(ok,no){var r=new XMLHttpRequest;r.open('POST',u);r.setRequestHeader('X-CSRF',K);r.setRequestHeader('Content-Type','application/octet-stream');r.upload.onprogress=function(e){if(e.lengthComputable)say('Sending, '+Math.round(e.loaded/e.total*100)+'%')};
  r.onload=function(){var j={};try{j=JSON.parse(r.responseText)}catch(e){}r.status==200?ok(j):no(j.error||'That did not work. Try again.')};r.onerror=function(){no('No connection. Try again.')};r.send(b)})}
D.addEventListener('change',function(e){var i=e.target,w=i.closest&&i.closest('.up');if(!w||i.type!='file'||!i.files[0])return;
  var f=i.files[0],k=w.dataset.kind,s=w.querySelector('.st'),say=function(t,b){s.textContent=t;s.className='st'+(b?' bad':'')},h=w.querySelector('input[type=hidden]');busy++;say('Getting it ready');
  (k=='pdf'?Promise.resolve(f):shrink(f,k=='logo'?700:1800,k=='logo'||f.type=='image/png'&&f.size<400000)).then(function(b){return post('/admin/upload?kind='+(k=='pdf'?'pdf':'img'),b,say)}).then(function(j){
    h.value=j.file;var v=w.querySelector('.pv');v.textContent='';var x;if(k=='pdf'){x=D.createElement('a');x.href='/media/'+j.file;x.target='_blank';x.textContent='Open the file'}else{x=new Image;x.src='/media/'+j.file;x.alt=''}v.appendChild(x);w.querySelector('.rm').hidden=false;say('In. Tap Save to use it.');touch()})
  .catch(function(t){say(typeof t=='string'?t:'That did not work. Try again.',true)}).then(function(){busy--;i.value=''})});
D.addEventListener('click',function(e){var b=e.target.closest&&e.target.closest('.rm');if(b){var w=b.closest('.up');w.querySelector('input[type=hidden]').value='';w.querySelector('.pv').textContent='';b.hidden=true;w.querySelector('.st').textContent='Taken off. Tap Save.';touch()}});
// buttons that cannot be undone ask once more, on the button itself
D.addEventListener('click',function(e){var b=e.target.closest&&e.target.closest('[data-sure]');if(!b||b.dataset.asked)return;e.preventDefault();var t=b.textContent;b.dataset.asked=1;b.textContent='Tap again: '+b.dataset.sure;setTimeout(function(){delete b.dataset.asked;b.textContent=t},6000)},true);
var R=D.getElementById('rs');if(R)R.addEventListener('submit',function(e){e.preventDefault();var f=D.getElementById('rf').files[0],s=R.querySelector('.st'),say=function(t,b){s.textContent=t;s.className='st'+(b?' bad':'')};if(!f)return say('Choose the backup file first.',true);say('Sending');post('/admin/restore',f,say).then(function(j){say(j.ok)}).catch(function(t){say(t,true)})});
})();
