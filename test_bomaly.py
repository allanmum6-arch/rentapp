"""Bomaly tests over real HTTP, against a copy in /tmp. Run: python3 test_bomaly.py"""
import sys,os,json,time,subprocess,shutil,http.client,urllib.parse as P,socket,re,threading,base64,zipfile,io,sqlite3
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
SRC=os.path.dirname(os.path.abspath(__file__));ok=True;FAILS=[]
def check(n,c,x=''):
    global ok;ok&=bool(c);print('PASS' if c else 'FAIL',n,'' if c else str(x)[:400],flush=True)
    if not c:FAILS.append(n)
PUSH=[];ANS={}
class Saf(BaseHTTPRequestHandler):
    def log_message(s,*a):pass
    def out(s,c,o):b=json.dumps(o).encode();s.send_response(c);s.send_header('Content-Length',str(len(b)));s.end_headers();s.wfile.write(b)
    def do_GET(s):
        a=base64.b64decode(s.headers.get('Authorization','Basic ')[6:]).decode()
        s.out(200,{'access_token':'tok-'+a.split(':')[0],'expires_in':'3599'}) if a in('keyA:secA','keyZ:secZ') else s.out(400,{'errorMessage':'Invalid credentials'})
    def do_POST(s):
        r=json.loads(s.rfile.read(int(s.headers['Content-Length'])));r['_auth']=s.headers.get('Authorization')
        if 'processrequest' in s.path:PUSH.append(r);cid='ws_%d'%len(PUSH);ANS[cid]=time.time();return s.out(200,{'MerchantRequestID':'m','CheckoutRequestID':cid,'ResponseCode':'0','ResponseDescription':'ok','CustomerMessage':'ok'})
        if time.time()-ANS.get(r['CheckoutRequestID'],0)<1:return s.out(500,{'errorCode':'500.001.1001','errorMessage':'The transaction is being processed'})
        s.out(200,{'ResponseCode':'0','ResultCode':'0','ResultDesc':'ok','CheckoutRequestID':r['CheckoutRequestID'],'MerchantRequestID':'m','ResponseDescription':'ok'})
class Srv:
    def __init__(s,port,env={},now='2026-12-10T10:00:00'):
        s.b='/tmp/bmtest/%d'%port;shutil.rmtree(s.b,ignore_errors=True);os.makedirs(s.b+'/app');s.port=port
        for f in os.listdir(SRC):
            if f.endswith(('.py','.html','.png','.js','.woff2','.css','.webp')) and not f.startswith('test'):shutil.copy(SRC+'/'+f,s.b+'/app/')
        s.now(now);s.env={**os.environ,'PORT':str(port),'BOMALY_DATA':s.b+'/data','BOMALY_NOW':s.b+'/now','BOMALY_ADMIN_PHONE':'0700 000 001','BOMALY_ADMIN_PASSWORD':'admin-pass-2026','BOMALY_ADMIN_NAME':'Allan',**env};s.up()
    def now(s,x):open(s.b+'/now','w').write(x)
    def up(s):
        s.p=subprocess.Popen([sys.executable,'bomaly.py'],cwd=s.b+'/app',env=s.env,stdin=subprocess.DEVNULL,stdout=open(s.b+'/log','a'),stderr=subprocess.STDOUT)
        for _ in range(100):
            try:socket.create_connection(('127.0.0.1',s.port),1).close();return
            except OSError:time.sleep(.1)
    def stop(s):s.p.terminate();s.p.wait(10)
    def text(s):return open(s.b+'/log').read()
    def sql(s,q,*a):
        c=sqlite3.connect(s.b+'/data/bomaly.db');c.row_factory=sqlite3.Row
        try:return [dict(r) for r in c.execute(q,a)]
        finally:c.close()
    def db(s,bid):return json.load(open(s.b+'/data/b/'+bid+'/db.json'))
class C:
    """One phone."""
    def __init__(s,srv):s.s=srv;s.ck={}
    def raw(s,path,body=None,method=None,h={}):
        c=http.client.HTTPConnection('127.0.0.1',s.s.port,timeout=30)
        try:
            c.request(method or('POST' if body is not None else 'GET'),path,body,{'Cookie':'; '.join('%s=%s'%x for x in s.ck.items()),**h});r=c.getresponse();b=r.read();H={}
            for k,v in r.getheaders():
                H[k.lower()]=v
                if k.lower()=='set-cookie':
                    n,_,v2=v.split(';')[0].partition('=')
                    if 'Max-Age=0' in v:s.ck.pop(n,None)
                    else:s.ck[n]=v2
            return r.status,H,b if H.get('content-type','').startswith(('image','application/zip','application/octet')) else b.decode('utf-8','replace')
        finally:c.close()
    def get(s,path):
        for _ in range(4):
            st,h,b=s.raw(path)
            if st!=303:return st,b
            path=h['location']
        return st,b
    def post(s,path,follow=True,**o):
        o2=[]
        for k,v in o.items():o2+=[(k,x) for x in v] if isinstance(v,list) else [(k,v)]
        st,h,b=s.raw(path,P.urlencode(o2),h={'Content-Type':'application/x-www-form-urlencoded'})
        return s.get(h['location']) if st==303 and follow else (st,b)
    def login(s,ph,sec):return s.post('/login',phone=ph,secret=sec)
    def api(s,bid,path,o=None,method='PUT'):
        st,h,b=s.raw('/b/%s/api/%s'%(bid,path),json.dumps(o) if o is not None else None,method,{'X-App':'1'})
        try:return st,json.loads(b)
        except ValueError:return st,b
    def t(s,path,o):
        st,h,b=s.raw(path,json.dumps(o),h={'X-T':'1'})
        try:return st,json.loads(b)
        except ValueError:return st,b
