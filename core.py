"""Bomaly core: accounts, who may see what, one separate set of records per building, and the money sums.

Every building has its own folder and its own copy of the rent app's engine in memory (engine.py), which only knows that folder.
So one client's records cannot turn up in another client's pages: the code that draws them never sees them.
bomaly.db (SQLite) holds only accounts, terms, bills and approvals."""
import os,re,json,time,secrets,hashlib,hmac,threading,datetime,zipfile
try:import sqlite3
except ImportError:raise SystemExit('This Python has no SQLite. Choose another Python version for this deployment.')
os.umask(0o077)
ROOT=os.path.dirname(os.path.abspath(__file__))
DATA=os.path.abspath(os.path.expanduser(os.environ.get('BOMALY_DATA') or ROOT+'/data'))
try:os.makedirs(DATA+'/b',exist_ok=True);os.makedirs(DATA+'/backup',exist_ok=True)
except OSError as e:raise SystemExit('Cannot use the records folder %s (%s). Set BOMALY_DATA to a folder the app can write to.'%(DATA,e))
for k in [k for k in os.environ if k.startswith(('MPESA_','RENT_')) or k=='ADMIN_PASSWORD']:os.environ.pop(k)   # settings of the single rent app never leak in here
LAN=re.compile(r'(localhost|127\.\d+\.\d+\.\d+|10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+|[\w-]+\.local)(:\d+)?$',re.I)
def clean_url(x):
    """Only the address itself. People paste what the browser shows, with /login behind it or without http in front."""
    m=re.match(r'\s*(?:(https?):/*)?([\w.\-]+(?::\d+)?)',x or '',re.I)
    return (m[1].lower() if m[1] else 'http' if LAN.match(m[2]) else 'https')+'://'+m[2].lower() if m else ''
URL=clean_url(os.environ.get('BOMALY_URL'))
def public_url():
    """Bomaly's own address: typed in by the admin under Settings, or else BOMALY_URL."""
    return setting('address') or URL
def on_lan(u):return bool(LAN.match(re.sub(r'^https?://','',u or '')))
HERE=threading.local()   # the address of the request being answered, used in links when BOMALY_URL is not set
def base_url():
    h=getattr(HERE,'url','');m=re.match(r'http://(?:localhost|127\.[\d.]+)(:\d+)?$',h)
    if m and not os.environ.get('BOMALY_NOW'):   # opened on the phone that runs Bomaly: nobody else can use that address
        import socket
        k=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
        try:k.connect(('192.168.1.1',9));ip=k.getsockname()[0]
        except OSError:ip=''
        finally:k.close()
        h='http://'+ip+(m[1] or '') if ip and not ip.startswith('127.') else ''
    u=public_url();return h if h and on_lan(u) and on_lan(h) else u or h or getattr(HERE,'url','')   # a house address in the settings may have an old port: the one in use is right
TZ=datetime.timezone(datetime.timedelta(hours=3))
def now():
    f=os.environ.get('BOMALY_NOW')   # tests only
    if f and os.path.exists(f):return datetime.datetime.fromisoformat(open(f).read().strip()).replace(tzinfo=TZ)
    return datetime.datetime.now(TZ)
def today():return now().date()
def cur():return today().strftime('%Y-%m')
# ---- the engine, once per building ----
src=open(ROOT+'/engine.py',encoding='utf-8').read()
for a,b in ((' (on our Wi-Fi)',''),('Are you on the house Wi-Fi?','Check your internet.'),(', even away from the house Wi-Fi',''),
    ("'Account number: '+unit_label(t)","'Account number: '+ACC(BID)+unit_label(t)"),("re.sub(r'[^A-Za-z0-9 ]','',unit_label(DB['tenants'][tid]))[:12]","(ACC(BID)+re.sub(r'[^A-Za-z0-9 ]','',unit_label(DB['tenants'][tid])))[:12]"),
    ("Add the MPESA_ settings to the deployment to switch it on.","Switch it on under Settings.")):
    assert a in src,a
    src=src.replace(a,b)
