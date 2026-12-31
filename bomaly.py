#!/usr/bin/env python3
"""Bomaly server. Python standard library only. Start: python3 bomaly.py"""
import sys,signal,base64,collections
if __name__=='__main__' and '--version' in sys.argv:print('Bomaly 1.3');sys.exit()
import os
PORT=int(os.environ.get('PORT') or 8920);HOST=os.environ.get('BOMALY_HOST') or '0.0.0.0'
def claim_port():
    """After an update Homedroid can lose track of the older copy, which keeps the port. Stop that copy, and only that: a process
    that runs bomaly.py on this port, from this folder or with the same records."""
    import socket,time
    def busy():
        k=socket.socket()
        try:k.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);k.bind((HOST,PORT));return False
        except OSError:return True
        finally:k.close()
    if not busy():return
    me=os.path.realpath(__file__);mine=[]
    data=lambda env,base:os.path.realpath(os.path.expanduser(env.get('BOMALY_DATA') or base+'/data'))
    for pid in ([int(x) for x in os.listdir('/proc') if x.isdigit()] if os.path.isdir('/proc') else []):
        if pid in(os.getpid(),os.getppid()):continue
        try:
            args=[x.decode('utf-8','replace') for x in open('/proc/%d/cmdline'%pid,'rb').read().split(b'\0')];scr=[x for x in args[1:6] if x.endswith('bomaly.py')]
            if not scr:continue
            env=dict(x.split('=',1) for x in open('/proc/%d/environ'%pid,'rb').read().decode('utf-8','replace').split('\0') if '=' in x);p=os.path.realpath(os.path.join(os.readlink('/proc/%d/cwd'%pid).replace(' (deleted)',''),scr[0]))
            if int(env.get('PORT') or 8920)==PORT and (p==me or data(env,os.path.dirname(p))==data(os.environ,os.path.dirname(me))):mine.append(pid)
        except(OSError,ValueError):continue
    if not mine:raise SystemExit('Port %d is used by another program. Set PORT to a free one, for example 8921, then restart.'%PORT)
    for sig in(signal.SIGTERM,signal.SIGKILL):
        for pid in mine:
            try:os.kill(pid,sig)
            except OSError:pass
        for _ in range(24):
            time.sleep(.25)
            if not busy():print('Stopped an older copy of Bomaly that held port %d.'%PORT,flush=True);return
    raise SystemExit('Port %d is still busy. Restart the phone, then start Bomaly again.'%PORT)
if __name__=='__main__':claim_port()   # before the records are read
from core import *
import views as V,pay as P,link as K,website as W
from http.server import ThreadingHTTPServer
from urllib.parse import parse_qs,quote,unquote,urlsplit
DAY=86400;FAIL={};FL=threading.RLock();FLASH={};MISSED=collections.deque(maxlen=40);TURN=collections.defaultdict(threading.Lock)
STATIC={'/onest.woff2':'font/woff2','/bricolage.woff2':'font/woff2','/jspdf-2.5.2.min.js':'text/javascript; charset=utf-8','/icon-192.png':'image/png','/icon-512.png':'image/png','/apple-touch-icon.png':'image/png','/style.css':'text/css; charset=utf-8','/pay.css':'text/css; charset=utf-8'}
key=lambda x:hashlib.sha256(x.encode()).hexdigest()
pin_print=lambda e,tid:key(json.dumps(e['PINS'].get(tid),sort_keys=True))[:16]
TENANT=r'/(pay|bills|receipts|repairs|requests|me|statement|cameras|calendar\.ics|welcome|(bill|receipt|t/file|req|inspection|r)/[^?]*)(\?.*)?'
STAFF={'admin':r'/(client/.*|payments|price|log|more)','holder':r'/(money|paste|repairs|people|ask/new|team.*|building/.*|b/.*|log|more|statement)(\?.*)?','owner':r'/(paste|statement|more|b/.*)(\?.*)?','caretaker':r'/(houses|repairs|report|more)(\?.*)?'}
def after_login(nx,kind,role=''):
    """Where to go after logging in: the page that was asked for when this login has such a page, else their own home."""
    return nx if re.fullmatch(TENANT if kind=='t' else STAFF.get(role,'(?!)'),nx or '') else '/'
def safe_next(x):return x if re.fullmatch(r'/(?![/\\])[\w\-./?=&%#]*',x or '') else '/'
def amount(x,top=100_000_000):
    v=plain(x);return int(v) if v is not None and v==int(v) and 0<v<=top else None
def aday(x,back=3700):
    d=BASE['pdate'](x);return str(d) if d and today()-datetime.timedelta(days=back)<=d<=today() else None
