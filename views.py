"""Bomaly pages for the admin, the account holder, owners and caretakers. Tenants keep the rent app's own pages."""
from core import *
import pay as P
from urllib.parse import quote
STYLE=open(ROOT+'/style.css',encoding='utf-8').read();CV=hashlib.sha256((STYLE+open(ROOT+'/pay.css',encoding='utf-8').read()).encode()).hexdigest()[:8]
WHO={'admin':'Admin','holder':'Account holder','owner':'Owner','caretaker':'Caretaker'}
IC={'home':'<path d="M4 10.5 12 4l8 6.5V20h-5.5v-5.5h-5V20H4z"/>','rent':'<rect x="3" y="6" width="18" height="12" rx="2"/><circle cx="12" cy="12" r="2.6"/><path d="M6.5 9.5v5M17.5 9.5v5"/>',
    'fix':'<path d="M14.5 6.5a4 4 0 0 1 5-1l-2.6 2.6 1 2 2 .9L22 8.5a4 4 0 0 1-5.5 4.6L9 20.6a2 2 0 0 1-2.9-2.9l7.5-7.5a4 4 0 0 1 .9-3.7z" transform="translate(-1.5 -1)"/>','people':'<circle cx="9" cy="8.5" r="3.5"/><path d="M2.5 20c0-3.6 2.8-5.5 6.5-5.5s6.5 1.9 6.5 5.5M16 5.3a3.5 3.5 0 0 1 0 6.4M18.2 14.9c2 .7 3.3 2.4 3.3 5.1"/>',
    'set':'<path d="M4 7h9M18 7h2M4 12h2M11 12h9M4 17h7M16 17h4"/><circle cx="15.5" cy="7" r="2.2"/><circle cx="8.5" cy="12" r="2.2"/><circle cx="13.5" cy="17" r="2.2"/>','list':'<path d="M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01"/>','bld':'<path d="M5 21V4h9v17M14 9h5v12M3 21h18M8 8h3M8 12h3M8 16h3"/>','doc':'<path d="M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6"/>'}
NAV={'admin':[('/','Clients','people'),('/payments','Payments','rent'),('/log','Activity','list'),('/more','Settings','set')],
    'holder':[('/','Home','home'),('/money','Rent','rent'),('/repairs','Repairs','fix'),('/people','People','people'),('/more','Settings','set')],
    'owner':[('/','Home','home'),('/statement','Statement','doc'),('/more','Settings','set')],
    'caretaker':[('/','Today','home'),('/houses','Houses','bld'),('/repairs','Repairs','fix'),('/more','Settings','set')]}
HASH={'/':'home','/money':'month','/repairs':'requests','/people':'people','/more':'more'}   # the same five tabs inside one building
def icon(k):return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+IC[k]+'</svg>'
def head(title,css='style'):return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="theme-color" content="#17603f">'
    '<link rel="manifest" href="/manifest.webmanifest"><link rel="icon" href="/icon-192.png"><link rel="apple-touch-icon" href="/apple-touch-icon.png"><title>'+E(title)+' · Bomaly</title><link rel="stylesheet" href="/'+css+'.css?'+CV+'"></head>')
ACCESS=[0]
WARN='Cloudflare Access is asking people to log in before they reach Bomaly. Parents with a pay link, tenants and owners are stopped there. In Cloudflare Zero Trust, under Access, take this address out of the application.'
# ---- which building: the name at the top opens the list. Hidden when there is only one ----
SWCSS=('.sw{position:relative;width:100%}.sw>summary{all:unset;box-sizing:border-box;display:flex;align-items:center;gap:10px;cursor:pointer;width:100%;min-height:40px;border-radius:8px}.sw>summary::-webkit-details-marker{display:none}.sw>summary>span{flex:1;min-width:0}.sw>summary::after{content:"";flex:none;width:8px;height:8px;border:solid currentColor;border-width:0 2px 2px 0;transform:rotate(45deg);margin:-4px 5px 0 0}'
    '.sw[open]>summary::after{transform:rotate(225deg);margin-top:4px}.sw>summary:focus-visible{outline:2px solid var(--ink);outline-offset:2px}.swm{position:absolute;left:0;right:0;top:calc(100% + 8px);background:var(--card);border:1px solid var(--line);border-radius:10px;box-shadow:0 12px 32px rgba(0,0,0,.16);max-height:70vh;overflow:auto;padding:6px;z-index:20}'
    '.swm a{display:flex;justify-content:space-between;gap:10px;align-items:center;min-height:44px;padding:4px 12px;border-radius:7px;color:var(--ink);text-decoration:none;font-weight:600;font-size:14.5px;overflow-wrap:anywhere}.swm a:hover{background:var(--bg)}.swm a small{font-weight:500;color:var(--mute);white-space:nowrap}.swm a[aria-current]{background:var(--bg)}.swm .add{border-top:1px solid var(--line);margin-top:6px;border-radius:0 0 7px 7px;font-weight:500}@media print{.sw{display:none}}')
SWJS='<script>(()=>{const d=document.querySelector(".sw");if(!d)return;const M={home:"/",month:"/money",expenses:"/money",requests:"/repairs",people:"/people",units:"/people",more:"/more"};document.addEventListener("click",e=>{if(d.open&&!d.contains(e.target))d.open=false});document.addEventListener("keydown",e=>{if(e.key==="Escape"&&d.open){d.open=false;d.firstElementChild.focus()}});d.addEventListener("toggle",()=>{const h=location.hash.slice(1).split("/")[0];if(!M[h])return;d.querySelectorAll("a[data-b]").forEach(a=>{a.href=a.dataset.b?"/b/"+a.dataset.b+"/admin#"+h:M[h]})})})()</script>'
# a second tap on the same button while the first one is still being sent does nothing
ONCE='<script>document.addEventListener("submit",e=>{const f=e.target;if(e.defaultPrevented)return;if(f.dataset.sent){e.preventDefault();return}f.dataset.sent=1;setTimeout(()=>{delete f.dataset.sent},10000)});addEventListener("pageshow",e=>{if(e.persisted)document.querySelectorAll("form").forEach(f=>{delete f.dataset.sent})})</script>'
def only(u):
    """The one building of somebody who has just one: they never see the pages for several."""
    L=theirs(u) if u['role']=='holder' else [];return L[0] if len(L)==1 and opens(L[0]) else None
def picked(u,q):return (building(u,q['b']) if u['role']=='holder' and q.get('b') else None) or only(u)
def switcher(u,b,tab,name,sub):
    """name and sub are ready-made HTML."""
    if u['role'] not in('holder','owner') or u['role']=='holder' and only(u) or u['role']=='owner' and not can(u,'edit') or not theirs(u):return '<div>'+name+sub+'</div>'
    h=HASH.get(tab,'home');L=buildings(u);it='<a href="%s"%s%s>%s</a>'%(tab if tab in HASH and u['role']=='holder' else '/',' data-b=""' if u['role']=='holder' else '','' if b else ' aria-current="true"','All buildings' if u['role']=='holder' else 'Overview')
    for x in L:
        H=houses(eng(x['id']));it+='<a href="/b/%s/admin#%s" data-b="%s"%s><span>%s</span><small>%d house%s</small></a>'%(x['id'],h,x['id'],' aria-current="true"' if b and b['id']==x['id'] else '',E(x['name']),len(H),'' if len(H)==1 else 's')
    return '<details class="sw"><summary aria-label="Change building"><span>'+name+sub+'</span></summary><div class="swm">'+it+('<a class="add" href="/building/new">Add a building</a>' if u['role']=='holder' else '')+'</div></details>'
def kpi(L):return '<div class="kpi">'+''.join('<div><span>%s</span><b%s>%s</b>%s</div>'%(l,' class="%s"'%c if c else '',v,x) for l,v,x,c in L)+'</div>'
def small(t):return '<span>'+t+'</span>' if t else ''
def act(h,t,d='',go='Open'):return '<a class="act" href="%s"><span><b>%s</b>%s</span><span class="go">%s</span></a>'%(E(h),E(t),'<small>'+E(d)+'</small>' if d else '',go)
def sec(title,inner,none=''):return '<section class="sec">'+('<h2>'+title+'</h2>' if title else '')+(inner or '<div class="none">'+none+'</div>')+'</section>'
def seg(L):return '<nav class="seg" aria-label="On this page">'+''.join('<a href="%s"%s>%s</a>'%(E(h),' class="on" aria-current="page"' if on else '',E(t)) for t,h,on in L)+'</nav>'
def rent_seg(b,on):
    p='/b/'+b['id']+'/admin#';return seg([('This month',p+'month',0),('Expenses',p+'expenses',0),('M-Pesa','/money?b='+b['id'],on=='pay')]+([('Owner','/statement?owner='+b['owner']+'&b='+b['id'],on=='st')] if b['owner'] else []))
def people_seg(b,on):
    p='/b/'+b['id']+'/admin#' if b else '';return seg([('Tenants',p+'people' if b else '/people',on=='people')]+([('Houses',p+'units',0)] if b else [])+[('Team','/team'+('?b='+b['id'] if b else ''),on=='team')])
def page(u,tab,title,sub,body,msg='',b=None,do='',back=None):
    """b: the building this page belongs to, so the menu stays in it. do: buttons beside the title. back: (address, words)."""
    c=one('select * from clients where id=?',u['client']) if u.get('client') else None;b=b or(only(u) if u['role']=='holder' else None)
    biz=c['name'] if c else 'Bomaly';nav=''.join('<a href="%s"%s>%s%s</a>'%('/b/'+b['id']+'/admin#'+HASH[h] if b else h,' class="on" aria-current="page"' if h==tab else '',icon(i),t) for h,t,i in NAV[u['role']])
    ro='<div class="msg e">This account is read-only. You can see everything, but not add or change anything. '+('Pay your Bomaly bill to open it again.' if u['role']=='holder' else '')+'</div>' if c and c['status']!='active' else ''
    if u['role'] in('admin','holder') and time.time()-ACCESS[0]<86400:ro+='<div class="msg e">'+WARN+'</div>'
    m='<div class="msg%s" role="status">%s</div>'%(' e' if msg[1] else '',E(msg[0])) if msg else ''
    nm=b['name'] if b else 'All buildings' if u['role']=='holder' and theirs(u) else biz;under=biz if b or u['role']=='holder' and theirs(u) else WHO[u['role']] if u['role']!='holder' else 'Bomaly'
    top=switcher(u,b,tab,'<div class="co">'+E(nm)+'</div>','<div class="sub">'+E(under if under!=nm else 'Bomaly')+'</div>')
    return (head(title).replace('</head>','<style>'+SWCSS+'</style></head>')+'<body><header class="top">'+top+'</header><nav class="tabs" aria-label="Main">'+nav+'</nav><main>'+('<a class="back np" href="%s">‹ %s</a>'%(E(back[0]),E(back[1])) if back else '')
        +'<div class="ttl"><div><h1>'+E(title)+'</h1>'+('<p>'+sub+'</p>' if sub else '')+'</div>'+('<div class="bs np">'+do+'</div>' if do else '')+'</div>'+m+ro+body+'</main>'+(SWJS if '<details class="sw"' in top else '')+ONCE+'</body></html>')
def gate(title,inner,msg=''):return head(title)+'<body><div class="gate"><div class="nm">Bomaly</div>'+inner.replace('%%ERR%%','<div class="msg e" role="alert" style="margin-top:12px">'+E(msg)+'</div>' if msg else '')+'</div></body></html>'
def login_page(msg='',nxt_='',here=''):
    return gate('Log in','<form method="post" action="/login"><h1>Log in</h1>%%ERR%%'+('<p class="m" style="margin:8px 0 0">'+E(here)+' is logged in on this phone. <a class="b" href="/">Open that page</a>, or log in as someone else here.</p>' if here else '')+'<label for="ph">Your phone number</label><input id="ph" name="phone" type="tel" autocomplete="username" placeholder="07XX XXX XXX" required>'
        '<label for="pw">PIN or password</label><input id="pw" name="secret" type="password" autocomplete="current-password" required>'+('<input type="hidden" name="next" value="'+E(nxt_)+'">' if nxt_ else '')
        +'<button class="btn y full" style="margin-top:18px">Log in</button><p class="m" style="margin:14px 0 0;text-align:center">Tenants, caretakers, owners and agents all log in here.<br><a href="/about">What is Bomaly?</a></p></form>',msg)