CODE=compile(src,'engine.py','exec');del src
ELOCK=threading.RLock();ENG={};PREFIX=[lambda bid:'']   # pay.py puts its own here
def load_engine(bid,folder):
    os.environ['RENT_DATA']=folder
    ns={'__name__':'bomaly_engine','__file__':ROOT+'/engine.py'}
    try:exec(CODE,ns)
    except SystemExit as x:raise RuntimeError(str(x))   # one damaged building must not stop the others
    finally:os.environ.pop('RENT_DATA',None)
    ns.update(BID=bid,now=now,portal_url=base_url,remember_portal=lambda h:None,CACHE={},ACC=lambda b:PREFIX[0](b))
    ns['mp_callback']=lambda:base_url()+'/pay/cb/%s/%s'%(bid,ns['mp_cb_token']()) if base_url().startswith('https://') else ns['MP_CB_FALLBACK']
    if 'BASE' in globals():ns.update(Path=BASE['Path'],TooLarge=BASE['TooLarge'])   # so an answer made by one can be sent by another
    return ns
BASE=load_engine('',DATA+'/b/_shared')   # an empty one, for its helpers
E,kes,money,dl,ml,num,p9,hp,weak_pin,msisdn,tel_show,nxt,prevm,NIGHT=(BASE[k] for k in 'E kes money dl ml num p9 hp weak_pin msisdn tel_show nxt prevm NIGHT'.split())
def eng(bid):
    e=ENG.get(bid)
    if e:return e
    with ELOCK:
        if bid not in ENG:
            assert re.fullmatch(r'[0-9a-f]{12}',bid)
            e=load_engine(bid,DATA+'/b/'+bid);mp_apply(e);ENG[bid]=e
        return ENG[bid]
def mp_apply(e):
    r=one('select mpesa from buildings where id=?',e['BID']);k=json.loads((r or {}).get('mpesa') or '{}')
    e['MP'].update({x:str(k.get(x) or '').strip() for x in ('KEY','SECRET','PASSKEY','SHORTCODE','TILL','ENV')})
    e['MP_BASE']=(os.environ.get('BOMALY_MPESA_BASE') or ('https://sandbox.safaricom.co.ke' if e['MP']['ENV']=='sandbox' else 'https://api.safaricom.co.ke')).rstrip('/')
    e['MP_TOKEN'][:]=['',0.0];e['MP_STATE'].update(ok=None,msg='')
# ---- bomaly.db ----
DBL=threading.RLock();CON=sqlite3.connect(DATA+'/bomaly.db',check_same_thread=False,isolation_level=None);CON.row_factory=sqlite3.Row
CON.executescript("""pragma journal_mode=wal;pragma foreign_keys=on;
create table if not exists clients(id text primary key,name text not null,kind text not null check(kind in('agent','landlord')),phone text,status text not null default 'active' check(status in('active','readonly','closed')),first_month text not null,created text);
create table if not exists users(id text primary key,client text references clients(id),role text not null check(role in('admin','holder','owner','caretaker')),name text not null,phone text not null,salt text,hash text,must integer default 1,active integer default 1,rights text default '{}',created text,last text);
create table if not exists buildings(id text primary key,client text not null references clients(id),owner text references users(id),name text not null,mpesa text,created text);
create table if not exists terms(building text not null references buildings(id),month text not null,pct real not null,base text not null check(base in('rent','all')),payto text not null check(payto in('owner','holder')),primary key(building,month));
create table if not exists keeps(user text not null references users(id),building text not null references buildings(id),primary key(user,building));
create table if not exists sessions(k text primary key,kind text not null,who text not null,building text,fp text,extra text,exp real not null);
create table if not exists devices(k text primary key,acct text not null,ts real);
create table if not exists bills(client text not null references clients(id),month text not null,houses integer not null,amount integer not null,primary key(client,month));
create table if not exists paid(id integer primary key,client text not null references clients(id),amount integer not null,date text not null,method text,ref text,voided text,created text);
create table if not exists settle(id integer primary key,client text not null references clients(id),owner text not null references users(id),amount integer not null,dir text not null check(dir in('to_owner','from_owner')),date text not null,ref text,by text,voided text,created text);
create table if not exists asks(id text primary key,building text not null references buildings(id),what text not null,amount integer not null,status text not null check(status in('holder','owner','approved','declined','paid')),by text,note text default '',created text,answered text);
create table if not exists codes(id text primary key,building text not null references buildings(id),tenant text not null,code text not null,amount integer not null,date text not null,status text not null check(status in('wait','ok','no')),by text,created text);
create table if not exists log(id integer primary key,at text,client text,user text,what text);
create table if not exists enquiries(id text primary key,name text not null,phone text not null,kind text,houses integer,place text,created text);
create table if not exists settings(k text primary key,v text);""")
if 'code' not in [r[1] for r in CON.execute('pragma table_info(buildings)')]:CON.execute("alter table buildings add column code text default ''")
def rows(sql,*a):
    with DBL:return [dict(r) for r in CON.execute(sql,a)]
