"""One landlord from nothing to a full month, by tapping only, on a phone: new client, building, houses, tenants, PINs, meters, bills, M-Pesa prompt with its code, parent's link, repair, caretaker, expense, move-out, backup, restore, power cut, New Year. Run: python3 test_day.py [folder]"""
import test_bomaly as T,sys,os,re,json,time,threading,datetime,signal
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import unquote
from playwright.sync_api import sync_playwright
O=sys.argv[1] if len(sys.argv)>1 else '/tmp/day';os.makedirs(O,exist_ok=True);check=T.check;STK=[]
class Saf(BaseHTTPRequestHandler):
    def log_message(s,*a):pass
    def out(s,c,o):b=json.dumps(o).encode();s.send_response(c);s.send_header('Content-Length',str(len(b)));s.end_headers();s.wfile.write(b)
    def do_GET(s):s.out(200,{'access_token':'tok','expires_in':'3599'})
    def do_POST(s):
        r=json.loads(s.rfile.read(int(s.headers['Content-Length'])))
        if 'processrequest' in s.path:STK.append(r);return s.out(200,{'MerchantRequestID':'m','CheckoutRequestID':'ws_%d'%len(STK),'ResponseCode':'0','ResponseDescription':'ok','CustomerMessage':'ok'})
        s.out(500,{'errorCode':'500.001.1001','errorMessage':'The transaction is being processed'})
threading.Thread(target=ThreadingHTTPServer(('127.0.0.1',9475),Saf).serve_forever,daemon=True).start()
S=T.Srv(9496,{'BOMALY_MPESA_BASE':'http://127.0.0.1:9475'},now='2026-12-30T09:00:00');U='http://127.0.0.1:9496';er=[];NOW=['2026-12-30T09:00:00'];n=[0]
pw=sync_playwright().start();br=pw.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
def phone(who,w=390,h=844):
    x=br.new_context(viewport={'width':w,'height':h},timezone_id='Africa/Nairobi',has_touch=True,accept_downloads=True);x.route('**/*',lambda r:r.continue_() if '127.0.0.1' in r.request.url else r.fulfill(status=200,body=''));p=x.new_page();p.who=who
    p.on('pageerror',lambda e:er.append((who,str(e)[:200])));p.on('dialog',lambda d:d.accept());p.on('response',lambda r:er.append((who,r.status,r.url)) if r.status>=400 and '127.0.0.1' in r.url and '/login' not in r.url else None);p.clock.install(time=datetime.datetime.fromisoformat(NOW[0]+'+03:00'));return p