def choose_page(L):
    return gate('Choose','<form method="post" action="/choose"><h1>Open which one?</h1>'+''.join('<button class="btn full" style="margin-top:12px" name="i" value="%d">%s</button>'%(i,E(t)) for i,t in L)+'</form>')
def new_secret_page(u,msg=''):
    pin=u['role'] in('owner','caretaker')
    return gate('New password','<form method="post" action="/password"><h1>Choose your own '+('PIN' if pin else 'password')+'</h1>%%ERR%%<p class="m" style="margin:8px 0 0">'+('6 digits that are hard to guess.' if pin else '8 characters or more.')+'</p>'
        +('' if u['must'] else '<label for="c">The one you use now</label><input id="c" name="now" type="password" autocomplete="current-password" required>')
        +'<label for="a">New '+('PIN' if pin else 'password')+'</label><input id="a" name="a" type="password" autocomplete="new-password"'+(' inputmode="numeric" maxlength="6"' if pin else '')+' required><label for="b">Type it again</label><input id="b" name="b" type="password" autocomplete="new-password"'+(' inputmode="numeric" maxlength="6"' if pin else '')+' required>'
        '<button class="btn y full" style="margin-top:18px">Save</button></form>',msg)
def btn(action,label,cls='',extra='',confirm=''):
    """A one-tap form."""
    return '<form method="post" action="'+action+'"'+(' onsubmit="return confirm(\''+E(confirm.replace("'","’"))+'\')"' if confirm else '')+'>'+extra+'<button class="btn '+cls+'">'+label+'</button></form>'
def hid(k,v):return '<input type="hidden" name="%s" value="%s">'%(k,E(v))
def opt(v,label,sel):return '<option value="%s"%s>%s</option>'%(E(v),' selected' if v==sel else '',E(label))
def fld(id_,label,val='',type_='text',more=''):return '<label for="%s">%s</label><input id="%s" name="%s" type="%s" value="%s" %s>'%(id_,label,id_,id_,type_,E(val),more)
def wa(phone,text):
    n=msisdn(phone);return 'https://wa.me/'+(n or '')+'?text='+quote(text)
def walink(phone,text,label='Send on WhatsApp',cls='k full'):return '<a class="btn %s" target="_blank" rel="noopener" href="%s">%s</a>'%(cls,E(wa(phone,text)),label)
def first(n):return (n or '').split()[0] if (n or '').split() else ''
def greet():h=now().hour;return 'Good morning' if h<12 else 'Good afternoon' if h<17 else 'Good evening'
def month_chips(path,m,start,extra=''):
    L=months_to(cur(),max(start,prevm(prevm(prevm(prevm(prevm(cur())))))))[::-1]
    return '' if len(L)<2 else '<div class="chips np">'+''.join('<a href="%s?m=%s%s"%s>%s</a>'%(path,x,extra,' class="on" aria-current="true"' if x==m else '',ml(x)[:3]+(' '+x[:4] if x[:4]!=cur()[:4] else '')) for x in L)+'</div>'
def summary(b):
    H=houses(eng(b['id']));occ=[h for h in H if h['tid']]
    return {'H':H,'occ':len(occ),'paid':sum(h['due']<=.5 for h in occ),'owed':sum(h['due'] for h in occ if h['due']>.5)}
def when(x):
    d=x[:10];h=x[11:16];return ('Today' if d==str(today()) else dl(d)[:-5])+(' '+h if h and h!='00:00' else '')
def tenant_options(B,sel='',names=True):
    out='<option value="">Choose the house</option>'
    for b in B:
        o=''.join(opt(b['id']+':'+h['tid'],h['label']+(' · '+h['name'] if h['name'] and names else ''),sel) for h in houses(eng(b['id'])) if h['tid'])
        if o:out+='<optgroup label="'+E(b['name'])+'">'+o+'</optgroup>' if len(B)>1 else o
    return out
def from_line(r):
    p=r['phone'] or '';p='' if re.fullmatch(r'[0-9a-f]{64}',p) else tel_show(msisdn(p)) if msisdn(p) else re.sub(r'\s+','',p)
    return E(' '.join(x for x in(r['name'] or 'Name not given',p) if x))+(' · typed account <b>'+E(r['ref'])+'</b>' if r['ref'] else '')
def maybe(h):
    bid,_,tid=h.partition(':');e=eng(bid);t=e['DB']['tenants'].get(tid);return 'Could be '+E(one('select name from buildings where id=?',bid)['name']+' '+e['unit_label'](t))+'. Only part of the name or number agrees.' if t else ''
def match_cards(u,back,b=None):
    L=[r for r in P.inbox(u) if not b or b['id'] in {x['id'] for x in P.pool(r)}];BB=buildings(u);out=''
    for r in L:
        B=[b for b in P.pool(r) if b['id'] in {x['id'] for x in BB}]
        out+='<div class="c"><div class="r" style="padding-top:0"><b style="font-size:20px">'+kes(r['amount'])+'</b><span class="m">'+E(when(r['at']))+'</span></div><div class="m">'+from_line(r)+'<br>Code '+E(r['id'])+'</div><form method="post" action="/match">'+hid('id',r['id'])+hid('back',back)+'<label for="w_%s">Whose rent is it?</label><select id="w_%s" name="who">%s</select>'%(r['id'],r['id'],tenant_options(B,r['hint'],can(u,'names')))+('<p class="m" style="margin:6px 0 0">'+(maybe(r['hint'][1:]) if r['hint'][0]=='?' else 'This looks like the right tenant. Check it, then save.')+'</p>' if r['hint'] else '')+'<div class="bs"><button class="btn y" name="to" value="save">Save</button><button class="btn x" name="to" value="skip">Not rent</button></div></form></div>'
    return out
def payments_block(u,back='/money',b=None):
    """Payments that came in: those to match, and those recorded without anybody's help."""
    m=match_cards(u,back,b);w=lambda L:[r for r in L if not b or r['building']==b['id'] or not r['building']];D=w(P.inbox(u,('done',),60 if b else 25))[:25];S=w(P.inbox(u,('skip',),5));bn={x['id']:x for x in buildings(u)};x=''
    have={r['id'] for r in D}
    for y in([b] if b else bn.values()):   # paid with the prompt: it recorded itself in the building
        e=eng(y['id'])
        with e['LOCK']:D+=[{'id':q.get('ref') or '','building':y['id'],'tenant':q.get('tenantId'),'amount':num(q.get('amount')),'at':datetime.datetime.fromtimestamp(num(q.get('created'))/1000,TZ).isoformat() if q.get('created') else str(q.get('date')),'how':'M-Pesa prompt','name':'','phone':q.get('payPhone') or '','ref':''} for q in sorted((q for q in e['DB']['payments'].values() if q.get('via')=='stk'),key=lambda q:-num(q.get('created')))[:25] if not q.get('ref') or q['ref'] not in have]
    D=sorted(D,key=lambda r:r['at'],reverse=True)[:25]
    if m:m='<h2>Payments to match</h2><p class="m" style="margin:0 2px 10px">Bomaly remembers your answer: next time this person pays, it goes to the same house.</p><div class="cols">'+m+'</div>'
    if D:
        def row(r):
            b=bn.get(r['building']);e=eng(b['id']) if b else None;t=e['DB']['tenants'].get(r['tenant']) if e else None
            return '<div><div class="r" style="padding:0"><b>'+E((b['name']+' '+e['unit_label'](t)) if t else 'Former tenant')+'</b><b>'+money(r['amount'])+'</b></div><div class="m">'+E(when(r['at']))+' · '+E((t or {}).get('name') or '')+' · '+E(r['how'] or '')+'</div>'+('<details><summary class="s">Wrong house?</summary><div class="m">Paid by '+from_line(r)+', code '+E(r['id'])+'</div>'+btn('/match','Take it off this house','x full',hid('id',r['id'])+hid('to','undo')+hid('back',back),'Take this payment off this house? You can then choose the right one.')+'</details>' if t and u['role']=='holder' and r['how'] not in('M-Pesa prompt','already recorded','already typed in by hand') else '')+'</div>'
        x+='<h2>Recorded automatically</h2><div class="c rows">'+''.join(row(r) for r in D[:6])+('<details><summary>Show '+str(len(D)-6)+' more</summary><div class="rows" style="margin-top:12px">'+''.join(row(r) for r in D[6:])+'</div></details>' if len(D)>6 else '')+'</div>'
    if S:x+='<details><summary>Marked “not rent” ('+str(len(S))+')</summary><div class="c rows" style="margin-top:10px">'+''.join('<div><div class="r" style="padding:0"><span>'+from_line(r)+'</span><b>'+money(r['amount'])+'</b></div>'+btn('/match','It is rent after all','',hid('id',r['id'])+hid('to','back')+hid('back',back))+'</div>' for r in S)+'</div></details>'
    return m,x or '<div class="c m">Nothing yet. Payments show here as soon as M-Pesa reports them, or when you paste the messages.</div>'
def paste_page(u,msg,text='',done=None,b=None):
    x=''
    if done is not None:
        ok=[r for r in done if r['status']=='done'];op=[r for r in done if r['status'] in('open','held')];bn={b['id']:b['name'] for b in buildings(u)}
        x+='<div class="c rows">'+''.join('<div><div class="r" style="padding:0"><b>'+money(r['amount'])+'</b><span class="ok b">'+E((bn.get(r['building'],'')+' '+eng(r['building'])['unit_label'](eng(r['building'])['DB']['tenants'].get(r['tenant']) or {})) if r['building'] else 'Recorded')+'</span></div><div class="m">'+from_line(r)+' · '+E(r['how'])+'</div></div>' for r in ok)+''.join('<div><div class="r" style="padding:0"><b>'+money(r['amount'])+'</b><span class="amb b">'+('Choose the house' if r['status']!='skip' else 'Not rent')+'</span></div><div class="m">'+from_line(r)+'</div></div>' for r in done if r['status']!='done')+'</div>'
        if op:x+='<a class="btn y full" href="%s">Match %d payment%s</a>'%(('/money?b='+b['id'] if b else '/money') if u['role']=='holder' else '/',len(op),'' if len(op)==1 else 's')
    x+='<form class="c" method="post" action="/paste">'+(hid('b',b['id']) if b else '')+'<label for="text">'+('Paste more messages' if done is not None else 'M-Pesa messages')+'</label><textarea id="text" name="text" rows="8" required placeholder="TLA1B2C3D4 Confirmed. You have received Ksh5,000.00 from…">'+E(text)+'</textarea><p class="m">One or many at once. Messages that are already recorded are passed over, so you can paste them all.</p><button class="btn y full">Record the payments</button></form>'
    x+='<div class="c"><h3>Quicker on your phone</h3><p class="m" style="margin-bottom:0">Open Bomaly in Chrome, tap the menu, then Add to Home screen. After that, press and hold an M-Pesa message, tap Share and choose Bomaly.</p></div>'
    return page(u,'/money' if u['role']=='holder' else '/','Paste M-Pesa messages','For Pochi, personal numbers, and banks or SACCOs that send a message.','<div class="nar">'+x+'</div>',msg,b=b,back=('/money?b='+b['id'],'M-Pesa') if b else (home(u,'/money','/'),'Rent' if u['role']=='holder' else 'Home'))
def home(u,tab,other='/'):
    b=only(u);return '/b/'+b['id']+'/admin#'+HASH[tab] if b else tab if u['role']=='holder' else other
