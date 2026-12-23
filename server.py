#!/usr/bin/env python3
"""Rent app server: landlord at /admin, tenants at /. Python standard library only."""
import json,os,re,time,secrets,hashlib,hmac,threading,shutil,datetime,html
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from urllib.parse import parse_qs,quote
ROOT=os.path.dirname(os.path.abspath(__file__));PORT=int(os.environ.get('PORT') or 8910)
# Records live in RENT_DATA when it is set (e.g. ~/rentapp-data), so updating or redeploying the app never touches them.
DATA=os.path.abspath(os.path.expanduser(os.environ.get('RENT_DATA') or ROOT+'/data'))
try:os.makedirs(DATA+'/files',exist_ok=True);os.makedirs(DATA+'/backup',exist_ok=True)
except OSError as e:raise SystemExit('Cannot use the records folder %s (%s). Set RENT_DATA to a folder the app can write to.'%(DATA,e))
COLS=['units','tenants','payments','charges','readings','expenses'];LOCK=threading.RLock();SESS={};FAIL={}
def load(name,d):
    try:
        with open(DATA+'/'+name) as f:return json.load(f)
    except FileNotFoundError:return d
def save(name,o):
    with open(DATA+'/'+name+'.tmp','w') as f:json.dump(o,f)
    os.replace(DATA+'/'+name+'.tmp',DATA+'/'+name)
DB=load('db.json',{**{c:{} for c in COLS},'settings':{}});PINS=load('pins.json',{});ADMIN=load('admin.json',None)
def hp(p,salt):return hashlib.pbkdf2_hmac('sha256',p.encode(),bytes.fromhex(salt),200000).hex()
def commit():
    day=DATA+'/backup/db-%s.json'%datetime.date.today()
    if os.path.exists(DATA+'/db.json') and not os.path.exists(day):shutil.copy(DATA+'/db.json',day)
    save('db.json',DB)
def p9(s):return re.sub(r'\D','',str(s or ''))[-9:]
def num(v):
    try:return float(str(v).replace(',',''))
    except ValueError:return 0.0
E=lambda s:html.escape(str(s or ''))
# ---- tenant accounts (same rules as the app) ----
def rent_for(t,m):
    h=sorted([x for x in t.get('rentHistory',[]) if x['from']<=m],key=lambda x:x['from'])
    return num(h[-1]['rent'] if h else t.get('rent'))
def nxt(m):
    y,mo=map(int,m.split('-'));return '%d-%02d'%(y+(mo==12),mo%12+1)
def ledger(tid):
    t=DB['tenants'][tid];today=datetime.date.today();cur=today.strftime('%Y-%m');end=cur+'-31';mi=t.get('moveIn')
    if not mi:return []
    bym=DB['settings'].get('rentCycle')!='calendar';day=min(28,int(mi[8:10])) if bym else 1
    R=[]
    if num(t.get('opening')) and mi<=end:R.append((mi,0,'Arrears brought in',num(t['opening']),0))
    last=min((t.get('moveOut') or cur)[:7],cur);m=mi[:7]
    while m<=last:
        first=m==mi[:7];y,mo=map(int,m.split('-'));label='Rent '+datetime.date(y,mo,1).strftime('%B %Y')
        if day>1:
            a=datetime.date(y,mo,int(mi[8:10]) if first else day);ny,nm=map(int,nxt(m).split('-'));b=datetime.date(ny,nm,day-1)
            label='Rent %d %s - %d %s %d'%(a.day,a.strftime('%b'),b.day,b.strftime('%b'),b.year)
        R.append((mi if first else '%s-%02d'%(m,day),1,label,rent_for(t,m),0));m=nxt(m)
    for c in DB['charges'].values():
        if c.get('tenantId')==tid and c['date']<=end:R.append((c['date'],2,c.get('desc') or 'Charge',num(c['amount']),0))
    for p in DB['payments'].values():
        if p.get('tenantId')==tid and p['date']<=end:
            tag=('Receipt R%05d '%int(p['rno']) if p.get('rno') else '')+(p.get('ref') or p.get('method') or '')
            R.append((p['date'],3,'Payment: '+tag,0,num(p['amount'])))
    R.sort(key=lambda r:(r[0],r[1]));bal=0;out=[]
    for d,_,desc,dr,cr in R:bal+=dr-cr;out.append((d,desc,dr,cr,bal))
    return out