def shot(p,t):n[0]+=1;p.screenshot(path='%s/%02d-%s.png'%(O,n[0],t),full_page=True)
def tick(p,ms=2500):p.clock.run_for(ms);p.wait_for_timeout(450)
def login(p,ph,pw_):p.goto(U+'/');p.fill('#ph',ph);p.fill('#pw',pw_);p.click('button:has-text("Log in")');p.wait_for_load_state()
def tap(p,t,**k):p.click(t,timeout=8000,**k);p.wait_for_timeout(250)
txt=lambda p:p.inner_text('body');say=lambda t:print('---',t,flush=True)
try:
    say('admin adds a landlord');ad=phone('admin');login(ad,'0700000001','admin-pass-2026');tap(ad,'text=Add a client');ad.select_option('#kind','landlord');ad.fill('#name','Royal Residency');ad.fill('#person','Sam Kamau');ad.fill('#phone','0722 000 123');tap(ad,'text=Create the account');ad.wait_for_selector('.secret');pw1=ad.inner_text('.secret');shot(ad,'admin-new-client')
    m=unquote(ad.get_attribute('a[href*="wa.me"]','href'));check('the WhatsApp message has the address, number and password',U in m and '0722000123' in m and pw1 in m,m)
    say('landlord logs in and sets up');la=phone('landlord');login(la,'0722000123',pw1);la.fill('#a','Bora-Nyumba-1');la.fill('#b','Bora-Nyumba-1');tap(la,'button:has-text("Save")');la.wait_for_load_state();shot(la,'first-home');check('told to add a building','Add your first building' in txt(la),txt(la)[:300])
    tap(la,'main >> text=Add a building');la.fill('#name','Royal Residency');la.select_option('#payname','Buy Goods till');la.fill('#payno','555111');la.fill('#wr','150');la.fill('#er','28');la.fill('#gb','200');shot(la,'new-building');tap(la,'button:has-text("Add the building")');la.wait_for_load_state();check('added, and told what is next','Now put in its houses' in txt(la))
    tap(la,'nav >> text=Home');la.wait_for_selector('#nav');tick(la);check('an empty building says where to start','Start with the houses' in txt(la));tap(la,'text=Add many at once');shot(la,'many-houses')
    la.evaluate("App.close()")
    for i in range(1,4):
        tap(la,'nav >> text=People');tap(la,'.seg >> text=Houses');tap(la,'button:has-text("Add a house")');la.fill('#u_label','A%d'%i);la.fill('#u_rent','%d'%(5000+i*500));shot(la,'house') if i==1 else None;tap(la,'.sheet button:has-text("Save")');tick(la)
    check('three houses',la.locator('#main .item').count()==3,txt(la)[:400])
    for i,(nm,ph,mi) in enumerate((('Lucy Mokera','0711000001','2026-12-01'),('Brian Otieno','0711000002','2026-12-15')),1):
        tap(la,'.seg >> text=Tenants');tap(la,'button:has-text("Add a tenant")');la.fill('#t_name',nm);la.fill('#t_phone',ph);la.select_option('#t_unit',label=la.evaluate("i=>[...document.querySelector('#t_unit').options].find(o=>o.textContent.includes('A'+i)).textContent",i));la.fill('#t_in',mi) if la.locator('#t_in').count() else la.evaluate("m=>{const e=[...document.querySelectorAll('.sheet input[type=date]')][0];e.value=m}",mi)
        shot(la,'tenant-form') if i==1 else None;tap(la,'.sheet button:has-text("Save")');tick(la);la.evaluate('App.close()');tick(la,500)
    b=txt(la);check('both listed with what they owe','Lucy Mokera' in b and 'Brian Otieno' in b and '5,500' in b,b[:600]);shot(la,'people')
    say('PINs and tenants');tap(la,'text=Tenant PINs');la.wait_for_selector('.pin');shot(la,'pins');B=S.sql('select id from buildings')[0]['id'];tid={t['name']:k for k,t in S.db(B)['tenants'].items()};pins=json.load(open(S.b+'/data/b/%s/pins.json'%B));lp=pins[tid['Lucy Mokera']]
    lu=phone('Lucy');login(lu,'0711000001',lp);shot(lu,'tenant-home');check('Lucy sees her own rent','5,500' in txt(lu) and 'Brian' not in txt(lu),txt(lu)[:400])
    say('M-Pesa keys and prompt');tap(ad,'nav >> text=Settings');ad.fill('#address','https://bomaly.example.co.ke');tap(ad,'text=Save the address');ad.wait_for_load_state()
    tap(la,'nav >> text=Settings');la.wait_for_selector('details.set');tick(la);tap(la,'text=M-Pesa prompt and automatic recording');la.wait_for_selector('#mpesa');tap(la,'text=Put in the keys');la.fill('#m_SHORTCODE','600100');la.fill('#m_TILL','555111');la.fill('#m_KEY','k');la.fill('#m_SECRET','s');la.fill('#m_PASSKEY','p');tap(la,'#mpesa button:has-text("Save")');la.wait_for_load_state();shot(la,'mpesa');check('Safaricom accepted the keys','accepted the keys' in txt(la),txt(la)[:300])
    lu.goto(U+'/pay');shot(lu,'tenant-pay');
    lu.fill('#stk_amt','5500');tap(lu,'text=Send M-Pesa prompt');tick(lu,3000);shot(lu,'prompt-sent');check('one prompt, the right phone, amount and till',len(STK)==1 and STK[0]['PhoneNumber']=='254711000001' and STK[0]['Amount']==5500 and STK[0]['PartyB'] in('555111',555111),STK)
    u=STK[0]['CallBackURL'];check('Safaricom is told an https address',u.startswith('https://bomaly.example.co.ke/pay/cb/'),u)
    T.C(S).raw(u[len('https://bomaly.example.co.ke'):],json.dumps({'Body':{'stkCallback':{'CheckoutRequestID':'ws_1','MerchantRequestID':'m','ResultCode':0,'ResultDesc':'ok','CallbackMetadata':{'Item':[{'Name':'Amount','Value':5500},{'Name':'MpesaReceiptNumber','Value':'TLU7K8M9N0'},{'Name':'PhoneNumber','Value':254711000001}]}}}}));time.sleep(1)
    for _ in range(4):tick(lu,4000)
    shot(lu,'paid');P=[p for p in S.db(B)['payments'].values()];check('recorded once, with the M-Pesa code',len(P)==1 and P[0]['ref']=='TLU7K8M9N0' and P[0]['amount']==5500,P)
    pid=list(S.db(B)['payments'])[0];lu.goto(U+'/receipt/'+pid) if lu.goto(U+'/pay') else None;tick(lu);shot(lu,'receipt');check('the receipt shows the code','TLU7K8M9N0' in txt(lu),txt(lu)[:500])
    say('a parent pays for Brian');bo=phone('Brian');login(bo,'0711000002',pins[tid['Brian Otieno']]);bo.goto(U+'/pay');bo.fill('#ln','Mum');tap(bo,'text=Make the link');bo.wait_for_load_state();bo.wait_for_timeout(500);lk=S.sql('select * from links')[0]['id'];mu=phone('Mum');mu.goto(U+'/p/'+lk);shot(mu,'pay-link');check('no login asked, and the amount is hidden','Pay rent for Brian' in txt(mu) and '6,000' not in txt(mu),txt(mu)[:300])
    mu.fill('#a','2000');mu.fill('#t','0733111222');tap(mu,'#go');mu.wait_for_timeout(400);u=STK[-1]['CallBackURL'];T.C(S).raw(u[len('https://bomaly.example.co.ke'):],json.dumps({'Body':{'stkCallback':{'CheckoutRequestID':'ws_2','MerchantRequestID':'m','ResultCode':0,'ResultDesc':'ok','CallbackMetadata':{'Item':[{'Name':'Amount','Value':2000},{'Name':'MpesaReceiptNumber','Value':'TLU0PARENT'},{'Name':'PhoneNumber','Value':254733111222}]}}}}))
    for _ in range(3):tick(mu,4000)
    shot(mu,'parent-paid');check('the parent has the receipt','TLU0PARENT' in txt(mu) and 'Paid' in txt(mu),txt(mu)[:400])
    say('caretaker');tap(la,'nav >> text=People');la.wait_for_selector('#nav');tick(la);tap(la,'.seg >> text=Team');la.wait_for_selector('.tabs');tap(la,'text=Add a login');la.fill('#name','Juma');la.fill('#phone','0711000009');la.check('input[name=b]');tap(la,'text=Create the login');la.wait_for_load_state();cp=la.inner_text('.secret');shot(la,'team')
    ju=phone('Juma');login(ju,'0711000009',cp);ju.fill('#a','739164');ju.fill('#b','739164');tap(ju,'button:has-text("Save")');ju.wait_for_load_state();shot(ju,'caretaker');check('caretaker starts with the meters','2 houses left to read' in txt(ju),txt(ju)[:300])
    for w,e in(('12','40'),('7','22')):ju.fill('#w',w);ju.fill('#e',e);tap(ju,'text=Save, next house');ju.wait_for_load_state();(tap(ju,'text=It is right, save it'),ju.wait_for_load_state()) if ju.locator('text=It is right, save it').count() else None
    check('all read','All meters are read' in txt(ju),txt(ju)[:300]);check('no money shown to the caretaker','KES' not in txt(ju))
    lu.goto(U+'/');tick(lu);L=S.db(B)['charges'];due=sum(c['amount'] for c in L.values() if c['tenantId']==tid['Lucy Mokera']);check('first readings bill nothing but garbage',abs(due-(sum(c['amount'] for c in L.values() if c['tenantId']==tid['Lucy Mokera'])))<1 and due==200,(due,L));lu.goto(U+'/bill/2026-12');shot(lu,'tenant-bill')
    say('a repair, from the tenant to fixed');lu.goto(U+'/req/repair');tap(lu,'label:has-text("Toilet")');lu.fill('#rq_text','Toilet is leaking');tap(lu,'button:has-text("Send to landlord")');lu.wait_for_timeout(900);tick(lu,500)
    ju.goto(U+'/repairs');check('the caretaker sees it','Toilet is leaking' in txt(ju));tap(ju,'text=I’m on it');ju.wait_for_load_state();tap(ju,'text=It is fixed');ju.wait_for_load_state();lu.goto(U+'/requests');check('the tenant sees it fixed','Fixed' in txt(lu) or 'fixed' in txt(lu),txt(lu)[:500]);shot(lu,'repair-fixed')
    say('landlord: home, reminder, expense');la.goto(U+'/');la.wait_for_selector('#nav');tick(la);tick(la);shot(la,'home');b=txt(la);k=la.locator('.kpi b').all_inner_texts();check('received 7,500','KES 7,500'==k[0],k);check('Brian is on the unpaid list','Has not paid' in b and 'Brian Otieno' in b.split('Has not paid')[1][:300],b[:900])
    tap(la,'nav >> text=Rent');tick(la,500);tap(la,'.seg >> text=Expenses');tap(la,'button:has-text("Add an expense")');la.select_option('#x_cat',index=3) if la.locator('#x_cat').count() else None;la.fill('#x_amt','1200');tap(la,'.sheet button:has-text("Save")');tick(la);shot(la,'expenses');check('profit follows','KES 6,300' in txt(la),txt(la)[:500])
    tap(la,'.seg >> text=M-Pesa');la.wait_for_selector('nav.tabs');shot(la,'mpesa-list');check('both payments are listed as recorded automatically',txt(la).count('M-Pesa prompt')==2,txt(la)[:600])
    say('cash, wrong amount cancelled');tap(la,'nav >> text=Home');la.wait_for_selector('#nav');tick(la);tap(la,'text=Record a payment');la.select_option('#p_t',label=la.evaluate("[...document.querySelector('#p_t').options].find(o=>o.textContent.includes('Brian')).textContent"));la.fill('#p_amt','40000');la.select_option('#p_m','Cash') if la.locator('#p_m').count() else None;tap(la,'.sheet button:has-text("Save")');tick(la);shot(la,'cash');la.evaluate('App.close()')
    q=[k for k,p in S.db(B)['payments'].items() if p['amount']==40000];check('saved',len(q)==1);la.evaluate("i=>App.payment(i)",q[0]);tap(la,'.sheet >> text=Edit or cancel');tap(la,'.sheet button:has-text("Cancel payment")');la.wait_for_timeout(200);shot(la,'cancel');la.fill('#vp_why','Typed one zero too many');la.click('#yesBtn');tick(la);check('cancelled: gone from the figures',q[0] not in S.db(B)['payments'],la.inner_text('body')[:300]);la.evaluate('App.close()')
    say('New Year');NOW[0]='2027-01-01T08:00:00';S.now(NOW[0]);ny=phone('landlord');login(ny,'0722000123','Bora-Nyumba-1');ny.wait_for_selector('#nav');tick(ny);tick(ny);shot(ny,'new-year');b=txt(ny);check('January opens by itself','January 2027' in b and 'KES 0' in ny.locator('.kpi b').all_inner_texts()[0],b[:300])
    tap(ny,'nav >> text=Rent');tick(ny,500);tap(ny,'button.iconbtn >> nth=0');tick(ny,300);check('December is one tap back, unchanged','December 2026' in txt(ny) and 'KES 7,500' in txt(ny),txt(ny)[:500])
    say('power cut');S.p.send_signal(signal.SIGKILL);S.p.wait();S.up();ny.goto(U+'/');ny.wait_for_selector('#nav');tick(ny);tick(ny);check('everything is there after the power goes, still logged in','Lucy Mokera' in txt(ny) and len(S.db(B)['payments'])==2)
    say('backup, then restore');tap(ny,'nav >> text=Settings');tick(ny,500);tap(ny,'summary:has-text("Backup")')
    with ny.expect_download() as dl:ny.click('text=Download backup')
    f='/tmp/day-backup.zip';dl.value.save_as(f);before=S.db(B);ny.evaluate("id=>App.delTenant(id)",tid['Brian Otieno']);ny.wait_for_timeout(300);ny.locator('.sheet button').last.click();tick(ny);tick(ny,400);ny.evaluate('App.close()');check('something is deleted by mistake',tid['Brian Otieno'] not in S.db(B)['tenants'],ny.inner_text('body')[:200])
    ny.evaluate("location.hash='more'");tick(ny,500);ny.set_input_files('input[type=file][accept*=zip]',f);ny.wait_for_timeout(300);tap(ny,'#rzOk');ny.wait_for_timeout(900);tick(ny);after=S.db(B);check('restored: exactly as it was',after['tenants']==before['tenants'] and after['payments']==before['payments'] and after['charges']==before['charges'],[k for k in before if before[k]!=after.get(k)])
    bo.goto(U+'/');check('tenants stay logged in after it','Brian' in txt(bo) or '6,000' in txt(bo) or 'Good' in txt(bo),txt(bo)[:200])
    say('moving out');ny.goto(U+'/');ny.wait_for_selector('#nav');tick(ny);ny.evaluate("id=>App.moveOut(id)",tid['Brian Otieno']);ny.wait_for_timeout(300);shot(ny,'move-out');ny.evaluate("App.close()")
    say('admin next day');ad.goto(U+'/');shot(ad,'admin');check('admin sees 3 houses, KES 300 a month, no names','300' in txt(ad) and 'Lucy' not in txt(ad),txt(ad)[:500])
except Exception as x:
    import traceback;traceback.print_exc();check('the day went through',False,str(x)[:300])
    for c in []:
        for p in c.pages:p.screenshot(path=O+'/zz-%s.png'%p.who,full_page=True)
check('no errors on any screen',not er,er[:6]);bad=re.findall(r'Error on.*',S.text());check('no page failed',not bad,bad[:4]);br.close();pw.stop();S.stop();print('ALL PASS' if T.ok else T.FAILS)
