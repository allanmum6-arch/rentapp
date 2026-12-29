#!/usr/bin/env python3
"""Rent app server: landlord at /admin, tenants at /. Python standard library only."""
import json,os,re,time,secrets,hashlib,hmac,threading,shutil,datetime,html,base64,io,zipfile,gzip
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from urllib.parse import parse_qs,quote,unquote
import urllib.request,urllib.error
os.umask(0o077)   # the records are readable by this app only
ROOT=os.path.dirname(os.path.abspath(__file__));PORT=int(os.environ.get('PORT') or 8910)
# Records live in RENT_DATA when it is set (e.g. ~/rentapp-data), so updating or redeploying the app never touches them.
DATA=os.path.abspath(os.path.expanduser(os.environ.get('RENT_DATA') or ROOT+'/data'))
try:os.makedirs(DATA+'/files',exist_ok=True);os.makedirs(DATA+'/backup',exist_ok=True)
except OSError as e:raise SystemExit('Cannot use the records folder %s (%s). Set RENT_DATA to a folder the app can write to.'%(DATA,e))
try:os.chmod(DATA,0o700)
except OSError:pass
def claim_port():
    """After an update Homedroid can lose track of the older copy of this app, which keeps the port, so the new copy cannot start
    ("Address in use"). Stop that older copy and carry on. It counts as an older copy when it runs server.py on the same port, from
    the same folder or with the same records folder (two copies must never write the same records). Other programs are never touched."""
    import socket,signal
    def busy():
        k=socket.socket()
        try:k.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);k.bind(('0.0.0.0',PORT));return False
        except OSError:return True
        finally:k.close()
    if not busy():return
    me=os.path.realpath(__file__);mine=[];other=[]
    try:pids=[int(x) for x in os.listdir('/proc') if x.isdigit()]
    except OSError:pids=[]
    family={os.getpid()};up=os.getppid()   # whatever started this copy must not be stopped
    while up>0 and up not in family:
        family.add(up)
        try:up=int(open('/proc/%d/stat'%up).read().rsplit(')',1)[1].split()[1])
        except(OSError,ValueError,IndexError):break
    for pid in pids:
        if pid in family:continue
        try:
            args=[x.decode('utf-8','replace') for x in open('/proc/%d/cmdline'%pid,'rb').read().split(b'\0')]
            scr=[x for x in args[1:6] if x.endswith('server.py')]
            if not scr:continue
            cwd=os.readlink('/proc/%d/cwd'%pid).replace(' (deleted)','')
            try:env=dict(x.split('=',1) for x in open('/proc/%d/environ'%pid,'rb').read().decode('utf-8','replace').split('\0') if '=' in x)
            except OSError:env=None
            if env is not None and int(env.get('PORT') or 8910)!=PORT:continue
        except (OSError,ValueError):continue
        p=os.path.realpath(os.path.join(cwd,scr[0]));d=(env or {}).get('RENT_DATA') or os.path.dirname(p)+'/data'
        if d.startswith('~'):d=(env.get('HOME') or os.path.expanduser('~'))+d[1:]
        same=env is not None and os.path.realpath(os.path.join(cwd,d))==os.path.realpath(DATA)
        (mine if p==me or same else other).append((pid,p,d if env is not None else 'unknown'))
    if not mine:
        if other:
            raise SystemExit('Port %d is used by another copy of the rent app (process %d, %s), which keeps its records in %s. This copy uses %s. Restart the phone. If the message comes back, delete the other copy in Homedroid, then restart this one.'%(PORT,*other[0],DATA))
        raise SystemExit('Port %d is used by another program. Stop that program, or set PORT to a free port (for example 8911), then restart.'%PORT)
    if any(p!=me for _,p,_ in mine):
        # two deployments with the same records would keep stopping each other: after 3 times in 10 minutes, leave the other one running
        f=DATA+'/takeovers.json'
        try:T=[t for t in json.load(open(f)) if 0<=time.time()-t<600]
        except(OSError,ValueError,TypeError):T=[]
        if len(T)>=3:raise SystemExit('Homedroid has two deployments of the rent app with the same records, and they keep stopping each other. Delete the older one (%s), then restart this one.'%[p for _,p,_ in mine if p!=me][0])
        try:json.dump(T+[time.time()],open(f,'w'))
        except OSError:pass
    for pid,p,_ in mine:
        print('An older copy of the rent app (process %d, %s) still holds port %d. Stopping it.'%(pid,p,PORT),flush=True)
        try:os.kill(pid,signal.SIGTERM)
        except OSError:pass
    for i in range(60):
        time.sleep(.25)
        if not busy():print('Port %d is free again.'%PORT,flush=True);return
        if i==40:
            for pid,_,_ in mine:
                try:os.kill(pid,signal.SIGKILL)
                except OSError:pass
    raise SystemExit('Port %d is still busy. Restart the phone, then start the app again.'%PORT)
if __name__=='__main__':claim_port()   # before the records are read, so nothing the older copy saved is missed
COLS=['units','tenants','payments','charges','readings','expenses','notices','requests','inspections'];LOCK=threading.RLock();SESS={};FAIL={}
NOTE=['']   # shown to the landlord when something needed repair at start-up
def readj(path):
    with open(path) as f:return json.load(f)
def load(name,d):
    """Read a records file. If it was cut short (a power cut, a full phone), use the last good copy instead of refusing to start."""
    path=DATA+'/'+name;stem=name[:-5];there=os.path.exists(path)
    try:
        if there:return readj(path)
    except ValueError:shutil.copyfile(path,DATA+'/backup/damaged-%s-%s.json'%(stem,time.strftime('%Y%m%d-%H%M%S')))
    olds=[DATA+'/'+stem+'.prev.json']+sorted([DATA+'/backup/'+n for n in os.listdir(DATA+'/backup') if re.fullmatch(stem+r'-\d{4}-\d\d-\d\d\.json',n)],reverse=True)
    if there or name=='db.json' and os.path.exists(olds[0]):
        for o in olds:
            try:x=readj(o)
            except(OSError,ValueError):continue
            if name=='db.json' and not(isinstance(x,dict) and 'tenants' in x):continue
            when=datetime.datetime.fromtimestamp(os.path.getmtime(o)).strftime('%d %b %Y %H:%M')
            if name=='db.json':NOTE[0]='The records file was damaged, so the app opened the last good copy, from '+when+'. Check the latest payments.'
            print('%s was damaged. Using the last good copy, from %s.'%(name,when),flush=True)
            shutil.copyfile(o,path+'.tmp');os.replace(path+'.tmp',path);return x   # put it back at once
        if name=='db.json':raise SystemExit('The records file is damaged and there is no good copy in %s. Restore a backup: put its db.json there, then start again.'%DATA)
        print('%s was damaged and has no copy. Starting it again.'%name,flush=True)
    return d
def save(name,o):
    path=DATA+'/'+name
    with open(path+'.tmp','w') as f:json.dump(o,f);f.flush();os.fsync(f.fileno())
    if name in('db.json','pins.json') and os.path.exists(path):shutil.copyfile(path,path[:-5]+'.prev.json')
    os.replace(path+'.tmp',path)
DB=load('db.json',{})
for _c in COLS:DB.setdefault(_c,{})
DB.setdefault('settings',{});DB.setdefault('voided',{})
PINS=load('pins.json',{});ADMIN=load('admin.json',None);SEEN=load('seen.json',{});DEV=load('devices.json',{});SESS.update(load('sessions.json',{}))
TZ=datetime.timezone(datetime.timedelta(hours=float(os.environ.get('TZ_HOURS') or 3)))  # Kenya time
def now():return datetime.datetime.now(TZ)
def today():return now().date()
def hp(p,salt):return hashlib.pbkdf2_hmac('sha256',p.encode(),bytes.fromhex(salt),200000).hex()
BOOT=secrets.token_hex(4);REV=[0]   # changes with every save, so the landlord app only fetches records that changed
def commit():
    if os.path.exists(DATA+'/db.json') and not os.path.exists(DATA+'/backup/db-%s.json'%today()):
        for n in('db','pins'):
            if os.path.exists(DATA+'/'+n+'.json'):shutil.copyfile(DATA+'/'+n+'.json',DATA+'/backup/%s-%s.json'%(n,today()))
        prune()
    save('db.json',DB);REV[0]+=1
def prune():
    """Daily copies: keep the last 30 days, then the first of each month for a year. Copies made before a restore: keep 5."""
    B=DATA+'/backup';D=sorted({n[-15:-5] for n in os.listdir(B) if re.fullmatch(r'(db|pins)-\d{4}-\d\d-\d\d\.json',n)},reverse=True);firsts={}
    for d in D:firsts[d[:7]]=d
    keep=set(D[:30])|{firsts[m] for m in sorted(firsts,reverse=True)[:12]}
    for d in D:
        if d not in keep:
            for n in('db','pins'):
                try:os.remove(B+'/%s-%s.json'%(n,d))
                except OSError:pass
    for n in sorted([n for n in os.listdir(B) if n.startswith('before-restore-')],reverse=True)[5:]:shutil.rmtree(B+'/'+n,ignore_errors=True)
# ---- who is logged in: kept over restarts, only as a fingerprint of the cookie ----
DAY=86400
def skey(sid):return hashlib.sha256(sid.encode()).hexdigest()
def sess_save():
    for k in [k for k,x in SESS.items() if x[1]<time.time()]:SESS.pop(k,None)
    save('sessions.json',SESS)
def end_sessions(who,keep=''):
    for k in [k for k,x in SESS.items() if x[0]==who and k!=keep]:SESS.pop(k,None)
    sess_save()
# ---- history: what was changed in the landlord app, newest at the end ----
LOGF=DATA+'/log.jsonl'
def log(what,detail='',tid=''):
    try:
        if os.path.exists(LOGF) and os.path.getsize(LOGF)>3_000_000:os.replace(LOGF,DATA+'/log.old.jsonl')
        with open(LOGF,'a') as f:f.write(json.dumps({'at':now().isoformat(timespec='seconds'),'what':what,'detail':detail,'tid':tid})+'\n')
    except OSError as x:print('Could not write the history:',x,flush=True)
def log_lines():
    out=[]
    for f in(DATA+'/log.old.jsonl',LOGF):
        if os.path.exists(f):
            for l in open(f):
                try:out.append(json.loads(l))
                except ValueError:pass
    return out
LOGK={'payments':'amount date tenantId method ref forWhat dep','charges':'amount date tenantId desc','tenants':'name phone altPhone unitId rent deposit moveIn moveOut opening referredBy','units':'label rent garbage water elec',
    'readings':'wPrev wCur ePrev eCur wRate eRate gAmt','expenses':'amount date cat unitId','notices':'title body until','requests':'status','inspections':'status',
    'settings':'name phone landlord payName payNo dueDay rentCycle penaltyAmt penaltyGrace waterRate elecRate garbage taxRate streakReward streakMonths referReward notice'}
LOGN={'payments':'Payment','charges':'Charge','tenants':'Tenant','units':'House','readings':'Meter readings','expenses':'Expense','notices':'Announcement','requests':'Request','inspections':'Inspection'}
def log_name(c,i,o):
    t=DB['tenants'].get(o.get('tenantId') or '',{});who=t.get('name') or '';u=DB['units'].get(o.get('unitId') or '',{}).get('label','')
    if c=='payments':return ' · '.join(x for x in[rno(o),kes(num(o.get('amount'))),who] if x)
    if c=='charges':return ' · '.join(x for x in[str(o.get('desc') or ''),kes(num(o.get('amount'))),who] if x)
    if c=='tenants':return ' · '.join(x for x in[str(o.get('name') or ''),u] if x)
    if c=='readings':return ' · '.join(x for x in[u,ml(o['month']) if re.fullmatch(r'\d{4}-\d\d',str(o.get('month'))) else ''] if x)
    if c=='expenses':return str(o.get('cat') or '')+' · '+kes(num(o.get('amount')))
    if c=='requests':return ' · '.join(x for x in[KINDS.get(rkind(o),('','Request'))[1],who] if x)
    if c=='inspections':return ('Move-out' if o.get('kind')=='out' else 'Move-in')+' · '+who
    return str(o.get('label') or o.get('title') or '')
def log_val(k,x):
    if k=='tenantId' or k=='referredBy':return DB['tenants'].get(x or '',{}).get('name') or '(nobody)'
    if k=='unitId':return DB['units'].get(x or '',{}).get('label') or '(none)'
    return '(empty)' if x in(None,'') else str(x)[:60]
def log_change(c,i,old,new):
    o=new if new is not None else old
    if not isinstance(o,dict):return
    tid=i if c=='tenants' else str(o.get('tenantId') or '');nm=LOGN.get(c,'Settings')
    if new is None:return log(nm+' deleted',log_name(c,i,old),tid)
    if old is None:return log(nm+' added',log_name(c,i,new),tid)
    D=[k+': '+log_val(k,old.get(k))+' → '+log_val(k,new.get(k)) for k in LOGK[c].split() if (old.get(k) or '')!=(new.get(k) or '')]
    if D:log(nm+' changed',(log_name(c,i,new)+' · ' if c!='settings' else '')+', '.join(D),tid)
def log_page():
    L=log_lines()[-400:][::-1];V=sorted(DB['voided'].values(),key=lambda x:str(x.get('voidAt')),reverse=True)
    f=lambda x:datetime.datetime.fromisoformat(x).strftime('%d %b %Y %H:%M') if x else ''
    v=''.join('<tr><td>%s<td>%s<br>%s<td class=n>%s<td>%s<br><small>%s</small></tr>'%(E(rno(x)),E(DB['tenants'].get(x.get('tenantId') or '',{}).get('name') or '(deleted)'),dl(x.get('date')),money(num(x.get('amount'))),E(f(x.get('voidAt'))),E(x.get('why') or 'No reason given')) for x in V)
    r=''.join('<tr><td style="white-space:nowrap">%s<td><b>%s</b><br>%s</tr>'%(E(f(x.get('at'))),E(x.get('what')),E(x.get('detail'))) for x in L)
    return apage('History',('<h3>Cancelled payments</h3><table><tr><th>Receipt<th>Tenant<th class=n>KES<th>Cancelled</tr>'+v+'</table>' if v else '')
        +'<h3>Changes made in the landlord app</h3>'+('<table>'+r+'</table>' if r else '<p>Nothing yet. Changes show here from now on.</p>'),'more')
def next_rno():return max([int(num(ST().get('rnoMax')))]+[int(num(q.get('rno'))) for c in('payments','voided') for q in DB[c].values()])+1
def void_payment(i,why=''):
    """A cancelled payment leaves the accounts but stays on record, and its receipt number is never used again."""
    p=DB['payments'].pop(i,None)
    if p is None:return
    DB['settings']['rnoMax']=max(int(num(ST().get('rnoMax'))),int(num(p.get('rno'))))
    DB['voided'][i]={**p,'voidAt':now().isoformat(timespec='seconds'),'why':str(why or '')[:200]};log('Payment cancelled',log_name('payments',i,p)+(' · '+str(why)[:200] if why else ''),p.get('tenantId') or '')
def purge_tenant(tid):
    """Delete a tenant with everything about them: payments, requests, reports, documents, photos, PIN and history lines."""
    t=DB['tenants'].get(tid)
    if t is None:return
    F={d.get('asset') for d in t.get('docs') or []};u=unit_label(t)
    for r in DB['requests'].values():
        if r.get('tenantId')==tid:F|={r.get('photo')}|set(r.get('photos') or [])
    for i in DB['inspections'].values():
        if i.get('tenantId')==tid:
            for v in [i]+list(i.get('history') or []):
                for it in v.get('items') or []:F|=set(it.get('photos') or [])
    for k,r in DB['readings'].items():
        if rd_owner(k,r)==tid:F|={r.pop('wPhoto',''),r.pop('ePhoto','')};r['tenantId']=tid
    for c in('payments','voided','charges','requests','inspections'):
        for k in [k for k,x in DB[c].items() if x.get('tenantId')==tid]:DB[c].pop(k)
    DB['tenants'].pop(tid)
    for x in DB['tenants'].values():
        if x.get('referredBy')==tid:x['referredBy']=''
    for k in [k for k,e in STK.items() if e.get('tid')==tid]:STK.pop(k)
    PINS.pop(tid,None);SEEN.pop(tid,None);end_sessions(tid);save('pins.json',PINS);save('seen.json',SEEN);save('stk.json',STK)
    left=json.dumps(DB)
    for f in F-{None,''}:
        if re.fullmatch(r'\w+',str(f)) and f not in left and os.path.exists(DATA+'/files/'+f):os.remove(DATA+'/files/'+f)
    L=[x for x in log_lines() if x.get('tid')!=tid]
    with open(LOGF+'.tmp','w') as f:f.writelines(json.dumps(x)+'\n' for x in L)
    os.replace(LOGF+'.tmp',LOGF)
    if os.path.exists(DATA+'/log.old.jsonl'):os.remove(DATA+'/log.old.jsonl')
    log('Tenant deleted','House '+u if u else '')
def db_write(c,i,o,why=''):
    """One change from the landlord app (o=None deletes). The caller saves."""
    old=json.loads(json.dumps(DB[c].get(i)))
    if o is None:
        if c=='payments':return void_payment(i,why)
        if c=='tenants':return purge_tenant(i)
        DB[c].pop(i,None)
        if old is not None:log_change(c,i,old,None)
        return
    if c=='payments':
        n=int(num(o.get('rno')))
        if n and any(int(num(q.get('rno')))==n for c2 in('payments','voided') for k,q in DB[c2].items() if k!=i) or not n:o['rno']=next_rno()   # two phones picked the same number
        DB['settings']['rnoMax']=max(int(num(ST().get('rnoMax'))),int(num(o['rno'])))
    DB[c][i]=keep_answers(c,i,o);log_change(c,i,old,DB[c][i])
def p9(s):return re.sub(r'\D','',str(s or ''))[-9:]
def num(v):
    try:return float(str(v).replace(',',''))
    except ValueError:return 0.0
E=lambda s:html.escape(str(s if s is not None else ''))
# ---- formatting ----
def money(n):return '{:,.0f}'.format(n)
def kes(n):return 'KES '+money(n)
def m2(n):return '{:,.2f}'.format(n)
def dl(d):
    try:x=datetime.date.fromisoformat(str(d)[:10]);return '%d %s'%(x.day,x.strftime('%b %Y'))
    except ValueError:return str(d or '')
def ml(m):y,mo=map(int,m.split('-'));return datetime.date(y,mo,1).strftime('%B %Y')
def mshort(m):y,mo=map(int,m.split('-'));return datetime.date(y,mo,1).strftime('%b')
def nxt(m):
    y,mo=map(int,m.split('-'));return '%d-%02d'%(y+(mo==12),mo%12+1)
def prevm(m):
    y,mo=map(int,m.split('-'));return '%d-%02d'%(y-(mo==1),12 if mo==1 else mo-1)