def one(sql,*a):r=rows(sql,*a);return r[0] if r else None
def run(sql,*a):
    with DBL:return CON.execute(sql,a).rowcount
class tx:
    """Several changes, all or none. Never call into a building inside one."""
    def __enter__(s):DBL.acquire();CON.execute('begin immediate')
    def __exit__(s,t,v,b):
        try:CON.execute('rollback' if t else 'commit')
        finally:DBL.release()
def setting(k,d=''):r=one('select v from settings where k=?',k);return r['v'] if r else d
def set_setting(k,v):run('insert into settings values(?,?) on conflict(k) do update set v=excluded.v',k,str(v))
def note(u,what,client=None):run('insert into log(at,client,user,what) values(?,?,?,?)',now().isoformat(timespec='seconds'),client or (u or {}).get('client'),(u or {}).get('name') or 'Bomaly',what)
def new_id(n=6):return secrets.token_hex(n)
def set_secret(uid,secret,must):salt=secrets.token_hex(16);run('update users set salt=?,hash=?,must=? where id=?',salt,hp(secret,salt),must,uid)
def temp_pin(phone):
    x=''
    while weak_pin(x,phone):x='%06d'%secrets.randbelow(10**6)
    return x
def temp_password():return ''.join(secrets.choice('abcdefghjkmnpqrstuvwxyz') for _ in range(4))+'-'+''.join(secrets.choice('23456789') for _ in range(4))
# ---- what each login may do ----
RIGHTS={'owner':[('money','See rent collected and owed',1),('names','See tenants’ names',1),('repairs','See repairs and their cost',1),('approve','Approve repairs before work starts',1),('edit','Open the full records and change them',0)],
    'caretaker':[('read','Enter meter readings',1),('fix','Update repairs and report new ones',1),('names','See who lives in each house',1),('paid','See who has paid',0),('cash','Record cash payments',0)]}
def can(u,right):
    if u['role']=='holder':return True
    d=dict((k,v) for k,_,v in RIGHTS.get(u['role'],[]))
    return bool(json.loads(u.get('rights') or '{}').get(right,d.get(right,0)))
def opens(b):
    try:eng(b['id']);return True
    except Exception:return False
def buildings(u):
    """The only list of buildings a login can reach. Everything that opens a building goes through here."""
    return [b for b in theirs(u) if opens(b)]
def theirs(u):
    if u['role']=='holder':return rows('select * from buildings where client=? order by name',u['client'])
    if u['role']=='owner':return rows('select * from buildings where client=? and owner=? order by name',u['client'],u['id'])
    if u['role']=='caretaker':return rows('select b.* from buildings b join keeps k on k.building=b.id where k.user=? and b.client=? order by b.name',u['id'],u['client'])
    return []   # the admin runs the service and has no way into a client's records from here