def pays_into(b,t):
    if not t:return ''
    if t['payto']=='owner' and b['owner']:return 'the owner'
    return 'you'
# ================= admin =================
def mshort(m):return ml(m)[:3]+' '+m[:4]
def client_state(c):
    if c['status']=='closed':return '<span class="st m">Closed</span>'
    left,due=bill_state(c['id'])
    if c['status']=='readonly':return '<span class="st red">Read-only</span>'
    if left<=0:return '<span class="st ok">Paid</span>' if one('select 1 from bills where client=? and amount>0',c['id']) else '<span class="st m">From %s</span>'%E(mshort(max(c['first_month'],cur())))
    n=(today()-due).days
    return '<span class="st red">%d day%s late</span>'%(n,'' if n==1 else 's') if n>0 else '<span class="st amb">Due today</span>' if n==0 else '<span class="st amb">Due %s</span>'%E(dl(str(due)))
def admin_home(u,msg):
    C=rows("select * from clients order by status='closed',name");got=one("select coalesce(sum(amount),0) x from paid where voided is null and substr(date,1,7)=?",cur())['x'];N={c['id']:count_houses(c['id']) for c in C};L=[c for c in C if c['status']!='closed'];left=sum(max(0,account(c['id'])) for c in L);who=sum(account(c['id'])>0 for c in L)
    t=''.join('<tr><td><a href="/client/%s">%s</a><div class="m ph1">%s · %s a month</div></td><td class="ho">%s</td><td class="n">%d</td><td class="n ho">%s</td><td class="n ho">%s</td><td>%s</td></tr>'%(c['id'],E(c['name']),'Agent' if c['kind']=='agent' else 'Landlord',kes(fee(N[c['id']])),'Agent' if c['kind']=='agent' else 'Landlord',N[c['id']],money(fee(N[c['id']])),money(max(0,account(c['id']))),client_state(c)) for c in C)
    body=kpi([('Paid to you in '+E(ml(cur()).split()[0]),kes(got),'',''),('Still to come',kes(left),small('from %d client%s'%(who,'' if who==1 else 's') if left else 'nobody owes you'),'red' if left else ''),('Clients',str(len(L)),'',''),('Houses',str(sum(N[c['id']] for c in L)),small(kes(sum(fee(N[c['id']]) for c in L))+' a month'),'')])
    body+='<section class="sec sc"><table><thead><tr><th scope="col">Client</th><th scope="col" class="ho">Type</th><th scope="col" class="n">Houses</th><th scope="col" class="n ho">A month, KES</th><th scope="col" class="n ho">Owes, KES</th><th scope="col">Status</th></tr></thead><tbody>'+t+'</tbody></table></section>' if C else '<div class="c">No clients yet. Add your first one: an agent, or a landlord who runs their own houses.</div>'
    Q=rows('select * from enquiries order by created desc')
    if Q:
        body=sec('Asked for an account on the website',''.join('<div class="act" style="flex-wrap:wrap"><span style="flex:1 1 200px"><b>%s</b><small>%s</small></span><span class="bs" style="margin:0;flex:1 1 300px">%s</span></div>'%(E(e['name']),E(', '.join(x for x in('Agent' if e['kind']=='agent' else 'Landlord','%d house%s'%(e['houses'],'' if e['houses']==1 else 's') if e['houses'] else '',e['place'],e['phone'],dl(e['created'][:10])) if x)),
            '<a class="btn s" target="_blank" rel="noopener" href="%s">WhatsApp</a><a class="btn s" href="tel:%s">Call</a><a class="btn s k" href="/client/new?e=%s">Add as client</a>'%(E(wa(e['phone'],'Hello %s, thank you for asking about Bomaly.'%first(e['name']))),E(e['phone']),e['id'])+btn('/enquiry/remove','Remove','s x',hid('id',e['id']),'Remove '+e['name']+'?')) for e in Q))+body
    return page(u,'/','Clients',E(ml(cur())),body,msg,do='<a class="btn y" href="/client/new">Add a client</a>')
def client_new(u,msg='',f={}):
    a,b,k=fees()
    return page(u,'/','Add a client','They get their own login and their own separate records.','<div class="nar"><form class="c" method="post" action="/client/new"><label for="kind" style="margin-top:0">They are</label><select id="kind" name="kind">'+opt('agent','An agent, managing houses for owners',f.get('kind'))+opt('landlord','A landlord, running their own houses',f.get('kind'))+'</select>'
        +fld('name','Business or person',f.get('name'),more='required maxlength="80"')+fld('person','Who will log in',f.get('person'),more='required maxlength="80" placeholder="Full name"')+fld('phone','Their phone number',f.get('phone'),'tel','required placeholder="07XX XXX XXX"')
        +'<label for="fm">First month they pay for</label><select id="fm" name="fm">'+opt(nxt(cur()),ml(nxt(cur()))+' (this month is free)',f.get('fm'))+opt(cur(),ml(cur()),f.get('fm'))+opt(nxt(nxt(cur())),ml(nxt(nxt(cur()))),f.get('fm'))+'</select><p class="m">KES %d a month for each of the first %d houses, then KES %d for each house after that.</p><button class="btn y full">Create the account</button></form></div>'%(a,k,b),msg,back=('/','Clients'))
def secret_card(name,phone,secret,what,role):
    link=base_url();text='Hello %s,\nYour Bomaly login%s:\n%s\n\nPhone number: %s\n%s: %s\n\nYou will choose your own when you log in.'%(first(name),' ('+role+')' if role else '',link,phone,what,secret)
    return '<div class="c"><b>'+E(name)+'’s '+(what if what=='PIN' else what.lower())+'</b><div class="secret">'+E(secret)+'</div><p class="m" style="margin:0 0 12px">Shown once. They choose their own the first time they log in.</p>'+walink(phone,text)+'</div>'
def client_page(u,c,msg='',extra=''):
    B=rows('select id,name from buildings where client=? order by name',c['id']);U=rows('select * from users where client=? and active=1',c['id']);n=count_houses(c['id']);left,due=bill_state(c['id'])
    R=lambda r:sum(x['role']==r for x in U);h=next((x for x in U if x['role']=='holder'),None)
    log_=', '.join('%d %s%s'%(R(r),w,'' if R(r)==1 else 's') for r,w in(('owner','owner'),('caretaker','caretaker')) if R(r))
    hist=[(b['month']+'-00','Bill for '+ml(b['month'])+', %d house%s'%(b['houses'],'' if b['houses']==1 else 's'),b['amount'],'') for b in rows('select * from bills where client=? and amount>0',c['id'])]+[(p['date'],('Cancelled payment, ' if p['voided'] else 'Paid, ')+dl(p['date'])+(' · '+p['ref'] if p['ref'] else ''),0 if p['voided'] else -p['amount'],p) for p in rows('select * from paid where client=?',c['id'])]
    H=''.join('<div class="r"><span>%s</span><span>%s%s</span></div>'%(E(t),money(a) if a>0 else '− '+money(-a) if a else '0',' '+btn('/client/%s/void'%c['id'],'Cancel','x',hid('id',p['id']),'Cancel this payment?') if p and not p['voided'] else '') for _,t,a,p in sorted(hist,key=lambda x:x[0],reverse=True)[:24])
    text='Hello %s,\nYour Bomaly bill is %s for %d houses.%s\n\nThank you.'%(first((h or c)['name']),kes(left),n,('\nPay to '+setting('payto')) if setting('payto') else '')
    body='<div class="cols"><div class="c"><h3>Account</h3><div class="r"><span class="m">Type</span><span>'+('Agent' if c['kind']=='agent' else 'Landlord')+'</span></div><div class="r"><span class="m">Main login</span><span>'+E((h or {}).get('name') or 'None')+'<br>'+E((h or {}).get('phone') or '')+'</span></div><div class="r"><span class="m">Other logins</span><span>'+(log_ or 'None')+'</span></div></div>'
    body+='<form class="c" method="post" action="/client/'+c['id']+'/paid"><h3>Record a payment</h3><div class="two"><div>'+fld('amount','Amount',int(left) if left>0 else '','text','inputmode="numeric" required')+'</div><div>'+fld('date','Date',today(),'date','required')+'</div></div>'+fld('ref','M-Pesa code (optional)','',more='maxlength="20" autocapitalize="characters"')+'<button class="btn y full" style="margin-top:14px">Save payment</button></form>'
    body+=('<div class="c">'+walink((h or c)['phone'],text,'Send the bill on WhatsApp')+'</div>' if left>0 else '')
    body+='<div class="c"><h3>Login and access</h3><div class="bs">'+btn('/client/'+c['id']+'/secret','New password','','','Make a new password? The old one stops working and their phones are logged out.')+(btn('/client/'+c['id']+'/status','Open the account again','k',hid('to','active')) if c['status']!='active' else btn('/client/'+c['id']+'/status','Make read-only','x',hid('to','readonly'),'Make '+c['name']+' read-only? They can see their records but not change them. Their tenants can still log in.'))+'</div></div>'
    body+='<div class="c"><h3>Bills and payments</h3>'+(H or '<p class="m">Nothing yet.</p>')+'</div></div><p class="m">You see their houses and bills here. Their tenants’ names and rent are not shown to you.</p>'
    return page(u,'/',c['name'],client_state(c),extra+kpi([('Owes you' if left>0 else 'Paid ahead' if left<0 else 'Owes you',kes(abs(left)),'','red' if left>0 else ''),('Houses',str(n),small('in %d building%s'%(len(B),'' if len(B)==1 else 's')),''),('A month',kes(fee(n)),'','')])+body,msg,back=('/','Clients'))
def admin_payments(u,msg):
    P=rows('select p.*,c.name from paid p join clients c on c.id=p.client order by p.date desc,p.id desc limit 200')
    return page(u,'/payments','Payments','What clients have paid you','<div class="sec sc"><table><thead><tr><th scope="col">Date</th><th scope="col">Client</th><th scope="col">Code</th><th scope="col" class="n">KES</th></tr></thead><tbody>'+''.join('<tr><td>%s</td><td><a href="/client/%s">%s</a></td><td>%s</td><td class="n">%s</td></tr>'%(E(dl(p['date'])),p['client'],E(p['name']),E(p['ref'] or ''),'<s>'+money(p['amount'])+'</s>' if p['voided'] else money(p['amount'])) for p in P)+'</tbody></table></div>' if P else '<div class="c">No payments yet. Open a client to record one.</div>',msg)
def admin_price(u,msg):
    a,b,k=fees();n=[6,20,46,100]
    return page(u,'/more','Price','What clients pay you each month','<div class="nar"><form class="c" method="post" action="/price"><div class="two"><div>'+fld('a','Each of the first %d houses'%k,a,'number','min="0" max="100000" required')+'</div><div>'+fld('b','Each house after %d'%k,b,'number','min="0" max="100000" required')+'</div></div>'
        +fld('due','Bill is due on day',setting('due_day','5'),'number','min="1" max="28" required')+fld('payto','Where clients pay you',setting('payto'),more='maxlength="80" placeholder="Till 123456, Medsuite"')+'<p class="m">A new price starts with the next bill. Bills already made keep their price.</p><button class="btn y full">Save</button></form><div class="c"><h3>What that comes to</h3>'+''.join('<div class="r"><span>%d houses</span><b>%s</b></div>'%(x,kes(fee(x))) for x in n)+'</div></div>',msg,back=('/more','Settings'))