class Stop(Exception):pass
class B(BASE['H']):
    server_version='Bomaly';sys_version=''
    # ---- plumbing ----
    def answer(s,fn):
        s.out=None;p=s.path.split('?')[0];h=s.headers.get('Host','')
        if s.local() and s.headers.get('Cf-Access-Jwt-Assertion'):V.ACCESS[0]=time.time()   # Cloudflare asks everybody to log in before they get here
        HERE.url=('https' if s.https() else 'http')+'://'+h if re.fullmatch(r'[\w.\-]+(:\d+)?|\[[0-9a-f:]+\](:\d+)?',h,re.I) else ''
        try:fn()
        except Stop:pass
        except BASE['TooLarge']:s.js({'error':'That file is too large.'},413);s.close_connection=True
        except Exception:
            import traceback
            print('Error on',s.command,re.sub(r'^/(pay/cb|pay/in|p|g)/.*',r'/\1',p),flush=True);traceback.print_exc()
            s.send(V.gate('Something went wrong','<div class="box"><h1>Something went wrong</h1><p>Go back and try again.</p><a class="btn y full" href="/">Open Bomaly</a></div>'),500) if not p.startswith(('/t/','/api/')) and not(p.startswith('/p/') and s.command=='POST') and '/api/' not in p else s.js({'error':'Something went wrong. Try again.'},500)
        if s.out is None:s.none()
        s.flush_out()
    def do_GET(s):s.answer(s.read_)
    def do_HEAD(s):s.answer(s.read_)
    def do_POST(s):s.answer(s.write_)
    def do_PUT(s):s.answer(s.write_)
    def do_DELETE(s):s.answer(s.write_)
    def none(s):s.send(V.gate('Not found','<div class="box"><h1>That page is not here</h1><p>It may have moved, or your login does not open it.</p><a class="btn y full" href="/">Open my page</a><a class="btn full" style="margin-top:10px" href="/login">Log in as someone else</a></div>'),404)
    def local(s):return s.client_address[0] in('127.0.0.1','::1')
    def https(s):return s.local() and s.headers.get('X-Forwarded-Proto')=='https'
    def ip(s):return (s.headers.get('CF-Connecting-IP') if s.local() else '') or s.client_address[0]   # only the tunnel on this machine may say who is calling
    def cookie(s,n):m=re.search(r'(?:^|;\s*)'+n+r'=([\w-]+)',s.headers.get('Cookie',''));return m[1] if m else ''
    def setck(s,n,v,life):return '%s=%s; Path=/; HttpOnly; SameSite=Lax; Max-Age=%d%s'%(n,v,life,'; Secure' if s.https() else '')
    def query(s):return {k:v[0] for k,v in parse_qs(urlsplit(s.path).query,keep_blank_values=True).items()}
    # ---- who is this ----
    def session(s):
        c=s.cookie('bm');r=one('select * from sessions where k=? and exp>?',key(c),time.time()) if c else None
        if not r:return None
        if r['kind']=='c':return r
        if r['kind']=='u':
            u=one('select * from users where id=? and active=1',r['who'])
            if not u or (u['hash'] or '')[:16]!=r['fp']:return None
            if u['client'] and one('select status from clients where id=?',u['client'])['status']=='closed':return None
            return {**r,'u':u}
        b=one("select b.* from buildings b join clients c on c.id=b.client where b.id=? and c.status!='closed'",r['building'])
        if not b:return None
        e=eng(b['id'])
        with e['LOCK']:
            t=e['DB']['tenants'].get(r['who'])
            return {**r,'b':b} if t and e['can_login'](t) and pin_print(e,r['who'])==r['fp'] else None
    def start(s,kind,who,to,building=None,fp='',extra='',also=[]):
        tok=secrets.token_urlsafe(32);u=one('select role from users where id=?',who) if kind=='u' else None
        life=600 if kind=='c' else 30*DAY if kind=='t' or u['role'] in('caretaker','owner') else DAY//2
        old=s.cookie('bm')
        with tx():
            run('delete from sessions where k=? or exp<?',key(old) if old else '',time.time());run('insert into sessions values(?,?,?,?,?,?,?)',key(tok),kind,who,building,fp,extra,time.time()+life)
        if u:run('update users set last=? where id=?',now().isoformat(timespec='seconds'),who)
        s.send('',303,hdr={'Location':to,'Set-Cookie':[s.setck('bm',tok,life)]+also})
    def say(s,msg,to,bad=False):
        """Go to a page and show a message there once."""
        with FL:
            for k in [k for k,v in FLASH.items() if v[2]<time.time()]:FLASH.pop(k)
            FLASH[key(s.cookie('bm'))]=(msg,bad,time.time()+60)
        s.go(to)
    def back(s,f,to):
        """Where a form was sent from, when it is one of our own pages."""
        x=f.get('back','');return x if re.fullmatch(r'/(money|repairs|statement)(\?[\w=&-]*)?',x) else to
    def twice(s,q,*a):
        """The same thing saved less than two minutes ago: a second tap, or the form sent again."""
        return bool(one(q+' and created>?',*a,(now()-datetime.timedelta(minutes=2)).isoformat()))
    def flash(s):
        with FL:f=FLASH.pop(key(s.cookie('bm')),None)
        return f[:2] if f else ''
    def with_codes(s,e,S,body,text=''):
        x='<section class="card" id="receipts">';return body.decode().replace(x,('' if e['gone'](e['DB']['tenants'][S['who']]) else K.tenant_card(e,S['b'],S['who']))+V.codes_card(e,S['b']['id'],S['who'],text)+x,1).encode()
    # ---- a page of one building, made by that building's own engine ----
    def engine(s,b,who,path,method):
        e=eng(b['id']);h=object.__new__(e['H']);h.__dict__.update(s.__dict__);h.path=path;h.out=None
        h.who=lambda:who;h.outside=lambda p:False;h.tunnel=lambda:True;h.flush_out=lambda:None
        h.handle_it(h.read_page) if method in('GET','HEAD') else h.handle_it(h.write,method)
        s.close_connection=h.close_connection;return e,h.out
    def records(s,u,b,rest):
        """The full rent app of one building, for the account holder (or an owner allowed to edit)."""
        path=rest+('?'+urlsplit(s.path).query if urlsplit(s.path).query else '');pre='/b/'+b['id'];get=s.command in('GET','HEAD')
        if rest=='/admin/logout' and get:run('delete from sessions where k=?',key(s.cookie('bm')));return s.send('',303,hdr={'Location':'/','Set-Cookie':s.setck('bm','',0)})
        if rest=='/admin/login' or not(rest=='/admin' or rest.startswith(('/admin/','/api/','/_blob/'))):return s.none()
        if rest=='/api/extra' and get:return s.js(V.extra(u,b,s.flash() if s.query().get('first') else ''))
        if not get and readonly(u):return s.js({'error':'This account is read-only.'},403)
        if rest=='/admin/reset' and not get:   # a new PIN also ends the wait after wrong tries, which is counted here
            raw=s.body(2000);import io;s.rfile=io.BytesIO(raw);i=(parse_qs(raw.decode('utf-8','replace')).get('id') or [''])[0];s.unlock((eng(b['id'])['DB']['tenants'].get(i) or {}).get('phone'))
        e,out=s.engine(b,'*',path,s.command);code,hdr,body=out
        if hdr.get('Location','').startswith('/admin'):hdr['Location']=pre+hdr['Location']
        if hdr['Content-Type'].startswith('text/html') and isinstance(body,bytes):
            t=body.decode();t=re.sub(r'''(["'`(=])/(api|_blob|admin)(?=[/"'`#?> ])''',lambda m:m[1]+pre+'/'+m[2],t)
            if ' id="nav"' in t:   # the app itself, Tenant PINs and History: the building's name opens the list of buildings
                tab={'/admin/pins':'/people','/admin/log':'/more'}.get(rest,'/');c=one('select name from clients where id=?',u['client'])['name']
                m=re.search(r'<div>(<h1 id="bizName">.*?</h1>)<div class="sub"[^>]*>.*?</div></div>',t,re.S);top=V.switcher(u,b,tab,'<h1 id="bizName">'+E(b['name'])+'</h1>','<div class="sub">'+E(c if c!=b['name'] else 'Bomaly')+'</div><span id="today" hidden></span>')
                t=t.replace(m[0],top,1).replace('</style>',V.SWCSS+'</style>',1).replace('</body>',V.SWJS+'</body>',1) if '<details class="sw"' in top else t.replace(m[0],top,1)
            if rest=='/admin':
                t=re.sub(r'unitShort\(S\.tenants\[(d\.)?tid\]\.unitId\)',lambda m:'(window.RENT_ACC+'+m[0]+')',t).replace("payStr()||'M-Pesa')","(payStr()||'M-Pesa')+(isPaybill()?', account number '+window.RENT_ACC+unitShort(t.unitId):''))",1).replace('window.RENT_NOTE=','window.RENT_ACC='+json.dumps(P.prefix(b['id']))+';window.RENT_EXTRA='+json.dumps(pre+'/api/extra')+';window.RENT_NOTE=',1)
                if readonly(u):t=t.replace('window.RENT_NOTE="";','window.RENT_NOTE="This account is read-only. You can see everything, but changes are not saved.";')
            body=t.encode()
        s.out=(code,hdr,body)
    # ---- reading ----
    def read_(s):
        p=urlsplit(s.path).path
        if p in W.FILES:return s.send(BASE['Path'](ROOT+p),type=W.FILES[p],hdr={'Cache-Control':'public, max-age=31536000, immutable'})
        if p=='/about' or p=='/' and W.mine(s.headers.get('Host')):return s.send(W.page(HERE.url,p,'sent' in s.query()))
        if p in STATIC:return s.send(BASE['Path'](ROOT+p),type=STATIC[p],hdr={'Cache-Control':'public, max-age=31536000, immutable' if p!='/icon-192.png' else 'public, max-age=86400'})
        m=re.fullmatch(r'(?:/login)?/+p/([\w-]{20,30})(?:/s/(\w+))?/?',p)   # a pay link: no login, one house
        if m:
            x=K.live(m[1])
            if m[2]:
                j=K.state(x[0],x[2],m[2]) if x else None
                if j and j['st']=='paid' and not x[0]['used'] or j and j['st']=='paid' and x[0]['used'][:10]!=str(today()):run('update links set used=? where id=?',now().isoformat(timespec='seconds'),m[1])
                return s.js(j or {},200 if j else 404)
            return s.send(K.pay_page(*x)) if x else s.send(K.gone(),404)
        m=re.fullmatch(r'/g/([\w-]{10,20})',p)
        if m:
            b=K.gate_building(m[1]);return s.send(K.gate_page(b)) if b else s.none()
        S=s.session();q=s.query()
        if p=='/manifest.webmanifest':
            n=eng(S['b']['id'])['ST']().get('name') if S and S['kind']=='t' else 'Bomaly'
            return s.send(json.dumps({'name':n or 'Bomaly','short_name':(n or 'Bomaly')[:15],'start_url':'/','scope':'/','display':'standalone','background_color':'#0d3526','theme_color':'#0d3526','icons':[{'src':'/icon-192.png','sizes':'192x192','type':'image/png'},{'src':'/icon-512.png','sizes':'512x512','type':'image/png','purpose':'any maskable'}],'share_target':{'action':'/share','method':'POST','enctype':'application/x-www-form-urlencoded','params':{'title':'title','text':'text'}}}),type='application/manifest+json')
        if p=='/login':   # the form itself, also when somebody else is still logged in on this phone
            here=''
            if S and S['kind']=='u':here=S['u']['name']+', '+V.WHO[S['u']['role']].lower()
            elif S and S['kind']=='t':here=eng(S['b']['id'])['DB']['tenants'][S['who']].get('name') or 'a tenant'
            return s.send(V.login_page('','',here))
        if not S:
            if p=='/':return s.send(V.login_page('',safe_next(q['next']) if q.get('next') else ''))
            return s.go('/?next='+quote(s.path,safe='') if p not in('/logout','/password','/choose') else '/') if s.command=='GET' and not '/api/' in p else s.send('Login required',401)
        if S['kind']=='c':return s.send(V.choose_page([(i,x[4]) for i,x in enumerate(json.loads(S['extra']))]))
        if S['kind']=='t':
            if p=='/logout':run('delete from sessions where k=?',S['k']);return s.send('',303,hdr={'Location':'/','Set-Cookie':s.setck('bm','',0)})
            if p.startswith(('/admin','/api','/_blob','/b/')):return s.none()
            e,out=s.engine(S['b'],S['who'],s.path,s.command);code,hdr,body=out
            if code==401:return s.none()
            s.out=(code,hdr,s.with_codes(e,S,body) if p=='/pay' and code==200 else body);return
        u=S['u'];r=u['role']
        if p=='/password':return s.send(V.new_secret_page(u))
        if u['must']:return s.go('/password')
        m=re.fullmatch(r'/b/([0-9a-f]{12})(/.*)',p)
        if m:
            b=V.building(u,m[1])
            return s.records(u,b,m[2]) if b and (r=='holder' or r=='owner' and can(u,'edit')) else s.none()
        if p=='/more':return s.send(V.more_page(u,s.flash(),q))
        f=getattr(s,'get_'+r);f(u,p,q)
    def get_admin(s,u,p,q):
        if p=='/':return s.send(V.admin_home(u,s.flash()))
        if p=='/client/new':
            e=one('select * from enquiries where id=?',q.get('e',''));return s.send(V.client_new(u,s.flash(),{'kind':e['kind'],'name':e['name'],'person':e['name'],'phone':e['phone']} if e else {}))
        if p=='/payments':return s.send(V.admin_payments(u,s.flash()))
        if p=='/price':return s.send(V.admin_price(u,s.flash()))
        if p=='/log':return s.send(V.admin_log(u,s.flash(),list(MISSED)))
        if p=='/backup.zip':note(u,'Downloaded the backup');return s.send(BASE['Path'](full_backup(),True),type='application/zip',hdr={'Content-Disposition':'attachment; filename="bomaly-backup-%s.zip"'%today()})
        m=re.fullmatch(r'/client/([0-9a-f]{12})',p);c=one('select * from clients where id=?',m[1]) if m else None
        if c:return s.send(V.client_page(u,c,s.flash()))
    def get_holder(s,u,p,q):
        if p=='/':
            b=V.only(u)
            if b:return s.go('/b/'+b['id']+'/admin')   # one building: its own Home is the Home
            return s.send(V.holder_home(u,s.flash(),q))
        if V.only(u) and p in('/people','/repairs') and not q.get('b') and not (p=='/repairs' and any(True for _ in rows("select 1 from asks where building=? and status in('holder','owner','approved')",V.only(u)['id']))):return s.go('/b/'+V.only(u)['id']+'/admin#'+V.HASH[p])
        if p=='/money':return s.send(V.money_page(u,s.flash(),q))
        if p=='/people':return s.send(V.people_page(u,s.flash()))
        if p=='/paste':return s.send(V.paste_page(u,s.flash(),b=V.picked(u,q)))
        if p=='/repairs':return s.send(V.holder_repairs(u,s.flash(),q))
        if p=='/ask/new':return s.send(V.ask_new(u,s.flash(),q))
        if p=='/team':return s.send(V.team_page(u,s.flash(),'',q))
        if p=='/team/new':return s.send(V.team_form(u,None,s.flash()))
        if p=='/building/new':return s.send(V.building_form(u,None,s.flash()))
        if p=='/log':return s.send(V.page(u,'/more','History','Who changed what in your team and payments',V.log_rows(rows('select * from log where client=? order by id desc limit 200',u['client'])),back=(V.home(u,'/more'),'Settings')))
        if p=='/statement':
            o=s.member(u,q.get('owner',''),'owner')
            if o:return s.send(V.statement(u,o,s.flash(),q))
        m=re.fullmatch(r'/building/([0-9a-f]{12})/poster',p);b=V.building(u,m[1]) if m else None
        if b and b['gate']:return s.send(K.poster(b))
        m=re.fullmatch(r'/building/([0-9a-f]{12})',p);b=V.building(u,m[1]) if m else None
        if b:return s.send(V.building_form(u,b,s.flash()))
        m=re.fullmatch(r'/team/([0-9a-f]{12})',p);o=s.member(u,m[1]) if m else None
        if o:return s.send(V.team_form(u,o,s.flash()))
    def get_owner(s,u,p,q):
        if p=='/':return s.send(V.owner_home(u,s.flash()))
        if p=='/statement':return s.send(V.statement(u,u,s.flash(),q))
        if p=='/paste' and s.takes_rent(u):return s.send(V.paste_page(u,s.flash()))
    def get_caretaker(s,u,p,q):
        if p=='/':return s.send(V.care_home(u,s.flash(),q))
        if p=='/houses':return s.send(V.care_houses(u,s.flash()))
        if p=='/repairs':return s.send(V.care_repairs(u,s.flash()))
        if p=='/report' and can(u,'fix'):return s.send(V.care_report(u,s.flash()))
        m=re.fullmatch(r'/file/([0-9a-f]{12})/(\w+)',p);b=V.building(u,m[1]) if m else None
        if b and can(u,'fix'):   # photos of repairs only, never a tenant's documents
            e=eng(b['id']);ok=any(m[2]==x or isinstance(x,dict) and m[2]==x.get('id') for r in e['DB']['requests'].values() if e['rkind'](r)=='repair' for x in [r.get('photo')]+list(r.get('photos') or []))
            f=e['DATA']+'/files/'+m[2]
            if ok and os.path.exists(f):return s.send(BASE['Path'](f),type=e['sniff_file'](f))
    def member(s,u,i,role=None):
        """Someone in this account's own team."""
        x=one("select * from users where id=? and client=? and role in('owner','caretaker')",i,u['client']);return x if x and role in(None,x['role']) else None
    # ---- writing ----
    def write_(s):
        p=urlsplit(s.path).path
        m=re.fullmatch(r'/pay/cb/([0-9a-f]{12})/(\w+)',p)
        if m and s.command=='POST' and one('select 1 from buildings where id=?',m[1]):
            s.out=s.engine({'id':m[1]},None,'/pay/cb/'+m[2],'POST')[1];return
        m=re.fullmatch(r'/pay/in/([0-9a-f]{12})/([0-9a-f]{40})(/v)?',p)
        if m and s.command=='POST':   # Safaricom reports a payment. Written down before anything else, and always answered with yes
            t=one('select * from tills where id=?',m[1]);raw=s.body(20000)
            if not t or not hmac.compare_digest(t['token'],m[2]):return s.none()
            try:r=json.loads(raw)
            except ValueError:r=None
            if isinstance(r,dict) and not m[3]:P.confirmation(t,r)
            return s.js({'ResultCode':0,'ResultDesc':'Accepted'})
        if p=='/share' and s.command=='POST':   # Android's Share menu: only fills in a form, saves nothing, so no check of where it comes from
            f={k:v[0] for k,v in parse_qs(s.body(100000).decode('utf-8','replace')).items()};t=(f.get('text') or f.get('title') or '')[:20000];S=s.session();u=S and S['kind']=='u' and S['u']
            if S and S['kind']=='t':e,out=s.engine(S['b'],S['who'],'/pay','GET');s.out=(out[0],out[1],s.with_codes(e,S,out[2],t) if out[0]==200 else out[2]);return
            if u and not u['must'] and (u['role']=='holder' or s.takes_rent(u)):return s.send(V.paste_page(u,'',t))
            return s.go('/')
        o=s.headers.get('Origin') or ''   # another website may not send forms here
        site=s.headers.get('Sec-Fetch-Site')   # the browser writes this itself; a proxy in between may change Host, but not this
        if site in('cross-site','same-site') or site!='same-origin' and (o=='null' or o and urlsplit(o).netloc.lower()!=(s.headers.get('Host') or '').lower()):s.body();return s.send('Refused',403,'text/plain')
        m=re.fullmatch(r'/p/([\w-]{20,30})/(pay|code)',p)
        if m and s.command=='POST':return s.link_write(m[1],m[2])
        m=re.fullmatch(r'/g/([\w-]{10,20})',p)
        if m and s.command=='POST':return s.gate_write(m[1])
        if p=='/about' or p=='/' and W.mine(s.headers.get('Host')):   # somebody asks for an account
            if s.command!='POST':return s.none()
            f={k:v[0].strip() for k,v in parse_qs(s.body(5000).decode('utf-8','replace')).items()};L=[('w'+s.ip(),5),('wall',60)]
            if not s.tries(L):return s.send(W.page(HERE.url,p,err='Too many tries. Wait 15 minutes and send it again.',f=f),429)
            e=W.take(f);return s.send(W.page(HERE.url,p,err=e,f=f),400) if e else s.go(p+'?sent=1#ask')
        if p=='/login':return s.login()
        S=s.session()
        if not S:s.body();return s.js({'error':'Please log in again'},401) if p.startswith('/t/') or '/api/' in p else s.go('/')
        if S['kind']=='t':return s.tenant_write(S,p)
        if S['kind']=='c':
            L=json.loads(S['extra']);i=(parse_qs(s.body(5000).decode('utf-8','replace')).get('i') or [''])[0]
            if p!='/choose' or not re.fullmatch(r'\d{1,2}',i) or int(i)>=len(L):return s.go('/')
            k,who,b,fp,_=L[int(i)];return s.start(k,who,'/',b,fp)
        u=S['u'];m=re.fullmatch(r'/b/([0-9a-f]{12})(/.*)',p)
        if m:
            b=V.building(u,m[1]) if not u['must'] else None
            if b and (u['role']=='holder' or u['role']=='owner' and can(u,'edit')):return s.records(u,b,m[2])
            s.body();return s.js({},404)
        if s.command!='POST':s.body();return s.none()
        raw=s.body(12_000_000);F=parse_qs(raw.decode('utf-8','replace'),keep_blank_values=True);f={k:v[0].strip() for k,v in F.items()}
        if p=='/logout':run('delete from sessions where k=?',S['k']);return s.send('',303,hdr={'Location':'/','Set-Cookie':s.setck('bm','',0)})
        if p=='/password':return s.change_secret(S,u,f)
        if u['must']:return s.go('/password')
        if readonly(u):return s.say('This account is read-only, so nothing was changed.','/',True)
        with TURN[u['client'] or 'admin']:getattr(s,'post_'+u['role'])(u,p,f,F)   # one form at a time for each client, so a double tap is seen as one
    def tries(s,L):
        t=time.time()
        with FL:
            for k in [k for k,v in FAIL.items() if not v or v[-1]<t-900]:FAIL.pop(k,None)
            if any(len([x for x in FAIL.get(k,[]) if x>t-900])>=n for k,n in L):return None
            for k,_ in L:FAIL.setdefault(k,[]).append(t)   # counted first, taken back when it is right
        return t
    def forgive(s,L,t,clear):
        with FL:
            for k,_ in L:
                if t in FAIL.get(k,[]):FAIL[k].remove(t)
                if k in clear:FAIL.pop(k,None)
    def login(s):
        f={k:v[0] for k,v in parse_qs(s.body(5000).decode('utf-8','replace')).items()};acct=p9(f.get('phone'));secret=f.get('secret','')[:200];pin=BASE['tidy_pin'](secret);nx=safe_next(f.get('next',''));nx='' if nx=='/' else nx
        dv=s.cookie('bmd');known=bool(dv) and bool(one('select 1 from devices where k=? and acct=?',key(dv),acct));ip=s.ip()
        # a phone that has logged in here before keeps its own count, so nobody else can lock it out
        L=[('d:'+key(dv)+acct,5)] if known else [('i:'+ip+':'+acct,5),('i:'+ip,30),('a:'+acct,20)];t=s.tries(L)
        if t is None:s.failed(acct,'too many tries','lock');return s.send(V.login_page('Too many tries. Wait 15 minutes, or ask for a new PIN.',nx),429)
        found=[];tried=0
        if len(acct)==9 and secret:
            for u in rows("select u.*,c.name cname from users u left join clients c on c.id=u.client where u.phone=? and u.active=1 and u.hash is not null and (c.status is null or c.status!='closed')",'0'+acct):
                tried+=1
                if hmac.compare_digest(hp(secret,u['salt']),u['hash']) or pin!=secret and hmac.compare_digest(hp(pin,u['salt']),u['hash']):found.append(['u',u['id'],None,u['hash'][:16],V.WHO[u['role']]+(', '+u['cname'] if u['cname'] else '')])
            for b in rows("select b.* from buildings b join clients c on c.id=b.client where c.status!='closed'"):
                try:   # one client's odd or damaged records must not stop anybody else from logging in
                    e=eng(b['id'])
                    with e['LOCK']:C=[(tid,e['PINS'][tid]) for tid,x in e['DB']['tenants'].items() if p9(x.get('phone'))==acct and tid in e['PINS'] and e['can_login'](x)]
                except Exception as x:print('Login skipped building %s: %s'%(b['id'],x),flush=True);continue
                for tid,h in C:
                    tried+=1
                    if not e['pin_match'](h,pin):continue
                    nh=None;salt=secrets.token_hex(16)
                    if isinstance(h,str):nh={'s':salt,'h':hp(h,salt),'i':1}   # issued by the office: hidden once used
                    elif weak_pin(pin,acct) and not h.get('w'):nh={**h,'w':1}
                    with e['LOCK']:
                        if nh and e['PINS'].get(tid)==h:e['PINS'][tid]=nh;e['save']('pins.json',e['PINS'])
                        e['note_login'](tid,'ok');found.append(['t',tid,b['id'],pin_print(e,tid),'Tenant, '+b['name']+' '+e['unit_label'](e['DB']['tenants'][tid])])
        if not tried:hp(secret or 'x','00'*16)   # an unknown number takes as long as a known one
        if not found:s.failed(acct,'wrong PIN or password' if tried else 'number not saved, or no PIN yet','bad')
        if not found:return s.send(V.login_page('Wrong phone number, PIN or password.',nx),200)
        s.forgive(L,t,{'d:'+key(dv)+acct,'i:'+ip+':'+acct});tok=dv if known else secrets.token_urlsafe(32)
        run('insert into devices values(?,?,?) on conflict(k) do update set acct=excluded.acct,ts=excluded.ts',key(tok),acct,time.time());run('delete from devices where acct=? and k not in(select k from devices where acct=? order by ts desc limit 10)',acct,acct)
        also=[s.setck('bmd',tok,400*DAY)]
        if len(found)>1:return s.start('c','','/',extra=json.dumps(found),also=also)
        k,who,b,fp,_=found[0];s.start(k,who,after_login(nx,k,(one('select role from users where id=?',who) or {}).get('role') if k=='u' else ''),b,fp,also=also)
    def failed(s,acct,why,kind):
        """Told to the tenant's own landlord (Tenant PINs), and to the admin with most of the number hidden."""
        if len(acct)!=9:return
        for b in rows('select * from buildings'):
            try:
                e=eng(b['id'])
                with e['LOCK']:
                    for tid,x in e['DB']['tenants'].items():
                        if p9(x.get('phone'))==acct and e['can_login'](x):e['note_login'](tid,kind)
            except Exception:continue
        with FL:MISSED.appendleft((now().isoformat(timespec='seconds'),'0'+acct[:3]+'•••'+acct[-3:],why))
    def unlock(s,phone):
        a=p9(phone)
        with FL:
            for k in [k for k in FAIL if a and k[:2] in('i:','a:','d:') and k.endswith(a)]:FAIL.pop(k,None)
    def change_secret(s,S,u,f):
        pin=u['role'] in('owner','caretaker');new=f.get('a','');bad=lambda m:s.send(V.new_secret_page(u,m))
        if not u['must']:
            L=[('p:'+u['id'],5)];t=s.tries(L)
            if t is None:return bad('Too many tries. Wait 15 minutes.')
            if not hmac.compare_digest(hp(f.get('now','')[:200],u['salt']),u['hash']):return bad('The one you use now is wrong.')
            s.forgive(L,t,{'p:'+u['id']})
        if pin and not re.fullmatch(r'\d{6}',new):return bad('Use 6 digits.')
        if pin and weak_pin(new,u['phone']) or not pin and len(set(new))<4:return bad('That one is easy to guess. Choose another one.')
        if not pin and not 8<=len(new)<=200:return bad('Use 8 characters or more.')
        if new!=f.get('b',''):return bad('The two are not the same.')
        if hmac.compare_digest(hp(new,u['salt']),u['hash']):return bad('Choose one that is different from the old one.')
        set_secret(u['id'],new,0);h=one('select hash from users where id=?',u['id'])['hash']
        with tx():run("delete from sessions where kind='u' and who=? and k!=?",u['id'],S['k']);run('update sessions set fp=? where k=?',h[:16],S['k'])
        s.say('Saved. Use the new one next time you log in.','/')
    def tenant_write(s,S,p):
        if not p.startswith('/t/'):s.body();return s.none()
        if p not in('/t/code','/t/link'):
            e,out=s.engine(S['b'],S['who'],p,s.command)
            if p=='/t/pin' and out[0]==200:
                with e['LOCK']:fp=pin_print(e,S['who'])
                run("delete from sessions where kind='t' and who=? and building=? and k!=? and fp!=?",S['who'],S['building'],S['k'],fp);run('update sessions set fp=? where k=?',fp,S['k'])
            s.out=out;return
        f=s.small_json()
        if f is None:return
        if p=='/t/link':return s.js(*K.tenant_change(S['b'],S['who'],f))
        s.take_code(S['b'],S['who'],f)
    def small_json(s):
        raw=s.body(5000)
        if s.headers.get('X-T')!='1':s.js({},403);return None
        try:f=json.loads(raw);assert isinstance(f,dict);return f
        except(ValueError,AssertionError):s.js({'error':'Something went wrong. Try again.'},400);return None
    def link_write(s,code,what):
        f=s.small_json()
        if f is None:return
        x=K.live(code)
        if not x:return s.js({'error':'This link has stopped. Ask for a new one.'},404)
        l,b,e,t=x;busy=lambda L:s.tries(L) is None
        if what=='code':
            if busy([('lc:'+code,3),('li:'+s.ip(),15)]):return s.js({'error':'Too many tries. Wait 15 minutes.'},429)
            return s.take_code(b,l['tenant'],f,'for you' if l['kind']=='gate' else l['name'])
        ph=msisdn(f.get('phone'))
        if not ph:return s.js({'error':'Enter an M-Pesa number like 0712 345 678.'},400)
        if amount(f.get('amount'),250000) is None:return s.js({'error':'Enter whole shillings, from 1 to 250,000.'},400)
        if busy([('lp:'+code,4),('lt:'+ph,3),('li:'+s.ip(),15)]):return s.js({'error':'Too many pop-ups were sent. Wait 15 minutes, or pay from the M-Pesa menu.'},429)   # nobody can use a link to pester a phone
        h=object.__new__(e['H']);h.__dict__.update(s.__dict__);h.out=None;h.tenant_pay(l['tenant'],json.dumps({'amount':int(plain(f['amount'])),'phone':ph}).encode());c,hd,body=h.out;j=json.loads(body)
        if j.get('id'):
            with e['LOCK']:
                if j['id'] in e['STK']:e['STK'][j['id']]['link']=code;e['mp_save']()
        s.js(j,c)
    def gate_write(s,code):
        f={k:v[0].strip() for k,v in parse_qs(s.body(2000).decode('utf-8','replace')).items()};b=K.gate_building(code);h=f.get('house','')[:20]
        if not b:return s.none()
        if s.tries([('gi:'+s.ip(),30),('gb:'+b['id'],300)]) is None:return s.send(K.gate_page(b,h,'Too many tries. Wait 15 minutes.'),429)   # so nobody can read out the whole building
        p=K.at_gate(b,h)
        if not p:return s.send(K.gate_page(b,h,'No tenant found for that house. Check the number.'))
        if f.get('ok')!='1':return s.send(K.gate_page(b,h,'',p))
        run("delete from links where kind='gate' and exp<?",time.time()-DAY*2);s.go('/p/'+K.make(b,p['tid'],'Gate',0,'gate',time.time()+7200))
    def take_code(s,b,tid,f,src=''):
        if f.get('msg'):
            L=P.read_messages(f['msg'],False) or P.read_messages(f['msg'],True)
            if len(L)!=1:return s.js({'error':'Paste one M-Pesa message, from the code at the start to the end.' if L else 'That does not look like an M-Pesa payment message. Copy all of it, or type the code below.'},400)
            f={'amount':str(int(L[0]['amount'])) if L[0]['amount']==int(L[0]['amount']) else '','date':L[0]['at'][:10],'code':L[0]['id']}
        a=amount(f.get('amount'),10_000_000);d=aday(f.get('date'),120);c=re.sub(r'\s','',str(f.get('code') or '')).upper();e=eng(b['id'])
        if not a:return s.js({'error':'Enter the amount in whole shillings'},400)
        if not d:return s.js({'error':'Choose the date you paid, in the last 4 months'},400)
        if not re.fullmatch(r'[A-Z0-9\-/]{6,20}',c):return s.js({'error':'Type the code as it is in the message'},400)
        with e['LOCK']:known=any(str(x.get('ref') or '').upper()==c for x in e['DB']['payments'].values())
        if known:return s.js({'error':'That payment is already recorded'},409)
        if P.code_for_prompt(b,tid,c,a,d):return s.js({'msg':'Thank you. The code is on the receipt now.','reload':True})
        with tx():
            if one("select 1 from codes where building=? and code=? and status!='no'",b['id'],c):r=({'error':'That code was already sent'},409)
            elif one("select count(*) n from codes where building=? and tenant=? and created>?",b['id'],tid,(now()-datetime.timedelta(days=1)).isoformat())['n']>=5:r=({'error':'You have sent 5 codes today. Please call the office.'},429)
            else:run('insert into codes(id,building,tenant,code,amount,date,status,created,src) values(?,?,?,?,?,?,?,?,?)',new_id(),b['id'],tid,c,a,d,'wait',now().isoformat(),src);r=({'msg':'Sent. It is added once it is checked.','reload':True},200)
        if r[1]==200 and P.code_came(b,tid,c):r=({'msg':'Found it. The payment is recorded.','reload':True},200)
        s.js(*r)
    def takes_rent(s,u):return u['role']=='owner' and can(u,'money') and any(confirmer(b)=='owner' for b in buildings(u))
    # ---- payments that came in ----
    def match(s,u,f):
        r=next((x for x in P.inbox(u,('open','held','done','skip'),5000) if x['id']==f.get('id')),None);back=s.back(f,'/money') if u['role']=='holder' else '/';to=f.get('to')
        if not r:return s.none()
        if to=='undo' and u['role']=='holder':
            ok=P.undo(r,u['name']);note(u,'Took the payment '+r['id']+' off a house') if ok else None;return s.say('Taken off. Now choose the right house.' if ok else 'That payment was already changed.',back,not ok)
        if to=='skip' and r['status'] in('open','held'):run("update incoming set status='skip',how=? where client=? and id=? and status in('open','held')",'not rent, by '+u['name'],r['client'],r['id']);note(u,'Marked the payment '+r['id']+' as not rent');return s.say('Left out of the rent.',back)
        if to=='back' and r['status']=='skip' and r['how']!='cancelled before':run("update incoming set status='held' where client=? and id=? and status='skip'",r['client'],r['id']);return s.say('Now choose the house.',back)
        if to=='save' and r['status'] in('open','held'):
            bid,_,tid=f.get('who','').partition(':');b=V.building(u,bid) if bid else None
            if not b or b['id'] not in {x['id'] for x in P.pool(r)} or tid not in[h['tid'] for h in houses(eng(bid)) if h['tid']]:return s.say('Choose the house first.',back,True)
            m=P.choose(r,b,tid,u['name']);note(u,'Matched '+kes(r['amount'])+' with code '+r['id']);return s.say(m or 'Saved. The tenant has the receipt.',back,bool(m))
        s.say('That payment was already changed.',back,True)
    def paste(s,u,f):
        L=P.read_messages(f.get('text',''))
        if not L:return s.send(V.paste_page(u,('No payment found. Copy the whole message, starting with its code.',True),f.get('text',''),b=V.picked(u,f)))
        out=[x for x in(P.heard(u['client'],x['src'],x,owner=u['id'] if u['role']=='owner' else None) for x in L) if x]
        mine={x['id'] for x in P.inbox(u,('open','held','done','skip'),5000)};out=[x for x in out if x['id'] in mine];n=sum(x['status']=='done' for x in out);note(u,'Pasted %d M-Pesa messages'%len(L))
        s.send(V.paste_page(u,('%d of %d recorded.'%(n,len(out)),False),'',out,V.picked(u,f)))
    # ---- admin ----
    def post_admin(s,u,p,f,F):
        if p=='/client/new':
            ph=msisdn(f.get('phone'));ok=f.get('kind') in('agent','landlord') and f.get('name') and f.get('person') and re.fullmatch(r'20\d\d-\d\d',f.get('fm',''))
            if not ok or not ph:return s.send(V.client_new(u,('Enter a phone number like 0712 345 678.' if ok else 'Fill in every box.',True),f))
            if s.twice('select 1 from clients where name=? and phone=?',f['name'][:80],'0'+ph[3:]):return s.say('That client was just added. Open them and tap New password to get a login to send.','/',True)
            cid,uid=new_id(),new_id();pw=temp_password();ph='0'+ph[3:]
            with tx():run('insert into clients values(?,?,?,?,?,?,?)',cid,f['name'][:80],f['kind'],ph,'active',f['fm'],now().isoformat());run("insert into users(id,client,role,name,phone,created) values(?,?,'holder',?,?,?)",uid,cid,f['person'][:80],ph,now().isoformat())
            run('delete from enquiries where phone=?',ph);set_secret(uid,pw,1);note(u,'Added the client '+f['name'][:80],cid)
            return s.send(V.client_page(u,one('select * from clients where id=?',cid),('The account is ready. Send them their login.',False),V.secret_card(f['person'],ph,pw,'Password','')))
        if p=='/address':
            t=f.get('address','');a=clean_url(t) if t else ''
            if t and not(a and re.fullmatch(r'https?://[a-z0-9][a-z0-9.\-]*\.[a-z0-9\-]+(:\d+)?',a) and (a.startswith('https://') or on_lan(a))):return s.say('Type it like https://bomaly.example.co.ke','/more',True)
            set_setting('address',a);note(u,'Set the address to '+(a or 'none'));return s.say('Saved. New links and messages use '+a+'.' if a else 'Cleared.','/more')
        if p=='/enquiry/remove':run('delete from enquiries where id=?',f.get('id',''));return s.say('Removed.','/')
        if p=='/website':
            t=f.get('site','');a=clean_url(t) if t else '';n=f.get('wa','')
            if t and not re.fullmatch(r'https://[a-z0-9][a-z0-9.\-]*\.[a-z0-9\-]+',a):return s.say('Type the website like https://getbomaly.example.co.ke','/more',True)
            if a and a==public_url():return s.say('That is where people log in. The website needs an address of its own, or leave the box empty.','/more',True)
            if n and not msisdn(n):return s.say('Check the WhatsApp number.','/more',True)
            set_setting('site_address',a);set_setting('site_wa',n[:20]);note(u,'Changed the website');return s.say('Saved.','/more')
        if p=='/price':
            a,b,d=(plain(f.get(k)) for k in('a','b','due'))
            if None in(a,b,d) or not(0<=a<=100000 and 0<=b<=100000 and 1<=d<=28) or a!=int(a) or b!=int(b) or d!=int(d):return s.say('Check the numbers.','/price',True)
            for k,v in(('fee_first',int(a)),('fee_rest',int(b)),('due_day',int(d)),('payto',f.get('payto','')[:80])):set_setting(k,v)
            note(u,'Set the price to KES %d, then KES %d'%(a,b));return s.say('Saved. The next bills use these prices.','/price')
        m=re.fullmatch(r'/client/([0-9a-f]{12})/(paid|void|secret|status)',p);c=one('select * from clients where id=?',m[1]) if m else None
        if not c:return s.none()
        to='/client/'+c['id'];do=m[2]
        if do=='paid':
            a=amount(f.get('amount'),10_000_000);d=aday(f.get('date'));ref=f.get('ref','').upper()[:20]
            if not a or not d:return s.say('Enter whole shillings and a date up to today.',to,True)
            if not ref and s.twice('select 1 from paid where client=? and amount=? and date=? and ref=? and voided is null',c['id'],a,d,ref):return s.say('That payment was just saved. Wait two minutes if there really are two.',to,True)
            with tx():
                dup=ref and one('select 1 from paid where ref=? and voided is null',ref)
                if not dup:run('insert into paid(client,amount,date,ref,created) values(?,?,?,?,?)',c['id'],a,d,ref,now().isoformat())
            if dup:return s.say('The code '+ref+' is already recorded.',to,True)
            note(u,'Recorded %s from %s'%(kes(a),c['name']),c['id']);return s.say('Payment saved.',to)
        if do=='void':
            x=one('select * from paid where id=? and client=? and voided is null',f.get('id'),c['id'])
            if x:run('update paid set voided=? where id=?',now().isoformat(),x['id']);note(u,'Cancelled a payment of %s from %s'%(kes(x['amount']),c['name']),c['id'])
            return s.say('Payment cancelled.',to)
        if do=='status':
            if f.get('to') in('active','readonly'):run('update clients set status=? where id=?',f['to'],c['id']);note(u,('Opened ' if f['to']=='active' else 'Made read-only: ')+c['name'],c['id'])
            return s.say('The account is open again.' if f.get('to')=='active' else 'The account is read-only now.',to)
        h=one("select * from users where client=? and role='holder'",c['id']);pw=temp_password();s.unlock(h['phone']);set_secret(h['id'],pw,1);run("delete from sessions where kind='u' and who=?",h['id']);note(u,'Made a new password for '+c['name'],c['id'])
        s.send(V.client_page(u,c,'',V.secret_card(h['name'],h['phone'],pw,'Password','')))
    # ---- account holder ----
    def post_holder(s,u,p,f,F):
        if p=='/building/new' or re.fullmatch(r'/building/[0-9a-f]{12}',p):return s.save_building(u,p,f)
        if p=='/match':return s.match(u,f)
        if p=='/paste':return s.paste(u,f)
        m=re.fullmatch(r'/building/([0-9a-f]{12})/listen',p);b=V.building(u,m[1]) if m else None
        if b:
            n=f.get('number','')
            if n and not msisdn(n):return s.say('Enter the number like 0712 345 678.','/building/'+b['id'],True)
            bad=P.switch_on(b,n);note(u,'Switched on automatic recording for '+b['name']) if not bad else None;return s.say(bad or 'On. Pay KES 10 from the M-Pesa menu to test it.','/building/'+b['id'],bool(bad))
        m=re.fullmatch(r'/building/([0-9a-f]{12})/gate',p);b=V.building(u,m[1]) if m else None
        if b:
            on=f.get('to')=='1'
            if on and not eng(b['id'])['mp_on']():return s.say('Put in the M-Pesa keys first.','/building/'+b['id'],True)
            run('update buildings set gate=? where id=?',secrets.token_urlsafe(9) if on else '',b['id']);note(u,('Switched on the gate QR code of ' if on else 'Switched off the gate QR code of ')+b['name']);return s.say('On. Print the poster.' if on else 'Off. The old poster no longer works.','/building/'+b['id'])
        m=re.fullmatch(r'/building/([0-9a-f]{12})/mpesa',p);b=V.building(u,m[1]) if m else None
        if b:return s.save_mpesa(u,b,f)
        if p=='/team/new' or re.fullmatch(r'/team/[0-9a-f]{12}',p):return s.save_member(u,p,f,F)
        m=re.fullmatch(r'/team/([0-9a-f]{12})/(secret|active)',p);o=s.member(u,m[1]) if m else None
        if o:
            if m[2]=='active':
                on=int(f.get('to')=='1');run('update users set active=? where id=?',on,o['id']);run("delete from sessions where kind='u' and who=?",o['id']) if not on else None
                note(u,('Let %s log in again' if on else 'Stopped the login of %s')%o['name']);return s.say('Saved.','/team/'+o['id'])
            pin=temp_pin(o['phone']);s.unlock(o['phone']);set_secret(o['id'],pin,1);run("delete from sessions where kind='u' and who=?",o['id']);note(u,'Made a new PIN for '+o['name'])
            return s.send(V.team_form(u,o,'',None,V.secret_card(o['name'],o['phone'],pin,'PIN',V.WHO[o['role']].lower())))
        if p=='/settle':
            o=s.member(u,f.get('owner',''),'owner');a=amount(f.get('amount'));d=aday(f.get('date'))
            if not o or f.get('dir') not in('to_owner','from_owner'):return s.none()
            if not a or not d:return s.say('Enter whole shillings and a date up to today.',s.back(f,'/money'),True)
            if s.twice('select 1 from settle where client=? and owner=? and amount=? and dir=? and date=? and ref=? and voided is null',u['client'],o['id'],a,f['dir'],d,f.get('ref','')[:30]):return s.say('That was just saved.',s.back(f,'/money'),True)
            run('insert into settle(client,owner,amount,dir,date,ref,by,created) values(?,?,?,?,?,?,?,?)',u['client'],o['id'],a,f['dir'],d,f.get('ref','')[:30],u['name'],now().isoformat())
            note(u,('Paid %s to %s' if f['dir']=='to_owner' else 'Received %s from %s')%(kes(a),o['name']));return s.say('Saved.',s.back(f,'/money?m='+d[:7]))
        if p=='/settle/void':
            x=one('select * from settle where id=? and client=? and voided is null',f.get('id'),u['client'])
            if x:run('update settle set voided=? where id=?',now().isoformat(),x['id']);note(u,'Cancelled an entry of '+kes(x['amount'])+' with an owner')
            return s.say('Cancelled.','/money?m='+f['m'] if re.fullmatch(r'20\d\d-\d\d',f.get('m','')) else '/money')
        if p=='/code':return s.answer_code(u,f)
        if p=='/ask/new':
            b=V.building(u,f.get('b',''));a=amount(f.get('amount'),50_000_000)
            if not b or not b['owner'] or not f.get('what') or not a:return s.send(V.ask_new(u,('Say what is needed and what it costs.',True),f))
            if s.twice('select 1 from asks where building=? and what=? and amount=?',b['id'],f['what'][:120],a):return s.say('That was just sent.',s.back(f,'/repairs'),True)
            run('insert into asks(id,building,what,amount,status,by,created) values(?,?,?,?,?,?,?)',new_id(),b['id'],f['what'][:120],a,'owner',u['name'],now().isoformat());note(u,'Asked the owner to approve %s for %s'%(kes(a),f['what'][:120]));return s.say('Sent to the owner.',s.back(f,'/repairs'))
        if p=='/ask':
            x,b=s.ask_of(u,f)
            if not x:return s.none()
            to=f.get('to')
            if x['status']=='holder' and to in('owner','approved','declined'):
                a=amount(f.get('amount'),50_000_000) if f.get('amount') else (None if to!='declined' else 0)
                if a is None or to=='owner' and not b['owner']:return s.say('Enter what it costs first.',s.back(f,s.back(f,'/repairs')),True)
                run("update asks set status=?,amount=?,answered=? where id=? and status='holder'",to,a or x['amount'],now().isoformat(),x['id']);note(u,{'owner':'Asked the owner to approve ','approved':'Approved ','declined':'Declined '}[to]+x['what']);return s.say('Saved.',s.back(f,'/repairs'))
            if x['status']=='approved' and to=='paid' and run("update asks set status='paid',answered=? where id=? and status='approved'",now().isoformat(),x['id']):
                e=eng(b['id'])
                with e['LOCK']:e['db_write']('expenses','bm'+x['id'],{'cat':'Repairs & maintenance','amount':x['amount'],'date':str(today()),'unitId':'','method':'M-Pesa','note':x['what'],'created':int(time.time()*1000)});e['commit']()
                note(u,'Paid %s for %s'%(kes(x['amount']),x['what']));return s.say('Added to the expenses of '+b['name']+'.',s.back(f,'/repairs'))
            return s.say('That was already answered.',s.back(f,s.back(f,'/repairs')),True)
        s.none()
    def ask_of(s,u,f):
        x=one('select * from asks where id=?',f.get('id',''));b=V.building(u,x['building']) if x else None;return (x,b) if b else (None,None)
    def answer_code(s,u,f):
        c=one('select * from codes where id=?',f.get('id',''));b=V.building(u,c['building']) if c else None;back=s.back(f,'/money') if u['role']=='holder' else '/'
        if not b or confirmer(b)!=u['role']:return s.none()
        ok=f.get('to')=='ok'
        if not run("update codes set status=?,by=? where id=? and status='wait'",'ok' if ok else 'no',u['name'],c['id']):return s.say('That code was already answered.',back,True)
        x=P.recorded(b['client'],c['code']) if ok else None
        if x and x[0]['id']==b['id'] and x[1]==c['tenant'] and x[3]=='payments':return s.say('It was already on the tenant’s account.',back)
        if ok:
            try:add_payment(eng(b['id']),c['tenant'],c['amount'],c['date'],'M-Pesa',c['code'],'','Code sent by the tenant, confirmed by '+u['name'])
            except ValueError as x:run("update codes set status='no' where id=?",c['id']);return s.say(str(x),back,True)
            if one("select 1 from incoming where client=? and id=? and status in('new','open')",b['client'],c['code']):P.settle(b['client'],c['code'])
        note(u,('Confirmed ' if ok else 'Did not find ')+kes(c['amount'])+' with code '+c['code']);s.say('Added to the tenant’s account.' if ok else 'The tenant sees that it was not received.',back)
    def save_building(s,u,p,f):
        b=V.building(u,p[10:]) if p!='/building/new' else None
        if p!='/building/new' and not b:return s.none()
        ag=one('select kind from clients where id=?',u['client'])['kind']=='agent';bad=lambda m:s.send(V.building_form(u,b,(m,True),f))
        name=f.get('name','')[:60];own=s.member(u,f.get('owner',''),'owner') if ag and f.get('owner') else None;pct=plain(f.get('pct','')) if ag else 0;base=f.get('base','rent');payto=f.get('payto','holder') if own else 'holder'
        if not name:return bad('Give the building a name.')
        if one('select 1 from buildings where client=? and name=? collate nocase and id!=?',u['client'],name,b['id'] if b else ''):return bad('You already have a building called '+name+'.')
        if ag and f.get('owner') and not own:return bad('Choose the owner again.')
        if own and (pct is None or pct>100):return bad('Enter the commission as a number from 0 to 100.')
        if base not in('rent','all') or payto not in('holder','owner'):return s.none()
        if not own:pct=0
        R={k:plain(f[x]) if f.get(x) else 0 for k,x in(('waterRate','wr'),('elecRate','er'),('garbage','gb'))} if not b else {}
        if None in R.values():return bad('Enter the prices as numbers.')
        frm=f.get('from') if b and f.get('from') in(cur(),nxt(cur())) else cur();bid=b['id'] if b else new_id()
        if b and b['owner'] and b['owner']!=(own or {}).get('id') and one('select 1 from settle where owner=?',b['owner']) :return bad('This building already has payments recorded with its owner. Settle and add the new owner’s building separately.')
        with tx():
            if b:run('update buildings set name=?,owner=? where id=?',name,own['id'] if own else None,bid)
            else:run('insert into buildings(id,client,owner,name,created) values(?,?,?,?,?)',bid,u['client'],own['id'] if own else None,name,now().isoformat())
            run('delete from terms where building=? and month>=?',bid,frm);run('insert into terms values(?,?,?,?,?)',bid,frm,pct,base,payto)
        e=eng(bid)
        with e['LOCK']:
            S=e['DB']['settings'];S.update(name=name,**{k:f[n][:40] for n,k in(('payname','payName'),('payno','payNo')) if n in f});S.update(R)
            if not b:S.update(phone=u['phone'],landlord=u['name'],penaltyAmt=0,penaltyGrace=5)
            e['log']('Settings changed on the Bomaly page',name);e['commit']()
        note(u,('Changed the settings of ' if b else 'Added the building ')+name);s.say('Saved.' if b else 'Added. Now put in its houses and tenants.','/building/'+bid)
    def save_mpesa(s,u,b,f):
        old=json.loads(b['mpesa'] or '{}');to='/building/'+b['id'];new={}
        if f.get('same'):
            o=V.building(u,f['same']);new=json.loads((o or {}).get('mpesa') or '{}')
            if not new:return s.none()
        elif not f.get('off'):
            new={k:f.get('m_'+k,'')[:300] for k in('KEY','SECRET','PASSKEY','SHORTCODE','TILL','ENV')}
            for k in('KEY','SECRET','PASSKEY'):new[k]=new[k] or old.get(k,'')
            if not all(new[k] for k in('KEY','SECRET','PASSKEY','SHORTCODE')) or not re.fullmatch(r'\d{4,10}',new['SHORTCODE']) or new['TILL'] and not re.fullmatch(r'\d{4,10}',new['TILL']) or new['ENV'] not in('','sandbox'):return s.say('Fill in the number, key, secret and passkey. The numbers have digits only.',to,True)
        run('update buildings set mpesa=? where id=?',json.dumps(new) if new else None,b['id']);e=eng(b['id'])
        if new:P.make_till(u['client'],new['SHORTCODE'])
        with e['LOCK']:mp_apply(e)
        note(u,('Switched M-Pesa prompts on for ' if new else 'Switched M-Pesa prompts off for ')+b['name'])
        if not new:return s.say('M-Pesa prompts are off for this building.',to)
        e['mp_hello']();ok=e['MP_STATE']['ok'];s.say('Safaricom accepted the keys. Test it with a small payment.' if ok else 'Saved, but Safaricom did not accept the keys: '+str(e['MP_STATE']['msg'])[:160],to,not ok)
    def save_member(s,u,p,f,F):
        o=s.member(u,p[6:]) if p!='/team/new' else None
        if p!='/team/new' and not o:return s.none()
        role=o['role'] if o else f.get('role');ag=one('select kind from clients where id=?',u['client'])['kind']=='agent';ph=msisdn(f.get('phone'));mine={b['id']:b for b in V.buildings(u)};B=[x for x in F.get('b',[]) if x in mine];f2={**f,'b':B}
        bad=lambda m:s.send(V.team_form(u,o,(m,True),f2))
        if role not in('caretaker',)+(('owner',) if ag else ()):return s.none()
        if not f.get('name') or not ph:return bad('Enter a name and a phone number like 0712 345 678.')
        ph='0'+ph[3:]
        if one('select 1 from users where client=? and phone=? and role=? and id!=?',u['client'],ph,role,o['id'] if o else ''):return bad('Someone in your team already has that phone number.')
        if role=='owner':
            for x in B:
                if mine[x]['owner'] and mine[x]['owner']!=(o or {}).get('id'):return bad(mine[x]['name']+' already has another owner. Change it in the building’s settings.')
            if o and one('select 1 from settle where owner=?',o['id']) and any(b['owner']==o['id'] and b['id'] not in B for b in mine.values()):return bad('Money has been recorded with this owner, so their building cannot be taken away here.')
        uid=o['id'] if o else new_id();T={}
        if role=='owner':T={x:terms(x)[-1] for x in B if mine[x]['owner']!=uid and terms(x)}
        with tx():
            if o:run('update users set name=?,phone=?,rights=? where id=?',f['name'][:80],ph,json.dumps({k:int(k in F.get('r',[])) for k,_,_ in RIGHTS[role]}),uid)
            else:run('insert into users(id,client,role,name,phone,rights,created) values(?,?,?,?,?,?,?)',uid,u['client'],role,f['name'][:80],ph,'{}',now().isoformat())
            if role=='owner':
                [run('update buildings set owner=null where owner=? and id=?',uid,x) for x in mine]
                for x in B:run('update buildings set owner=? where id=? and client=?',uid,x,u['client'])
            else:
                run('delete from keeps where user=?',uid)
                for x in B:run('insert into keeps values(?,?)',uid,x)
        note(u,('Changed the login of ' if o else 'Added a login for ')+f['name'][:80])
        if o:return s.say('Saved.','/team/'+uid)
        pin=temp_pin(ph);set_secret(uid,pin,1);n=one('select * from users where id=?',uid);warn='<div class="c">Set the commission for '+', '.join('<a href="/building/%s">%s</a>'%(x,E(mine[x]['name'])) for x in B if x in T)+'.</div>' if any(T[x]['pct']==0 for x in T) else ''
        s.send(V.team_page(u,('The login is ready. Send it now: the PIN is shown once.',False),V.secret_card(n['name'],ph,pin,'PIN',V.WHO[role].lower())+warn))
    # ---- owner ----
    def post_owner(s,u,p,f,F):
        if p=='/code' and can(u,'money'):return s.answer_code(u,f)
        if p=='/match' and s.takes_rent(u):return s.match(u,f)
        if p=='/paste' and s.takes_rent(u):return s.paste(u,f)
        if p=='/ask' and can(u,'approve'):
            x,b=s.ask_of(u,f);to=f.get('to');n=f.get('note','')[:200]
            if not x or to not in('approved','declined','holder'):return s.none()
            if to=='holder' and not n:return s.say('Type your question first, then tap Ask.','/',True)
            if not run("update asks set status=?,note=?,answered=? where id=? and status='owner'",to,u['name']+': '+n if n else '',now().isoformat(),x['id']):return s.say('That was already answered.','/',True)
            note(u,{'approved':'Approved ','declined':'Declined ','holder':'Asked about '}[to]+x['what']);return s.say('Your agent sees your answer.','/')
        s.none()
    # ---- caretaker ----
    def take_photo(s,b,x):
        m=re.fullmatch(r'data:image/(?:jpeg|png|webp);base64,([A-Za-z0-9+/=]+)',x or '')
        if not m:return ''
        d=base64.b64decode(m[1])
        if len(d)>4_000_000 or not(d[:3]==b'\xff\xd8\xff' or d[:4]==b'\x89PNG' or d[8:12]==b'WEBP'):return ''
        i=secrets.token_hex(16)
        with open(eng(b['id'])['DATA']+'/files/'+i,'wb') as h:h.write(d)
        return i
    def post_caretaker(s,u,p,f,F):
        if p=='/report' and can(u,'fix'):return s.report(u,f)
        b=V.building(u,f.get('b',''))
        if not b:return s.none()
        e=eng(b['id'])
        if p=='/read' and can(u,'read'):
            ph={k:s.take_photo(b,f.get(k+'p')) for k in('w','e')};r=save_reading(e,f.get('uid',''),cur(),f.get('w'),f.get('e'),u['name'],ph,f.get('sure')=='1');sk=f.get('skip','') if re.fullmatch(r'[\w,~.\-]{0,2000}',f.get('skip','')) else ''
            ok=r[3:] if r[:3]=='ok:' else ''
            if r and not ok:
                for x in ph.values():
                    if x:os.remove(e['DATA']+'/files/'+x)
                return s.send(V.care_home(u,(r[5:] if r[:5]=='sure:' else r,True),{'skip':sk},{'uid':f.get('uid'),'w':f.get('w'),'e':f.get('e'),'ask':r[:5]=='sure:'}))
            note(u,'Read the meters of %s %s'%(b['name'],e['DB']['units'][f['uid']].get('label')));return s.say(ok or 'Saved.','/?skip='+sk if sk else '/')
        if p=='/fix' and can(u,'fix') and f.get('to') in('progress','fixed'):
            with e['LOCK']:
                r=e['DB']['requests'].get(f.get('id',''))
                if not r or e['rkind'](r)!='repair' or r.get('status') not in('open','progress'):r=None
                else:r['status']=f['to'];r.setdefault('updates',[]).append({'at':now().isoformat(timespec='seconds'),'status':f['to'],'note':''});e['log']('Repair '+('fixed' if f['to']=='fixed' else 'started')+' by '+u['name'],r.get('cat') or '',r.get('tenantId') or '');e['commit']()
            if not r:return s.say('That repair was already changed.','/repairs',True)
            return s.say('Saved. The tenant sees it in their app.','/repairs')
        if p=='/cash' and can(u,'cash'):
            a=amount(f.get('amount'),10_000_000);tid=f.get('tid','')
            if not a:return s.say('Enter whole shillings.','/houses',True)
            if tid not in[h['tid'] for h in houses(e)]:return s.none()
            with e['LOCK']:twice=any(x.get('tenantId')==tid and x.get('method')=='Cash' and num(x.get('amount'))==a and time.time()*1000-num(x.get('created'))<120000 for x in e['DB']['payments'].values())
            if twice:return s.say('That payment was just saved.','/houses',True)
            add_payment(e,tid,a,str(today()),'Cash','',u['name'],'Cash received by '+u['name']);note(u,'Took %s in cash at %s'%(kes(a),b['name']));return s.say('Saved: '+kes(a)+' in cash.','/houses')
        s.none()
    def report(s,u,f):
        bid,_,uid=f.get('w','').partition(':');b=V.building(u,bid);cost=amount(f['cost'],50_000_000) if f.get('cost') else 0;txt=f.get('text','')[:600]
        if not b:return s.none()
        if not txt or cost is None or f.get('cat') not in[n for n,_ in BASE['CATS']]:return s.send(V.care_report(u,('Say what is wrong. The money needed is in whole shillings.',True),f))
        e=eng(bid);h=next((x for x in houses(e) if x['uid']==uid),None);at=now().isoformat(timespec='seconds')
        if uid and not h:return s.none()
        with e['LOCK']:again=bool(h and h['tid']) and any(r.get('tenantId')==h['tid'] and r.get('text')==txt and r.get('source')=='landlord' and time.time()-num(r.get('ts'))<120 for r in e['DB']['requests'].values())
        if again or s.twice('select 1 from asks where building=? and what=? and by=?',bid,('House %s: '%h['label'] if h else '')+txt[:100],u['name']):return s.say('That was just sent.','/repairs',True)
        if h and h['tid']:
            pid=s.take_photo(b,f.get('ph'))
            with e['LOCK']:e['DB']['requests']['q'+new_id()]={'tenantId':h['tid'],'unitId':uid,'kind':'repair','source':'landlord','cat':f['cat'],'text':txt,'photo':pid,'status':'open','date':str(today()),'created':at,'ts':time.time(),'updates':[{'at':at,'status':'open','note':'Reported by '+u['name']}]};e['commit']()
        if cost or not(h and h['tid']):run('insert into asks(id,building,what,amount,status,by,created) values(?,?,?,?,?,?,?)',new_id(),bid,('House %s: '%h['label'] if h else '')+txt[:100],cost,'holder',u['name'],now().isoformat())
        note(u,'Reported a problem at '+b['name']);s.say('Sent to the office.','/repairs')
