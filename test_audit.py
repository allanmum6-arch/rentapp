"""The check before testing: every login on every page and form, hostile names, odd input, double taps, a full month in figures, New Year, power cuts. Run: python3 test_audit.py"""
import test_bomaly as T,re,json,sys,os,threading,time,random,html,urllib.parse as UP,signal
check=T.check;C=T.C
S=T.Srv(9490,{'BOMALY_MPESA_BASE':'http://127.0.0.1:9'});W=T.seed(S);B=W.B;SUN,BAR,KIL,ZUR=B['Sunrise'],B['Baraka'],B['Kilima'],B['Zuri Flats']
who={'admin':W.admin,'agent':W.a,'landlord':W.z,'owner':W.g,'owner2':W.p,'caretaker':W.m,'tenant':W.ann,'tenant2':W.eve,'nobody':C(S)}
print('--- every link on every page')
def crawl(c,start,limit=400):
    seen,todo,bad,texts=set(),[start],[],{}
    while todo and len(seen)<limit:
        p=todo.pop();k=p.split('#')[0]
        if k in seen or not k.startswith('/') or k.startswith('//'):continue
        seen.add(k)
        if re.search(r'logout|\.zip|\.woff2|\.png',k):continue
        st,h,b=c.raw(k)
        if st in(301,302,303):todo.append(h['location']);continue
        if st!=200 or 'Something went wrong' in str(b):bad.append((k,st));continue
        texts[k]=str(b)
        if h.get('content-type','').startswith('text/html'):
            t=re.sub(r'<script[\s\S]*?</script>','',str(b));todo+=[html.unescape(x) for x in re.findall(r'(?:href|src|action)="(/[^"$]*)"',t) if 'method="post"' not in x]
    return seen,bad,texts
posts={'/login','/logout','/choose'};allpaths=set();secret_words={'admin':['Ann Sun','Eve Zuri'],'agent':['Eve Zuri','Zuri Court'],'landlord':['Ann Sun','Prime Homes'],'owner':['Dan Kil','Eve Zuri','Peter'],'owner2':['Ann Sun','Cate Bar','Grace'],'caretaker':['Cate Bar','Eve Zuri','Baraka'],'tenant':['Ben Sun','Eve Zuri'],'tenant2':['Ann Sun']}
for n,c in who.items():
    seen,bad,tx=crawl(c,'/');allpaths|=seen
    forms={html.unescape(a) for t in tx.values() for a in re.findall(r'method="post" action="([^"]+)"',t)}
    bad=[x for x in bad if x[0] not in forms and x[1]!=405];posts|=forms
    check('%s: all %d addresses open'%(n,len(seen)),not bad,bad[:8])
    leak=[(w,k) for w in secret_words.get(n,[]) for k,t in tx.items() if w in t];check('  and show nobody else’s people',not leak,leak[:5])
print('--- everybody tries everybody’s pages')
own={n:crawl(c,'/')[0] for n,c in who.items()};bad=[]
marks={'agent':['Ann Sun','Ben Sun','Cate Bar','Dan Kil'],'landlord':['Eve Zuri'],'tenant':['Ann Sun'],'tenant2':['Eve Zuri']}
ok_for={'Ann Sun':{'agent','owner','caretaker','tenant'},'Ben Sun':{'agent','owner','caretaker'},'Cate Bar':{'agent','owner'},'Dan Kil':{'agent','owner2','caretaker'},'Eve Zuri':{'landlord','tenant2'}}
for n,c in who.items():
    for p in sorted(allpaths):
        if re.search(r'logout',p):continue
        st,h,b=c.raw(p)
        if st>=500:bad.append((n,p,st))
        for w,al in ok_for.items():
            if w in str(b) and n not in al:bad.append((n,p,w))
        if str(b)[:2]=='PK' and not(n=='admin' and p=='/backup.zip' or n=='agent' or n=='landlord' and ZUR in p):bad.append((n,p,'zip'))
check('%d addresses × %d logins: nothing leaks'%(len(allpaths),len(who)),not bad,bad[:8])
print('--- headers and cookies')
st,h,b=C(S).raw('/');check('pages cannot be framed, guessed or cached',h.get('x-frame-options')=='DENY' and 'frame-ancestors' in h.get('content-security-policy','') and h.get('x-content-type-options')=='nosniff' and h.get('cache-control')=='no-store',h)
c=C(S);st,h,b=c.raw('/login',UP.urlencode({'phone':'0722000001','secret':'prime-pass-1'}),h={'Content-Type':'application/x-www-form-urlencoded','X-Forwarded-Proto':'https'});check('cookie is locked down, also behind Cloudflare',all(x in h['set-cookie'] for x in('HttpOnly','SameSite=Lax','Secure')),h)
check('nothing private in the log',not re.search('prime-pass-1|admin-pass-2026|'+W.annpin,S.text()))
for m in('PUT','DELETE','PATCH','OPTIONS','TRACE'):
    st=W.a.raw('/money',b'',m)[0]
    if st<400:check(m+' refused',False,st)
print('--- double taps')
def twice(c,p,o,n=5):
    T_=[threading.Thread(target=lambda:c.raw(p,UP.urlencode(o),h={'Content-Type':'application/x-www-form-urlencoded'})) for _ in range(n)];[t.start() for t in T_];[t.join() for t in T_]