def log_rows(L):return '<div class="c rows">'+(''.join('<div><b>%s</b><div class="m">%s · %s%s</div></div>'%(E(x['what']),E(datetime.datetime.fromisoformat(x['at']).strftime('%d %b %Y %H:%M')),E(x['user']),' · '+E(x['cname']) if x.get('cname') else '') for x in L) or 'Nothing yet.')+'</div>'
def admin_log(u,msg,missed=[]):
    # only the admin's own actions and account events: what a client does with their records stays with the client
    return page(u,'/log','Activity','What you changed, and logins that failed',('<h2>Logins that failed</h2><div class="c rows">'+''.join('<div><b>%s</b> · %s<div class="m">%s</div></div>'%(E(n),E(w),E(datetime.datetime.fromisoformat(a).strftime('%d %b %H:%M'))) for a,n,w in missed[:12])+'</div><h2>What you changed</h2>' if missed else '')+log_rows(rows("select l.*,c.name cname from log l left join clients c on c.id=l.client where l.user in(select name from users where role='admin') or l.user='Bomaly' order by l.id desc limit 200")),msg)
def more_page(u,msg,q={}):
    r=u['role'];b=picked(u,q) if r=='holder' else None;x='<div class="nar">'
    if r=='admin':
        a=public_url();h=getattr(HERE,'url','');fa,fb,k=fees();x+=sec('Price',act('/price','KES %d a house, then KES %d after %d houses'%(fa,fb,k),'Due on day '+str(setting('due_day','5'))+(' · paid to '+setting('payto') if setting('payto') else ''),'Change'))
        x+='<form class="c" method="post" action="/address"><h3>Bomaly’s address</h3><p class="m" style="margin:0">'+('Links, PIN messages and posters use <b>'+E(a)+'</b>.' if a else 'Not set. Links use whatever address the page was opened with.')+(' That one opens only on your Wi-Fi.' if a and on_lan(a) else '')+'</p><label for="address">Address people open</label><input id="address" name="address" inputmode="url" autocapitalize="none" autocomplete="off" maxlength="120" placeholder="https://bomaly.example.co.ke" value="'+E(a or (h if h.startswith('https://') else ''))+'"><button class="btn k" style="margin-top:12px">Save the address</button></form>'
        sa,b_=setting('site_address'),(a or h);x+='<form class="c" method="post" action="/website"><h3>Website</h3><p class="m" style="margin:0">Tells landlords and agents about Bomaly. People who ask for an account show under Clients. <a href="/about">Open the website</a></p><label for="wa">WhatsApp number to show on it (optional)</label><input id="wa" name="wa" type="tel" placeholder="07XX XXX XXX" value="'+E(setting('site_wa'))+'"><label for="site">Its own address (optional)</label><input id="site" name="site" inputmode="url" autocapitalize="none" autocomplete="off" maxlength="120" placeholder="https://getbomaly.example.co.ke" value="'+E(sa)+'"><p class="m" style="margin:6px 0 0">Without one it is at '+E(b_+'/about')+'</p><button class="btn k" style="margin-top:12px">Save the website</button></form>'
        lb=setting('last_backup');x+='<div class="c"><h3>Backup</h3><p class="m" style="margin:0 0 12px">One file with every client’s records, PINs and photos. It has no password, so keep it somewhere private and away from this phone.'+(' Last one: '+E(datetime.datetime.fromisoformat(lb).strftime('%d %b %Y %H:%M'))+'.' if lb else ' You have not made one yet.')+'</p><a class="btn k" href="/backup.zip">Download the backup</a></div>'
    if r=='holder':
        if not b:
            B=buildings(u);O={o['id']:o['name'] for o in rows("select id,name from users where client=? and role='owner'",u['client'])}
            x+=sec('Buildings',''.join(act('/building/'+y['id'],y['name'],(O.get(y['owner'],'Your own')+' · ' if O else '')+'M-Pesa '+('on' if eng(y['id'])['mp_on']() else 'off'),'Change') for y in B)+act('/building/new','Add a building','','Add'))+'<p class="m" style="margin:-8px 2px 18px">Prices, receipts, house rules and backup are set for each building: choose it at the top, then Settings.</p>'
        left,due=bill_state(u['client']);n=count_houses(u['client'])
        x+='<div class="c"><h3>Your Bomaly bill</h3><div class="r"><span>%d house%s, a month</span><span>%s</span></div><div class="r"><span>Owing now</span><b>%s</b></div>%s</div>'%(n,'' if n==1 else 's',kes(fee(n)),kes(max(0,left)),'<p class="m" style="margin:0">Pay to '+E(setting('payto'))+'</p>' if setting('payto') and left>0 else '')
    x+=sec('You',(act('/log','History','Who changed what in your team and payments') if r=='holder' else '')+act('/password','Change '+('PIN' if r in('owner','caretaker') else 'password'),u['name']+' · '+u['phone'],'Change'))+btn('/logout','Log out','x')+'</div>'
    return page(u,'/more','Bomaly bill and login' if b else 'Settings','',x,msg,b=b,back=('/b/'+b['id']+'/admin#more','Settings') if b else None)
# ================= account holder =================
def holder_home(u,msg,q):
    B=buildings(u);O=rows("select * from users where client=? and role='owner' order by name",u['client']);sel=q.get('owner','');V=[b for b in B if not sel or b['owner']==sel];name={o['id']:o['name'] for o in O};m=cur()
    S=[(b,summary(b),month_of(b,m)) for b in V];got=sum(x['in'] for _,_,x in S);owed=sum(s['owed'] for _,s,_ in S);late=sum(s['occ']-s['paid'] for _,s,_ in S);pct=round(got/(got+owed)*100) if got+owed else 0;occ=sum(s['occ'] for _,s,_ in S);vac=sum(len(s['H']) for _,s,_ in S)-occ;fee_=sum(x['fee'] for b,_,x in S if b['owner'])
    body='';lost=[b['name'] for b in theirs(u) if not opens(b)]
    if lost:body+='<div class="msg e">'+E(', '.join(lost))+' could not be opened. Nothing is deleted. Please call Bomaly'+' on '+E(one("select phone from users where role='admin'")['phone'])+'.</div>'
    if not B and not lost:return page(u,'/','Welcome, '+first(u['name']),'','<div class="c nar"><h3>Add your first building</h3><p class="m">A building holds its own houses, tenants, rent and repairs.'+(' Add its owner too, so they can log in and see it.' if one('select kind from clients where id=?',u['client'])['kind']=='agent' else '')+'</p><a class="btn y" href="/building/new">Add a building</a></div>',msg)
    own=[o for o in O if any(b['owner']==o['id'] for b in B)]
    if len(own)>1:body+=seg([('All owners','/',not sel)]+[(o['name'],'/?owner='+o['id'],sel==o['id']) for o in own])
    body+=kpi([('Received',kes(got),'<div class="bar"><i style="width:%d%%"></i></div>'%pct+small('%d%% of %s'%(pct,kes(got+owed))),''),('Still owed',kes(owed),small('by %d house%s'%(late,'' if late==1 else 's') if owed else 'by nobody'),'red' if owed else '')]+([('Your commission',kes(fee_),small('so far in '+E(ml(m).split()[0])),'')] if own else [])+[('Houses paid','%d of %d'%(occ-late,occ),small('%d vacant'%vac if vac else 'none vacant'),'')])
    t=''.join('<tr><td><a href="/b/%s/admin">%s</a><div class="m ph1">%s</div></td>'%(b['id'],E(b['name']),E(name.get(b['owner'],'Your own') if O else '%d houses'%len(s['H'])))+('<td class="ho">'+E(name.get(b['owner'],'Your own'))+'</td>' if O else '')+'<td class="n">%d of %d</td><td class="n ho">%s</td><td class="n">%s</td>%s</tr>'%(s['paid'],s['occ'],money(x['in']),'<span class="red">'+money(s['owed'])+'</span>' if s['owed'] else '0','<td class="n ho">'+money(x['fee'])+'</td>' if own else '') for b,s,x in S)
    W=waiting(u,V)
    body+='<div class="two-c"><div class="side">'+sec('To do',''.join(act(h,t_,d) for h,t_,d in W),'Nothing right now.')+'</div><div class="mainc"><section class="sec sc"><h2>Buildings</h2><table><thead><tr><th scope="col">Building</th>'+('<th scope="col" class="ho">Owner</th>' if O else '')+'<th scope="col" class="n">Paid</th><th scope="col" class="n ho">Received</th><th scope="col" class="n">Owed</th>'+('<th scope="col" class="n ho">Commission</th>' if own else '')+'</tr></thead><tbody>'+t+'</tbody></table></section></div></div>'
    return page(u,'/',ml(m),E(name.get(sel) or ''),body,msg,do='<a class="btn y" href="/paste">Paste M-Pesa messages</a>')
def waiting(u,B):
    n=[r for r in P.inbox(u) if {b['id'] for b in P.pool(r)}&{b['id'] for b in B}];out=[('/money','%d payment%s to match, %s'%(len(n),'' if len(n)==1 else 's',kes(sum(r['amount'] for r in n))),'The money came in, but Bomaly is not sure whose rent it is')] if n else []
    for b in B:
        e=eng(b['id'])
        for a in rows("select * from asks where building=? and status='holder' order by created",b['id']):out.append(('/repairs',a['what']+', '+b['name'],('For '+kes(a['amount']) if a['amount'] else 'No cost given')+('. '+a['note'] if a['note'] else '')))
        for a in rows("select * from asks where building=? and status='approved' order by created",b['id']):out.append(('/repairs',a['what']+', '+b['name'],'Approved, '+kes(a['amount'])+'. Mark it when you have paid.'))
        if confirmer(b)=='holder':
            for c in rows("select * from codes where building=? and status='wait' order by created",b['id']):out.append(('/money',kes(c['amount'])+' to confirm, '+b['name'],'Code '+c['code']+' from '+(e['DB']['tenants'].get(c['tenant']) or {}).get('name','a tenant')))
        n=len(to_read(e,cur()))
        if n:out.append(('/b/'+b['id']+'/admin#month','%d house%s not read, %s'%(n,'' if n==1 else 's',b['name']),'Water and electricity are not on the bill until they are read'))
        n=sum(rk(e,r)=='repair' and r.get('status') in('open','progress') for r in e['DB']['requests'].values())
        if n:out.append(('/repairs','%d open repair%s, %s'%(n,'' if n==1 else 's',b['name']),'See what is reported'))
    return out