def building(u,bid):return next((b for b in buildings(u) if b['id']==bid),None)
def readonly(u):return bool(u.get('client')) and (one('select status from clients where id=?',u['client']) or {}).get('status')!='active'
# ---- money ----
def terms(bid):return rows('select * from terms where building=? order by month',bid)
def term(T,m):
    L=[t for t in T if t['month']<=m];return L[-1] if L else T[0]
def flows(e):
    """Month by month for one building: money received, how much of it was rent, and what was spent.
    Each payment pays the oldest charge first, and on the same day water, electricity and garbage before rent."""
    with e['LOCK']:
        key=(e['REV'][0],str(today()));c=e['CACHE'].get('flows')
        if c and c[0]==key:return c[1]
        F={}
        def add(m,k,v):F.setdefault(m,{'in':0,'rent':0,'spent':0,'dep':0})[k]+=v
        for tid in e['DB']['tenants']:
            L=e['ledger'](tid);D=[];C=[]
            for r in L:
                if r['dr']>0:D.append([r['date'],1 if r['kind'] in('rent','arrears') else 0,r['dr']])
                elif r['dr']<0:C.append([r['date'],0,-r['dr']])          # a discount: settles a charge, but no money came in
                if r['cr']>0:C.append([r['date'],1,r['cr']]);add(r['date'][:7],'in',r['cr'])
            D.sort(key=lambda x:(x[0],x[1]));C.sort(key=lambda x:(x[0],x[1]));i=0
            for day,cash,left in C:
                while left>.005 and i<len(D):
                    n=min(left,D[i][2]);left-=n;D[i][2]-=n
                    if cash and D[i][1]:add(max(day,D[i][0])[:7],'rent',n)   # rent paid ahead counts in the month it is for
                    if D[i][2]<=.005:i+=1
        for p in e['DB']['payments'].values():
            if p.get('dep'):add(str(p.get('date'))[:7],'dep',num(p.get('amount')))
        for x in e['DB']['expenses'].values():add(str(x.get('date'))[:7],'spent',num(x.get('amount')))
        e['CACHE']['flows']=(key,F);return F
def month_of(b,m):
    """One building in one month: received, commission, spent, and who holds the money."""
    T=terms(b['id']);f=flows(eng(b['id'])).get(m) or {'in':0,'rent':0,'spent':0,'dep':0}
    if not T or m<T[0]['month']:return {**f,'pct':0,'fee':0,'payto':'holder','on':False,'base':'rent'}
    t=term(T,m);return {**f,'pct':t['pct'],'base':t['base'],'fee':round((f['rent'] if t['base']=='rent' else f['in'])*t['pct']/100),'payto':t['payto'],'on':True}
def owes(b,m):
    """What the account holder owes the owner for one building and month (below zero: the owner owes)."""
    x=month_of(b,m)
    if not x['on']:return 0
    return round((x['in'] if x['payto']=='holder' else 0)-x['fee']-x['spent'])
def months_to(m,first):
    out=[]
    while first<=m:out.append(first);first=nxt(first)
    return out
def position(owner,m):
    """Account between the holder and one owner up to the end of month m: brought forward, this month, paid between them, balance."""
    B=rows('select * from buildings where owner=?',owner);bf=this=0
    for b in B:
        T=terms(b['id'])
        if not T:continue
        for x in months_to(m,T[0]['month']):
            v=owes(b,x)
            if x==m:this+=v
            else:bf+=v
    S=rows('select * from settle where owner=? and voided is null order by date,id',owner);sign=lambda s:s['amount']*(-1 if s['dir']=='to_owner' else 1)
    bf+=sum(sign(s) for s in S if s['date'][:7]<m);mine=[s for s in S if s['date'][:7]==m]
    return {'bf':bf,'this':this,'settled':mine,'balance':bf+this+sum(sign(s) for s in mine),'buildings':B}