# ---- pages ----
CSS="<meta name=viewport content='width=device-width,initial-scale=1'><style>:root{color-scheme:light dark}body{font:15px system-ui;max-width:640px;margin:auto;padding:16px}input,button,.btn{font:inherit;padding:10px;border-radius:8px;border:1px solid #8886;box-sizing:border-box}input{width:100%;margin:6px 0}button,.btn{background:#1d7a4b;color:#fff;text-decoration:none;display:inline-block}table{width:100%;border-collapse:collapse;font-size:13px}td,th{padding:6px 3px;border-bottom:1px solid #8884;text-align:left}.n{text-align:right}h2{margin:4px 0}</style>"
def page(body):return '<!doctype html><meta charset=utf-8><title>Tenant accounts</title>'+CSS+body
def title():return E(DB['settings'].get('name') or 'Rent')
def login_form(action,fields,msg=''):
    return page(f"<h2>{title()}</h2><p>{E(msg)}</p><form method=post action={action}>{fields}<button>Log in</button></form>")
def tenant_login(msg=''):return login_form('/login',"<input name=phone inputmode=tel placeholder='Your phone number' required><input name=pin type=password inputmode=numeric placeholder=PIN required>",msg)
def admin_login(msg=''):return login_form('/admin/login',"<input name=password type=password placeholder='Landlord password' required>",msg)
def account(tid):
    t=DB['tenants'][tid];s=DB['settings'];L=ledger(tid);bal=L[-1][4] if L else 0
    unit=DB['units'].get(t.get('unitId'),{}).get('label','')
    rows=''.join(f"<tr><td>{d}</td><td>{E(x)}</td><td class=n>{f'{a:,.0f}' if a else ''}</td><td class=n>{f'{c:,.0f}' if c else ''}</td><td class=n>{b:,.0f}</td></tr>" for d,x,a,c,b in reversed(L))
    pay=' '.join(filter(None,[s.get('payName'),s.get('payNo')]))
    return page(f"<h2>{title()}</h2><p>{E(t['name'])} · House {E(unit)}</p><h2>{'Credit' if bal<0 else 'Balance'}: KES {abs(bal):,.0f}</h2><p>Pay via <b>{E(pay)}</b></p><table><tr><th>Date<th>Item<th class=n>Charged<th class=n>Paid<th class=n>Balance</tr>{rows}</table><p><a href=/logout>Log out</a></p>")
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
            if p=='/':return s.send(account(u) if u in DB['tenants'] else tenant_login())
            if p=='/logout':
                return s.go('/','sid=; Path=/; Max-Age=0')
            if p=='/admin':
                if u!='*':return s.send(admin_login())
                return s.send(open(ROOT+'/app.html',encoding='utf-8').read().replace('<head>','<head>'+SHIM,1))
            if u!='*':return s.send('Login required',401)
            if p=='/admin/pins':return s.send(pins_page())
            if p=='/api/db':return s.js(DB)
            m=re.fullmatch(r'/_blob/(\w+)',p)
            if m and os.path.exists(DATA+'/files/'+m[1]):
                raw=open(DATA+'/files/'+m[1],'rb').read()
                t='application/pdf' if raw[:4]==b'%PDF' else 'image/png' if raw[:4]==b'\x89PNG' else 'image/jpeg'
                return s.send(raw,type=t)
            s.send('Not found',404)
    def write(s,method):
        u=s.who();p=s.path;raw=s.body();ip=s.headers.get('CF-Connecting-IP') or s.client_address[0]
        if p in('/login','/admin/login'):
            f={k:v[0] for k,v in parse_qs(raw.decode()).items()};admin=p=='/admin/login'
            keys=[ip,'admin' if admin else p9(f.get('phone'))]
            with LOCK:
                if any(len([x for x in FAIL.get(k,[]) if x>time.time()-900])>=5 for k in keys):return s.send(page('Too many tries. Wait 15 minutes.'),429)
                if admin:
                    if hmac.compare_digest(hp(f.get('password',''),ADMIN['salt']),ADMIN['hash']):return s.start('*','/admin')
                else:
                    for tid,t in DB['tenants'].items():
                        if not t.get('moveOut') and p9(t.get('phone'))==keys[1] and tid in PINS and hmac.compare_digest(PINS[tid],f.get('pin','')):return s.start(tid,'/')
                for k in keys:FAIL.setdefault(k,[]).append(time.time())
            return s.send(admin_login('Wrong password') if admin else tenant_login('Wrong phone or PIN'))
        if u!='*':return s.send('Login required',401)
        with LOCK:
            if p=='/admin/reset':
                PINS.pop(parse_qs(raw.decode())['id'][0],None);return s.go('/admin/pins')
            if s.headers.get('X-App')!='1':return s.js({},403)
            if p=='/api/upload':
                i=secrets.token_hex(16);open(DATA+'/files/'+i,'wb').write(raw)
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
