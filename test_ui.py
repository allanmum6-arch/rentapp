"""Bomaly in a real browser: every page on phone and laptop, forms, and the full records of one building. Run: python3 test_ui.py [folder for pictures]"""
import test_bomaly as T,sys,os,datetime
from playwright.sync_api import sync_playwright
OUT=sys.argv[1] if len(sys.argv)>1 else '/tmp/bmshots';os.makedirs(OUT,exist_ok=True);check=T.check
S=T.Srv(9480,{'BOMALY_MPESA_BASE':'http://127.0.0.1:9'});W=T.seed(S);SUN,BAR,KIL,ZUR=(W.B[k] for k in('Sunrise','Baraka','Kilima','Zuri Flats'))
# fuller buildings, so pages look the way they will
P=[('Asha Noor',1),('Brian Oduor',1),('Carol Chebet',0),('David Maina',1),('Esther Wairimu',1),('Felix Barasa',0),('Gladys Moraa',1),('Hassan Ali',1),('Irene Atieno',1),('James Kariuki',0),('Kevin Mutua',1),('Lilian Akinyi',1)]
for i,(n,pd) in enumerate(P):
    W.a.api(SUN,'db/units/h%d'%i,{'label':'B%d'%(i+1),'rent':6500,'wStart':0,'eStart':0});W.a.api(SUN,'db/tenants/m%d'%i,{'name':n,'phone':'07020000%02d'%i,'unitId':'h%d'%i,'rent':6500,'moveIn':'2026-12-01'})
    if pd:W.a.api(SUN,'db/payments/q%d'%i,{'tenantId':'m%d'%i,'amount':6500,'date':'2026-12-0%d'%(i%8+1),'method':'M-Pesa','rno':0})
W.a.api(BAR,'db/payments/p1',{'tenantId':'tu1','amount':8000,'date':'2026-12-05','method':'Bank','rno':0});W.a.api(SUN,'db/expenses/x',{'cat':'Plumber','amount':1500,'date':'2026-12-07','note':'Leak in A1'})
W.m.post('/report',w=SUN+':u1',cat='Other',text='Kitchen sink is blocked',cost='1500');W.m.post('/report',w=KIL+':',cat='Other',text='Water pump stopped',cost='18000');W.a.post('/ask/new',b=SUN,what='Paint the gate',amount='4200')
W.ann.t('/t/code',{'code':'RCV1234567','amount':'5000','date':'2026-12-09'})
for a_,nm,ac in((6500,'CAROL CHEBET 0702000002',''),(6500,'JAMES KARIUKI 0702000009',''),(3000,'MARY WANJIKU KARIUKI 0799111222',''),(5000,'STEPHEN KIP 0798000111','')):W.a.post('/paste',text='TLA%07d Confirmed. You have received Ksh%s from %s on 9/12/26 at 9:14 AM New M-PESA balance is Ksh1.00'%(a_+len(nm)*7,format(a_,','),nm))
W.a.post('/building/%s/mpesa'%SUN,m_KEY='k',m_SECRET='s',m_PASSKEY='p',m_SHORTCODE='400200',m_TILL='',m_ENV='');W.g.post('/paste',text='TLB0000001 Confirmed. You have received Ksh900.00 from OUMA JO 0798000112 on 9/12/26 at 9:14 AM')
bigs=[W.admin.post('/client/new',kind=k,name=n,person=n+' Person',phone=p,fm='2026-12') for k,n,p in(('agent','Nyumba Bora Agencies Limited','0722000005'),('landlord','Mama Tabitha','0722000006'))]
errs=[];pw=sync_playwright().start();br=pw.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox']);U='http://127.0.0.1:9480'
def ctx(c=None,w=390,h=844,dark=False):
    x=br.new_context(viewport={'width':w,'height':h},timezone_id='Africa/Nairobi',color_scheme='dark' if dark else 'light')
    if c:x.add_cookies([{'name':k,'value':v,'url':U} for k,v in c.ck.items()])
    g=x.new_page();g.on('pageerror',lambda e:errs.append(str(e)));g.on('dialog',lambda d:d.accept());g.clock.install(time=datetime.datetime.fromisoformat('2026-12-10T10:00:00+03:00'));return g
