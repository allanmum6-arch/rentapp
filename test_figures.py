"""The same figure on every page: 30 made-up tenants, random payments, charges, deposits and move-outs, looked at across New Year. Run: python3 test_figures.py"""
import test_bomaly as T,random,re,datetime,sys
from playwright.sync_api import sync_playwright
check=T.check;S=T.Srv(9494,now='2026-09-01T09:00:00');W=T.seed(S);SUN=W.B['Sunrise'];U='http://127.0.0.1:9494';R=random.Random(int(sys.argv[1]) if len(sys.argv)>1 else 5)
D=lambda a,b:str(datetime.date.fromisoformat(a)+datetime.timedelta(days=R.randrange((datetime.date.fromisoformat(b)-datetime.date.fromisoformat(a)).days+1)))
api=lambda p,o:W.a.api(SUN,p,o);assert api('meta/settings' if 0 else 'db/meta/settings',{**S.db(SUN)['settings'],'waterRate':150,'elecRate':28.5,'garbage':200,'taxRate':7.5})[0]==200
n=0
for i in range(30):
    rent=R.choice([4500,5000,6500,7250]);mi=D('2026-09-01','2026-12-28');x={}
    if R.random()<.15:x['moveOut']=D('2026-12-29','2027-01-20') if R.random()<.5 else str(min(datetime.date(2026,12,28),datetime.date.fromisoformat(mi)+datetime.timedelta(days=40)))
    if R.random()<.2:x['opening']=R.randrange(500,9000,250)
    api('db/units/h%d'%i,{'label':'H%d'%i,'rent':rent,'wStart':0,'eStart':0});api('db/tenants/m%d'%i,{'name':'Tenant %d'%i,'phone':'07020%05d'%i,'unitId':'h%d'%i,'rent':rent,'deposit':0,'moveIn':mi,**x})
    for m in('2026-09','2026-10','2026-11','2026-12','2027-01'):
        if mi[:7]<=m<=(x.get('moveOut') or '9999')[:7] and R.random()<.8:n+=1;api('db/payments/p%d'%n,{'tenantId':'m%d'%i,'amount':R.choice([rent,rent,rent,rent//2,rent+1000,rent*2]),'date':max(mi,D(m+'-01',m+'-28')),'method':R.choice(['M-Pesa','Cash']),'rno':n,**({'dep':True,'forWhat':'Deposit'} if R.random()<.1 else {})})
        if mi[:7]<=m and R.random()<.3:n+=1;api('db/charges/c%d'%n,{'tenantId':'m%d'%i,'desc':'Something','amount':R.choice([300,450,-200,1250]),'date':max(mi,m+'-1%d'%R.randrange(10))})
for i in range(12):api('db/expenses/e%d'%i,{'cat':'Security','amount':R.randrange(500,5000,50),'date':D('2026-11-01','2027-01-28'),'note':''})
num=lambda s:float(re.sub(r'[^\d.]','',s) or 0);errs=[]
with sync_playwright() as pw:
    br=pw.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
    for cyc in('movein','calendar'):
        api('db/meta/settings',{**S.db(SUN)['settings'],'rentCycle':cyc,'dueDay':5})
        for now in('2026-12-10T10:00:00','2026-12-31T23:50:00','2027-01-01T00:10:00','2027-01-31T12:00:00','2027-02-01T08:00:00','2028-02-29T12:00:00'):
            S.now(now);W.a.login('0722000001','prime-pass-1');x=br.new_context(timezone_id='Africa/Nairobi',viewport={'width':1366,'height':900});x.add_cookies([{'name':k,'value':v,'url':U} for k,v in W.a.ck.items()]);p=x.new_page();p.on('pageerror',lambda e:errs.append(str(e)));p.clock.install(time=datetime.datetime.fromisoformat(now+'+03:00'))
            p.goto(U+'/b/'+SUN+'/admin');p.wait_for_selector('#nav');p.clock.run_for(2500);p.wait_for_timeout(500)
            app={r[0]:(num(r[1]),r[2]) for r in p.evaluate("[...document.querySelectorAll('.ht tr[id]')].filter(r=>r.cells[5].innerText!=='Vacant').map(r=>[r.cells[0].innerText,r.cells[4].innerText,r.cells[5].innerText])")}
            k=[num(z) for z in p.locator('.kpi b').all_inner_texts()]
            h=W.a.get('/')[1];row=re.search(r'>Sunrise</a>.*?</tr>',h,re.S)[0];rec=num(re.search(r'<td class="n ho">([\d,]+)</td>',row)[1])
            pp=W.a.get('/people')[1];web={}
            for r in re.findall(r'<tr><td><a href="/b/%s.*?</tr>'%SUN,pp,re.S):web[re.search(r'Sunrise ([\w]+) ·',r)[1]]=num(re.sub('<[^>]+>','',r.split('<td class="n">')[1]).replace('Paid','0'))
            st=W.a.get('/statement?owner='+W.grace+'&m='+now[:7])[1];left={}
            for r in re.findall(r'<tr><td><b>(\w+)</b>.*?</tr>',st.split('<h2>Sunrise</h2>')[1].split('</table>')[0],re.S):pass
            for m in re.finditer(r'<tr><td><b>(\w+)</b>(.*?)</tr>',st.split('<h2>Sunrise</h2>')[1].split('</table>')[0],re.S):
                c=re.findall(r'<td class="n">([^<]*)</td>',m[2])
                if m[1] in app:left.setdefault(m[1],[]).append(0 if 'ahead' in c[2] else num(c[2]))
            d1={u:(v[0],web.get(u)) for u,v in app.items() if abs(v[0]-web.get(u,-1))>1};d2={u:(v[0],left.get(u)) for u,v in app.items() if min((abs(v[0]-z) for z in left.get(u,[-9])),default=9)>1}
            check('%s %s: %d houses, Home and People agree'%(cyc,now,len(app)),not d1 and len(app)>10,d1);check('  and the owner’s statement',not d2,d2);check('  money received is the same on Home, all buildings and Rent',abs(k[0]-rec)<1,(k,rec))
            p.goto(U+'/b/'+SUN+'/admin#month');p.clock.run_for(1500);p.wait_for_timeout(300);s3=p.locator('.step >> nth=2').inner_text();check('  and in step 3',abs(num(re.search(r'KES ([\d,]+) of',s3)[1])-k[0])<1,(s3,k))
            t=p.locator('.sec + div + .list .item, .sec ~ .list >> nth=0').all_inner_texts();x.close()
    br.close()
check('no script errors',not errs,errs[:3]);bad=re.findall(r'Error on.*',S.text());check('no page failed',not bad,bad);S.stop();print('ALL PASS' if T.ok else T.FAILS)
