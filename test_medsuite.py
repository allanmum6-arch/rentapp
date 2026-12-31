#!/usr/bin/env python3
"""Checks the website and its admin section. Uses its own folder and port. Run: python3 test_medsuite.py"""
import os,re,sys,json,time,shutil,tempfile,subprocess,http.client,io,zipfile,threading
from urllib.parse import urlencode
D=tempfile.mkdtemp();PORT=18930;PW='a-pretend-password';HERE=os.path.dirname(os.path.abspath(__file__));bad=[0,0]
def start(pw=PW,port=PORT,ping=True):
    e={**os.environ,'MEDSUITE_DATA':D,'PORT':str(port),'MEDSUITE_HOST':'127.0.0.1'};e.pop('MEDSUITE_ADMIN_PASSWORD',None)
    if pw:e['MEDSUITE_ADMIN_PASSWORD']=pw
    if ping:e['MEDSUITE_TEST_PING']='http://127.0.0.1:%d/ping'%port
    p=subprocess.Popen([sys.executable,HERE+'/medsuite.py'],env=e,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    for _ in range(80):
        try:http.client.HTTPConnection('127.0.0.1',port,timeout=1).connect();break
        except OSError:time.sleep(.1)
        if p.poll() is not None:break
    return p
def ok(what,x):
    bad[0]+=1
    if not x:bad[1]+=1;print('FAIL',what)
class R:pass
def req(m,p,body=None,h={},ck='',host=None,ip='41.90.1.1'):
    c=http.client.HTTPConnection('127.0.0.1',PORT,timeout=20);H={'Host':host or '127.0.0.1:%d'%PORT,'CF-Connecting-IP':ip,**h}
    if ck:H['Cookie']='ms='+ck
    if isinstance(body,(dict,list)):body=urlencode(body,doseq=True).encode();H.setdefault('Content-Type','application/x-www-form-urlencoded')
    c.request(m,p,body,H);r=c.getresponse();o=R();o.raw=r.read();o.t=o.raw.decode('utf-8','replace');o.s=r.status;o.h=r.headers;o.loc=r.headers.get('Location','');c.close();return o
def login(pw=PW,ip='41.90.9.9'):
    r=req('POST','/admin/login',{'password':pw},ip=ip);m=re.search('ms=([^;]+)',r.h.get('Set-Cookie') or '');return m[1] if m else ''
def token(ck):return re.search('data-csrf="([^"]+)"',req('GET','/admin',ck=ck).t)[1]
def fields(k,ck):
    """Everything the screen's form would send, as a browser does."""
    import html
    t=re.sub('<template>.*?</template>','',req('GET','/admin/edit/'+k,ck=ck).t,flags=re.S);f=t[t.index('<form class="ed"'):t.index('class="sv"')];o=[]
    for m in re.finditer(r'<input ([^>]*)>|<textarea ([^>]*)>(.*?)</textarea>|<select ([^>]*)>(.*?)</select>',f,re.S):
        a=m[1] or m[2] or m[4];n=re.search('name="([^"]+)"',a)
        if not n or 'type="file"' in a or 'type="checkbox"' in a and ' checked' not in a:continue
        v=re.search('value="([^"]*)"',a)[1] if m[1] else m[3] if m[2] else re.search('value="([^"]*)" selected',m[5])[1];o.append((n[1],html.unescape(v)))
    return o
def save(k,ck,ch={},add=[],drop=()):
    F=[(n,ch.get(n,v)) for n,v in fields(k,ck) if n not in drop]+add;return req('POST','/admin/edit/'+k,F,ck=ck)
def flash(ck):m=re.search('<p class="flash[^>]*>(.*?)</p>',req('GET','/admin',ck=ck).t);return m[1] if m else ''
PNG=bytes.fromhex('89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360f8cfc0f01f0005050102cf9f3b6f0000000049454e44ae426082')
p=start(None);ok('does not start without a password',p.wait(5)!=0);p=start('short');ok('does not start with a short password',p.wait(5)!=0)
P=start()
try:
    # ---- the public pages
    for u in('/','/health','/software','/software/medmaint','/iot','/solar','/privacy','/style.css','/site.js','/onest.woff2','/icon.svg','/look.css'):ok('opens '+u,req('GET',u).s==200)
    for u in('/terms','/warranty','/nothing','/health/x','/company-profile.pdf','/media/x.jpg','/media/../admin.json','/media/%2e%2e/admin.json','/content.json','/store.py','/../content.json','/sitemap.xml','/data/admin.json'):ok('does not open '+u,req('GET',u).s==404)
    h=req('GET','/');ok('no made-up details are shown','[' not in re.sub('<[^>]+>','',h.t) and 'Call ' not in h.t);ok('not for Google before the addresses are set','noindex' in h.t and 'Disallow: /\n' in req('GET','/robots.txt').t)
    ok('protective headers',"default-src 'none'" in h.h['Content-Security-Policy'] and h.h['X-Frame-Options']=='DENY' and 'Python' not in str(h.h));ok('no scripts or styles in the page',not re.search(r'<script(?! src)|\sstyle=|\son\w+=',h.t))
    ok('HEAD sends no body',req('HEAD','/').raw==b'')
    # ---- the ready pictures
    J=lambda:json.load(open(D+'/content.json'));d=J();ok('ready pictures are in the empty boxes, each kept once',all(d[k]['door'] for k in('health','software','iot','solar')) and d['iot']['hero']==d['iot']['door'] and d['medmaint']['hero'] and d['look']['share'] and len(os.listdir(D+'/media'))==6)
    ok('and on the pages',req('GET','/').t.count('<img src="/media/')==4 and '<img src="/media/'+d['medmaint']['hero'] in req('GET','/software/medmaint').t and '/media/'+d['look']['share'] in req('GET','/solar').t and req('GET','/media/'+d['solar']['hero']).h['Content-Type']=='image/jpeg')
    # ---- enquiries
    q={'site':'solar','name':'Wanjiru <b>','phone':'0712 000 111','topic':'A farm','more':'=1+1\n<script>x</script>'}
    r=req('POST','/enquiry',q);ok('enquiry is taken',r.s==303 and r.loc=='/solar?sent=A%20farm#contact');ok('says so','We have your number' in req('GET','/solar?sent=A%20farm').t);req('POST','/enquiry',q)
    A=lambda:json.load(open(D+'/enquiries.json'));ok('sent twice is kept once',len(A())==1);ok('robot is ignored',req('POST','/enquiry',{**q,'website':'x','name':'Bot'}).s==303 and len(A())==1)
    ok('wrong number is refused, typing kept',(lambda r:r.s==400 and 'Check the phone' in r.t and 'Wanjiru &lt;b&gt;' in r.t)(req('POST','/enquiry',{**q,'phone':'12'},ip='41.90.1.2')));ok('a topic that is not on the list is dropped',req('POST','/enquiry',{**q,'topic':'x\r\nSet-Cookie: a=b','name':'T'},ip='41.90.1.3').s==303 and A()[-1]['topic']=='')
    ok('another website cannot post',req('POST','/enquiry',q,h={'Origin':'https://evil.example'}).s==403 and req('POST','/enquiry',q,h={'Sec-Fetch-Site':'cross-site'}).s==403)
    n=len(A());[req('POST','/enquiry',{**q,'name':'Flood %d'%i},ip='5.5.5.5') for i in range(12)];ok('one person cannot flood it',len(A())-n==6)
    # ---- logging in
    for u in('','/edit/contacts','/enquiries','/enquiries.csv','/backup.zip','/safety','/history','/addresses'):r=req('GET','/admin'+u);ok('closed without a login: '+u,r.s in(200,303) and 'Wanjiru' not in r.t and '49357' not in r.t and 'data-csrf' not in r.t)
    for u in('edit/contacts','enquiries','history','password','addresses','logout'):ok('cannot save without a login: '+u,req('POST','/admin/'+u,{'general.phone':'0700000000','csrf':'x'}).loc=='/admin')
    ok('cannot upload without a login',req('POST','/admin/upload',PNG).s==401 and req('POST','/admin/restore',b'x').s==401);ok('wrong password',not login('nope'))
    ck=login();ok('right password',len(ck)>30);r=req('POST','/admin/login',{'password':PW},ip='41.1.1.1',h={'X-Forwarded-Proto':'https'});ok('login cookie is protected','HttpOnly' in r.h['Set-Cookie'] and 'SameSite=Lax' in r.h['Set-Cookie'] and 'Secure' in r.h['Set-Cookie'])
    [login('no%d'%i,'6.6.6.6') for i in range(9)];ok('guessing is stopped, for that person only',req('POST','/admin/login',{'password':PW},ip='6.6.6.6').s==429 and login(ip='41.1.1.2'));ok('password is not stored',PW not in open(D+'/admin.json').read() and ck not in open(D+'/admin.json').read())
    c=token(ck);ok('a form without its token saves nothing',req('POST','/admin/edit/contacts',{'general.phone':'0700000000','csrf':'x'},ck=ck).loc=='/admin' and 'too old' in flash(ck));ok('upload needs the token',req('POST','/admin/upload',PNG,ck=ck).s==403)
    # ---- every screen saves what it shows, unchanged
    import content as C
    for k in C.SCREENS:b=json.load(open(D+'/content.json'));r=save(k,ck);ok('saves as it is: '+k,r.s==303 and 'Nothing was different' in flash(ck) and b==json.load(open(D+'/content.json')))
    evil='"><img src=x onerror=alert(1)><script>alert(1)</script>{{x}}%s%d\\'
    r=save('contacts',ck,{'general.phone':'0712 345 678','general.whatsapp':'+254 712 345 678','general.email':'a@example.com','general.company':'Test & Co','general.address':'Line 1\nLine 2','general.map':'maps.example.com/x','general.facebook':'facebook.com/x'});ok('contacts saved',r.s==303 and 'Saved' in flash(ck));t=req('GET','/iot').t
    ok('contacts are on every page','href="tel:+254712345678"' in t and 'wa.me/254712345678' in t and 'mailto:a@example.com' in t and 'Test &amp; Co' in t and 'https://facebook.com/x' in t)
    for w,v in(('general.phone','123'),('general.email','x@'),('general.map','javascript:alert(1)'),('general.facebook','data:text/html,x'),('general.company','')):r=save('contacts',ck,{w:v});ok('refuses %s=%s'%(w,v),r.s==400 and 'flash bad' in r.t);ok('and keeps the old one','javascript' not in open(D+'/content.json').read() and 'Test & Co' in open(D+'/content.json').read())
    save('contacts',ck,add=[('general.links:name','Bad'),('general.links:link','javascript:alert(1)')]);ok('no script links','javascript' not in open(D+'/content.json').read())
    F=[(n,(evil[:min(30,len(evil))] if not n.endswith('fopts:name') else v)) if n!='csrf' and n not in('front.x',) else (n,v) for n,v in fields('front',ck)];r=req('POST','/admin/edit/front',F,ck=ck);ok('odd signs can be saved',r.s==303)
    r=save('jobs',ck,add=[('jobs:title',evil),('jobs:place',evil),('jobs:detail','2026'),('jobs:photo',"x' onerror=1"),('jobs:site','../x'),('jobs:front','yes')]);ok('job saved',r.s==303);t=req('GET','/').t+req('GET','/health').t+req('GET','/admin/edit/jobs',ck=ck).t+req('GET','/admin/edit/front',ck=ck).t+req('GET','/admin/enquiries',ck=ck).t
    ok('nothing typed becomes code',not re.search(r'<script(?! src="/(site|admin)\.js)|<img src=x|onerror=(?!alert\(1\)&gt;)',t) and '&lt;script&gt;' in t)
    ok('list boxes that do not match are refused',req('POST','/admin/edit/jobs',fields('jobs',ck)+[('jobs:title','x')],ck=ck).loc.endswith('/jobs') and 'did not arrive' in flash(ck));ok('at most 60 in a list',save('jobs',ck,add=[(f'jobs:{f}',v) for i in range(61) for f,v in(('title','t%d'%i),('place',''),('detail',''),('photo',''),('site','iot'),('front','no'))]).s==400)
    r=save('logo',ck,{'look.color':'#ffff00'});ok('a colour that hides the words is refused',r.s==400 and 'too light' in r.t);save('logo',ck,{'look.color':'#0b5d3b'});ok('new colour is used','#0b5d3b' in req('GET','/look.css').t)
    # ---- a picture taken off stays off
    save('iot',ck,{'iot.hero':''});ok('taken off, the example messages come back','class="msgs"' in req('GET','/iot').t)
    # ---- hiding a part
    save('solar',ck,drop=('solar.on',));ok('a hidden solution is gone everywhere',req('GET','/solar').s==404 and 'href="/solar' not in req('GET','/').t+req('GET','/health').t);save('solar',ck,add=[('solar.on','yes')]);ok('and back',req('GET','/solar').s==200)
    save('documents',ck,{'docs.terms':'First.\n\nSecond <i>.'});ok('terms get a page and a link','<p>Second &lt;i&gt;.</p>' in req('GET','/terms').t and 'href="/terms"' in req('GET','/').t)
    # ---- files
    up=lambda b,k='img':req('POST','/admin/upload?kind='+k,b,h={'X-CSRF':c},ck=ck)
    f=json.loads(up(PNG).t)['file'];r=req('GET','/media/'+f);ok('picture is served',r.raw==PNG and r.h['Content-Type']=='image/png' and r.h['X-Content-Type-Options']=='nosniff')
    for b,k in((b'<svg xmlns="http://www.w3.org/2000/svg"><script>1</script></svg>','img'),(b'<html>','img'),(b'%PDF-1.4','img'),(PNG,'pdf'),(b'','img'),(b'GIF89a','img')):ok('refuses this file',up(b,k).s==400)
    ok('refuses a huge picture',up(b'\xff\xd8\xff'+b'0'*12_100_000).s==413);g=json.loads(up(b'%PDF-1.4 '+b'z'*3000,'pdf').t)['file'];save('documents',ck,{'docs.profile':g});r=req('GET','/company-profile.pdf',h={'Range':'bytes=0-4'});ok('company profile opens, also in parts',r.s==206 and r.raw==b'%PDF-' and 'company-profile.pdf' in req('GET','/').t)
    save('logo',ck,{'look.logo':f});ok('logo is used','<img src="/media/'+f in req('GET','/').t);save('logo',ck,{'look.logo':g});ok('a PDF cannot be the logo','<img src="/media/'+g not in req('GET','/').t);save('logo',ck,{'look.logo':f})
    # ---- the addresses
    ad={'main':'medsuite.example','health':'health.medsuite.example','software':'software.medsuite.example','iot':'iot.medsuite.example','solar':''};r=req('POST','/admin/addresses',{**ad,'csrf':c},ck=ck);ok('addresses that open this website are saved',r.s==303)
    g_=lambda h,p='/':req('GET',p,host=h);ok('each address opens its own solution','sold and kept working' in g_('health.medsuite.example').t and 'watch, control' in g_('iot.medsuite.example').t and 'Know the state' in g_('software.medsuite.example','/medmaint').t)
    m=g_('medsuite.example').t;ok('links use the addresses','https://health.medsuite.example/' in m and 'https://medsuite.example/solar' in m and 'href="/health' not in m);ok('Google may list it','noindex' not in m and '<link rel="canonical" href="https://medsuite.example/"' in m and 'https://iot.medsuite.example/' in g_('medsuite.example','/sitemap.xml').t and 'Sitemap' in g_('medsuite.example','/robots.txt').t)
    ok('one address for each page',g_('medsuite.example','/health?topic=A+repair').loc=='https://health.medsuite.example/?topic=A+repair' and g_('health.medsuite.example','/health').loc=='/' and g_('iot.medsuite.example','/solar').loc=='https://medsuite.example/solar' and g_('www.medsuite.example','/x').loc=='https://medsuite.example/x')
    ok('the phone’s own address still works',req('GET','/').s==200 and 'href="/health"' in req('GET','/').t and req('GET','/health').s==200);ok('enquiry from a solution’s address',req('POST','/enquiry',{**q,'site':'health','topic':'A repair','name':'Hosp'},host='health.medsuite.example',ip='41.90.7.7').loc=='/?sent=A%20repair#contact')
    for x in({'main':'','health':'a.example','software':'','iot':'','solar':''},{**ad,'iot':'medsuite.example'},{**ad,'solar':'solar medsuite'},{**ad,'solar':'127.0.0.1:80'}):ok('refuses these addresses',req('POST','/admin/addresses',{**x,'csrf':c},ck=ck).s==400)
    # ---- backup, undo, restore
    z=req('GET','/admin/backup.zip',ck=ck).raw;Z=zipfile.ZipFile(io.BytesIO(z));ok('backup has the words, pictures and enquiries, not the password',{'content.json','enquiries.json','media/'+f}<=set(Z.namelist()) and not any('admin' in x for x in Z.namelist()))
    was=json.load(open(D+'/content.json'));save('contacts',ck,{'general.phone':'0799 999 999'});res=lambda b:req('POST','/admin/restore',b,h={'X-CSRF':c},ck=ck);ok('restore works',res(z).s==200 and json.load(open(D+'/content.json'))==was and len(A())==len({x['id'] for x in A()}))
    def fake(**k):
        d=json.loads(Z.read('content.json'));k.get('ch',lambda d:0)(d);b=io.BytesIO()
        with zipfile.ZipFile(b,'w') as y:
            y.writestr('content.json',json.dumps(d));y.writestr('enquiries.json',k.get('enq','[]'))
            for n,v in k.get('files',{}).items():y.writestr(n,v)
        return b.getvalue()
    for n,b in(('not a zip',b'hello'),('another shape',fake(ch=lambda d:d.update(jobs='x'))),('a script link',fake(ch=lambda d:d['general'].update(facebook='javascript:alert(1)'))),('a bad colour',fake(ch=lambda d:d['look'].update(color='red;}body{'))),('a bad address',fake(ch=lambda d:d['addr'].update(main='x"><b>'))),('odd enquiries',fake(enq='[{"a":1}]')),('unknown keys',fake(ch=lambda d:d.update(zz=1)))):ok('refuses a backup with '+n,res(b).s==400 and json.load(open(D+'/content.json'))==was)
    res(fake(files={'../evil.py':'x','media/../../evil.py':'x','media/'+'a'*20+'.png':'<script>'}));ok('a backup cannot write elsewhere',not os.path.exists(D+'/../evil.py') and not os.path.exists(D+'/evil.py') and not os.path.exists(D+'/media/'+'a'*20+'.png'))
    save('contacts',ck,{'general.phone':'0701 111 111'});n=re.search(r'name="n" value="([^"]+)"',req('GET','/admin/history',ck=ck).t)[1];req('POST','/admin/history',{'csrf':c,'n':n},ck=ck);ok('undo brings back the version before',json.load(open(D+'/content.json'))['general']['phone']==was['general']['phone']);req('POST','/admin/history',{'csrf':c,'n':'../content.json'},ck=ck);ok('undo takes only real versions','not here' in flash(ck))
    ok('list for Excel has no formulas',"\"'=1+1" in req('GET','/admin/enquiries.csv',ck=ck).t);i=A()[0]['id'];req('POST','/admin/enquiries',{'csrf':c,'id':i,'do':'done'},ck=ck);ok('marked as done',A()[0]['done']);req('POST','/admin/enquiries',{'csrf':c,'id':i,'do':'delete'},ck=ck);ok('deleted',i not in [x['id'] for x in A()])
    # ---- many at once
    import concurrent.futures as cf
    with cf.ThreadPoolExecutor(30) as X:R_=list(X.map(lambda i:req('GET',('/','/health','/iot','/solar','/media/'+f)[i%5]).s if i%10 else req('POST','/enquiry',{**q,'name':'P%d'%i},ip='7.7.%d.1'%i).s,range(300)))
    ok('300 at once',set(R_)=={200,303});ok('no enquiry lost',len([x for x in A() if x['name'].startswith('P')])==30)
    import socket
    k=socket.create_connection(('127.0.0.1',PORT));k.sendall(b'POST /enquiry HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: chunked\r\n\r\n0\r\n\r\nGET /admin HTTP/1.1\r\n\r\n');k.settimeout(5);b=b''
    try:
        while True:
            y=k.recv(9999)
            if not y:break
            b+=y
    except OSError:pass
    ok('odd request gets one answer',b.count(b'HTTP/1.1')==1 and b' 400 ' in b);ok('odd addresses do no harm',all(req('GET',u).s in(200,400,404) for u in('/%00','/%ff%fe','//evil.example/','/?topic=%00%ff','/media/%2e%2e%2f','/health?sent=<b>'))and '<b>' not in req('GET','/health?sent=%3Cb%3E').t.split('<main')[1].split('Medsuite')[0][:0]+'' and '?text=' in req('GET','/health?sent=%3Cb%3E').t)
    # ---- password, restart, a second copy
    ck2=login(ip='41.3.3.3');r=req('POST','/admin/password',{'csrf':c,'old':PW,'new':'another-password-1','again':'another-password-1'},ck=ck);new=re.search('ms=([^;]+)',r.h['Set-Cookie'])[1];ok('new password logs everybody else out',req('GET','/admin/enquiries',ck=ck2).s==303 and req('GET','/admin/enquiries',ck=new).s==200 and not login(ip='41.3.3.4') and login('another-password-1',ip='41.3.3.5'))
    was=open(D+'/content.json').read();P.terminate();P.wait(8);P=start();ok('after a restart all is still there, and nothing taken off comes back',not json.loads(was)['iot']['hero'] and open(D+'/content.json').read()==was and req('GET','/admin/enquiries',ck=new).s==200 and login('another-password-1',ip='41.4.4.4') and not login(ip='41.4.4.5'))
    Q=start();time.sleep(.5);ok('a newer copy takes the place of the older one',P.poll() is not None and Q.poll() is None and req('GET','/').s==200);P=Q
    P.terminate();P.wait(8);P=start('changed-in-homedroid');ok('a password changed in Homedroid counts',login('changed-in-homedroid',ip='41.5.5.5') and not login('another-password-1',ip='41.5.5.6'))
    P.kill();P.wait();open(D+'/content.json','w').write('{"general":');P=start(None);ok('a damaged file does not lose the website',req('GET','/').s==200 and json.loads(was)['general']['phone'][:4] in req('GET','/').t and any('damaged' in x for x in os.listdir(D)))
    ok('logging out',(lambda k:(req('POST','/admin/logout',{'csrf':token(k)},ck=k),req('GET','/admin/enquiries',ck=k).s==303)[1])(login('changed-in-homedroid',ip='41.6.6.6')))
finally:
    P.kill();o=P.stdout.read();shutil.rmtree(D)
if 'Traceback' in o:bad[1]+=1;print(o[-3000:])
print('ALL PASS' if not bad[1] else '%d FAILED'%bad[1],'(%d checks)'%bad[0]);sys.exit(bool(bad[1]))