# ---- houses ----
def active_in(t,m):return bool(t.get('moveIn')) and t['moveIn'][:7]<=m and (not t.get('moveOut') or t['moveOut'][:7]>=m)
def natural(s):return [int(x) if x.isdigit() else x.lower() for x in re.split(r'(\d+)',str(s))]
def houses(e,m=None):
    """Every house in a building with its tenant and this month's position."""
    m=m or cur()
    with e['LOCK']:
        key=(e['REV'][0],str(today()),m);c=e['CACHE'].get('houses')
        if c and c[0]==key:return c[1]
        occ={}
        for tid,t in e['DB']['tenants'].items():
            if not t.get('moveOut') and t.get('unitId'):occ[t['unitId']]=tid
        out=[]
        for uid,u in sorted(e['DB']['units'].items(),key=lambda x:natural(x[1].get('label',''))):
            tid=occ.get(uid);t=e['DB']['tenants'].get(tid) if tid else None;b=e['bill'](tid,m) if t else None
            out.append({'uid':uid,'label':u.get('label') or '?','tid':tid,'name':(t or {}).get('name') or '','phone':(t or {}).get('phone') or '','due':b['due'] if b else 0,'paid':b['paid'] if b else 0,'now':e['owed_now'](tid) if t else 0,
                'water':u.get('water') is not False,'elec':u.get('elec') is not False,'read':bool(t) and is_read(e,uid,m)})
        e['CACHE']['houses']=(key,out);return out
def count_houses(client,all_=False):
    """Houses in all of a client's buildings. all_: fail when one cannot be opened, so no bill is too small."""
    return sum(len(eng(b['id'])['DB']['units']) for b in rows('select id from buildings where client=?',client) if all_ or opens(b))
# ---- meter readings: the same sums as the landlord app ----
has=lambda x:x not in(None,'')
def living(e,uid,m):
    DB=e['DB'];L=sorted([(tid,t) for tid,t in DB['tenants'].items() if t.get('unitId')==uid and active_in(t,m)],key=lambda x:x[1].get('moveIn') or '');base=uid+'_'+m
    own=e['rd_owner'](base,DB['readings'][base]) if base in DB['readings'] else None
    first=own if any(tid==own for tid,_ in L) else ('' if own else (L[0][0] if L else ''))
    return [{'tid':tid,'t':t,'first':tid==first,'key':base if tid==first else base+'_'+tid} for tid,t in L]
def is_read(e,uid,m):
    L=living(e,uid,m);u=e['DB']['units'].get(uid) or {}
    need=[k for k,f in(('wCur','water'),('eCur','elec')) if u.get(f) is not False]
    return bool(L) and (not need or all(any(has((e['DB']['readings'].get(o['key']) or {}).get(k)) for k in need) for o in L))
def prev_reading(e,uid,m,k,tid):
    DB=e['DB'];mi=lambda i:(DB['tenants'].get(i) or {}).get('moveIn') or '';me=mi(tid)
    R=[(r['month'],mi(o),o,r[k+'Cur']) for r,o in((r,e['rd_owner'](key,r)) for key,r in DB['readings'].items() if r.get('unitId')==uid) if has(r.get(k+'Cur')) and (r['month']<m or r['month']==m and o and o!=tid and mi(o)<me)]
    R.sort(key=lambda x:(x[0],x[1]),reverse=True);t=DB['tenants'].get(tid) or {}
    if has(t.get(k+'Open')) and not any(x[2]==tid for x in R):return t[k+'Open']
    if R:return R[0][3]
    v=(DB['units'].get(uid) or {}).get('wStart' if k=='w' else 'eStart');return v if has(v) else ''
def to_read(e,m):
    out=[]
    with e['LOCK']:
        for h in houses(e,m):
            if not h['tid'] or h['read'] or not(h['water'] or h['elec']):continue
            L=[o for o in living(e,h['uid'],m) if o['tid']==h['tid']]
            if L:out.append({**h,'key':L[0]['key'],'first':L[0]['first'],'w':prev_reading(e,h['uid'],m,'w',h['tid']),'e':prev_reading(e,h['uid'],m,'e',h['tid'])})
    return out