def rk(e,r):return e['rkind'](r)
def extra(u,b,msg=''):
    """What Bomaly adds to the pages of one building: things to do, links and settings of its own."""
    e=eng(b['id']);i=b['id'];X={'todo':[],'rent':[],'repairs':[],'people':[],'settings':[],'login':{},'warn':[]};kes_=lambda n:kes(n)
    X['login']={t:e['login_state'](t) or 'Has not logged in yet' for t in list(e['DB']['tenants'])}
    if msg:X['msg'],X['bad']=msg[0],bool(msg[1])
    if u['role']!='holder':return X
    n=[r for r in P.inbox(u) if i in {x['id'] for x in P.pool(r)}]
    if n:X['todo'].append({'t':'%d payment%s to match'%(len(n),'' if len(n)==1 else 's'),'s':kes(sum(r['amount'] for r in n))+' came in. Choose whose rent it is','h':'/money?b='+i})
    if confirmer(b)=='holder':
        for c in rows("select * from codes where building=? and status='wait' order by created",i):X['todo'].append({'t':'Confirm '+kes(c['amount']),'s':'Code '+c['code']+' from '+(e['DB']['tenants'].get(c['tenant']) or {}).get('name','a tenant'),'h':'/money?b='+i})
    for a in rows("select * from asks where building=? and status in('holder','approved') order by created",i):
        r={'t':a['what'],'s':('Needs your answer' if a['status']=='holder' else 'Approved. Mark it when you have paid')+(', '+kes(a['amount']) if a['amount'] else ''),'h':'/repairs?b='+i};X['repairs'].append(r);X['todo'].append(r)
    k=one("select count(*) n from asks where building=? and status='owner'",i)['n']
    if k:X['repairs'].append({'t':'%d cost%s waiting for the owner'%(k,'' if k==1 else 's'),'s':'See what you asked','h':'/repairs?b='+i})
    if b['owner']:X['repairs'].append({'t':'Ask the owner to approve a cost','s':'They answer from their own login','h':'/ask/new?b='+i})
    X['paste']='/paste?b='+i;X['rent']=[{'t':'M-Pesa','h':'/money?b='+i}]+([{'t':'Owner','h':'/statement?owner='+b['owner']+'&b='+i}] if b['owner'] else []);X['people']=[{'t':'Team','h':'/team?b='+i}]
    K=e['MP'];on=e['mp_on']();T=terms(i);t=term(T,cur()) if T else None;st=X['settings']
    st.append({'g':'money','t':'M-Pesa prompt and automatic recording','s':'On, '+('till '+K['TILL'] if K['TILL'] else 'Paybill '+K['SHORTCODE']) if on else 'Off. Tenants cannot pay with a prompt yet','h':'/building/'+i+'#mpesa','b':'Change'})
    if on:st.append({'g':'money','t':'QR code at the gate','s':'On' if b['gate'] else 'Off','h':'/building/'+i+'#gate','b':'Change'})
    ag=one('select kind from clients where id=?',u['client'])['kind']=='agent'
    if ag and t:st.append({'g':'building','t':'Owner and commission','s':((one('select name from users where id=?',b['owner']) or {}).get('name') or 'Your own')+' · '+fmt(t['pct'])+'% '+('of rent' if t['base']=='rent' else 'of everything'),'h':'/building/'+i,'b':'Change'})
    left,_=bill_state(u['client']);n=count_houses(u['client'])
    st+=[{'g':'you','t':'Bomaly bill','s':'%d house%s, %s a month · '%(n,'' if n==1 else 's',kes(fee(n)))+('Owing '+kes(left) if left>0 else 'Paid'),'h':'/more?b='+i},{'g':'you','t':'Change password','s':u['name']+' · '+u['phone'],'h':'/password','b':'Change'}]
    if only(u):st.append({'g':'you','t':'Add another building','s':'With its own houses, tenants and rent','h':'/building/new','b':'Add'})
    if time.time()-ACCESS[0]<86400:X['warn'].append(WARN)
    return X
def people_page(u,msg):
    B=buildings(u);t='';n=0
    for b in B:
        e=eng(b['id'])
        for h in houses(e):
            if not h['tid']:continue
            n+=1;lg=e['login_state'](h['tid']) or 'Has not logged in yet';t+='<tr><td><a href="/b/%s/admin#people/%s">%s</a><div class="m ph1">%s %s · %s</div></td><td class="ho">%s</td><td class="ho">%s</td><td class="ho m">%s</td><td class="n">%s</td></tr>'%(b['id'],E(h['tid']),E(h['name']),E(b['name']),E(h['label']),E(h['phone']),E(b['name']+' '+h['label']),E(h['phone']),E(lg),'<span class="red">'+money(h['due'])+'</span>' if h['due']>.5 else '<span class="st ok">Paid</span>')
    x=people_seg(None,'people')+('<input id="find" type="search" placeholder="Search name, phone or house" aria-label="Search name, phone or house" style="margin-bottom:12px"><section class="sec sc"><table><thead><tr><th scope="col">Tenant</th><th scope="col" class="ho">House</th><th scope="col" class="ho">Phone</th><th scope="col" class="ho">Login</th><th scope="col" class="n">Owes, KES</th></tr></thead><tbody id="tt">'+t+'</tbody></table></section><script>document.getElementById("find").addEventListener("input",e=>{const q=e.target.value.toLowerCase();document.querySelectorAll("#tt tr").forEach(r=>{r.hidden=!r.textContent.toLowerCase().includes(q)})})</script>' if t else '<div class="c">No tenants yet. Choose a building at the top, then People, to add them.</div>')
    return page(u,'/people','People','%d tenant%s in %d building%s'%(n,'' if n==1 else 's',len(B),'' if len(B)==1 else 's'),x,msg)
def code_cards(u,B,back):
    out=''
    for b in B:
        if confirmer(b)!=u['role']:continue
        e=eng(b['id'])
        for c in rows("select * from codes where building=? and status='wait' order by created",b['id']):
            t=e['DB']['tenants'].get(c['tenant']) or {};nm=t.get('name','A former tenant') if can(u,'names') else 'The tenant'
            out+='<div class="c"><div class="r"><b>'+E(b['name'])+' '+E(e['unit_label'](t))+'</b><b>'+money(c['amount'])+'</b></div><div class="m">'+E(nm)+(' ('+E(c['src'])+', pay link)' if c.get('src') else '')+' says they paid on '+E(dl(c['date']))+' with code <b>'+E(c['code'])+'</b>. Check that the money arrived.</div><div class="bs">'+btn('/code','Confirm','y',hid('id',c['id'])+hid('to','ok')+hid('back',back))+btn('/code','Not received','',hid('id',c['id'])+hid('to','no')+hid('back',back))+'</div></div>'
    return out
def settle_form(o,z,back='/money'):
    return '<details><summary>'+('I have paid them' if z>0 else 'They have paid me')+'</summary><form method="post" action="/settle">'+hid('owner',o['id'])+hid('back',back)+hid('dir','to_owner' if z>0 else 'from_owner')+'<div class="two"><div><label for="a_%s">Amount</label><input id="a_%s" name="amount" inputmode="numeric" value="%d" required></div><div><label for="d_%s">Date</label><input id="d_%s" name="date" type="date" value="%s" max="%s" required></div></div><label for="r_%s">M-Pesa or bank code (optional)</label><input id="r_%s" name="ref" maxlength="30"><button class="btn k full" style="margin-top:14px">Save</button></form></details>'%(o['id'],o['id'],abs(z),o['id'],o['id'],today(),today(),o['id'],o['id'])
def money_page(u,msg,q):
    b=picked(u,q)
    if b:   # one building: what M-Pesa brought in. The month itself is on the building's own Rent page
        k='/money?b='+b['id'];m_,done=payments_block(u,k,b);codes=code_cards(u,[b],k)
        return page(u,'/money','Rent','',rent_seg(b,'pay')+m_+('<h2>To confirm</h2><div class="cols">'+codes+'</div>' if codes else '')+done,msg,b=b,do='<a class="btn y" href="/paste?b='+b['id']+'">Paste M-Pesa messages</a>')
    B=buildings(u);O=rows("select * from users where client=? and role='owner' order by name",u['client']);ago=[terms(b['id'])[0]['month'] for b in B if terms(b['id'])];start=min(ago or [cur()]);m=q.get('m','') if re.fullmatch(r'20\d\d-(0[1-9]|1[0-2])',q.get('m','')) and start<=q['m']<=cur() else cur()
    X={b['id']:month_of(b,m) for b in B};fee_=sum(x['fee'] for b,x in((b,X[b['id']]) for b in B) if b['owner']);got=sum(x['in'] for x in X.values());spent=sum(x['spent'] for x in X.values());anyown=any(b['owner'] for b in B);body=month_chips('/money',m,start)
    body+=kpi([('Received in '+E(ml(m).split()[0]),kes(got),'',''),('Spent on the houses',kes(spent),'','')]+([('Your commission',kes(fee_),'','')] if anyown else [('Left',kes(got-spent),'','')]))
    m_,done=payments_block(u);body+=m_;codes=code_cards(u,B,'/money')
    if codes:body+='<h2>To confirm</h2><div class="cols">'+codes+'</div>'
    own=[o for o in O if any(b['owner']==o['id'] for b in B)]
    if own:body+='<h2>Owners</h2><div class="cols">'
    for o in own:
        p=position(o['id'],m);L=[(b,X[b['id']]) for b in p['buildings']]
        body+='<div class="c"><h3><a href="/statement?owner='+o['id']+'&amp;m='+m+'" style="color:inherit">'+E(o['name'])+'</a></h3>'
        for b,x in L:
            if not x['on']:continue
            holds=x['payto']=='holder';body+='<div class="m" style="margin-top:10px">'+E(b['name'])+': tenants pay into '+('your account' if holds else 'the owner’s account')+'</div><div class="r"><span>Rent and bills '+('you' if holds else 'they')+' received</span><span>'+money(x['in'])+'</span></div><div class="r"><span>Your commission, %s%%%s</span><span>'%(fmt(x['pct']),' of rent' if x['base']=='rent' else '')+('− ' if holds else '')+money(x['fee'])+'</span></div>'+('<div class="r"><span>Repairs and costs you paid</span><span>'+('− ' if holds else '')+money(x['spent'])+'</span></div>' if x['spent'] else '')+('<div class="r m"><span>Deposits taken in, not counted here</span><span>'+money(x['dep'])+'</span></div>' if x['dep'] else '')
        if p['bf']:body+='<div class="r"><span>From before '+E(ml(m))+'</span><span>'+('They owed you ' if p['bf']<0 else 'You owed them ')+money(abs(p['bf']))+'</span></div>'
        for s in p['settled']:body+='<div class="r"><span>'+('You paid them' if s['dir']=='to_owner' else 'They paid you')+', '+E(dl(s['date']))+(' · '+E(s['ref']) if s['ref'] else '')+'</span><span>'+money(s['amount'])+' '+btn('/settle/void','Cancel','x',hid('id',s['id'])+hid('m',m),'Cancel this entry?')+'</span></div>'
        z=p['balance'];body+='<div class="tot%s"><span>%s</span><b>%s</b></div>'%('' if z<0 else ' g','They owe you' if z<0 else 'You owe them' if z>0 else 'Settled',kes(abs(z)))
        if z:body+=settle_form(o,z)
        body+='</div>'
    if own:body+='</div>'
    mine=[b for b in B if not b['owner']]
    if mine:body+='<h2>'+('Your own buildings' if own else 'Building by building')+'</h2><div class="cols">'+''.join('<div class="c"><h3>'+E(b['name'])+'</h3><div class="r"><span>Rent and bills received</span><span>'+money(X[b['id']]['in'])+'</span></div><div class="r"><span>Repairs and costs</span><span>− '+money(X[b['id']]['spent'])+'</span></div>'+('<div class="r m"><span>Deposits taken in, not counted here</span><span>'+money(X[b['id']]['dep'])+'</span></div>' if X[b['id']]['dep'] else '')+'<div class="tot g"><span>Left</span><b>'+kes(X[b['id']]['in']-X[b['id']]['spent'])+'</b></div></div>' for b in mine)+'</div>'
    return page(u,'/money','Rent','All buildings together. For one building, choose it at the top.',body+done,msg,do='<a class="btn y" href="/paste">Paste M-Pesa messages</a>')