def ordinal(n):return '%d%s'%(n,'th' if 10<=n%100<=20 else {1:'st',2:'nd',3:'rd'}.get(n%10,'th'))
ONES=['','One','Two','Three','Four','Five','Six','Seven','Eight','Nine','Ten','Eleven','Twelve','Thirteen','Fourteen','Fifteen','Sixteen','Seventeen','Eighteen','Nineteen']
TENS=['','','Twenty','Thirty','Forty','Fifty','Sixty','Seventy','Eighty','Ninety']
def _h(x):
    r=''
    if x>=100:
        r+=ONES[x//100]+' Hundred';x%=100
        if x:r+=' and '
    if x>=20:
        r+=TENS[x//10]
        if x%10:r+='-'+ONES[x%10]
    elif x:r+=ONES[x]
    return r
def words(n):
    n=int(abs(n))
    if n==0:return 'Zero'
    out=[]
    for v,nm in((10**9,'Billion'),(10**6,'Million'),(1000,'Thousand')):
        if n>=v:out.append(_h(n//v)+' '+nm);n%=v
    if n:out.append(('and ' if out and n<100 else '')+_h(n))
    return ' '.join(out)
def amt_words(a):
    sh=int(a);c=int(round((a-sh)*100))
    return 'Kenya Shillings '+words(sh)+(' and '+words(c)+' Cents' if c else '')+' Only'
# ---- tenant accounts (same rules as the app) ----
def ST():return DB['settings']
def rent_for(t,m):
    h=sorted([x for x in t.get('rentHistory',[]) if x['from']<=m],key=lambda x:x['from'])
    return num(h[-1]['rent'] if h else t.get('rent'))
def bymovein():return ST().get('rentCycle')!='calendar'
def rent_day(t):
    if bymovein() and t.get('moveIn'):
        try:return min(28,int(t['moveIn'][8:10]) or 1)
        except ValueError:return 1
    return 1
def due_day(t):return rent_day(t) if bymovein() else min(28,int(num(ST().get('dueDay')) or 5))
def due_date(t,m):return '%s-%02d'%(m,due_day(t))
def unit_label(t):return DB['units'].get(t.get('unitId'),{}).get('label','')
def ledger(tid):
    t=DB['tenants'][tid];cur=today().strftime('%Y-%m');end=cur+'-31';mi=t.get('moveIn')
    if not mi:return []
    day=rent_day(t);R=[]
    if num(t.get('opening')) and mi<=end:R.append(dict(date=mi,o=0,kind='arrears',desc='Arrears brought in',dr=num(t['opening']),cr=0))
    last=min((t.get('moveOut') or cur)[:7],cur);m=mi[:7]
    while m<=last:
        first=m==mi[:7];y,mo=map(int,m.split('-'));label='Rent '+datetime.date(y,mo,1).strftime('%B %Y')
        if day>1:
            a=datetime.date(y,mo,int(mi[8:10]) if first else day);ny,nm=map(int,nxt(m).split('-'));b=datetime.date(ny,nm,day-1)
            label='Rent %d %s - %d %s %d'%(a.day,a.strftime('%b'),b.day,b.strftime('%b'),b.year)
        rd=mi if first else '%s-%02d'%(m,day)
        if first or not t.get('moveOut') or rd<t['moveOut']:R.append(dict(date=rd,o=1,kind='rent',desc=label,dr=rent_for(t,m),cr=0))
        m=nxt(m)
    for cid,c in DB['charges'].items():
        if c.get('tenantId')==tid and c.get('date','')<=end:R.append(dict(date=c['date'],o=2,kind='charge',desc=c.get('desc') or 'Charge',dr=num(c.get('amount')),cr=0,id=cid,auto=c.get('auto',''),on=c.get('on')))
    for pid,p in DB['payments'].items():
        if p.get('tenantId')==tid and not p.get('dep') and p.get('date','')<=end:R.append(dict(date=p['date'],o=3,kind='pay',desc='Payment',dr=0,cr=num(p.get('amount')),id=pid))
    R.sort(key=lambda r:(r['date'],r['o']));bal=0
    for r in R:bal+=r['dr']-r['cr'];r['bal']=bal
    return R
def bill(tid,m,L=None):
    L=ledger(tid) if L is None else L;start=m+'-01'
    bf=sum(r['dr']-r['cr'] for r in L if r['date']<start)
    items=sorted([r for r in L if r['date'][:7]==m and r['dr']],key=lambda r:r['o'])
    pays=[r for r in L if r['date'][:7]==m and r['cr']]
    total=bf+sum(r['dr'] for r in items);paid=sum(r['cr'] for r in pays)
    return dict(m=m,bf=bf,items=items,pays=pays,total=total,paid=paid,due=total-paid)
def owed_now(tid,L=None):
    """What the tenant should have paid by today: nothing that is only due later this month."""
    L=ledger(tid) if L is None else L;d=str(today());uid=DB['tenants'][tid].get('unitId')
    return sum(r['dr'] for r in L if r['dr'] and known_on(r,uid)<=d)-sum(r['cr'] for r in L if r['date']<=d)
def gone(t):
    mo=pdate(t.get('moveOut'));return mo is not None and mo<=today()
def status(b):
    if b['due']<=0:return ('Paid','ok') if round(b['due'])==0 else ('In credit','ok')
    return ('Partly paid','warn') if b['paid']>0 else ('Not paid','bad')
def rd_owner(key,r):
    """Whose meter reading this is. Older records name no tenant; the bill made from them does."""
    if r.get('tenantId'):return r['tenantId']
    return next((DB['charges'][k+key].get('tenantId') for k in('w_','e_','g_') if k+key in DB['charges']),None)
def reading(uid,m,tid=None):
    k='%s_%s'%(uid,m);b=DB['readings'].get(k) or {}
    if not tid:return b
    own=DB['readings'].get(k+'_'+tid)
    if own:return own
    return b if b and rd_owner(k,b) in(None,tid) else {}
def unit_used(uid,m,k):
    V=[v for v in (used(r,k) for r in DB['readings'].values() if r.get('unitId')==uid and r.get('month')==m) if v is not None]
    return sum(V) if V else None
def used(r,k):
    p,c=r.get(k+'Prev'),r.get(k+'Cur')
    if p in(None,'') or c in(None,''):return None
    try:u=float(c)-float(p)
    except ValueError:return None
    return u if u>=0 else None
def active_notices():
    d=str(today());N=[n for n in DB['notices'].values() if not n.get('until') or n['until']>=d]
    return sorted(N,key=lambda n:(n.get('date',''),n.get('created',0)),reverse=True)
def rno(p):return 'R%05d'%int(num(p.get('rno'))) if p.get('rno') else '—'
# ---- landlord pages (unchanged look) ----
CSS="<meta name=viewport content='width=device-width,initial-scale=1'><style>:root{color-scheme:light dark}body{font:15px system-ui;max-width:640px;margin:auto;padding:16px}input,button,.btn{font:inherit;padding:10px;border-radius:8px;border:1px solid #8886;box-sizing:border-box}input{width:100%;margin:6px 0}button,.btn{background:#1d7a4b;color:#fff;text-decoration:none;display:inline-block}table{width:100%;border-collapse:collapse;font-size:13px}td,th{padding:6px 3px;border-bottom:1px solid #8884;text-align:left}.n{text-align:right}h2{margin:4px 0}</style>"
def page(body):return '<!doctype html><meta charset=utf-8><title>Tenant accounts</title>'+CSS+body
def apage(title,body,tab):
    """A landlord page made by the server, with the same header and menu as the app."""
    h=open(ROOT+'/app.html',encoding='utf-8').read();css=re.search(r'<style>.*?</style>',h,re.S)[0];nav=re.search(r'<nav id="nav">.*?</nav>',h,re.S)[0].replace('href="#','href="/admin#').replace('data-v="'+tab+'"','data-v="'+tab+'" class="on" aria-current="page"').replace('class="on" aria-current="page" class="wonly"','class="on wonly"')
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><title>'+E(title)+'</title>'+css
        +'<style>.pg h2{font-size:22px;text-transform:none;letter-spacing:-.01em;color:var(--ink);margin:2px 2px 6px;font-weight:700}.pg h3{font-size:15px;margin:20px 2px 8px}.pg table{font-size:14px;background:var(--card);border-radius:var(--r);overflow:hidden}.pg td,.pg th{padding:11px 10px;overflow-wrap:anywhere}.pg tr:last-child td{border-bottom:0}.pg td .btn{min-height:44px;white-space:nowrap}.pg td form{margin:0}.pin td:first-child{overflow-wrap:normal}.pin td:has(.btn),.pin td b{white-space:nowrap}.pg td:has(.btn){padding-left:4px;padding-right:6px;width:1%}@media(max-width:699px){table.pin,.pin tbody{display:block}.pin tr{display:grid;grid-template-columns:1fr auto auto;gap:6px 8px;align-items:center;padding:12px 14px;border-bottom:1px solid var(--line)}.pin tr:last-child{border-bottom:0}.pg .pin td{padding:0;border:0;width:auto}.pin td:first-child{grid-column:1/-1;font-weight:600;overflow-wrap:anywhere}}.pg .back{display:inline-flex;align-items:center;min-height:44px;font-weight:600;text-decoration:none}</style></head>'
        '<body><header><div><h1 id="bizName">'+E(ST().get('name') or 'Rent Collection')+'</h1><div class="sub">'+E(now().strftime('%A, ')+dl(str(today())))+'</div></div></header><main id="main" class="pg"><a class="back" href="/admin#'+tab+'">‹ Back</a><h2>'+E(title)+'</h2>'+body+'</main>'+nav+'</body></html>')
def weak_pin(p,phone=''):
    """Too short or easy to guess: 111111, 123456, 121212, 123123, 111222, or part of their phone number."""
    if not re.fullmatch(r'\d{6}',p):return True
    d=[int(x) for x in p];st={(b-a)%10 for a,b in zip(d,d[1:])}
    return len(set(p))<3 or st<={1} or st<={9} or p[:3]==p[3:] or p[:2]*3==p or p in re.sub(r'\D','',str(phone or ''))
def pins_page():
    out=''
    for tid,t in sorted(DB['tenants'].items(),key=lambda x:x[1].get('name','')):
        if t.get('moveOut'):continue
        if tid not in PINS:
            x=''
            while weak_pin(x,t.get('phone')):x='%06d'%secrets.randbelow(10**6)
            PINS[tid]=x
        own=isinstance(PINS[tid],dict);sent=own and PINS[tid].get('i')
        msg=quote(f"Hello {t['name'].split()[0]},\nSee your rent account here (on our Wi-Fi):\n{portal_url()}\n\nLog in with this phone number and "+("the PIN I sent you before." if sent else "the PIN you chose." if own else f"PIN {PINS[tid]}")+f"\n\n{ST().get('name') or ''}")
        ask=E("Make a new PIN for "+(t.get('name') or 'this tenant').replace("'","’")+"? The old one stops working.")
        out+=f"<tr><td>{E(t['name'])}<br>{E(t.get('phone'))}<td>"+("<i>In use, hidden</i>" if sent else "<i>Chosen by tenant</i>" if own else f"<b>{PINS[tid]}</b>")+(f"<br><small class=muted>{E(login_state(tid))}</small>" if login_state(tid) else "" if own else "<br><small class=muted>Not used yet</small>")+f"<td><a class='btn sm p' target=_blank rel=noopener href='https://wa.me/254{p9(t.get('phone'))}?text={msg}'>Send</a><td><form method=post action=/admin/reset onsubmit=\"return confirm('{ask}')\"><input type=hidden name=id value='{E(tid)}'><button class='btn sm'>New</button></form>"
    save('pins.json',PINS)
    return apage('Tenant PINs','<p class="small muted" style="margin:0 2px 12px">A PIN is hidden once the tenant has logged in with it. If they forget it, tap New: that also logs out their phones and ends the wait after too many wrong tries. A tenant you have just added gets a PIN here: tap Send.</p>'+(f'<table class="pin">{out}</table>' if out else '<div class="card">No tenants yet.</div>')+'<h3>M-Pesa</h3>'+mp_admin(),'people')
LAN_RE=r'http://(192\.168\.|10\.|172\.(1[6-9]|2\d|3[01])\.)[\d.]+(:\d+)?'
PORTAL=[(lambda f:open(f).read().strip() if os.path.exists(f) else '')(DATA+'/portal.txt')]
if not re.fullmatch(LAN_RE,PORTAL[0]):PORTAL[0]=''
def lan_url():
    """This phone's own address on the house Wi-Fi."""
    import socket
    k=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    try:k.connect(('192.168.1.1',9));ip=k.getsockname()[0]
    except OSError:ip=''
    finally:k.close()
    return 'http://%s:%d'%(ip,PORT) if ip and not ip.startswith(('127.','0.')) else ''
REMOTE=(os.environ.get('RENT_REMOTE_URL') or '').strip().rstrip('/')  # e.g. https://rent.medsuite.co.ke (Cloudflare Tunnel + Access), for the landlord only
def portal_url():return (os.environ.get('RENT_PORTAL_URL') or PORTAL[0] or lan_url()).rstrip('/')
def admin_url():return (REMOTE or portal_url())+'/admin'
def remember_portal(host):
    """Only called for the logged-in landlord: anyone else could claim any address."""
    if re.fullmatch(LAN_RE,'http://'+host) and PORTAL[0]!='http://'+host:
        PORTAL[0]='http://'+host
        try:
            with open(DATA+'/portal.txt','w') as f:f.write(PORTAL[0])
        except OSError:pass
# ---- tenant portal: look ----
TCSS="""
@font-face{font-family:Onest;src:url(/onest.woff2) format('woff2');font-weight:100 900;font-display:swap}
@font-face{font-family:Bricolage;src:url(/bricolage.woff2) format('woff2');font-weight:200 800;font-display:swap}
:root{--bg:#eff4f1;--card:#fff;--ink:#10211a;--mute:#52635a;--line:#dde5e0;--pri:#0f7a4c;--soft:#e2f4ea;--amber:#9a5600;--amber-bg:#fff0d6;--red:#b42318;--red-bg:#fde4e2;--blue:#1f5fcf;--blue-bg:#e2ecff;--violet:#6a3dcc;--violet-bg:#ede5ff;--grey-bg:#eef1ef;--on-pri:#fff;--shadow:0 1px 2px rgba(15,40,28,.05),0 8px 24px rgba(15,40,28,.07)}
@media (prefers-color-scheme:dark){:root{--bg:#0c1310;--card:#151f1a;--ink:#e7eee9;--mute:#9aa9a0;--line:#24312a;--pri:#2fae76;--soft:#173326;--amber:#f3b44f;--amber-bg:#342610;--red:#ff8b80;--red-bg:#3b1715;--blue:#8fb6ff;--blue-bg:#15233f;--violet:#c2a6ff;--violet-bg:#271c42;--grey-bg:#1c2621;--on-pri:#04261a;--shadow:none}}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 Onest,system-ui,-apple-system,"Segoe UI",Roboto,Ubuntu,sans-serif;padding-bottom:calc(88px + env(safe-area-inset-bottom))}
body.plain{padding-bottom:0}
a{color:var(--pri)}
.top{background:#0d3526;color:#fff;padding:20px 20px 72px;position:relative;overflow:hidden}
.top::before,.top::after{content:"";position:absolute;border-radius:50%;background:#174634;pointer-events:none}
.top::before{width:240px;height:240px;right:-70px;top:-110px}.top::after{width:150px;height:150px;left:-50px;bottom:-80px}
.top .biz{font-size:13px;font-weight:600;opacity:.9;letter-spacing:.02em;max-width:calc(100% - 64px)}
.top h1{margin:4px 0 0;font:700 26px/1.2 Bricolage,Onest,sans-serif;letter-spacing:-.02em;position:relative;max-width:calc(100% - 64px)}
.top .chip{display:inline-flex;align-items:center;gap:6px;margin-top:10px;background:rgba(255,255,255,.17);border-radius:99px;padding:5px 11px;font-size:13px;font-weight:700}
.top .avatar{position:absolute;right:18px;top:18px;width:46px;height:46px;border-radius:50%;background:#ffd25e;color:#10211a;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:17px;z-index:1}
.top .back{display:inline-flex;align-items:center;gap:4px;color:#fff;text-decoration:none;font-weight:700;font-size:14px;margin:-4px 0 6px -4px;padding:4px}
main{position:relative;max-width:640px;margin:-52px auto 0;padding:0 14px}
.card{background:var(--card);border:1px solid var(--line);border-radius:20px;padding:16px;margin-bottom:12px;box-shadow:var(--shadow);animation:up .5s both}
.col>.card{animation-delay:.12s}main>.card:nth-of-type(2){animation-delay:.06s}main>.card:nth-of-type(3){animation-delay:.12s}main>.card:nth-of-type(4){animation-delay:.18s}main>.card:nth-of-type(5){animation-delay:.24s}main>.card:nth-of-type(n+6){animation-delay:.3s}
@keyframes up{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:none}}
.h{display:flex;align-items:center;gap:8px;font-weight:800;font-size:15.5px;margin:0 0 10px}
.h .more{margin-left:auto;font-size:13px;font-weight:800;text-decoration:none;white-space:nowrap}
.row{display:flex;align-items:center;justify-content:space-between;gap:10px}
.sub{font-size:12.5px;color:var(--mute)}
.big{font-size:34px;font-weight:800;letter-spacing:-.02em;line-height:1.15;margin-top:6px}
.pill{display:inline-flex;align-items:center;gap:5px;font-size:12px;font-weight:800;padding:4px 10px;border-radius:99px;white-space:nowrap}
.ok{background:var(--soft);color:var(--pri)}.warn{background:var(--amber-bg);color:var(--amber)}.bad{background:var(--red-bg);color:var(--red)}.info{background:var(--blue-bg);color:var(--blue)}.vio{background:var(--violet-bg);color:var(--violet)}.grey{background:var(--grey-bg);color:var(--mute)}
.ic{width:38px;height:38px;border-radius:12px;display:flex;align-items:center;justify-content:center;flex:none}
.bar{height:10px;background:var(--grey-bg);border-radius:99px;overflow:hidden;margin:14px 0 6px}
.bar i{display:block;height:100%;width:0;border-radius:99px;background:var(--pri);transition:width 1.1s cubic-bezier(.2,.8,.2,1) .25s}
.bar.warn i{background:var(--amber)}.bar.bad i{background:var(--red)}.bar.info i{background:var(--blue)}
.late{margin-top:10px;padding:9px 11px;border-radius:12px;font-size:13px;font-weight:700}
.li{display:flex;align-items:center;gap:12px;padding:10px 0;border-bottom:1px dashed var(--line);color:inherit;text-decoration:none}
.li:last-child{border-bottom:0}.li .grow{flex:1;min-width:0}.li b{white-space:nowrap}
.li.tot{border-top:2px solid var(--ink);border-bottom:0;margin-top:4px;font-size:17px;font-weight:800}
.chev{color:var(--mute)}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:44px;padding:10px 16px;border-radius:14px;border:0;background:var(--pri);color:var(--on-pri);font:inherit;font-weight:800;text-decoration:none;cursor:pointer}
.btn:disabled{opacity:.6}
.btn.ghost{background:var(--soft);color:var(--pri)}.btn.wa{background:#25d366;color:#05230f}.btn.out{background:var(--red-bg);color:var(--red)}.btn.full{width:100%}
.btn.sm{min-height:36px;padding:6px 12px;font-size:13.5px;border-radius:11px}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0 0}
.chip{border:1.5px solid var(--line);background:var(--card);color:var(--ink);border-radius:99px;padding:8px 13px;font:inherit;font-weight:700;font-size:13.5px;cursor:pointer}
.chip.on{border-color:var(--pri);background:var(--soft);color:var(--pri)}
.streak{display:flex;align-items:center;gap:12px}.flame{font-size:30px;line-height:1}
.dots{display:flex;gap:6px;margin-top:12px}.dots i{flex:1;height:8px;border-radius:99px;background:var(--line)}.dots i.on{background:var(--pri)}
.fixq{margin-top:12px;padding:12px;border-radius:14px;background:var(--soft)}
.rules{margin:0;padding-left:22px;display:grid;gap:6px}
.meters{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:10px}.meters a{display:block;text-decoration:none;color:var(--ink);font-size:13px;font-weight:700}
.meters img{width:100%;aspect-ratio:4/3;object-fit:cover;border-radius:12px;display:block;margin-bottom:4px;background:var(--line)}
.usenote{font-size:13.5px;color:var(--mute);margin:8px 0 6px;display:grid;gap:3px}.usenote b{color:var(--ink)}
.wfrow{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 0;border-top:1px solid var(--line)}.h+.wfrow{border-top:0;padding-top:2px}
.wfv{font-weight:800;font-size:17px;word-break:break-all;font-family:ui-monospace,SFMono-Regular,Menlo,monospace}
.btns{display:flex;gap:8px;flex-wrap:wrap}.btns>*{flex:1}
.paybox{display:flex;align-items:center;justify-content:space-between;gap:10px;background:var(--soft);border-radius:16px;padding:12px 14px}
.paybox .no{font-family:ui-monospace,Menlo,Consolas,"Roboto Mono",monospace;font-size:22px;font-weight:800;letter-spacing:.04em}
.flow{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin-top:12px;font-size:12.5px;font-weight:700}
.flow span{background:var(--grey-bg);border-radius:8px;padding:5px 8px}.flow i{font-style:normal;color:var(--mute)}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
.stat{background:var(--grey-bg);border-radius:14px;padding:10px}.stat .k{font-size:11.5px;color:var(--mute);font-weight:700}.stat .v{font-size:16px;font-weight:800;margin-top:2px}
.chart{display:flex;align-items:flex-end;gap:8px;height:128px;padding-top:4px}
.chart>div{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;height:100%;gap:4px;font-size:11px;color:var(--mute)}
.chart b{display:block;width:100%;max-width:30px;border-radius:8px 8px 4px 4px;transform-origin:bottom;animation:grow .9s cubic-bezier(.2,.8,.2,1) .2s both}
.chart b.blue{background:var(--blue)}.chart b.amber{background:var(--amber)}.chart .v{font-weight:800;color:var(--ink)}
@keyframes grow{from{transform:scaleY(0)}to{transform:scaleY(1)}}
.notice{background:var(--violet-bg);border-color:transparent}.notice .h{color:var(--violet)}
.empty{text-align:center;color:var(--mute);padding:16px 8px}
.kv{display:grid;grid-template-columns:auto 1fr;gap:10px 16px;font-size:14.5px}.kv>span:nth-child(odd){color:var(--mute)}.kv>span:nth-child(even){font-weight:700}
.tabs{position:fixed;left:0;right:0;bottom:0;z-index:5;display:flex;gap:2px;background:var(--card);border-top:1px solid var(--line);padding:6px 6px calc(8px + env(safe-area-inset-bottom))}
.apps{display:grid;grid-template-columns:repeat(4,1fr);gap:14px 6px}.apps a{display:flex;flex-direction:column;align-items:center;gap:6px;color:var(--ink);text-decoration:none;font-size:12px;font-weight:700;text-align:center;line-height:1.25;overflow-wrap:anywhere}
.apps i{width:52px;height:52px;border-radius:16px;display:grid;place-items:center;font-style:normal}.apps a:active i{transform:scale(.94)}.apps .off{font-size:11px;color:var(--pri);font-weight:700}
.loc .grow{flex:1;min-width:0;overflow-wrap:anywhere}.loc{display:flex;align-items:center;gap:10px;padding:10px 0;border-top:1px solid var(--line)}.loc .rb{width:44px;height:44px;flex:none;border-radius:14px;display:grid;place-items:center;text-decoration:none}
.tabs a{flex:1;display:flex;flex-direction:column;align-items:center;gap:3px;padding:6px 0;color:var(--mute);text-decoration:none;font-size:11px;font-weight:700;border-radius:12px}
.tabs a.on{color:var(--pri);background:var(--soft)}
.cats{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-bottom:10px}
.cats input{position:absolute;opacity:0;width:1px;height:1px}
.cats label{display:flex;flex-direction:column;align-items:center;gap:6px;padding:10px 4px;border:1.5px solid var(--line);border-radius:14px;font-size:12px;font-weight:700;text-align:center;cursor:pointer;min-height:72px;justify-content:center}
.cats input:checked+label{border-color:var(--pri);background:var(--soft);color:var(--pri)}
.cats input:focus-visible+label{outline:2px solid var(--pri);outline-offset:2px}
textarea,select,input[type=tel],input[type=password],input[type=text],input[type=date]{width:100%;font:inherit;color:inherit;background:var(--bg);border:1.5px solid var(--line);border-radius:14px;padding:12px}
textarea:focus,input:focus{outline:none;border-color:var(--pri)}
label.f{display:block;font-size:13px;font-weight:700;color:var(--mute);margin:10px 0 4px}
.photo{display:flex;align-items:center;gap:10px;margin:10px 0;padding:12px;border:1.5px dashed var(--line);border-radius:14px;cursor:pointer;color:var(--mute);font-weight:700}
.photo img{width:56px;height:56px;object-fit:cover;border-radius:10px}
.tl{margin:10px 0 0 6px;padding:0 0 0 16px;border-left:2px solid var(--line)}
.tl div{position:relative;font-size:13px;margin-bottom:8px}
.tl div::before{content:"";position:absolute;left:-23px;top:4px;width:12px;height:12px;border-radius:50%;background:var(--pri);border:2px solid var(--card)}
.thumb{display:block;margin-top:10px;max-width:100%;max-height:220px;border-radius:12px}
.washeet{position:fixed;left:0;right:0;bottom:0;z-index:10;padding:12px 12px calc(12px + env(safe-area-inset-bottom));background:linear-gradient(transparent,rgba(0,0,0,.35))}.washeet .card{max-width:520px;margin:0 auto}
.wahint{display:flex;align-items:center;gap:6px;margin-top:10px}
.toast{position:fixed;left:50%;bottom:100px;transform:translateX(-50%);background:var(--ink);color:var(--bg);padding:10px 16px;border-radius:12px;font-weight:700;z-index:9;max-width:90vw}
.login{min-height:100vh;min-height:100dvh;display:flex;align-items:center;justify-content:center;padding:20px;background:#0d3526}
.gate{flex-direction:column;position:relative;overflow:hidden}.gate .scene{width:100%;max-width:380px;text-align:center;color:#fff}.gate .nm{font:700 30px/1.1 Bricolage,Onest,sans-serif;letter-spacing:-.02em;overflow-wrap:anywhere;margin-bottom:14px}.gate .scene svg{display:block;width:100%;height:auto;max-height:30vh}.gate .card{position:relative;border:0;border-radius:22px;padding:20px;margin:0;box-shadow:none;animation:none}.gate .btn.full{min-height:50px;font-size:16px}
.gate h1{margin:0 0 12px;font:700 24px/1.2 Bricolage,Onest,sans-serif;letter-spacing:-.02em}
@media (min-width:1024px){.login.gate{flex-direction:row;align-items:stretch;padding:0;justify-content:stretch}.gate .scene{flex:1.25;max-width:none;display:flex;flex-direction:column;justify-content:space-between;text-align:left;padding:56px 0 0 64px}.gate .nm{font-size:clamp(48px,5.4vw,84px);max-width:9em;margin:0 40px 24px 0;line-height:1;letter-spacing:-.035em}.gate .scene svg{max-height:62vh;max-width:760px;align-self:center;padding-right:40px}.gate .side{flex:1;display:flex;align-items:center;justify-content:center;background:var(--bg);padding:40px}.gate .card{padding:32px;max-width:420px}.gate h1{font-size:30px}}
.gate .side{width:100%;display:flex;justify-content:center}
.login .card{width:100%;max-width:380px}
.logo{width:64px;height:64px;border-radius:20px;background:var(--soft);color:var(--pri);display:flex;align-items:center;justify-content:center;margin:0 auto 10px}
.err{background:var(--red-bg);color:var(--red);border-radius:12px;padding:10px 12px;font-weight:700;font-size:13.5px;margin-bottom:6px}
.slip{position:relative;background:#fff;color:#111;max-width:380px;margin:24px auto 22px;padding:22px 18px;font:14px/1.5 ui-monospace,Menlo,Consolas,"Roboto Mono",monospace;filter:drop-shadow(0 6px 14px rgba(0,0,0,.16))}
.slip::before,.slip::after{content:"";position:absolute;left:0;right:0;height:10px;background:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='16' height='10'%3E%3Cpath d='M0 10 8 0 16 10Z' fill='%23fff'/%3E%3C/svg%3E") repeat-x}
.slip::before{top:-10px}.slip::after{bottom:-10px;transform:scaleY(-1)}
.slip .c{text-align:center}.slip .lr{display:flex;justify-content:space-between;gap:12px}.slip .lr>span:last-child{text-align:right}
.slip hr{border:0;border-top:1.5px dashed #555;margin:10px 0}.slip hr.d{border-top:3px double #111}
.slip .b{font-weight:800}.slip .xl{font-size:18px}.slip .sm{font-size:12px;color:#444}
.stamp{display:inline-block;flex:none;border:3px solid;border-radius:10px;padding:2px 10px;font:900 19px/1.25 system-ui,sans-serif;letter-spacing:.08em;transform:rotate(-10deg);opacity:.88;background:transparent!important;white-space:nowrap}
.stamp.ok{color:#0f7a4c;border-color:#0f7a4c}.stamp.warn{color:#b86e00;border-color:#b86e00}.stamp.bad{color:#c0262d;border-color:#c0262d}
:root{--ping:rgba(15,122,76,.32)}@media (prefers-color-scheme:dark){:root{--ping:rgba(47,174,118,.32)}}
.stkhead{display:flex;gap:12px;align-items:flex-start;margin-bottom:2px}
.two{display:grid;grid-template-columns:1fr 1.3fr;gap:10px}
@media (max-width:340px){.two{grid-template-columns:1fr}}
.or{display:flex;align-items:center;gap:10px;margin:18px 0 12px;color:var(--mute);font-size:11.5px;font-weight:800;text-transform:uppercase;letter-spacing:.06em}
.or::before,.or::after{content:"";flex:1;height:1px;background:var(--line)}
.stkst{text-align:center;padding:6px 2px 2px}
.stkst h3{margin:0 0 4px;font-size:19px;font-weight:800}
.stkst .sub{font-size:14px}
.ring{width:78px;height:78px;margin:4px auto 12px;border-radius:50%;display:flex;align-items:center;justify-content:center}
.ring.wait{background:var(--soft);color:var(--pri);animation:ping 1.8s ease-out infinite}
.ring.ok{background:var(--pri);color:var(--on-pri);animation:pop .5s cubic-bezier(.2,1.5,.4,1) both}
.ring.bad{background:var(--red-bg);color:var(--red);animation:pop .4s both}
.ring.warn{background:var(--amber-bg);color:var(--amber);animation:pop .4s both}
.ring.ok path{stroke-dasharray:30;stroke-dashoffset:30;animation:draw .45s .3s ease-out forwards}
@keyframes ping{0%{box-shadow:0 0 0 0 var(--ping)}80%,100%{box-shadow:0 0 0 22px transparent}}
@keyframes pop{from{transform:scale(.5);opacity:0}to{transform:none;opacity:1}}
@keyframes draw{to{stroke-dashoffset:0}}
.stkst .t{font-variant-numeric:tabular-nums;font-weight:800;color:var(--pri);font-size:14px}
.tiles{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
.tile.wide{grid-column:1/-1}
.tile{display:flex;align-items:center;gap:10px;min-height:58px;padding:12px;border:1.5px solid var(--line);border-radius:16px;color:var(--ink);text-decoration:none;font-weight:700;font-size:14px;line-height:1.25}
.tile svg{color:var(--pri);flex:none}.tile:active{background:var(--soft)}
.act{border-color:var(--amber);border-width:1.5px}.act>.h{color:var(--amber)}.okc{border-color:var(--pri);border-width:1.5px}
.when{font-size:11.5px;font-weight:600;color:var(--mute);white-space:nowrap}.dot{display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--pri);margin-right:6px;vertical-align:1px}
.rq{display:block}.rq .kv{font-size:13.5px}.reply{margin-top:8px;padding:9px 11px;border-radius:12px;background:var(--soft);font-size:13.5px}
.dmg{margin-top:10px;padding:12px;border-radius:14px;border:1.5px dashed var(--line)}
.photos{display:flex;gap:6px;flex-wrap:wrap;margin-top:8px}.photos img{width:84px;height:84px;object-fit:cover;border-radius:10px;display:block}
.slip.wide{max-width:640px}.st{width:100%;border-collapse:collapse;font-size:12px}.st th,.st td{padding:5px 3px;border-bottom:1px dashed #999;text-align:left;vertical-align:top}.st td:nth-child(2){overflow-wrap:anywhere}@media(max-width:340px){.st{font-size:10.5px}.st th,.st td{padding:5px 1px}}.st td:first-child{white-space:nowrap}.st .n{text-align:right;white-space:nowrap}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}.ring.ok path{stroke-dashoffset:0}}
.t-home .hero{background:#0d3526;color:#fff;border:0;box-shadow:none}.t-home .hero .sub{color:#b9d3c6}.t-home .hero .big{font:700 44px/1.05 Bricolage,Onest,sans-serif;letter-spacing:-.03em}
.t-home .hero .bar{background:#24543f}.t-home .hero .bar i{background:#ffd25e}.t-home .hero .late{background:#24543f;color:#ffd25e}.t-home .hero .btn.full{min-height:52px;font-size:16px;background:#ffd25e;color:#10211a}.t-home .hero .art svg{display:block}
.lamp{animation:lamp .5s both}@keyframes lamp{from{fill:#24543f}}.lamp:nth-of-type(3n){animation-delay:.5s}.lamp:nth-of-type(3n+1){animation-delay:.85s}.lamp:nth-of-type(3n+2){animation-delay:1.15s}
/* phone Home: the panel runs on from the header, and the door stands on the payment bar */
@media (max-width:1023px){.top .chip{color:#fff;border:0;background:#24543f}.door-l{display:none}.t-home .top{padding-bottom:4px}.t-home .top::before,.t-home .top::after{display:none}.t-home .hero .big{font-size:clamp(34px,10.6vw,46px)}.t-home .chip.dup{position:absolute;margin:0;padding:0;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
.t-home main{margin-top:0}.t-home .hero{margin:0 -14px 14px;padding:0 20px 22px;border-radius:0 0 28px 28px;animation:none;position:relative;display:grid;grid-template-columns:minmax(0,1fr) auto;grid-template-rows:1fr;column-gap:10px}
.t-home .hero .in{display:contents}.t-home .hero .in>*{grid-column:1/-1}.t-home .hero .in>.row{grid-column:1;align-self:end;justify-content:flex-start;flex-wrap:wrap;gap:4px 10px}.t-home .hero .in>.big,.t-home .hero .in>.big+.sub{grid-column:1}.t-home .hero .in>.big+.sub{padding-bottom:12px}
.t-home .hero .art{grid-column:2;grid-row:1/4;align-self:end}.t-home .hero .art svg{width:132px;height:auto}.t-home .hero .bar{margin-top:0;border-radius:0 0 99px 99px}.t-home .hero .sub{font-size:13.5px}}
@media (min-width:640px) and (max-width:1023px){.top{padding-left:calc(50% - 300px);padding-right:calc(50% - 300px)}.top .avatar{right:calc(50% - 300px)}.t-home .hero{border-radius:0;box-shadow:0 0 0 100vmax #0d3526;clip-path:inset(0 -100vmax)}}
@media (max-width:380px){.t-home .hero .art svg{width:118px}}@media (max-width:340px){.t-home .hero .art svg{width:106px}}
.wonly{display:none}.split{display:flex;flex-direction:column}.split .col{display:contents}
/* ---- wide screens (a laptop): menu on top, the tenant's own door, two columns. Phones and small tablets keep the layout above ---- */
@media screen and (min-width:1024px) and (prefers-color-scheme:light){.card:not(.act):not(.okc){border-color:transparent}}
@media screen and (min-width:1024px){
body{position:relative;padding-bottom:40px}.wonly{display:block}
:focus-visible{outline:3px solid #ffd25e;outline-offset:2px}
.top{max-width:1240px;margin:0 auto;padding:24px 24px 0;background:none;color:var(--ink);overflow:visible;display:flex;flex-direction:column}.top::before,.top::after{display:none}
.top .biz{order:1;min-height:46px;display:flex;align-items:center;gap:12px;font-size:16px;font-weight:700;opacity:1;letter-spacing:0;max-width:300px;line-height:1.2}
.top .biz::before{content:"";width:38px;height:38px;flex:none;border-radius:11px;background:#0d3526 url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 38 38'%3E%3Cpath d='M13 30V14a6 6 0 0 1 12 0v16z' fill='%23ffd25e'/%3E%3Ccircle cx='21.5' cy='22' r='1.5' fill='%230d3526'/%3E%3C/svg%3E")}
.top .back{order:2;color:var(--pri);margin:18px 0 -14px;align-self:flex-start}.top h1{order:3;margin:22px 0 0;max-width:none;font:700 30px/1.15 Bricolage,Onest,sans-serif;letter-spacing:-.02em}
.top .chip{position:absolute;right:84px;top:30px;margin:0;background:var(--card);color:var(--ink)}.top .avatar{right:24px;top:24px;background:#0d3526;color:#fff}
.tabs{position:absolute;left:50%;right:auto;top:25px;bottom:auto;transform:translateX(-50%);background:none;border:0;padding:0;gap:4px}
.tabs a{flex:none;flex-direction:row;gap:8px;min-height:44px;padding:0 16px;font-size:15px;font-weight:600}.tabs a svg{width:18px;height:18px}.tabs a:hover{background:var(--soft);color:var(--ink)}.tabs a.on{background:#0d3526;color:#fff}
main{max-width:1240px;margin:20px auto 0;padding:0 24px}.card{padding:22px 24px;margin-bottom:20px;box-shadow:none}.h{font-size:18px;font-weight:700}.sub{font-size:13.5px}
.one main{max-width:768px}.one .top{max-width:1240px}
.cols main{columns:2;column-gap:20px}.cols main>*{break-inside:avoid}
.split{display:grid;grid-template-columns:minmax(0,1fr) 392px;column-gap:20px;align-items:start}.split .col{display:block;min-width:0}.split>.card{grid-column:1/-1}
.tile:hover,.apps a:hover{background:var(--soft)}
.t-home .hero{border-radius:28px;padding:0;overflow:hidden;display:grid;grid-template-columns:minmax(0,1fr) 392px}
.t-home .hero .in{padding:36px 40px}.t-home .hero .in>.row{justify-content:flex-start;gap:14px}.t-home .hero .sub{font-size:15px}.t-home .hero .big{font-size:72px;letter-spacing:-.035em;margin-top:12px}
.t-home .hero .bar{max-width:460px;margin-top:22px}.t-home .hero .late{display:inline-block;font-size:14px}
.t-home .hero .acts{display:flex;flex-wrap:wrap;gap:12px;margin-top:22px}.t-home .hero .btn.full{width:auto;margin:0!important;padding:0 28px}.t-home .hero .btn.wonly{display:inline-flex;min-height:52px;background:#24543f;color:#fff}
.t-home .hero .art{background:#174634;display:flex;align-items:flex-end;justify-content:center;padding-top:28px}
.t-home .apps{grid-template-columns:repeat(auto-fill,minmax(164px,1fr));gap:12px}.t-home .apps a{flex-direction:row;flex-wrap:wrap;justify-content:flex-start;gap:4px 12px;min-height:60px;padding:8px 12px;border-radius:16px;background:var(--bg);font-size:15px;font-weight:600;text-align:left}.t-home .apps i{width:42px;height:42px;border-radius:13px}.t-home .apps i svg{width:24px;height:24px}.t-home .apps .nm{flex:1;min-width:0}.t-home .apps .off{flex-basis:100%;font-size:13px}
.locs{display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:12px}.locs .loc{border:0;border-radius:16px;background:var(--bg);padding:12px 14px}
.chart{gap:12px;height:140px}.chart b{max-width:56px}.chart>div{font-size:13px}
#a2hs{display:none}.toast{bottom:32px}
}
@media print{.top,.tabs,.noprint{display:none!important}body{background:#fff;padding:0}main{margin:0}.slip{filter:none;margin:0 auto}}
"""
TJS="""<script>(()=>{const toast=m=>{let e=document.querySelector('.toast');if(!e){e=document.createElement('div');e.className='toast';e.setAttribute('role','status');document.body.appendChild(e)}e.textContent=m;clearTimeout(e._t);e._t=setTimeout(()=>e.remove(),2400)};window.toast=toast;
const openWA=u=>{let w=null;try{w=window.open(u,'_blank')}catch(e){}if(w){try{w.opener=null}catch(e){}return true}return false};window.openWA=openWA;
const waSheet=(u,after)=>{const d=document.createElement('div');d.className='washeet';d.innerHTML='<div class="card"><div class="h">Tell your landlord on WhatsApp</div><a class="btn wa full" target="_blank" rel="noopener">Open WhatsApp</a><button class="btn ghost full" type="button" style="margin-top:8px">Not now</button></div>';const a=d.querySelector('a');a.href=u;document.body.appendChild(d);const done=()=>{d.remove();if(after)after()};a.addEventListener('click',()=>setTimeout(done,600));d.querySelector('button').addEventListener('click',done)};window.waSheet=waSheet;
document.addEventListener('click',async ev=>{const b=ev.target.closest('[data-copy]');if(!b)return;const t=b.dataset.copy;let ok=false;try{await navigator.clipboard.writeText(t);ok=true}catch(e){}if(!ok){const a=document.createElement('textarea');a.value=t;a.setAttribute('readonly','');a.style.position='fixed';a.style.opacity='0';document.body.appendChild(a);a.select();try{ok=document.execCommand('copy')}catch(e){}a.remove()}toast(ok?'Copied '+(b.dataset.label||t):'Long-press it to copy')});
const rm=matchMedia('(prefers-reduced-motion: reduce)').matches;
document.querySelectorAll('[data-count]').forEach(el=>{const v=+el.dataset.count;if(rm||!v){el.textContent=v.toLocaleString('en-KE');return}const t0=performance.now();const f=n=>{const k=Math.min(1,(n-t0)/850);el.textContent=Math.round(v*(1-Math.pow(1-k,3))).toLocaleString('en-KE');if(k<1)requestAnimationFrame(f)};requestAnimationFrame(f)});
requestAnimationFrame(()=>requestAnimationFrame(()=>document.querySelectorAll('.bar i[data-w]').forEach(i=>i.style.width=i.dataset.w+'%')));
document.addEventListener('submit',async ev=>{const f=ev.target.closest('form[data-post]');if(!f)return;ev.preventDefault();if(f.dataset.confirm&&!confirm(f.dataset.confirm))return;
const o={};new FormData(f).forEach((v,k)=>o[k]=typeof v==='string'?v.trim():v);if(ev.submitter&&ev.submitter.name)o[ev.submitter.name]=ev.submitter.value;
const bs=f.querySelectorAll('button');bs.forEach(b=>b.disabled=true);let j={};
try{const r=await fetch(f.dataset.post,{method:'POST',headers:{'Content-Type':'application/json','X-T':'1'},body:JSON.stringify(o)});j=await r.json()}catch(x){j={error:'No connection. Are you on the house Wi-Fi?'}}
bs.forEach(b=>b.disabled=false);if(j.error){toast(j.error);if(j.reload)setTimeout(()=>location.reload(),1800);return}const wo=j.wa?openWA(j.wa):false;if(j.go){location.href=j.go+(wo?'&wa=1':'');return}toast(j.msg||'Saved');if(j.reset)f.reset();if(j.wa&&!wo){waSheet(j.wa,j.reload?()=>location.reload():null);return}if(j.reload)setTimeout(()=>location.reload(),900)});
})();</script>"""
ICON={'home':'<path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>',
'ball':'<circle cx="12" cy="12" r="9"/><path d="M12 7.5l4.3 3.1-1.6 5H9.3l-1.6-5z"/><path d="M12 3v4.5M20.6 9.3l-4.3 1.3M17.3 19.3l-2.6-3.7M6.7 19.3l2.6-3.7M3.4 9.3l4.3 1.3"/>',
'food':'<path d="M6 3v7a2 2 0 0 0 4 0V3M8 12v9M17 3c-2 1.5-3 4-3 7v3h3zM17 13v8"/>',
'cart':'<circle cx="9" cy="20" r="1.2"/><circle cx="17" cy="20" r="1.2"/><path d="M3 4h2.5l2.2 11h10l2-8H6.2"/>',
'work':'<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M9 7V5a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v2M3 13h18"/>',
'tag':'<path d="M3 12V4a1 1 0 0 1 1-1h8l9 9-9 9z"/><circle cx="8" cy="8" r="1.4"/>',
'car':'<path d="M4 16v-4l2-5h12l2 5v4zM4 12h16"/><circle cx="7.5" cy="17" r="1.8"/><circle cx="16.5" cy="17" r="1.8"/>',
'wash':'<rect x="4" y="3" width="16" height="18" rx="2"/><circle cx="12" cy="13" r="4.5"/><path d="M7.5 6.3h.01M11 6.3h5"/>',
'gas':'<path d="M12 3c1 3.5 5 5.5 5 10.5a5 5 0 0 1-10 0c0-2 1-3 2-4 .4 1.4 1 2 1.700 2.200C10.500 8.500 11 5.500 12 3z"/>',
'play':'<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M10 9l5 3-5 3z"/>',
'star':'<path d="M12 3l2.700 5.700 6.300.8-4.600 4.300 1.200 6.200L12 17l-5.600 3 1.200-6.200L3 9.500l6.300-.8z"/>',
'bill':'<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h6"/>',
'receipt':'<path d="M5 3h14v18l-3-2-2 2-2-2-2 2-2-2-3 2z"/><path d="M9 8h6M9 12h6"/>',
'wrench':'<path d="M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 0 0 5.4-5.4l-2.5 2.5-2.4-.6-.6-2.4z"/>',
'user':'<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/>',
'megaphone':'<path d="M3 11v2a1 1 0 0 0 1 1h2l5 4V6L6 10H4a1 1 0 0 0-1 1z"/><path d="M15 9a4 4 0 0 1 0 6M18 6a8 8 0 0 1 0 12"/>',
'drop':'<path d="M12 3s6 7 6 11a6 6 0 0 1-12 0c0-4 6-11 6-11z"/>',
'bolt':'<path d="M13 2 4 14h7l-1 8 9-12h-7z"/>',
'bin':'<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/>',
'copy':'<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/>',
'chat':'<path d="M21 12a8.5 8.5 0 0 1-12.5 7.5L3 21l1.6-5A8.5 8.5 0 1 1 21 12z"/>',
'phone':'<path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1.9.4 1.8.7 2.7a2 2 0 0 1-.5 2.1L8 9.8a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.7.7a2 2 0 0 1 1.7 2z"/>',
'wallet':'<rect x="3" y="6" width="18" height="14" rx="2"/><path d="M3 10h18M16 15h2"/>',
'camera':'<path d="M4 7h3l2-3h6l2 3h3a1 1 0 0 1 1 1v11a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V8a1 1 0 0 1 1-1z"/><circle cx="12" cy="13" r="4"/>',
'check':'<path d="M20 6 9 17l-5-5"/>','x':'<path d="M6 6l12 12M18 6 6 18"/>','door':'<path d="M5 21V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v17"/><path d="M3 21h18"/><path d="M13.5 12h.01"/>','calendar':'<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 10h18"/>','help':'<circle cx="12" cy="12" r="9"/><path d="M9.5 9.2a2.6 2.6 0 0 1 5 .8c0 1.7-2.5 2.2-2.5 3.6"/><path d="M12 17.2h.01"/>','alert':'<path d="M12 3 2 20h20z"/><path d="M12 10v4M12 17h.01"/>','clipboard':'<rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4V3h6v1"/><path d="m9 12 2 2 4-4"/>','lock':'<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>','bell':'<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10 21h4"/>','send':'<path d="M22 2 11 13"/><path d="M22 2 15 22l-4-9-9-4z"/>',
'clock':'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
'logout':'<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/>',
'print':'<path d="M6 9V3h12v6M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><rect x="6" y="14" width="12" height="8"/>',
'back':'<path d="M15 18l-6-6 6-6"/>',
'chev':'<path d="M9 18l6-6-6-6"/>',
'key':'<circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M16 7l3 3M18 5l2 2"/>',
'wifi':'<path d="M2 8.8a15 15 0 0 1 20 0M5 12.4a10 10 0 0 1 14 0M8.5 15.9a5 5 0 0 1 7 0"/><circle cx="12" cy="19.4" r="1.1" fill="currentColor"/>',
'shield':'<path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6z"/>',
'dots':'<circle cx="5" cy="12" r="1.5"/><circle cx="12" cy="12" r="1.5"/><circle cx="19" cy="12" r="1.5"/>',
'toilet':'<path d="M5 4h14v6a7 7 0 0 1-14 0z"/><path d="M9 20h6M12 17v3"/>',
'chart':'<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
'file':'<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/>'}
def ico(name,size=22):return '<svg width="%d" height="%d" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">%s</svg>'%(size,size,ICON[name])
def HEAD(title):return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#0d3526">'
    '<link rel="manifest" href="/manifest.webmanifest"><link rel="icon" href="/icon-192.png"><link rel="apple-touch-icon" href="/apple-touch-icon.png">'
    '<meta name="mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-title" content="'+E(ST().get('name') or 'Rent')+'">'
    '<title>'+E(title)+'</title><style>'+TCSS+'</style></head>')
def manifest():
    n=ST().get('name') or 'Rent'
    return json.dumps({'name':n,'short_name':n if len(n)<=15 else n.split()[0],'start_url':'/','scope':'/','display':'standalone','background_color':'#0d3526','theme_color':'#0d3526',
        'icons':[{'src':'/icon-192.png','sizes':'192x192','type':'image/png'},{'src':'/icon-512.png','sizes':'512x512','type':'image/png','purpose':'any maskable'}]})
TABS=[('home','/','home','Home'),('pay','/pay','wallet','Pay'),('bills','/bills','bill','Bills'),('requests','/requests','chat','Requests'),('me','/me','user','Me')]
def initials(n):return ''.join(w[0] for w in str(n or '').split()[:2]).upper() or '?'
def tpage(tid,tab,heading,body,back=None):
    t=DB['tenants'][tid];unit=unit_label(t)
    top='<header class="top">'
    if back:top+='<a class="back" href="'+back+'">'+ico('back',18)+'Back</a>'
    top+='<div class="biz">'+E(ST().get('name') or 'Rent')+'</div><h1>'+heading+'</h1>'
    if unit:top+='<div class="chip'+(' dup' if tab=='home' and len(unit)<=5 else '')+'">'+ico('home',14)+' House '+E(unit)+'</div>'
    top+='<div class="avatar" aria-hidden="true">'+E(initials(t.get('name')))+'</div></header>'
    nav=''.join('<a href="%s"%s>%s%s</a>'%(href,' class="on" aria-current="page"' if key==tab else '',ico(icon),label) for key,href,icon,label in TABS)
    split='<div class="col">' in body   # pages that lay out their own two columns on a wide screen
    cls='t-'+tab+(' one' if back else '' if split else ' cols')
    return HEAD(html.unescape(re.sub('<[^>]+>','',heading))+' · '+(ST().get('name') or 'Rent'))+'<body class="'+cls+'">'+top+'<main'+(' class="split"' if split else '')+'>'+body+'</main><nav class="tabs" aria-label="Sections">'+nav+'</nav>'+TJS+'</body></html>'
def at(n,h):
    """Where a card stands on a phone. On a wide screen it stays where its column puts it."""
    return h.replace('<section class="card','<section style="order:%d" class="card'%n)
def card(head,inner,cls=''):return '<section class="card'+(' '+cls if cls else '')+'">'+(('<div class="h">'+head+'</div>') if head else '')+inner+'</section>'
def line(icon,tone,title,detail,amount,href=None):
    inner='<span class="ic '+tone+'">'+ico(icon,20)+'</span><div class="grow"><div>'+E(title)+'</div>'+('<div class="sub">'+E(detail)+'</div>' if detail else '')+'</div><b>'+amount+'</b>'
    if href:return '<a class="li" href="'+href+'">'+inner+'<span class="chev">'+ico('chev',18)+'</span></a>'
    return '<div class="li">'+inner+'</div>'
def describe(r):
    d=r['desc'];k=r['kind'];a=r.get('auto','') or ''
    if k=='rent':return 'Rent',d[5:] if d.startswith('Rent ') else '','home','vio'
    if k=='arrears':return 'Arrears brought in','Owed from before','clock','bad'
    name,detail=(d.split(': ',1) if ': ' in d else (d,''))
    detail=detail.replace(' to ',' → ').replace(' @ ',' × ')
    low=d.lower()
    if a=='w' or low.startswith('water'):return name,detail,'drop','info'
    if a=='e' or low.startswith('electric'):return name,detail,'bolt','warn'
    if a=='g' or 'garbage' in low:return name,detail,'bin','ok'
    if a=='p' or 'late' in low:return name,detail,'clock','bad'
    if a in('rs','rf'):return name,detail,'check','ok'
    return name,detail,'receipt','grey'
def pay_desc(r):
    p=DB['payments'].get(r.get('id'),{});return ' · '.join(x for x in[('Receipt '+rno(p)) if p.get('rno') else '',p.get('method') or '',dl(r['date'])] if x)
def bill_lines(b):
    out=''
    if round(b['bf']):out+=line('clock','bad' if b['bf']>0 else 'ok','Balance brought forward' if b['bf']>0 else 'Credit brought forward','From earlier months',money(b['bf']))
    for r in b['items']:
        name,detail,icon,tone=describe(r);out+=line(icon,tone,name,detail,money(r['dr']))
    for r in b['pays']:out+=line('check','ok','Payment received',pay_desc(r),'−'+money(r['cr']))
    return out
def due_label(b):return ('Amount due',kes(b['due'])) if b['due']>0 else (('In credit',kes(-b['due'])) if round(b['due'])<0 else ('Paid in full',kes(0)))
# ---- tenant portal: pages ----
def greet():
    h=now().hour;return 'Good morning' if h<12 else 'Good afternoon' if h<17 else 'Good evening'
def grace():
    g=ST().get('penaltyGrace');return int(num(g)) if g not in(None,'') else 5
def pay_label(t):
    s=ST();name=(s.get('payName') or '').strip();no=(s.get('payNo') or '').strip();k=name.lower()
    if 'pochi' in k:return 'Send to Pochi la Biashara',no,''
    if 'till' in k or 'buy goods' in k:return 'Pay to Buy Goods till',no,''
    if 'paybill' in k or 'pay bill' in k:return 'Pay to Paybill',no,'Account number: '+unit_label(t)
    if 'bank' in k:return name,no,''
    if 'send money' in k or not name:return 'Send money to',no,''
    return name,no,''
def pay_card(t,due=0):
    s=ST();label,no,extra=pay_label(t);stk=mp_on();has=bool(no or (s.get('payName') or '').strip())
    if not(has or stk):return ''
    manual=''
    if has:manual=('<div class="paybox"><div><div class="sub">'+E(label)+'</div><div class="no">'+E(no)+'</div>'+('<div class="sub">'+E(extra)+'</div>' if extra else '')+'</div>'
                   +(('<button class="btn" type="button" data-copy="'+E(no)+'">'+ico('copy',18)+'Copy</button>') if no else '')+'</div>')
    hint='<div class="sub" style="margin-top:8px">Pay any amount, any time: it all counts toward your rent.</div>'
    if not stk:return card(ico('wallet')+'How to pay',manual+hint)
    amt=str(int(-(-due//1))) if due>0 else '';C=[]
    if due>0:
        d=int(amt);hf=int(-(-d//20)*10);C=[('All',d)]+([('Half',hf)] if 0<hf<d else [])+[('',x) for x in(1000,500) if x<d and x!=hf]
    elif not t.get('moveOut'):
        r=int(rent_for(t,nxt(today().strftime('%Y-%m'))) or 0);C=([('Next month',r)] if r>0 else [])+[('',x) for x in(1000,500) if x!=r]
    chips=('<div class="chips" role="group" aria-label="Choose an amount">'+''.join('<button type="button" class="chip" data-amt="%d">%s</button>'%(a,((E(l)+' · ') if l else '')+'KES '+money(a)) for l,a in C)+'</div>' if C else '')+hint
    form=('<form id="stk" novalidate><div class="stkhead"><span class="ic ok">'+ico('phone',20)+'</span><div><div style="font-weight:800">'+('Pay with an M-Pesa prompt' if due>0 else 'Pay ahead with an M-Pesa prompt')+'</div>'
          '<div class="sub">We send a pop-up to the phone. Enter your M&#8209;Pesa PIN there and you are done.</div></div></div>'+chips+'<div style="height:10px"></div>'
          '<div class="two"><div><label class="f" for="stk_amt">Amount (KES)</label><input id="stk_amt" type="text" inputmode="numeric" autocomplete="off" maxlength="9" value="'+amt+'" placeholder="e.g. 5000"></div>'
          '<div><label class="f" for="stk_tel">M-Pesa number</label><input id="stk_tel" type="tel" autocomplete="tel" maxlength="16" value="'+E(tel_show(msisdn(t.get('phone'))) or t.get('phone') or '')+'" placeholder="07XX XXX XXX"></div></div>'
          '<button class="btn full" type="submit" style="margin-top:12px">'+ico('send',18)+'<span>Send M-Pesa prompt</span></button></form>'
          '<div id="stk_st" class="stkst" role="status" aria-live="polite" hidden></div>')
    js=STKJS.replace('__ICO__',json.dumps({'wait':ico('phone',34),'ok':ico('check',38),'bad':ico('x',34),'warn':ico('clock',34)})).replace('__WAIT__',str(MP_WAIT+40))
    return card(ico('wallet')+'Pay with M-Pesa',form+('<div class="or"><span>or pay yourself</span></div>'+manual if manual else ''))+js
STKJS=r"""<script>(()=>{const f=document.getElementById('stk');if(!f)return;const st=document.getElementById('stk_st'),b=f.querySelector('button[type=submit]'),lbl=b.innerHTML,ICO=__ICO__;
const fmt=n=>Number(n).toLocaleString('en-KE'),esc=x=>String(x==null?'':x).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const view=(tone,title,text,btns)=>{st.innerHTML='<div class="ring '+tone+'">'+ICO[tone]+'</div><h3>'+title+'</h3><div class="sub">'+text+'</div>'+(btns?'<div class="btns" style="margin-top:16px">'+btns+'</div>':'');st.hidden=false;f.hidden=true};
const reset=()=>{st.hidden=true;f.hidden=false;b.disabled=false;b.innerHTML=lbl};
f.addEventListener('click',e=>{const c=e.target.closest('[data-amt]');if(!c)return;document.getElementById('stk_amt').value=c.dataset.amt;f.querySelectorAll('.chip').forEach(x=>x.classList.toggle('on',x===c))});
st.addEventListener('click',e=>{const a=e.target.closest('[data-act]');if(!a)return;if(a.dataset.act==='again')reset();else location.reload()});
f.addEventListener('submit',async ev=>{ev.preventDefault();const amount=document.getElementById('stk_amt').value.replace(/[\s,]/g,''),phone=document.getElementById('stk_tel').value.trim();
if(!/^\d+$/.test(amount)||+amount<1){toast('Enter the amount in whole shillings');return}
if(phone.replace(/\D/g,'').length<9){toast('Enter the M-Pesa number');return}
b.disabled=true;b.textContent='Sending…';let j;
try{const r=await fetch('/t/pay',{method:'POST',headers:{'Content-Type':'application/json','X-T':'1'},body:JSON.stringify({amount,phone})});j=await r.json()}catch(e){j={error:'No connection. Are you on the house Wi-Fi?'}}
if(!j.id){toast(j.error||'Could not send. Try again.');reset();return}
wait(j.id,+amount)});
const wait=(id,amount)=>{const t0=Date.now();
view('wait','Check your phone','Enter your M-Pesa PIN on the pop-up to pay <b>KES '+fmt(amount)+'</b>.<div class="t" id="stk_t" style="margin-top:10px">Waiting for M-Pesa… 0:00</div><div style="margin-top:6px;font-size:12.5px">No pop-up? Make sure the phone is on and unlocked.</div>');
const tick=setInterval(()=>{const el=document.getElementById('stk_t');if(!el)return;const s=Math.floor((Date.now()-t0)/1000);el.textContent='Waiting for M-Pesa… '+Math.floor(s/60)+':'+String(s%60).padStart(2,'0')},1000);
const end=(...a)=>{clearInterval(tick);view(...a)};
const poll=async()=>{let j={};try{const r=await fetch('/t/pay/'+id,{cache:'no-store'});j=await r.json()}catch(e){}
if(j.st==='paid')return end('ok','Payment received','KES '+fmt(j.amount||amount)+(j.rno?' · Receipt '+esc(j.rno):'')+'<br>Thank you!',(j.receipt?'<a class="btn" href="'+esc(j.receipt)+'">View receipt</a>':'')+'<button class="btn ghost" type="button" data-act="done">Done</button>');
if(j.st==='failed'||j.st==='error')return end('bad','Not paid',esc(j.msg||'The payment did not go through.'),'<button class="btn" type="button" data-act="again">Try again</button>');
if(j.st==='unknown'||Date.now()-t0>__WAIT__*1000)return end('warn','Not confirmed yet',esc(j.msg||'Check your M-Pesa messages. If the money left your M-Pesa, it will show here once your landlord records it.'),'<button class="btn ghost" type="button" data-act="done">OK</button>');
setTimeout(poll,3000)};
setTimeout(poll,4000)};})();</script>"""
def unitsf(v):return ('%.1f'%v).rstrip('0').rstrip('.')
def bldg_avg(m,k):
    """Average use of the houses that have a reading that month (needs 3 or more, so no single neighbour can be worked out)."""
    V=[v for v in (unit_used(u,m,k) for u in DB['units']) if v]
    return sum(V)/len(V) if len(V)>=3 else None
TIPS={'w':'A dripping tap or a running toilet wastes a lot of water. Check them, or report a repair.',
      'e':'Switch off the water heater and any sockets you are not using.'}
def usage_note(uid,ms,k,tid):
    have=[(m,v) for m,v in ((m,used(reading(uid,m,tid),k)) for m in ms) if v is not None]
    if not have:return ''
    m,v=have[-1];prev=have[-2][1] if len(have)>1 else None;avg=bldg_avg(m,k)
    s='<b>'+ml(m).split()[0]+': '+unitsf(v)+' unit'+('' if v==1 else 's')+'</b>'+(' · <a href="/bill/'+m+'">meter photo</a>' if reading(uid,m,tid).get(k+'Photo') else '')
    if prev is not None:
        d=v-prev;s+=' · '+('same as the month before' if abs(d)<0.5 else unitsf(abs(d))+(' more' if d>0 else ' fewer')+' than the month before')
    out=[s]
    if avg is not None:
        out.append('Building average: '+unitsf(round(avg,1))+' units'+(' · you used less than most houses 👍' if v<=avg*0.8 else ' · you used more than most houses' if v>=avg*1.25 else ''))
    if (prev is not None and v>=prev*1.3 and v-prev>=2) or (avg is not None and v>=avg*1.25):out.append('<b>Tip:</b> '+E(TIPS[k]))
    return '<div class="usenote">'+''.join('<div>'+x+'</div>' for x in out)+'</div>'
def usage_card(t,cur,tid):
    uid=t.get('unitId');mi=(t.get('moveIn') or '')[:7];ms=[];m=cur
    for _ in range(6):
        if m<mi:break
        ms.append(m);m=prevm(m)
    ms.reverse();out=''
    for k,name,col,icon in(('w','Water','blue','drop'),('e','Electricity','amber','bolt')):
        vals=[(m,used(reading(uid,m,tid),k)) for m in ms]
        if not any(v for _,v in vals):continue
        mx=max(v or 0 for _,v in vals) or 1
        bars=''.join('<div><span class="v">%s</span><b class="%s" style="height:%dpx"></b><span>%s</span></div>'%('{:,.0f}'.format(v) if v is not None else '–',col,4+round((v or 0)/mx*78),mshort(m)) for m,v in vals)
        out+='<div class="sub" style="display:flex;align-items:center;gap:6px;margin-top:6px;font-weight:700">'+ico(icon,16)+name+' — units used each month</div><div class="chart">'+bars+'</div>'+usage_note(uid,ms,k,tid)
    return card(ico('chart')+'Your water and electricity use',out) if out else ''
def t_bills(tid):
    t=DB['tenants'][tid];cur=today().strftime('%Y-%m');mi=(t.get('moveIn') or '')[:7];L=ledger(tid)
    if not mi:return tpage(tid,'bills','Your bills',card('','<div class="empty">No bills yet.</div>'))
    bal=L[-1]['bal'] if L else 0;billed=sum(r['dr'] for r in L);paid=sum(r['cr'] for r in L)
    stats='<div class="stats"><div class="stat"><div class="k">%s</div><div class="v" style="color:var(%s)">%s</div></div><div class="stat"><div class="k">Billed</div><div class="v">%s</div></div><div class="stat"><div class="k">Paid</div><div class="v">%s</div></div></div><div class="sub" style="margin-top:8px">Since you moved in on %s</div>'%('Balance now' if bal>=0 else 'In credit','--red' if bal>0 else '--pri',money(abs(bal)),money(billed),money(paid),dl(t.get('moveIn')))
    rows='';m=cur;n=0
    while m>=mi and n<36:
        b=bill(tid,m,L);lab,cls=status(b);charged=sum(r['dr'] for r in b['items'])
        rows+='<a class="li" href="/bill/'+m+'"><span class="ic vio">'+ico('bill',20)+'</span><div class="grow"><div style="font-weight:800">'+ml(m)+'</div><div class="sub">Charged '+kes(charged)+' · Paid '+kes(b['paid'])+'</div></div><span class="pill '+cls+'">'+lab+'</span><span class="chev">'+ico('chev',18)+'</span></a>'
        m=prevm(m);n+=1
    return tpage(tid,'bills','Your bills',card('',stats)+card(ico('bill')+'Month by month',rows)+usage_card(t,cur,tid)+statement_form(t))
def slip_head(title,no_label,no,date_label,date):
    s=ST();h='<div class="c b xl">'+E(s.get('name') or 'Rent')+'</div>'
    for x in(s.get('address'),('Tel: '+s['phone']) if s.get('phone') else '',('PIN: '+s['pin']) if s.get('pin') else ''):
        if x:h+='<div class="c sm">'+E(x)+'</div>'
    return h+'<hr><div class="c b">'+E(title)+'</div><div class="lr"><span>'+no_label+'</span><span>'+E(no)+'</span></div><div class="lr"><span>'+date_label+'</span><span>'+E(date)+'</span></div><hr>'
def t_bill(tid,m):
    t=DB['tenants'][tid];s=ST();b=bill(tid,m);unit=unit_label(t);lab,cls=status(b)
    stamp={'Paid':'PAID','In credit':'PAID','Partly paid':'PART PAID','Not paid':'UNPAID'}[lab]
    x='<div class="slip">'+slip_head('RENT BILL — '+ml(m).upper(),'No.','INV-'+m.replace('-','')+'-'+re.sub(r'[^A-Za-z0-9]','',unit).upper(),'Due by',dl(due_date(t,m)))
    x+='<div class="lr" style="align-items:center"><div><div class="b">To: '+E(t.get('name'))+'</div><div>House: '+E(unit)+'</div></div><span class="stamp '+cls+'">'+stamp+'</span></div><hr>'
    x+='<div class="lr"><span>Balance b/f</span><span>'+m2(b['bf'])+'</span></div>'
    for r in b['items']:
        name,detail,_,_=describe(r);x+='<div class="lr"><span>'+E(name)+'</span><span>'+m2(r['dr'])+'</span></div>'+('<div class="sm">&nbsp;&nbsp;'+E(detail)+'</div>' if detail else '')
    x+='<hr><div class="lr b"><span>TOTAL</span><span>'+m2(b['total'])+'</span></div>'
    for r in b['pays']:x+='<div class="lr sm"><span>Less: paid '+dl(r['date'])+'</span><span>-'+m2(r['cr'])+'</span></div>'
    l2,_=due_label(b);x+='<hr class="d"><div class="lr b xl"><span>'+('AMOUNT DUE' if b['due']>0 else l2.upper())+'</span><span>KES '+m2(abs(b['due']))+'</span></div>'
    if s.get('payName') or s.get('payNo'):x+='<hr><div class="c sm">PAY VIA</div><div class="c b">'+E(s.get('payName'))+'</div><div class="c b xl">'+E(s.get('payNo'))+'</div>'
    x+='<hr><div class="c sm">Thank you.</div></div>'
    x+='<div class="btns noprint" style="max-width:380px;margin:0 auto 12px"><button class="btn" type="button" onclick="print()">'+ico('print',18)+'Print / save</button><a class="btn ghost" href="/req/question?about='+quote(ml(m)+' bill')+'">Question this bill</a></div>'
    rd=reading(t.get('unitId'),m,tid);P=[(k,lab) for k,lab in(('w','Water meter'),('e','Electricity meter')) if rd.get(k+'Photo')]
    if P:x+=card(ico('camera')+'Meter photos','<div class="sub">Taken when your meters were read for this bill.</div><div class="meters">'+''.join(
        '<a href="/t/file/'+E(rd[k+'Photo'])+'"><img src="/t/file/'+E(rd[k+'Photo'])+'" alt="'+lab+' photo" loading="lazy"><span>'+lab+(': '+E(rd.get(k+'Prev'))+' → '+E(rd.get(k+'Cur')) if rd.get(k+'Cur') not in(None,'') else '')+'</span></a>' for k,lab in P)+'</div>','noprint')
    return tpage(tid,'bills',E(ml(m))+' bill','<div style="padding-top:20px">'+x+'</div>',back='/bills')
def t_receipt(tid,pid):
    t=DB['tenants'][tid];p=DB['payments'][pid];s=ST();amt=num(p.get('amount'));L=ledger(tid)
    bal=next((r['bal'] for r in L if r.get('id')==pid),L[-1]['bal'] if L else 0)
    fw=p.get('forWhat') or 'Rent'
    if 'rent' in fw.lower():fw+=' — '+ml(p.get('date','')[:7]) if re.match(r'\d{4}-\d{2}',p.get('date','')) else ''
    x='<div class="slip">'+slip_head('CASH RECEIPT' if p.get('method')=='Cash' else 'OFFICIAL RECEIPT','No.',rno(p),'Date',dl(p.get('date')))
    x+='<div class="lr" style="align-items:center"><div><div class="b">Tenant: '+E(t.get('name'))+'</div><div>House: '+E(unit_label(t))+'</div></div><span class="stamp ok">PAID</span></div><hr>'
    x+='<div class="lr"><span>'+E(fw)+'</span><span>'+m2(amt)+'</span></div><hr class="d">'
    x+='<div class="lr b xl"><span>PAID</span><span>KES '+m2(amt)+'</span></div><div class="sm" style="font-style:italic;margin-top:4px">'+E(amt_words(amt))+'</div><hr>'
    x+='<div class="lr"><span>Paid by</span><span>'+E(p.get('method'))+'</span></div>'
    if p.get('ref'):x+='<div class="lr"><span>Ref</span><span>'+E(p['ref'])+'</span></div>'
    if p.get('dep'):x+='<div class="lr b"><span>Deposit held</span><span>KES '+m2(num(t.get('deposit')))+'</span></div><div class="sm">Refundable. Kept apart from rent.</div>'
    else:x+='<div class="lr b"><span>'+('Credit' if bal<0 else 'Balance')+'</span><span>KES '+m2(abs(bal))+'</span></div>'
    if p.get('receivedBy'):x+='<div style="margin-top:8px">Received by: '+E(p['receivedBy'])+'</div>'
    x+='<hr><div class="c sm">'+E(s.get('receiptFooter') or 'Thank you for your payment.')+'</div></div>'
    x+='<div class="btns noprint" style="max-width:380px;margin:0 auto 12px"><button class="btn" type="button" onclick="print()">'+ico('print',18)+'Print / save</button><a class="btn ghost" href="/pay#receipts">All receipts</a></div>'
    return tpage(tid,'pay','Receipt '+E(rno(p)),'<div style="padding-top:20px">'+x+'</div>',back='/pay#receipts')
CATS=[('Water / plumbing','drop'),('Electricity','bolt'),('Door / window / lock','key'),('Toilet / drainage','toilet'),('Security','shield'),('Other','dots')]
RQ={'open':('Received','warn'),'progress':('In progress','info'),'fixed':('Fixed','ok')}
def cat_icon(c):return next((i for n,i in CATS if n==c),'wrench')
# ---- tenant portal: requests, alerts and other helpers ----
def epoch(x):
    """Seconds since 1970 from a ms number, an ISO date-time or a plain date."""
    if isinstance(x,(int,float)):return x/1000 if x>1e11 else float(x)
    s=str(x or '')
    if not s:return 0.0
    try:
        if len(s)<=10:return datetime.datetime.combine(datetime.date.fromisoformat(s[:10]),datetime.time(8),TZ).timestamp()
        d=datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
        return (d if d.tzinfo else d.replace(tzinfo=TZ)).timestamp()
    except ValueError:return 0.0
def dlt(x):
    e=epoch(x);return dl(str(datetime.datetime.fromtimestamp(e,TZ).date())) if e else ''
def ago(ts):
    d=datetime.datetime.fromtimestamp(ts,TZ).date();n=(today()-d).days
    return 'Today' if n<=0 else 'Yesterday' if n==1 else '%d days ago'%n if n<7 else dl(str(d))
def pdate(x):
    try:return datetime.date.fromisoformat(str(x or '')[:10])
    except ValueError:return None
WORDNUM={'one':1,'two':2,'three':3,'four':4,'six':6}
def notice_days():
    s=str(ST().get('notice') or 'one (1) month').lower();m=re.search(r'(\d+)',s)
    n=int(m.group(1)) if m else next((v for k,v in WORDNUM.items() if k in s),1)
    return n*(7 if 'week' in s else 1 if 'day' in s else 30)
def rkind(r):return r.get('kind') or 'repair'
def reqs(tid,kind=None):
    R=[(k,r) for k,r in DB['requests'].items() if r.get('tenantId')==tid and (kind is None or rkind(r)==kind)]
    return sorted(R,key=lambda x:epoch(x[1].get('created') or x[1].get('date')),reverse=True)
def live_notice(tid):return next(((k,r) for k,r in reqs(tid,'notice') if r.get('status') in('sent','accepted','changed')),None)
def promise(tid,m=None):
    m=m or today().strftime('%Y-%m');d=str(today())
    return next((r for _,r in reqs(tid,'moretime') if r.get('status')=='approved' and r.get('month')==m and str(r.get('payBy',''))>=d),None)
def leak(uid,m,tid=None):
    u=used(reading(uid,m,tid),'w')
    if not u:return None
    prev=[];x=m;mi=(DB['tenants'].get(tid,{}).get('moveIn') or '')[:7]
    for _ in range(6):
        x=prevm(x)
        if x<mi:break
        v=used(reading(uid,x,tid),'w')
        if v is not None:prev.append(v)
        if len(prev)==3:break
    avg=sum(prev)/len(prev) if prev else 0
    return (u,avg) if avg>0 and u>=2*avg and u-avg>=3 else None
def unlock(phone):
    """A new PIN also ends the 15-minute wait after wrong tries."""
    a=p9(phone)
    if a:
        for k in [k for k in list(FAIL) if k=='a:'+a or k.startswith('i:') and k.endswith(':'+a) or k.startswith('d:') and DEV.get(k[2:],{}).get('a')==a]:FAIL.pop(k,None)
def tidy_pin(x):
    """A PIN copied from a message often brings spaces or a full stop along."""
    x=str(x or '')[:200];d=re.sub(r'[\s.*\u200b-\u200f\u2060\ufeff-]','',x);return d if re.fullmatch(r'[0-9]{4,8}',d) else x.strip()
try:LOGINS=json.load(open(DATA+'/logins.json'))
except(OSError,ValueError):LOGINS={}
def note_login(tid,k):
    """When a tenant last got in, or why not, for the Tenant PINs page. Call with LOCK held."""
    x=LOGINS.get(tid)
    if not isinstance(x,dict):x={}
    at=now().isoformat(timespec='minutes')
    if x.get(k)==at and k!='ok':return
    x[k]=at
    if k=='ok':x.pop('bad',None);x.pop('lock',None)
    LOGINS[tid]=x;save('logins.json',LOGINS)
def login_state(tid):
    x=LOGINS.get(tid) or {};f=lambda v:datetime.datetime.fromisoformat(v).strftime('%d %b %H:%M')
    if x.get('lock') and x['lock']>=x.get('bad',''):return 'Too many wrong tries, '+f(x['lock'])
    if x.get('bad'):return 'Wrong PIN tried, '+f(x['bad'])
    return 'Last in '+f(x['ok']) if x.get('ok') else ''
def can_login(t):
    mo=pdate(t.get('moveOut'));return mo is None or mo>=today()-datetime.timedelta(days=90)
def pin_ok(tid,pin):return pin_match(PINS.get(tid),pin)
def pin_match(p,pin):
    if not str(pin or '').isascii():return False
    if isinstance(p,dict):return bool(pin) and hmac.compare_digest(hp(pin,p['s']),p['h'])
    return isinstance(p,str) and bool(pin) and hmac.compare_digest(p,pin)
KINDS={'repair':('wrench','Repair'),'notice':('door','Notice to move out'),'moretime':('calendar','More time to pay'),'question':('help','Question')}
RS={'repair':{'open':('Received','warn'),'progress':('In progress','info'),'fixed':('Fixed','ok')},
    'notice':{'sent':('Sent','warn'),'accepted':('Date agreed','ok'),'changed':('New date suggested','info'),'withdrawn':('Withdrawn','grey'),'done':('Moved out','ok')},
    'moretime':{'sent':('Waiting for reply','warn'),'approved':('Approved','ok'),'declined':('Declined','bad')},
    'question':{'sent':('Waiting for reply','warn'),'answered':('Answered','ok')}}
UPD={'open':'Reported','progress':'In progress','fixed':'Fixed','confirmed':'You confirmed it is fixed','reopened':'You said it is still not fixed','charge':'Charge to you','waived':'Charge cancelled','ack':'You acknowledged the charge',
     'question':'You questioned the charge','reply':'Landlord replied','sent':'Sent','accepted':'Move-out date agreed','changed':'New move-out date suggested',
     'askstay':'You asked to stay','staydeclined':'Your landlord cannot cancel it','inspection':'Inspection booked','withdrawn':'Notice withdrawn','done':'Moved out','approved':'Approved','declined':'Declined','answered':'Answered','charged':'Added to your bill'}
def reopened(r):
    lu=(r.get('updates') or [{}])[-1];return rkind(r)=='repair' and (r.get('status') or 'open')=='open' and lu.get('by')=='tenant' and lu.get('status')=='reopened'
def rstatus(r):
    k=rkind(r);st=r.get('status') or ('open' if k=='repair' else 'sent')
    if reopened(r):return ('Reopened','warn')
    return RS.get(k,RS['repair']).get(st,(st.capitalize(),'grey'))
def alerts(tid):
    """Everything that happened on this tenant's account, newest first. act=True means they must answer."""
    t=DB['tenants'][tid];uid=t.get('unitId');cur=today().strftime('%Y-%m');A=[]
    def add(ts,icon,tone,title,sub='',href='',act=False):
        if ts:A.append(dict(ts=ts,icon=icon,tone=tone,title=title,sub=sub,href=href,act=act))
    for pid,p in DB['payments'].items():
        if p.get('tenantId')==tid:add(epoch(p.get('created') or p.get('date')),'check','ok',('Deposit' if p.get('dep') else 'Payment')+' received · '+kes(num(p.get('amount'))),'Receipt '+rno(p),'/receipt/'+pid)
    if not t.get('moveOut') and (t.get('moveIn') or '9')[:7]<=cur:
        b=bill(tid,cur);add(max(epoch(cur+'-01'),epoch(reading(uid,cur,tid).get('date'))),'bill','vio',ml(cur)+' bill is ready','Amount due '+kes(max(b['due'],0)),'/bill/'+cur)
    for c in DB['charges'].values():
        if c.get('tenantId')==tid and c.get('auto')=='p':add(epoch(c.get('date')),'clock','bad','Late fee added · '+kes(num(c.get('amount'))),'Rent was not paid in time','/bills')
        if c.get('tenantId')==tid and c.get('auto') in('rs','rf'):add(epoch(c.get('created') or c.get('date')),'check','ok','Reward: '+kes(-num(c.get('amount')))+' off your rent',c.get('desc') or '','/bills')
    for rid,r in reqs(tid):
        k=rkind(r);icon=KINDS.get(k,KINDS['repair'])[0];d=r.get('damage') or {}
        for u in r.get('updates',[])[1:]:
            st=u.get('status')
            if u.get('by')=='tenant' or st=='charge':continue
            pre={'repair':'Repair: ','notice':'Your notice: ','moretime':'More time to pay: ','question':'Your question: '}.get(k,'')
            add(epoch(u.get('at')),icon,'bad' if st=='declined' else 'info',pre+UPD.get(st,st or 'Update'),(u.get('note') or '')[:90],'/requests#r-'+rid)
        if d.get('status')=='awaiting':add(epoch(d.get('at')) or time.time(),'alert','warn','Repair charge to acknowledge · '+kes(num(d.get('share'))),d.get('reason') or r.get('cat') or '','/requests#r-'+rid,True)
        if k=='notice' and r.get('status')=='changed':add(epoch(r.get('changedAt')) or time.time(),'door','warn','New move-out date suggested: '+dl(r.get('proposedDate')),'Agree or ask for another date','/requests#r-'+rid,True)
    for iid,i in DB['inspections'].items():
        if i.get('tenantId')==tid and i.get('status')=='sent':
            add(epoch(i.get('sentAt')) or time.time(),'clipboard','warn','Confirm your '+('move-in' if i.get('kind')=='in' else 'move-out')+' inspection report','Check each room and confirm','/inspection/'+iid,True)
    ra=t.get('remindedAt')
    if ra and not t.get('moveOut') and time.time()-epoch(ra)<10*86400:
        due=owed_now(tid)
        if due>0:add(epoch(ra),'bell','warn','Reminder from your landlord','Please pay '+kes(due)+'.','/pay')
    lk=leak(uid,cur,tid)
    if lk:add(epoch(reading(uid,cur,tid).get('date')) or time.time(),'drop','warn','Your water use is unusually high','%s units this month, about %s usually. Check for leaks.'%(money(lk[0]),money(lk[1])),'/bills')
    A.sort(key=lambda a:-a['ts']);return A
def alert_line(a,seen):
    when='<span class="when">'+('<i class="dot" title="New"></i>' if a['ts']>seen else '')+E(ago(a['ts']))+'</span>'
    return line(a['icon'],a['tone'],a['title'],a['sub'],when,a['href'] or None)
def tiles(items):return '<div class="tiles">'+''.join('<a class="tile%s" href="%s">%s<span>%s</span></a>'%((' '+it[3]) if len(it)>3 else '',E(it[2]),ico(it[0],22),E(it[1])) for it in items)+'</div>'
CAM_OK=re.compile(r'(https?|rtsps?)://\S+$',re.I)
def cams_for(t):
    """Camera links the landlord shares with tenants (current tenants only)."""
    if t.get('moveOut'):return []
    return [c for c in (ST().get('cameras') or []) if isinstance(c,dict) and c.get('tenants') and CAM_OK.match(str(c.get('url') or '').strip())]
# ---- apps and services the landlord picked: plain links, nothing about the tenant is passed on ----
APPTONE={'ball':'ok','food':'warn','cart':'info','work':'vio','tag':'bad','car':'grey','wash':'info','gas':'warn','drop':'info','bolt':'warn','play':'bad','wrench':'grey','phone':'ok','star':'vio'}
def apps_card():
    top=loc=''
    for a in (ST().get('apps') or []):
        if not isinstance(a,dict):continue
        nm=str(a.get('name') or '').strip();to=str(a.get('to') or '').strip();off=str(a.get('offer') or '').strip();k=a.get('icon') if a.get('icon') in APPTONE else 'star';ph=p9(to)
        if not nm:continue
        if re.match(r'https?://\S+$',to,re.I):
            top+='<a href="'+E(to)+'" target="_blank" rel="noopener noreferrer"><i class="'+APPTONE[k]+'">'+ico(k,26)+'</i><span class="nm">'+E(nm)+'</span>'+('<span class="off">'+E(off)+'</span>' if off else '')+'</a>'
        elif re.fullmatch(r'[+\d\s()-]{9,20}',to) and re.fullmatch(r'[17]\d{8}',ph):
            loc+=('<div class="loc"><span class="ic '+APPTONE[k]+'">'+ico(k,20)+'</span><div class="grow"><div>'+E(nm)+'</div>'+('<div class="sub" style="color:var(--pri);font-weight:700">'+E(off)+'</div>' if off else '')+'</div>'
                  '<a class="rb ok" href="tel:+254'+ph+'" aria-label="Call '+E(nm)+'">'+ico('phone',20)+'</a><a class="rb ok" href="https://wa.me/254'+ph+'" target="_blank" rel="noopener noreferrer" aria-label="WhatsApp '+E(nm)+'">'+ico('chat',20)+'</a></div>')
    if not top and not loc:return ''
    return card(ico('star')+'Apps and services',('<div class="apps">'+top+'</div>' if top else '')+('<div class="locs" style="margin-top:14px">'+loc+'</div>' if loc else ''))
def t_cameras(tid):
    rows=''
    for c in cams_for(DB['tenants'][tid]):
        u=c['url'].strip();rtsp=u.lower().startswith('rtsp')
        rows+=('<a class="li" href="'+E(u)+'"'+('' if rtsp else ' target="_blank" rel="noopener noreferrer"')+'><span class="ic ok">'+ico('camera',20)+'</span><div class="grow"><div>'+E(c.get('name') or 'Camera')+'</div>'
               +'<div class="sub">'+('Opens in the VLC app' if rtsp else 'Opens the live video')+'</div></div><span class="chev">'+ico('chev',18)+'</span></a>')
    return tpage(tid,'home','Cameras',card(ico('camera')+'Compound cameras',rows or '<div class="empty">No cameras shared yet.</div>'),back='/')
def next_due(t):
    cur=today().strftime('%Y-%m');d=datetime.date.fromisoformat(due_date(t,cur))
    return d if d>=today() else datetime.date.fromisoformat(due_date(t,nxt(cur)))
def cal_text(t):
    u=unit_label(t)
    return ('Rent due'+(' - House '+u if u else ''),
            'Rent '+kes(rent_for(t,today().strftime('%Y-%m')))+' plus bills. Pay in the rent app: '+portal_url()+'/pay')
def ics_esc(x):return str(x).replace('\\','\\\\').replace(';','\\;').replace(',','\\,').replace('\n','\\n')
def ics_line(x):
    """Fold to 75 bytes a line, as calendars expect."""
    out=[];cur=b''
    for ch in x:
        e=ch.encode()
        if len(cur)+len(e)>(74 if out else 75):out.append(cur);cur=b''
        cur+=e
    out.append(cur)
    return '\r\n '.join(p.decode() for p in out)
def rent_ics(tid):
    t=DB['tenants'][tid];d=next_due(t);title,det=cal_text(t);stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    L=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//Rent app//EN','CALSCALE:GREGORIAN','METHOD:PUBLISH','BEGIN:VEVENT','UID:rent-'+tid+'@rent-app','DTSTAMP:'+stamp,
       'DTSTART;VALUE=DATE:'+d.strftime('%Y%m%d'),'DTEND;VALUE=DATE:'+(d+datetime.timedelta(days=1)).strftime('%Y%m%d'),'RRULE:FREQ=MONTHLY;BYMONTHDAY=%d'%due_day(t),
       'SUMMARY:'+ics_esc(title),'DESCRIPTION:'+ics_esc(det),'TRANSP:TRANSPARENT',
       'BEGIN:VALARM','ACTION:DISPLAY','DESCRIPTION:'+ics_esc('Rent is due in 2 days'),'TRIGGER:-P1DT15H','END:VALARM',
       'BEGIN:VALARM','ACTION:DISPLAY','DESCRIPTION:'+ics_esc('Rent is due today'),'TRIGGER:PT9H','END:VALARM','END:VEVENT','END:VCALENDAR']
    return '\r\n'.join(ics_line(x) for x in L)+'\r\n'
def cal_card(t):
    if t.get('moveOut'):return ''
    d=next_due(t);title,det=cal_text(t)
    g=('https://calendar.google.com/calendar/render?action=TEMPLATE&text='+quote(title)+'&dates='+d.strftime('%Y%m%d')+'/'+(d+datetime.timedelta(days=1)).strftime('%Y%m%d')
       +'&recur='+quote('RRULE:FREQ=MONTHLY;BYMONTHDAY=%d'%due_day(t))+'&details='+quote(det))
    return ('<section class="card" id="cal"><div class="h">'+ico('calendar')+'Never miss rent day</div><div class="sub" style="margin-bottom:12px">Rent is due on the '+ordinal(due_day(t))
            +' of every month. Add it to your phone’s calendar and it reminds you, even away from the house Wi-Fi.</div><div class="btns">'
            '<a class="btn ghost" href="'+E(g)+'" target="_blank" rel="noopener">'+ico('calendar',18)+'Google Calendar</a>'
            '<a class="btn ghost" href="/calendar.ics" download="rent-day.ics">'+ico('calendar',18)+'iPhone or other calendar</a></div></section>')
def wifi_of(t):
    u=(t.get('wifiUser') or '').strip();p=(t.get('wifiPass') or '').strip()
    return (u,p) if (u or p) and not t.get('moveOut') else None
def wifi_card(t):
    w=wifi_of(t)
    if not w:return ''
    s=ST();login=(s.get('wifiLogin') or '').strip();net=(s.get('wifiName') or '').strip()
    def row(k,v,cp):return ('<div class="wfrow"><div><div class="sub">'+k+'</div><div class="wfv">'+E(v)+'</div></div>'
        +('<button class="btn ghost sm" type="button" data-copy="'+E(v)+'" data-label="'+k.lower()+'">'+ico('copy',16)+'Copy</button>' if cp else '')+'</div>')
    rows=(row('Network',net,False) if net else '')+(row('Username',w[0],True) if w[0] else '')+(row('Password',w[1],True) if w[1] else '')
    btn=('<a class="btn ghost full" style="margin-top:12px" href="'+E(login)+'">'+ico('wifi',18)+'Open the Wi-Fi login page</a>') if re.match(r'https?://\S+$',login) else ''
    return '<section class="card" id="wifi"><div class="h">'+ico('wifi')+'Your Wi-Fi</div>'+rows+btn+'</section>'
# ---- on-time streak, rewards, vacant houses, welcome page ----
def known_on(r,uid):
    """Meter and garbage charges are dated the 1st but only exist once the readings are saved."""
    if r.get('on'):return max(str(r['on'])[:10],r['date'])
    if r.get('auto') in('w','e','g') and uid:
        d=str(reading(uid,r['date'][:7]).get('date') or '')[:10]
        if d>r['date']:return d
    return r['date']
def paid_by(L,day,uid=None):
    """Everything charged (and known about) by that day was paid by that day."""
    return sum(r['dr'] for r in L if r['dr'] and known_on(r,uid)<=day)-sum(r['cr'] for r in L if r['date']<=day)<=0.5
def agreed(tid,m):return next((r for _,r in reqs(tid,'moretime') if r.get('status')=='approved' and r.get('month')==m),None)
def streak(tid,L=None):
    """Months in a row paid in full by the due date (plus grace days, or the date agreed for more time). Returns (count, first month of the run)."""
    t=DB['tenants'][tid];mi=(t.get('moveIn') or '')[:7]
    if not mi or t.get('moveOut'):return 0,None
    L=ledger(tid) if L is None else L;cur=today().strftime('%Y-%m');m=cur;n=0;start=None;g=datetime.timedelta(days=grace())
    while m>=mi:
        dd=datetime.date.fromisoformat(due_date(t,m))
        if m==mi and pdate(t.get('moveIn')) and pdate(t['moveIn'])>dd:dd=pdate(t['moveIn'])
        cut=dd+g;pr=agreed(tid,m);pb=pdate(pr.get('payBy')) if pr else None
        if pb and pb>cut:cut=pb
        if dd>today():pass   # its rent is not due yet
        elif cut>=today():
            if paid_by(L,str(today()),t.get('unitId')):n+=1;start=m
        elif paid_by(L,str(cut),t.get('unitId')):n+=1;start=m
        else:break
        m=prevm(m)
    return n,start
def rewards_given():
    s=ST();return {c.get('key') for c in DB['charges'].values() if c.get('auto') in('rs','rf') and c.get('key')}|set(s.get('rewardSkip') or [])
def reward_run(tid):
    """The on-time run, and which of its months still count toward the next reward: those after the last month already rewarded (or skipped).
    Rewards are remembered by month, so a change to the grace days or an old payment cannot make one due twice."""
    n,start=streak(tid);last='';run=[]
    for k in rewards_given():
        x=str(k).split(':')
        if len(x)==4 and x[0]=='rs' and x[1]==tid and re.fullmatch(r'\d{4}-\d\d',x[2]):
            m=x[2]
            for _ in range(int(num(x[3]))-1):m=nxt(m)
            last=max(last,m)
    m=start
    for _ in range(n):run.append(m);m=nxt(m)
    return n,[m for m in run if m>last],bool(run) and last==run[-1]
def rewards_due():
    """Rewards the tenants have earned that the landlord has not given (or skipped) yet."""
    s=ST();out=[];done=rewards_given();N=int(num(s.get('streakMonths')));A=num(s.get('streakReward'));R=num(s.get('referReward'))
    for tid,t in DB['tenants'].items():
        if t.get('moveOut'):continue
        if N>0 and A>0:
            n,rem,_=reward_run(tid)
            if len(rem)>=N:out.append(dict(kind='streak',tid=tid,months=n-len(rem)+N,amount=A,key='rs:%s:%s:%d'%(tid,rem[0],N)))   # one at a time; the next shows once this is given
        rid=t.get('referredBy');mi=pdate(t.get('moveIn'))
        if R>0 and rid and rid!=tid and rid in DB['tenants'] and not DB['tenants'][rid].get('moveOut') and mi and mi<=today():
            key='rf:'+tid
            if key not in done:out.append(dict(kind='refer',tid=rid,friend=tid,friendName=t.get('name') or '',amount=R,key=key))
    return out
def streak_card(tid,t):
    if t.get('moveOut'):return ''
    s=ST();N=int(num(s.get('streakMonths')));A=num(s.get('streakReward'));n,rem,fresh=reward_run(tid);rw=N>0 and A>0
    if n<1 and not rw:return ''
    h='<div class="streak"><span class="flame" aria-hidden="true">'+('🔥' if n else '⭐')+'</span><div><b>'+('%d month%s paid on time'%(n,'' if n==1 else 's') if n else 'Start your on-time streak')+'</b><div class="sub">'+('in a row' if n else 'Pay by the due date every month')+'</div></div></div>'
    if rw:
        ready=len(rem)>=N;fresh=fresh and not ready and any(str(c.get('key') or '').startswith('rs:'+tid+':') for c in DB['charges'].values());k=N if ready or fresh else len(rem);left=N-k
        h+='<div class="dots" aria-hidden="true">'+''.join('<i class="on"></i>' if i<k else '<i></i>' for i in range(N))+'</div>'
        if ready or fresh:msg='You earned '+kes(A)+' off your rent'+('! Your landlord will add it to your bill.' if ready else ': it is on your bill.')
        else:msg='%d more month%s on time earns you %s off your rent.'%(left,'' if left==1 else 's',kes(A))
        h+='<div class="sub" style="margin-top:8px">'+msg+'</div>'
    return card(ico('check')+'On-time streak',h,'streakc')
def vacant_units():
    d=str(today());occ={t.get('unitId') for t in DB['tenants'].values() if t.get('unitId') and (not t.get('moveOut') or t['moveOut']>d)}
    return sorted([(u,x) for u,x in DB['units'].items() if u not in occ],key=lambda z:str(z[1].get('label','')))
def refer_card(tid,t):
    if t.get('moveOut'):return ''
    V=vacant_units()
    if not V:return ''
    s=ST();R=num(s.get('referReward'));ph=msisdn(s.get('phone'));first=(t.get('name') or '').split()[0] if t.get('name') else ''
    houses=', '.join('House '+str(x.get('label') or '?') for _,x in V[:3]);rents={num(x.get('rent')) for _,x in V[:3] if num(x.get('rent'))}
    msg=('Hi! There is a house free at '+(s.get('name') or 'our place')+(', '+s['address'] if s.get('address') else '')+': '+houses
         +(' ('+kes(min(rents))+' a month)' if len(rents)==1 else '')+'.\n'+('Call or WhatsApp the landlord on '+tel_show(ph)+'.\n' if ph else '')
         +('Say '+first+' from House '+unit_label(t)+' sent you.' if first else ''))
    body=('<div style="font-weight:800">'+E(houses)+(' is' if len(V[:3])==1 else ' are')+' free</div><div class="sub" style="margin:4px 0 12px">Know someone looking for a house? Share it with them'
          +(': you get '+kes(R)+' off your rent when they move in.' if R>0 else '.')+'</div>'
          '<a class="btn wa full" href="https://wa.me/?text='+quote(msg)+'" target="_blank" rel="noopener">'+ico('chat',18)+'Share on WhatsApp</a>')
    return card(ico('home')+'Refer a friend',body)
def welcome_card(t):
    mi=pdate(t.get('moveIn'))
    if t.get('moveOut') or not mi or (today()-mi).days>30:return ''
    return card(ico('home')+'Welcome to '+E(ST().get('name') or 'your new home'),'<div class="sub" style="margin-bottom:12px">Paying rent, Wi-Fi, garbage day, house rules and emergency numbers, all in one place.</div><a class="btn ghost full" href="/welcome">Open the welcome page</a>')
PHONE_RE=re.compile(r'(\+?\d[\d\s-]{1,14}\d)')
def em_line(x):
    m=PHONE_RE.search(x)
    if not m:return '<div class="li"><span class="ic grey">'+ico('phone',20)+'</span><div class="grow">'+E(x)+'</div></div>'
    num_=re.sub(r'[\s-]','',m[1]);label=(x[:m.start()]+x[m.end():]).strip(' :-–—,') or 'Call'
    return '<a class="li" href="tel:'+E(num_)+'"><span class="ic bad">'+ico('phone',20)+'</span><div class="grow"><div>'+E(label)+'</div><div class="sub">'+E(m[1])+'</div></div><span class="chev">'+ico('chev',18)+'</span></a>'
def contact_html(t):
    s=ST();ph=p9(s.get('phone'));ll=s.get('landlord') or s.get('collector') or s.get('name') or 'Landlord';unit=unit_label(t)
    h='<div style="font-weight:800">'+E(ll)+'</div>'
    if len(ph)==9:h+=('<div class="sub" style="margin-bottom:10px">'+E(s.get('phone'))+'</div><div class="btns"><a class="btn ghost" href="tel:+254'+ph+'">'+ico('phone',18)+'Call</a>'
                      '<a class="btn wa" href="https://wa.me/254'+ph+'?text='+quote('Hello,\nThis is '+(t.get('name') or '')+(' from House '+unit if unit else '')+'.\n')+'">'+ico('chat',18)+'WhatsApp</a></div>')
    return h
def t_welcome(tid):
    t=DB['tenants'][tid];s=ST();w=s.get('welcome') or {};cur=today().strftime('%Y-%m')
    msg=(w.get('msg') or '').strip()
    body=card('','<div style="font-size:20px;font-weight:800">Welcome to '+E(s.get('name') or 'your new home')+' 👋</div><div style="margin-top:6px"'+('>'+E(msg).replace('\n','<br>') if msg else ' class="sub">Everything you need about living here, in one place.')+'</div>')
    label,no,extra=pay_label(t)
    kv=[('Rent',kes(rent_for(t,cur))+' a month'),('Due','On the '+ordinal(due_day(t))+' of every month')]+([(label,no)] if no else [])
    body+=card(ico('wallet')+'Paying rent','<div class="kv">'+''.join('<span>'+E(a)+'</span><span>'+E(b)+'</span>' for a,b in kv)+'</div>'
               +('<div class="sub" style="margin-top:8px">Or pay with an M-Pesa prompt right here in the app.</div>' if mp_on() else '')
               +'<a class="btn ghost full" href="/pay" style="margin-top:12px">'+ico('wallet',18)+'Go to Pay</a>')
    if wifi_of(t):body+=card(ico('wifi')+'Wi-Fi','<a class="btn ghost full" href="/me#wifi">'+ico('wifi',18)+'See your Wi-Fi login</a>')
    elif (s.get('wifiName') or '').strip():body+=card(ico('wifi')+'Wi-Fi','<div>Network: <b>'+E(s['wifiName'])+'</b></div><div class="sub">Ask your landlord for the login.</div>')
    if (w.get('garbage') or '').strip():body+=card(ico('bin')+'Garbage collection','<div>'+E(w['garbage']).replace('\n','<br>')+'</div>')
    rules=[x.strip().lstrip('-•*').strip() for x in (w.get('rules') or '').split('\n') if x.strip()]
    if rules:body+=card(ico('clipboard')+'House rules','<ol class="rules">'+''.join('<li>'+E(x)+'</li>' for x in rules)+'</ol>')
    em=[x.strip() for x in (w.get('emergency') or '').split('\n') if x.strip()]
    if em:body+=card(ico('alert')+'Emergency numbers',''.join(em_line(x) for x in em))
    body+=card(ico('user')+'Your landlord',contact_html(t))
    body+=card(ico('help')+'Need something?',tiles([('wrench','Report a repair','/req/repair'),('help','Ask a question','/req/question')]))
    return tpage(tid,'me','Welcome',body,back='/me')
def door_art(label,lit,col):
    p=''.join('<rect x="%d" y="%d" width="40" height="40" rx="5" fill="%s"%s/>'%(9+46*(n%2),49+46*(n//2),'#ffd25e' if n<lit else '#24543f',' class="lamp"' if n<lit else '') for n in range(4))
    return ('<svg width="250" height="290" viewBox="0 0 250 290"><rect x="0" y="40" width="104" height="104" rx="12" fill="#0d3526"/>'+p+'<rect x="0" y="150" width="104" height="10" rx="5" fill="#0d3526"/>'
        '<path d="M34 252h34l-5 38H39z" fill="#ff9c8a"/><path d="M51 252c-14-12-16-26-8-38 8 10 11 22 8 38zM51 252c2-18 10-28 24-30 0 16-8 26-24 30z" fill="#8fd9b4"/>'
        '<path d="M130 290V108a56 56 0 0 1 112 0v182z" fill="#0d3526"/><path d="M140 290V108a46 46 0 0 1 92 0v182z" fill="'+col+'"/><circle cx="216" cy="196" r="6" fill="#0d3526"/>'
        '<text'+(' class="door-l"' if len(label)>5 else '')+' x="186" y="134" text-anchor="middle" font-family="Bricolage,Onest,sans-serif" font-weight="700" font-size="'+str(34 if len(label)<=3 else 24 if len(label)<=5 else 15)+'" fill="#10211a">'+(E(label) if len(label)<=10 else '')+'</text></svg>')
def hero_card(tid,t,b,cur,pay=True):
    s=ST();due=b['due'];total=b['total'];paid=b['paid'];dd=due_date(t,cur);days=(datetime.date.fromisoformat(dd)-today()).days;pr=promise(tid,cur) or promise(tid,prevm(cur))
    back=max(0,b['bf']-paid) if days>0 else 0   # from earlier months, still unpaid
    if due>0:
        amt_label,amt='Amount due',due
        if pr:when='Agreed: pay by '+dl(pr.get('payBy'));tone,st='info','More time agreed'
        elif back>0:when=kes(back)+' is overdue'+(' · '+kes(due-back)+' more due '+dl(dd) if due-back>0.5 else '');tone,st='bad','Overdue'
        elif days>0:when='Due in %d day%s · %s'%(days,'' if days==1 else 's',dl(dd));tone,st=('warn','Partly paid') if paid>0 else ('info','Not paid yet')
        elif days==0:when='Due today';tone,st=('warn','Partly paid') if paid>0 else ('warn','Due today')
        else:when='%d day%s late · was due %s'%(-days,'' if days==-1 else 's',dl(dd));tone,st='bad','Overdue'
    else:
        amt_label,amt=('All paid up',0) if round(due)==0 else ('In credit',-due);when='Nothing to pay right now' if round(due)==0 else 'You have paid ahead';tone,st='ok','Paid'
    if t.get('moveOut'):when=('You moved out on ' if gone(t) else 'You are moving out on ')+dl(t.get('moveOut'))
    pct=100 if total<=0 or due<=0 else max(0,min(100,round(paid/total*100)))
    h='<div class="row"><span class="sub" style="font-weight:700">'+amt_label+'</span><span class="pill '+tone+'">'+st+'</span></div>'
    h+='<div class="big">KES <span data-count="%d">%s</span></div>'%(round(amt),money(amt))
    h+='<div class="sub" style="display:flex;align-items:center;gap:6px;margin-top:4px">'+ico('clock',15)+E(when)+'</div>'
    nm=nxt(cur);nr=rent_for(t,nm)
    if due<=0 and not t.get('moveOut') and nr>0:
        ahead=max(0,-due);p2=max(0,min(100,round(ahead/nr*100)))
        h+='<div class="bar ok"><i data-w="%d"></i></div><div class="sub">%s of %s put aside for %s rent</div>'%(p2,kes(ahead),kes(nr),ml(nm).split()[0])
    elif total>0:h+='<div class="bar %s"><i data-w="%d"></i></div><div class="sub">Paid %s of %s this month</div>'%(tone,pct,kes(paid),kes(total))
    pen=num(s.get('penaltyAmt'))
    if due>0 and pen>0 and not pr and not back:
        lastday=datetime.date.fromisoformat(dd)+datetime.timedelta(days=grace())
        if today()<=lastday:h+='<div class="late warn">Pay by '+dl(str(lastday))+' to avoid a '+kes(pen)+' late fee.</div>'
    act=''
    if pay and due>0:act='<a class="btn full" href="/pay" style="margin-top:14px">'+ico('wallet',18)+'Pay now</a>'+('' if pr or gone(t) else '<a class="btn wonly" href="/req/moretime">Ask for more time</a>')
    elif pay and due<=0 and not t.get('moveOut') and nr>0 and (mp_on() or pay_label(t)[1]):act='<a class="btn ghost full" href="/pay" style="margin-top:14px">'+ico('wallet',18)+'Pay ahead</a>'
    if act:h+='<div class="acts">'+act+'</div>'
    if not pay:return card('',h)
    now_=owed_now(tid);lit,col=(4,'#8fd9b4') if due<=0.5 else (4,'#cfe0ff') if now_<=0.5 else (2,'#ffd25e') if paid>0 else (0,'#ff9c8a')   # the same lights and door the landlord sees
    return card('','<div class="in">'+h+'</div><div class="art" aria-hidden="true">'+door_art(unit_label(t),lit,col)+'</div>','hero')
A2HS=('<section class="card" id="a2hs" hidden><div class="h">'+ico('home')+'Keep this on your phone</div>'
      '<div class="sub" style="margin-bottom:10px">Add this page to your Home screen and it opens like an app — no typing next time.</div>'
      '<div class="flow" style="margin:0 0 12px"><span>Chrome ⋮ menu</span><i>›</i><span>Add to Home screen</span><i>›</i><span>Add</span></div>'
      '<button class="btn ghost full" type="button" onclick="try{localStorage.setItem(\'a2hs\',\'1\')}catch(e){}this.closest(\'section\').hidden=true">Done</button></section>'
      '<script>(()=>{let d=false;try{d=localStorage.getItem("a2hs")==="1"}catch(e){}if(!d&&!matchMedia("(display-mode: standalone)").matches)document.getElementById("a2hs").hidden=false})()</script>')
def t_home(tid):
    t=DB['tenants'][tid];s=ST();cur=today().strftime('%Y-%m');L=ledger(tid);b=bill(tid,cur,L)
    first=(t.get('name') or '').split()[0] if t.get('name') else ''
    body=hero_card(tid,t,b,cur)
    A=alerts(tid);seen=SEEN.get(tid,0);acts=[a for a in A if a['act']]
    left=right=''   # at(n,…) is the order on a phone
    if isinstance(PINS.get(tid),dict) and PINS[tid].get('w'):left+=at(1,card(ico('lock')+'Choose a stronger PIN','<div class="sub" style="margin-bottom:10px">Your PIN is easy to guess. Choose a new one with 6 digits.</div><a class="btn ghost full" href="/me#pin">Change my PIN</a>','act'))
    if acts:left+=at(2,card(ico('alert')+'Needs your answer',''.join(line(a['icon'],a['tone'],a['title'],a['sub'],'',a['href']) for a in acts),'act'))
    left+=at(4,'' if gone(t) else apps_card())
    for n in active_notices()[:2]:
        left+=at(6,card(ico('megaphone')+E(n.get('title')),'<div>'+E(n.get('body')).replace('\n','<br>')+'</div><div class="sub" style="margin-top:8px">'+dl(n.get('date'))+'</div>','notice'))
    news=[a for a in A if not a['act']][:6]
    if news:left+=at(8,card(ico('bell')+'New for you',''.join(alert_line(a,seen) for a in news)))
    left+='<div class="wonly">'+usage_card(t,cur,tid)+'</div>'
    if b['items'] or round(b['bf']):right+='<div class="wonly">'+card(ico('bill')+E(ml(cur).split()[0])+' bill<a class="more" href="/bill/'+cur+'">Open</a>',bill_lines(b))+'</div>'
    right+=at(3,welcome_card(t))+at(5,streak_card(tid,t))
    ph=p9(s.get('phone'));nt=live_notice(tid)
    T=[('file','Statement','/statement'),('help','Ask a question','/req/question')] if gone(t) else [('wrench','Report a problem','/req/repair'),('door','Your notice','/requests#r-'+nt[0]) if nt else ('door','Give notice','/req/notice'),
       ('file','Statement','/statement'),('phone','Call landlord','tel:+254'+ph) if len(ph)==9 else ('help','Ask a question','/req/question')]
    T+=([('wifi','Wi-Fi login','/me#wifi')] if wifi_of(t) else [])+([('camera','Compound cameras','/cameras')] if cams_for(t) else [])
    if len(T)%2:T[-1]=T[-1][:3]+('wide',)
    right+=at(9,card(ico('dots')+'Shortcuts',tiles(T)))+at(7,refer_card(tid,t))+at(10,A2HS)
    body+='<div class="col">'+left+'</div><div class="col">'+right+'</div>'
    SEEN[tid]=time.time();save('seen.json',SEEN)
    return tpage(tid,'home',E(greet()+(', '+first if first else '')),body)
def t_pay(tid):
    t=DB['tenants'][tid];cur=today().strftime('%Y-%m');L=ledger(tid);b=bill(tid,cur,L)
    op=[x for x in mp_open(tid) if time.time()-x['ts']<86400]
    warn=card(ico('clock')+'Not confirmed yet','<div>Your prompt for <b>'+kes(op[0]['amount'])+'</b> is not confirmed by M-Pesa yet.</div><div class="sub" style="margin-top:4px">If the money left your M-Pesa, do not pay again. It will show here once it is confirmed.</div>','act') if op else ''
    body=hero_card(tid,t,b,cur,pay=False)+warn+pay_card(t,b['due'])+cal_card(t)
    P=sorted([(pid,p) for pid,p in DB['payments'].items() if p.get('tenantId')==tid],key=lambda x:(x[1].get('date',''),x[1].get('created',0)),reverse=True)
    tot=sum(num(p.get('amount')) for _,p in P)
    rows=''.join(line('check','ok',rno(p)+' · '+kes(num(p.get('amount')))+(' · Deposit' if p.get('dep') else ''),dl(p.get('date'))+' · '+(p.get('method') or '')+((' · '+p['ref']) if p.get('ref') else ''),'','/receipt/'+pid) for pid,p in P)
    body+=('<section class="card" id="receipts"><div class="h">'+ico('receipt')+'Your receipts<span class="more" style="color:var(--mute)">'+kes(tot)+' paid</span></div>'
           +(rows or '<div class="empty">No payments recorded yet.</div>')+'</section>')
    return tpage(tid,'pay','Pay rent',body)
def month_opts(t,sel):
    mi=(t.get('moveIn') or str(today()))[:7];m=today().strftime('%Y-%m');out=[]
    while m>=mi and len(out)<120:out.append('<option value="%s"%s>%s</option>'%(m,' selected' if m==sel else '',ml(m)));m=prevm(m)
    return ''.join(out)
def statement_form(t):
    cur=today().strftime('%Y-%m');mi=(t.get('moveIn') or cur)[:7];frm=max(mi,prevm(prevm(cur)))
    return card(ico('file')+'Statement','<div class="sub" style="margin-bottom:4px">Every charge and payment for the months you choose. Print it or save it as a PDF.</div>'
        '<form action="/statement" method="get"><div class="two"><div><label class="f" for="s_from">From</label><select id="s_from" name="from">'+month_opts(t,frm)+'</select></div>'
        '<div><label class="f" for="s_to">To</label><select id="s_to" name="to">'+month_opts(t,cur)+'</select></div></div>'
        '<button class="btn ghost full" style="margin-top:12px">'+ico('print',18)+'Open statement</button></form>')
def dshort(d):
    x=pdate(d);return x.strftime('%d %b') if x else ''
def statement_html(tid,frm,to):
    t=DB['tenants'][tid];L=ledger(tid)
    rows=[r for r in L if frm<=r['date'][:7]<=to];bal=sum(r['dr']-r['cr'] for r in L if r['date'][:7]<frm);opening=bal;tdr=tcr=0
    x='<div class="slip wide">'+slip_head('ACCOUNT STATEMENT','Period',ml(frm)+('' if frm==to else ' – '+ml(to)),'Printed',dl(str(today())))
    x+='<div class="b">Tenant: '+E(t.get('name'))+'</div><div>House: '+E(unit_label(t))+'</div><hr>'
    x+='<table class="st"><thead><tr><th>Date</th><th>Details</th><th class="n">Charged</th><th class="n">Paid</th><th class="n">Balance</th></tr></thead><tbody>'
    x+='<tr><td>'+dshort(frm+'-01')+'</td><td>Balance brought forward</td><td></td><td></td><td class="n">'+m2(opening)+'</td></tr>'
    for r in rows:
        bal+=r['dr']-r['cr'];tdr+=r['dr'];tcr+=r['cr']
        if r['cr']:
            p=DB['payments'].get(r.get('id'),{});d=' · '.join(x_ for x_ in['Payment',rno(p) if p.get('rno') else '',p.get('method') or '',p.get('ref') or ''] if x_)
        else:
            n,dt,_,_=describe(r);d=n+(' — '+dt if dt else '')
        x+='<tr><td>'+dshort(r['date'])+'</td><td>'+E(d)+'</td><td class="n">'+(m2(r['dr']) if r['dr'] else '')+'</td><td class="n">'+(m2(r['cr']) if r['cr'] else '')+'</td><td class="n">'+m2(bal)+'</td></tr>'
    x+='</tbody></table><hr><div class="lr"><span>Total charged</span><span>'+m2(tdr)+'</span></div><div class="lr"><span>Total paid</span><span>'+m2(tcr)+'</span></div><hr class="d">'
    x+='<div class="lr b xl"><span>'+('BALANCE DUE' if bal>0.005 else 'CREDIT' if bal<-0.005 else 'BALANCE')+'</span><span>KES '+m2(abs(bal))+'</span></div>'
    return x+'<hr><div class="c sm">'+E(ST().get('receiptFooter') or 'Thank you.')+'</div></div>'
def period(t,q):
    cur=today().strftime('%Y-%m');mi=(t.get('moveIn') or cur)[:7]
    g=lambda k,d:(q.get(k) or [d])[0] if re.fullmatch(r'\d{4}-\d{2}',(q.get(k) or [''])[0]) else d
    frm,to=g('from',max(mi,prevm(prevm(cur)))),g('to',cur)
    frm,to=max(mi,min(frm,cur)),max(mi,min(to,cur))
    return (to,frm) if frm>to else (frm,to)
def t_statement(tid,q):
    frm,to=period(DB['tenants'][tid],q)
    btns='<div class="btns noprint" style="max-width:640px;margin:0 auto 12px"><button class="btn" type="button" onclick="print()">'+ico('print',18)+'Print / save PDF</button><a class="btn ghost" href="/bills">Back</a></div>'
    return tpage(tid,'bills','Statement','<div style="padding-top:20px">'+statement_html(tid,frm,to)+'</div>'+btns,back='/bills')
def admin_statement(tid,q):
    frm,to=period(DB['tenants'][tid],q)
    return (HEAD('Statement')+'<body class="plain" style="padding:16px 12px">'+statement_html(tid,frm,to)
            +'<div class="btns noprint" style="max-width:640px;margin:0 auto 12px"><button class="btn" type="button" onclick="print()">'+ico('print',18)+'Print / save PDF</button><a class="btn ghost" href="/admin">Back to app</a></div>'+TJS+'</body></html>')
def dmg_v(d):return '%s|%g|%s'%(d.get('at') or '',num(d.get('share')),d.get('via') or '')   # which version of the charge the tenant is looking at
def damage_block(rid,r,d):
    st=d.get('status');lab,cls={'awaiting':('Needs your answer','warn'),'acknowledged':('Acknowledged','ok'),'questioned':('Questioned','bad'),'waived':('Cancelled','grey'),'charged':('Charged','ok')}.get(st,(st or '','grey'))
    via={'bill':'Added to your bill after you acknowledge it' if st=='awaiting' else 'Added to your bill','deposit':'Taken from your deposit when you move out'}.get(d.get('via'),'')
    h='<div class="dmg"><div class="row"><b>Your share: '+kes(num(d.get('share')))+'</b><span class="pill '+cls+'">'+E(lab)+'</span></div>'
    if d.get('reason'):h+='<div style="margin-top:6px">'+E(d['reason'])+'</div>'
    if num(d.get('total'))>num(d.get('share')):h+='<div class="sub">Total repair cost '+kes(num(d['total']))+'</div>'
    if st!='waived':h+='<div class="sub" style="margin-top:4px">'+E(via)+'</div>'
    if st=='questioned' and d.get('question'):h+='<div class="sub" style="margin-top:6px">You said: '+E(d['question'])+'</div>'
    if d.get('reply'):h+='<div class="reply"><b>Landlord:</b> '+E(d['reply'])+'</div>'
    if st=='awaiting':
        h+=('<form data-post="/t/act" style="margin-top:10px"><input type="hidden" name="what" value="damage"><input type="hidden" name="v" value="'+E(dmg_v(d))+'"><input type="hidden" name="id" value="'+E(rid)+'">'
            '<label class="f" for="q_'+E(rid)+'">If you disagree, say why</label><textarea id="q_'+E(rid)+'" name="text" rows="2" maxlength="1000" placeholder="Only needed if you question it"></textarea>'
            '<button class="btn full" style="margin-top:10px" name="action" value="ack">'+ico('check',18)+'I acknowledge</button><button class="btn ghost full" style="margin-top:8px" name="action" value="question">Question it</button>'+wa_hint()+'</form>')
    return h+'</div>'
def req_card(rid,r):
    k=rkind(r);icon,kname=KINDS.get(k,KINDS['repair']);lab,cls=rstatus(r)
    title=(r.get('cat') or 'Repair') if k=='repair' else kname;sub=('Reported by your landlord · ' if r.get('source')=='landlord' else '')+dl(r.get('date'))
    h=('<div class="row"><span style="display:flex;align-items:center;gap:10px"><span class="ic '+cls+'">'+ico(cat_icon(r.get('cat')) if k=='repair' else icon,20)+'</span>'
       '<span><b>'+E(title)+'</b><br><span class="sub">'+E(sub)+'</span></span></span><span class="pill '+cls+'">'+E(lab)+'</span></div>')
    kv=[]
    if k=='notice':
        kv=[('Moving out on',dl(r.get('moveDate')))]
        if r.get('status')=='changed':kv.append(('Landlord suggests',dl(r.get('proposedDate'))))
        if r.get('inspection'):kv.append(('Inspection',dl(r.get('inspection'))+(' at '+r['inspectionTime'] if r.get('inspectionTime') else '')))
        if r.get('refundPhone'):kv.append(('Deposit refund to',tel_show(r.get('refundPhone'))))
    if k=='moretime':kv=[('Pay by',dl(r.get('payBy'))),('Amount',kes(num(r.get('amount'))))]
    if kv:h+='<div class="kv" style="margin-top:10px">'+''.join('<span>'+E(a)+'</span><span>'+E(b)+'</span>' for a,b in kv)+'</div>'
    if k=='question' and r.get('about'):h+='<div class="sub" style="margin-top:8px">About: '+E(r['about'])+'</div>'
    if r.get('text'):h+='<div style="margin-top:8px">'+E(r['text']).replace('\n','<br>')+'</div>'
    if r.get('reply'):h+='<div class="reply"><b>Landlord:</b> '+E(r['reply'])+'</div>'
    ph=[x for x in [r.get('photo')]+list(r.get('photos') or []) if x]
    if ph:h+='<div class="photos">'+''.join('<a href="/t/file/'+E(p)+'"><img src="/t/file/'+E(p)+'" alt="Photo"></a>' for p in ph)+'</div>'
    d=r.get('damage') or {}
    if d.get('payer') in('tenant','split') and d.get('status'):h+=damage_block(rid,r,d)
    if k=='repair' and r.get('status')=='fixed' and not r.get('confirmed'):
        fx=[u for u in r.get('updates') or [] if u.get('status')=='fixed'];fat=epoch(fx[-1].get('at')) if fx else 0
        if not fat or time.time()-fat<45*86400:
            h+=('<form data-post="/t/act" class="fixq"><input type="hidden" name="what" value="repair"><input type="hidden" name="id" value="'+E(rid)+'">'
                '<div style="font-weight:800;margin-bottom:8px">Is it working now?</div><button class="btn full" name="action" value="ok">'+ico('check',18)+'Yes, it’s fixed</button>'
                '<label class="f" for="nf_'+E(rid)+'" style="margin-top:12px">Still broken? Say what’s wrong</label><textarea id="nf_'+E(rid)+'" name="text" rows="2" maxlength="1000" placeholder="e.g. It is leaking again"></textarea>'
                '<button class="btn ghost full" style="margin-top:8px" name="action" value="reopen">Still not fixed</button>'+wa_hint()+'</form>')
    if k=='notice' and r.get('status')=='changed':
        h+=('<form data-post="/t/act" style="margin-top:10px"><input type="hidden" name="what" value="notice"><input type="hidden" name="id" value="'+E(rid)+'">'
            '<button class="btn full" name="action" value="agree">'+ico('check',18)+'Agree to '+dl(r.get('proposedDate'))+'</button>'+wa_hint()+'</form>')
    if k=='notice' and r.get('status') in('sent','accepted','changed'):
        ok_=r.get('status')=='accepted'
        if ok_ and r.get('wantStay'):h+='<div class="late info">You asked to stay. Waiting for your landlord to answer.</div>'
        else:h+=('<form data-post="/t/act" data-confirm="'+('Ask your landlord to cancel your notice? The date was already agreed, so they must say yes.' if ok_ else 'Withdraw your notice? You will stay in the house.')+'" style="margin-top:8px"><input type="hidden" name="what" value="notice"><input type="hidden" name="id" value="'+E(rid)+'">'
            '<button class="btn out full" name="action" value="withdraw">'+('Ask to stay' if ok_ else 'Withdraw notice')+'</button></form>')
    tl=''.join('<div><b>'+E(UPD.get(u.get('status'),u.get('status') or ''))+'</b> · '+dlt(u.get('at'))+(' — '+E(u.get('note')) if u.get('note') else '')+'</div>' for u in r.get('updates',[]))
    return '<div class="li rq" id="r-'+E(rid)+'">'+h+('<div class="tl">'+tl+'</div>' if tl else '')+'</div>'
def from_tenant(t,body,path=''):
    u=unit_label(t)
    return 'Hello,\nThis is '+(t.get('name') or '')+(' from House '+u if u else '')+'.\n'+body+'\n\nOpen it here:\n'+admin_url()+path
def wa_link(text):
    """WhatsApp to the landlord with the message ready (empty when no landlord phone is set)."""
    ph=p9(ST().get('phone'));return 'https://wa.me/254'+ph+'?text='+quote(text) if len(ph)==9 and text else ''
def wa_hint():return '<div class="sub wahint">'+ico('chat',15)+'Your landlord gets it in the app and on WhatsApp.</div>' if len(p9(ST().get('phone')))==9 else ''
def req_msg(t,r,rid=''):
    k=rkind(r)
    if k=='notice':body='I have given notice in the rent app to move out on '+dl(r.get('moveDate'))+'.'
    elif k=='moretime':body='I have asked in the rent app for more time to pay: '+kes(num(r.get('amount')))+' by '+dl(r.get('payBy'))+'.'
    elif k=='question':body='I have sent a question in the rent app'+(' about '+r['about'] if r.get('about') else '')+':\n'+(r.get('text') or '')
    else:body='I have reported a repair in the rent app: '+(r.get('cat') or '')+(' — '+r['text'] if r.get('text') else '')
    return from_tenant(t,body,'#requests/'+rid if rid else '#requests')
def t_requests(tid,sent='',opened=False):
    t=DB['tenants'][tid];s=ST();body='';r=DB['requests'].get(sent)
    if r and r.get('tenantId')==tid:
        url=wa_link(req_msg(t,r,sent))
        if url and opened:body+=at(1,card(ico('check')+'Sent to your landlord','<div class="sub">They see it in their app. WhatsApp opened with your message — tap Send there if you have not.</div><a class="btn ghost full" style="margin-top:10px" href="'+E(url)+'">'+ico('chat',18)+'Open WhatsApp again</a>','okc'))
        else:body+=at(1,card(ico('check')+'Sent to your landlord','<div class="sub">They see it in their app and reply here.</div>'+('<a class="btn wa full" style="margin-top:10px" href="'+E(url)+'">'+ico('chat',18)+'Also tell them on WhatsApp</a>' if url else ''),'okc'))
    R=reqs(tid);waits=[(k,x) for k,x in R if (x.get('damage') or {}).get('status')=='awaiting' or (rkind(x)=='notice' and x.get('status')=='changed')]
    ins=[(k,i) for k,i in DB['inspections'].items() if i.get('tenantId')==tid and i.get('status')=='sent']
    if waits or ins:
        body+=at(2,card(ico('alert')+'Needs your answer',''.join(req_card(k,x) for k,x in waits)+''.join(line('clipboard','warn','Confirm your '+('move-in' if i.get('kind')=='in' else 'move-out')+' inspection report','Check each room and confirm','','/inspection/'+k) for k,i in ins),'act'))
    nt=live_notice(tid)
    asks=at(3,card(ico('chat')+'What do you need?',tiles(([] if gone(t) else [('wrench','Report a repair','/req/repair'),('door','Your notice to move out','#r-'+nt[0]) if nt else ('door','Give notice to move out','/req/notice')])+[
        ('calendar','Ask for more time to pay','/req/moretime'),('help','Ask a question','/req/question')])))
    wk={k for k,_ in waits};rest=[(k,x) for k,x in R if k not in wk]
    body+=at(4,card(ico('clock')+'Your requests',''.join(req_card(k,x) for k,x in rest) or '<div class="empty">Nothing sent yet.</div>'))
    return tpage(tid,'requests','Requests','<div class="col">'+body+'</div><div class="col">'+asks+'</div>')
REPAIR_JS="""<script>(()=>{const f=document.getElementById('rq');if(!f)return;const inp=document.getElementById('rq_photo'),prev=document.getElementById('rq_prev');let photo='';
const shrink=file=>new Promise((res,rej)=>{const u=URL.createObjectURL(file),img=new Image();img.onload=()=>{const k=Math.min(1,1280/Math.max(img.width,img.height)),c=document.createElement('canvas');c.width=Math.round(img.width*k);c.height=Math.round(img.height*k);c.getContext('2d').drawImage(img,0,0,c.width,c.height);URL.revokeObjectURL(u);res(c.toDataURL('image/jpeg',.8))};img.onerror=rej;img.src=u});
inp.addEventListener('change',async()=>{const file=inp.files[0];if(!file)return;prev.textContent='Preparing photo…';try{photo=await shrink(file);prev.innerHTML='<img src="'+photo+'" alt=""> Photo added — tap to change'}catch(e){photo='';prev.textContent='Could not read that photo — try another'}});
f.addEventListener('submit',async e=>{e.preventDefault();const b=f.querySelector('button[type=submit]'),c=f.querySelector('input[name=cat]:checked'),text=document.getElementById('rq_text').value.trim();if(!text&&!photo){toast('Describe the problem or add a photo');return}b.disabled=true;b.textContent='Sending…';try{const r=await fetch('/t/request',{method:'POST',headers:{'Content-Type':'application/json','X-T':'1'},body:JSON.stringify({cat:c?c.value:'Other',text,photo})});const j=await r.json().catch(()=>({}));if(!r.ok)throw new Error(j.error||'Could not send — try again');const wo=j.wa?window.openWA(j.wa):false;location.href='/requests?sent='+encodeURIComponent(j.id||'')+(wo?'&wa=1':'')}catch(err){toast(err.message);b.disabled=false;b.textContent='Send to landlord'}});})();</script>"""
def moved_page(tid):return tpage(tid,'requests','Requests',card('','<div class="empty">You have moved out of this house. For anything else, ask your landlord a question.</div><a class="btn ghost full" href="/req/question">Ask a question</a>'),back='/requests')
def t_req_repair(tid):
    if gone(DB['tenants'][tid]):return moved_page(tid)
    s=ST();ph=p9(s.get('phone'))
    cats=''.join('<input type="radio" name="cat" id="c%d" value="%s"%s><label for="c%d">%s%s</label>'%(i,E(n),' checked' if i==0 else '',i,ico(ic,22),E(n)) for i,(n,ic) in enumerate(CATS))
    form=('<form id="rq" novalidate><div class="cats" role="radiogroup" aria-label="What is the problem about?">'+cats+'</div>'
          '<label class="f" for="rq_text">What is wrong?</label><textarea id="rq_text" rows="3" maxlength="1000" placeholder="e.g. The kitchen tap is leaking"></textarea>'
          '<label class="photo" for="rq_photo"><span id="rq_prev" style="display:flex;align-items:center;gap:10px">'+ico('camera')+'Add a photo (optional)</span></label><input id="rq_photo" type="file" accept="image/*" style="display:none">'
          '<button class="btn full" type="submit">Send to landlord</button>'+wa_hint()+'</form>')
    if len(ph)==9:form+='<div class="sub" style="margin-top:10px">Emergency (fire, flooding, break-in)? <a href="tel:+254'+ph+'">Call the landlord</a> right away.</div>'
    return tpage(tid,'requests','Report a repair',card(ico('wrench')+'What is the problem?',form),back='/requests').replace('</body>',REPAIR_JS+'</body>')
def t_req_notice(tid):
    if gone(DB['tenants'][tid]):return moved_page(tid)
    t=DB['tenants'][tid];s=ST();nt=live_notice(tid)
    if nt:return tpage(tid,'requests','Notice to move out',card('',req_card(*nt)),back='/requests')
    first=today()+datetime.timedelta(days=notice_days());dep=num(t.get('deposit'))
    info=('<div class="kv"><span>Notice period</span><span>'+E(s.get('notice') or 'One (1) month')+'</span><span>Earliest date</span><span>'+dl(str(first))+'</span>'
          '<span>Rent</span><span>Charged until the rent month you leave in ends</span><span>Deposit held</span><span>'+(kes(dep) if dep else 'None recorded')+'</span></div>'
          '<div class="sub" style="margin-top:10px">Your deposit is refunded after the move-out inspection, less any unpaid rent, bills or damage.</div>')
    reasons=['Moving to another area','Need a bigger or smaller house','Cost of rent','Bought or built a house','Problems with the house','Other']
    form=('<form data-post="/t/req"><input type="hidden" name="kind" value="notice">'
          '<label class="f" for="n_date">Moving out on</label><input id="n_date" name="moveDate" type="date" min="'+str(first)+'" value="'+str(first)+'" required>'
          '<label class="f" for="n_reason">Main reason</label><select id="n_reason" name="reason">'+''.join('<option>'+E(x)+'</option>' for x in reasons)+'</select>'
          '<label class="f" for="n_tel">M-Pesa number for your deposit refund</label><input id="n_tel" name="refundPhone" type="tel" value="'+E(tel_show(msisdn(t.get('phone'))) or t.get('phone') or '')+'">'
          '<label class="f" for="n_note">Anything else (optional)</label><textarea id="n_note" name="text" rows="2" maxlength="500"></textarea>'
          '<button class="btn full" style="margin-top:14px">'+ico('send',18)+'Send notice</button>'+wa_hint()+'</form>')
    return tpage(tid,'requests','Give notice',card(ico('door')+'Before you give notice',info)+card(ico('calendar')+'Your notice',form),back='/requests')
def t_req_moretime(tid):
    t=DB['tenants'][tid];cur=today().strftime('%Y-%m');b=bill(tid,cur);due=b['due']
    ex=next(((k,r) for k,r in reqs(tid,'moretime') if r.get('month')==cur and r.get('status') in('sent','approved')),None)
    if ex:return tpage(tid,'requests','More time to pay',card('',req_card(*ex)),back='/requests')
    if due<=0:return tpage(tid,'requests','More time to pay',card('','<div class="empty">You have nothing to pay right now.</div>'),back='/requests')
    lo=today()+datetime.timedelta(days=1);hi=today()+datetime.timedelta(days=30)
    info=('<div class="kv"><span>Amount due</span><span>'+kes(due)+'</span><span>Due date</span><span>'+dl(due_date(t,cur))+'</span></div>'
          '<div class="sub" style="margin-top:10px">If your landlord agrees, no late fee is added before the date you choose.</div>')
    form=('<form data-post="/t/req"><input type="hidden" name="kind" value="moretime">'
          '<div class="two"><div><label class="f" for="m_date">I will pay by</label><input id="m_date" name="payBy" type="date" min="'+str(lo)+'" max="'+str(hi)+'" value="'+str(min(hi,lo+datetime.timedelta(days=6)))+'"></div>'
          '<div><label class="f" for="m_amt">Amount (KES)</label><input id="m_amt" name="amount" type="text" inputmode="numeric" value="'+str(int(-(-due//1)))+'"></div></div>'
          '<label class="f" for="m_note">Why do you need more time?</label><textarea id="m_note" name="text" rows="2" maxlength="500" placeholder="e.g. My salary comes on the 10th"></textarea>'
          '<button class="btn full" style="margin-top:14px">'+ico('send',18)+'Ask landlord</button>'+wa_hint()+'</form>')
    return tpage(tid,'requests','More time to pay',card(ico('wallet')+'This month',info)+card(ico('calendar')+'Your request',form),back='/requests')
def t_req_question(tid,about=''):
    cur=today().strftime('%Y-%m');b=bill(tid,cur);about=about.strip()[:120]
    opts=[describe(r)[0]+' — '+ml(cur) for r in b['items']]+[ml(cur)+' bill',ml(prevm(cur))+' bill','A payment or receipt','Something else']
    if about and about not in opts:opts=[about]+opts
    form=('<form data-post="/t/req"><input type="hidden" name="kind" value="question"><label class="f" for="qa">About</label><select id="qa" name="about">'
          +''.join('<option%s>%s</option>'%(' selected' if o==about else '',E(o)) for o in opts)+'</select>'
          '<label class="f" for="qt">Your question</label><textarea id="qt" name="text" rows="4" maxlength="1000" placeholder="e.g. My water units look too high this month"></textarea>'
          '<button class="btn full" style="margin-top:14px">'+ico('send',18)+'Send question</button>'+wa_hint()+'</form>')
    return tpage(tid,'requests','Ask a question',card(ico('help')+'Ask your landlord',form),back='/requests')
COND={'good':('Good','ok'),'fair':('Fair','warn'),'damaged':('Damaged','bad')}
def t_inspection(tid,iid):
    i=DB['inspections'][iid];out=i.get('kind')=='out';kind='Move-out' if out else 'Move-in';rows='';st=i.get('status')
    for it in i.get('items',[]):
        lab,cls=COND.get(it.get('cond'),('Not checked','grey'))
        rows+=('<div class="li" style="display:block"><div class="row"><b>'+E(it.get('room'))+'</b><span class="pill '+cls+'">'+lab+'</span></div>'
               +('<div class="sub" style="margin-top:4px">'+E(it.get('note'))+'</div>' if it.get('note') else '')
               +('<div class="sub">Charge: '+kes(num(it['charge']))+'</div>' if num(it.get('charge')) and it.get('cond')=='damaged' else '')
               +('<div class="photos">'+''.join('<a href="/t/file/'+E(p)+'"><img src="/t/file/'+E(p)+'" alt="Photo of '+E(it.get('room'))+'"></a>' for p in it.get('photos',[]))+'</div>' if it.get('photos') else '')+'</div>')
    head=('<div class="kv"><span>Date</span><span>'+dl(i.get('date'))+'</span><span>House</span><span>'+E(unit_label(DB['tenants'][tid]))+'</span></div>'
          +('<div style="margin-top:8px">'+E(i.get('notes')).replace('\n','<br>')+'</div>' if i.get('notes') else ''))
    body=card(ico('clipboard')+'Report',head)
    if out:
        D=[it for it in i.get('items',[]) if it.get('cond')=='damaged'];tot=sum(num(it.get('charge')) for it in D)
        if D:body+=card(ico('alert')+'Damage found','<div class="sub" style="margin-bottom:6px">'+('%s will be taken from your deposit.'%kes(tot) if tot else 'Your landlord found this damage.')+'</div>'
                        +''.join(line('alert','bad',it.get('room'),it.get('note') or '',kes(num(it.get('charge'))) if num(it.get('charge')) else '') for it in D),'act')
        else:body+=card(ico('check')+'No damage found','<div class="sub">Your deposit is refunded less any unpaid rent and bills.</div>','okc')
    body+=card(ico('home')+'Room by room',rows or '<div class="empty">No items.</div>')
    if st=='sent':
        yes='I acknowledge' if out else 'I confirm this report'
        body+=card(ico('check')+('Before you leave' if out else 'Is this right?'),'<form data-post="/t/act"><input type="hidden" name="what" value="inspection"><input type="hidden" name="v" value="'+E(i.get('sentAt'))+'"><input type="hidden" name="id" value="'+E(iid)+'">'
            '<label class="f" for="ia">If you disagree, say why</label><textarea id="ia" name="text" rows="2" maxlength="1000" placeholder="e.g. The bathroom tap was already loose when I moved in"></textarea>'
            '<button class="btn full" style="margin-top:12px" name="action" value="ack">'+ico('check',18)+yes+'</button><button class="btn ghost full" style="margin-top:8px" name="action" value="question">Question it</button>'+wa_hint()+'</form>')
    elif st=='questioned':body+=card(ico('help')+'You questioned this report','<div class="sub">You said: '+E(i.get('question'))+'</div><div class="sub" style="margin-top:6px">Your landlord will check it and send it to you again.</div>')
    else:body+=card('','<div class="sub">You '+('acknowledged' if out else 'confirmed')+' this report on '+dlt(i.get('ackAt'))+'.'+(' Your comment: '+E(i.get('ackText')) if i.get('ackText') else '')+'</div>')
    return tpage(tid,'me',kind+' inspection',body,back='/me')
def t_me(tid):
    t=DB['tenants'][tid];s=ST();unit=unit_label(t);cur=today().strftime('%Y-%m')
    prof=('<div class="row" style="justify-content:flex-start;gap:14px"><span class="ic ok" style="width:56px;height:56px;border-radius:50%;font-weight:800;font-size:20px">'+E(initials(t.get('name')))+'</span>'
          '<div><div style="font-weight:800;font-size:18px">'+E(t.get('name'))+'</div><div class="sub">'+E(tel_show(msisdn(t.get('phone'))) or t.get('phone'))+(' · House '+E(unit) if unit else '')+'</div></div></div>')
    dd=due_day(t);pen=num(s.get('penaltyAmt'))
    kv=[('Moved in',dl(t.get('moveIn'))),('Rent',kes(rent_for(t,cur))+' a month'),('Rent due','On the '+ordinal(dd)+' of every month'),('Notice to leave',s.get('notice') or 'One (1) month, in writing')]
    if pen:kv.append(('Late fee',kes(pen)+' if unpaid %d days after the due date'%grace()))
    ten='<div class="kv">'+''.join('<span>'+E(k)+'</span><span>'+E(v)+'</span>' for k,v in kv)+'</div>'+('' if t.get('moveOut') else '<a class="btn ghost full" style="margin-top:12px" href="/pay#cal">'+ico('calendar',18)+'Add rent day to my calendar</a><a class="btn ghost full" style="margin-top:8px" href="/welcome">'+ico('home',18)+'House info and rules</a>')
    dep=num(t.get('deposit'));held=[r for _,r in reqs(tid) if (r.get('damage') or {}).get('via')=='deposit' and r['damage'].get('status') in('acknowledged','charged') and not r['damage'].get('applied')]
    dh='<div class="big" style="font-size:26px">'+kes(dep)+'</div><div class="sub">Refunded when you move out, less any unpaid rent, bills or damage.</div>'
    if held:dh+='<div class="sub" style="margin-top:8px;font-weight:700">To be taken from it:</div>'+''.join(line('alert','warn',r['damage'].get('reason') or r.get('cat') or 'Repair','',kes(num(r['damage'].get('share')))) for r in held)
    mo=t.get('moveOutInfo')
    if mo:
        dh+=('<div class="kv" style="margin-top:12px"><span>Owed at move-out</span><span>'+kes(num(mo.get('owed')))+'</span><span>Deductions</span><span>'+kes(num(mo.get('dt')))+'</span>'
             +('<span>Refund due</span><span>'+kes(num(mo.get('refund')))+'</span>' if num(mo.get('still'))<=0 else '<span>Still to pay</span><span>'+kes(num(mo.get('still')))+'</span>')+'</div>')
        rs=mo.get('refundSent')
        if rs:dh+='<div class="late ok" style="margin-top:10px">Refund sent on '+dl(rs.get('date'))+(' · '+E(rs.get('ref')) if rs.get('ref') else '')+'</div>'
    I=sorted([(k,i) for k,i in DB['inspections'].items() if i.get('tenantId')==tid and i.get('status') in('sent','acknowledged','questioned')],key=lambda x:x[1].get('date',''),reverse=True)
    ins=''.join(line('clipboard',{'sent':'warn','questioned':'bad'}.get(i.get('status'),'ok'),('Move-in' if i.get('kind')=='in' else 'Move-out')+' inspection',dl(i.get('date'))+{'sent':' · needs your answer','questioned':' · you questioned it'}.get(i.get('status'),' · confirmed'),'','/inspection/'+k) for k,i in I)
    docs=''.join(line('file','vio',d.get('label') or 'Document',(d.get('name') or '')+(' · '+dl(d.get('added')) if d.get('added') else ''),'','/t/file/'+E(d['asset'])) for d in t.get('docs',[]) if d.get('asset'))
    wa=t.get('whatsapp') or t.get('phone') or ''
    msgs=card(ico('chat')+'Messages','<div class="sub" style="margin-bottom:4px">Alerts show on your Home page. Your landlord also sends updates to this WhatsApp number.</div>'
        '<form data-post="/t/whatsapp"><label class="f" for="wa_no">WhatsApp number</label><input id="wa_no" name="number" type="tel" value="'+E(tel_show(msisdn(wa)) or wa)+'">'
        '<button class="btn ghost full" style="margin-top:10px">Save number</button></form>')
    pin=card(ico('lock')+'Change your PIN','<form id="pin" data-post="/t/pin" autocomplete="off"><label class="f" for="p0">Current PIN</label><input id="p0" name="current" type="password" inputmode="numeric" autocomplete="current-password">'
        '<div class="two"><div><label class="f" for="p1">New PIN</label><input id="p1" name="new" type="password" inputmode="numeric" maxlength="6" autocomplete="new-password"></div>'
        '<div><label class="f" for="p2">New PIN again</label><input id="p2" name="confirm" type="password" inputmode="numeric" maxlength="6" autocomplete="new-password"></div></div>'
        '<div class="sub" style="margin-top:6px">6 digits, not easy to guess (not 123456). Your landlord will not see it. Other phones logged in to your account are logged out.</div><button class="btn ghost full" style="margin-top:10px">Change PIN</button></form>')
    ph=p9(s.get('phone'));ll=s.get('landlord') or s.get('collector') or s.get('name') or 'Landlord'
    cont='<div style="font-weight:800">'+E(ll)+'</div>'+('<div class="sub" style="margin-bottom:10px">'+E(s.get('phone'))+'</div><div class="btns"><a class="btn ghost" href="tel:+254'+ph+'">'+ico('phone',18)+'Call</a><a class="btn wa" href="https://wa.me/254'+ph+'?text='+quote('Hello,\nThis is '+(t.get('name') or '')+' from House '+unit+'.\n')+'">'+ico('chat',18)+'WhatsApp</a></div>' if len(ph)==9 else '')
    body=(card('',prof)+wifi_card(t)+card(ico('home')+'Your tenancy',ten)+card(ico('wallet')+'Your deposit',dh)
          +(card(ico('clipboard')+'Inspection reports',ins) if ins else '')
          +card(ico('file')+'Your documents',docs or '<div class="empty">No documents yet. Ask your landlord for a copy of your agreement.</div>')
          +msgs+pin+card(ico('phone')+'Your landlord',cont))
    body+='<a class="btn out full" href="/logout" style="margin:4px 0 16px">'+ico('logout',18)+'Log out</a>'
    return tpage(tid,'me','My account',body)
def night():
    """The house at night on the login page. A drawing only: it says nothing about who lives here or who has paid."""
    w=lambda x,y,on:'<rect x="%d" y="%d" width="13" height="17" rx="2" fill="%s"%s/><rect x="%d" y="%d" width="13" height="17" rx="2" fill="%s"%s/><rect x="%d" y="%d" width="34" height="3" rx="1.5" fill="#0d3526"/>'%(x,y,*(('#ffd25e',' class="lamp"') if on else ('#24543f','')),x+15,y,*(('#ffd25e',' class="lamp"') if on else ('#24543f','')),x-3,y+20)
    d=lambda x,c:'<path d="M%d 180v-39a14 14 0 0 1 28 0v39z" fill="#0d3526"/><path d="M%d 180v-39a11 11 0 0 1 22 0v39z" fill="%s"/><circle cx="%d" cy="158" r="1.8" fill="#0d3526"/>'%(x,x+3,c,x+20)
    return ('<svg viewBox="0 0 340 180" aria-hidden="true"><circle cx="292" cy="26" r="15" fill="#fff3cf"/><circle cx="285" cy="21" r="13" fill="#0d3526"/>'
        +''.join('<circle cx="%d" cy="%d" r="1.3" fill="#b9d3c6"/>'%p for p in((24,30),(62,10),(118,18),(190,8),(238,22),(322,66),(12,84)))
        +'<rect x="38" y="40" width="264" height="140" rx="10" fill="#174634"/><rect x="30" y="34" width="280" height="10" rx="5" fill="#24543f"/><rect x="38" y="106" width="264" height="4" fill="#24543f"/>'
        +''.join(w(x,62,on) for x,on in((56,1),(108,0),(156,1),(204,1),(254,0)))+w(104,128,1)+w(208,128,1)+d(58,'#8fd9b4')+d(156,'#ffd25e')+d(258,'#ff9c8a')
        +'<path d="M12 164h16l-2 16H14z" fill="#ff9c8a"/><path d="M20 164c-7-6-8-13-4-19 4 5 5 11 4 19zM20 164c1-9 5-14 12-15 0 8-4 13-12 15z" fill="#8fd9b4"/></svg>')
NIGHT=night()
def login_page(kind,msg='',nxt=''):
    biz=E(ST().get('name') or 'Rent')
    if kind=='tenant':
        action,heading,foot='/login','Tenant login','Your PIN was sent to you by your landlord on WhatsApp.'
        fields=('<label class="f" for="ph">Your phone number</label><input id="ph" name="phone" type="tel" inputmode="tel" autocomplete="tel" placeholder="07XX XXX XXX" required>'
                '<label class="f" for="pin">PIN</label><input id="pin" name="pin" type="password" inputmode="numeric" autocomplete="current-password" placeholder="Your PIN" required>'
                +('<input type="hidden" name="next" value="'+E(nxt)+'">' if nxt else ''))
    else:
        action,heading,foot='/admin/login','Landlord login',''
        fields='<label class="f" for="pw">Password</label><input id="pw" name="password" type="password" autocomplete="current-password" required>'
    return (HEAD(heading)+'<body class="plain"><div class="login gate"><div class="scene"><div class="nm">'+biz+'</div>'+NIGHT+'</div><div class="side"><form class="card" method="post" action="'+action+'" onsubmit="if(location.hash)this.action+=location.hash"><h1>'+heading+'</h1>'
            +('<div class="err" role="alert">'+E(msg)+'</div>' if msg else '')+fields+'<button class="btn full" style="margin-top:16px">Log in</button>'
            +('<p class="sub" style="text-align:center;margin:12px 0 0">'+foot+'</p>' if foot else '')+'</form></div></div>'+TJS+'</body></html>')
def tenant_login(msg='',nxt=''):return login_page('tenant',msg,nxt)
def safe_next(x):return x if re.fullmatch(r'/(?![/\\])[\w\-./?=&%#]*',x or '') else '/'
def admin_login(msg=''):return login_page('admin',msg)
def sniff(raw):
    if raw[:4]==b'%PDF':return 'application/pdf'
    if raw[:4]==b'\x89PNG':return 'image/png'
    if raw[8:12]==b'WEBP':return 'image/webp'
    if raw[:3]==b'GIF':return 'image/gif'
    return 'image/jpeg'
def sniff_file(p):
    with open(p,'rb') as f:return sniff(f.read(16))
def tenant_files(tid):
    t=DB['tenants'].get(tid,{});F={d.get('asset') for d in t.get('docs',[]) if d.get('asset')}
    for r in DB['requests'].values():
        if r.get('tenantId')==tid:F|={x for x in [r.get('photo')]+list(r.get('photos') or []) if x}
    mi=(t.get('moveIn') or '9')[:7];mo=(t.get('moveOut') or '9999')[:7]
    for rk_,rd in DB['readings'].items():
        if t.get('unitId') and rd.get('unitId')==t.get('unitId') and mi<=str(rd.get('month') or '')<=mo and rd_owner(rk_,rd) in(None,tid):F|={rd.get('wPhoto'),rd.get('ePhoto')}-{None,''}
    for i in DB['inspections'].values():
        if i.get('tenantId')==tid and i.get('status') in('sent','acknowledged','questioned'):
            for it in i.get('items',[]):F|=set(it.get('photos') or [])
    return F
def ins_body(i):return json.dumps([i.get('date'),i.get('notes') or '',[[x.get('room'),x.get('cond') or '',x.get('note') or '',x.get('photos') or [],num(x.get('charge'))] for x in i.get('items') or []]])
def keep_answers(c,i,new):
    """The landlord app saves whole records from a copy up to 5 seconds old; keep what a tenant answered meanwhile."""
    old=DB[c].get(i) if c in DB else None
    if not isinstance(old,dict) or not isinstance(new,dict):return new
    if c=='requests':
        od,nd=old.get('damage') or {},new.get('damage') or {}
        if od.get('at') and od.get('at')==nd.get('at') and nd.get('status')=='awaiting' and od.get('status') in('acknowledged','questioned'):new['damage']=nd=od
        if od.get('status')=='acknowledged' and nd.get('status')=='acknowledged' and dmg_v(od)!=dmg_v(nd):new['damage']=nd=od
        if od and nd.get('status') not in('acknowledged','charged'):DB['charges'].pop('r_'+i,None)
        have={(u.get('at'),u.get('status')) for u in new.get('updates') or []}
        extra=[u for u in old.get('updates') or [] if u.get('by')=='tenant' and (u.get('at'),u.get('status')) not in have]
        if extra:
            new['updates']=sorted((new.get('updates') or [])+extra,key=lambda u:epoch(u.get('at')))
            last=extra[-1]
            if rkind(old)=='notice' and last.get('status') in('accepted','withdrawn'):new['status']=old.get('status');new['moveDate']=old.get('moveDate')
            if rkind(old)=='notice' and last.get('status')=='askstay':new['wantStay']=old.get('wantStay')
            if rkind(old)=='repair' and last.get('status')=='reopened':new['status']=old.get('status');new.pop('confirmed',None)
            if rkind(old)=='repair' and last.get('status')=='confirmed':new['confirmed']=old.get('confirmed')
    elif c=='inspections':
        ans=('status','ackAt','ackText','question','qAt');same=ins_body(old)==ins_body(new);resent=old.get('sentAt')!=new.get('sentAt')
        if old.get('history'):new['history']=old['history']
        if old.get('status') in('acknowledged','questioned') and (resent or not same):  # keep the version the tenant answered, as proof
            new['history']=(old.get('history') or [])+[{k_:old.get(k_) for k_ in ans+('sentAt','date','items','notes')}]
        if not resent and old.get('status') in('sent','acknowledged','questioned') and new.get('status')!='draft':
            if same:
                for k_ in ans:
                    if k_ in old:new[k_]=old[k_]
            else:
                for k_ in ans:new.pop(k_,None)
                new['status']='draft'  # changed after it was sent: the tenant must be sent the new version
    elif c=='tenants':
        if old.get('whatsapp') and 'whatsapp' not in new:new['whatsapp']=old['whatsapp']
    return new
def keep_settings(new):
    old=DB['settings'];lb=old.get('lastBackup')
    if lb and str(new.get('lastBackup') or '')<lb:new['lastBackup']=lb
    new['rnoMax']=max(int(num(new.get('rnoMax'))),int(num(old.get('rnoMax'))))
    return new
def backup_zip():
    """Makes the backup in a file. Only the first line holds the records; photos are added while others go on using the app."""
    with LOCK:J=[(n,json.dumps(o)) for n,o in(('db.json',DB),('pins.json',PINS),('stk.json',STK))]
    out=DATA+'/backup-'+secrets.token_hex(6)+'.tmp'
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for n,o in J:z.writestr(n,o)
        for n in('log.old.jsonl','log.jsonl'):
            if os.path.exists(DATA+'/'+n):z.write(DATA+'/'+n,n)
        for n in sorted(os.listdir(DATA+'/files')):
            if re.fullmatch(r'\w+',n):
                try:z.write(DATA+'/files/'+n,'files/'+n,zipfile.ZIP_STORED)
                except FileNotFoundError:pass
        z.writestr('README.txt','Rent app backup made '+now().strftime('%d %b %Y %H:%M')+'. Restore it in the landlord app: More, Backup, Restore from backup.\n')
    return out
def restore_zip(raw):
    """Read and check the whole backup first. Nothing changes unless all of it is good."""
    bad=lambda why:ValueError(why)
    try:
        z=zipfile.ZipFile(io.BytesIO(raw));names=set(z.namelist())
        if sum(i.file_size for i in z.infolist())>2_000_000_000:raise bad('it is too large')
        if z.testzip():raise bad('part of it is damaged')
        d=json.loads(z.read('db.json'));pins=json.loads(z.read('pins.json')) if 'pins.json' in names else {};stk=json.loads(z.read('stk.json')) if 'stk.json' in names else {}
    except(KeyError,zipfile.BadZipFile,UnicodeDecodeError,json.JSONDecodeError,NotImplementedError,RuntimeError,EOFError,zipfile.zlib.error):raise bad('it is damaged or not from this app')
    D=lambda x:isinstance(x,dict)
    if not D(d) or not D(d.get('tenants')) or not D(d.get('settings',{})):raise bad('it is not a backup from this app')
    for c in COLS+['voided']:
        if not D(d.get(c,{})) or not all(D(x) for x in d.get(c,{}).values()):raise bad('its '+c+' are damaged')
    if not D(pins) or not all(isinstance(x,str) or D(x) and isinstance(x.get('s'),str) and isinstance(x.get('h'),str) for x in pins.values()):raise bad('its PINs are damaged')
    if not D(stk) or not all(D(x) for x in stk.values()):raise bad('its M-Pesa records are damaged')
    tmp=DATA+'/restore-'+secrets.token_hex(4);os.makedirs(tmp)
    try:
        nf=0
        for n in names:
            m=re.fullmatch(r'files/(\w+)',n)
            if m:
                with z.open(n) as a,open(tmp+'/'+m[1],'wb') as fh:shutil.copyfileobj(a,fh)
                nf+=1
        with LOCK:
            keep=DATA+'/backup/before-restore-'+now().strftime('%Y%m%d-%H%M%S');os.makedirs(keep,exist_ok=True)
            for n in('db.json','pins.json','stk.json'):
                if os.path.exists(DATA+'/'+n):shutil.copyfile(DATA+'/'+n,keep+'/'+n)
            hi=next_rno()-1
            for n in os.listdir(tmp):os.replace(tmp+'/'+n,DATA+'/files/'+n)
            DB.clear();DB.update(d)
            for c in COLS+['settings','voided']:DB.setdefault(c,{})
            DB['settings']['rnoMax']=max(hi,int(num(DB['settings'].get('rnoMax'))))   # receipts given after that backup keep their numbers
            PINS.clear();PINS.update(pins);STK.clear();STK.update(stk)
            for k in [k for k,x in SESS.items() if x[0]!='*']:SESS.pop(k,None)
            commit();save('pins.json',PINS);save('stk.json',STK);sess_save();log('Backup restored','%d tenants, %d photos and documents'%(len(DB['tenants']),nf))
    finally:shutil.rmtree(tmp,ignore_errors=True)
    return nf
SHIM="""<script>(()=>{const subs=[];let data=null,ver='',bad=0;window.RENT_ONLINE=true;
const api=async(m,u,b,raw)=>{const r=await fetch(u,{method:m,headers:{'X-App':'1',...(raw?{'Content-Type':raw}:{})},body:raw?b:b&&JSON.stringify(b)});if(r.status===401){location.href='/admin';throw 0}if(!r.ok)throw new Error('Server error '+r.status);return r.json()};
const net=ok=>{bad=ok?0:bad+1;const on=ok||bad<2;if(on!==window.RENT_ONLINE){window.RENT_ONLINE=on;dispatchEvent(new Event('rentnet'))}};
const fire=()=>data&&subs.forEach(s=>{const j=JSON.stringify(data[s.k]);if(s.j!==j){s.j=j;s.f(JSON.parse(j))}});
const pull=async()=>{try{const j=await api('GET','/api/db?v='+ver);net(true);if(!j.same){data=j.db;ver=j.v;fire()}}catch(e){net(false)}};window.RENT_PULL=pull;
const sub=(k,f)=>{subs.push({k,f});data?fire():pull()};setInterval(()=>{if(!document.hidden)pull()},5000);document.addEventListener('visibilitychange',()=>{if(!document.hidden)pull()});
const db={collection:c=>({doc:i=>({set:async o=>{await api('PUT','/api/db/'+c+'/'+i,o);await pull()},delete:async()=>{await api('DELETE','/api/db/'+c+'/'+i);await pull()}}),onSnapshot:f=>sub(c,o=>f({docs:Object.entries(o).map(([id,v])=>({id,data:()=>v})),metadata:{fromCache:false}}))}),
doc:()=>({set:async o=>{await api('PUT','/api/db/meta/settings',o);await pull()},onSnapshot:f=>sub('settings',o=>f({exists:true,data:()=>o}))})};
const caps={db,user:{canEdit:async()=>true},downloads:{save:async({filename,data})=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([data],{type:data.type}));a.download=filename;a.click()}},
assets:{upload:async(b,{type})=>api('POST','/api/upload',b,type),delete:async i=>api('DELETE','/api/file/'+i)}};
window.claude={use:async n=>caps[n]};window.RENT_SERVER=true;})();</script>"""
# ---- M-Pesa prompt (STK push) to the landlord's till ----
# Switched on by environment variables in the deployment (never kept in the repo):
#   MPESA_KEY, MPESA_SECRET  consumer key and secret of the live Daraja app
#   MPESA_PASSKEY            Lipa na M-Pesa Online passkey that Safaricom sends after going live
#   MPESA_SHORTCODE          store number (head office number) of the Buy Goods till; for a Paybill, the paybill number
#   MPESA_TILL               the till number tenants pay to (leave out for a Paybill)
#   MPESA_ENV=sandbox        optional: test against Safaricom's sandbox
#   MPESA_CALLBACK_URL       optional: public https address of this app (e.g. a Cloudflare Tunnel hostname) so
#                            receipts get the M-Pesa code at once. Without it, payments are confirmed by asking Safaricom.
MP={k:(os.environ.get('MPESA_'+k) or '').strip() for k in('KEY','SECRET','PASSKEY','SHORTCODE','TILL','ENV','CALLBACK_URL','BASE','WAIT')}
MP_NEED=('KEY','SECRET','PASSKEY','SHORTCODE')
def mp_on():return all(MP[k] for k in MP_NEED)
MP_BASE=(MP['BASE'] or ('https://sandbox.safaricom.co.ke' if MP['ENV'].lower()=='sandbox' else 'https://api.safaricom.co.ke')).rstrip('/')
MP_WAIT=int(num(MP['WAIT']) or 150)  # seconds to keep checking one prompt
MP_CB_FALLBACK='https://medsuite.co.ke/rent/cb'  # Safaricom needs some https address; its reply there is not used
MP_TOKEN=['',0.0];MP_STATE={'ok':None,'msg':''};STK=load('stk.json',{})
MP_MSG={'1':'There is not enough money in that M-Pesa account for this amount.','1032':'The prompt was cancelled on the phone.',
    '1037':'The phone did not answer in time. Make sure it is on and unlocked, then try again.','1019':'The prompt expired before it was answered. Try again.',
    '2001':'The M-Pesa PIN was wrong. Try again.','1001':'Another M-Pesa request is open on that phone. Finish it, then try again.',
    '1025':'M-Pesa could not send the prompt. Try again.','9999':'M-Pesa could not send the prompt. Try again.'}
def msisdn(x):
    d=re.sub(r'\D','',str(x or ''))
    if d.startswith('254'):d=d[3:]
    elif d.startswith('0'):d=d[1:]
    return '254'+d if re.fullmatch(r'[17]\d{8}',d) else ''
def tel_show(m):m=str(m or '');return '0%s %s %s'%(m[3:6],m[6:9],m[9:]) if len(m)==12 and m.startswith('254') else m
def mp_cb_token():return hashlib.sha256(('cb:'+MP['PASSKEY']).encode()).hexdigest()[:32]
def mp_callback():
    base=MP['CALLBACK_URL'].rstrip('/');return base+'/pay/cb/'+mp_cb_token() if base else MP_CB_FALLBACK
def mp_http(path,body=None,auth=None):
    if auth is None:auth='Bearer '+mp_token()
    data=None if body is None else json.dumps(body).encode()
    req=urllib.request.Request(MP_BASE+path,data=data,headers={'Authorization':auth,**({'Content-Type':'application/json'} if data else {})})
    try:
        with urllib.request.urlopen(req,timeout=30) as r:raw,code=r.read(),r.status
    except urllib.error.HTTPError as x:raw,code=x.read(),x.code
    try:return code,json.loads(raw or b'{}')
    except ValueError:return code,{'errorMessage':'Unexpected reply from Safaricom (HTTP %s)'%code}
def mp_token():
    if MP_TOKEN[0] and MP_TOKEN[1]>time.time():return MP_TOKEN[0]
    code,r=mp_http('/oauth/v1/generate?grant_type=client_credentials',auth='Basic '+base64.b64encode((MP['KEY']+':'+MP['SECRET']).encode()).decode())
    if code!=200 or not r.get('access_token'):raise RuntimeError(r.get('errorMessage') or 'Safaricom did not accept MPESA_KEY / MPESA_SECRET (HTTP %s)'%code)
    MP_TOKEN[:]=[r['access_token'],time.time()+int(num(r.get('expires_in')) or 3599)-120];return MP_TOKEN[0]
def mp_pw():
    ts=now().strftime('%Y%m%d%H%M%S');return base64.b64encode((MP['SHORTCODE']+MP['PASSKEY']+ts).encode()).decode(),ts
def mp_push(tid,amount,phone):
    unit=re.sub(r'[^A-Za-z0-9 ]','',unit_label(DB['tenants'][tid]))[:12].strip() or 'Rent';pw,ts=mp_pw();till=MP['TILL']
    code,r=mp_http('/mpesa/stkpush/v1/processrequest',{'BusinessShortCode':MP['SHORTCODE'],'Password':pw,'Timestamp':ts,
        'TransactionType':'CustomerBuyGoodsOnline' if till else 'CustomerPayBillOnline','Amount':amount,'PartyA':phone,'PartyB':till or MP['SHORTCODE'],
        'PhoneNumber':phone,'CallBackURL':mp_callback(),'AccountReference':unit,'TransactionDesc':('Rent '+unit)[:13]})
    if code==200 and str(r.get('ResponseCode'))=='0' and r.get('CheckoutRequestID'):return r
    if code==401:MP_TOKEN[1]=0
    raise RuntimeError(r.get('errorMessage') or r.get('ResponseDescription') or 'HTTP %s'%code)
def mp_query(cid):
    pw,ts=mp_pw();return mp_http('/mpesa/stkpushquery/v1/query',{'BusinessShortCode':MP['SHORTCODE'],'Password':pw,'Timestamp':ts,'CheckoutRequestID':cid})
def mp_save():
    cut=time.time()-14*86400
    for k in[k for k,e in STK.items() if e.get('ts',0)<cut]:STK.pop(k,None)
    save('stk.json',STK)
def mp_paid(k,code=''):
    """Record a confirmed prompt as a payment once; a later M-Pesa code is added to the same payment."""
    e=STK[k];code=code or e.get('code','');p=DB['payments'].get(e.get('pid') or '')
    if e.get('pid') in DB['voided']:return   # the landlord cancelled it
    if p is not None:
        if code and not p.get('ref'):p['ref']=code;commit()
        e.update(st='paid',msg='');return
    taken={x.get('pid') for x in STK.values()}
    same=next((pid for pid,q in DB['payments'].items() if code and q.get('ref')==code),None)
    if not same:  # already typed in or pasted from the SMS while the prompt was still unconfirmed
        same=next((pid for pid,q in DB['payments'].items() if pid not in taken and q.get('via')!='stk' and q.get('method')=='M-Pesa' and not q.get('dep')
            and q.get('tenantId')==e['tid'] and num(q.get('amount'))==e['amount'] and num(q.get('created'))>=(e['ts']-60)*1000 and not(code and q.get('ref'))),None)
        if same and code:DB['payments'][same]['ref']=code;commit()
    if same:e.update(st='paid',pid=same,msg='');return
    pid='stk'+secrets.token_hex(5);rn=next_rno();DB['settings']['rnoMax']=rn
    DB['payments'][pid]={'rno':rn,'forWhat':'Rent','tenantId':e['tid'],'amount':e['amount'],'date':str(datetime.datetime.fromtimestamp(e['ts'],TZ).date()),
        'method':'M-Pesa','ref':code,'receivedBy':'','note':'Paid with the M-Pesa prompt from '+tel_show(e['phone']),'via':'stk','payPhone':e['phone'],
        'checkout':e.get('cid',''),'created':int(time.time()*1000)}
    e.update(st='paid',pid=pid,msg='');log('Payment added by M-Pesa prompt',log_name('payments',pid,DB['payments'][pid]),e['tid']);commit()
def mp_check(k):
    try:code,r=mp_query(STK[k]['cid'])
    except Exception as x:code,r=0,{'errorMessage':str(x)}
    rc=str(r.get('ResultCode','')).strip();desc=str(r.get('ResultDesc') or '')
    if code==401 or 'token' in str(r.get('errorMessage','')).lower():MP_TOKEN[1]=0
    with LOCK:
        e=STK.get(k)
        if not e or e.get('st') not in('sent','unknown'):return
        age=time.time()-e['ts']
        if rc=='0':mp_paid(k)
        elif rc and rc!='4999' and 'under processing' not in desc.lower():e.update(st='failed',msg=MP_MSG.get(rc) or desc or 'The payment did not go through.')
        elif age>MP_WAIT:e.update(st='unknown',msg='M-Pesa has not confirmed this payment yet. If the money left your M-Pesa, do not pay again: it will show here once M-Pesa confirms it.',next=time.time()+(min(60,MP_WAIT) if age<1800 else 600))
        else:e['next']=time.time()+5
        mp_save()
def mp_loop():
    while True:
        time.sleep(2)
        try:
            with LOCK:
                for e in STK.values():
                    if e.get('st')=='sending' and time.time()-e['ts']>120:e.update(st='error',msg='No reply from Safaricom',unsure=True)
                due=[k for k,e in STK.items() if e.get('cid') and e.get('next',0)<=time.time() and (e.get('st')=='sent' or e.get('st')=='unknown' and time.time()-e['ts']<86400)]
            for k in due:mp_check(k)
        except Exception as x:print('M-Pesa check error:',x,flush=True)
def mp_open(tid=None):
    """Prompts nobody has confirmed: the landlord should check them, and the tenant should not pay again yet."""
    return sorted([dict(id=k,tid=e['tid'],amount=e['amount'],phone=e['phone'],ts=e['ts']) for k,e in STK.items()
        if (e.get('st')=='unknown' or e.get('st')=='error' and e.get('unsure')) and not e.get('closed') and (tid is None or e['tid']==tid)],key=lambda x:-x['ts'])
def mp_hello():
    miss=[k for k in MP_NEED if not MP[k]]
    if miss:
        if len(miss)<len(MP_NEED):MP_STATE.update(ok=False,msg='Missing '+', '.join('MPESA_'+k for k in miss));print('M-Pesa prompt is off:',MP_STATE['msg'],flush=True)
        return
    try:
        mp_token();MP_STATE.update(ok=True,msg='')
        print('M-Pesa prompt is on: %s %s (%s).'%('Buy Goods till' if MP['TILL'] else 'Paybill',MP['TILL'] or MP['SHORTCODE'],'sandbox' if 'sandbox' in MP_BASE else 'live'),flush=True)
    except Exception as x:MP_STATE.update(ok=False,msg=str(x));print('M-Pesa prompt problem:',x,flush=True)
def mp_admin():
    if mp_on():
        h='<p>✅ <b>M-Pesa prompt is on</b>: %s %s%s. Tenants see “Pay with an M-Pesa prompt” on their Pay page.</p>'%('Buy Goods till' if MP['TILL'] else 'Paybill',E(MP['TILL'] or MP['SHORTCODE']),' (sandbox test)' if 'sandbox' in MP_BASE else '')
        if MP_STATE['ok'] is False:h+='<p>⚠️ Could not connect to Safaricom: '+E(MP_STATE['msg'])+'</p>'
    else:h='<p>M-Pesa prompt is off. '+(E(MP_STATE['msg'])+'.' if MP_STATE['msg'] else 'Add the MPESA_ settings to the deployment to switch it on.')+'</p>'
    rows=''
    for k,e in sorted(STK.items(),key=lambda x:-x[1].get('ts',0))[:15]:
        t=DB['tenants'].get(e.get('tid'),{});p=DB['payments'].get(e.get('pid') or '');st=e.get('st')
        lab={'paid':'Paid'+(' · '+rno(p) if p else ''),'failed':'Not paid','error':'Not sent','unknown':'Not confirmed','sent':'Waiting','sending':'Sending'}.get(st,st)
        why=('<br><small>'+E(e.get('msg'))+'</small>') if st in('failed','unknown','error') and e.get('msg') else ''
        rows+='<tr><td>%s<td>%s<br>%s<td class=n>%s<td>%s%s</tr>'%(datetime.datetime.fromtimestamp(e['ts'],TZ).strftime('%d %b %H:%M'),E(t.get('name','?')),E(tel_show(e.get('phone'))),money(e.get('amount',0)),E(lab),why)
    return h+('<h3>Recent M-Pesa prompts</h3><table><tr><th>When<th>Tenant<th class=n>KES<th>Result</tr>'+rows+'</table>' if rows else '')
# ---- Cloudflare Access: check that its stamp is real, not only that there is one ----
def b64u(x):return base64.urlsafe_b64decode(x+'='*(-len(x)%4))
ACC_TEAM=re.sub(r'^https?://|/.*$','',(os.environ.get('RENT_ACCESS_TEAM') or '').strip());ACC_TEAM+='' if not ACC_TEAM or '.' in ACC_TEAM else '.cloudflareaccess.com'
ACC_AUD=(os.environ.get('RENT_ACCESS_AUD') or '').strip();ACC_KEYS={};ACC_AT=[0]
def access_certs():
    with urllib.request.urlopen(urllib.request.Request('https://'+ACC_TEAM+'/cdn-cgi/access/certs',headers={'User-Agent':'rent-app'}),timeout=10) as r:return json.loads(r.read())
def access_ok(tok):
    if not(ACC_TEAM and ACC_AUD):return True   # not set up: see README
    try:
        h,p,g=tok.split('.');hd=json.loads(b64u(h));c=json.loads(b64u(p));sig=b64u(g)
        if hd.get('alg')!='RS256':return False
        if (hd.get('kid') not in ACC_KEYS or time.time()-ACC_AT[0]>43200) and time.time()-ACC_AT[0]>30:
            ACC_AT[0]=time.time();K={k['kid']:(int.from_bytes(b64u(k['n']),'big'),int.from_bytes(b64u(k['e']),'big')) for k in access_certs().get('keys',[]) if k.get('kty')=='RSA'}
            ACC_KEYS.clear();ACC_KEYS.update(K)
        n,e=ACC_KEYS[hd['kid']];size=(n.bit_length()+7)//8
        if len(sig)!=size or size<256:return False
        T=bytes.fromhex('3031300d060960864801650304020105000420')+hashlib.sha256((h+'.'+p).encode()).digest()
        if not hmac.compare_digest(pow(int.from_bytes(sig,'big'),e,n).to_bytes(size,'big'),b'\0\1'+b'\xff'*(size-len(T)-3)+b'\0'+T):return False
        aud=c.get('aud');t=time.time()
        return ACC_AUD in(aud if isinstance(aud,list) else [aud]) and c.get('iss')=='https://'+ACC_TEAM and float(c.get('exp',0))>t and float(c.get('nbf',0))<=t+60
    except Exception as x:print('Cloudflare Access stamp refused:',type(x).__name__,flush=True);return False
class TooLarge(Exception):pass
PUBFILE={'/jspdf-2.5.2.min.js':'text/javascript; charset=utf-8','/onest.woff2':'font/woff2','/bricolage.woff2':'font/woff2'}   # parts of the landlord app that hold no records
HTMLSAFE={'X-Frame-Options':'DENY','Content-Security-Policy':"frame-ancestors 'none'; base-uri 'self'; form-action 'self'",'Referrer-Policy':'same-origin'}
class Path:
    def __init__(s,p,temp=False):s.p,s.temp=p,temp
class H(BaseHTTPRequestHandler):
    timeout=30   # a phone that stops answering is let go
    def log_message(s,*a):pass
    def send(s,body,code=200,type='text/html; charset=utf-8',hdr={}):
        s.out=(code,{'Content-Type':type,'Cache-Control':'no-store','X-Content-Type-Options':'nosniff',**(HTMLSAFE if type.startswith('text/html') else {}),**hdr},body if isinstance(body,(bytes,Path)) else body.encode())
    def flush_out(s):
        """Send the prepared answer. Runs after the records are free again, so a slow phone holds up nobody else."""
        code,hdr,b=s.out;f=None
        try:
            if isinstance(b,Path):f=open(b.p,'rb');n=os.path.getsize(b.p)
            else:f=io.BytesIO(b);n=len(b)
            s.send_response(code)
            for k,v in {**hdr,'Content-Length':n}.items():
                for x in(v if isinstance(v,list) else [v]):s.send_header(k,str(x))
            s.end_headers()
            while True:
                c=f.read(65536)
                if not c:break
                s.wfile.write(c)
        except OSError:s.close_connection=True   # the phone went away
        finally:
            if f:f.close()
            if isinstance(b,Path) and b.temp:
                try:os.remove(b.p)
                except OSError:pass
    def handle_it(s,fn,*a):
        s.out=None
        try:fn(*a)
        except TooLarge:s.js({'error':'That file is too large.'},413);s.close_connection=True
        except Exception as x:
            import traceback
            print('Error on',s.command,s.path.split('?')[0],flush=True);traceback.print_exc()
            if s.path.startswith(('/api/','/t/')):s.js({'error':'Something went wrong. Try again.'},500)
            else:s.send(HEAD('Something went wrong')+'<body class="plain"><div class="login"><div class="card" style="max-width:380px"><h1 style="font-size:20px;margin:0 0 8px">Something went wrong</h1><div class="sub">Go back and try again.</div><a class="btn full" style="margin-top:14px" href="'+('/admin' if s.path.startswith('/admin') else '/')+'">Open the app</a></div></div></body></html>',500)
        if s.out is None:s.send('',404)
        s.flush_out()
    def js(s,o,code=200):s.send(json.dumps(o),code,'application/json')
    def go(s,to,cookie=None):s.send('',303,hdr={'Location':to,**({'Set-Cookie':cookie} if cookie else {})})
    def sid(s):
        m=re.search(r'(?:^|;\s*)sid=([\w-]+)',s.headers.get('Cookie',''));return skey(m[1]) if m else ''
    def who(s):
        x=SESS.get(s.sid())
        if not x or x[1]<time.time():return None
        t=DB['tenants'].get(x[0])
        return x[0] if x[0]=='*' or t and can_login(t) else None
    def start(s,who,to,also=''):
        sid=secrets.token_urlsafe(32);life=DAY//2 if who=='*' else 30*DAY   # landlord 12 hours, tenants 30 days
        with LOCK:SESS.pop(s.sid(),None);SESS[skey(sid)]=[who,time.time()+life];sess_save()
        sec='; Secure' if s.headers.get('X-Forwarded-Proto')=='https' else ''
        s.go(to,[f'sid={sid}; Path=/; HttpOnly; SameSite=Lax; Max-Age={life}{sec}']+([also+sec] if also else []))
    def tunnel(s):return bool(s.headers.get('Cf-Connecting-Ip') or s.headers.get('Cf-Ray'))  # came in through Cloudflare, not the house Wi-Fi
    def outside(s,p):
        """A request from the internet: True when it was answered (refused), False when the landlord may go on."""
        if not s.tunnel():return False
        if not(REMOTE and (p=='/admin' or p.startswith(('/admin/','/api/','/_blob/')) or p in('/icon-192.png','/icon-512.png','/apple-touch-icon.png') or p in PUBFILE)):
            s.send(HEAD('House Wi-Fi only')+'<body class="plain"><div class="login"><div class="card" style="max-width:380px"><h1 style="font-size:20px;margin:0 0 8px">Open this on the house Wi-Fi</h1><div class="sub">The tenant app works only on the house Wi-Fi.</div></div></div></body></html>',404);return True
        if not s.headers.get('Cf-Access-Jwt-Assertion'):
            s.send('Turn on Cloudflare Access for this address first (Zero Trust > Access > Applications).',403,'text/plain; charset=utf-8');return True
        if not access_ok(s.headers['Cf-Access-Jwt-Assertion']):
            s.send('Cloudflare Access could not be checked. Log in to this address again.',403,'text/plain; charset=utf-8');return True
        return False
    def body(s,limit=15_000_000):
        try:n=max(0,int(s.headers.get('Content-Length') or 0))
        except ValueError:n=0
        if n>limit:
            left=min(n,40_000_000)   # read it away so the phone gets a proper answer
            while left>0:
                c=s.rfile.read(min(65536,left))
                if not c:break
                left-=len(c)
            raise TooLarge()
        return s.rfile.read(n)
    def do_GET(s):s.handle_it(s.read_page)
    def read_page(s):
        p=s.path.split('?')[0]
        if s.outside(p):return  # from the internet: the landlord app behind Cloudflare Access, nothing else
        u=s.who()
        if u=='*' and not s.tunnel():remember_portal(s.headers.get('Host',''))
        if p=='/api/backup.zip' and u=='*':
            z=backup_zip()
            with LOCK:DB['settings']['lastBackup']=now().isoformat(timespec='seconds');commit()
            return s.send(Path(z,True),type='application/zip',hdr={'Content-Disposition':'attachment; filename="rent-backup-%s.zip"'%today()})
        with LOCK:
            tenant=u in DB['tenants']
            if p=='/manifest.webmanifest':return s.send(manifest(),type='application/manifest+json')
            if p in('/icon-192.png','/icon-512.png','/apple-touch-icon.png') and os.path.exists(ROOT+p):
                return s.send(open(ROOT+p,'rb').read(),type='image/png',hdr={'Cache-Control':'public, max-age=86400'})
            if p in('/','/login'):return s.send(t_home(u) if tenant else tenant_login('',safe_next((parse_qs(s.path.split('?',1)[1]).get('next') or [''])[0] if '?' in s.path else '')))
            m=re.fullmatch(r'/r/(\w+)',p)
            if m:
                if not tenant:return s.go('/?next='+quote(p,safe=''))
                return s.go('/requests#r-'+m[1] if DB['requests'].get(m[1],{}).get('tenantId')==u else '/requests')
            m=re.fullmatch(r'/t/pay/(\w+)',p)
            if m:
                if not tenant:return s.js({'error':'Please log in again'},401)
                e=STK.get(m[1])
                if not e or e.get('tid')!=u:return s.js({},404)
                pay=DB['payments'].get(e.get('pid') or '')
                return s.js({'st':e.get('st'),'msg':e.get('msg',''),'amount':e.get('amount'),'receipt':'/receipt/'+e['pid'] if pay else '','rno':rno(pay) if pay else ''})
            if p in('/logout','/admin/logout'):
                if SESS.pop(s.sid(),None):sess_save()
                return s.go('/' if p=='/logout' else '/admin','sid=; Path=/; Max-Age=0')
            if p in PUBFILE and os.path.exists(ROOT+p):return s.send(Path(ROOT+p),type=PUBFILE[p],hdr={'Cache-Control':'public, max-age=31536000, immutable'})
            if p in('/pay','/bills','/receipts','/repairs','/requests','/me','/statement','/cameras','/calendar.ics','/welcome') or re.match(r'/(bill|receipt|t/file|req|inspection)/',p):
                if not tenant:return s.go('/?next='+quote(s.path,safe=''))
                q=parse_qs(s.path.split('?',1)[1]) if '?' in s.path else {}
                if p=='/pay':return s.send(t_pay(u))
                if p=='/bills':return s.send(t_bills(u))
                if p=='/receipts':return s.go('/pay#receipts')
                if p=='/repairs':return s.go('/requests')
                if p=='/requests':return s.send(t_requests(u,(q.get('sent') or [''])[0],(q.get('wa') or [''])[0]=='1'))
                if p=='/me':return s.send(t_me(u))
                if p=='/cameras':return s.send(t_cameras(u))
                if p=='/welcome':return s.send(t_welcome(u))
                if p=='/calendar.ics':return s.send(rent_ics(u),type='text/calendar; charset=utf-8',hdr={'Content-Disposition':'attachment; filename="rent-day.ics"'})
                if p=='/statement':return s.send(t_statement(u,q))
                if p=='/req/repair':return s.send(t_req_repair(u))
                if p=='/req/notice':return s.send(t_req_notice(u))
                if p=='/req/moretime':return s.send(t_req_moretime(u))
                if p=='/req/question':return s.send(t_req_question(u,(q.get('about') or [''])[0]))
                m=re.fullmatch(r'/inspection/(\w+)',p);i=DB['inspections'].get(m[1]) if m else None
                if i and i.get('tenantId')==u and i.get('status') in('sent','acknowledged','questioned'):return s.send(t_inspection(u,m[1]))
                m=re.fullmatch(r'/bill/(\d{4}-\d{2})',p);t=DB['tenants'][u]
                if m and (t.get('moveIn') or '9')[:7]<=m[1]<=today().strftime('%Y-%m'):return s.send(t_bill(u,m[1]))
                m=re.fullmatch(r'/receipt/([\w.~:@+-]+)',p)
                if m and DB['payments'].get(m[1],{}).get('tenantId')==u:return s.send(t_receipt(u,m[1]))
                m=re.fullmatch(r'/t/file/(\w+)',p)
                if m and m[1] in tenant_files(u) and os.path.exists(DATA+'/files/'+m[1]):
                    return s.send(Path(DATA+'/files/'+m[1]),type=sniff_file(DATA+'/files/'+m[1]),hdr={'Content-Disposition':'inline'})
                return s.send(tpage(u,'',"Not found",card('','<div class="empty">That page isn’t available.</div><a class="btn ghost full" href="/">Go home</a>')),404)
            if p=='/admin':
                if u!='*':return s.send(admin_login())
                return s.send(open(ROOT+'/app.html',encoding='utf-8').read().replace('<head>','<head>'+SHIM.replace('window.RENT_SERVER=true;','window.RENT_SERVER=true;window.RENT_PORTAL='+json.dumps(portal_url())+';window.RENT_NOTE='+json.dumps(NOTE[0]).replace('<','\\u003c')+';'),1))
            if u!='*':return s.send('Login required',401)
            if p=='/admin/pins':return s.send(pins_page())
            if p=='/admin/log':return s.send(log_page())
            if p=='/api/db':
                q=parse_qs(s.path.split('?',1)[1],keep_blank_values=True) if '?' in s.path else {};v='%s-%d'%(BOOT,REV[0])
                if 'v' not in q:return s.js(DB)
                if q['v'][0]==v:return s.js({'same':1})
                b=json.dumps({'v':v,'db':DB}).encode();gz='gzip' in s.headers.get('Accept-Encoding','')
                return s.send(gzip.compress(b,5) if gz else b,type='application/json',hdr={'Content-Encoding':'gzip'} if gz else {})
            if p=='/api/rewards':return s.js(rewards_due())
            if p=='/api/stk':return s.js(mp_open())
            m=re.fullmatch(r'/admin/statement/([\w.~:@+-]+)',p)
            if m and m[1] in DB['tenants']:return s.send(admin_statement(m[1],parse_qs(s.path.split('?',1)[1]) if '?' in s.path else {}))
            m=re.fullmatch(r'/_blob/(\w+)',p)
            if m and os.path.exists(DATA+'/files/'+m[1]):
                return s.send(Path(DATA+'/files/'+m[1]),type=sniff_file(DATA+'/files/'+m[1]))
            s.send('Not found',404)
    def tenant_request(s,u,raw):
        if u not in DB['tenants']:return s.js({'error':'Please log in again'},401)
        if s.headers.get('X-T')!='1':return s.js({},403)
        try:f=json.loads(raw or b'{}')
        except ValueError:return s.js({'error':'Something went wrong — try again'},400)
        cat=str(f.get('cat') or 'Other')[:40];text=str(f.get('text') or '').strip()[:1000];photo=str(f.get('photo') or '')
        if cat not in[n for n,_ in CATS]:cat='Other'
        if gone(DB['tenants'][u]):return s.js({'error':'You have moved out of this house. Ask your landlord a question instead.'},403)
        if not text and not photo:return s.js({'error':'Describe the problem or add a photo'},400)
        with LOCK:
            if len([r for r in DB['requests'].values() if r.get('tenantId')==u and time.time()-num(r.get('ts'))<86400])>=8:
                return s.js({'error':'You have sent 8 requests today. Please call your landlord.'},429)
            pid=''
            if photo:
                m=re.match(r'data:image/(?:jpeg|png|webp);base64,([A-Za-z0-9+/=]+)$',photo)
                if not m:return s.js({'error':'That photo could not be read'},400)
                data=base64.b64decode(m[1])
                if len(data)>4_000_000:return s.js({'error':'That photo is too large'},400)
                if not(data[:3]==b'\xff\xd8\xff' or data[:4]==b'\x89PNG' or data[8:12]==b'WEBP'):return s.js({'error':'That photo could not be read'},400)
                pid=secrets.token_hex(16)
                with open(DATA+'/files/'+pid,'wb') as fh:fh.write(data)
            t=DB['tenants'][u];at=now().isoformat(timespec='seconds')
            rid='q'+secrets.token_hex(6)
            DB['requests'][rid]={'tenantId':u,'unitId':t.get('unitId',''),'kind':'repair','cat':cat,'text':text,'photo':pid,'status':'open','date':str(today()),'created':at,'ts':time.time(),'updates':[{'at':at,'status':'open','note':'','by':'tenant'}]}
            commit()
        return s.js({'ok':True,'id':rid,'wa':wa_link(req_msg(t,DB['requests'][rid],rid))})
    def tenant_pay(s,u,raw):
        if u not in DB['tenants']:return s.js({'error':'Please log in again'},401)
        if s.headers.get('X-T')!='1':return s.js({},403)
        if not mp_on():return s.js({'error':'Paying from here is not switched on. Use the steps below.'},400)
        try:f=json.loads(raw or b'{}')
        except ValueError:return s.js({'error':'Something went wrong — try again'},400)
        phone=msisdn(f.get('phone'));a=num(f.get('amount'))
        if not phone:return s.js({'error':'Enter an M-Pesa number like 0712 345 678'},400)
        if a!=int(a) or not 1<=a<=250000:return s.js({'error':'Enter whole shillings, from 1 to 250,000'},400)
        with LOCK:
            mine=[e for e in STK.values() if e.get('tid')==u]
            if any(e.get('st') in('sending','sent') and time.time()-e['ts']<60 for e in mine):return s.js({'error':'A prompt was just sent. Answer it on the phone, or try again in a minute.'},409)
            if len([e for e in mine if time.time()-e['ts']<3600])>=5:return s.js({'error':'Too many prompts in the last hour. Wait a while, or pay using the steps below.'},429)
            k=secrets.token_hex(8);STK[k]={'tid':u,'amount':int(a),'phone':phone,'ts':time.time(),'st':'sending'};mp_save()
        unsure=False
        try:r=mp_push(u,int(a),phone);err=''
        except OSError as x:r=None;err='net';unsure='timed out' in str(x).lower();print('M-Pesa prompt could not reach Safaricom:',x,flush=True)
        except Exception as x:r=None;err=str(x)[:300];print('M-Pesa prompt refused:',err,flush=True)
        with LOCK:
            e=STK[k]
            if r:e.update(st='sent',cid=r['CheckoutRequestID'],next=time.time()+8);mp_save();return s.js({'id':k})
            e.update(st='error',msg='Could not reach Safaricom' if err=='net' else err,**({'unsure':True} if unsure else {}));mp_save()
        if err=='net':return s.js({'error':'Could not reach M-Pesa just now. Try again in a minute, or pay using the steps below.'},502)
        if re.search('phone|partya|msisdn',err,re.I):return s.js({'error':'That number cannot get M-Pesa prompts. Check it and try again.'},400)
        return s.js({'error':'M-Pesa did not accept the request. Try again later, or pay using the steps below.'},502)
    def tenant_req(s,u,f):
        kind=f.get('kind');text=str(f.get('text') or '').strip()[:1000]
        with LOCK:
            if len([r for r in DB['requests'].values() if r.get('tenantId')==u and time.time()-num(r.get('ts'))<86400])>=8:
                return s.js({'error':'You have sent 8 requests today. Please call your landlord.'},429)
            t=DB['tenants'][u];at=now().isoformat(timespec='seconds');rid='q'+secrets.token_hex(6)
            rec={'tenantId':u,'unitId':t.get('unitId',''),'kind':kind,'status':'sent','date':str(today()),'created':at,'ts':time.time(),'text':text,'updates':[{'at':at,'status':'sent','note':'','by':'tenant'}]}
            if kind=='notice':
                if gone(t):return s.js({'error':'You have already moved out.'},403)
                if live_notice(u):return s.js({'error':'You have already given notice. See it under Requests.'},409)
                md=pdate(f.get('moveDate'));first=today()+datetime.timedelta(days=notice_days())
                if not md:return s.js({'error':'Choose the date you will move out'},400)
                if md<first:return s.js({'error':'The earliest move-out date is '+dl(str(first))+' because of the notice period.'},400)
                if md>today()+datetime.timedelta(days=366):return s.js({'error':'Choose a date within the next year'},400)
                ref=msisdn(f.get('refundPhone'))
                if not ref:return s.js({'error':'Enter the M-Pesa number for your deposit refund'},400)
                rec.update(moveDate=str(md),reason=str(f.get('reason') or '')[:80],refundPhone=ref)
            elif kind=='moretime':
                cur=today().strftime('%Y-%m');due=bill(u,cur)['due']
                if due<=0:return s.js({'error':'You have nothing to pay right now.'},400)
                if any(r.get('month')==cur and r.get('status') in('sent','approved') for _,r in reqs(u,'moretime')):return s.js({'error':'You already asked for more time this month.'},409)
                pb=pdate(f.get('payBy'))
                if not pb or pb<=today() or pb>today()+datetime.timedelta(days=30):return s.js({'error':'Choose a date within the next 30 days'},400)
                amt=num(f.get('amount'))
                if not 0<amt<=10_000_000:return s.js({'error':'Enter the amount you will pay'},400)
                rec.update(month=cur,payBy=str(pb),amount=round(min(amt,due)))
            elif kind=='question':
                if not text:return s.js({'error':'Write your question'},400)
                rec.update(about=str(f.get('about') or '')[:120])
            else:return s.js({'error':'Something went wrong — try again'},400)
            DB['requests'][rid]=rec;commit()
        return s.js({'ok':True,'id':rid,'go':'/requests?sent='+rid,'wa':wa_link(req_msg(t,rec,rid))})
    def tenant_act(s,u,f):
        what=f.get('what');action=f.get('action');i=str(f.get('id') or '');text=str(f.get('text') or '').strip()[:1000]
        with LOCK:
            at=now().isoformat(timespec='milliseconds');t=DB['tenants'][u]
            def done(msg,body,path):return s.js({'msg':msg,'reload':True,'wa':wa_link(from_tenant(t,body,path))})
            if what=='inspection':
                ins=DB['inspections'].get(i)
                if not ins or ins.get('tenantId')!=u:return s.js({'error':'Not found'},404)
                if ins.get('status')!='sent':return s.js({'error':'This report has already been answered.'},409)
                if str(f.get('v') or '')!=str(ins.get('sentAt') or ''):return s.js({'error':'Your landlord changed this report. Check it again.','reload':True},409)
                kind='move-out' if ins.get('kind')=='out' else 'move-in'
                if action=='question':
                    if not text:return s.js({'error':'Say what is wrong, then tap Question it'},400)
                    ins.update(status='questioned',question=text,qAt=at);commit()
                    return done('Sent — your landlord will check it','I have questioned my '+kind+' inspection report:\n'+text,'#inspection/'+i)
                ins.update(status='acknowledged',ackAt=at,ackText=text);commit()
                return done('Thank you — your landlord can see your answer',('I have checked my move-out inspection report and I acknowledge it.' if kind=='move-out' else 'I have confirmed my move-in inspection report.')+('\nMy comment: '+text if text else ''),'#inspection/'+i)
            r=DB['requests'].get(i)
            if not r or r.get('tenantId')!=u:return s.js({'error':'Not found'},404)
            if what=='repair':
                if rkind(r)!='repair' or r.get('status')!='fixed':return s.js({'error':'This repair is not marked fixed.'},409)
                if action=='ok':
                    r['confirmed']=at;r.setdefault('updates',[]).append({'at':at,'status':'confirmed','note':text,'by':'tenant'});commit()
                    return s.js({'msg':'Thank you!','reload':True})
                if action=='reopen':
                    if not text:return s.js({'error':'Say what is still wrong, then tap Still not fixed'},400)
                    r['status']='open';r.pop('confirmed',None);r.setdefault('updates',[]).append({'at':at,'status':'reopened','note':text,'by':'tenant'});commit()
                    return done('Sent — your landlord will check it again','The repair ('+(r.get('cat') or 'repair')+') is still not fixed:\n'+text,'#requests/'+i)
                return s.js({'error':'Something went wrong — try again'},400)
            if what=='damage':
                d=r.get('damage') or {};what_=kes(num(d.get('share')))+' ('+(r.get('cat') or 'repair')+')'
                if d.get('status')!='awaiting':return s.js({'error':'This charge has already been answered.'},409)
                if str(f.get('v') or '')!=dmg_v(d):return s.js({'error':'Your landlord changed this charge. Check it again.','reload':True},409)
                if action=='question':
                    if not text:return s.js({'error':'Say why you disagree, then tap Question it'},400)
                    d.update(status='questioned',question=text,qAt=at);r.setdefault('updates',[]).append({'at':at,'status':'question','note':text,'by':'tenant'})
                    body='I have questioned the repair charge of '+what_+':\n'+text
                elif action=='ack':
                    if d.get('via')=='bill':
                        cid='r_'+i;DB['charges'][cid]={'tenantId':u,'desc':'Repair (tenant): '+(d.get('reason') or r.get('cat') or 'damage'),'amount':num(d.get('share')),'date':str(today()),'auto':'r','req':i};d['chargeId']=cid
                    d.update(status='acknowledged',ackAt=at,ackText=text);r.setdefault('updates',[]).append({'at':at,'status':'ack','note':text,'by':'tenant'})
                    body='I have acknowledged the repair charge of '+what_+'.\nIt '+('can be taken from my deposit.' if d.get('via')=='deposit' else 'will be added to my bill.')+('\nMy comment: '+text if text else '')
                else:return s.js({'error':'Something went wrong — try again'},400)
                r['damage']=d;commit()
                return done('Thank you — your landlord can see your answer',body,'#requests/'+i)
            if what=='notice' and rkind(r)=='notice':
                if action=='agree' and r.get('status')=='changed':
                    r.update(status='accepted',moveDate=r.get('proposedDate'));r.setdefault('updates',[]).append({'at':at,'status':'accepted','note':'You agreed to '+dl(r.get('proposedDate')),'by':'tenant'})
                    body='I agree to move out on '+dl(r.get('moveDate'))+'.'
                elif action=='withdraw' and r.get('status')=='accepted':   # both agreed on the date, so both must agree to cancel
                    if r.get('wantStay'):return s.js({'error':'You already asked. Wait for your landlord to answer.'},409)
                    r['wantStay']=at;r.setdefault('updates',[]).append({'at':at,'status':'askstay','note':'','by':'tenant'})
                    body='I would like to stay. Please cancel my notice to move out on '+dl(r.get('moveDate'))+'.'
                elif action=='withdraw' and r.get('status') in('sent','changed'):
                    r['status']='withdrawn';r.setdefault('updates',[]).append({'at':at,'status':'withdrawn','note':'','by':'tenant'})
                    body='I have withdrawn my notice to move out. I will stay in the house.'
                else:return s.js({'error':'This notice cannot be changed now.'},409)
                commit();return done('Done — your landlord can see it',body,'#requests/'+i)
        return s.js({'error':'Something went wrong — try again'},400)
    def tenant_pin(s,u,f):
        cur,new=str(f.get('current') or ''),str(f.get('new') or '')
        if not re.fullmatch(r'\d{6}',new):return s.js({'error':'Use 6 digits for your new PIN'},400)
        if weak_pin(new,DB['tenants'][u].get('phone')):return s.js({'error':'That PIN is easy to guess. Choose another one.'},400)
        if new==cur:return s.js({'error':'Choose a PIN that is different from the old one'},400)
        if new!=str(f.get('confirm') or ''):return s.js({'error':'The two new PINs are not the same'},400)
        k='pin:'+u
        with LOCK:
            if len([x for x in FAIL.get(k,[]) if x>time.time()-900])>=5:return s.js({'error':'Too many tries. Wait 15 minutes.'},429)
            if not pin_ok(u,cur):FAIL.setdefault(k,[]).append(time.time());return s.js({'error':'Your current PIN is wrong'},400)
            salt=secrets.token_hex(16);PINS[u]={'s':salt,'h':hp(new,salt)};save('pins.json',PINS);end_sessions(u,s.sid())
        return s.js({'msg':'PIN changed. Use the new one next time you log in.','reset':True})
    def tenant_wa(s,u,f):
        no=msisdn(f.get('number'))
        if not no:return s.js({'error':'Enter a number like 0712 345 678'},400)
        with LOCK:DB['tenants'][u]['whatsapp']='0'+no[3:];commit()
        return s.js({'msg':'Saved — WhatsApp messages go to '+tel_show(no)})
    def mp_cb(s,raw):
        """Safaricom's result for a prompt (only when MPESA_CALLBACK_URL is set). Adds the M-Pesa code to the receipt."""
        try:
            cb=json.loads(raw)['Body']['stkCallback'];items={i.get('Name'):i.get('Value') for i in(cb.get('CallbackMetadata') or {}).get('Item',[]) if isinstance(i,dict)}
        except(ValueError,KeyError,TypeError,AttributeError):return s.js({'ResultCode':0,'ResultDesc':'Accepted'})
        with LOCK:
            k=next((k for k,e in STK.items() if cb.get('CheckoutRequestID') and e.get('cid')==cb.get('CheckoutRequestID')),None)
            if k:
                e=STK[k];rc=str(cb.get('ResultCode'));code=str(items.get('MpesaReceiptNumber') or '').upper()
                if rc=='0' and re.fullmatch(r'[A-Z0-9]{8,12}',code) and int(num(items.get('Amount')))==e['amount']:e['code']=code;mp_paid(k,code)
                elif rc!='0' and e.get('st') in('sent','unknown'):e.update(st='failed',msg=MP_MSG.get(rc) or str(cb.get('ResultDesc') or 'The payment did not go through.'))
                mp_save()
        return s.js({'ResultCode':0,'ResultDesc':'Accepted'})
    def write(s,method):
        u=s.who();p=s.path;raw=s.body(300_000_000 if p=='/api/restore' and u=='*' else 15_000_000);ip=s.headers.get('CF-Connecting-IP') or s.client_address[0]
        m=re.fullmatch(r'/pay/cb/(\w+)',p)
        if m and method=='POST' and mp_on() and hmac.compare_digest(m[1],mp_cb_token()):return s.mp_cb(raw)
        if m:return s.send('Not found',404)
        if s.outside(p):return
        if p in('/login','/admin/login'):
            f={k:v[0] for k,v in parse_qs(raw.decode()).items()};admin=p=='/admin/login'
            acct='admin' if admin else p9(f.get('phone'));pin=tidy_pin(f.get('pin'));t0=time.time();ck='dv_a' if admin else 'dv_t'
            m=re.search(ck+r'=([\w-]{20,})',s.headers.get('Cookie',''));dev=hashlib.sha256(m[1].encode()).hexdigest() if m else ''
            page=lambda msg,code:s.send(admin_login(msg) if admin else tenant_login(msg,safe_next(f.get('next',''))),code)
            with LOCK:
                known=DEV.get(dev,{}).get('a')==acct
                # a phone that has logged in here before has its own count, so nobody else can lock it out
                keys=[('d:'+dev,5)] if known else [('i:'+ip+':'+acct,5),('i:'+ip,30),('a:'+acct,20)]
                for k in [k for k,v in FAIL.items() if not v or v[-1]<t0-900]:FAIL.pop(k,None)
                if any(len([x for x in FAIL.get(k,[]) if x>t0-900])>=n for k,n in keys):
                    for tid,t in [] if admin else DB['tenants'].items():
                        if can_login(t) and p9(t.get('phone'))==acct:note_login(tid,'lock')
                    return page('Too many tries. Wait 15 minutes and try again.'+('' if known else ' Or use a phone you have logged in with before.'),429)
                for k,_ in keys:FAIL.setdefault(k,[]).append(t0)   # counted now, taken back below if it is right
                C=[] if admin else [(tid,PINS[tid]) for tid,t in DB['tenants'].items() if can_login(t) and p9(t.get('phone'))==acct and tid in PINS]
            if admin:who='*' if hmac.compare_digest(hp(f.get('password',''),ADMIN['salt']),ADMIN['hash']) else None
            else:who=next((tid for tid,h in C if pin_match(h,pin)),None)
            nh=None
            if C:
                with LOCK:
                    for tid,_ in C:
                        if tid==who or not who:note_login(tid,'ok' if who else 'bad')
            if who and not admin:
                h0=next(h for tid,h in C if tid==who);salt=secrets.token_hex(16)
                if isinstance(h0,str):nh={'s':salt,'h':hp(h0,salt),'i':1}   # the landlord issued it: once used, nobody can read it again
                elif weak_pin(pin,DB['tenants'].get(who,{}).get('phone')) and not h0.get('w'):nh={**h0,'w':1}
            if not who:return page('Wrong password' if admin else 'Wrong phone number or PIN',200)
            with LOCK:
                for k,_ in keys:
                    if t0 in FAIL.get(k,[]):FAIL[k].remove(t0)
                    if k[:2]=='d:' or k.endswith(':'+acct) and k[:2]=='i:':FAIL.pop(k,None)
                tok=m[1] if known else secrets.token_urlsafe(32)
                DEV[hashlib.sha256(tok.encode()).hexdigest()]={'a':acct,'ts':time.time()}
                for k in sorted([k for k,v in DEV.items() if v['a']==acct],key=lambda k:-DEV[k]['ts'])[10:]:DEV.pop(k)
                save('devices.json',DEV)
                if nh and PINS.get(who)==h0:PINS[who]=nh;save('pins.json',PINS)
            return s.start(who,'/admin' if admin else safe_next(f.get('next','')),'%s=%s; Path=/; HttpOnly; SameSite=Lax; Max-Age=34560000'%(ck,tok))
        if p=='/t/request' and method=='POST':return s.tenant_request(u,raw)
        if p=='/t/pay' and method=='POST':return s.tenant_pay(u,raw)
        if p in('/t/req','/t/act','/t/pin','/t/whatsapp') and method=='POST':
            if u not in DB['tenants']:return s.js({'error':'Please log in again'},401)
            if s.headers.get('X-T')!='1':return s.js({},403)
            try:f=json.loads(raw or b'{}');assert isinstance(f,dict)
            except(ValueError,AssertionError):return s.js({'error':'Something went wrong — try again'},400)
            return {'/t/req':s.tenant_req,'/t/act':s.tenant_act,'/t/pin':s.tenant_pin,'/t/whatsapp':s.tenant_wa}[p](u,f)
        if u!='*':return s.send('Login required',401)
        with LOCK:
            if p=='/admin/reset':
                i=(parse_qs(raw.decode()).get('id') or [''])[0]
                if i in DB['tenants']:PINS.pop(i,None);FAIL.pop('pin:'+i,None);unlock(DB['tenants'][i].get('phone'));LOGINS.pop(i,None);save('logins.json',LOGINS);end_sessions(i);log('New PIN made',DB['tenants'][i].get('name') or '',i)
                return s.go('/admin/pins')
            if s.headers.get('X-App')!='1':return s.js({},403)
            if method!='DELETE' and p.startswith(('/api/batch','/api/db/')):
                try:json.loads(raw)
                except ValueError:return s.js({'error':'Nothing was saved. Try again.'},400)
            if p=='/api/restore' and method=='POST':
                try:n=restore_zip(raw)
                except ValueError as x:return s.js({'error':'This backup cannot be used: %s. Nothing was changed.'%x},400)
                return s.js({'ok':True,'files':n})
            if p=='/api/upload':
                i=secrets.token_hex(16)
                with open(DATA+'/files/'+i,'wb') as fh:fh.write(raw)
                return s.js({'id':i,'contentType':s.headers.get('Content-Type'),'sizeBytes':len(raw)})
            if p=='/api/batch' and method=='POST':   # several changes that belong together: all or none
                L=json.loads(raw)
                if not isinstance(L,list) or not all(isinstance(x,dict) and x.get('c') in COLS and re.fullmatch(r'[\w.~:@+-]+',str(x.get('i') or '')) and (x.get('o') is None or isinstance(x['o'],dict)) for x in L):return s.js({},400)
                for x in L:db_write(x['c'],x['i'],x.get('o'),x.get('why') or '')
                commit();return s.js({})
            m=re.fullmatch(r'/api/stk/(\w+)',p)
            if m and method=='POST':
                if m[1] in STK:STK[m[1]]['closed']=True;mp_save()
                return s.js({})
            m=re.fullmatch(r'/api/file/(\w+)',p)
            if m and method=='DELETE':
                if os.path.exists(DATA+'/files/'+m[1]):os.remove(DATA+'/files/'+m[1])
                return s.js({})
            m=re.fullmatch(r'/api/db/(\w+)/([\w.~:@+-]+)',p)
            if not m:return s.js({},404)
            c,i=m.groups()
            if c=='meta' and i=='settings' and method=='PUT':
                o=json.loads(raw)
                if not isinstance(o,dict):return s.js({},400)
                old=DB['settings'];DB['settings']=keep_settings(o);log_change('settings','',old,DB['settings'])
            elif c in COLS:
                o=json.loads(raw) if method=='PUT' else None
                if method=='PUT' and not isinstance(o,dict):return s.js({},400)
                db_write(c,i,o,unquote(s.headers.get('X-Why') or ''))
            else:return s.js({},404)
            commit();s.js({})
    def do_POST(s):s.handle_it(s.write,'POST')
    def do_PUT(s):s.handle_it(s.write,'PUT')
    def do_DELETE(s):s.handle_it(s.write,'DELETE')
def set_password(pw):
    global ADMIN
    salt=secrets.token_hex(16);ADMIN={'salt':salt,'hash':hp(pw,salt)};save('admin.json',ADMIN);end_sessions('*')
if __name__=='__main__':
    import sys
    envpw=os.environ.get('ADMIN_PASSWORD','')
    if envpw:
        # Password from the deployment's environment variables (Homedroid). Changing it there and restarting changes the login.
        if len(envpw)<8:raise SystemExit('ADMIN_PASSWORD must be at least 8 characters.')
        if not ADMIN or not hmac.compare_digest(hp(envpw,ADMIN['salt']),ADMIN['hash']):set_password(envpw);print('Landlord password set from ADMIN_PASSWORD.',flush=True)
    elif not ADMIN:
        if not sys.stdin.isatty():raise SystemExit('No landlord password yet. Add ADMIN_PASSWORD (8+ characters) to the environment variables, then restart.')
        import getpass
        pw=getpass.getpass('Create landlord password (8+ characters): ')
        if len(pw)<8:raise SystemExit('Too short')
        set_password(pw)
    print('Records kept in',DATA,flush=True)
    if REMOTE and not(ACC_TEAM and ACC_AUD):print('Outside access: add RENT_ACCESS_TEAM and RENT_ACCESS_AUD so the app can check Cloudflare’s stamp (see README).',flush=True)
    threading.Thread(target=mp_hello,daemon=True).start();threading.Thread(target=mp_loop,daemon=True).start()
    import signal
    def bye(sig,frm):threading.Thread(target=lambda:(LOCK.acquire(),os._exit(0)),daemon=True).start()  # when stopped, let a save in progress finish first
    try:signal.signal(signal.SIGTERM,bye)
    except (ValueError,OSError):pass
    print('Running on port',PORT,flush=True);ThreadingHTTPServer(('0.0.0.0',PORT),H).serve_forever()
