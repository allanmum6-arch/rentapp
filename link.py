"""Bomaly pay links: somebody without a login pays the rent of one house.

A tenant makes a link for a person ("Mum") and can stop it. The code in it is 128 random bits. It opens one page that can only pay in for that
house: no other pages, no other tenants, and the amount owed only when the tenant allows it. The QR code at a gate opens a page where the payer
types the house number, sees part of the name, and gets a link of the same kind that lasts two hours and never shows what is owed."""
from core import *
import views as V,pay as P
CON.executescript("""create table if not exists links(id text primary key,building text not null references buildings(id),tenant text not null,name text not null,show integer not null default 0,kind text not null default 'tenant',exp real,created text,used text,stopped integer default 0);""")
if 'gate' not in [r[1] for r in CON.execute('pragma table_info(buildings)')]:CON.execute("alter table buildings add column gate text default ''")
if 'src' not in [r[1] for r in CON.execute('pragma table_info(codes)')]:CON.execute("alter table codes add column src text default ''")
def live(code):
    """(link, building, engine, tenant) when this link may still be used."""
    l=one('select * from links where id=? and stopped=0',code) if re.fullmatch(r'[\w-]{20,30}',code or '') else None
    if not l or l['exp'] and l['exp']<time.time():return None
    b=one("select b.* from buildings b join clients c on c.id=b.client where b.id=? and c.status!='closed'",l['building'])
    if not b or not opens(b) or l['kind']=='gate' and not b['gate']:return None
    e=eng(b['id']);t=e['DB']['tenants'].get(l['tenant'])
    return (l,b,e,t) if t and not t.get('moveOut') and t.get('moveIn') else None
def make(b,tid,name,show,kind='tenant',exp=None):
    c=''.join(secrets.choice('ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789') for _ in range(24));run('insert into links(id,building,tenant,name,show,kind,exp,created) values(?,?,?,?,?,?,?,?)',c,b['id'],tid,name,int(show),kind,exp,now().isoformat(timespec='seconds'));return c
def mine(bid,tid):return rows("select * from links where building=? and tenant=? and kind='tenant' and stopped=0 order by created desc",bid,tid)
def hide(name):
    """Enough to recognise somebody you know: Br••• M."""
    w=(name or '').split();return (w[0][:2]+'•••'+(' '+w[-1][0]+'.' if len(w)>1 else '')) if w else ''