def statement(u,o,msg,q):
    """House by house for one owner. The owner sees their own; the holder can open any of theirs."""
    B=rows('select * from buildings where owner=? order by name',o['id']);st=min([terms(b['id'])[0]['month'] for b in B if terms(b['id'])] or [cur()]);m=q.get('m','') if re.fullmatch(r'20\d\d-(0[1-9]|1[0-2])',q.get('m','')) and st<=q['m']<=cur() else cur();me=u['role']=='owner';at=None if me else picked(u,q);at=at if at and at['owner']==o['id'] else None
    if me and not can(u,'money'):return page(u,'/statement','Statement','','<div class="c">Your agent has not switched on the money pages for you.</div>',msg)
    out=rent_seg(at,'st') if at else '';tot=0;body=month_chips('/statement',m,st,'' if me else '&amp;owner='+o['id']+('&amp;b='+at['id'] if at else ''))
    for b in B:
        x=month_of(b,m);e=eng(b['id'])
        with e['LOCK']:
            R=[]
            for tid,t in e['DB']['tenants'].items():
                if not active_in(t,m) and not(t.get('moveOut') and t['moveOut'][:7]<m):continue
                bl=e['bill'](tid,m)
                if not active_in(t,m) and not bl['pays'] and abs(bl['due'])<.5:continue
                R.append((natural(e['unit_label'](t)),e['unit_label'](t),t.get('name') or '',bl['total']+0,bl['paid'],bl['due']))
            X=sorted([z for z in e['DB']['expenses'].values() if str(z.get('date'))[:7]==m],key=lambda z:z['date'])
        R.sort(key=lambda z:z[0]);nm=can(u,'names')
        body+='<h2>'+E(b['name'])+'</h2><div class="c sc"><table><thead><tr><th scope="col">House</th><th scope="col" class="n">To pay</th><th scope="col" class="n">Paid</th><th scope="col" class="n">Left</th></tr></thead><tbody>'+''.join('<tr><td><b>%s</b>%s</td><td class="n">%s</td><td class="n">%s</td><td class="n">%s</td></tr>'%(E(l),'<div class="m">'+E(n)+'</div>' if nm else '',money(a),money(p),money(d) if d>.5 else '0' if d>-.5 else money(-d)+' ahead') for _,l,n,a,p,d in R)+'</tbody><tfoot><tr><td>Total</td><td class="n">%s</td><td class="n">%s</td><td class="n">%s</td></tr></tfoot></table>'%(money(sum(z[3] for z in R)),money(sum(z[4] for z in R)),money(sum(max(0,z[5]) for z in R)))
        body+='<div style="padding-top:12px">'
        if x['spent'] and can(u,'repairs'):body+=''.join('<div class="r"><span>%s%s</span><span>− %s</span></div>'%(E(z.get('cat') or 'Cost'),'<div class="m">'+E(dl(z['date']))+(' · '+E(z['note']) if z.get('note') else '')+'</div>',money(num(z.get('amount')))) for z in X)
        elif x['spent']:body+='<div class="r"><span>Repairs and costs</span><span>− '+money(x['spent'])+'</span></div>'
        if x['on']:body+='<div class="r"><span>Agent’s %s%% commission%s</span><span>− %s</span></div>'%(fmt(x['pct']),' on rent' if x['base']=='rent' else '',money(x['fee']))
        n=x['in']-x['spent']-x['fee'];tot+=n;body+='<div class="tot g"><span>For the owner</span><b>'+kes(n)+'</b></div></div></div>'
    p=position(o['id'],m)
    if B:
        z=p['balance'];body+='<h2>Account between you</h2><div class="c">'+('<div class="r"><span>From before</span><span>'+money(p['bf'])+'</span></div>' if p['bf'] else '')+''.join('<div class="r"><span>%s, %s</span><span>%s</span></div>'%('Paid to the owner' if s['dir']=='to_owner' else 'Paid to the agent',E(dl(s['date'])),money(s['amount'])) for s in p['settled'])+'<div class="tot%s"><span>%s</span><b>%s</b></div></div>'%('' if z<0 else ' g','The owner owes the agent' if z<0 else 'The agent owes the owner' if z>0 else 'Settled',kes(abs(z)))+('' if me or not z else '<div class="np nar">'+settle_form(o,z,'/statement?owner='+o['id']+'&m='+m+('&b='+at['id'] if at else ''))+'</div>')
    return page(u,'/statement' if me else '/money',('Statement' if me else o['name']),E(ml(m))+' · '+('Yours' if me else 'For the owner')+': <b>'+kes(tot)+'</b>',out+body if B else '<div class="c">No buildings yet.</div>',msg,b=at,do='<button class="btn" onclick="print()">Print or save as PDF</button>',back=None if me or at else ('/money?m='+m,'Rent'))
def open_repairs(e):
    with e['LOCK']:return sorted([(i,r) for i,r in e['DB']['requests'].items() if rk(e,r)=='repair' and r.get('status') in('open','progress')],key=lambda x:str(x[1].get('created') or x[1].get('date')),reverse=True)
def ask_card(u,a,b,back='/repairs'):
    S={'holder':'Waiting for you','owner':'Waiting for the owner','approved':'Approved','declined':'Declined','paid':'Paid'}
    c='<div class="c"><div class="r"><b>'+E(a['what'])+'</b><b>'+(money(a['amount']) if a['amount'] else '')+'</b></div><div class="m">'+E(b['name'])+' · '+E(a['by'] or '')+' · '+S[a['status']]+(' · '+E(a['note']) if a['note'] else '')+'</div>'
    if u['role']=='holder' and a['status']=='holder':c+='<form method="post" action="/ask">'+hid('id',a['id'])+hid('back',back)+'<label for="am_%s">Cost</label><input id="am_%s" name="amount" inputmode="numeric" value="%s"><div class="bs">'%(a['id'],a['id'],a['amount'] or '')+('<button class="btn y" name="to" value="owner">Ask the owner</button>' if b['owner'] else '')+'<button class="btn%s" name="to" value="approved">Approve it myself</button><button class="btn x" name="to" value="declined">Decline</button></div></form>'%('' if b['owner'] else ' y')
    if u['role']=='holder' and a['status']=='approved':c+='<div class="bs">'+btn('/ask','I have paid for it','k',hid('id',a['id'])+hid('back',back)+hid('to','paid'),'Add '+kes(a['amount'])+' to the expenses of '+b['name']+'?')+'</div>'
    return c+'</div>'
def holder_repairs(u,msg,q={}):
    at=picked(u,q);B=[at] if at else buildings(u);bn={b['id']:b for b in B};do='<a class="btn y" href="/ask/new%s">Ask an owner to approve a cost</a>'%('?b='+at['id'] if at else '') if any(b['owner'] for b in B) else ''
    A=[a for b in B for a in rows("select * from asks where building=? and status in('holder','owner','approved') order by created desc",b['id'])];body='';n=0;L=''
    if A:body+='<h2>Costs</h2><div class="cols">'+''.join(ask_card(u,a,bn[a['building']],'/repairs?b='+at['id'] if at else '/repairs') for a in A)+'</div>'
    for b in B:
        e=eng(b['id'])
        for i,r in open_repairs(e):
            t=e['DB']['tenants'].get(r.get('tenantId')) or {};n+=1
            L+=act('/b/'+b['id']+'/admin#requests/'+i,b['name']+' '+str(e['DB']['units'].get(r.get('unitId') or t.get('unitId'),{}).get('label',''))+': '+(r.get('cat') or 'Repair'),' · '.join(x for x in(str(r.get('text') or '')[:120],t.get('name') or '','In progress' if r.get('status')=='progress' else 'Not started',dl(str(r.get('date') or ''))) if x))
    D=[a for b in B for a in rows("select * from asks where building=? and status in('declined','paid') order by answered desc limit 5",b['id'])]
    body+=sec('Open repairs',L,'No open repairs.')+('<h2>Answered costs</h2><div class="cols">'+''.join(ask_card(u,a,bn[a['building']],'/repairs?b='+at['id'] if at else '/repairs') for a in D)+'</div>' if D else '')
    return page(u,'/repairs','Repairs','%d open'%n+('' if at else ' in %d building%s'%(len(B),'' if len(B)==1 else 's')),body,msg,b=at,do=do,back=('/b/'+at['id']+'/admin#requests','All repairs and messages') if at else None)
def ask_new(u,msg,q={}):
    B=[b for b in buildings(u) if b['owner'] or u['role']=='caretaker']
    at=picked(u,q) if u['role']=='holder' else None
    return page(u,'/repairs','Ask the owner to approve a cost','','<div class="nar"><form class="c" method="post" action="/ask/new"><label for="b" style="margin-top:0">Building</label><select id="b" name="b">'+''.join(opt(b['id'],b['name'],q.get('b')) for b in B)+'</select>'+fld('what','What needs doing',q.get('what'),more='maxlength="120" required placeholder="Repair the water pump"')+fld('amount','Cost',q.get('amount'),more='inputmode="numeric" required')+'<button class="btn y full" style="margin-top:16px">Ask the owner</button></form></div>',msg,b=at,back=('/b/'+at['id']+'/admin#requests' if at else '/repairs','Repairs'))