PG={'admin':(W.admin,['/','/client/new','/client/'+W.prime,'/payments','/price','/log','/more']),'agent':(W.a,['/','/money','/paste','/repairs','/people','/team','/more','/money?b='+SUN,'/repairs?b='+SUN,'/team?b='+SUN,'/more?b='+SUN,'/statement?owner='+W.grace,'/building/new','/team/new','/ask/new','/team/'+W.grace,'/building/'+SUN,'/log']),'zlandlord':(W.z,['/money','/paste','/team','/more','/building/'+ZUR,'/log','/building/new']),'owner':(W.g,['/','/paste','/statement','/more']),'care':(W.m,['/','/houses','/repairs','/report','/more']),'tenant':(W.ann,['/','/pay','/requests']),'login':(None,['/'])}
WIDE="(()=>{const b=[...document.querySelectorAll('body *')].filter(e=>{const r=e.getBoundingClientRect();return r.width&&r.right>innerWidth+1&&!e.closest('.sc,.chips,.street,nav')});return [document.documentElement.scrollWidth-innerWidth,b.slice(0,3).map(e=>e.outerHTML.slice(0,90))]})()"
for who,(c,L) in PG.items():
    for w,h in((360,740),(1280,800)):
        g=ctx(c,w,h)
        for p in L:
            r=g.goto(U+p);o=g.evaluate(WIDE);n=p.strip('/').split('?')[0].split('/')[0] or 'home';n+='-b' if '?b=' in p else '';n+='1' if p.count('/')>1 and 'new' not in p else 'new' if 'new' in p else ''
            check('%s %s fits at %d'%(who,p[:12],w),r.status==200 and o[0]<=0 and not o[1] and (who=='tenant' or g.locator('h1').count()>=1),(r.status,o))
            nl=g.evaluate("[...document.querySelectorAll('input:not([type=hidden]),select,textarea')].filter(e=>!e.labels.length&&!e.getAttribute('aria-label')).map(e=>e.name)");check('  labels',not nl,nl) if nl else None
            g.screenshot(path='%s/%s-%s-%d.png'%(OUT,who,n,w),full_page=True)
        g.context.close()
# log in by hand, the way people will
g=ctx();g.goto(U+'/');g.fill('#ph','0722 000 001');g.fill('#pw','prime-pass-1');g.click('button');g.wait_for_selector('.ttl');check('agent logs in through the page','Prime' in g.inner_text('.top') and 'All buildings' in g.inner_text('.top') and 'Buildings' in g.inner_text('main'),g.inner_text('body')[:300])
g.click('main a:text-is("Sunrise")');g.wait_for_selector('#nav',timeout=9000);g.clock.run_for(2500);g.wait_for_timeout(900);b=g.inner_text('body');check('the building opens in the full app',"/b/%s/admin"%SUN in g.url and 'Ann' in b or 'Sunrise' in b,b[:400]);g.screenshot(path=OUT+'/records-home-390.png')
bad=[];g.on('response',lambda r:bad.append((r.status,r.url)) if r.status>=400 else None)
for v in('people','month','money','requests','more'):
    g.evaluate("v=>{location.hash=v}",v);g.clock.run_for(1500);g.wait_for_timeout(300);g.screenshot(path=OUT+'/records-%s-390.png'%v)
hr=g.evaluate("[...document.querySelectorAll('a[href]')].map(a=>a.getAttribute('href')).filter(h=>h.startsWith('/'))");check('links stay inside the building',not [h for h in hr if h.startswith(('/admin','/api','/_blob','/t/'))] and len(hr)>1,hr)
for p in('/admin/pins','/admin/log','/admin/statement/tu1'):
    r=g.goto(U+'/b/'+SUN+p);check('opens '+p,r.status==200,r.status)
    hr=g.evaluate("[...document.querySelectorAll('a[href],form')].map(a=>a.getAttribute('href')||a.getAttribute('action')).filter(h=>h&&h.startsWith('/'))");check('  its links too',not [h for h in hr if h.startswith(('/admin','/api','/_blob','/t/'))],hr)