secret=lambda b:re.search(r'class="secret">([^<]+)',b)[1]
def newlogin(srv,ph,temp,new):
    c=C(srv);st,b=c.login(ph,temp);assert 'Choose your own' in b,b[-600:]
    st,b=c.post('/password',a=new,b=new);assert 'Saved. Use the new one' in b,b[-900:];return c
ids=lambda b,k:re.findall(k+r'/([0-9a-f]{12})',b)
def seed(srv):
    """Two clients: Prime (agent) with owners Grace (2 buildings) and Peter (1), and Zuri (landlord) with her own building."""
    W=type('W',(),{})();W.s=srv;W.admin=C(srv);W.admin.login('0700000001','admin-pass-2026')
    st,b=W.admin.post('/client/new',kind='agent',name='Prime Homes',person='John Mwangi',phone='0722000001',fm='2026-12');W.temp=secret(b);W.prime=srv.sql("select id from clients where name='Prime Homes'")[0]['id'];W.a=newlogin(srv,'0722000001',W.temp,'prime-pass-1')
    st,b=W.admin.post('/client/new',kind='landlord',name='Zuri Court',person='Zuri Njeri',phone='0733000001',fm='2027-01');W.zuri=srv.sql("select id from clients where name='Zuri Court'")[0]['id'];W.z=newlogin(srv,'0733000001',secret(b),'zuri-pass-1')
    st,b=W.a.post('/team/new',role='owner',name='Grace Wambui',phone='0711000010');W.gpin=secret(b)
    st,b=W.a.post('/team/new',role='owner',name='Peter Otieno',phone='0711000020');W.ppin=secret(b)
    U={u['name']:u['id'] for u in srv.sql('select id,name from users')};W.grace,W.peter=U['Grace Wambui'],U['Peter Otieno']
    for n,o,p,base,payto in(('Sunrise',W.grace,'8','rent','holder'),('Baraka',W.grace,'10','all','owner'),('Kilima',W.peter,'8','rent','holder')):W.a.post('/building/new',name=n,owner=o,payto=payto,pct=p,base=base,payname='Paybill',payno='400200',wr='100',er='25',gb='100')
    W.z.post('/building/new',name='Zuri Flats',payname='Buy Goods till',payno='555111',wr='120')
    W.B={b['name']:b['id'] for b in srv.sql('select id,name from buildings')}
    st,b=W.a.post('/team/new',role='caretaker',name='Musa Kip',phone='0711000030',b=[W.B['Sunrise'],W.B['Kilima']]);W.mpin=secret(b)
    def house(c,bid,k,label,tn,ph,rent,movein,**x):
        assert c.api(bid,'db/units/'+k,{'label':label,'rent':rent,'wStart':10,'eStart':100})[0]==200
        if tn:assert c.api(bid,'db/tenants/t'+k,{'name':tn,'phone':ph,'unitId':k,'rent':rent,'deposit':0,'moveIn':movein,**x})[0]==200
    house(W.a,W.B['Sunrise'],'u1','A1','Ann Sun','0701000001',5000,'2026-12-01');house(W.a,W.B['Sunrise'],'u2','A2','Ben Sun','0701000002',6000,'2026-12-01');house(W.a,W.B['Sunrise'],'u3','A3',None,'',5000,'')
    house(W.a,W.B['Baraka'],'u1','B1','Cate Bar','0701000003',8000,'2026-12-01');house(W.a,W.B['Kilima'],'u1','K1','Dan Kil','0701000004',9000,'2026-12-01')
    house(W.z,W.B['Zuri Flats'],'u1','Z1','Eve Zuri','0701000005',7000,'2026-12-01')
    def pin(c,bid,tid):
        c.raw('/b/%s/admin/pins'%bid);return json.load(open(srv.b+'/data/b/'+bid+'/pins.json'))[tid]
    W.pin=pin;W.ann=C(srv);W.annpin=pin(W.a,W.B['Sunrise'],'tu1');W.ann.login('0701000001',W.annpin)
    W.eve=C(srv);W.eve.login('0701000005',pin(W.z,W.B['Zuri Flats'],'tu1'))
    W.g=newlogin(srv,'0711000010',W.gpin,'837261');W.p=newlogin(srv,'0711000020',W.ppin,'918273');W.m=newlogin(srv,'0711000030',W.mpin,'736251');return W