def building_form(u,b,msg='',f=None):
    """New building, or its settings: owner, where rent goes, commission, M-Pesa."""
    ag=one('select kind from clients where id=?',u['client'])['kind']=='agent';O=rows("select * from users where client=? and role='owner' order by name",u['client'])
    T=terms(b['id']) if b else [];t=T[-1] if T else {'pct':8,'base':'rent','payto':'holder'};e=eng(b['id']) if b else None;S=e['DB']['settings'] if e else {};f=f or {}
    g=lambda k,d:f.get(k,d);kinds=['Paybill','Buy Goods till','Pochi la Biashara','Send money','Bank or SACCO'];pn=S.get('payName') or 'Paybill'
    x='<div class="nar"><form class="c" method="post" action="/building/'+(b['id'] if b else 'new')+'">'+fld('name','Name of the building',g('name',b['name'] if b else ''),more='required maxlength="60"')
    if ag:
        x+='<label for="owner">Owner</label><select id="owner" name="owner">'+opt('','I own it myself',g('owner',b['owner'] or '' if b else None))+''.join(opt(o['id'],o['name'],g('owner',b['owner'] if b else '')) for o in O)+'</select>'+('<p class="m">Add the owner under Team first, then choose them here.</p>' if not O else '')
        x+='<label for="payto">Tenants pay into</label><select id="payto" name="payto">'+opt('holder','My account, and I pay the owner',g('payto',t['payto']))+opt('owner','The owner’s account, and the owner pays me',g('payto',t['payto']))+'</select><div class="two"><div>'+fld('pct','Commission, %',g('pct',fmt(t['pct'])),more='inputmode="decimal"')+'</div><div><label for="base">Taken on</label><select id="base" name="base">'+opt('rent','Rent only',g('base',t['base']))+opt('all','All money received',g('base',t['base']))+'</select></div></div><p class="m">“Rent only” leaves out water, electricity, garbage and late fees.</p>'
        if b:x+='<label for="from">These terms start in</label><select id="from" name="from">'+opt(cur(),ml(cur()),g('from',cur()))+opt(nxt(cur()),ml(nxt(cur())),g('from',cur()))+'</select><p class="m">Earlier months keep the terms they had.</p>'
    if not b:x+='<div class="two"><div><label for="payname">Tenants pay by</label><select id="payname" name="payname">'+''.join(opt(k,k,g('payname',pn)) for k in kinds+([pn] if pn not in kinds else []))+'</select></div><div>'+fld('payno','Number',g('payno',S.get('payNo') or ''),more='maxlength="40" placeholder="Paybill or till"')+'</div></div>'
    if not b:x+='<div class="two"><div>'+fld('wr','Water, KES a unit',g('wr',''),more='inputmode="decimal"')+'</div><div>'+fld('er','Electricity, KES a unit',g('er',''),more='inputmode="decimal"')+'</div></div>'+fld('gb','Garbage, KES a month',g('gb',''),more='inputmode="decimal"')
    x+='<button class="btn y full" style="margin-top:16px">'+('Save' if b else 'Add the building')+'</button></form>'
    if b:
        K=e['MP'];on=e['mp_on']();st=e['MP_STATE'];x+='<div class="c" id="mpesa"><h3>M-Pesa for this building</h3><p class="m">'+('On, for '+('till '+E(K['TILL']) if K['TILL'] else 'Paybill '+E(K['SHORTCODE']))+(' (sandbox test)' if K['ENV']=='sandbox' else '')+'. Tenants can pay with a prompt on their phone, and it records itself.'+(' <span class="red">'+('Safaricom could not be reached just now.' if 'urlopen' in str(st['msg']) else 'Safaricom refused the last connection: '+E(st['msg']))+'</span>' if st['ok'] is False else '') if on else 'Off. Whoever owns the till or Paybill gets the keys from Safaricom’s Daraja website. The money goes straight to that till or Paybill. Bomaly never holds it.')+'</p>'
        twin={json.loads(o['mpesa']).get('SHORTCODE'):o for o in buildings(u) if o['id']!=b['id'] and o['mpesa'] and json.loads(o['mpesa']).get('SHORTCODE')!=K['SHORTCODE']}
        x+=''.join('<div style="margin-bottom:10px">'+btn('/building/'+b['id']+'/mpesa','Use the same Paybill as '+E(o['name']),'k full',hid('same',o['id']))+'</div>' for o in twin.values())
        x+='<details><summary>'+('Change the keys' if on else 'Put in the keys')+'</summary><form method="post" action="/building/'+b['id']+'/mpesa" autocomplete="off">'+''.join(fld('m_'+k,l,K[k] if k in('SHORTCODE','TILL') else '',more='autocomplete="off" '+('placeholder="Saved. Leave empty to keep it."' if K[k] and k not in('SHORTCODE','TILL') else '')) for k,l in(('SHORTCODE','Paybill, or the till’s store number'),('TILL','Till number (leave empty for a Paybill)'),('KEY','Consumer key'),('SECRET','Consumer secret'),('PASSKEY','Passkey')))+'<label for="m_ENV">Use</label><select id="m_ENV" name="m_ENV">'+opt('','Live, real money',K['ENV'])+opt('sandbox','Safaricom’s sandbox, for testing',K['ENV'])+'</select><button class="btn k full" style="margin-top:14px">Save</button></form>'+(btn('/building/'+b['id']+'/mpesa','Switch off','x full',hid('off','1'),'Switch M-Pesa off for this building?') if on else '')+'</details></div>'
        if on:
            t=P.till_of(b);px=P.prefix(b['id']);hs=next((h['label'] for h in houses(e)),'A1')
            x+='<div class="c"><h3>Payments made without the prompt</h3>'
            if P.listening(t):
                x+='<p class="m"><b class="ok">On.</b> '+('Safaricom reports each payment as it happens. ' if t['reg']=='ok' else '')+('Every 10 minutes Bomaly also asks for the last 48 hours, so nothing is missed when it was off. ' if t['pull'] else '')+'Last payment heard: '+(E(when(t['heard'])) if t['heard'] else 'none yet. Pay KES 10 to test it')+'.</p>'
            else:x+='<p class="m">Off. When it is on, a tenant can pay from the M-Pesa menu and the rent still records itself. Safaricom sends the payment to '+(E(public_url()) if public_url().startswith('https://') else 'Bomaly’s own https address, which is not set yet')+'.</p>'
            for m in(t['regmsg'],t['pullmsg']):
                if m:x+='<p class="m red">'+E(m)+'</p>'
            if t['reg']!='ok' or not t['pull']:x+='<form method="post" action="/building/'+b['id']+'/listen">'+fld('number','Safaricom number registered for this Paybill or till',t['number'],'tel','placeholder="07XX XXX XXX"')+'<p class="m">Needed for the 48-hour catch-up. Safaricom has it on the Paybill’s details.</p><button class="btn y full">'+('Finish switching on' if P.listening(t) else 'Switch it on')+'</button></form>'
            x+=('<div class="r"><span>Account number tenants type</span><b>'+E(px+hs)+'</b></div>'+('<p class="m">This Paybill is shared with '+E(', '.join(o['name'] for o in P.shares(b)))+', so the house number starts with '+E(px)+'. It is on each tenant’s Pay page and bill.</p>' if px else '') if not K['TILL'] else '<p class="m">A till has no account number. Bomaly finds the house from the payer’s phone number and name, and asks you only the first time.</p>')+'</div>'
            x+='<div class="c" id="gate"><h3>QR code at the gate</h3><p class="m">'+('<b class="ok">On.</b> Anyone can scan it, type a house number and pay. They see part of the tenant’s name, never what is owed.' if b['gate'] else 'Off. When it is on, visitors and parents can scan a poster, type the house number and pay, without a login.')+'</p><div class="bs">'+('<a class="btn y" href="/building/'+b['id']+'/poster">Open the poster</a>'+btn('/building/'+b['id']+'/gate','Switch off','x',hid('to','0'),'Switch it off? A poster that is already printed stops working for good.') if b['gate'] else btn('/building/'+b['id']+'/gate','Switch it on','k',hid('to','1')))+'</div></div>'
        if len(T)>1:x+='<h2>Terms</h2><div class="c">'+''.join('<div class="r"><span>From %s</span><span>%s%% %s<br><span class="m">%s</span></span></div>'%(E(ml(y['month'])),fmt(y['pct']),'of rent' if y['base']=='rent' else 'of everything','into the owner’s account' if y['payto']=='owner' else 'into your account') for y in T)+'</div>'
    return page(u,'/more',b['name'] if b else 'Add a building',('Name, owner, commission and M-Pesa' if ag else 'Name and M-Pesa') if b else '',x+'</div>',msg,b=b,back=('/b/'+b['id']+'/admin#more','Settings') if b else (home(u,'/'),'Home'))
def team_page(u,msg,extra='',q={}):
    at=picked(u,q)
    P=rows("select * from users where client=? and role in('owner','caretaker') order by role desc,name",u['client']);B=buildings(u);bn={b['id']:b['name'] for b in B}
    where=lambda p:', '.join(b['name'] for b in B if b['owner']==p['id']) if p['role']=='owner' else ', '.join(sorted(bn[k['building']] for k in rows('select building from keeps where user=?',p['id']) if k['building'] in bn))
    L=''.join(act('/team/'+p['id'],p['name'],(WHO[p['role']] if p['active'] else 'Stopped')+' · '+(where(p) or 'No building yet')+(' · last here '+dl(p['last'][:10]) if p['last'] else ' · has not logged in yet'),'Change') for p in P)
    return page(u,'/people','People','Owners and caretakers. Each has their own login and sees only what you allow.' if one('select kind from clients where id=?',u['client'])['kind']=='agent' else 'Your caretakers. Each has their own login and sees only what you allow.',people_seg(at,'team')+extra+sec('',L,'Nobody yet. Add an owner or a caretaker.'),msg,b=at,do='<a class="btn y" href="/team/new">Add a login</a>')
def team_form(u,p,msg='',f=None,extra=''):
    B=buildings(u);f=f or {};ag=one('select kind from clients where id=?',u['client'])['kind']=='agent';role=p['role'] if p else f.get('role') or ('owner' if ag else 'caretaker')
    mine=set(f.get('b') or []) if f else {b['id'] for b in B if b['owner']==p['id']} if p and role=='owner' else {k['building'] for k in rows('select building from keeps where user=?',p['id'])} if p else set()
    x='<div class="nar">'+extra+'<form class="c" method="post" action="/team/'+(p['id'] if p else 'new')+'">'
    if not p:x+='<label for="role" style="margin-top:0">They are</label><select id="role" name="role">'+(opt('owner','An owner',role) if ag else '')+opt('caretaker','A caretaker',role)+'</select>'
    x+=fld('name','Name',f.get('name',p['name'] if p else ''),more='required maxlength="80"')+fld('phone','Phone number',f.get('phone',p['phone'] if p else ''),'tel','required')
    if B:x+='<label>Buildings</label>'+''.join('<label class="ck"><input type="checkbox" name="b" value="%s"%s><span>%s%s</span></label>'%(b['id'],' checked' if b['id'] in mine else '',E(b['name']),'<span class="m"> · owned by '+E(one('select name from users where id=?',b['owner'])['name'])+'</span>' if b['owner'] and role=='owner' and (not p or b['owner']!=p['id']) else '') for b in B)
    if p:x+='<label>What '+E(first(p['name']))+' can do</label>'+''.join('<label class="ck"><span>%s</span><input type="checkbox" name="r" value="%s"%s></label>'%(E(t),k,' checked' if can(p,k) else '') for k,t,_ in RIGHTS[role])
    x+='<button class="btn y full" style="margin-top:16px">'+('Save' if p else 'Create the login')+'</button></form>'
    if p:x+='<div class="bs">'+btn('/team/'+p['id']+'/secret','New PIN','w','','Make a new PIN for '+first(p['name'])+'? The old one stops working.')+(btn('/team/'+p['id']+'/active','Stop this login','x',hid('to','0'),'Stop this login? '+first(p['name'])+' is logged out at once.') if p['active'] else btn('/team/'+p['id']+'/active','Let them log in again','k',hid('to','1')))+'</div>'
    return page(u,'/people',p['name'] if p else 'Add a login',WHO[role]+(', last here '+E(dl(p['last'][:10])) if p['last'] else ', has not logged in yet') if p else 'You get a PIN to send them.',x+'</div>',msg,back=('/team','Team'))
# ================= owner =================
def owner_home(u,msg):
    B=buildings(u);m=cur();c=one('select name from clients where id=?',u['client'])['name'];see=can(u,'money');S=[(b,summary(b),month_of(b,m)) for b in B];n=sum(s['occ'] for _,s,_ in S);late=sum(s['occ']-s['paid'] for _,s,_ in S);net=sum(x['in']-x['fee']-x['spent'] for _,_,x in S)
    tot=sum(len(s['H']) for _,s,_ in S);paid=('Houses paid','%d of %d'%(n-late,n),small('%d not paid yet'%late if late else 'everyone has paid' if n else 'no tenants yet'),'')
    body=(kpi([('Yours for '+E(ml(m).split()[0]),kes(net),'',''),('Received',kes(sum(x['in'] for _,_,x in S)),'',''),paid]) if see else kpi([('Houses',str(tot),small('looked after by '+E(c)),'')])) if B else ''
    body+='<div class="cols">'
    if see and B:
        p=position(u['id'],m);z=p['balance'];fe=sum(x['fee'] for _,_,x in S);sp=sum(x['spent'] for _,_,x in S)
        body+='<div class="c"><h3>How it adds up</h3>'+''.join('<div class="r"><span>%s, received</span><b>%s</b></div>'%(E(b['name']),money(x['in'])) for b,_,x in S)+'<div class="r"><span>Agent’s commission</span><b>− '+money(fe)+'</b></div>'+('<div class="r"><span>Repairs and costs</span><b>− '+money(sp)+'</b></div>' if sp else '')+'<div class="r"><b>Yours</b><b>'+kes(net)+'</b></div>'
        for b,_,x in S:body+='<div class="m">'+E(b['name'])+': tenants pay '+('straight into your account' if x['payto']=='owner' else 'your agent')+'.</div>'
        body+='<div class="tot%s"><span>%s</span><b>%s</b></div>'%('' if z<0 else ' g','You owe your agent' if z<0 else 'Your agent owes you' if z>0 else 'Settled',kes(abs(z)))+('<p class="m" style="margin:8px 0 0">Includes '+kes(abs(p['bf']))+' from before.</p>' if p['bf'] else '')+'</div>'
        own=[b for b in B if confirmer(b)=='owner']
        if own:body+=match_cards(u,'/')+'<div class="c"><h3>Paid to your phone?</h3><p class="m">Paste the M-Pesa messages and the rent records itself.</p><a class="btn" href="/paste">Paste M-Pesa messages</a></div>'
        body+=code_cards(u,B,'/')
    if can(u,'approve'):
        for b in B:
            for a in rows("select * from asks where building=? and status='owner' order by created",b['id']):body+='<div class="c"><h3>Your agent asks</h3><p style="margin:6px 0 0">'+E(a['what'])+' at '+E(b['name'])+' for <b>'+kes(a['amount'])+'</b>?</p><form method="post" action="/ask">'+hid('id',a['id'])+'<label for="n_%s">Question or comment (optional)</label><input id="n_%s" name="note" maxlength="200"><div class="bs"><button class="btn y" name="to" value="approved">Approve</button><button class="btn" name="to" value="holder">Ask</button><button class="btn x" name="to" value="declined">Decline</button></div></form></div>'%(a['id'],a['id'])
    if can(u,'repairs'):
        R=[(b,r,eng(b['id'])) for b in B for _,r in open_repairs(eng(b['id']))]
        if R:body+='<div class="c rows"><h3>Open repairs</h3>'+''.join('<div><b>%s %s: %s</b><div class="m">%s</div></div>'%(E(b['name']),E(e['DB']['units'].get(r.get('unitId'),{}).get('label','')),E(r.get('cat') or 'Repair'),'In progress' if r.get('status')=='progress' else 'Not started') for b,r,e in R[:8])+'</div>'
    if can(u,'edit'):body+='<div class="c"><h3>Full records</h3><div class="bs">'+''.join('<a class="btn" href="/b/%s/admin">%s</a>'%(b['id'],E(b['name'])) for b in B)+'</div></div>'
    return page(u,'/',ml(m),'',body+'</div><p class="m">Managed by '+E(c)+'.'+('' if can(u,'edit') else ' You can look and approve. They keep the records.')+'</p>' if B else '<div class="c">'+E(c)+' has not added your building yet.</div>',msg)