def fmt(n):return ('{:,.2f}'.format(n)).rstrip('0').rstrip('.')
def plain(x):
    x=str(x or '').replace(',','').strip();return float(x) if re.fullmatch(r'\d{1,9}(\.\d{1,3})?',x) else None
def save_reading(e,uid,m,w,el,who,photos={},sure=False):
    """Returns '' or 'ok:…' when saved, or what is wrong. A house is read once; corrections are made in the full records."""
    first=[]
    with e['LOCK']:
        h=next((x for x in to_read(e,m) if x['uid']==uid),None)
        if not h:return 'This house has already been read. Ask for a correction in the full records.'
        DB=e['DB'];S=DB['settings'];doc={'unitId':uid,'tenantId':h['tid'],'month':m,'date':str(today()),'wPrev':'','wCur':'','ePrev':'','eCur':'','wPhoto':photos.get('w',''),'ePhoto':photos.get('e',''),'by':who};new=[]
        for k,nm,on,val,rk in(('w','Water',h['water'],w,'waterRate'),('e','Electricity',h['elec'],el,'elecRate')):
            if not on:continue
            c=plain(val)
            if c is None:return 'Enter the %s reading as it shows on the meter.'%nm.lower()
            p=plain(h[k]) if has(h[k]) else None
            if p is None:p=c;first.append(nm.lower())   # the very first reading: where the counting starts, so nothing is billed yet
            used=c-p
            if used<0:return '%s: %s is lower than last month (%s). Check the meter.'%(nm,fmt(c),fmt(p))
            old=[v for v in(e['used'](r,k) for r in DB['readings'].values() if r.get('unitId')==uid) if v];avg=sum(old)/len(old) if old else 0
            if not sure and used>max(10,avg*3) and old:return 'sure:%s: %s units is much more than usual (%s). Check the meter. If it is right, save again.'%(nm,fmt(used),fmt(avg))
            rate=num(S.get(rk));doc.update({k+'Prev':h[k] if has(h[k]) else fmt(c).replace(',',''),k+'Cur':fmt(c).replace(',',''),k+'Rate':rate})
            if used*rate>0:new.append((k,round(used*rate,2),'%s: %s to %s = %s units @ %s'%(nm,fmt(p),fmt(c),fmt(used),fmt(rate))))
        u=DB['units'][uid];g=(num(u['garbage']) if has(u.get('garbage')) else num(S.get('garbage'))) if h['first'] else 0;doc['gAmt']=g
        if g>0:new.append(('g',g,'Garbage collection'))
        t=DB['tenants'][h['tid']];d=m+'-01'
        if not h['first'] and t['moveIn'][:7]==m:d=max(d,t['moveIn'])
        e['db_write']('readings',h['key'],doc)
        for k,a,desc in new:e['db_write']('charges',k+'_'+h['key'],{'tenantId':h['tid'],'desc':desc,'amount':a,'date':d,'auto':k,'on':str(today())})
        e['commit']();return 'ok:First %s reading saved. Billing starts from it next month.'%' and '.join(first) if first else ''
# ---- a tenant types the M-Pesa code when the money went where the app cannot see it ----
def confirmer(b):
    """The one who can see the money arrive: the owner when rent goes to them and they have a login, else the account holder."""
    T=terms(b['id'])
    if b['owner'] and T and term(T,cur())['payto']=='owner' and one('select 1 from users where id=? and active=1 and hash is not null',b['owner']):return 'owner'
    return 'holder'
def add_payment(e,tid,amount,date,method,ref,by,why,extra={}):
    with e['LOCK']:
        if tid not in e['DB']['tenants']:raise ValueError('That tenant is no longer there.')
        if ref and any(str(p.get('ref') or '').upper()==ref for p in e['DB']['payments'].values()):raise ValueError('The code %s is already recorded.'%ref)
        pid='bm'+secrets.token_hex(5)
        e['db_write']('payments',pid,{'rno':e['next_rno'](),'forWhat':'Rent','tenantId':tid,'amount':amount,'date':date,'method':method,'ref':ref,'receivedBy':by,'note':why,'created':int(time.time()*1000),**extra});e['commit']();return pid
