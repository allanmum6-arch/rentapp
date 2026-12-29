"""Every screen and every box, small phone to big laptop, light and dark, with long names and with names that are really code. Run: python3 test_screens.py [folder] [part/parts]"""
import test_bomaly as T,sys,os,re,datetime
from playwright.sync_api import sync_playwright
O=sys.argv[1] if len(sys.argv)>1 else '/tmp/scr';os.makedirs(O,exist_ok=True);part=sys.argv[2] if len(sys.argv)>2 else '1/1';a_,b_=map(int,part.split('/'))
check=T.check;S=T.Srv(9500+a_,{'BOMALY_MPESA_BASE':'http://127.0.0.1:9'});W=T.seed(S);SUN,ZUR=W.B['Sunrise'],W.B['Zuri Flats'];U='http://127.0.0.1:%d'%S.port
X='<img src=x onerror="alert(1)">\'"&lt;';LONG='Wanjiku Nyokabi Muthoni wa Kariuki-Oduor Achieng'
W.a.post('/building/'+SUN,name='Royal Residency Golden Estate Apartments Block Two',owner=W.grace,payto='holder',pct='8',base='rent');W.a.post('/team/'+W.grace,name=LONG,phone='0711000010',b=[SUN,W.B['Baraka']],r=['money','names','repairs','approve'])
A=lambda p,o:W.a.api(SUN,'db/'+p,o);st=S.db(SUN)['settings'];A('meta/settings',{**st,'taxRate':7.5,'penaltyAmt':500,'penaltyGrace':3,'streakReward':500,'streakMonths':3,'cameras':[{'id':'c1','name':'Gate '+X,'url':'https://example.com/1','tenants':True}],'welcome':{'rules':X}})
A('units/x1',{'label':'Shop 12B','rent':125000,'wStart':0,'eStart':0});A('tenants/x1',{'name':LONG,'phone':'0702000077','unitId':'x1','rent':125000,'deposit':0,'moveIn':'2026-10-01','opening':1250000})
A('units/x2',{'label':'C1','rent':5000,'wStart':0,'eStart':0});A('tenants/x2',{'name':X,'phone':'0702000078','unitId':'x2','rent':5000,'deposit':5000,'moveIn':'2026-12-01'})
A('payments/y1',{'tenantId':'x2','amount':2500,'date':'2026-12-05','method':'M-Pesa','ref':'TLA1B2C3D4','rno':11,'note':X});A('payments/y2',{'tenantId':'x1','amount':1000000,'date':'2026-12-06','method':'Bank','rno':12})
A('charges/z1',{'tenantId':'x2','desc':X,'amount':300,'date':'2026-12-04'});A('expenses/e1',{'cat':'Repairs & maintenance','amount':18500,'date':'2026-12-03','note':X,'unitId':'x2'})
A('requests/r1',{'tenantId':'x2','unitId':'x2','kind':'repair','cat':'Toilet / drainage','text':X+' '+'Water is coming through the ceiling '*6,'status':'open','created':'2026-12-09T08:00:00Z','date':'2026-12-09','updates':[]});A('requests/r2',{'tenantId':'x1','kind':'moretime','amount':50000,'payBy':'2026-12-20','month':'2026-12','text':'Salary is late','status':'sent','created':'2026-12-09T09:00:00Z','date':'2026-12-09'})
A('requests/r3',{'tenantId':'tu1','kind':'question','about':'Bill','text':'Why is water high?','status':'sent','created':'2026-12-09T09:30:00Z','date':'2026-12-09'});A('requests/r4',{'tenantId':'tu2','kind':'notice','moveDate':'2027-01-10','reason':'New job','status':'sent','created':'2026-12-08T09:30:00Z','date':'2026-12-08'})
W.a.post('/ask/new',b=SUN,what='Replace the borehole pump and the control panel '+X,amount='185000');W.m.post('/report',w=SUN+':u1',cat='Other',text=X,cost='1500');W.a.post('/paste',text='TLZ0000001 Confirmed. You have received Ksh5,000.00 from %s 0799000111 on 9/12/26 at 9:14 AM'%LONG.upper())
xc=T.C(S);W.x2=T.C(S);W.x2.login('0702000078',W.pin(W.a,SUN,'x2'));W.x2.t('/t/link',{'do':'make','name':X,'show':1})
JS=r"""()=>{const o=[],vis=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>1&&r.height>1&&s.visibility!=='hidden'&&s.opacity!=='0'},root=document.querySelector('.sheet')||document.body;
if(document.documentElement.scrollWidth>innerWidth+1)o.push('page wider than the screen by '+(document.documentElement.scrollWidth-innerWidth));
const rgb=c=>{const m=c.match(/[\d.]+/g)||[0,0,0,0];return [+m[0],+m[1],+m[2],m[3]===undefined?1:+m[3]]},lum=c=>{const f=c.slice(0,3).map(v=>{v/=255;return v<=.03928?v/12.92:Math.pow((v+.055)/1.055,2.4)});return .2126*f[0]+.7152*f[1]+.0722*f[2]};
const bg=e=>{for(;e;e=e.parentElement){const s=getComputedStyle(e);if(s.backgroundImage!=='none'&&s.backgroundImage.includes('url'))return null;const c=rgb(s.backgroundColor);if(c[3]>.95)return c}return [255,255,255,1]};
for(const e of root.querySelectorAll('*')){if(!vis(e)||e.closest('svg,canvas,[aria-hidden=true],.sc table,.seg,option'))continue;const r=e.getBoundingClientRect(),s=getComputedStyle(e);
 if((e.matches('button,.btn,summary,h1,h2,h3,b,.stt,.st'))&&e.scrollWidth>e.clientWidth+2&&e.clientWidth>0&&s.overflow!=='visible'&&s.textOverflow!=='ellipsis')o.push('cut off: '+e.textContent.trim().slice(0,40));
 if(r.right>innerWidth+1&&!e.closest('.sc,.chips,.tbl,.scroll'))o.push('off the right: '+e.tagName+' '+e.textContent.trim().slice(0,40));
 if(e.matches('button,.btn,nav a,summary,input:not([type=checkbox]):not([type=radio]):not([type=hidden]),select')&&r.height<30)o.push('small to tap ('+Math.round(r.height)+'): '+(e.textContent.trim()||e.id||e.name).slice(0,40));
 if([...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim())&&!e.disabled&&!e.closest('[disabled]')){const b=bg(e),c=rgb(s.color);if(b&&c[3]>.9){let op=1;for(let q=e;q;q=q.parentElement)op*=+getComputedStyle(q).opacity;if(op<.9)continue;const A=lum(b),B=lum(c),k=(Math.max(A,B)+.05)/(Math.min(A,B)+.05),big=parseFloat(s.fontSize)>=24||parseFloat(s.fontSize)>=18.6&&+s.fontWeight>=600;if(k<(big?3:4.5))o.push('hard to read '+k.toFixed(1)+': '+e.textContent.trim().slice(0,40)+' '+s.color)}}}
for(const e of root.querySelectorAll('button,.btn,.iconbtn,a[href],summary'))if(vis(e)&&!e.textContent.trim()&&!e.getAttribute('aria-label')&&!e.querySelector('img'))o.push('empty button: '+e.outerHTML.slice(0,70));
for(const e of root.querySelectorAll('input:not([type=hidden]),select,textarea'))if(vis(e)&&!(e.labels&&e.labels.length)&&!e.getAttribute('aria-label')&&!e.placeholder)o.push('no label: '+(e.id||e.name||e.outerHTML.slice(0,60)));
return [...new Set(o)].slice(0,8)}"""
PG={'admin':(W.admin,['/','/client/new','/client/'+W.prime,'/payments','/price','/log','/more']),'agent':(W.a,['/','/money','/paste','/repairs','/people','/team','/more','/money?b='+SUN,'/paste?b='+SUN,'/repairs?b='+SUN,'/team?b='+SUN,'/more?b='+SUN,'/statement?owner='+W.grace,'/statement?owner=%s&b=%s'%(W.grace,SUN),'/building/new','/team/new','/ask/new','/team/'+W.grace,'/building/'+SUN,'/log','/password','/b/%s/admin/pins'%SUN,'/b/%s/admin/log'%SUN]),
 'landlord':(W.z,['/money','/team','/more','/building/'+ZUR]),'owner':(W.g,['/','/paste','/statement','/more']),'caretaker':(W.m,['/','/houses','/repairs','/report','/more']),'tenant':(W.x2,['/','/pay','/bills','/requests','/me','/req/repair','/statement','/welcome']),'nobody':(xc,['/','/login','/nothing'])}
