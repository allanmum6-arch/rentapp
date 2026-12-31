"""The website: its own address, the form, robots, and what the admin sees. Run: python3 test_site.py [folder]"""
import test_bomaly as T,re,sys,os,urllib.parse as UP
from playwright.sync_api import sync_playwright
O=sys.argv[1] if len(sys.argv)>1 else '/tmp/sitet';os.makedirs(O,exist_ok=True);check=T.check;C=T.C;S=T.Srv(9484);W=T.seed(S);U='http://127.0.0.1:9484';er=[];ran=[]
F={'Content-Type':'application/x-www-form-urlencoded'};H=lambda h,**k:{'Host':h,**k};ask=lambda o,p='/about',**h:C(S).raw(p,UP.urlencode(o),h={**F,**h})
st,h,b=C(S).raw('/about');check('anybody can open it',st==200 and 'fills itself' in b);check('nothing of any client is on it',not re.search('Ann Sun|Prime Homes</|Sunrise|0722000001',b))
check('the first page is still the login','Log in</h1>' in C(S).raw('/')[2] and '/about' in C(S).raw('/')[2])
for f in('/archivo.woff2','/site-agent.webp','/site-tenant.webp','/site-card.png'):check(f,C(S).raw(f)[0]==200)
check('the price is the one in Settings','KES 100 each' in b and 'KES 50' in b);W.admin.post('/price',a='120',b2='60',**{'b':'60'},due='5',payto='x');b=C(S).raw('/about')[2];check('and follows it','KES 120 each' in b and 'KES 1,440' in b)
st,b=W.admin.post('/website',site='getbomaly.example.co.ke',wa='0722 000 123');b=C(S).raw('/',h=H('getbomaly.example.co.ke'))[2];check('its own address opens the website','fills itself' in b and 'wa.me/254722000123' in b);check('and the usual address the login','Log in</h1>' in C(S).raw('/')[2])
W.admin.post('/address',address='https://bomaly.example.co.ke');b=C(S).raw('/',h=H('getbomaly.example.co.ke'))[2];check('Log in goes to Bomaly itself','https://bomaly.example.co.ke/login' in b)
W.admin.post('/website',site='https://bomaly.example.co.ke',wa='');check('the login address cannot be taken over','Log in</h1>' in C(S).raw('/',h=H('bomaly.example.co.ke'))[2]);W.admin.post('/website',site='javascript:alert(1)',wa='<b>');check('odd addresses refused',S.sql("select v from settings where k='site_address'")[0]['v']=='https://getbomaly.example.co.ke')
X='<img src=x onerror=alert(1)>'
st,h,b=ask({'name':X,'phone':'0712 000 111','kind':'agent','houses':'34','place':X});q=S.sql('select * from enquiries');check('a request is saved',st==303 and len(q)==1 and q[0]['phone']=='0712000111' and q[0]['houses']==34,(st,q))
ask({'name':'Again','phone':'0712000111','houses':'5'});check('asking twice keeps one',len(S.sql('select * from enquiries'))==1);st,h,b=ask({'name':'Bot','phone':'0712000112','website':'http://x'});check('a robot is not saved',st==303 and len(S.sql('select * from enquiries'))==1)
st,h,b=ask({'name':'Jane "J"','phone':'12'});check('a wrong number is told, and nothing typed is lost',st==400 and 'Check the phone number' in b and 'Jane &quot;J&quot;' in b);r=[ask({'name':'A','phone':'07120001%02d'%i})[0] for i in range(9)];check('too many from one place are stopped',429 in r,r)
check('another website cannot send it',C(S).raw('/about',UP.urlencode({'name':'A','phone':'0712000133'}),h={**F,'Origin':'https://evil.example','Sec-Fetch-Site':'cross-site'})[0]==403)
for n,c in(('agent',W.a),('landlord',W.z),('tenant',W.ann),('nobody',C(S))):
    c.raw('/enquiry/remove',UP.urlencode({'id':q[0]['id']}),h=F);c.raw('/website',UP.urlencode({'site':'https://evil.example','wa':'0799999999'}),h=F);check(n+' cannot see or change it','Asked for an account' not in c.raw('/')[2] and S.sql("select v from settings where k='site_wa'")[0]['v']=='0722 000 123')
ask({'name':'x','phone':'1'});run_=S.sql('select id,name,phone from enquiries')
with sync_playwright() as pw:
    br=pw.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
    for w,h in((390,844),(1366,768)):
        g=br.new_page(viewport={'width':w,'height':h});g.on('pageerror',lambda e:er.append(str(e)));g.on('dialog',lambda d:(ran.append(d.message),d.accept()));g.goto(U+'/about')
        g.click('[data-h=A4] button');check('%d: paying a house updates the book and the receipt'%w,'33,000' in g.inner_text('#got') and 'house A4' in g.inner_text('.slip') and 'No. 148' in g.inner_text('.slip'),g.inner_text('.slip'));g.click('[data-h=A5] button');check('  and says when all have paid',g.inner_text('#left')=='Everybody has paid');g.wait_for_timeout(600);g.screenshot(path=O+'/hero-%d.png'%w)
        for i in('owner','caretaker','tenant'):g.click('label[for=w-%s]'%i);check('  '+i+' shows its own phone',g.is_visible('#i-'+i) and not g.is_visible('#i-agent'))
        g.fill('#hn','45');check('  45 houses cost 2,400 + 1,500','KES 3,900'==g.inner_text('#cost'),g.inner_text('#cost'));check('  nothing off the side',g.evaluate('document.documentElement.scrollWidth-innerWidth')<=0);g.close()
        x=br.new_context(viewport={'width':w,'height':h});x.add_cookies([{'name':k,'value':v,'url':U} for k,v in W.admin.ck.items()]);g=x.new_page();g.on('dialog',lambda d:(ran.append(d.message),d.accept()));g.goto(U+'/');check('  the admin sees who asked','Asked for an account' in g.inner_text('main') and 'Again' in g.inner_text('main'),g.inner_text('main')[:300]);check('  and it fits',g.evaluate('document.documentElement.scrollWidth-innerWidth')<=0);g.screenshot(path=O+'/admin-%d.png'%w,full_page=True)
        g.goto(U+'/more');g.screenshot(path=O+'/settings-%d.png'%w,full_page=True)
    g.goto(U+'/');g.click('text=Add as client >> nth=0');check('Add as client fills in the form',g.input_value('#phone').startswith('07') and g.input_value('#person')!='',g.url);ph=g.input_value('#phone');g.click('text=Create the account');g.wait_for_selector('.secret');check('and the request is gone once they are a client',ph not in [e['phone'] for e in S.sql('select phone from enquiries')])
    br.close()
check('no script errors',not er,er);check('names that are code never ran',not [r for r in ran if r=='1'],ran);bad=re.findall(r'Error on.*',S.text());check('no page failed',not bad,bad);S.stop();print('ALL PASS' if T.ok else T.FAILS)