g.goto(U+'/b/'+SUN+'/admin/pins');msg=g.evaluate("decodeURIComponent([...document.querySelectorAll('a')].find(a=>a.href.includes('wa.me')).href)");check('the PIN message carries the Bomaly address',U in msg and 'Wi-Fi' not in msg,msg)
ob=[f for f in g.query_selector_all('form') if 'reset' in f.get_attribute('action')];ob[0].query_selector('button').click();g.wait_for_load_state();check('New PIN works from that page','/admin/pins' in g.url,g.url)
for w,h in((360,740),(1023,760),(1024,700),(1366,768)):   # the menu is the same everywhere, and nothing covers the building's name
    for nm in('Sunrise','Royal Residency Golden Estate Apartments Block Two'):
        x=ctx(W.a,w,h);x.goto(U+'/b/'+SUN+'/admin');x.wait_for_selector('#nav');x.clock.run_for(2500);x.wait_for_timeout(300);x.evaluate("n=>{document.getElementById('bizName').textContent=n}",nm)
        for y in(0,400):
            x.evaluate('y=>scrollTo(0,y)',y);x.wait_for_timeout(80);r=x.evaluate("(()=>{const b=i=>document.querySelector(i).getBoundingClientRect(),n=b('#bizName'),v=b('#nav a'),t=document.elementFromPoint(n.left+20,n.top+8);return [n.top>=0,t&&t.id,innerWidth<1024||b('header').bottom<=v.top,n.top,b('header').bottom,v.top]})()")
            check('building name clear at %d, scrolled %d, %d letters'%(w,y,len(nm)),r[0] and r[1]=='bizName' and r[2],r)
        x.evaluate('scrollTo(0,0)');x.screenshot(path=OUT+'/records-name-%d-%d.png'%(w,len(nm)));x.context.close()
five=lambda g:[a.split('\n')[0].strip() for a in g.locator('nav >> nth=0').inner_text().replace('\n1','').split('\n') if a.strip() and not a.strip().isdigit()]
MENU=['Home','Rent','Repairs','People','Settings']
for w,h in((390,844),(1366,768)):
    g=ctx(W.a,w,h);g.goto(U+'/money');check('same five tabs outside a building, %d'%w,five(g)==MENU,five(g));y0=g.evaluate("[...document.querySelectorAll('nav.tabs a')].map(a=>Math.round(a.getBoundingClientRect().left)+','+Math.round(a.getBoundingClientRect().top))")
    g.click('.sw > summary');g.screenshot(path=OUT+'/switch-%d.png'%w);check('the list has every building',all(n in g.inner_text('.swm') for n in('All buildings','Sunrise','Baraka','Kilima','Add a building')),g.inner_text('.swm'));g.click('.swm >> text=Sunrise');g.wait_for_selector('#nav');g.clock.run_for(2500);g.wait_for_timeout(500)
    check('choosing a building keeps the tab',g.url.endswith('/b/'+SUN+'/admin#month') and g.locator('#nav a.on').inner_text().strip()=='Rent' and five(g)==MENU,(g.url,five(g)))
    y1=g.evaluate("[...document.querySelectorAll('nav#nav a')].map(a=>Math.round(a.getBoundingClientRect().left)+','+Math.round(a.getBoundingClientRect().top))");check('the menu does not move',y0==y1,(y0,y1))
    g.click('#main .seg >> text=M-Pesa');g.wait_for_selector('nav.tabs');b=g.inner_text('main');check('M-Pesa payments of this building only',SUN in g.url and 'Sunrise' in g.inner_text('.top') and 'Payments to match' in b and g.locator('nav.tabs a.on').inner_text().strip()=='Rent',b[:300]);g.screenshot(path=OUT+'/pay-b-%d.png'%w,full_page=True)
    g.click('nav.tabs >> text=Settings');g.wait_for_selector('#nav');g.clock.run_for(2500);g.wait_for_timeout(500);b=g.inner_text('#main');check('Settings: one list with Bomaly\'s own lines in it',all(x in b for x in('Water, electricity and garbage','M-Pesa prompt and automatic recording','Owner and commission','Bomaly bill','Log out')),b);g.screenshot(path=OUT+'/set-b-%d.png'%w,full_page=True)
    g.click('.sw > summary');g.click('.swm >> text=All buildings');g.wait_for_selector('nav.tabs');check('and back out, on the same tab',g.url==U+'/more',g.url)
    g.goto(U+'/b/'+SUN+'/admin');g.wait_for_selector('#nav');g.clock.run_for(2500);g.wait_for_timeout(600);b=g.inner_text('#main');check('Home of a building shows payments to match and costs to answer','to match' in b and 'Paint the gate' not in b.split('Has not paid')[0].split('To do')[0],b[:900]);g.screenshot(path=OUT+'/home-b-%d.png'%w,full_page=True)
