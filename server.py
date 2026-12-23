#!/usr/bin/env python3
"""Rent app server: landlord at /admin, tenants at /. Python standard library only."""
import json,os,re,time,secrets,hashlib,hmac,threading,shutil,datetime,html,base64
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from urllib.parse import parse_qs,quote
ROOT=os.path.dirname(os.path.abspath(__file__));PORT=int(os.environ.get('PORT') or 8910)
# Records live in RENT_DATA when it is set (e.g. ~/rentapp-data), so updating or redeploying the app never touches them.
DATA=os.path.abspath(os.path.expanduser(os.environ.get('RENT_DATA') or ROOT+'/data'))
try:os.makedirs(DATA+'/files',exist_ok=True);os.makedirs(DATA+'/backup',exist_ok=True)
except OSError as e:raise SystemExit('Cannot use the records folder %s (%s). Set RENT_DATA to a folder the app can write to.'%(DATA,e))
COLS=['units','tenants','payments','charges','readings','expenses','notices','requests'];LOCK=threading.RLock();SESS={};FAIL={}
def load(name,d):
    try:
        with open(DATA+'/'+name) as f:return json.load(f)
    except FileNotFoundError:return d
def save(name,o):
    with open(DATA+'/'+name+'.tmp','w') as f:json.dump(o,f)
    os.replace(DATA+'/'+name+'.tmp',DATA+'/'+name)
DB=load('db.json',{})
for _c in COLS:DB.setdefault(_c,{})
DB.setdefault('settings',{})
PINS=load('pins.json',{});ADMIN=load('admin.json',None)
TZ=datetime.timezone(datetime.timedelta(hours=float(os.environ.get('TZ_HOURS') or 3)))  # Kenya time
def now():return datetime.datetime.now(TZ)
def today():return now().date()
def hp(p,salt):return hashlib.pbkdf2_hmac('sha256',p.encode(),bytes.fromhex(salt),200000).hex()
def commit():
    day=DATA+'/backup/db-%s.json'%today()
    if os.path.exists(DATA+'/db.json') and not os.path.exists(day):shutil.copy(DATA+'/db.json',day)
    save('db.json',DB)
def p9(s):return re.sub(r'\D','',str(s or ''))[-9:]
def num(v):
    try:return float(str(v).replace(',',''))
    except ValueError:return 0.0
E=lambda s:html.escape(str(s if s is not None else ''))
# ---- formatting ----
def money(n):return '{:,.0f}'.format(n)
def kes(n):return 'KES '+money(n)
def m2(n):return '{:,.2f}'.format(n)
def dl(d):
    try:x=datetime.date.fromisoformat(str(d)[:10]);return '%d %s'%(x.day,x.strftime('%b %Y'))
    except ValueError:return str(d or '')
def ml(m):y,mo=map(int,m.split('-'));return datetime.date(y,mo,1).strftime('%B %Y')
def mshort(m):y,mo=map(int,m.split('-'));return datetime.date(y,mo,1).strftime('%b')
def nxt(m):
    y,mo=map(int,m.split('-'));return '%d-%02d'%(y+(mo==12),mo%12+1)
def prevm(m):
    y,mo=map(int,m.split('-'));return '%d-%02d'%(y-(mo==1),12 if mo==1 else mo-1)