V=['home','month','expenses','requests','people','units','more']
BOX={'tenant':"App.tenant('x2')",'tenant-long':"App.tenant('x1')",'pay':"App.payForm(null,'x2')",'receipt':"App.payment('y1')",'bill':"App.bill('x1')",'bills':"App.billsAll()",'meters':"App.readings()",'expense':"App.expForm()",'house':"App.house('x2')",'house-edit':"App.unitForm('x2')",'houses-many':"App.bulkUnits()",'new-tenant':"App.tenantForm()",'edit-tenant':"App.tenantForm('x1')",'move-out':"App.moveOut('x2')",'late':"App.lateFees()",'remind':"App.remindAll()",'notices':"App.notices()",'notice':"App.noticeForm()",'cameras':"App.cameras()",'apps':"App.appsEdit()",'welcome':"App.welcomeEdit()",'agreement':"App.agrEdit()",'agree-one':"App.agreement('x2')",'damage':"App.damageForm()",'charge':"App.chargeForm()",'clear':"App.clearForm('x2')",'exp-sms':"App.expSms()",'rent-change':"App.rentChange()",'inspect':"App.inspect('x2','in')",'who-pays':"App.whoPays('r1')",'more-time':"App.mtAnswer('r2','approved')",'answer':"App.qAnswer('r3')",'notice-date':"App.ntAccept('r4')",'restore':"App.restore()"}
SZ=[(320,640,0),(360,740,0),(412,915,1),(768,1024,0),(1024,700,0),(1440,900,0)];SZ=[z for i,z in enumerate(SZ) if i%b_==a_-1];ran=[];errs=[];tot={}
def note(n,L):
    for x in L:tot.setdefault(re.sub(r'\d+(\.\d+)?','#',x),[]).append(n)