g=ctx(W.z);g.goto(U+'/');g.wait_for_selector('#nav');g.clock.run_for(2500);g.wait_for_timeout(500);check('one building: straight to its Home, no list',ZUR in g.url and g.locator('.sw').count()==0 and 'Zuri' in g.inner_text('header'),g.url)
g.click('#nav >> text=Settings');g.clock.run_for(500);g.click('text=Bomaly bill');g.wait_for_selector('nav.tabs');check('its bill, with the way back',five(g)==MENU and 'Owing now' in g.inner_text('main') and g.is_visible('.back'));g.click('.back');g.wait_for_selector('#nav');check('back in Settings',g.url.endswith('#more'),g.url)
g.goto(U+'/people');check('old addresses land inside the building',g.url.endswith('/b/'+ZUR+'/admin#people'),g.url)
g=ctx(W.a);g.goto(U+'/people');g.fill('#find','carol');check('search finds one tenant',g.evaluate("[...document.querySelectorAll('#tt tr')].filter(r=>!r.hidden).length")==1);g.click('#tt tr:not([hidden]) a');g.wait_for_selector('#nav');g.clock.run_for(2500);g.wait_for_timeout(600);check('and opens that tenant','Carol Chebet' in g.inner_text('#modalRoot'),g.url)
# caretaker reads a meter in the browser with a photo
g=ctx(W.m);g.goto(U+'/');open('/tmp/m.png','wb').write(open(T.SRC+'/icon-192.png','rb').read());g.fill('#w','14');g.fill('#e','130');g.set_input_files('input[type=file] >> nth=0','/tmp/m.png');g.wait_for_function("document.getElementById('wp').value.length>100");g.click('text=Save, next house');g.wait_for_selector('.msg');check('caretaker saves a reading with a photo','Saved' in g.inner_text('.msg') and S.db(KIL)['readings']['u1_2026-12']['wPhoto'],g.inner_text('body')[:300])
# owner approves
g=ctx(W.g);g.goto(U+'/');g.click('button:has-text("Approve")');g.wait_for_selector('.msg');check('owner approves in the browser','sees your answer' in g.inner_text('.msg'))
# tenant sends a code
g=ctx(W.eve);g.goto(U+'/pay');g.fill('#cd_m','SKL9876543 Confirmed. Ksh7,000.00 sent to ZURI FLATS on 9/12/26 at 9:14 AM. New M-PESA balance is Ksh1.00.');g.click('button:text-is("Send")');g.wait_for_timeout(800);check('tenant sends a code in the browser',S.sql("select status from codes where code='SKL9876543'"),g.inner_text('body')[:300]);g.clock.run_for(3000);g.wait_for_timeout(600);g.screenshot(path=OUT+'/tenant-code-390.png',full_page=True)
g=ctx(W.z);g.goto(U+'/money');g.click('button:text-is("Confirm")');g.wait_for_selector('.msg');check('landlord confirms it','Added' in g.inner_text('.msg') and any(p.get('ref')=='SKL9876543' for p in S.db(ZUR)['payments'].values()))
g=ctx(W.admin,dark=True);g.goto(U+'/');g.screenshot(path=OUT+'/admin-dark-390.png',full_page=True);g=ctx(W.a,dark=True);g.goto(U+'/');g.screenshot(path=OUT+'/agent-dark-390.png',full_page=True)
check('no script errors',not errs,errs[:4]);check('nothing missing',not bad,bad[:6]);br.close();pw.stop()
import re as _r;L=_r.findall(r'Error on.*',S.text());check('no page failed',not L,L);rss=int([l for l in open('/proc/%d/status'%S.p.pid) if 'VmRSS' in l][0].split()[1])//1024;print('memory',rss,'MB');S.stop();print('ALL PASS' if T.ok else T.FAILS)
