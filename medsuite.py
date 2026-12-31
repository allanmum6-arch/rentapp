#!/usr/bin/env python3
"""Medsuite's website, with an admin section. Python standard library only. Start: python3 medsuite.py"""
import sys,signal,os
if __name__=='__main__' and '--version' in sys.argv:print('Medsuite website 1.0');sys.exit()
PORT=int(os.environ.get('PORT') or 8930);HOST=os.environ.get('MEDSUITE_HOST') or '0.0.0.0'
def claim_port():
    """After an update Homedroid can lose track of the older copy, which keeps the port. Stop that copy, and only that: a process
    that runs medsuite.py on this port, from this folder or with the same content."""
    import socket,time
    def busy():
        k=socket.socket()
        try:k.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);k.bind((HOST,PORT));return False
        except OSError:return True
        finally:k.close()
    if not busy():return
    me=os.path.realpath(__file__);mine=[]
    data=lambda env,base:os.path.realpath(os.path.expanduser(env.get('MEDSUITE_DATA') or base+'/data'))
    for pid in ([int(x) for x in os.listdir('/proc') if x.isdigit()] if os.path.isdir('/proc') else []):
        if pid in(os.getpid(),os.getppid()):continue
        try:
            args=[x.decode('utf-8','replace') for x in open('/proc/%d/cmdline'%pid,'rb').read().split(b'\0')];scr=[x for x in args[1:6] if os.path.basename(x)=='medsuite.py']
            if not scr:continue
            env=dict(x.split('=',1) for x in open('/proc/%d/environ'%pid,'rb').read().decode('utf-8','replace').split('\0') if '=' in x);p=os.path.realpath(os.path.join(os.readlink('/proc/%d/cwd'%pid).replace(' (deleted)',''),scr[0]))
            if int(env.get('PORT') or 8930)==PORT and (p==me or data(env,os.path.dirname(p))==data(os.environ,os.path.dirname(me))):mine.append(pid)
        except(OSError,ValueError):continue
    if not mine:raise SystemExit('Port %d is used by another program. Set PORT to a free one, for example 8931, then restart.'%PORT)
    for sig in(signal.SIGTERM,signal.SIGKILL):
        for pid in mine:
            try:os.kill(pid,sig)
            except OSError:pass
        for _ in range(24):
            time.sleep(.25)
            if not busy():print('Stopped an older copy of the website that held port %d.'%PORT,flush=True);return
    raise SystemExit('Port %d is still busy. Restart the phone, then start the website again.'%PORT)
if __name__=='__main__':claim_port()
import re,time,json,gzip,hashlib,hmac,secrets,threading,tempfile,copy,traceback
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from urllib.parse import parse_qs,urlsplit,quote,unquote
import store as S,content as C,admin as A
from pages import Page,intl,mix,E
PINGS=os.environ.get('MEDSUITE_TEST_PING','https://%s/ping')   # tests only
FILES={'/style.css':'text/css; charset=utf-8','/site.js':'text/javascript; charset=utf-8','/admin.css':'text/css; charset=utf-8','/admin.js':'text/javascript; charset=utf-8','/archivo.woff2':'font/woff2','/onest.woff2':'font/woff2'}
STATIC={k:open(S.ROOT+k,'rb').read() for k in FILES};VER=hashlib.sha256(b''.join(STATIC[k] for k in sorted(STATIC))).hexdigest()[:10]
TYPES={'jpg':'image/jpeg','png':'image/png','webp':'image/webp','pdf':'application/pdf'}
CSP="default-src 'none'; img-src 'self' blob: data:; style-src 'self'; script-src 'self'; font-src 'self'; connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
TRY={};TL=threading.Lock();FLASH={}
def often(kind,who,most,secs):
    """True when somebody has done this too often lately. Counts this time too."""
    with TL:
        t=time.time()
        if len(TRY)>5000:
            for k in [k for k,v in TRY.items() if v[-1]<t-86400]:del TRY[k]
        L=[x for x in TRY.get((kind,who),[]) if x>t-secs];L.append(t);TRY[(kind,who)]=L[-(most+2):];return len(L)>most