with sync_playwright() as pw:
    br=pw.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
    def ctx(c,w,h,dark):
        x=br.new_context(viewport={'width':w,'height':h},timezone_id='Africa/Nairobi',color_scheme='dark' if dark else 'light',has_touch=w<800);x.route('**/*',lambda r:r.continue_() if '127.0.0.1' in r.request.url else r.abort())
        x.add_cookies([{'name':k,'value':v,'url':U} for k,v in c.ck.items()]);g=x.new_page();g.on('pageerror',lambda e:errs.append(str(e)[:200]));g.on('dialog',lambda d:(ran.append(d.message),d.accept()));g.clock.install(time=datetime.datetime.fromisoformat('2026-12-10T10:00:00+03:00'));return g
    for w,h,dk in SZ:
        for who,(c,L) in PG.items():
            g=ctx(c,w,h,dk)
            for p in L:
                g.goto(U+p);g.wait_for_timeout(40);n='%s%s-%d'%(who,re.sub(r'[^\w]+','_',re.sub(r'[0-9a-f]{12}','',p)),w);note(n,g.evaluate(JS));g.screenshot(path='%s/%s.png'%(O,n),full_page=True)
            g.context.close()
        g=ctx(W.a,w,h,dk);g.goto(U+'/b/'+SUN+'/admin');g.wait_for_selector('#nav');g.clock.run_for(2500);g.wait_for_timeout(500)
        for v in V:
            g.evaluate("v=>{location.hash=v}",v);g.clock.run_for(400);g.wait_for_timeout(80)
            if v=='more':g.evaluate("document.querySelectorAll('details.set').forEach(d=>d.open=true)")
            if v=='requests':
                for f in('msg','fixed','open'):g.evaluate("f=>App.reqFilter(f)",f);note('app-requests-%s-%d'%(f,w),g.evaluate(JS));g.screenshot(path='%s/app-req-%s-%d.png'%(O,f,w),full_page=True)
            note('app-%s-%d'%(v,w),g.evaluate(JS));g.screenshot(path='%s/app-%s-%d.png'%(O,v,w),full_page=True)
        for n,j in BOX.items():
            g.evaluate(j);g.clock.run_for(200);g.wait_for_timeout(60);note('box-%s-%d'%(n,w),g.evaluate(JS)+([] if g.locator('.sheet').count() else ['box did not open']));g.screenshot(path='%s/box-%s-%d.png'%(O,n,w));g.evaluate('App.close()')
        g.context.close()
    br.close()
check('names that are code never ran',not ran,ran[:3]);check('no script errors',not errs,errs[:4])
pass
for k,v in sorted(tot.items(),key=lambda x:-len(x[1])):print('LOOK',k,'|',len(v),v[:4])
bad=re.findall(r'Error on.*',S.text());check('no page failed',not bad,bad);S.stop();print('ALL PASS' if T.ok else T.FAILS)