# ---- work in the background ----
def loop():
    n=0
    while True:
        try:
            if n%1800==0:make_bills();daily_copy()
        except Exception as x:print('Bills or copies failed:',x,flush=True)
        for e in list(ENG.values()):   # payments that Safaricom has not answered yet
            try:
                if not e['STK']:continue
                with e['LOCK']:
                    for x in e['STK'].values():
                        if x.get('st')=='sending' and time.time()-x['ts']>120:x.update(st='error',msg='No reply from Safaricom',unsure=True)
                    due=[k for k,x in e['STK'].items() if x.get('cid') and x.get('next',0)<=time.time() and (x.get('st')=='sent' or x.get('st')=='unknown' and time.time()-x['ts']<DAY)]
                for k in due:e['mp_check'](k)
            except Exception as x:print('M-Pesa check failed:',x,flush=True)
        n+=2;time.sleep(2)
def first_admin():
    ph=msisdn(os.environ.get('BOMALY_ADMIN_PHONE'));pw=os.environ.get('BOMALY_ADMIN_PASSWORD','');a=one("select * from users where role='admin'")
    if not a and not(ph and pw):raise SystemExit('No admin yet. Add BOMALY_ADMIN_PHONE (your number) and BOMALY_ADMIN_PASSWORD (10 characters or more), then restart.')
    if pw and len(pw)<10:raise SystemExit('BOMALY_ADMIN_PASSWORD needs 10 characters or more.')
    if not a:uid=new_id();run("insert into users(id,role,name,phone,created) values(?,'admin',?,?,?)",uid,os.environ.get('BOMALY_ADMIN_NAME') or 'Admin','0'+ph[3:],now().isoformat());set_secret(uid,pw,0);set_setting('admin_env',key(pw+uid));print('Admin login made from the settings.',flush=True);return
    if ph and '0'+ph[3:]!=a['phone']:run('update users set phone=? where id=?','0'+ph[3:],a['id'])
    if os.environ.get('BOMALY_ADMIN_NAME') and os.environ['BOMALY_ADMIN_NAME']!=a['name']:run('update users set name=? where id=?',os.environ['BOMALY_ADMIN_NAME'],a['id'])
    if pw and setting('admin_env')!=key(pw+a['id']):   # changed in the deployment: that one counts from now on
        set_secret(a['id'],pw,0);set_setting('admin_env',key(pw+a['id']));run("delete from sessions where who=?",a['id']);print('Admin password set from the settings.',flush=True)