def ordinal(n):return '%d%s'%(n,'th' if 10<=n%100<=20 else {1:'st',2:'nd',3:'rd'}.get(n%10,'th'))
ONES=['','One','Two','Three','Four','Five','Six','Seven','Eight','Nine','Ten','Eleven','Twelve','Thirteen','Fourteen','Fifteen','Sixteen','Seventeen','Eighteen','Nineteen']
TENS=['','','Twenty','Thirty','Forty','Fifty','Sixty','Seventy','Eighty','Ninety']
def _h(x):
    r=''
    if x>=100:
        r+=ONES[x//100]+' Hundred';x%=100
        if x:r+=' and '
    if x>=20:
        r+=TENS[x//10]
        if x%10:r+='-'+ONES[x%10]
    elif x:r+=ONES[x]
    return r
def words(n):
    n=int(abs(n))
    if n==0:return 'Zero'
    out=[]
    for v,nm in((10**9,'Billion'),(10**6,'Million'),(1000,'Thousand')):
        if n>=v:out.append(_h(n//v)+' '+nm);n%=v
    if n:out.append(('and ' if out and n<100 else '')+_h(n))
    return ' '.join(out)
def amt_words(a):
    sh=int(a);c=int(round((a-sh)*100))
    return 'Kenya Shillings '+words(sh)+(' and '+words(c)+' Cents' if c else '')+' Only'
# ---- tenant accounts (same rules as the app) ----
def ST():return DB['settings']
def rent_for(t,m):
    h=sorted([x for x in t.get('rentHistory',[]) if x['from']<=m],key=lambda x:x['from'])
    return num(h[-1]['rent'] if h else t.get('rent'))
def bymovein():return ST().get('rentCycle')!='calendar'
def rent_day(t):
    if bymovein() and t.get('moveIn'):
        try:return min(28,int(t['moveIn'][8:10]) or 1)
        except ValueError:return 1
    return 1
def due_day(t):return rent_day(t) if bymovein() else min(28,int(num(ST().get('dueDay')) or 5))
def due_date(t,m):return '%s-%02d'%(m,due_day(t))
def unit_label(t):return DB['units'].get(t.get('unitId'),{}).get('label','')
def ledger(tid):
    t=DB['tenants'][tid];cur=today().strftime('%Y-%m');end=cur+'-31';mi=t.get('moveIn')
    if not mi:return []
    day=rent_day(t);R=[]
    if num(t.get('opening')) and mi<=end:R.append(dict(date=mi,o=0,kind='arrears',desc='Arrears brought in',dr=num(t['opening']),cr=0))
    last=min((t.get('moveOut') or cur)[:7],cur);m=mi[:7]
    while m<=last:
        first=m==mi[:7];y,mo=map(int,m.split('-'));label='Rent '+datetime.date(y,mo,1).strftime('%B %Y')
        if day>1:
            a=datetime.date(y,mo,int(mi[8:10]) if first else day);ny,nm=map(int,nxt(m).split('-'));b=datetime.date(ny,nm,day-1)
            label='Rent %d %s - %d %s %d'%(a.day,a.strftime('%b'),b.day,b.strftime('%b'),b.year)
        R.append(dict(date=mi if first else '%s-%02d'%(m,day),o=1,kind='rent',desc=label,dr=rent_for(t,m),cr=0));m=nxt(m)
    for cid,c in DB['charges'].items():
        if c.get('tenantId')==tid and c.get('date','')<=end:R.append(dict(date=c['date'],o=2,kind='charge',desc=c.get('desc') or 'Charge',dr=num(c.get('amount')),cr=0,id=cid,auto=c.get('auto','')))
    for pid,p in DB['payments'].items():
        if p.get('tenantId')==tid and p.get('date','')<=end:R.append(dict(date=p['date'],o=3,kind='pay',desc='Payment',dr=0,cr=num(p.get('amount')),id=pid))
    R.sort(key=lambda r:(r['date'],r['o']));bal=0
    for r in R:bal+=r['dr']-r['cr'];r['bal']=bal
    return R
def bill(tid,m,L=None):
    L=ledger(tid) if L is None else L;start=m+'-01'
    bf=sum(r['dr']-r['cr'] for r in L if r['date']<start)
    items=sorted([r for r in L if r['date'][:7]==m and r['dr']],key=lambda r:r['o'])
    pays=[r for r in L if r['date'][:7]==m and r['cr']]
    total=bf+sum(r['dr'] for r in items);paid=sum(r['cr'] for r in pays)
    return dict(m=m,bf=bf,items=items,pays=pays,total=total,paid=paid,due=total-paid)
def status(b):
    if b['due']<=0:return ('Paid','ok') if round(b['due'])==0 else ('In credit','ok')
    return ('Partly paid','warn') if b['paid']>0 else ('Not paid','bad')
def reading(uid,m):return DB['readings'].get('%s_%s'%(uid,m)) or {}
def used(r,k):
    p,c=r.get(k+'Prev'),r.get(k+'Cur')
    if p in(None,'') or c in(None,''):return None
    try:u=float(c)-float(p)
    except ValueError:return None
    return u if u>=0 else None
def active_notices():
    d=str(today());N=[n for n in DB['notices'].values() if not n.get('until') or n['until']>=d]
    return sorted(N,key=lambda n:(n.get('date',''),n.get('created',0)),reverse=True)
def rno(p):return 'R%05d'%int(num(p.get('rno'))) if p.get('rno') else '—'
# ---- landlord pages (unchanged look) ----
CSS="<meta name=viewport content='width=device-width,initial-scale=1'><style>:root{color-scheme:light dark}body{font:15px system-ui;max-width:640px;margin:auto;padding:16px}input,button,.btn{font:inherit;padding:10px;border-radius:8px;border:1px solid #8886;box-sizing:border-box}input{width:100%;margin:6px 0}button,.btn{background:#1d7a4b;color:#fff;text-decoration:none;display:inline-block}table{width:100%;border-collapse:collapse;font-size:13px}td,th{padding:6px 3px;border-bottom:1px solid #8884;text-align:left}.n{text-align:right}h2{margin:4px 0}</style>"
def page(body):return '<!doctype html><meta charset=utf-8><title>Tenant accounts</title>'+CSS+body
def pins_page():
    out=''
    for tid,t in sorted(DB['tenants'].items(),key=lambda x:x[1].get('name','')):
        if t.get('moveOut'):continue
        if tid not in PINS:PINS[tid]='%06d'%secrets.randbelow(10**6)
        msg=quote(f"Hello {t['name'].split()[0]}, see your rent account at {HOST[0]} (on our Wi-Fi). Login with this phone number and PIN {PINS[tid]}")
        out+=f"<tr><td>{E(t['name'])}<br>{E(t.get('phone'))}<td><b>{PINS[tid]}</b><td><a href='https://wa.me/254{p9(t.get('phone'))}?text={msg}'>Send</a><td><form method=post action=/admin/reset><input type=hidden name=id value='{E(tid)}'><button>New</button></form>"
    save('pins.json',PINS)
    return page(f"<h2>Tenant PINs</h2><p><a href=/admin>Back to app</a></p><table>{out}</table>")
HOST=['']
# ---- tenant portal: look ----
TCSS="""
:root{--bg:#f2f5f3;--card:#fff;--ink:#12201a;--mute:#56655d;--line:#e1e8e3;--pri:#0f7a4c;--soft:#e2f4ea;--amber:#9a5600;--amber-bg:#fff0d6;--red:#b42318;--red-bg:#fde4e2;--blue:#1f5fcf;--blue-bg:#e2ecff;--violet:#6a3dcc;--violet-bg:#ede5ff;--grey-bg:#eef1ef;--on-pri:#fff;--shadow:0 1px 2px rgba(15,40,28,.05),0 8px 24px rgba(15,40,28,.07)}
@media (prefers-color-scheme:dark){:root{--bg:#0c1310;--card:#151f1a;--ink:#e7eee9;--mute:#9aa9a0;--line:#24312a;--pri:#2fae76;--soft:#173326;--amber:#f3b44f;--amber-bg:#342610;--red:#ff8b80;--red-bg:#3b1715;--blue:#8fb6ff;--blue-bg:#15233f;--violet:#c2a6ff;--violet-bg:#271c42;--grey-bg:#1c2621;--on-pri:#04261a;--shadow:none}}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,Ubuntu,sans-serif;padding-bottom:calc(88px + env(safe-area-inset-bottom))}
body.plain{padding-bottom:0}
a{color:var(--pri)}
.top{background:#0f7a4c;color:#fff;padding:20px 20px 72px;position:relative;overflow:hidden}
.top::before,.top::after{content:"";position:absolute;border-radius:50%;background:rgba(255,255,255,.09);pointer-events:none}
.top::before{width:240px;height:240px;right:-70px;top:-110px}.top::after{width:150px;height:150px;left:-50px;bottom:-80px}
.top .biz{font-size:13px;font-weight:600;opacity:.9;letter-spacing:.02em;max-width:calc(100% - 64px)}
.top h1{margin:4px 0 0;font-size:24px;line-height:1.2;font-weight:800;letter-spacing:-.01em;max-width:calc(100% - 64px)}
.top .chip{display:inline-flex;align-items:center;gap:6px;margin-top:10px;background:rgba(255,255,255,.17);border-radius:99px;padding:5px 11px;font-size:13px;font-weight:700}
.top .avatar{position:absolute;right:18px;top:18px;width:46px;height:46px;border-radius:50%;background:#fff;color:#0f7a4c;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:17px;z-index:1}
.top .back{display:inline-flex;align-items:center;gap:4px;color:#fff;text-decoration:none;font-weight:700;font-size:14px;margin:-4px 0 6px -4px;padding:4px}
main{position:relative;max-width:640px;margin:-52px auto 0;padding:0 14px}
.card{background:var(--card);border:1px solid var(--line);border-radius:20px;padding:16px;margin-bottom:12px;box-shadow:var(--shadow);animation:up .5s both}
main>.card:nth-of-type(2){animation-delay:.06s}main>.card:nth-of-type(3){animation-delay:.12s}main>.card:nth-of-type(4){animation-delay:.18s}main>.card:nth-of-type(5){animation-delay:.24s}main>.card:nth-of-type(n+6){animation-delay:.3s}
@keyframes up{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:none}}
.h{display:flex;align-items:center;gap:8px;font-weight:800;font-size:15.5px;margin:0 0 10px}
.h .more{margin-left:auto;font-size:13px;font-weight:800;text-decoration:none;white-space:nowrap}
.row{display:flex;align-items:center;justify-content:space-between;gap:10px}
.sub{font-size:12.5px;color:var(--mute)}
.big{font-size:34px;font-weight:800;letter-spacing:-.02em;line-height:1.15;margin-top:6px}
.pill{display:inline-flex;align-items:center;gap:5px;font-size:12px;font-weight:800;padding:4px 10px;border-radius:99px;white-space:nowrap}
.ok{background:var(--soft);color:var(--pri)}.warn{background:var(--amber-bg);color:var(--amber)}.bad{background:var(--red-bg);color:var(--red)}.info{background:var(--blue-bg);color:var(--blue)}.vio{background:var(--violet-bg);color:var(--violet)}.grey{background:var(--grey-bg);color:var(--mute)}
.ic{width:38px;height:38px;border-radius:12px;display:flex;align-items:center;justify-content:center;flex:none}
.bar{height:10px;background:var(--grey-bg);border-radius:99px;overflow:hidden;margin:14px 0 6px}
.bar i{display:block;height:100%;width:0;border-radius:99px;background:var(--pri);transition:width 1.1s cubic-bezier(.2,.8,.2,1) .25s}
.bar.warn i{background:var(--amber)}.bar.bad i{background:var(--red)}.bar.info i{background:var(--blue)}
.late{margin-top:10px;padding:9px 11px;border-radius:12px;font-size:13px;font-weight:700}
.li{display:flex;align-items:center;gap:12px;padding:10px 0;border-bottom:1px dashed var(--line);color:inherit;text-decoration:none}
.li:last-child{border-bottom:0}.li .grow{flex:1;min-width:0}.li b{white-space:nowrap}
.li.tot{border-top:2px solid var(--ink);border-bottom:0;margin-top:4px;font-size:17px;font-weight:800}
.chev{color:var(--mute)}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:44px;padding:10px 16px;border-radius:14px;border:0;background:var(--pri);color:var(--on-pri);font:inherit;font-weight:800;text-decoration:none;cursor:pointer}
.btn:disabled{opacity:.6}
.btn.ghost{background:var(--soft);color:var(--pri)}.btn.wa{background:#25d366;color:#05230f}.btn.out{background:var(--red-bg);color:var(--red)}.btn.full{width:100%}
.btns{display:flex;gap:8px;flex-wrap:wrap}.btns>*{flex:1}
.paybox{display:flex;align-items:center;justify-content:space-between;gap:10px;background:var(--soft);border-radius:16px;padding:12px 14px}
.paybox .no{font-family:ui-monospace,Menlo,Consolas,"Roboto Mono",monospace;font-size:22px;font-weight:800;letter-spacing:.04em}
.flow{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin-top:12px;font-size:12.5px;font-weight:700}
.flow span{background:var(--grey-bg);border-radius:8px;padding:5px 8px}.flow i{font-style:normal;color:var(--mute)}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
.stat{background:var(--grey-bg);border-radius:14px;padding:10px}.stat .k{font-size:11.5px;color:var(--mute);font-weight:700}.stat .v{font-size:16px;font-weight:800;margin-top:2px}
.chart{display:flex;align-items:flex-end;gap:8px;height:128px;padding-top:4px}
.chart>div{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;height:100%;gap:4px;font-size:11px;color:var(--mute)}
.chart b{display:block;width:100%;max-width:30px;border-radius:8px 8px 4px 4px;transform-origin:bottom;animation:grow .9s cubic-bezier(.2,.8,.2,1) .2s both}
.chart b.blue{background:var(--blue)}.chart b.amber{background:var(--amber)}.chart .v{font-weight:800;color:var(--ink)}
@keyframes grow{from{transform:scaleY(0)}to{transform:scaleY(1)}}
.notice{background:var(--violet-bg);border-color:transparent}.notice .h{color:var(--violet)}
.empty{text-align:center;color:var(--mute);padding:16px 8px}
.kv{display:grid;grid-template-columns:auto 1fr;gap:10px 16px;font-size:14.5px}.kv>span:nth-child(odd){color:var(--mute)}.kv>span:nth-child(even){font-weight:700}
.tabs{position:fixed;left:0;right:0;bottom:0;z-index:5;display:flex;gap:2px;background:var(--card);border-top:1px solid var(--line);padding:6px 6px calc(8px + env(safe-area-inset-bottom))}
.tabs a{flex:1;display:flex;flex-direction:column;align-items:center;gap:3px;padding:6px 0;color:var(--mute);text-decoration:none;font-size:11px;font-weight:700;border-radius:12px}
.tabs a.on{color:var(--pri);background:var(--soft)}
.cats{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-bottom:10px}
.cats input{position:absolute;opacity:0;width:1px;height:1px}
.cats label{display:flex;flex-direction:column;align-items:center;gap:6px;padding:10px 4px;border:1.5px solid var(--line);border-radius:14px;font-size:12px;font-weight:700;text-align:center;cursor:pointer;min-height:72px;justify-content:center}
.cats input:checked+label{border-color:var(--pri);background:var(--soft);color:var(--pri)}
.cats input:focus-visible+label{outline:2px solid var(--pri);outline-offset:2px}
textarea,input[type=tel],input[type=password],input[type=text]{width:100%;font:inherit;color:inherit;background:var(--bg);border:1.5px solid var(--line);border-radius:14px;padding:12px}
textarea:focus,input:focus{outline:none;border-color:var(--pri)}
label.f{display:block;font-size:13px;font-weight:700;color:var(--mute);margin:10px 0 4px}
.photo{display:flex;align-items:center;gap:10px;margin:10px 0;padding:12px;border:1.5px dashed var(--line);border-radius:14px;cursor:pointer;color:var(--mute);font-weight:700}
.photo img{width:56px;height:56px;object-fit:cover;border-radius:10px}
.tl{margin:10px 0 0 6px;padding:0 0 0 16px;border-left:2px solid var(--line)}
.tl div{position:relative;font-size:13px;margin-bottom:8px}
.tl div::before{content:"";position:absolute;left:-23px;top:4px;width:12px;height:12px;border-radius:50%;background:var(--pri);border:2px solid var(--card)}
.thumb{display:block;margin-top:10px;max-width:100%;max-height:220px;border-radius:12px}
.toast{position:fixed;left:50%;bottom:100px;transform:translateX(-50%);background:var(--ink);color:var(--bg);padding:10px 16px;border-radius:12px;font-weight:700;z-index:9;max-width:90vw}
.login{min-height:100vh;display:flex;align-items:center;justify-content:center;padding:20px;background:#0f7a4c}
.login .card{width:100%;max-width:380px}
.logo{width:64px;height:64px;border-radius:20px;background:var(--soft);color:var(--pri);display:flex;align-items:center;justify-content:center;margin:0 auto 10px}
.err{background:var(--red-bg);color:var(--red);border-radius:12px;padding:10px 12px;font-weight:700;font-size:13.5px;margin-bottom:6px}
.slip{position:relative;background:#fff;color:#111;max-width:380px;margin:24px auto 22px;padding:22px 18px;font:14px/1.5 ui-monospace,Menlo,Consolas,"Roboto Mono",monospace;filter:drop-shadow(0 6px 14px rgba(0,0,0,.16))}
.slip::before,.slip::after{content:"";position:absolute;left:0;right:0;height:10px;background:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='16' height='10'%3E%3Cpath d='M0 10 8 0 16 10Z' fill='%23fff'/%3E%3C/svg%3E") repeat-x}
.slip::before{top:-10px}.slip::after{bottom:-10px;transform:scaleY(-1)}
.slip .c{text-align:center}.slip .lr{display:flex;justify-content:space-between;gap:12px}.slip .lr>span:last-child{text-align:right}
.slip hr{border:0;border-top:1.5px dashed #555;margin:10px 0}.slip hr.d{border-top:3px double #111}
.slip .b{font-weight:800}.slip .xl{font-size:18px}.slip .sm{font-size:12px;color:#444}
.stamp{display:inline-block;flex:none;border:3px solid;border-radius:10px;padding:2px 10px;font:900 19px/1.25 system-ui,sans-serif;letter-spacing:.08em;transform:rotate(-10deg);opacity:.88;background:transparent!important;white-space:nowrap}
.stamp.ok{color:#0f7a4c;border-color:#0f7a4c}.stamp.warn{color:#b86e00;border-color:#b86e00}.stamp.bad{color:#c0262d;border-color:#c0262d}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
@media print{.top,.tabs,.noprint{display:none!important}body{background:#fff;padding:0}main{margin:0}.slip{filter:none;margin:0 auto}}
"""
TJS="""<script>(()=>{const toast=m=>{let e=document.querySelector('.toast');if(!e){e=document.createElement('div');e.className='toast';e.setAttribute('role','status');document.body.appendChild(e)}e.textContent=m;clearTimeout(e._t);e._t=setTimeout(()=>e.remove(),2400)};window.toast=toast;
document.addEventListener('click',async ev=>{const b=ev.target.closest('[data-copy]');if(!b)return;const t=b.dataset.copy;let ok=false;try{await navigator.clipboard.writeText(t);ok=true}catch(e){}if(!ok){const a=document.createElement('textarea');a.value=t;a.setAttribute('readonly','');a.style.position='fixed';a.style.opacity='0';document.body.appendChild(a);a.select();try{ok=document.execCommand('copy')}catch(e){}a.remove()}toast(ok?'Copied '+t:'Long-press the number to copy it')});
const rm=matchMedia('(prefers-reduced-motion: reduce)').matches;
document.querySelectorAll('[data-count]').forEach(el=>{const v=+el.dataset.count;if(rm||!v){el.textContent=v.toLocaleString('en-KE');return}const t0=performance.now();const f=n=>{const k=Math.min(1,(n-t0)/850);el.textContent=Math.round(v*(1-Math.pow(1-k,3))).toLocaleString('en-KE');if(k<1)requestAnimationFrame(f)};requestAnimationFrame(f)});
requestAnimationFrame(()=>requestAnimationFrame(()=>document.querySelectorAll('.bar i[data-w]').forEach(i=>i.style.width=i.dataset.w+'%')));
if(location.search.indexOf('sent=1')>-1)toast('Sent — your landlord will see it');})();</script>"""
ICON={'home':'<path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>',
'bill':'<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h6"/>',
'receipt':'<path d="M5 3h14v18l-3-2-2 2-2-2-2 2-2-2-3 2z"/><path d="M9 8h6M9 12h6"/>',
'wrench':'<path d="M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 0 0 5.4-5.4l-2.5 2.5-2.4-.6-.6-2.4z"/>',
'user':'<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/>',
'megaphone':'<path d="M3 11v2a1 1 0 0 0 1 1h2l5 4V6L6 10H4a1 1 0 0 0-1 1z"/><path d="M15 9a4 4 0 0 1 0 6M18 6a8 8 0 0 1 0 12"/>',
'drop':'<path d="M12 3s6 7 6 11a6 6 0 0 1-12 0c0-4 6-11 6-11z"/>',
'bolt':'<path d="M13 2 4 14h7l-1 8 9-12h-7z"/>',
'bin':'<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/>',
'copy':'<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/>',
'chat':'<path d="M21 12a8.5 8.5 0 0 1-12.5 7.5L3 21l1.6-5A8.5 8.5 0 1 1 21 12z"/>',
'phone':'<path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1.9.4 1.8.7 2.7a2 2 0 0 1-.5 2.1L8 9.8a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.7.7a2 2 0 0 1 1.7 2z"/>',
'wallet':'<rect x="3" y="6" width="18" height="14" rx="2"/><path d="M3 10h18M16 15h2"/>',
'camera':'<path d="M4 7h3l2-3h6l2 3h3a1 1 0 0 1 1 1v11a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V8a1 1 0 0 1 1-1z"/><circle cx="12" cy="13" r="4"/>',
'check':'<path d="M20 6 9 17l-5-5"/>',
'clock':'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
'logout':'<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/>',
'print':'<path d="M6 9V3h12v6M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><rect x="6" y="14" width="12" height="8"/>',
'back':'<path d="M15 18l-6-6 6-6"/>',
'chev':'<path d="M9 18l6-6-6-6"/>',
'key':'<circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M16 7l3 3M18 5l2 2"/>',
'shield':'<path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6z"/>',
'dots':'<circle cx="5" cy="12" r="1.5"/><circle cx="12" cy="12" r="1.5"/><circle cx="19" cy="12" r="1.5"/>',
'toilet':'<path d="M5 4h14v6a7 7 0 0 1-14 0z"/><path d="M9 20h6M12 17v3"/>',
'chart':'<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
'file':'<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/>'}
def ico(name,size=22):return '<svg width="%d" height="%d" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">%s</svg>'%(size,size,ICON[name])
def HEAD(title):return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#0f7a4c">'
    '<link rel="manifest" href="/manifest.webmanifest"><link rel="icon" href="/icon-192.png"><link rel="apple-touch-icon" href="/apple-touch-icon.png">'
    '<meta name="mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-title" content="'+E(ST().get('name') or 'Rent')+'">'
    '<title>'+E(title)+'</title><style>'+TCSS+'</style></head>')
def manifest():
    n=ST().get('name') or 'Rent'
    return json.dumps({'name':n,'short_name':n if len(n)<=15 else n.split()[0],'start_url':'/','scope':'/','display':'standalone','background_color':'#0f7a4c','theme_color':'#0f7a4c',
        'icons':[{'src':'/icon-192.png','sizes':'192x192','type':'image/png'},{'src':'/icon-512.png','sizes':'512x512','type':'image/png','purpose':'any maskable'}]})
TABS=[('home','/','home','Home'),('bills','/bills','bill','Bills'),('receipts','/receipts','receipt','Receipts'),('repairs','/repairs','wrench','Repairs'),('me','/me','user','Me')]
def initials(n):return ''.join(w[0] for w in str(n or '').split()[:2]).upper() or '?'
def tpage(tid,tab,heading,body,back=None):
    t=DB['tenants'][tid];unit=unit_label(t)
    top='<header class="top">'
    if back:top+='<a class="back" href="'+back+'">'+ico('back',18)+'Back</a>'
    top+='<div class="biz">'+E(ST().get('name') or 'Rent')+'</div><h1>'+heading+'</h1>'
    if unit:top+='<div class="chip">'+ico('home',14)+' House '+E(unit)+'</div>'
    top+='<div class="avatar" aria-hidden="true">'+E(initials(t.get('name')))+'</div></header>'
    nav=''.join('<a href="%s"%s>%s%s</a>'%(href,' class="on" aria-current="page"' if key==tab else '',ico(icon),label) for key,href,icon,label in TABS)
    return HEAD(html.unescape(re.sub('<[^>]+>','',heading))+' · '+(ST().get('name') or 'Rent'))+'<body>'+top+'<main>'+body+'</main><nav class="tabs" aria-label="Sections">'+nav+'</nav>'+TJS+'</body></html>'
def card(head,inner,cls=''):return '<section class="card'+(' '+cls if cls else '')+'">'+(('<div class="h">'+head+'</div>') if head else '')+inner+'</section>'
def line(icon,tone,title,detail,amount,href=None):
    inner='<span class="ic '+tone+'">'+ico(icon,20)+'</span><div class="grow"><div>'+E(title)+'</div>'+('<div class="sub">'+E(detail)+'</div>' if detail else '')+'</div><b>'+amount+'</b>'
    if href:return '<a class="li" href="'+href+'">'+inner+'<span class="chev">'+ico('chev',18)+'</span></a>'
    return '<div class="li">'+inner+'</div>'
def describe(r):
    d=r['desc'];k=r['kind'];a=r.get('auto','') or ''
    if k=='rent':return 'Rent',d[5:] if d.startswith('Rent ') else '','home','vio'
    if k=='arrears':return 'Arrears brought in','Owed from before','clock','bad'
    name,detail=(d.split(': ',1) if ': ' in d else (d,''))
    detail=detail.replace(' to ',' → ').replace(' @ ',' × ')
    low=d.lower()
    if a=='w' or low.startswith('water'):return name,detail,'drop','info'
    if a=='e' or low.startswith('electric'):return name,detail,'bolt','warn'
    if a=='g' or 'garbage' in low:return name,detail,'bin','ok'
    if a=='p' or 'late' in low:return name,detail,'clock','bad'
    return name,detail,'receipt','grey'
def pay_desc(r):
    p=DB['payments'].get(r.get('id'),{});return ' · '.join(x for x in[('Receipt '+rno(p)) if p.get('rno') else '',p.get('method') or '',dl(r['date'])] if x)
def bill_lines(b):
    out=''
    if round(b['bf']):out+=line('clock','bad' if b['bf']>0 else 'ok','Balance brought forward' if b['bf']>0 else 'Credit brought forward','From earlier months',money(b['bf']))
    for r in b['items']:
        name,detail,icon,tone=describe(r);out+=line(icon,tone,name,detail,money(r['dr']))
    for r in b['pays']:out+=line('check','ok','Payment received',pay_desc(r),'−'+money(r['cr']))
    return out
def due_label(b):return ('Amount due',kes(b['due'])) if b['due']>0 else (('In credit',kes(-b['due'])) if round(b['due'])<0 else ('Paid in full',kes(0)))
# ---- tenant portal: pages ----
def greet():
    h=now().hour;return 'Good morning' if h<12 else 'Good afternoon' if h<17 else 'Good evening'
def grace():
    g=ST().get('penaltyGrace');return int(num(g)) if g not in(None,'') else 5
def pay_card(t):
    s=ST();name=s.get('payName') or '';no=s.get('payNo') or ''
    if not(name or no):return ''
    k=name.lower();unit=unit_label(t)
    if 'pochi' in k:steps=['M-PESA','Lipa na M-PESA','Pochi la Biashara','Enter '+no,'Amount & PIN']
    elif 'till' in k or 'buy goods' in k:steps=['M-PESA','Lipa na M-PESA','Buy Goods','Till '+no,'Amount & PIN']
    elif 'paybill' in k or 'pay bill' in k:steps=['M-PESA','Lipa na M-PESA','Pay Bill','Business '+no,'Account '+unit,'Amount & PIN']
    elif 'bank' in k:steps=[]
    else:steps=['M-PESA','Send Money','Enter '+no,'Amount & PIN']
    flow=('<div class="flow" aria-label="Steps">'+'<i>›</i>'.join('<span>'+E(x)+'</span>' for x in steps)+'</div>') if steps and no else ''
    box='<div class="paybox"><div><div class="sub">'+E(name)+'</div><div class="no">'+E(no)+'</div></div>'+(('<button class="btn" type="button" data-copy="'+E(no)+'">'+ico('copy',18)+'Copy</button>') if no else '')+'</div>'
    return card(ico('wallet')+'How to pay',box+flow+'<div class="sub" style="margin-top:10px">Pay from your registered phone number so the payment is matched to your house.</div>')
def usage_card(t,cur):
    uid=t.get('unitId');mi=(t.get('moveIn') or '')[:7];ms=[];m=cur
    for _ in range(6):
        if m<mi:break
        ms.append(m);m=prevm(m)
    ms.reverse();out=''
    for k,name,col,icon in(('w','Water','blue','drop'),('e','Electricity','amber','bolt')):
        vals=[(m,used(reading(uid,m),k)) for m in ms]
        if not any(v for _,v in vals):continue
        mx=max(v or 0 for _,v in vals) or 1
        bars=''.join('<div><span class="v">%s</span><b class="%s" style="height:%dpx"></b><span>%s</span></div>'%('{:,.0f}'.format(v) if v is not None else '–',col,4+round((v or 0)/mx*78),mshort(m)) for m,v in vals)
        out+='<div class="sub" style="display:flex;align-items:center;gap:6px;margin-top:6px;font-weight:700">'+ico(icon,16)+name+' — units used each month</div><div class="chart">'+bars+'</div>'
    return card(ico('chart')+'Your water and electricity use',out) if out else ''
def t_home(tid):
    t=DB['tenants'][tid];s=ST();cur=today().strftime('%Y-%m');L=ledger(tid);b=bill(tid,cur,L)
    first=(t.get('name') or '').split()[0] if t.get('name') else ''
    body=''
    for n in active_notices()[:5]:
        new=bool(n.get('date')) and (today()-datetime.date.fromisoformat(n['date'][:10])).days<=3
        body+=card(ico('megaphone')+E(n.get('title'))+(' <span class="pill vio">New</span>' if new else ''),'<div>'+E(n.get('body')).replace('\n','<br>')+'</div><div class="sub" style="margin-top:8px">'+dl(n.get('date'))+'</div>','notice')
    due=b['due'];total=b['total'];paid=b['paid'];dd=due_date(t,cur);days=(datetime.date.fromisoformat(dd)-today()).days
    if due>0:
        amt_label,amt='Amount due',due
        if days>0:when='Due in %d day%s · %s'%(days,'' if days==1 else 's',dl(dd));tone,st=('warn','Partly paid') if paid>0 else ('info','Not paid yet')
        elif days==0:when='Due today';tone,st=('warn','Partly paid') if paid>0 else ('warn','Due today')
        else:when='%d day%s late · was due %s'%(-days,'' if days==-1 else 's',dl(dd));tone,st='bad','Overdue'
    else:
        amt_label,amt=('All paid up',0) if round(due)==0 else ('In credit',-due);when='Nothing to pay right now' if round(due)==0 else 'You have paid ahead';tone,st='ok','Paid'
    pct=100 if total<=0 or due<=0 else max(0,min(100,round(paid/total*100)))
    hero='<div class="row"><span class="sub" style="font-weight:700">'+amt_label+'</span><span class="pill '+tone+'">'+st+'</span></div>'
    hero+='<div class="big">KES <span data-count="%d">%s</span></div>'%(round(amt),money(amt))
    hero+='<div class="sub" style="display:flex;align-items:center;gap:6px;margin-top:4px">'+ico('clock',15)+E(when)+'</div>'
    if total>0:hero+='<div class="bar %s"><i data-w="%d"></i></div><div class="sub">Paid %s of %s this month</div>'%(tone,pct,kes(paid),kes(total))
    pen=num(s.get('penaltyAmt'))
    if due>0 and pen>0:
        lastday=datetime.date.fromisoformat(dd)+datetime.timedelta(days=grace())
        if today()<=lastday:hero+='<div class="late warn">Pay by '+dl(str(lastday))+' to avoid a '+kes(pen)+' late fee.</div>'
    body+=card('',hero)
    body+=('<section class="card" id="a2hs" hidden><div class="h">'+ico('home')+'Keep this on your phone</div>'
           '<div class="sub" style="margin-bottom:10px">Add this page to your Home screen and it opens like an app — no typing next time.</div>'
           '<div class="flow" style="margin:0 0 12px"><span>Chrome ⋮ menu</span><i>›</i><span>Add to Home screen</span><i>›</i><span>Add</span></div>'
           '<button class="btn ghost full" type="button" onclick="try{localStorage.setItem(\'a2hs\',\'1\')}catch(e){}this.closest(\'section\').hidden=true">Done</button></section>'
           '<script>(()=>{let d=false;try{d=localStorage.getItem("a2hs")==="1"}catch(e){}if(!d&&!matchMedia("(display-mode: standalone)").matches)document.getElementById("a2hs").hidden=false})()</script>')
    body+=pay_card(t)
    lab,amount=due_label(b)
    lines=bill_lines(b) or '<div class="empty">No charges yet this month.</div>'
    body+=card(ico('bill')+E(ml(cur))+' bill<a class="more" href="/bill/'+cur+'">Full bill ›</a>',lines+'<div class="li tot"><div class="grow">'+lab+'</div><b>'+amount+'</b></div>')
    body+=usage_card(t,cur)
    P=sorted([(pid,p) for pid,p in DB['payments'].items() if p.get('tenantId')==tid],key=lambda x:(x[1].get('date',''),x[1].get('created',0)),reverse=True)[:3]
    if P:body+=card(ico('receipt')+'Latest receipts<a class="more" href="/receipts">All ›</a>',''.join(line('check','ok',rno(p)+' · '+kes(num(p.get('amount'))),dl(p.get('date'))+' · '+(p.get('method') or ''),'','/receipt/'+pid) for pid,p in P))
    R=[r for r in DB['requests'].values() if r.get('tenantId')==tid and r.get('status','open')!='fixed']
    if R:body+=card(ico('wrench')+'Repairs<a class="more" href="/repairs">View ›</a>','<div class="sub">%d request%s being handled. Your landlord updates them here.</div>'%(len(R),'' if len(R)==1 else 's'))
    else:body+=card(ico('wrench')+'Something not working?','<div class="sub" style="margin-bottom:10px">Report a leak, a broken lock or a power problem with a photo.</div><a class="btn ghost full" href="/repairs">Report a problem</a>')
    return tpage(tid,'home',E(greet()+(', '+first if first else '')),body)
def t_bills(tid):
    t=DB['tenants'][tid];cur=today().strftime('%Y-%m');mi=(t.get('moveIn') or '')[:7];L=ledger(tid)
    if not mi:return tpage(tid,'bills','Your bills',card('','<div class="empty">No bills yet.</div>'))
    bal=L[-1]['bal'] if L else 0;billed=sum(r['dr'] for r in L);paid=sum(r['cr'] for r in L)
    stats='<div class="stats"><div class="stat"><div class="k">%s</div><div class="v" style="color:var(%s)">%s</div></div><div class="stat"><div class="k">Billed</div><div class="v">%s</div></div><div class="stat"><div class="k">Paid</div><div class="v">%s</div></div></div><div class="sub" style="margin-top:8px">Since you moved in on %s</div>'%('Balance now' if bal>=0 else 'In credit','--red' if bal>0 else '--pri',money(abs(bal)),money(billed),money(paid),dl(t.get('moveIn')))
    rows='';m=cur;n=0
    while m>=mi and n<36:
        b=bill(tid,m,L);lab,cls=status(b);charged=sum(r['dr'] for r in b['items'])
        rows+='<a class="li" href="/bill/'+m+'"><span class="ic vio">'+ico('bill',20)+'</span><div class="grow"><div style="font-weight:800">'+ml(m)+'</div><div class="sub">Charged '+kes(charged)+' · Paid '+kes(b['paid'])+'</div></div><span class="pill '+cls+'">'+lab+'</span><span class="chev">'+ico('chev',18)+'</span></a>'
        m=prevm(m);n+=1
    return tpage(tid,'bills','Your bills',card('',stats)+card(ico('bill')+'Month by month',rows))
def slip_head(title,no_label,no,date_label,date):
    s=ST();h='<div class="c b xl">'+E(s.get('name') or 'Rent')+'</div>'
    for x in(s.get('address'),('Tel: '+s['phone']) if s.get('phone') else '',('PIN: '+s['pin']) if s.get('pin') else ''):
        if x:h+='<div class="c sm">'+E(x)+'</div>'
    return h+'<hr><div class="c b">'+E(title)+'</div><div class="lr"><span>'+no_label+'</span><span>'+E(no)+'</span></div><div class="lr"><span>'+date_label+'</span><span>'+E(date)+'</span></div><hr>'
def t_bill(tid,m):
    t=DB['tenants'][tid];s=ST();b=bill(tid,m);unit=unit_label(t);lab,cls=status(b)
    stamp={'Paid':'PAID','In credit':'PAID','Partly paid':'PART PAID','Not paid':'UNPAID'}[lab]
    x='<div class="slip">'+slip_head('RENT BILL — '+ml(m).upper(),'No.','INV-'+m.replace('-','')+'-'+re.sub(r'[^A-Za-z0-9]','',unit).upper(),'Due by',dl(due_date(t,m)))
    x+='<div class="lr" style="align-items:center"><div><div class="b">To: '+E(t.get('name'))+'</div><div>Unit: '+E(unit)+'</div></div><span class="stamp '+cls+'">'+stamp+'</span></div><hr>'
    x+='<div class="lr"><span>Balance b/f</span><span>'+m2(b['bf'])+'</span></div>'
    for r in b['items']:
        name,detail,_,_=describe(r);x+='<div class="lr"><span>'+E(name)+'</span><span>'+m2(r['dr'])+'</span></div>'+('<div class="sm">&nbsp;&nbsp;'+E(detail)+'</div>' if detail else '')
    x+='<hr><div class="lr b"><span>TOTAL</span><span>'+m2(b['total'])+'</span></div>'
    for r in b['pays']:x+='<div class="lr sm"><span>Less: paid '+dl(r['date'])+'</span><span>-'+m2(r['cr'])+'</span></div>'
    l2,_=due_label(b);x+='<hr class="d"><div class="lr b xl"><span>'+('AMOUNT DUE' if b['due']>0 else l2.upper())+'</span><span>KES '+m2(abs(b['due']))+'</span></div>'
    if s.get('payName') or s.get('payNo'):x+='<hr><div class="c sm">PAY VIA</div><div class="c b">'+E(s.get('payName'))+'</div><div class="c b xl">'+E(s.get('payNo'))+'</div>'
    x+='<hr><div class="c sm">Thank you.</div></div>'
    x+='<div class="btns noprint" style="max-width:380px;margin:0 auto 12px"><button class="btn" type="button" onclick="print()">'+ico('print',18)+'Print / save</button><a class="btn ghost" href="/bills">All bills</a></div>'
    return tpage(tid,'bills',E(ml(m))+' bill','<div style="padding-top:20px">'+x+'</div>',back='/bills')
def t_receipts(tid):
    P=sorted([(pid,p) for pid,p in DB['payments'].items() if p.get('tenantId')==tid],key=lambda x:(x[1].get('date',''),x[1].get('created',0)),reverse=True)
    tot=sum(num(p.get('amount')) for _,p in P)
    head=card('','<div class="row"><div><div class="sub" style="font-weight:700">Total paid</div><div class="big">KES <span data-count="%d">%s</span></div></div><span class="ic ok" style="width:52px;height:52px;border-radius:16px">%s</span></div><div class="sub" style="margin-top:6px">%d payment%s · tap one to see the receipt</div>'%(round(tot),money(tot),ico('receipt',26),len(P),'' if len(P)==1 else 's'))
    rows=''.join(line('check','ok',rno(p)+' · '+kes(num(p.get('amount'))),dl(p.get('date'))+' · '+(p.get('method') or '')+((' · '+p['ref']) if p.get('ref') else ''),'','/receipt/'+pid) for pid,p in P)
    return tpage(tid,'receipts','Your receipts',head+card(ico('receipt')+'Payments',rows or '<div class="empty">No payments recorded yet.</div>'))
def t_receipt(tid,pid):
    t=DB['tenants'][tid];p=DB['payments'][pid];s=ST();amt=num(p.get('amount'));L=ledger(tid)
    bal=next((r['bal'] for r in L if r.get('id')==pid),L[-1]['bal'] if L else 0)
    fw=p.get('forWhat') or 'Rent'
    if 'rent' in fw.lower():fw+=' — '+ml(p.get('date','')[:7]) if re.match(r'\d{4}-\d{2}',p.get('date','')) else ''
    x='<div class="slip">'+slip_head('CASH RECEIPT' if p.get('method')=='Cash' else 'OFFICIAL RECEIPT','No.',rno(p),'Date',dl(p.get('date')))
    x+='<div class="lr" style="align-items:center"><div><div class="b">Tenant: '+E(t.get('name'))+'</div><div>Unit: '+E(unit_label(t))+'</div></div><span class="stamp ok">PAID</span></div><hr>'
    x+='<div class="lr"><span>'+E(fw)+'</span><span>'+m2(amt)+'</span></div><hr class="d">'
    x+='<div class="lr b xl"><span>PAID</span><span>KES '+m2(amt)+'</span></div><div class="sm" style="font-style:italic;margin-top:4px">'+E(amt_words(amt))+'</div><hr>'
    x+='<div class="lr"><span>Paid by</span><span>'+E(p.get('method'))+'</span></div>'
    if p.get('ref'):x+='<div class="lr"><span>Ref</span><span>'+E(p['ref'])+'</span></div>'
    x+='<div class="lr b"><span>'+('Credit' if bal<0 else 'Balance')+'</span><span>KES '+m2(abs(bal))+'</span></div>'
    if p.get('receivedBy'):x+='<div style="margin-top:8px">Received by: '+E(p['receivedBy'])+'</div>'
    x+='<hr><div class="c sm">'+E(s.get('receiptFooter') or 'Thank you for your payment.')+'</div></div>'
    x+='<div class="btns noprint" style="max-width:380px;margin:0 auto 12px"><button class="btn" type="button" onclick="print()">'+ico('print',18)+'Print / save</button><a class="btn ghost" href="/receipts">All receipts</a></div>'
    return tpage(tid,'receipts','Receipt '+E(rno(p)),'<div style="padding-top:20px">'+x+'</div>',back='/receipts')
CATS=[('Water / plumbing','drop'),('Electricity','bolt'),('Door / window / lock','key'),('Toilet / drainage','toilet'),('Security','shield'),('Other','dots')]
RQ={'open':('Received','warn'),'progress':('In progress','info'),'fixed':('Fixed','ok')}
def cat_icon(c):return next((i for n,i in CATS if n==c),'wrench')
def t_repairs(tid):
    s=ST();ph=p9(s.get('phone'))
    cats=''.join('<input type="radio" name="cat" id="c%d" value="%s"%s><label for="c%d">%s%s</label>'%(i,E(n),' checked' if i==0 else '',i,ico(ic,22),E(n)) for i,(n,ic) in enumerate(CATS))
    form=('<form id="rq" novalidate><div class="cats" role="radiogroup" aria-label="What is the problem about?">'+cats+'</div>'
          '<label class="f" for="rq_text">What is wrong?</label><textarea id="rq_text" rows="3" maxlength="1000" placeholder="e.g. The kitchen tap is leaking"></textarea>'
          '<label class="photo" for="rq_photo"><span id="rq_prev" style="display:flex;align-items:center;gap:10px">'+ico('camera')+'Add a photo (optional)</span></label><input id="rq_photo" type="file" accept="image/*" style="display:none">'
          '<button class="btn full" type="submit">Send to landlord</button></form>')
    if len(ph)==9:form+='<div class="sub" style="margin-top:10px">Emergency (fire, flooding, break-in)? <a href="tel:+254'+ph+'">Call the landlord</a> right away.</div>'
    mine=sorted([(rid,r) for rid,r in DB['requests'].items() if r.get('tenantId')==tid],key=lambda x:x[1].get('created',''),reverse=True)
    lst=''
    for rid,r in mine:
        lab,cls=RQ.get(r.get('status','open'),RQ['open'])
        tl=''.join('<div><b>'+E(RQ.get(u.get('status'),(u.get('status'),''))[0])+'</b> · '+dl(u.get('at'))+(' — '+E(u.get('note')) if u.get('note') and u.get('note')!='Reported' else '')+'</div>' for u in r.get('updates',[]))
        lst+=('<div class="li" style="align-items:flex-start;display:block"><div class="row"><span style="display:flex;align-items:center;gap:10px"><span class="ic '+cls+'">'+ico(cat_icon(r.get('cat')),20)+'</span><span><b>'+E(r.get('cat'))+'</b><br><span class="sub">'+dl(r.get('date'))+'</span></span></span><span class="pill '+cls+'">'+lab+'</span></div>'
              +('<div style="margin-top:8px">'+E(r.get('text')).replace('\n','<br>')+'</div>' if r.get('text') else '')
              +('<img class="thumb" src="/t/file/'+E(r['photo'])+'" alt="Your photo">' if r.get('photo') else '')+'<div class="tl">'+tl+'</div></div>')
    body=card(ico('wrench')+'Report a problem',form)+card(ico('clock')+'Your requests',lst or '<div class="empty">Nothing reported yet.</div>')
    js="""<script>(()=>{const f=document.getElementById('rq');if(!f)return;const inp=document.getElementById('rq_photo'),prev=document.getElementById('rq_prev');let photo='';
const shrink=file=>new Promise((res,rej)=>{const u=URL.createObjectURL(file),img=new Image();img.onload=()=>{const k=Math.min(1,1280/Math.max(img.width,img.height)),c=document.createElement('canvas');c.width=Math.round(img.width*k);c.height=Math.round(img.height*k);c.getContext('2d').drawImage(img,0,0,c.width,c.height);URL.revokeObjectURL(u);res(c.toDataURL('image/jpeg',.8))};img.onerror=rej;img.src=u});
inp.addEventListener('change',async()=>{const file=inp.files[0];if(!file)return;prev.textContent='Preparing photo…';try{photo=await shrink(file);prev.innerHTML='<img src="'+photo+'" alt=""> Photo added — tap to change'}catch(e){photo='';prev.textContent='Could not read that photo — try another'}});
f.addEventListener('submit',async e=>{e.preventDefault();const b=f.querySelector('button[type=submit]'),c=f.querySelector('input[name=cat]:checked'),text=document.getElementById('rq_text').value.trim();if(!text&&!photo){toast('Describe the problem or add a photo');return}b.disabled=true;b.textContent='Sending…';try{const r=await fetch('/t/request',{method:'POST',headers:{'Content-Type':'application/json','X-T':'1'},body:JSON.stringify({cat:c?c.value:'Other',text,photo})});const j=await r.json().catch(()=>({}));if(!r.ok)throw new Error(j.error||'Could not send — try again');location.href='/repairs?sent=1'}catch(err){toast(err.message);b.disabled=false;b.textContent='Send to landlord'}});})();</script>"""
    return tpage(tid,'repairs','Repairs',body).replace('</body>',js+'</body>')
def t_me(tid):
    t=DB['tenants'][tid];s=ST();unit=unit_label(t);cur=today().strftime('%Y-%m')
    prof='<div class="row" style="justify-content:flex-start;gap:14px"><span class="ic ok" style="width:56px;height:56px;border-radius:50%;font-weight:800;font-size:20px">'+E(initials(t.get('name')))+'</span><div><div style="font-weight:800;font-size:18px">'+E(t.get('name'))+'</div><div class="sub">'+E(t.get('phone'))+(' · House '+E(unit) if unit else '')+'</div></div></div>'
    dd=due_day(t);pen=num(s.get('penaltyAmt'))
    kv=[('Moved in',dl(t.get('moveIn'))),('Rent',kes(rent_for(t,cur))+' a month'),('Rent due','On the '+ordinal(dd)+' of every month'),('Deposit held',kes(num(t.get('deposit'))) if num(t.get('deposit')) else 'None recorded'),('Notice to leave',s.get('notice') or 'One (1) month, in writing')]
    if pen:kv.append(('Late fee',kes(pen)+' if unpaid %d days after the due date'%grace()))
    ten='<div class="kv">'+''.join('<span>'+E(k)+'</span><span>'+E(v)+'</span>' for k,v in kv)+'</div>'
    docs=''.join(line('file','vio',d.get('label') or 'Document',(d.get('name') or '')+(' · '+dl(d.get('added')) if d.get('added') else ''),'','/t/file/'+E(d['asset'])) for d in t.get('docs',[]) if d.get('asset'))
    ph=p9(s.get('phone'));ll=s.get('landlord') or s.get('collector') or s.get('name') or 'Landlord'
    cont='<div style="font-weight:800">'+E(ll)+'</div>'+('<div class="sub" style="margin-bottom:10px">'+E(s.get('phone'))+'</div><div class="btns"><a class="btn ghost" href="tel:+254'+ph+'">'+ico('phone',18)+'Call</a><a class="btn wa" href="https://wa.me/254'+ph+'?text='+quote('Hello, this is '+(t.get('name') or '')+' from House '+unit+'.')+'">'+ico('chat',18)+'WhatsApp</a></div>' if len(ph)==9 else '')
    body=card('',prof)+card(ico('home')+'Your tenancy',ten)+card(ico('file')+'Your documents',docs or '<div class="empty">No documents yet. Ask your landlord for a copy of your agreement.</div>')+card(ico('phone')+'Your landlord',cont)
    body+='<a class="btn out full" href="/logout" style="margin:4px 0 16px">'+ico('logout',18)+'Log out</a><div class="sub" style="text-align:center;margin-bottom:8px">Keep your PIN private. Ask your landlord for a new one if someone else knows it.</div>'
    return tpage(tid,'me','My account',body)
def login_page(kind,msg=''):
    biz=E(ST().get('name') or 'Rent')
    if kind=='tenant':
        action,heading,foot='/login','Tenant login','Your PIN was sent to you by your landlord on WhatsApp.'
        fields=('<label class="f" for="ph">Your phone number</label><input id="ph" name="phone" type="tel" inputmode="tel" autocomplete="tel" placeholder="07XX XXX XXX" required>'
                '<label class="f" for="pin">PIN</label><input id="pin" name="pin" type="password" inputmode="numeric" autocomplete="current-password" placeholder="6-digit PIN" required>')
    else:
        action,heading,foot='/admin/login','Landlord login',''
        fields='<label class="f" for="pw">Password</label><input id="pw" name="password" type="password" autocomplete="current-password" required>'
    return (HEAD(heading)+'<body class="plain"><div class="login"><form class="card" method="post" action="'+action+'"><div class="logo">'+ico('home',30)+'</div>'
            '<div style="text-align:center"><div class="sub" style="font-weight:700">'+biz+'</div><h1 style="margin:2px 0 14px;font-size:22px">'+heading+'</h1></div>'
            +('<div class="err" role="alert">'+E(msg)+'</div>' if msg else '')+fields+'<button class="btn full" style="margin-top:16px">Log in</button>'
            +('<p class="sub" style="text-align:center;margin:12px 0 0">'+foot+'</p>' if foot else '')+'</form></div>'+TJS+'</body></html>')
def tenant_login(msg=''):return login_page('tenant',msg)
def admin_login(msg=''):return login_page('admin',msg)
def sniff(raw):
    if raw[:4]==b'%PDF':return 'application/pdf'
    if raw[:4]==b'\x89PNG':return 'image/png'
    if raw[8:12]==b'WEBP':return 'image/webp'
    if raw[:3]==b'GIF':return 'image/gif'
    return 'image/jpeg'
def tenant_files(tid):
    t=DB['tenants'].get(tid,{})
    return {d.get('asset') for d in t.get('docs',[]) if d.get('asset')}|{r.get('photo') for r in DB['requests'].values() if r.get('tenantId')==tid and r.get('photo')}
SHIM="""<script>(()=>{const subs=[];let last={},data=null;
const api=async(m,u,b,raw)=>{const r=await fetch(u,{method:m,headers:{'X-App':'1',...(raw?{'Content-Type':raw}:{})},body:raw?b:b&&JSON.stringify(b)});if(r.status===401){location.href='/admin';throw 0}if(!r.ok)throw new Error('Server error '+r.status);return r.json()};
const fire=()=>data&&subs.forEach(s=>{const j=JSON.stringify(data[s.k]);if(s.j!==j){s.j=j;s.f(JSON.parse(j))}});
const pull=async()=>{try{data=await api('GET','/api/db');fire()}catch(e){}};
const sub=(k,f)=>{subs.push({k,f});data?fire():pull()};setInterval(pull,5000);
const db={collection:c=>({doc:i=>({set:async o=>{await api('PUT','/api/db/'+c+'/'+i,o);await pull()},delete:async()=>{await api('DELETE','/api/db/'+c+'/'+i);await pull()}}),onSnapshot:f=>sub(c,o=>f({docs:Object.entries(o).map(([id,v])=>({id,data:()=>v})),metadata:{fromCache:false}}))}),
doc:()=>({set:async o=>{await api('PUT','/api/db/meta/settings',o);await pull()},onSnapshot:f=>sub('settings',o=>f({exists:true,data:()=>o}))})};
const caps={db,user:{canEdit:async()=>true},downloads:{save:async({filename,data})=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([data],{type:data.type}));a.download=filename;a.click()}},
assets:{upload:async(b,{type})=>api('POST','/api/upload',b,type),delete:async i=>api('DELETE','/api/file/'+i)}};
window.claude={use:async n=>caps[n]};
addEventListener('DOMContentLoaded',()=>document.body.insertAdjacentHTML('beforeend','<a href=/admin/pins style="position:fixed;right:8px;top:64px;z-index:4;font-size:12px">Tenant PINs</a>'))})();</script>"""
class H(BaseHTTPRequestHandler):
    def send(s,body,code=200,type='text/html; charset=utf-8',hdr={}):
        b=body if isinstance(body,bytes) else body.encode()
        s.send_response(code)
        for k,v in {'Content-Type':type,'Content-Length':len(b),'Cache-Control':'no-store','X-Content-Type-Options':'nosniff',**hdr}.items():s.send_header(k,str(v))
        s.end_headers();s.wfile.write(b)
    def js(s,o,code=200):s.send(json.dumps(o),code,'application/json')
    def go(s,to,cookie=None):s.send('',303,hdr={'Location':to,**({'Set-Cookie':cookie} if cookie else {})})
    def who(s):
        m=re.search(r'sid=([\w-]+)',s.headers.get('Cookie',''));x=SESS.get(m and m.group(1))
        return x[0] if x and x[1]>time.time() else None
    def start(s,who,to):
        sid=secrets.token_urlsafe(32);SESS[sid]=(who,time.time()+43200)
        sec='; Secure' if s.headers.get('X-Forwarded-Proto')=='https' else ''
        s.go(to,f'sid={sid}; Path=/; HttpOnly; SameSite=Lax; Max-Age=43200{sec}')
    def body(s):
        n=int(s.headers.get('Content-Length') or 0)
        if n>15_000_000:raise ValueError('too large')
        return s.rfile.read(n)
    def do_GET(s):
        u=s.who();p=s.path.split('?')[0];HOST[0]=("https" if s.headers.get("X-Forwarded-Proto")=="https" else "http")+"://"+s.headers.get("Host","")
        with LOCK:
            tenant=u in DB['tenants']
            if p=='/manifest.webmanifest':return s.send(manifest(),type='application/manifest+json')
            if p in('/icon-192.png','/icon-512.png','/apple-touch-icon.png') and os.path.exists(ROOT+p):
                return s.send(open(ROOT+p,'rb').read(),type='image/png',hdr={'Cache-Control':'public, max-age=86400'})
            if p=='/':return s.send(t_home(u) if tenant else tenant_login())
            if p=='/logout':
                return s.go('/','sid=; Path=/; Max-Age=0')
            if p in('/bills','/receipts','/repairs','/me') or re.match(r'/(bill|receipt|t/file)/',p):
                if not tenant:return s.go('/')
                if p=='/bills':return s.send(t_bills(u))
                if p=='/receipts':return s.send(t_receipts(u))
                if p=='/repairs':return s.send(t_repairs(u))
                if p=='/me':return s.send(t_me(u))
                m=re.fullmatch(r'/bill/(\d{4}-\d{2})',p);t=DB['tenants'][u]
                if m and (t.get('moveIn') or '9')[:7]<=m[1]<=today().strftime('%Y-%m'):return s.send(t_bill(u,m[1]))
                m=re.fullmatch(r'/receipt/([\w.~:@+-]+)',p)
                if m and DB['payments'].get(m[1],{}).get('tenantId')==u:return s.send(t_receipt(u,m[1]))
                m=re.fullmatch(r'/t/file/(\w+)',p)
                if m and m[1] in tenant_files(u) and os.path.exists(DATA+'/files/'+m[1]):
                    raw=open(DATA+'/files/'+m[1],'rb').read();return s.send(raw,type=sniff(raw),hdr={'Content-Disposition':'inline'})
                return s.send(tpage(u,'',"Not found",card('','<div class="empty">That page isn’t available.</div><a class="btn ghost full" href="/">Go home</a>')),404)
            if p=='/admin':
                if u!='*':return s.send(admin_login())
                return s.send(open(ROOT+'/app.html',encoding='utf-8').read().replace('<head>','<head>'+SHIM,1))
            if u!='*':return s.send('Login required',401)
            if p=='/admin/pins':return s.send(pins_page())
            if p=='/api/db':return s.js(DB)
            m=re.fullmatch(r'/_blob/(\w+)',p)
            if m and os.path.exists(DATA+'/files/'+m[1]):
                raw=open(DATA+'/files/'+m[1],'rb').read()
                return s.send(raw,type=sniff(raw))
            s.send('Not found',404)
    def tenant_request(s,u,raw):
        if u not in DB['tenants']:return s.js({'error':'Please log in again'},401)
        if s.headers.get('X-T')!='1':return s.js({},403)
        try:f=json.loads(raw or b'{}')
        except ValueError:return s.js({'error':'Something went wrong — try again'},400)
        cat=str(f.get('cat') or 'Other')[:40];text=str(f.get('text') or '').strip()[:1000];photo=str(f.get('photo') or '')
        if cat not in[n for n,_ in CATS]:cat='Other'
        if not text and not photo:return s.js({'error':'Describe the problem or add a photo'},400)
        with LOCK:
            if len([r for r in DB['requests'].values() if r.get('tenantId')==u and time.time()-num(r.get('ts'))<86400])>=5:
                return s.js({'error':'You have sent 5 requests today. Please call your landlord.'},429)
            pid=''
            if photo:
                m=re.match(r'data:image/(?:jpeg|png|webp);base64,([A-Za-z0-9+/=]+)$',photo)
                if not m:return s.js({'error':'That photo could not be read'},400)
                data=base64.b64decode(m[1])
                if len(data)>4_000_000:return s.js({'error':'That photo is too large'},400)
                if not(data[:3]==b'\xff\xd8\xff' or data[:4]==b'\x89PNG' or data[8:12]==b'WEBP'):return s.js({'error':'That photo could not be read'},400)
                pid=secrets.token_hex(16)
                with open(DATA+'/files/'+pid,'wb') as fh:fh.write(data)
            t=DB['tenants'][u];at=now().isoformat(timespec='seconds')
            DB['requests']['q'+secrets.token_hex(6)]={'tenantId':u,'unitId':t.get('unitId',''),'cat':cat,'text':text,'photo':pid,'status':'open','date':str(today()),'created':at,'ts':time.time(),'updates':[{'at':at,'status':'open','note':'Reported'}]}
            commit()
        return s.js({'ok':True})
    def write(s,method):
        u=s.who();p=s.path;raw=s.body();ip=s.headers.get('CF-Connecting-IP') or s.client_address[0]
        if p in('/login','/admin/login'):
            f={k:v[0] for k,v in parse_qs(raw.decode()).items()};admin=p=='/admin/login'
            keys=[ip,'admin' if admin else p9(f.get('phone'))]
            with LOCK:
                if any(len([x for x in FAIL.get(k,[]) if x>time.time()-900])>=5 for k in keys):return s.send(admin_login('Too many tries. Wait 15 minutes and try again.') if admin else tenant_login('Too many tries. Wait 15 minutes and try again.'),429)
                if admin:
                    if hmac.compare_digest(hp(f.get('password',''),ADMIN['salt']),ADMIN['hash']):return s.start('*','/admin')
                else:
                    for tid,t in DB['tenants'].items():
                        if not t.get('moveOut') and p9(t.get('phone'))==keys[1] and tid in PINS and hmac.compare_digest(PINS[tid],f.get('pin','')):return s.start(tid,'/')
                for k in keys:FAIL.setdefault(k,[]).append(time.time())
            return s.send(admin_login('Wrong password') if admin else tenant_login('Wrong phone number or PIN'))
        if p=='/t/request' and method=='POST':return s.tenant_request(u,raw)
        if u!='*':return s.send('Login required',401)
        with LOCK:
            if p=='/admin/reset':
                PINS.pop(parse_qs(raw.decode())['id'][0],None);return s.go('/admin/pins')
            if s.headers.get('X-App')!='1':return s.js({},403)
            if p=='/api/upload':
                i=secrets.token_hex(16)
                with open(DATA+'/files/'+i,'wb') as fh:fh.write(raw)
                return s.js({'id':i,'contentType':s.headers.get('Content-Type'),'sizeBytes':len(raw)})
            m=re.fullmatch(r'/api/file/(\w+)',p)
            if m and method=='DELETE':
                if os.path.exists(DATA+'/files/'+m[1]):os.remove(DATA+'/files/'+m[1])
                return s.js({})
            m=re.fullmatch(r'/api/db/(\w+)/([\w.~:@+-]+)',p)
            if not m:return s.js({},404)
            c,i=m.groups()
            if c=='meta' and i=='settings' and method=='PUT':DB['settings']=json.loads(raw)
            elif c in COLS:
                if method=='PUT':DB[c][i]=json.loads(raw)
                else:DB[c].pop(i,None)
            else:return s.js({},404)
            commit();s.js({})
    def do_POST(s):s.write('POST')
    def do_PUT(s):s.write('PUT')
    def do_DELETE(s):s.write('DELETE')
def set_password(pw):
    global ADMIN
    salt=secrets.token_hex(16);ADMIN={'salt':salt,'hash':hp(pw,salt)};save('admin.json',ADMIN)
if __name__=='__main__':
    import sys
    envpw=os.environ.get('ADMIN_PASSWORD','')
    if envpw:
        # Password from the deployment's environment variables (Homedroid). Changing it there and restarting changes the login.
        if len(envpw)<8:raise SystemExit('ADMIN_PASSWORD must be at least 8 characters.')
        if not ADMIN or not hmac.compare_digest(hp(envpw,ADMIN['salt']),ADMIN['hash']):set_password(envpw);print('Landlord password set from ADMIN_PASSWORD.',flush=True)
    elif not ADMIN:
        if not sys.stdin.isatty():raise SystemExit('No landlord password yet. Add ADMIN_PASSWORD (8+ characters) to the environment variables, then restart.')
        import getpass
        pw=getpass.getpass('Create landlord password (8+ characters): ')
        if len(pw)<8:raise SystemExit('Too short')
        set_password(pw)
    print('Records kept in',DATA,flush=True)
    print('Running on port',PORT,flush=True);ThreadingHTTPServer(('0.0.0.0',PORT),H).serve_forever()