# ================= caretaker =================
PHOTO="""<script>document.querySelectorAll('input[type=file][data-to]').forEach(i=>i.addEventListener('change',async()=>{const o=document.getElementById(i.dataset.to);o.value='';const f=i.files[0];if(!f)return;try{const b=await createImageBitmap(f),k=Math.min(1,1280/Math.max(b.width,b.height)),c=document.createElement('canvas');c.width=b.width*k;c.height=b.height*k;c.getContext('2d').drawImage(b,0,0,c.width,c.height);o.value=c.toDataURL('image/jpeg',.72)}catch(e){i.value='';alert('That photo could not be read. Try another one.')}}));</script>"""
def photo(id_,label):return '<label for="f_%s">%s</label><input id="f_%s" type="file" accept="image/*" data-to="%s"><input type="hidden" id="%s" name="%s">'%(id_,label,id_,id_,id_,id_)
def care_home(u,msg,q,f=None):
    B=buildings(u);m=cur();skip=set(filter(None,q.get('skip','').split(',')));body='';f=f or {}
    L=[(b,h) for b in B for h in to_read(eng(b['id']),m)] if can(u,'read') else [];tot=sum(sum(bool(h['tid']) and (h['water'] or h['elec']) for h in houses(eng(b['id']))) for b in B)
    sub_=('%d house%s left to read'%(len(L),'' if len(L)==1 else 's') if L else 'All meters are read' if can(u,'read') and tot else '')
    if can(u,'read') and tot:body+=kpi([(E(ml(m))+' meters','%d of %d'%(tot-len(L),tot),'<div class="bar"><i style="width:%d%%"></i></div>'%round((tot-len(L))/tot*100),'')])
    if not B:return page(u,'/',greet()+', '+first(u['name']),'','<div class="c">You have no building yet. Ask the office to add one for you.</div>',msg)
    N=[x for x in L if x[1]['uid'] not in skip] or L;pick=next((x for x in L if x[1]['uid']==f.get('uid')),None) or (N[0] if N else None)
    if pick:
        b,h=pick;body+='<form class="c" method="post" action="/read">'+hid('b',b['id'])+hid('uid',h['uid'])+hid('skip',','.join(skip))+(hid('sure','1') if f.get('ask') else '')+'<div class="r" style="padding:0"><h2 style="margin:0;font-size:22px">House '+E(h['label'])+'</h2><span class="m">'+E(b['name'])+'</span></div>'+('<div class="m">'+E(h['name'])+'</div>' if can(u,'names') else '')+'<div class="two">'
        for k,nm,on in(('w','Water',h['water']),('e','Electricity',h['elec'])):
            if on:body+='<div><label for="%s">%s</label><input class="num" id="%s" name="%s" inputmode="decimal" autocomplete="off" value="%s" placeholder="Now" required><div class="m" style="margin-top:6px">%s</div></div>'%(k,nm,k,k,E(f.get(k)),'Last month '+E(fmt(plain(h[k]))) if plain(h[k]) is not None else 'First reading: counting starts here')
        body+='</div>'+(photo('wp','Photo of the water meter (optional)') if h['water'] else '')+(photo('ep','Photo of the electricity meter (optional)') if h['elec'] else '')+'<button class="btn y full" style="margin-top:16px">'+('It is right, save it' if f.get('ask') else 'Save, next house')+'</button></form>'+('<a class="btn w full" href="/?skip='+E(','.join(skip|{h['uid']}))+'">Nobody home, skip for now</a>' if len(N)>1 or h['uid'] not in skip and len(L)>1 else '')
    if can(u,'fix'):
        R=[(b,i,r,eng(b['id'])) for b in B for i,r in open_repairs(eng(b['id']))]
        body+='<h2>Repairs to do</h2><div class="cols">'+(''.join(care_repair(u,b,i,r,e) for b,i,r,e in R[:4]) or '<div class="c m">No open repairs.</div>')+'</div><a class="btn w full" href="/report">Report something broken</a>'
    return page(u,'/',greet()+', '+first(u['name']),sub_,body+PHOTO,msg)
def care_repair(u,b,i,r,e):
    t=e['DB']['tenants'].get(r.get('tenantId')) or {};lab=e['DB']['units'].get(r.get('unitId') or t.get('unitId'),{}).get('label','')
    ph=''.join('<a href="/file/%s/%s">See photo</a> '%(b['id'],E(x)) for x in filter(None,[r.get('photo')]+[y if isinstance(y,str) else (y or {}).get('id') for y in r.get('photos') or []]) if re.fullmatch(r'\w+',str(x)))
    return '<div class="c"><b>House '+E(lab)+': '+E(r.get('cat') or 'Repair')+'</b><div>'+E(r.get('text'))+'</div><div class="m">'+E(b['name'])+' · '+E(dl(str(r.get('date') or '')))+(' · In progress' if r.get('status')=='progress' else '')+' '+ph+'</div><div class="bs">'+(btn('/fix','I’m on it','k',hid('b',b['id'])+hid('id',i)+hid('to','progress')) if r.get('status')!='progress' else btn('/fix','It is fixed','k',hid('b',b['id'])+hid('id',i)+hid('to','fixed')))+('<a class="btn" href="tel:'+E(re.sub(r'[^\d+]','',str(t.get('phone'))))+'">Call tenant</a>' if t.get('phone') and can(u,'names') else '')+'</div></div>'
def care_repairs(u,msg):
    B=buildings(u);R=[(b,i,r,eng(b['id'])) for b in B for i,r in open_repairs(eng(b['id']))]
    if not can(u,'fix'):return page(u,'/repairs','Repairs','','<div class="c">Repairs are not switched on for your login.</div>',msg)
    A=[(a,b) for b in B for a in rows("select * from asks where building=? and by=? order by created desc limit 6",b['id'],u['name'])];S={'holder':'Waiting for the office','owner':'Waiting for the owner','approved':'Approved. Go ahead.','declined':'Not approved','paid':'Paid'}
    return page(u,'/repairs','Repairs','%d open'%len(R),'<div class="cols">'+(''.join(care_repair(u,b,i,r,e) for b,i,r,e in R) or '<div class="c m">No open repairs.</div>')+'</div>'+('<h2>Money you asked for</h2><div class="c rows">'+''.join('<div><div class="r" style="padding:0"><b>%s</b><b>%s</b></div><div class="m">%s · %s</div></div>'%(E(a['what']),money(a['amount']) if a['amount'] else '',E(b['name']),S[a['status']]) for a,b in A)+'</div>' if A else ''),msg,do='<a class="btn y" href="/report">Report a problem</a>')
def care_report(u,msg,f={}):
    B=buildings(u);cats=[n for n,_ in BASE['CATS']]
    H=''.join(opt(b['id']+':','%s: outside or shared'%b['name'],f.get('w'))+''.join(opt(b['id']+':'+h['uid'],'%s: house %s%s'%(b['name'],h['label'],'' if h['tid'] else ' (vacant)'),f.get('w')) for h in houses(eng(b['id']))) for b in B)
    return page(u,'/repairs','Report something broken','','<div class="nar"><form class="c" method="post" action="/report"><label for="w" style="margin-top:0">Where</label><select id="w" name="w">'+H+'</select><label for="cat">What kind</label><select id="cat" name="cat">'+''.join(opt(c,c,f.get('cat')) for c in cats)+'</select><label for="text">What is wrong</label><textarea id="text" name="text" maxlength="600" required>'+E(f.get('text'))+'</textarea>'+fld('cost','Money needed (optional)',f.get('cost'),more='inputmode="numeric"')+photo('ph','Photo (optional)')+'<button class="btn y full" style="margin-top:16px">Send</button></form></div>'+PHOTO,msg,back=('/repairs','Repairs'))
def care_houses(u,msg):
    B=buildings(u);body='';n=0;P=can(u,'paid')
    for b in B:
        H=houses(eng(b['id']));n+=len(H);body+='<h2>'+E(b['name'])+'</h2><div class="c rows">'+(''.join('<div><div class="r" style="padding:0"><b>%s</b><span>%s</span></div>%s%s</div>'%(E(h['label']),('Vacant' if not h['tid'] else ('<span class="ok b">Paid</span>' if h['due']<=.5 else '<span class="red b">Owes '+money(h['due'])+'</span>') if P else 'Occupied'),'<div class="m">'+E(h['name'])+(' · <a href="tel:'+E(re.sub(r'[^\d+]','',h['phone']))+'">'+E(h['phone'])+'</a>' if h['phone'] else '')+'</div>' if h['tid'] and can(u,'names') else '',
            '<details><summary>Record cash</summary><form method="post" action="/cash">'+hid('b',b['id'])+hid('tid',h['tid'])+'<label for="c_'+E(h['uid'])+'">Cash you were given</label><input id="c_'+E(h['uid'])+'" name="amount" inputmode="numeric" required><button class="btn k full" style="margin-top:12px">Save cash payment</button></form></details>' if h['tid'] and can(u,'cash') else '') for h in H) or 'No houses yet.')+'</div>'
    return page(u,'/houses','Houses','%d in %d building%s'%(n,len(B),'' if len(B)==1 else 's'),body or '<div class="c">You have no building yet.</div>',msg)
def codes_card(e,bid,tid,text=''):
    """Shown on the tenant's Pay page: for money paid by hand, so it reaches the records."""
    L=rows('select * from codes where building=? and tenant=? order by created desc limit 4',bid,tid);S={'wait':('Being checked','warn'),'ok':('On your account','ok'),'no':('Not received. Check the code, or call.','bad')};ico=e['ico']
    b=one('select * from buildings where id=?',bid);auto=P.listening(P.till_of(b))
    return e['card'](ico('check')+'I have already paid','<div class="sub">'+('Your payment comes here by itself, usually within a few minutes. If it does not, paste the M-Pesa message.' if auto else 'Paste the M-Pesa message you got after paying, so it is added to your account.')+'</div><form data-post="/t/code"><label class="f" for="cd_m">M-Pesa message</label><textarea id="cd_m" name="msg" rows="3" style="min-height:88px" placeholder="TLA1B2C3D4 Confirmed. Ksh5,000.00 sent to…">'+E(text)+'</textarea><button class="btn full" style="margin-top:12px">Send</button></form>'
        '<details style="margin-top:12px"><summary class="sub" style="cursor:pointer;min-height:44px;display:flex;align-items:center;font-weight:700">Paid through a bank, or no message? Type the code ▾</summary><form data-post="/t/code"><div class="two"><div style="min-width:0"><label class="f" for="cd_a">Amount (KES)</label><input type="text" id="cd_a" name="amount" inputmode="numeric" required></div><div style="min-width:0"><label class="f" for="cd_d">Date paid</label><input id="cd_d" name="date" type="date" value="%s" max="%s" required></div></div><label class="f" for="cd_c">Code</label><input type="text" id="cd_c" name="code" maxlength="20" autocapitalize="characters" autocomplete="off" required><button class="btn ghost full" style="margin-top:12px">Send the code</button></form></details>'%(today(),today())+''.join(e['line']('receipt',S[c['status']][1],kes(c['amount'])+' · '+c['code'],S[c['status']][0],'') for c in L))