# ---- Bomaly's own bills ----
def fees():return int(num(setting('fee_first','100'))),int(num(setting('fee_rest','50'))),20
def fee(n):a,b,k=fees();return min(n,k)*a+max(n-k,0)*b
def make_bills():
    """On the first visit of a month: one bill per client, for the houses they have then."""
    m=cur()
    for c in rows("select * from clients where status!='closed' and first_month<=?",m):
        try:n=count_houses(c['id'],True)
        except Exception as x:print('No bill made for %s: %s'%(c['name'],x),flush=True);continue
        L=one('select * from bills where client=? order by month desc limit 1',c['id'])
        if L and L['month']>=m:
            if L['month']==m and not L['houses'] and n:run('update bills set houses=?,amount=? where client=? and month=?',n,fee(n),c['id'],m)   # their first houses
            continue
        for x in months_to(m,nxt(L['month']) if L else c['first_month']):run('insert or ignore into bills values(?,?,?,?)',c['id'],x,n,fee(n))
def account(cid):
    b=one('select coalesce(sum(amount),0) x from bills where client=?',cid)['x'];p=one('select coalesce(sum(amount),0) x from paid where client=? and voided is null',cid)['x'];return b-p
def bill_state(cid):
    """What a client owes Bomaly: amount and since when."""
    left=account(cid)
    if left<=0:return 0,None
    B=rows('select * from bills where client=? order by month desc',cid);x=left;m=B[0]['month']
    for b in B:
        m=b['month'];x-=b['amount']
        if x<=0:break
    return left,datetime.date.fromisoformat(m+'-%02d'%max(1,min(28,int(num(setting('due_day','5'))))))
# ---- safe copies ----
def daily_copy():
    f=DATA+'/backup/bomaly-%s.db'%today()
    if os.path.exists(f):return
    with DBL:
        d=sqlite3.connect(f+'.tmp');CON.backup(d);d.close()
    os.replace(f+'.tmp',f)
    for n in sorted([n for n in os.listdir(DATA+'/backup') if re.fullmatch(r'bomaly-[\d-]+\.db',n)])[:-30]:os.remove(DATA+'/backup/'+n)
def full_backup():
    """Everything in one file: accounts and every building's records and photos."""
    out=DATA+'/backup/full-%s.tmp'%secrets.token_hex(6)
    with DBL:d=sqlite3.connect(out+'.db');CON.backup(d);d.close()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        z.write(out+'.db','bomaly.db')
        for b in rows('select id from buildings'):
            D=DATA+'/b/'+b['id']
            try:e=eng(b['id'])
            except Exception:   # damaged: put its files in as they are
                for n in('db.json','db.prev.json','pins.json','stk.json'):
                    if os.path.exists(D+'/'+n):z.write(D+'/'+n,'b/%s/%s'%(b['id'],n))
                continue
            with e['LOCK']:J=[(n,json.dumps(o)) for n,o in(('db.json',e['DB']),('pins.json',e['PINS']),('stk.json',e['STK']))]
            for n,o in J:z.writestr('b/%s/%s'%(b['id'],n),o)
            for n in('log.old.jsonl','log.jsonl'):
                if os.path.exists(D+'/'+n):z.write(D+'/'+n,'b/%s/%s'%(b['id'],n))
            for n in sorted(os.listdir(D+'/files')):
                if re.fullmatch(r'\w+',n):
                    try:z.write(D+'/files/'+n,'b/%s/files/%s'%(b['id'],n),zipfile.ZIP_STORED)
                    except FileNotFoundError:pass
    os.remove(out+'.db');set_setting('last_backup',now().isoformat(timespec='minutes'));return out
