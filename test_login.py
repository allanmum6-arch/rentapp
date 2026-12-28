"""Tenants getting in: how PINs are really typed and pasted, being locked out, and what the landlord sees. Run: python3 test_login.py"""
import test_bomaly as T,json,re
check=T.check;S=T.Srv(9612);W=T.seed(S);SUN=W.B['Sunrise'];F={'Content-Type':'application/x-www-form-urlencoded'};PH='0701000002'
W.a.raw('/b/%s/admin/pins'%SUN);pin=lambda t:json.load(open(S.b+'/data/b/'+SUN+'/pins.json'))[t];page=lambda:re.sub(r'\s+',' ',W.a.get('/b/%s/admin/pins'%SUN)[1])
row=lambda n:re.search(r'<tr><td>'+n+r'<br>.*?</form>',page())[0]
check('before the first login the page says so','Not used yet' in row('Ben Sun'),row('Ben Sun'));p=pin('tu2');inn=lambda ph,s,c=None:'House A2' in (c or T.C(S)).login(ph,s)[1]
for n,s in(('as it is',p),('with a space after it',p+' '),('with a line break',p+'\n'),('with a full stop',p+'.'),('split in two',p[:3]+' '+p[3:]),('with an invisible mark',p+'\u200e')):check('a PIN %s gets in'%n,inn(PH,s))
for ph in('+254701000002','254 701 000 002','0701-000-002','701000002'):check('phone typed as '+ph,inn(ph,p))
check('a wrong one does not',not any(inn(PH,s) for s in(p[:5],'१२३४५६','x'+p)));check('the landlord sees that a wrong PIN was tried','Wrong PIN tried' in row('Ben Sun'),row('Ben Sun'));check('then when he got in',inn(PH,p) and 'Last in' in row('Ben Sun') and 'Wrong' not in row('Ben Sun'))
c=T.C(S);r=[c.login(PH,'11111%d'%i)[0] for i in range(6)];check('locked after 5 wrong tries, and the page says so',r[-1]==429 and 'Too many wrong tries' in row('Ben Sun'),(r,row('Ben Sun')));check('the right PIN has to wait too',c.login(PH,p)[0]==429)
W.a.raw('/b/%s/admin/reset'%SUN,'id=tu2',h=F);page();q=pin('tu2');g=c.login(PH,q);check('a new PIN ends the wait at once',q!=p and 'House A2' in g[1],(p,q,g[0],re.sub(r'<style.*?</style>|<[^>]+>',' ',g[1])[-300:]));check('and the old one is dead',not inn(PH,p))
c=T.C(S);[c.login('0711000030','x%d'%i) for i in range(6)];u=S.sql("select id from users where name='Musa Kip'")[0]['id'];n=T.secret(W.a.post('/team/%s/secret'%u)[1]);check('the same for a caretaker, and a pasted PIN','Choose your own PIN' in c.login('0711000030',n+' ')[1])
T.C(S).login('0799888777','123456');b=W.admin.get('/log')[1];check('admin sees failed logins with the number mostly hidden','0799•••777' in b and 'number not saved, or no PIN yet' in b and '0701•••002' in b and '0701000002' not in b,b[-900:])
P=lambda **h:T.C(S).raw('/login','phone=%s&secret=%s'%(PH,q),h={**F,**h})[0];check('works when a proxy changes the address behind it',P(Host='localhost:8920',Origin='https://bomaly.medsuite.co.ke',**{'Sec-Fetch-Site':'same-origin'})==303);check('another website still cannot log anybody in',{P(Host='bomaly.medsuite.co.ke',Origin='https://evil.example',**{'Sec-Fetch-Site':'cross-site'}),P(Host='bomaly.medsuite.co.ke',Origin='https://evil.example'),P(Host='a.medsuite.co.ke',Origin='https://b.medsuite.co.ke',**{'Sec-Fetch-Site':'same-site'}),P(Host='a.b',Origin='null')}=={403})
bad=re.findall(r'Error on.*',S.text());check('no page failed',not bad,bad);S.stop()
print('--- the single rent app');import importlib.util,sys;sys.path.insert(0,'/home/claude/rentapp')
try:
    sp=importlib.util.spec_from_file_location('nine','/home/claude/rentapp/test_nine.py');N=importlib.util.module_from_spec(sp);sp.loader.exec_module(N)
except FileNotFoundError:N=None
if N:
    import http.client,urllib.parse as U
    R=N.Srv(9613,N.base(),dict(N.PINS));A=R.admin()[0]
    def req(m,p,b=None,h={}):
        k=http.client.HTTPConnection('127.0.0.1',9613);k.request(m,p,b,{**F,**h});x=k.getresponse();return x.status,x.read().decode('utf-8','replace')
    L=lambda s:req('POST','/login',U.urlencode({'phone':'0711000001','pin':s}))[0]
    check('pasted PIN with a space',L('111111 ')==303 and L('111 111')==303 and L('111112')==200 and L('१११')==200);[L('99999%d'%i) for i in range(6)];x=req('GET','/admin/pins',h={'Cookie':A})[1];check('locked, and shown to the landlord',L('111111')==429 and 'Too many wrong tries' in x,x[-900:])
    req('POST','/admin/reset','id=ann',{'Cookie':A});x=req('GET','/admin/pins',h={'Cookie':A})[1];n=re.search(r'0711000001<td><b>(\d{6})</b>',x)[1];check('a new PIN gets in at once',L(n)==303);R.stop()
print('ALL PASS' if T.ok else 'FAILED: '+'; '.join(T.FAILS))