# ---- pictures ----
def house_art(e,uid,lit):
    L=sorted(e['DB']['units'].items(),key=lambda x:natural(x[1].get('label','')));ids=[k for k,_ in L];i=ids.index(uid) if uid in ids else 0;n=len(ids);a=0
    if n>24:a=max(0,min(i-i%6-6,n-24));n=24
    cols=6 if n>8 else 4 if n>3 else max(n,1);rw=(n+cols-1)//cols;w=350;cw=min(47,290//cols+12);x0=(w-cw*cols)/2;h=rw*42+22;s='<svg viewBox="0 0 350 %d" aria-hidden="true" style="display:block;width:100%%;max-width:420px;height:auto"><rect x="%g" y="8" width="%g" height="%d" rx="12" fill="#174634"/>'%(h,x0-14,cw*cols+28,h)
    for k in range(n):
        me=k+a==i;s+='<rect x="%g" y="%d" width="34" height="28" rx="5" fill="%s"%s/>'%(x0+(k%cols)*cw+(cw-34)/2,24+(k//cols)*42,'#ffd25e' if me and lit else '#2f5c49',' stroke="#ffd25e" stroke-width="2.5"' if me and not lit else '')
    return s+'</svg>'
CSS='<style>.pl{padding-bottom:0}.pl h1{font:700 34px/1.1 Bricolage,Onest,sans-serif;letter-spacing:-.02em;margin:4px 0 0}.pl .art{margin:20px 0 -24px}.big2{font:700 40px/1.1 Bricolage,Onest,sans-serif;letter-spacing:-.02em;margin:2px 0 14px}.pk{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-bottom:4px}.pk button{min-height:60px;border:0;border-radius:14px;background:var(--soft);color:var(--ink);font:inherit;cursor:pointer}.pk button b{display:block}.pk button span{font-size:14px}.pk button.on{background:var(--on);color:#fff}[hidden]{display:none!important}.full2{background:#0d3526;color:#fff;min-height:100dvh;padding:32px 24px 28px;display:flex;flex-direction:column;box-sizing:border-box}.full2 h1{font:700 38px/1.1 Bricolage,Onest,sans-serif;letter-spacing:-.02em;margin:0}.full2 p{color:#b9d3c6;font-size:18px;margin:10px 0 0}.full2>div{width:100%;max-width:420px;margin:0 auto}.ph{width:262px;margin:auto;border-radius:34px 34px 0 0;border:6px solid #24543f;border-bottom:0;background:#174634;padding:40px 14px 34px}.ph>div{background:#fff;color:#10211a;border-radius:14px;padding:18px 16px}.ph u{display:block;text-decoration:none;border-bottom:2px solid #0f7a4c;font-size:26px;letter-spacing:8px;line-height:1.3}.err{color:var(--red);font-weight:600;margin:10px 0 0}@media print{.full2,.noprint,.hero .art{display:none!important}}@media(min-width:900px){.pl.hero{padding-left:max(24px,calc(50% - 296px));padding-right:max(24px,calc(50% - 296px))}main.one{max-width:640px}}</style>'
def shell(title,body):
    return (V.head(title,'pay').replace('</head>','<meta name="robots" content="noindex"><meta property="og:title" content="Pay rent"><meta property="og:description" content="Pay with M-Pesa. No login needed.">'+CSS+'</head>').replace('<body>','')+'<body style="padding-bottom:24px">'+body+'</body></html>')
def gone():
    return V.gate('Link stopped','<div class="box"><h1>This link has stopped</h1><p>Ask the person who sent it for a new one. Nothing was paid.</p></div>')
def who(l,t):return hide(t.get('name')) if l['kind']=='gate' else V.first(t.get('name')) or 'this house'
def pay_page(l,b,e,t):
    with e['LOCK']:
        due=e['bill'](l['tenant'],cur())['due'];uid=t.get('unitId');label=str(e['unit_label'](t));way,no,acc=e['pay_label'](t);on=e['mp_on']();art=house_art(e,uid,l['show'] and due<=.5);name=e['ST']().get('name') or b['name']
    due=int(-(-due//1)) if due>0 else 0;half=int(-(-due//20)*10);show=l['show'];nm=who(l,t);T=terms(b['id']);me=one('select name from clients where id=?',b['client'])['name'] if pays_holder(b,T) else ''
    x='<header class="hero pl"><div class="d">'+E(name)+'</div><h1>Pay rent for '+E(nm)+'</h1><div style="margin-top:6px;font-weight:600">House '+E(label)+'</div><div class="art">'+art+'</div></header><main class="one" id="ask" style="padding-top:24px">'
    head=''
    if show:head='<div class="m" style="font-size:16px">'+('Left to pay now' if due else 'Nothing is owed now')+'</div><div class="big2">'+kes(due)+'</div>'+('' if due else '<p class="m">You can still pay ahead.</p>')
    if on:
        pk=''
        if show and due:pk='<div class="pk" role="group" aria-label="How much"><button type="button" class="on" data-a="%d" aria-pressed="true"><b>All</b><span>%s</span></button><button type="button" data-a="%d" aria-pressed="false"><b>Half</b><span>%s</span></button><button type="button" data-a="" aria-pressed="false"><b>Other</b><span>You choose</span></button></div>'%(due,kes(due),half,kes(half))
        x+='<form class="c" id="f" novalidate>'+head+pk+'<div id="amt"'+(' hidden' if pk else '')+'><label for="a">Amount, KES</label><input id="a" class="num" inputmode="numeric" autocomplete="off" maxlength="9" value="'+(str(due) if pk else '')+'"></div><label for="t">Your M-Pesa number</label><input id="t" class="num" type="tel" autocomplete="tel" maxlength="16" placeholder="07XX XXX XXX"><div class="err" id="er" role="alert" hidden></div><button class="btn y full" style="margin-top:16px;min-height:56px;font-size:18px" id="go">Pay'+(' '+kes(due) if pk else '')+'</button><p class="m" style="margin-bottom:0">M-Pesa asks for your PIN in a pop-up. Never type your PIN on this page.</p></form>'
    elif head:x+='<div class="c">'+head+'</div>'
    if no:x+='<section class="c"><h3 style="margin-bottom:6px">'+('Or pay from the M-Pesa menu' if on else 'How to pay')+'</h3><div class="r"><span class="m">'+E(way)+'</span><b>'+E(no)+'</b></div>'+('<div class="r"><span class="m">Account number</span><b>'+E(acc.split(': ',1)[-1])+'</b></div>' if acc else '')+'</section>'
    x+='<section class="c"><details'+(' open' if not on else '')+'><summary>I have already paid</summary><form id="g" novalidate style="margin-top:12px"><label for="m">Paste the M-Pesa message</label><textarea id="m" rows="3" maxlength="2000" placeholder="TLA1B2C3D4 Confirmed. Ksh… sent to…"></textarea><div class="err" id="ge" role="alert" hidden></div><button class="btn k full" style="margin-top:12px">Send</button></form></details><p id="gk" class="ok b" role="status" hidden></p></section>'
    x+='<p class="m" style="margin:0 4px">The money goes straight to '+(E(me) if me else 'the landlord')+'. Check the business name on the M-Pesa pop-up before you type your PIN.</p></main>'
    # after tapping Pay
    x+='<div class="full2" id="wait" hidden><div style="display:flex;flex-direction:column;flex:1"><h1 tabindex="-1">Check your phone</h1><p>Enter your M-Pesa PIN on the pop-up to pay.</p><div style="flex:1;display:grid;align-items:center;padding:24px 0"><div class="ph" aria-hidden="true"><div>Pay <b id="pa"></b> for house '+E(label)+'<div class="m" style="margin-top:12px;color:#52635a">M-Pesa PIN</div><u>••••</u></div></div></div><div style="display:flex;justify-content:space-between;font-weight:600"><span>Sent to <span id="pt"></span></span><span id="sec">0:00</span></div><button class="btn full" style="margin-top:16px;background:#24543f;color:#fff" id="back">Change the number or amount</button></div></div>'
    x+='<div class="full2" id="bad" hidden><div><h1 id="bt" tabindex="-1">Not paid</h1><p id="bm"></p><button class="btn y full" style="margin-top:24px" id="again">Try again</button></div></div>'
    x+='<div id="done" hidden><header class="hero pl"><div class="d">'+E(name)+', House '+E(label)+'</div><h1 tabindex="-1" id="dh">Paid. Thank you.</h1><div id="dl" style="margin-top:6px;font-weight:600"></div><div class="art">'+house_art(e,uid,True)+'</div></header><main class="one" style="padding-top:24px"><section class="c"><div class="big2" id="da"></div><div class="r"><span class="m">For</span><b>'+E(nm)+', house '+E(label)+'</b></div><div class="r"><span class="m">Receipt</span><b id="dr"></b></div><div class="r" id="dcr"><span class="m">M-Pesa code</span><b id="dc"></b></div><div class="r"><span class="m">When</span><b id="dw"></b></div></section><a class="btn y full noprint" id="ds" target="_blank" rel="noopener">Send the receipt on WhatsApp</a><button class="btn w full noprint" style="margin-top:10px" onclick="print()">Save receipt</button>'+('<p class="m noprint">Keep this link. It works again next month.</p>' if l['kind']=='tenant' else '')+'</main></div>'
    J={'u':'/p/'+l['id'],'to':'%s, house %s, %s'%(name,label,nm)}
    x+='<script>(()=>{const C='+json.dumps(J).replace('<','\\u003c')+r""";const $=i=>document.getElementById(i),fmt=n=>'KES '+Number(n).toLocaleString('en-KE'),see=(...on)=>{['ask','wait','bad','done'].forEach(i=>$(i).hidden=!on.includes(i));document.querySelector('header').hidden=!on.includes('ask');scrollTo(0,0)};
const post=async(p,o)=>{try{const r=await fetch(C.u+p,{method:'POST',headers:{'Content-Type':'application/json','X-T':'1'},body:JSON.stringify(o)});return await r.json()}catch(e){return {error:'No connection. Check your internet and try again.'}}};
const f=$('f');let run=0;if(f){const a=$('a'),go=$('go'),lab=()=>{const n=a.value.replace(/\D/g,'');go.textContent=n?'Pay '+fmt(n):'Pay'};a.addEventListener('input',lab);
f.querySelectorAll('.pk button').forEach(b=>b.addEventListener('click',()=>{f.querySelectorAll('.pk button').forEach(x=>{x.classList.toggle('on',x===b);x.setAttribute('aria-pressed',x===b)});$('amt').hidden=!!b.dataset.a;a.value=b.dataset.a;lab();if(!b.dataset.a)a.focus()}));
const err=m=>{$('er').textContent=m;$('er').hidden=!m};
f.addEventListener('submit',async ev=>{ev.preventDefault();const amount=a.value.replace(/[\s,]/g,''),phone=$('t').value.trim();err('');if(!/^\d+$/.test(amount)||+amount<1)return err('Enter the amount in whole shillings.');if(phone.replace(/\D/g,'').length<9)return err('Enter your M-Pesa number.');
go.disabled=true;go.textContent='Sending…';const j=await post('/pay',{amount:+amount,phone});go.disabled=false;lab();if(!j.id)return err(j.error||'Could not send. Try again.');
const me=++run,t0=Date.now();$('pa').textContent=fmt(amount);$('pt').textContent=phone;see('wait');$('wait').querySelector('h1').focus();
const bad=(t,m)=>{$('bt').textContent=t;$('bm').textContent=m;see('bad');$('bt').focus()};
const tick=setInterval(()=>{const s=Math.floor((Date.now()-t0)/1000);$('sec').textContent=Math.floor(s/60)+':'+String(s%60).padStart(2,'0');if(me!==run)clearInterval(tick)},1000);
const poll=async()=>{if(me!==run)return;let k={};try{k=await(await fetch(C.u+'/s/'+j.id,{cache:'no-store'})).json()}catch(e){}if(me!==run)return;
if(k.st==='paid'){run++;clearInterval(tick);$('da').textContent=fmt(k.amount);$('dr').textContent=k.rno;$('dc').textContent=k.code||'';$('dcr').hidden=!k.code;$('dw').textContent=k.when;$('dl').textContent=k.line||'';$('ds').href='https://wa.me/?text='+encodeURIComponent('Rent paid: '+fmt(k.amount)+'\n'+C.to+'\nReceipt '+k.rno+(k.code?', M-Pesa code '+k.code:'')+'\n'+k.when);see('done');$('dh').focus();return}
if(k.st==='failed'||k.st==='error'){run++;clearInterval(tick);return bad('Not paid',k.msg||'The payment did not go through.')}
if(k.st==='unknown'||Date.now()-t0>200000){run++;clearInterval(tick);return bad('Not confirmed yet','If the money left your M-Pesa, do not pay again. It is added as soon as M-Pesa confirms it.')}setTimeout(poll,3000)};setTimeout(poll,4000)});
$('back').onclick=$('again').onclick=()=>{run++;see('ask')}}
$('g').addEventListener('submit',async ev=>{ev.preventDefault();const b=ev.submitter,m=$('m').value.trim();$('ge').hidden=true;if(!m){$('ge').textContent='Paste the message first.';$('ge').hidden=false;return}b.disabled=true;const j=await post('/code',{msg:m});b.disabled=false;if(j.error){$('ge').textContent=j.error;$('ge').hidden=false;return}$('g').closest('details').hidden=true;$('gk').textContent=j.msg;$('gk').hidden=false})})()</script>"""
    return shell('Pay rent',x)
def pays_holder(b,T):return not b['owner'] or not T or term(T,cur())['payto']=='holder'
def state(l,e,k):
    """How one prompt sent from this link is doing."""
    with e['LOCK']:
        s=e['STK'].get(k)
        if not s or s.get('tid')!=l['tenant'] or s.get('link')!=l['id']:return None
        p=e['DB']['payments'].get(s.get('pid') or '');due=e['bill'](l['tenant'],cur())['due'] if p else 1;t=e['DB']['tenants'][l['tenant']]
        return {'st':s.get('st'),'msg':s.get('msg',''),'amount':s.get('amount'),'rno':e['rno'](p) if p else '','code':(p or {}).get('ref') or '','when':datetime.datetime.fromtimestamp(s['ts'],TZ).strftime('%d %b %Y, %H:%M'),'line':(V.first(t.get('name'))+' owes nothing now.' if due<=.5 else kes(due)+' left to pay.') if p and l['show'] else ''}
# ---- the gate ----
def gate_building(code):
    b=one("select b.* from buildings b join clients c on c.id=b.client where b.gate=? and c.status!='closed'",code) if re.fullmatch(r'[\w-]{10,20}',code or '') else None;return b if b and opens(b) else None
def at_gate(b,house):
    """Who lives in the house somebody typed: exactly one tenant, or nobody."""
    L=[p for p in P.people([b]) if P.norm(p['label'])==P.norm(house)] or [p for p in P.people([b]) if P.loose(p['label'])==P.loose(house)] if P.norm(house) else [];return L[0] if len(L)==1 else None
def gate_page(b,house='',msg='',p=None):
    name=eng(b['id'])['ST']().get('name') or b['name'];x='<header class="hero pl" style="padding-bottom:24px"><div class="d">Pay rent</div><h1 style="font-size:38px">'+E(name)+'</h1></header><main class="one" style="padding-top:16px">'
    if p:x+='<section class="c"><div style="display:flex;align-items:center;gap:16px"><svg width="52" height="68" viewBox="0 0 52 68" aria-hidden="true"><path d="M0 68V26a26 26 0 0 1 52 0v42z" fill="#0d3526"/><path d="M6 68V26a20 20 0 0 1 40 0v42z" fill="#ffd25e"/><circle cx="39" cy="44" r="2.5" fill="#0d3526"/></svg><div><h2 style="margin:0;font-size:22px">House '+E(p['label'])+'</h2><div class="m" style="font-size:16px">'+E(hide(p['name']))+'</div></div></div><p style="font-weight:600;margin:14px 0 0">Is this the right person?</p><div class="bs"><form method="post" action="/g/'+b['gate']+'">'+V.hid('house',p['label'])+V.hid('ok','1')+'<button class="btn y">Yes, continue</button></form><a class="btn" href="/g/'+b['gate']+'">No, change it</a></div></section>'
    else:x+=('<div class="msg e" role="alert">'+E(msg)+'</div>' if msg else '')+'<form class="c" method="post" action="/g/'+b['gate']+'" style="margin-top:14px"><label for="h" style="font-size:22px;font-weight:700">Which house?</label><input id="h" name="house" class="num" style="min-height:72px;font-size:34px" maxlength="20" autocomplete="off" autocapitalize="characters" value="'+E(house)+'" required><button class="btn y full" style="margin-top:14px;min-height:56px;font-size:18px">Next</button></form><p class="m">You need the house number and an M-Pesa phone. No login.</p>'
    return shell('Pay rent',x+'</main>')
def poster(b):
    e=eng(b['id']);S=e['ST']();url=base_url()+'/g/'+b['gate'];n=P.pay_number(b);ex=P.prefix(b['id'])+next((h['label'] for h in houses(e)),'A1')
    return V.head('Pay rent poster','pay').replace('</head>','<style>body{background:#fff;color:#10211a;padding:0;margin:0}.po{width:min(100%,148mm);margin:0 auto;box-sizing:border-box;padding:10mm;text-align:center}.po .t{background:#0d3526;color:#fff;border-radius:8mm;padding:9mm 6mm}.po h1{font:700 40px/1.05 Bricolage,Onest,sans-serif;letter-spacing:-.02em}.po .q{width:82mm;max-width:100%;margin:8mm auto 5mm}.po .q svg{display:block;width:100%;height:auto}.po ol{list-style:none;margin:0;padding:0;font-size:20px;font-weight:600;line-height:1.7}.po .s{font-size:14px;color:#40524a;margin-top:5mm}@media print{@page{size:A5;margin:0}.np{display:none}.t{-webkit-print-color-adjust:exact;print-color-adjust:exact}}</style></head>').replace('<body>','')+'<body><div class="np" style="padding:14px;display:flex;gap:10px;justify-content:center"><button class="btn y" onclick="print()">Print or save as PDF</button><a class="btn" href="/building/'+b['id']+'">Back</a></div><div class="po"><div class="t"><h1>Pay rent here</h1><div style="margin-top:6px;font-size:20px">'+E(S.get('name') or b['name'])+'</div></div><div class="q">'+qr_svg(url)+'</div><ol><li>Scan with your phone camera</li><li>Type the house number</li><li>Enter your M-Pesa PIN on the pop-up</li></ol><div class="s">'+('Or Paybill <b>'+E(n)+'</b>, account number: for example <b>'+E(ex)+'</b><br>' if n else '')+'The page opens at <b>'+E(re.sub(r'^https?://','',base_url()))+'</b>. If you see another address, do not pay.</div></div></body></html>'
# ---- tenant's card on the Pay page ----
def tenant_card(e,b,tid):
    ico=e['ico'];L=mine(b['id'],tid);h='<div class="sub" style="margin-top:8px"><b>For now a link opens only on the house Wi-Fi.</b> Somebody elsewhere cannot open it yet.</div>' if L and on_lan(base_url()) else ''
    for l in L:
        u=base_url()+'/p/'+l['id'];t='Hello,\nYou can pay my rent here with M-Pesa. No login needed:\n'+u
        h+='<div style="border-top:1px solid var(--line);padding:12px 0"><div style="font-weight:800">'+E(l['name'])+'</div><div class="sub">'+('Can see what I owe' if l['show'] else 'Cannot see what I owe')+' · '+('last paid '+E(dl(l['used'][:10])) if l['used'] else 'not used yet')+'</div><div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:8px"><a class="btn sm" style="white-space:nowrap" target="_blank" rel="noopener" href="https://wa.me/?text='+V.quote(t)+'">Send by WhatsApp</a><button class="btn ghost sm" type="button" data-copy="'+E(u)+'" data-label="link">Copy</button><form data-post="/t/link" data-confirm="Stop the link for '+E(l['name'])+'? It cannot be used again." style="display:inline"><input type="hidden" name="stop" value="'+E(l['id'])+'"><button class="btn ghost sm">Stop</button></form></div></div>'
    form='<form data-post="/t/link"><label class="f" for="ln">Who will pay?</label><input type="text" id="ln" name="name" maxlength="30" placeholder="Mum" required><label style="display:flex;gap:10px;align-items:center;min-height:48px;margin-top:6px"><input type="checkbox" name="show" value="1" style="width:22px;height:22px;flex:none">Let them see how much I owe</label><button class="btn full" style="margin-top:6px">Make the link</button></form>'
    return e['card'](ico('send')+'Let someone pay for me','<div class="sub">A parent or friend pays with M-Pesa, without a login. It goes on your account.</div>'+h+(form if len(L)<5 else '<div class="sub" style="margin-top:10px">You have 5 links. Stop one to make another.</div>') if not L else '<div class="sub">They pay with M-Pesa, without a login. It goes on your account.</div>'+h+('<details><summary class="sub" style="cursor:pointer;min-height:44px;display:flex;align-items:center;font-weight:700">Make another link ▾</summary>'+form+'</details>' if len(L)<5 else '<div class="sub">You have 5 links. Stop one to make another.</div>'))
def tenant_change(b,tid,f):
    if f.get('stop'):
        n=run("update links set stopped=1 where id=? and building=? and tenant=? and kind='tenant'",str(f['stop']),b['id'],tid);return ({'msg':'Stopped. That link no longer works.','reload':True},200) if n else ({'error':'That link was already stopped.','reload':True},409)
    name=re.sub(r'\s+',' ',str(f.get('name') or '')).strip()[:30]
    if not name:return {'error':'Type who will pay, for example Mum'},400
    t=eng(b['id'])['DB']['tenants'].get(tid) or {}
    if t.get('moveOut'):return {'error':'You have moved out of this house.'},403
    with INLK:
        if len(mine(b['id'],tid))>=5:return {'error':'You have 5 links. Stop one first.'},409
        if one("select count(*) n from links where building=? and tenant=? and created>?",b['id'],tid,(now()-datetime.timedelta(days=1)).isoformat())['n']>=15:return {'error':'Too many links today. Try tomorrow.'},429
        make(b,tid,name,f.get('show')=='1')
    return {'msg':'Made. Now send it on WhatsApp.','reload':True},200
INLK=threading.RLock()
# ---- QR code (byte mode, error correction M, versions 1 to 10) ----
def qr(text):
    data=text.encode();SP=[(10,[(1,16)]),(16,[(1,28)]),(26,[(1,44)]),(18,[(2,32)]),(24,[(2,43)]),(16,[(4,27)]),(18,[(4,31)]),(22,[(2,38),(2,39)]),(22,[(3,36),(2,37)]),(26,[(4,43),(1,44)])]
    v=next((i+1 for i,(ec,B) in enumerate(SP) if sum(n*k for n,k in B)*8>=4+(8 if i<9 else 16)+8*len(data)),None)
    if not v:raise ValueError('too long')
    ec,BL=SP[v-1];cap=sum(n*k for n,k in BL);bits='0100'+format(len(data),'08b' if v<10 else '016b')+''.join(format(x,'08b') for x in data);bits+='0'*min(4,cap*8-len(bits));bits+='0'*(-len(bits)%8);cw=[int(bits[i:i+8],2) for i in range(0,len(bits),8)];i=0
    while len(cw)<cap:cw.append((236,17)[i%2]);i+=1
    ex=[1]*512;lg=[0]*256
    for i in range(255):lg[ex[i]]=i;y=ex[i]*2;ex[i+1]=y^0x11d if y>255 else y
    for i in range(255,512):ex[i]=ex[i-255]
    g=[1]
    for i in range(ec):
        n=[0]*(len(g)+1)
        for j,c in enumerate(g):n[j]^=c;n[j+1]^=ex[lg[c]+i] if c else 0
        g=n
    D=[];C=[];p=0
    for n,k in BL:
        for _ in range(n):
            d=cw[p:p+k];p+=k;r=d+[0]*ec
            for i in range(k):
                c=r[i]
                if c:
                    for j in range(1,len(g)):r[i+j]^=ex[lg[g[j]]+lg[c]]
            D.append(d);C.append(r[k:])
    out=[d[i] for i in range(max(map(len,D))) for d in D if i<len(d)]+[c[i] for i in range(ec) for c in C];N=17+4*v;M=[[None]*N for _ in range(N)]
    def box(r,c):
        for a in range(-1,8):
            for b in range(-1,8):
                if 0<=r+a<N and 0<=c+b<N:M[r+a][c+b]=int(0<=a<=6 and 0<=b<=6 and(a in(0,6) or b in(0,6) or 2<=a<=4 and 2<=b<=4))
    box(0,0);box(0,N-7);box(N-7,0);al=[[],[],[6,18],[6,22],[6,26],[6,30],[6,34],[6,22,38],[6,24,42],[6,26,46],[6,28,50]][v]
    for r in al:
        for c in al:
            if M[r][c] is None:
                for a in range(-2,3):
                    for b in range(-2,3):M[r+a][c+b]=int(max(abs(a),abs(b))!=1)
    for i in range(8,N-8):
        for r,c in((6,i),(i,6)):
            if M[r][c] is None:M[r][c]=int(i%2==0)
    M[N-8][8]=1;F=[(8,i) for i in range(9) if i!=6]+[(i,8) for i in range(9) if i!=6]+[(8,N-1-i) for i in range(8)]+[(N-1-i,8) for i in range(7)]
    for r,c in F:
        if M[r][c] is None:M[r][c]=0
    if v>=7:
        x=v<<12
        for i in range(17,11,-1):
            if x>>i&1:x^=0x1f25<<(i-12)
        x|=v<<12
        for i in range(18):M[i//3][N-11+i%3]=M[N-11+i%3][i//3]=x>>i&1
    free=[[M[r][c] is None for c in range(N)] for r in range(N)];S=''.join(format(x,'08b') for x in out);k=0;c=N-1;up=True
    while c>0:
        if c==6:c-=1
        for i in range(N):
            r=N-1-i if up else i
            for q in(c,c-1):
                if free[r][q]:M[r][q]=int(S[k]) if k<len(S) else 0;k+=1
        c-=2;up=not up
    MK=[lambda r,c:(r+c)%2,lambda r,c:r%2,lambda r,c:c%3,lambda r,c:(r+c)%3,lambda r,c:(r//2+c//3)%2,lambda r,c:r*c%2+r*c%3,lambda r,c:(r*c%2+r*c%3)%2,lambda r,c:((r+c)%2+r*c%3)%2];best=None
    for m in range(8):
        Q=[[M[r][c]^(int(free[r][c] and MK[m](r,c)==0)) for c in range(N)] for r in range(N)];x=m<<10
        for i in range(14,9,-1):
            if x>>i&1:x^=0x537<<(i-10)
        x=(m<<10|x)^0x5412;fb=[x>>i&1 for i in range(15)]
        for i in range(15):   # both copies of the format
            r,c=(i,8) if i<6 else(i+1,8) if i<8 else(N-15+i,8);Q[r][c]=fb[i]
            r,c=(8,N-1-i) if i<8 else(8,7) if i==8 else(8,14-i);Q[r][c]=fb[i]
        Q[N-8][8]=1;pen=0
        for L in Q+[list(z) for z in zip(*Q)]:
            t=''.join(map(str,L));pen+=sum(len(z)-2 for z in re.findall(r'0{5,}|1{5,}',t))+40*(t.count('10111010000')+t.count('00001011101'))
        pen+=3*sum(Q[r][c]==Q[r][c+1]==Q[r+1][c]==Q[r+1][c+1] for r in range(N-1) for c in range(N-1))+10*int(abs(sum(map(sum,Q))*20/N/N-10))
        if best is None or pen<best[0]:best=(pen,Q)
    return best[1]
def qr_svg(text):
    Q=qr(text);n=len(Q)+8;return '<svg viewBox="0 0 %d %d" shape-rendering="crispEdges" role="img" aria-label="QR code"><rect width="%d" height="%d" fill="#fff"/><path fill="#000" d="%s"/></svg>'%(n,n,n,n,''.join('M%d %dh1v1h-1z'%(c+4,r+4) for r,L in enumerate(Q) for c,x in enumerate(L) if x))