class TooBig(Exception):pass
class Web(BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1';server_version='Medsuite';sys_version='';timeout=40
    def log_message(s,*a):pass
    def send(s,body='',code=200,type='text/html; charset=utf-8',hdr={},cache='no-cache'):
        b=body.encode() if isinstance(body,str) else body;h={'Content-Type':type,'Cache-Control':cache,'X-Content-Type-Options':'nosniff','Referrer-Policy':'strict-origin-when-cross-origin','Content-Security-Policy':CSP,'X-Frame-Options':'DENY',**hdr}
        if s.https():h['Strict-Transport-Security']='max-age=15552000'
        if len(b)>900 and re.match('text/|image/svg|application/(json|xml)',type) and 'gzip' in s.headers.get('Accept-Encoding',''):b=gzip.compress(b,6);h['Content-Encoding']='gzip';h['Vary']='Accept-Encoding'
        s.send_response(code)
        for k,v in h.items():
            for x in v if isinstance(v,list) else [v]:s.send_header(k,x)
        s.send_header('Content-Length',str(len(b)));s.end_headers();s.done=True
        if s.command!='HEAD':s.wfile.write(b)
    def file(s,path,type,cache,hdr={}):
        """Send a file, also in parts, the way PDF readers ask for it."""
        size=os.path.getsize(path);a,z,code=0,size-1,200;m=re.fullmatch(r'bytes=(\d*)-(\d*)',s.headers.get('Range','').strip())
        if m and (m[1] or m[2]):
            a,z=(int(m[1]),min(int(m[2] or size-1),size-1)) if m[1] else (max(size-int(m[2]),0),size-1)
            if a>z:return s.send('',416,hdr={'Content-Range':'bytes */%d'%size})
            code=206
        s.send_response(code)
        for k,v in {'Content-Type':type,'Cache-Control':cache,'X-Content-Type-Options':'nosniff','Content-Security-Policy':"default-src 'none'; sandbox" if type!='application/pdf' else "frame-ancestors 'none'",'Accept-Ranges':'bytes',**hdr}.items():s.send_header(k,v)
        if code==206:s.send_header('Content-Range','bytes %d-%d/%d'%(a,z,size))
        s.send_header('Content-Length',str(z-a+1));s.end_headers();s.done=True
        if s.command=='HEAD':return
        with open(path,'rb') as f:
            f.seek(a);n=z-a+1
            while n>0:
                b=f.read(min(n,65536))
                if not b:break
                s.wfile.write(b);n-=len(b)
    def go(s,to,ck=None,code=303):s.send('',code,hdr={'Location':to,**({'Set-Cookie':ck} if ck else {})})
    def local(s):return s.client_address[0] in('127.0.0.1','::1')
    def https(s):return s.local() and s.headers.get('X-Forwarded-Proto')=='https'
    def ip(s):
        i=(s.headers.get('CF-Connecting-IP') if s.local() else '') or s.client_address[0]   # only the tunnel on this machine may say who is calling
        return ':'.join(i.split(':')[:4]) if ':' in i and '.' not in i else i
    def cookie(s,n='ms'):m=re.search(r'(?:^|;\s*)'+n+r'=([\w-]+)',s.headers.get('Cookie',''));return m[1] if m else ''
    def ck(s,v,life,n='ms'):return '%s=%s; Path=/; HttpOnly; SameSite=Lax; Max-Age=%d%s'%(n,v,life,'; Secure' if s.https() else '')
    def size(s,most):
        n=s.headers.get('Content-Length','')
        if not n.isdigit() or 'chunked' in s.headers.get('Transfer-Encoding','').lower():raise ValueError
        if int(n)>most:raise TooBig
        return int(n)
    def body(s,most):
        n=s.size(most);b=s.rfile.read(n);s.read=True
        if len(b)<n:raise ValueError
        return b
    def form(s,most=600_000):return parse_qs(s.body(most).decode('utf-8','replace'),keep_blank_values=True,max_num_fields=4000)
    def answer(s,fn):
        s.done=False;s.read=s.command in('GET','HEAD')
        try:
            h=s.headers.get('Host','').strip().lower();s.host=re.sub(r':\d+$','',h);s.netloc=h if re.fullmatch(r'[\w.\-]+(:\d+)?|\[[0-9a-f:]+\](:\d+)?',h) else 'localhost'
            u=urlsplit(s.path);s.p=u.path;s.q={k:v[0] for k,v in parse_qs(u.query,keep_blank_values=True,max_num_fields=50).items()};s.S=S.session(s.cookie());fn()
        except(BrokenPipeError,ConnectionResetError,TimeoutError):s.close_connection=True;return
        except TooBig:
            s.close_connection=True;n=min(int(s.headers['Content-Length']),90_000_000) if s.S else 0   # let the phone finish sending, or it never sees the answer
            while n>0:
                b=s.rfile.read(min(n,65536))
                if not b:break
                n-=len(b)
            s.send(json.dumps({'error':'That file is too large.'}),413,'application/json')
        except(ValueError,UnicodeError) as e:
            if s.done:s.close_connection=True;return
            s.close_connection=True;s.send('That could not be read. Go back and try again.',400,'text/plain; charset=utf-8')
        except Exception:
            print('Error on',s.command,s.p,flush=True);traceback.print_exc()
            if not s.done:s.send('Something went wrong. Go back and try again.',500,'text/plain; charset=utf-8')
        if not s.read:s.close_connection=True   # what was not read must not be taken for the next request
    def do_GET(s):s.answer(s.get)
    def do_HEAD(s):s.answer(s.get)
    def do_POST(s):s.answer(s.post)
    # ---- the website
    def page(s):
        d=S.DOC;return Page(d,s.host in [x for x in d['addr'].values() if x],('https' if s.https() else 'http')+'://'+s.netloc,bool(s.S),S.has,VER)
    def show(s,h,code=200):s.send(h,code,cache='private, no-store' if s.S or s.command=='POST' else 'no-cache')
    def solution(s,k,**kw):return s.page().solution(k,**kw) if k!='main' else s.page().main(**kw)
    def get(s):
        p=s.p;d=S.DOC;ad=d['addr']
        if p in STATIC:return s.send(STATIC[p],type=FILES[p],cache='public, max-age=31536000, immutable' if s.path.endswith('?'+VER) or p.endswith('woff2') else 'no-cache')
        if p=='/ping':return s.send('medsuite-website '+S.ADMIN.get('id',''),type='text/plain; charset=utf-8',cache='no-store')
        if p=='/look.css':c=d['look']['color'];return s.send(':root{--a:%s;--at:%s}'%(c,mix(c,.07)),type='text/css; charset=utf-8')
        if p in('/icon.svg','/favicon.ico'):return s.send('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="5" fill="%s"/><path d="M8 23V9h3.6L16 17l4.400-8H24v14h-3.500v-8.300L17 21h-2l-3.500-6.300V23z" fill="#fff"/></svg>'%d['look']['color'],type='image/svg+xml')
        m=re.fullmatch('/media/('+S.FILE.pattern+')',p)
        if m and S.has(m[1]):return s.file(S.MEDIA+'/'+m[1],TYPES[m[2]],'public, max-age=31536000, immutable')
        if p=='/company-profile.pdf' and S.has(d['docs']['profile']):return s.file(S.MEDIA+'/'+d['docs']['profile'],'application/pdf','no-cache',{'Content-Disposition':'inline; filename="company-profile.pdf"'})
        if p=='/robots.txt':
            on=ad['main'] and s.host in ad.values();return s.send('User-agent: *\n'+('Disallow: /admin\nSitemap: https://'+s.host+'/sitemap.xml\n' if on else 'Disallow: /\n'),type='text/plain; charset=utf-8')
        if p=='/sitemap.xml' and ad['main']:
            L=['https://'+ad['main']+'/']+['https://'+(ad[k]+'/' if ad[k] else ad['main']+'/'+k) for k in C.SITES if d[k]['on']]+(['https://'+(ad['software'] or ad['main']+'/software')+'/medmaint'] if d['medmaint']['on'] and d['software']['on'] else [])
            return s.send('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join('<url><loc>'+E(x)+'</loc></url>' for x in L)+'</urlset>',type='application/xml')
        if p=='/admin' or p.startswith('/admin/'):return s.admin_get(p[6:].strip('/'))
        if ad['main'] and s.host=='www.'+ad['main']:return s.go('https://'+ad['main']+s.path,code=301)
        mine=next((k for k in C.SITES if ad[k] and ad[k]==s.host),'');q=urlsplit(s.path).query;tail='?'+q if q else ''
        kw={'topic':s.q.get('topic','')[:80]}
        if 'sent' in s.q:kw['sent']=s.q['sent'][:80]
        r=p.rstrip('/') or '/'
        if r=='/':
            if mine and d[mine]['on']:return s.show(s.solution(mine,**kw))
            if not mine:return s.show(s.solution('main',**kw))
        k=r[1:]
        if k in C.SITES and d[k]['on']:
            if mine==k:return s.go('/'+tail)
            if s.host in ad.values() and s.host!='' and (ad[k] or mine and ad['main']):return s.go('https://'+(ad[k]+'/' if ad[k] else ad['main']+'/'+k)+tail,code=302)
            return s.show(s.solution(k,**kw))
        if k in('software/medmaint','medmaint') and d['medmaint']['on'] and d['software']['on'] and (k!='medmaint' or mine=='software'):return s.show(s.page().medmaint())
        for a,t in(('privacy','Privacy policy'),('terms','Terms and conditions'),('warranty','Warranty and returns')):
            if k==a and d['docs'][a].strip():return s.show(s.page().doc(a,t))
        s.show(s.page().lost(),404)
    def post(s):
        o=s.headers.get('Origin')   # a form on somebody else's website cannot post here
        if o and o!='null' and urlsplit(o).netloc.lower()!=s.headers.get('Host','').strip().lower() or s.headers.get('Sec-Fetch-Site')=='cross-site':return s.send('Open the website and try again from there.',403,'text/plain; charset=utf-8')
        if s.p=='/enquiry':return s.enquiry()
        if s.p.startswith('/admin/'):return s.admin_post(s.p[7:].strip('/'))
        s.show(s.page().lost(),404)
    def enquiry(s):
        f={k:re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u202a-\u202e\u2066-\u2069]','',v[0]) for k,v in s.form(40_000).items()};k=f.get('site','main')
        if k not in C.SITES or not S.DOC[k]['on']:k='main'
        nm=re.sub(r'\s+',' ',f.get('name','')).strip()[:80];ph=re.sub(r'\s+',' ',f.get('phone','')).strip()[:24];more=f.get('more','').replace('\r\n','\n').strip()[:1000]
        T=[x['name'] for x in S.DOC[k]['fopts']] if k!='main' else [S.DOC[x]['name'] for x in C.SITES]+['Something else'];tp=f.get('topic','');tp=tp if tp in T else ''
        ours=S.DOC['addr'].get(k)==s.host if k!='main' else True;back='/' if ours else '/'+k
        if not f.get('website'):   # a robot fills in the hidden box: it is told all is well, nothing is kept
            err='Type your name.' if not nm else 'Check the phone number. It should look like 0712 345 678.' if not intl(ph) else ''
            if not err and (often('ask',s.ip(),6,900) or often('ask','all',300,86400)):err='Too many messages from here just now. Please call us, or try again in 15 minutes.'
            if err:return s.show(s.solution(k,err=err,f={**f,'name':nm,'phone':ph,'more':more}),400 if 'Too many' not in err else 429)
            S.ask(nm,ph,tp,k,more)
        s.go(back+'?sent='+quote(tp)+'#contact')
    # ---- the admin section
    def say(s,msg,to,bad=False):
        with TL:
            for x in [x for x,v in FLASH.items() if v[2]<time.time()]:del FLASH[x]
            FLASH[s.S['csrf']]=(msg,bad,time.time()+60)
        s.go(to)
    def adm(s,title,body,at='',code=200,flash=None):
        with TL:f=flash or FLASH.pop(s.S['csrf'],None)
        s.send(A.page(title,body,s.S['csrf'],at,f,sum(1 for x in S.ASK if not x['done']),VER),code,cache='private, no-store')
    def admin_get(s,p):
        if not s.S:return s.send(A.login(ver=VER),cache='private, no-store') if p in('','login') else s.go('/admin')
        c=s.S['csrf']
        if p in('','login'):return s.adm('Start',A.home(c),'home')
        if p.startswith('edit/') and p[5:] in C.SCREENS:return s.adm(C.SCREENS[p[5:]][0],A.edit(p[5:],c),p[5:])
        for k,t,fn in(('enquiries','Enquiries',A.enquiries),('addresses','Web addresses',A.addresses),('history','Undo changes',A.hist),('safety','Password and backup',A.safety)):
            if p==k:return s.adm(t,fn(c),k)
        if p=='enquiries.csv':return s.send(A.csv(),type='text/csv; charset=utf-8',hdr={'Content-Disposition':'attachment; filename="enquiries-%s.csv"'%S.now().strftime('%Y-%m-%d')},cache='private, no-store')
        if p=='backup.zip':
            fd,t=tempfile.mkstemp(dir=S.DATA,suffix='.zip');os.close(fd)
            try:S.backup(t);return s.file(t,'application/zip','private, no-store',{'Content-Disposition':'attachment; filename="medsuite-website-%s.zip"'%S.now().strftime('%Y-%m-%d')})
            finally:os.remove(t)
        s.adm('Not found','<h1>That page is not here</h1><p><a href="/admin">Back to the start</a></p>',code=404)
    def admin_post(s,p):
        if p=='login':
            f=s.form(5000);pw=f.get('password',[''])[0]
            if often('login',s.ip(),8,900) or often('login','all',120,900):return s.send(A.login('Too many tries. Wait 15 minutes.',VER),429,cache='no-store')
            if not S.good(pw[:300]):return s.send(A.login('That password is not right.',VER),401,cache='no-store')
            with TL:TRY.pop(('login',s.ip()),None)
            if s.cookie():S.close_session(s.cookie())
            return s.go('/admin',s.ck(S.open_session(),14*86400))
        if not s.S:
            return s.send(json.dumps({'error':'You are logged out. Log in again in another tab, then save again here.'}),401,'application/json') if p in('upload','restore') else s.go('/admin')
        good=lambda t:hmac.compare_digest(str(t).encode(),s.S['csrf'].encode())
        if p in('upload','restore'):
            js=lambda x,c=200:s.send(json.dumps(x),c,'application/json',cache='no-store')
            if not good(s.headers.get('X-CSRF','')):return js({'error':'Open this page again, then try once more.'},403)
            if p=='upload':
                w='pdf' if s.q.get('kind')=='pdf' else 'img';n=S.add_file(s.body(20_000_000 if w=='pdf' else 12_000_000),w)
                return js({'file':n}) if n else js({'error':'That is not a PDF.' if w=='pdf' else 'That is not a picture this website can use. Choose a JPG, PNG or WebP.'},400)
            n=s.size(200_000_000);fd,t=tempfile.mkstemp(dir=S.DATA,suffix='.zip')
            try:
                with os.fdopen(fd,'wb') as o:
                    while n>0:
                        b=s.rfile.read(min(n,65536))
                        if not b:raise ValueError
                        o.write(b);n-=len(b)
                s.read=True;e=S.restore(t,A.clean)
            finally:os.remove(t)
            return js({'error':e},400) if e else js({'ok':'The backup is back in place.'})
        f=s.form(3_000_000);one=lambda k:f.get(k,[''])[0]
        if not good(one('csrf')):return s.say('That page was too old. Nothing was saved. Try again.','/admin',True)
        c=s.S['csrf']
        if p=='logout':S.close_session(s.cookie());return s.go('/admin',s.ck('',0))
        if p.startswith('edit/') and p[5:] in C.SCREENS:
            k=p[5:]
            with S.LOCK:
                try:doc,err=A.take(k,f)
                except A.Broken as e:return s.say(str(e),'/admin/'+p,True)
                if not err:new=S.keep(doc,'editing '+(S.DOC[k]['name'] if k in C.SITES else C.SCREENS[k][0]))
            if err:return s.adm(C.SCREENS[k][0],A.edit(k,c,doc,err),k,400)
            return s.say('Saved. The website shows it now.' if new else 'Nothing was different, so nothing changed.','/admin/'+p)
        if p=='enquiries':
            d=one('do');ok=S.change_ask(one('id'),**({'delete':True} if d=='delete' else {'done':d=='done'}));return s.say({'delete':'Deleted.','done':'Marked as done.'}.get(d,'Moved back to the new ones.') if ok else 'That enquiry is not here any more.','/admin/enquiries',not ok)
        if p=='history':ok=S.bring_back(one('n'));return s.say('The website is back to how it was then.' if ok else 'That version is not here any more.','/admin/history',not ok)
        if p=='password':
            if often('login',s.ip(),8,900):return s.say('Too many tries. Wait 15 minutes.','/admin/safety',True)
            if not S.good(one('old')[:300]):return s.say('The password now is not right.','/admin/safety',True)
            if not 10<=len(one('new'))<=300:return s.say('The new password needs 10 characters or more.','/admin/safety',True)
            if one('new')!=one('again'):return s.say('The two new passwords are not the same.','/admin/safety',True)
            S.set_password(one('new'));return s.go('/admin',s.ck(S.open_session(),14*86400))
        if p=='addresses':
            v={}
            for k in S.DOC['addr']:v[k]=re.sub(r'^https?://|/.*$','',one(k).strip().lower())
            L=[x for x in v.values() if x];wrong=next((x for x in L if not A.HOST.fullmatch(x)),'')
            e='Check this address: '+wrong if wrong else 'Two of the addresses are the same.' if len(set(L))<len(L) else 'Type the address of the front page too.' if L and not v['main'] else ''
            if not e:
                bad=reach_all([x for x in L if x not in S.DOC['addr'].values()])
                if bad:e='Nothing was saved. '+', '.join(bad)+(' does' if len(bad)==1 else ' do')+' not open this website yet. Check it in Cloudflare, wait a minute, then try again.'
            if e:return s.adm('Web addresses',A.addresses(c,v,e),'addresses',400)
            with S.LOCK:d=copy.deepcopy(S.DOC);d['addr']=v;S.keep(d,'changing the web addresses')
            return s.say('Saved. The website uses these addresses now.' if L else 'Saved. The website uses no addresses of its own now.','/admin/addresses')
        s.adm('Not found','<h1>That page is not here</h1>',code=404)
def reach_all(L):
    """The addresses that do not lead to this very website."""
    import urllib.request
    class No(urllib.request.HTTPRedirectHandler):
        def redirect_request(*a):return None
    bad=[];ok='medsuite-website '+S.ADMIN['id']
    def one(x):
        try:
            with urllib.request.build_opener(No).open(urllib.request.Request(PINGS%x if '%s' in PINGS else PINGS,headers={'User-Agent':'Mozilla/5.0 Medsuite','Host':x} if PINGS!='https://%s/ping' else {'User-Agent':'Mozilla/5.0 Medsuite'}),timeout=12) as r:
                if r.read(200).decode('utf-8','replace').strip()==ok:return
        except Exception:pass
        bad.append(x)
    T=[threading.Thread(target=one,args=(x,),daemon=True) for x in L];[t.start() for t in T];[t.join(15) for t in T]
    return [x for x in L if x in bad]
def chores():
    while True:
        try:S.tidy()
        except Exception as x:print('Tidying up failed:',x,flush=True)
        time.sleep(43200)
if __name__=='__main__':
    S.start_admin(os.environ.pop('MEDSUITE_ADMIN_PASSWORD',''))
    if not S.ADMIN.get('id'):S.ADMIN['id']=secrets.token_hex(12);S.save('admin.json',S.ADMIN)
    if not os.path.exists(S.DATA+'/content.json'):S.save('content.json',S.DOC)
    n=S.ready_pictures()
    if n:print('%d ready pictures are in place.'%n,flush=True)
    for n in os.listdir(S.DATA):
        if n.endswith(('.zip','.new')):os.remove(S.DATA+'/'+n)
    threading.Thread(target=chores,daemon=True).start()
    def bye(*_):
        def go():S.LOCK.acquire();os._exit(0)   # let a save in progress finish
        threading.Thread(target=go,daemon=True).start()
    try:signal.signal(signal.SIGTERM,bye)
    except(ValueError,OSError):pass
    class Srv(ThreadingHTTPServer):
        daemon_threads=True;request_queue_size=64
        def handle_error(s,*a):
            if not isinstance(sys.exc_info()[1],(ConnectionError,TimeoutError)):ThreadingHTTPServer.handle_error(s,*a)
    print('Medsuite website: content in %s, port %d. Admin section at /admin'%(S.DATA,PORT),flush=True)
    Srv((HOST,PORT),Web).serve_forever()
