"""Clearing an old balance, and the menus on the server-made pages. Run: python3 test_clear.py [folder for pictures]"""
import test_bomaly as T,sys,os,re,datetime
from playwright.sync_api import sync_playwright
O=sys.argv[1] if len(sys.argv)>1 else '/tmp/clr';os.makedirs(O,exist_ok=True);check=T.check
S=T.Srv(9484,now='2026-12-28T10:00:00');W=T.seed(S);S.now('2026-12-28T10:00:00');SUN=W.B['Sunrise'];U='http://127.0.0.1:9484';er=[]
W.a.api(SUN,'db/tenants/tu1',{**S.db(SUN)['tenants']['tu1'],'moveIn':'2026-10-01'});W.a.api(SUN,'db/payments/p1',{'tenantId':'tu1','amount':9000,'date':'2026-11-05','method':'M-Pesa','rno':0});W.a.api(SUN,'db/payments/p2',{'tenantId':'tu2','amount':9500,'date':'2026-12-05','method':'Cash','rno':0})
W.a.api(SUN,'db/tenants/old',{'name':'Old Tenant','phone':'0701000077','unitId':'u3','rent':5000,'moveIn':'2026-09-01','moveOut':'2026-10-31'})
money=lambda:re.findall(r'KES [\d,]+',W.a.get('/money')[1])[:2];m0=money()
with sync_playwright() as pw:
    br=pw.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
    def pg(w=390,h=844,c=W.a,now='2026-12-28T10:00:00+03:00'):
        x=br.new_context(viewport={'width':w,'height':h},timezone_id='Africa/Nairobi');x.add_cookies([{'name':a,'value':v,'url':U} for a,v in c.ck.items()]);p=x.new_page();p.on('pageerror',lambda e:er.append(str(e)));p.on('dialog',lambda d:d.accept());p.clock.install(time=datetime.datetime.fromisoformat(now));return p
    def app(p,h='people'):p.goto(U+'/b/'+SUN+'/admin#'+h);p.wait_for_selector('#nav');p.clock.run_for(2500);p.wait_for_timeout(500)
    def sheet(p,tid):p.evaluate("t=>App.tenant(t)",tid);p.clock.run_for(400);p.wait_for_timeout(200)
    def clear(p,tid,day=None,why=''):
        sheet(p,tid);p.click('button:has-text("Clear balance")')
        if day:p.fill('#cl_d',day);p.dispatch_event('#cl_d','change')
        if why:p.fill('#cl_w',why)
        t=p.inner_text('#cl_c');p.screenshot(path=O+'/clear-%s.png'%tid);p.click('#cl_ok');p.wait_for_timeout(500);p.clock.run_for(600);p.wait_for_timeout(300);return t
    p=pg();app(p);t=clear(p,'tu1',None,'New start 2027');check('owing KES 6,000: shown before clearing','KES 6,000' in t and 'Owed' in t,t);b=p.inner_text('#modalRoot');p.screenshot(path=O+'/after.png');check('balance is zero, old lines still there',re.search(r'Balance today\s*KES 0',b,re.I) and 'Balance cleared: New start 2027' in b and '9,000' in b,b[:900])
    c=[x for x in S.db(SUN)['charges'].values() if 'cleared' in x['desc']];check('kept as one line, not as money received',len(c)==1 and c[0]['amount']==-6000 and len(S.db(SUN)['payments'])==2 and money()==m0,(c,money(),m0));check('the button is gone when nothing is left',p.locator('button:has-text("Clear balance")').count()==0)
    t=clear(p,'tu2');check('paid ahead: warned first','Paid ahead' in t and 'Do it only if' in t and 'KES 3,500' in t,t);check('then zero',re.search(r'Balance today\s*KES 0',p.inner_text('#modalRoot'),re.I))
    t=clear(p,'old');check('somebody who has moved out can be cleared too','KES 10,000' in t and re.search(r'Balance today\s*KES 0',p.inner_text('#modalRoot'),re.I),t)
    p.evaluate("App.clearForm('tu1')");check('nothing to clear: the button does nothing',p.is_disabled('#cl_ok') and 'Nothing to clear' in p.inner_text('#cl_c'));p.evaluate("App.close()")
    sheet(p,'tu1');p.click('td:has-text("Balance cleared")');p.wait_for_timeout(200);p.click('button:has-text("Delete")');p.wait_for_timeout(200);p.click('#yesBtn');p.wait_for_timeout(400);p.clock.run_for(600);sheet(p,'tu1');check('and it can be undone from the statement','KES 6,000' in p.inner_text('#modalRoot'));clear(p,'tu1',None,'New start 2027')
    b=W.ann.get('/')[1];check("the tenant's own page agrees",'All paid up' in b and 'Balance cleared' in b,re.findall('KES [0-9,]+',b)[:5]);b=W.ann.get('/statement?from=2026-10&to=2026-12')[1];check('statement ends at zero','KES 0.00' in b and 'Balance cleared' in b)
    S.now('2027-01-03T09:00:00');p=pg(now='2027-01-03T09:00:00+03:00');app(p);sheet(p,'tu1');b=p.inner_text('#modalRoot');check('January starts clean: only the January rent',re.search(r'Balance today\s*KES 5,000',b,re.I),b[:500]);check("same for the tenant",'KES 5,000' in W.ann.get('/')[1] and '11,000' not in W.ann.get('/')[1])
    print('--- menus')
    for w,h in((360,740),(1366,768)):
        for path,tab in(('pins','people'),('log','settings')):
            p=pg(w,h);p.goto(U+'/b/'+SUN+'/admin/'+path);check('%s at %d: menu, name and way back'%(path,w),p.is_visible('#nav a:has-text("Home")') and p.is_visible('#bizName') and p.is_visible('.back') and p.is_visible('.sw') and p.locator('#nav a.on').inner_text().strip().lower()==tab and p.evaluate("document.documentElement.scrollWidth<=innerWidth"),(p.locator('#nav a.on').all_inner_texts(),p.evaluate("[document.documentElement.scrollWidth,innerWidth]")));p.screenshot(path=O+'/%s-%d.png'%(path,w),full_page=True)
            r=p.evaluate("(()=>{const n=document.querySelector('#bizName').getBoundingClientRect(),t=document.elementFromPoint(n.left+15,n.top+8);return n.top>=0&&t&&t.id==='bizName'})()");check('  name not covered',r);p.click('#nav a:has-text("Rent")');p.wait_for_selector('#main');p.clock.run_for(2500);p.wait_for_timeout(400);check('  the menu opens the app',p.url.endswith('/b/'+SUN+'/admin#month'),p.url)
    p=pg(360,740);p.goto(U+'/b/'+SUN+'/admin/pins');check('buttons stay on one line on a phone',p.evaluate("[...document.querySelectorAll('.pg td .btn')].every(b=>b.getBoundingClientRect().height<50&&b.scrollWidth<=b.clientWidth+1)&&document.documentElement.scrollWidth<=innerWidth"))
    p=pg();app(p,'month');p.click('text=Paste M-Pesa messages');p.wait_for_selector('#text');check('pasting inside a building uses the one that remembers who paid','/paste?b='+SUN in p.url);p.fill('#text','TLZ0000009 Confirmed. You have received Ksh1,000.00 from SOME BODY 0799000111 on 27/12/26 at 9:14 AM');p.click('button:has-text("Record the payments")');p.wait_for_load_state();check('and stays in that building','Sunrise' in p.inner_text('.top') and p.locator('a[href="/money?b='+SUN+'"]').count()>=1,p.inner_text('body')[:300])
    p=pg();app(p);p.click('text=Tenant PINs');p.wait_for_selector('.pg');old=S.b+'/data/b/%s/pins.json'%SUN;a=open(old).read();p.click('button:has-text("New") >> nth=0');p.wait_for_load_state();p.wait_for_timeout(300);check('New PIN works from there and stays on the page',open(old).read()!=a and p.is_visible('#nav'));p.click('.back');p.clock.run_for(2500);p.wait_for_timeout(300);check('Back goes to People',p.url.endswith('#people'));check('no script errors',not er,er);br.close()
bad=re.findall(r'Error on.*',S.text());check('no page failed',not bad,bad);S.stop();print('ALL PASS' if T.ok else 'FAILED: '+'; '.join(T.FAILS))