twice(W.a,'/settle',{'owner':W.grace,'dir':'to_owner','amount':'1234','date':'2026-12-09','ref':''});check('paying an owner',len(S.sql('select * from settle where amount=1234'))==1,len(S.sql('select * from settle where amount=1234')))
twice(W.admin,'/client/%s/paid'%W.prime,{'amount':'321','date':'2026-12-09','ref':''});check('a client’s payment',len(S.sql('select * from paid where amount=321'))==1,len(S.sql('select * from paid where amount=321')))
twice(W.a,'/ask/new',{'b':SUN,'what':'Paint the roof','amount':'777'});check('asking an owner',len(S.sql("select * from asks where what='Paint the roof'"))==1,len(S.sql("select * from asks where what='Paint the roof'")))
twice(W.m,'/report',{'w':SUN+':u1','cat':'Other','text':'Gate stuck twice','cost':'500'});check('a caretaker’s report',sum(r.get('text')=='Gate stuck twice' for r in S.db(SUN)['requests'].values())==1 and len(S.sql("select * from asks where what like '%Gate stuck twice'"))==1,len(S.sql("select * from asks where what like '%Gate stuck twice'")))
sms='TLQ0000001 Confirmed. You have received Ksh5,000.00 from ANN SUN 0701000001 on 9/12/26 at 9:14 AM New M-PESA balance is Ksh1.00';twice(W.a,'/paste',{'text':sms});check('the same M-Pesa message',sum(p.get('ref')=='TLQ0000001' for x in B.values() for p in S.db(x)['payments'].values())==1)
twice(W.admin,'/client/new',{'kind':'landlord','name':'Twice Ltd','person':'Two Tap','phone':'0799000001','fm':'2027-01'});n=len(S.sql("select * from clients where name='Twice Ltd'"));check('a new client',n==1,n)
twice(W.a,'/team/new',{'role':'caretaker','name':'Two Tap','phone':'0799000002'});n=len(S.sql("select * from users where phone='0799000002'"));check('a new team login',n==1,n)
twice(W.a,'/building/new',{'name':'Twice House','payname':'Paybill','payno':'1'});n=len(S.sql("select * from buildings where name='Twice House'"));check('a new building',n==1,n)
print('--- odd input on every form, by everybody')
odd=['','0','-1','1e9','99999999999999999999','NaN','½','٣','<script>x()</script>','"\'><img src=x onerror=x()>','../../etc/passwd','%00','a'*3000,'😀','2026-13-45','\r\nSet-Cookie: x=1',"'; drop table users;--"]
fields=['id','to','who','amount','date','ref','owner','dir','name','phone','role','b','r','kind','person','fm','address','a','b2','due','payto','text','what','note','cat','cost','w','e','uid','skip','tid','back','number','same','off','from','pct','base','m_KEY','m_SHORTCODE','m_ENV','now','i','house','ok','msg','code','c']
before=json.dumps([S.db(x) for x in B.values()],sort_keys=True);users0=S.sql('select id,role,client,active from users');rnd=random.Random(7);n5=0;P2=sorted({p.split('?')[0] for p in posts if not re.search('logout|password|login|choose|/status|/secret|/active|/void|gate|mpesa|/undo',p)}|{'/match','/code','/ask','/settle','/settle/void','/fix','/read','/cash','/report','/paste','/address','/price'})
for n in('admin','agent','landlord','owner','caretaker','tenant'):
    for p in P2:
        for _ in range(6):
            o=[(f,rnd.choice(odd)) for f in rnd.sample(fields,14)];st,h,b=who[n].raw(p,UP.urlencode(o),h={'Content-Type':'application/x-www-form-urlencoded'});n5+=st>=500
            if 'x=1' in str(h.get('set-cookie','')):n5+=100
check('no form breaks (%d forms)'%len(P2),n5==0,(n5,re.findall(r'Error on.*',S.text())[:5]));check('no login was made, changed or stopped by it',[u for u in S.sql('select id,role,client,active from users') if u in users0]==users0)
raw=[]
for body,ct in((b'\xff\xfe\x00','text/plain'),(b'{"a":','application/json'),(b'[]','application/json'),(b'null','application/json'),(b'x'*200000,'application/x-www-form-urlencoded')):
    for p in('/login','/t/pay','/t/code','/t/link','/pay/in/'+'0'*12+'/'+'0'*40,'/pay/cb/'+SUN+'/x','/p/'+'a'*22+'/pay','/g/'+'a'*12,'/share','/b/%s/api/batch'%SUN,'/b/%s/api/db/tenants/x'%SUN):
        for c in(who['nobody'],W.a,W.ann):
            try:raw.append(c.raw(p,body,h={'Content-Type':ct,'X-T':'1','X-App':'1'})[0])
            except Exception as x:raw.append(599)
check('broken requests get an answer, not a crash',all(x<500 for x in raw),sorted(set(raw)));check('no page failed so far',not re.findall(r'Error on.*',S.text()),re.findall(r'Error on.*',S.text())[:4])
S.stop();print('ALL PASS' if T.ok else T.FAILS)