if __name__=='__main__':
    saf=ThreadingHTTPServer(('127.0.0.1',9471),Saf);threading.Thread(target=saf.serve_forever,daemon=True).start()
    S=Srv(9470,{'BOMALY_MPESA_BASE':'http://127.0.0.1:9471'});W=seed(S);B=W.B;SUN,BAR,KIL,ZUR=B['Sunrise'],B['Baraka'],B['Kilima'],B['Zuri Flats']
    print('--- who sees what');who={'admin':W.admin,'agent':W.a,'zuri':W.z,'grace':W.g,'peter':W.p,'caretaker':W.m,'ann':W.ann,'eve':W.eve,'nobody':C(S)}
    # every path to a building's records, tried by everybody
    may={SUN:{'agent'},BAR:{'agent'},KIL:{'agent'},ZUR:{'zuri'}};bad=[]
    marks={SUN:'Ann Sun',BAR:'Cate Bar',KIL:'Dan Kil',ZUR:'Eve Zuri'}
    for bid,al in may.items():
        for w,c in who.items():
            for path in('/b/%s/admin','/b/%s/admin/pins','/b/%s/admin/log','/b/%s/api/db','/b/%s/api/backup.zip','/b/%s/admin/statement/tu1','/b/%s//admin','/b/%s/api/../api/db','/b/%s/admin/..%%2fpins','/building/%s'):
                st,h,b=c.raw(path%bid);good=st==200
                if w in al:
                    if not good and '..' not in path and '//' not in path:bad.append((w,path,st))
                elif good and '/login' not in str(b) or marks[bid] in str(b):bad.append((w,path,st))
            if w not in al:
                for m,path,o in(('PUT','/b/%s/api/db/tenants/hack',{'name':'H'}),('DELETE','/b/%s/api/db/tenants/tu1',None),('POST','/b/%s/api/batch',[]),('POST','/b/%s/api/restore',None)):
                    st,h,b=c.raw(path%bid,json.dumps(o) if o is not None else '',m,{'X-App':'1'})
                    if st==200:bad.append((w,m,path,st))
    check('records of a building open only for its own account holder',not bad,bad);check('nothing was written by the others',all('hack' not in S.db(b)['tenants'] and 'tu1' in S.db(b)['tenants'] for b in B.values()))
    names=['Ann Sun','Ben Sun','Cate Bar','Dan Kil','Eve Zuri','Sunrise','Baraka','Kilima','Zuri Flats','Grace','Peter','Musa','Prime','Zuri Court']
    pages={'admin':['/','/client/'+W.prime,'/client/'+W.zuri,'/payments','/price','/log','/more'],'agent':['/','/money','/repairs','/team','/more','/log','/statement?owner='+W.grace,'/building/new','/team/new','/ask/new','/team/'+W.grace,'/building/'+SUN],'zuri':['/','/money','/repairs','/team','/more','/log','/building/new','/team/new','/ask/new'],
        'grace':['/','/statement','/more'],'peter':['/','/statement','/more'],'caretaker':['/','/houses','/repairs','/report','/more'],'ann':['/','/pay','/bills','/requests','/me'],'eve':['/','/pay','/bills','/requests','/me']}
    seen={w:set() for w in pages};
    for w,L in pages.items():
        for p in L:
            st,b=who[w].get(p)
            check('%s opens %s'%(w,p.split('?')[0]),st==200 and 'Something went wrong' not in b,(st,b[-300:]))
            t=re.sub(r'<(script|style)[\s\S]*?</\1>|<[^>]+>',' ',b);seen[w]|={n for n in names if n in t}
    check('admin sees clients, not tenants or buildings',not seen['admin']&{'Ann Sun','Ben Sun','Cate Bar','Dan Kil','Eve Zuri','Sunrise','Baraka','Kilima','Zuri Flats','Grace','Peter','Musa'},seen['admin'])
    check('agent never sees Zuri',not seen['agent']&{'Eve Zuri','Zuri Flats','Zuri Court'} and 'Sunrise' in seen['agent'],seen['agent'])
    check('Zuri sees only her own',seen['zuri']<={'Eve Zuri','Zuri Flats','Zuri Court'},seen['zuri'])
    check('Grace sees only Sunrise and Baraka',not seen['grace']&{'Dan Kil','Kilima','Peter','Eve Zuri','Zuri Flats'} and {'Sunrise','Baraka','Ann Sun','Cate Bar'}<=seen['grace'],seen['grace'])
    check('Peter sees only Kilima',not seen['peter']&{'Ann Sun','Cate Bar','Sunrise','Baraka','Grace','Eve Zuri'} and 'Kilima' in seen['peter'],seen['peter'])
    check('caretaker sees only the buildings given',not seen['caretaker']&{'Cate Bar','Baraka','Eve Zuri','Zuri Flats'} and {'Sunrise','Kilima'}<=seen['caretaker'],seen['caretaker'])
    check('tenant sees only their own house',seen['ann']<={'Ann Sun','Sunrise'} and seen['eve']<={'Eve Zuri','Zuri Flats'},(seen['ann'],seen['eve']))
    for w,path in(('agent','/client/'+W.zuri),('grace','/money'),('grace','/team'),('grace','/statement?owner='+W.peter),('caretaker','/money'),('caretaker','/team/'+W.grace),('zuri','/team/'+W.grace),('zuri','/statement?owner='+W.grace),('zuri','/building/'+SUN),('ann','/money'),('ann','/admin'),('ann','/api/db'),('agent','/price'),('agent','/backup.zip'),('grace','/log')):
        st,b=who[w].get(path);leak=[n for n in('Peter Otieno','Kilima','Zuri Flats') if n in b] if w=='grace' else []
        check('%s cannot open %s'%(w,path.split('?')[0][:20]),(st==404 or w=='grace' and 'owner=' in path) and not leak,(st,leak))
    # posts meant for somebody else
    P0=lambda c,p,**k:c.post(p,follow=False,**k)
    n0=S.sql('select (select count(*) from users) u,(select count(*) from settle) s,(select count(*) from paid) p,(select count(*) from buildings) b')[0];h0=S.sql('select id,hash,active,name,rights from users order by id')
    P0(W.z,'/team/'+W.grace,name='X',phone='0799999999',b=[SUN]);P0(W.z,'/team/'+W.grace+'/secret');P0(W.z,'/team/'+W.grace+'/active',to='0');P0(W.z,'/settle',owner=W.grace,dir='to_owner',amount='5',date='2026-12-01');P0(W.z,'/building/'+SUN,name='Stolen');P0(W.z,'/building/'+SUN+'/mpesa',off='1')
    for c in(W.a,W.z,W.g,W.m):
        for p,k in(('/client/new',dict(kind='agent',name='x',person='x',phone='0712345678',fm='2026-12')),('/client/%s/paid'%W.prime,dict(amount='1',date='2026-12-01')),('/client/%s/secret'%W.zuri,{}),('/client/%s/status'%W.zuri,dict(to='readonly')),('/price',dict(a='1',b='1',due='1'))):P0(c,p,**k)
    for c in(W.g,W.m,W.ann):
        for p,k in(('/team/new',dict(role='owner',name='x',phone='0712345678')),('/building/new',dict(name='x')),('/settle',dict(owner=W.grace,dir='to_owner',amount='5',date='2026-12-01')),('/team/%s/secret'%W.peter,{})):P0(c,p,**k)
    P0(W.a,'/team/new',role='holder',name='x',phone='0712345678');P0(W.a,'/team/new',role='admin',name='x',phone='0712345678');P0(W.z,'/team/new',role='owner',name='x',phone='0712345678')
    P0(W.m,'/read',b=BAR,uid='u1',w='20',e='110');P0(W.m,'/cash',b=SUN,tid='tu1',amount='500');P0(W.z,'/team/new',role='caretaker',name='Zed',phone='0712000099',b=[SUN,ZUR])
    n1=S.sql('select (select count(*) from users) u,(select count(*) from settle) s,(select count(*) from paid) p,(select count(*) from buildings) b')[0];h1=[x for x in S.sql('select id,hash,active,name,rights from users order by id') if x['name']!='Zed']
    check('posts for another account or role change nothing',{**n0,'u':n0['u']+1}==n1 and h0==h1 and S.sql("select status from clients where id=?",W.zuri)[0]['status']=='active' and S.sql('select name from buildings where id=?',SUN)[0]['name']=='Sunrise',(n0,n1))
    zed=S.sql("select id from users where name='Zed'")[0]['id'];check("a caretaker cannot be given another client's building",[k['building'] for k in S.sql('select building from keeps where user=?',zed)]==[ZUR])
    check('caretaker without the cash right recorded nothing; reading outside their building refused',not S.db(SUN)['payments'] and not S.db(BAR)['readings'])
    st,h,b=W.a.raw('/team/new',P.urlencode(dict(role='caretaker',name='Evil',phone='0712000000')),h={'Content-Type':'application/x-www-form-urlencoded','Origin':'https://evil.example'});check('a form sent from another website is refused',st==403 and not S.sql("select 1 from users where name='Evil'"),st)
    # photos
    st,j=W.z.api(ZUR,'upload');st,h,b=W.z.raw('/b/%s/api/upload'%ZUR,b'\xff\xd8\xff secret id card','POST',{'X-App':'1','Content-Type':'image/jpeg'});fid=json.loads(b)['id'];W.z.api(ZUR,'db/tenants/tu1',{**S.db(ZUR)['tenants']['tu1'],'idPhoto':fid})
    r={w:who[w].raw(p%fid)[0] for w,p in(('agent','/b/'+SUN+'/_blob/%s'),('grace','/b/'+ZUR+'/_blob/%s'),('caretaker','/file/'+SUN+'/%s'),('ann','/t/file/%s'),('admin','/b/'+ZUR+'/_blob/%s'))};r['agent2']=W.a.raw('/b/%s/_blob/%s'%(ZUR,fid))[0]
    check("a photo opens only in its own building",set(r.values())=={404} and W.z.raw('/b/%s/_blob/%s'%(ZUR,fid))[0]==200,r)
    print('--- money')
    pay=lambda c,bid,k,t,a,d,**x:c.api(bid,'db/payments/'+k,{'tenantId':t,'amount':a,'date':d,'method':'M-Pesa','rno':0,**x})
    W.a.api(SUN,'db/charges/w1',{'tenantId':'tu1','desc':'Water','amount':700,'date':'2026-12-01','auto':'w'})
    pay(W.a,SUN,'p1','tu1',5700,'2026-12-05',ref='AAA1111111');pay(W.a,SUN,'p2','tu2',4000,'2026-12-06');pay(W.a,SUN,'p3','tu2',6000,'2026-12-06',dep=True);W.a.api(SUN,'db/expenses/x1',{'cat':'Plumber','amount':1500,'date':'2026-12-07','note':'Leak in A1'})
    W.a.api(BAR,'db/charges/w1',{'tenantId':'tu1','desc':'Water','amount':500,'date':'2026-12-01','auto':'w'});pay(W.a,BAR,'p1','tu1',8500,'2026-12-05')
    st,b=W.a.get('/money');T=re.sub(r'\s+',' ',re.sub(r'<[^>]+>','|',b))
    # Sunrise: in 9,700, rent part 9,000 -> 8% = 720, spent 1,500, holder owes 7,480. Baraka: in 8,500, 10% of all = 850, owner holds: owner owes 850. Net 6,630
    check('commission on rent only leaves out water, and deposits are not income','9,700' in T and '|− 720|' in T and '6,000' in T,T[-1800:]);check('commission on everything, paid by the owner','850' in T and '8,500' in T);check('what is owed between agent and Grace: 6,630','You owe them|' in T and 'KES 6,630' in T,T[-1500:]);check('commission this month: 1,570','KES 1,570' in T)
    st,b=W.g.get('/');T=re.sub(r'\s+',' ',re.sub(r'<[^>]+>','|',b));check("Grace's own page has the same sums: hers 15,130, agent owes 6,630",'KES 15,130' in T and 'KES 6,630' in T and 'Your agent owes you' in T,T[:1500])
    st,b=W.g.get('/statement');T=re.sub(r'\s+',' ',re.sub(r'<[^>]+>','|',b));check('statement total matches','KES 15,130' in T and 'Ann Sun' in T and '6,630' in T,T[:900])
    W.a.post('/settle',owner=W.grace,dir='to_owner',amount='5,000',date='2026-12-10',ref='bank1');st,b=W.a.get('/money');check('after paying 5,000: 1,630 left','KES 1,630' in b)
    x=S.sql('select id from settle')[0]['id'];W.a.post('/settle/void',id=x);check('cancelled entry is not counted','KES 6,630' in W.a.get('/money')[1]);W.a.post('/settle',owner=W.grace,dir='to_owner',amount='5000',date='2026-12-10')
    for a,d in(('0','2026-12-10'),('-5','2026-12-10'),('5.5','2026-12-10'),('abc','2026-12-10'),('50','2026-12-11'),('50','nonsense')):W.a.post('/settle',owner=W.grace,dir='to_owner',amount=a,date=d)
    check('bad amounts and dates are refused',len(S.sql('select 1 from settle where voided is null'))==1)
    W.a.post('/building/'+SUN,name='Sunrise',owner=W.grace,payto='holder',pct='10',base='rent',payname='Paybill',payno='400200',**{'from':'2027-01'});S.now('2027-01-10T09:00:00');pay(W.a,SUN,'p9','tu1',5000,'2027-01-05')
    st,b=W.a.get('/money?m=2026-12');check('old month keeps the old commission','8% of rent' in b and '|− 720|' in re.sub(r'<[^>]+>','|',b));st,b=W.a.get('/money');T=re.sub(r'<[^>]+>','|',b);check('new month has the new one, with the balance brought forward','10% of rent' in b and '|− 500|' in T and 'You owed them 1,630' in T,T[-1500:])
    # ann paid ahead? 5000 rent jan -> 500. balance 1630+5000-500 = 6130
    check('January balance 6,130','KES 6,130' in b,T[-900:])
    pay(W.a,SUN,'p10','tu1',10000,'2027-01-06');S.now('2027-03-02T09:00:00');T=re.sub(r'<[^>]+>','|',W.a.get('/money?m=2027-02')[1]);check('rent paid ahead earns commission in the month it is for','|− 500|' in T and 'KES 500' in T,T[-1500:]);S.now('2027-01-10T09:00:00')
    print('--- bills');fee=json.loads(subprocess.run([sys.executable,'-c','import core,json;print(json.dumps([core.fee(n) for n in(0,6,20,21,46,100)]))'],cwd=S.b+'/app',env={**S.env,'BOMALY_DATA':S.b+'/d2'},capture_output=True,text=True).stdout)
    check('price: 6, 20, 21, 46 and 100 houses',fee==[0,600,2000,2050,3300,6000],fee)
    S.stop();S.up();bl=S.sql('select * from bills order by month');P_={(x['month'],x['houses'],x['amount']) for x in bl if x['client']==W.prime};Z_={(x['month'],x['houses'],x['amount']) for x in bl if x['client']==W.zuri}
    check('bills: Prime from December, 5 houses in 3 buildings counted together, Zuri from January',P_=={('2026-12',5,500),('2027-01',5,500)} and Z_=={('2027-01',1,100)},bl)
    check('logins survive a restart',W.a.get('/money')[0]==200 and 'KES 6,130' not in '' and '<h2>Owners</h2>' in W.a.get('/money')[1])
    st,b=W.admin.post('/client/%s/paid'%W.prime,amount='700',date='2027-01-10',ref='qwe1234567');check('admin records a payment, 300 left','Payment saved' in b and 'KES 300' in b);st,b=W.admin.post('/client/%s/paid'%W.zuri,amount='100',date='2027-01-10',ref='QWE1234567');check('the same code twice is refused','already recorded' in b and len(S.sql('select 1 from paid'))==1)
    st,b=W.a.get('/more');check('the client sees the same bill','KES 300' in b and '5 houses' in b)
    W.admin.post('/price',a='120',b='60',due='7',payto='Till 9');check('a new price leaves old bills alone',{x['amount'] for x in S.sql('select amount from bills where client=?',W.prime)}=={500} and 'KES 600' in W.a.get('/more')[1])
    st,b=W.admin.get('/client/'+W.prime);check('admin page does not show tenants','Ann Sun' not in b and 'Sunrise' not in b);st,b=W.admin.get('/log');check("admin's log does not show the client's own business",'Grace' not in b and 'Prime Homes' in b,b[-800:])
    print('--- meters');S.now('2027-01-10T09:00:00');st,b=W.m.get('/');check('caretaker gets the first house to read','House K1' in b and '3 houses left' in b,b[600:1800])
    st,b=W.m.post('/read',b=SUN,uid='u1',w='5',e='150');check('lower than last month is refused','lower than last month' in b);st,b=W.m.post('/read',b=SUN,uid='u1',w='x',e='150');check('not a number is refused','Enter the water reading' in b)
    st,b=W.m.post('/read',b=SUN,uid='u1',w='16',e='140.5');R=S.db(SUN)['readings'];K={k:v for k,v in S.db(SUN)['charges'].items() if '2027-01' in k};check('saved with the right bill: 6 units @100, 40.5 @25, garbage 100',R['u1_2027-01']['wCur']=='16' and K['w_u1_2027-01']['amount']==600 and K['e_u1_2027-01']['amount']==1012.5 and K['g_u1_2027-01']['amount']==100,K)
    st,b=W.m.post('/read',b=SUN,uid='u1',w='20',e='150');check('a house is read once','already been read' in b and S.db(SUN)['readings']['u1_2027-01']['wCur']=='16')
    jpg='data:image/jpeg;base64,'+base64.b64encode(b'\xff\xd8\xff'+b'x'*50).decode();W.m.post('/read',b=SUN,uid='u2',w='12',e='110',wp=jpg);f=S.db(SUN)['readings']['u2_2027-01']['wPhoto'];check('the photo is kept with the reading',bool(f) and W.a.raw('/b/%s/_blob/%s'%(SUN,f))[0]==200)
    S.now('2027-02-03T09:00:00');st,b=W.m.post('/read',b=SUN,uid='u1',w='160',e='150');check('far more than usual asks first','much more than usual' in b and 'It is right, save it' in b and 'u1_2027-02' not in S.db(SUN)['readings']);st,b=W.m.post('/read',b=SUN,uid='u1',w='160',e='150',sure='1');check('and saves when confirmed',S.db(SUN)['readings']['u1_2027-02']['wPrev']=='16' and S.db(SUN)['charges']['w_u1_2027-02']['amount']==14400)
    st,b=W.ann.get('/bills');check('the tenant sees the new bill',st==200 and 'February' in b);S.now('2027-01-10T09:00:00')
    print('--- repairs and approvals');W.m.post('/report',w=SUN+':u1',cat='Plumbing' if 'Plumbing' in W.m.get('/report')[1] else 'Other',text='Tap broken <b>x</b>',cost='2,500');a=S.sql('select * from asks')[0];st,b=W.ann.get('/requests');check('tenant and agent see what the caretaker reported','Tap broken' in b and '<b>x</b>' not in b and 'Tap broken' in W.a.get('/repairs')[1])
    check('Grace is not asked yet','Tap broken' not in W.g.get('/')[1].split('Open repairs')[0]);W.a.post('/ask',id=a['id'],to='owner',amount='2500');st,b=W.g.get('/');check('Grace is asked','KES 2,500' in b and 'Approve' in b);W.p.post('/ask',id=a['id'],to='approved');check('Peter cannot approve for her',S.sql('select status from asks')[0]['status']=='owner')
    W.a.post('/ask',id=a['id'],to='paid');check('not payable before approval',S.sql('select status from asks')[0]['status']=='owner');W.g.post('/ask',id=a['id'],to='approved');n=len(S.db(SUN)['expenses']);W.a.post('/ask',id=a['id'],to='paid');W.a.post('/ask',id=a['id'],to='paid');E=S.db(SUN)['expenses'];check('paid once, added to the expenses once',len(E)==n+1 and sum(x['amount']==2500 for x in E.values())==1,E)
    q=next(k for k,v in S.db(SUN)['requests'].items());W.m.post('/fix',b=SUN,id=q,to='progress');W.m.post('/fix',b=SUN,id=q,to='fixed');check('caretaker marks it fixed',S.db(SUN)['requests'][q]['status']=='fixed')
    print('--- codes');st,j=W.ann.t('/t/code',{'code':'rcv 123 4567','amount':'3000','date':'2027-01-09'});check('tenant sends a code',st==200,j);st,b=W.ann.get('/pay');check('and sees it is being checked','Being checked' in b and 'RCV1234567' in b,b[-300:])
    check('same code again is refused',W.ann.t('/t/code',{'code':'RCV1234567','amount':'3000','date':'2027-01-09'})[0]==409);check('bad codes are refused',all(W.ann.t('/t/code',x)[0]==400 for x in({'code':'<b>','amount':'5','date':'2027-01-09'},{'code':'ABCDEF1234','amount':'-5','date':'2027-01-09'},{'code':'ABCDEF1234','amount':'5','date':'2027-02-09'})))
    c=S.sql("select * from codes")[0];P0(W.z,'/code',id=c['id'],to='ok');P0(W.g,'/code',id=c['id'],to='ok');check('only the right person can confirm',S.sql('select status from codes')[0]['status']=='wait');n=len(S.db(SUN)['payments']);W.a.post('/code',id=c['id'],to='ok');W.a.post('/code',id=c['id'],to='ok');L=[x for x in S.db(SUN)['payments'].values() if x.get('ref')=='RCV1234567'];check('confirmed once, one receipt',len(L)==1 and L[0]['amount']==3000 and L[0]['rno'] and len(S.db(SUN)['payments'])==n+1,L)
    cate=C(S);cate.login('0701000003',W.pin(W.a,BAR,'tu1'));cate.t('/t/code',{'code':'BNK-55/2027','amount':'8000','date':'2027-01-09'});check('where rent goes to the owner, the owner confirms','BNK-55/2027' in W.g.get('/')[1] and 'BNK-55/2027' not in W.a.get('/money')[1]);c=S.sql("select id from codes where building=?",BAR)[0];W.g.post('/code',id=c['id'],to='no');check('not received: the tenant is told','Not received' in cate.get('/pay')[1] and all(x.get('ref')!='BNK-55/2027' for x in S.db(BAR)['payments'].values()))
    print('--- M-Pesa');W.a.post('/building/%s/mpesa'%SUN,m_KEY='keyA',m_SECRET='secA',m_PASSKEY='passA',m_SHORTCODE='400200',m_TILL='',m_ENV='');st,b=W.a.get('/building/'+SUN);check('keys are never shown again','secA' not in b and 'passA' not in b and 'keyA' not in b and 'On, for Paybill 400200' in b,b[-900:])
    st,b=W.z.post('/building/%s/mpesa'%ZUR,m_KEY='wrong',m_SECRET='x',m_PASSKEY='p',m_SHORTCODE='777',m_TILL='555111',m_ENV='');check('short number is refused','digits only' in b);st,b=W.z.post('/building/%s/mpesa'%ZUR,m_KEY='wrong',m_SECRET='x',m_PASSKEY='p',m_SHORTCODE='777888',m_TILL='555111',m_ENV='');check('wrong keys are reported','did not accept' in b,b[:900]);W.z.post('/building/%s/mpesa'%ZUR,m_KEY='keyZ',m_SECRET='secZ',m_PASSKEY='passZ',m_SHORTCODE='777888',m_TILL='555111',m_ENV='')
    st,j=W.ann.t('/t/pay',{'phone':'0701000001','amount':1200});st2,j2=W.eve.t('/t/pay',{'phone':'0701000005','amount':900});p1,p2=PUSH[-2],PUSH[-1]
    check("each prompt goes to its own building's till with its own keys",st==st2==200 and p1['PartyB']=='400200' and p1['_auth'].endswith('keyA') and p2['PartyB']=='555111' and p2['_auth'].endswith('keyZ') and p1['BusinessShortCode']=='400200',(p1,p2))
    time.sleep(12);a=[x for x in S.db(SUN)['payments'].values() if x['amount']==1200];z=[x for x in S.db(ZUR)['payments'].values() if x['amount']==900];check('both payments record themselves in the right building',len(a)==1 and a[0]['tenantId']=='tu1' and len(z)==1 and not [x for x in S.db(SUN)['payments'].values() if x['amount']==900],(a,z))
    check('a made-up callback is refused',C(S).raw('/pay/cb/%s/%s'%(SUN,'a'*32),'{}')[0]==404 and C(S).raw('/pay/cb/%s/%s'%('0'*12,'a'*32),'{}')[0]in(303,404))
    st,b=W.z.get('/');check('landlord page works with one building','Zuri Flats' in b and 'All buildings' not in b and 'commission' not in W.z.get('/b/%s/admin/api/extra'%W.B['Zuri Flats'] if 0 else '/b/%s/api/extra'%W.B['Zuri Flats'])[1].lower(),b[-900:])
    print('--- read-only');W.admin.post('/client/%s/status'%W.prime,to='readonly');st,b=W.a.get('/');check('the client is told','This account is read-only' in b);n=len(S.sql('select 1 from users'));W.a.post('/team/new',role='caretaker',name='Late',phone='0712000001');x=W.a.api(SUN,'db/units/new',{'label':'X'});W.m.post('/read',b=KIL,uid='u1',w='20',e='120');W.g.post('/ask',id='x',to='approved')
    check('nothing can be changed, everything can be read',len(S.sql('select 1 from users'))==n and x[0]==403 and 'new' not in S.db(SUN)['units'] and not S.db(KIL)['readings'] and W.a.api(SUN,'db',None,'GET')[0]==200,x);check('their tenants go on',W.ann.get('/pay')[0]==200 and W.ann.t('/t/code',{'code':'ZZZ1234567','amount':'10','date':'2027-01-09'})[0]==200);W.admin.post('/client/%s/status'%W.prime,to='active');check('opened again','read-only' not in W.a.get('/')[1])
    print('--- logins');check('temporary password works once only',C(S).login('0722000001',W.temp)[1].count('Wrong phone number')==1);c=C(S);st,b=c.login('0711000030','736251');check('caretaker logs in with the PIN','House' in b)
    W.a.post('/team/%s/active'%S.sql("select id from users where name='Musa Kip'")[0]['id'],to='0');check('a stopped login ends at once','Log in' in c.get('/')[1] and 'Wrong phone' in C(S).login('0711000030','736251')[1]);W.a.post('/team/%s/active'%S.sql("select id from users where name='Musa Kip'")[0]['id'],to='1')
    st,b=W.a.post('/team/%s/secret'%W.peter);np=secret(b);check('a new PIN ends the old one','Log in' in W.p.get('/')[1]);c=C(S);st,b=c.login('0711000020',np);check('must choose their own first','Choose your own PIN' in c.get('/')[1] and c.get('/statement')[1].count('Choose your own PIN')==1);c.post('/password',a='123456',b='123456');check('easy PINs are refused','Choose your own' in c.get('/')[1]);c.post('/password',a='918274',b='918274');check('then the page opens','Kilima' in c.get('/')[1])
    W.a.post('/team/new',role='caretaker',name='John Mwangi',phone='0722000001');u=S.sql("select id from users where role='caretaker' and name='John Mwangi'")[0]['id'];st,b=W.a.post('/team/%s/secret'%u);c=C(S);c.login('0722000001',secret(b));check('one phone, two logins: the secret decides which','Choose your own PIN' in c.get('/')[1])
    W.z.api(ZUR,'db/units/u2',{'label':'Z2','rent':1});W.z.api(ZUR,'db/tenants/tu2',{'name':'Ann Sun','phone':'0701000001','unitId':'u2','rent':1000,'moveIn':'2027-01-01'});W.pin(W.z,ZUR,'tu2');q=S.b+'/data/b/%s/pins.json'
    S.stop();a=json.load(open(q%SUN));z=json.load(open(q%ZUR));z['tu2']='482915';a['tu1']='482915';json.dump(a,open(q%SUN,'w'));json.dump(z,open(q%ZUR,'w'));S.up();c=C(S);st,b=c.login('0701000001','482915');check('same phone and PIN in two buildings: choose','Open which one?' in b and 'Sunrise A1' in b and 'Zuri Flats Z2' in b,b[-600:]);st,b=c.post('/choose',i='1');check('and only that one opens','Zuri Flats' in b and 'Sunrise' not in b,b[-300:])
    st,j=c.t('/t/pin',{'current':'482915','new':'729146','confirm':'729146'});check('tenant changes the PIN and stays logged in',st==200 and 'Zuri Flats' in c.get('/')[1],j)
    c=C(S);r=[c.login('0733000001','nope%d'%i)[0] for i in range(7)];check('guessing is stopped after 5 tries',r==[200]*5+[429]*2,r);check('the owner of the login, on a known phone, still gets in',W.z.post('/logout')[0]==200 and 'Zuri Flats' in W.z.login('0733000001','zuri-pass-1')[1])
    c=C(S);t=[]
    for ph in('0733000001','0788888888'):t0=time.time();c.raw('/login',P.urlencode(dict(phone=ph,secret='x')),h={'X':'1'});t.append(time.time()-t0)
    print('--- odd records');W.z.api(ZUR,'db/tenants/odd',{'name':['x'],'phone':{'a':1},'moveIn':5,'unitId':[1]});S.now('2027-02-01T08:00:00');check("one client's broken record does not stop the others",'Prime Homes' in W.a.login('0722000001','prime-pass-1')[1] and W.g.get('/')[0]==200 and W.admin.get('/')[0]==200);S.stop();d=S.db(ZUR);d['tenants'].pop('odd',None);json.dump(d,open(S.b+'/data/b/%s/db.json'%ZUR,'w'));S.up();S.p2=len(S.text())
    x='"><script>alert(1)</script>';W.a.post('/team/new',role='owner',name=x,phone='0755000001');W.a.post('/building/new',name=x,pct='0');W.a.post('/ask/new',b=SUN,what=x,amount='5');W.admin.post('/client/new',kind='agent',name=x,person=x,phone='0755000002',fm='2027-02');bad=[]
    for w,L in pages.items():
        for p in L:
            b=who[w].get(p)[1]
            if '<script>alert(1)' in b:bad.append((w,p))
    check('typed text is never run as code',not bad,bad)
    st,h,b=W.admin.raw('/backup.zip');z=zipfile.ZipFile(io.BytesIO(b));check('full backup has accounts, every building and photos',st==200 and 'bomaly.db' in z.namelist() and all('b/%s/db.json'%i in z.namelist() for i in B.values()) and any('/files/' in n for n in z.namelist()))
    S.stop();shutil.rmtree(S.b+'/data');os.makedirs(S.b+'/data');z.extractall(S.b+'/data');S.up();a=C(S);check('and the app starts again from it','Sunrise' in a.login('0722000001','prime-pass-1')[1] and 'Ann Sun' in a.raw('/b/%s/api/db'%SUN)[2])
    S.stop();open(S.b+'/data/b/%s/db.json'%ZUR,'w').write('{broken');[os.remove(S.b+'/data/b/%s/%s'%(ZUR,f)) for f in('db.prev.json',) if os.path.exists(S.b+'/data/b/%s/%s'%(ZUR,f))];shutil.rmtree(S.b+'/data/b/%s/backup'%ZUR,ignore_errors=True);S.up();z=C(S);check('a damaged building does not stop the rest','Zuri Flats could not be opened' in z.login('0733000001','zuri-pass-1')[1] and 'Sunrise' in C(S).login('0722000001','prime-pass-1')[1] and 'BUILDING NOT OPENED' in S.text() and C(S).login('0700000001','admin-pass-2026')[0]==200)
    S.stop();L=[l for l in S.text().split('\n') if 'Error on' in l and '/odd' not in l];check('no page failed on the way',not L,L);print(S.text()[-3000:] if L else '')
    print('ALL PASS' if ok else 'FAILED: '+'; '.join(FAILS))