if __name__=='__main__':
    first_admin();os.environ.pop('BOMALY_ADMIN_PASSWORD',None)
    for b in rows('select id,name from buildings'):
        try:eng(b['id'])
        except Exception as x:print('BUILDING NOT OPENED: %s (%s). %s'%(b['name'],b['id'],x),flush=True)
    for n in os.listdir(DATA+'/backup'):
        if n.startswith('full-'):os.remove(DATA+'/backup/'+n)
    for b in rows('select client,mpesa from buildings where mpesa is not null'):P.make_till(b['client'],json.loads(b['mpesa'])['SHORTCODE'])
    threading.Thread(target=loop,daemon=True).start();threading.Thread(target=P.catch_up_loop,daemon=True).start()
    def bye(sig,frm):
        def go():
            for e in ENG.values():e['LOCK'].acquire()   # let a save in progress finish
            DBL.acquire();os._exit(0)
        threading.Thread(target=go,daemon=True).start()
    try:signal.signal(signal.SIGTERM,bye)
    except(ValueError,OSError):pass
    print('Bomaly: records in %s, %d buildings, port %d.%s'%(DATA,len(ENG),PORT,'' if public_url() else ' Set the address under Settings, so links in messages use it.'),flush=True)
    class Srv(ThreadingHTTPServer):daemon_threads=True;request_queue_size=64
    Srv((HOST,PORT),B).serve_forever()
