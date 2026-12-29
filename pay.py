"""Bomaly payments: money that reaches a Paybill, till, Pochi or bank account finds its house by itself.

Where payments are heard: Safaricom's message for each payment (C2B confirmation), a catch-up that asks Safaricom for the last 48 hours
(for times when this server was off), and M-Pesa messages that somebody pastes or shares. Every payment is written down first (table incoming)
and only then matched. What cannot be matched for certain waits for a person; it is never guessed onto somebody's account."""
from core import *
CON.executescript("""create table if not exists tills(id text primary key,client text not null references clients(id),short text not null,token text not null,url text,reg text default '',regmsg text default '',pull integer default 0,pullmsg text default '',pulled real default 0,number text default '',heard text,unique(client,short));
create table if not exists incoming(client text not null references clients(id),id text not null,till text,owner text,src text not null,amount real not null,at text not null,ref text default '',phone text default '',name text default '',status text not null default 'new' check(status in('new','open','held','done','skip')),building text,tenant text,pid text,how text default '',hint text default '',created text,primary key(client,id));
create table if not exists payers(client text not null references clients(id),k text not null,building text not null,tenant text not null,primary key(client,k));""")
INL=threading.RLock()   # one payment is matched at a time. Order of locks: INL, then a building, then the database
words=lambda s:[w for w in re.findall(r"[A-Z']+",str(s or '').upper()) if len(w)>2]
norm=lambda s:re.sub(r'[^A-Z0-9]','',str(s or '').upper())
def loose(s):
    """Common slips when typing an account number: O for 0, I or L for 1, A01 for A1."""
    s=norm(s);s=re.sub(r'(?<=\d)[OQ]|[OQ](?=\d)','0',s);s=re.sub(r'(?<=\d)[IL]|(?<=[A-Z])[IL](?=\d)','1',s);return re.sub(r'(?<![0-9])0+(?=\d)','',s)
# ---- the account number a tenant types ----
def pay_number(b):S=eng(b['id'])['DB']['settings'];return norm(S.get('payNo')) if 'bill' in str(S.get('payName') or '').lower() else ''
def keys_of(b):return json.loads(b.get('mpesa') or '{}')
def shares(b):
    """Other buildings of the same client that are paid into the same Paybill or till."""
    n=pay_number(b);s=keys_of(b).get('SHORTCODE');out=[]
    for x in rows('select * from buildings where client=? and id!=?',b['client'],b['id']):
        if opens(x) and (n and pay_number(x)==n or s and keys_of(x).get('SHORTCODE')==s):out.append(x)
    return out
def short_name(b):
    """Three letters for a building, different from the client's other buildings. Kept once made, because tenants write them down."""
    if b.get('code'):return b['code']
    with INL:
        c=one('select code from buildings where id=?',b['id'])['code']
        if c:return c
        used={x['code'] for x in rows('select code from buildings where client=?',b['client'])};n=re.sub(r'[^A-Z]','',b['name'].upper()) or 'BLD'
        c=next((x for x in [n[:3].ljust(3,'X'),n[:2]+n[-1:]]+[n[:2].ljust(2,'X')+l for l in 'ABCDEFGHJKMNPQRSTUVWXYZ'] if x not in used),n[:1]+new_id(2).upper())
        run('update buildings set code=? where id=?',c,b['id']);return c
def prefix(bid):
    """Goes before the house number when several buildings share one Paybill, so that A1 in one is not A1 in the other."""
    b=one('select * from buildings where id=?',bid);return short_name(b) if b and shares(b) else ''
PREFIX[0]=prefix
# ---- tills ----
def till_of(b):
    s=keys_of(b).get('SHORTCODE');return one('select * from tills where client=? and short=?',b['client'],s) if s else None
def make_till(client,short):
    run('insert or ignore into tills(id,client,short,token) values(?,?,?,?)',new_id(),client,short,secrets.token_hex(20));return one('select * from tills where client=? and short=?',client,short)
def till_buildings(t):return [b for b in rows('select * from buildings where client=? order by name',t['client']) if opens(b) and keys_of(b).get('SHORTCODE')==t['short']]
def listening(t):return bool(t) and (t['reg']=='ok' or bool(t['pull']))
def switch_on(b,number):
    """Ask Safaricom to report every payment to this Paybill or till, and to let us ask for the last 48 hours."""
    t=till_of(b);e=eng(b['id'])
    if not t:return 'Put in the M-Pesa keys first.'
    URL=public_url()
    if not URL.startswith('https://'):return 'Bomaly needs its own https address first. The admin sets it under Settings. Safaricom keeps this address, so set the final one.'
    num_=msisdn(number);out=[]
    if t['reg']!='ok':
        link=URL+'/pay/in/%s/%s'%(t['id'],t['token'])
        try:c,r=e['mp_http']('/mpesa/c2b/v2/registerurl',{'ShortCode':t['short'],'ResponseType':'Completed','ConfirmationURL':link,'ValidationURL':link+'/v'})
        except Exception as x:c,r=0,{'errorMessage':str(x)}
        good=c==200 and str(r.get('ResponseCode','')).strip('0')=='' and 'ResponseCode' in r;m='' if good else str(r.get('errorMessage') or r.get('ResponseDescription') or 'HTTP %s'%c)[:200]
        run('update tills set reg=?,regmsg=?,url=? where id=?','ok' if good else 'no',m,link if good else t['url'],t['id'])
        if not good:out.append('Safaricom did not accept the address: '+m)
    if num_:
        try:c,r=e['mp_http']('/pulltransactions/v1/register',{'ShortCode':t['short'],'RequestType':'Pull','NominatedNumber':num_,'CallBackURL':URL+'/pay/in/%s/%s/v'%(t['id'],t['token'])})
        except Exception as x:c,r=0,{'errorMessage':str(x)}
        s=str(r.get('ResponseStatus') or r.get('ResponseCode') or '');good=s in('0','1000','1001');m='' if good else str(r.get('errorMessage') or r.get('ResponseDescription') or 'HTTP %s'%c)[:200]
        run('update tills set pull=?,pullmsg=?,number=? where id=?',int(good),m,num_,t['id'])
        if not good:out.append('The 48-hour catch-up is not on: '+m)
    return ' '.join(out)
# ---- hearing about a payment ----
def heard(client,src,p,till=None,owner=None):
    """Write a payment down, once per M-Pesa code, then match it. p: id, amount, at, ref, phone, name."""
    i=norm(p['id'])
    if not re.fullmatch(r'[A-Z0-9]{6,24}',i) or not 0<p['amount']<=100_000_000:return None
    old=one('select * from incoming where client=? and id=?',client,i)
    if not old:
        run('insert or ignore into incoming(client,id,till,owner,src,amount,at,ref,phone,name,created) values(?,?,?,?,?,?,?,?,?,?,?)',client,i,till,owner,src,p['amount'],p['at'],str(p.get('ref') or '')[:60],str(p.get('phone') or '')[:70],re.sub(r'\s+',' ',str(p.get('name') or '')).strip()[:80],now().isoformat(timespec='seconds'))
    elif old['status']=='open' and abs(old['amount']-p['amount'])<.01:   # the second report may know the full number or the name
        full=lambda x:len(re.sub(r'\D','',str(x or '')))>=9
        run('update incoming set phone=?,name=?,ref=?,till=coalesce(till,?) where client=? and id=?',p['phone'] if full(p.get('phone')) and not full(old['phone']) else old['phone'],old['name'] or str(p.get('name') or '')[:80],old['ref'] or str(p.get('ref') or '')[:60],till,client,i)
    if till:run('update tills set heard=? where id=?',now().isoformat(timespec='seconds'),till)
    try:settle(client,i)
    except Exception as x:print('Payment %s is written down but not matched yet: %r'%(i,x),flush=True)
    return one('select * from incoming where client=? and id=?',client,i)
def confirmation(t,r):
    """Safaricom's message about one payment."""
    ts=str(r.get('TransTime') or '')
    try:at=datetime.datetime.strptime(ts,'%Y%m%d%H%M%S').isoformat()
    except ValueError:at=now().replace(tzinfo=None).isoformat(timespec='seconds')
    try:a=float(str(r.get('TransAmount')).replace(',',''))
    except ValueError:return None
    return heard(t['client'],'c2b',{'id':r.get('TransID'),'amount':a,'at':at,'ref':r.get('BillRefNumber'),'phone':r.get('MSISDN'),'name':' '.join(str(r.get(k) or '') for k in('FirstName','MiddleName','LastName'))},till=t['id'])
def find_rows(x):
    """The answer holds the payments in lists inside lists; take every one that has a code."""
    if isinstance(x,dict):
        if x.get('transactionId'):yield x
        else:
            for v in x.values():yield from find_rows(v)
    elif isinstance(x,list):
        for v in x:yield from find_rows(v)
def catch_up(t):
    """Ask Safaricom for the payments of the last two days. Those already known are passed over. Returns how many were new."""
    B=till_buildings(t)
    if not B:return 0
    e=eng(B[0]['id']);end=datetime.datetime.now(TZ).replace(tzinfo=None);last=t['pulled'] or 0;start=max(end-datetime.timedelta(hours=47),datetime.datetime.fromtimestamp(last,TZ).replace(tzinfo=None)-datetime.timedelta(hours=2)) if last else end-datetime.timedelta(hours=47)
    off=new=0;f='%Y-%m-%d %H:%M:%S'
    for _ in range(40):
        c,r=e['mp_http']('/pulltransactions/v1/query',{'ShortCode':t['short'],'StartDate':start.strftime(f),'EndDate':end.strftime(f),'OffSetValue':str(off)});s=str(r.get('ResponseCode') or '')
        if c!=200 or s not in('0','1000','1001'):raise RuntimeError(str(r.get('errorMessage') or r.get('ResponseMessage') or 'HTTP %s'%c)[:200])
        L=list(find_rows(r))
        if not L:break
        fresh=0
        for x in L:
            i=norm(x['transactionId'])
            if one("select 1 from incoming where client=? and id=? and status not in('open','new')",t['client'],i):continue
            known=one('select 1 from incoming where client=? and id=?',t['client'],i);d=re.match(r'(\d{4}-\d\d-\d\d)[T ](\d\d:\d\d(:\d\d)?)',str(x.get('trxDate') or ''))
            try:a=float(str(x.get('amount')).replace(',',''))
            except ValueError:continue
            heard(t['client'],'pull',{'id':i,'amount':a,'at':d[1]+'T'+d[2] if d else end.isoformat(timespec='seconds'),'ref':x.get('billreference'),'phone':x.get('msisdn'),'name':''},till=t['id'])
            if not known:new+=1
            fresh+=1
        off+=len(L)
    run('update tills set pulled=?,pullmsg=? where id=?',end.replace(tzinfo=TZ).timestamp(),'',t['id']);return new
def catch_up_loop():
    while True:
        for r in rows("select client,id from incoming where status='new'"):   # written down, but this server stopped before it was matched
            try:settle(r['client'],r['id'])
            except Exception as x:print('Payment %s still not matched: %r'%(r['id'],x),flush=True)
        since=(now()-datetime.timedelta(days=21)).replace(tzinfo=None).isoformat()
        for r in rows("select * from incoming where status in('open','held') and at>?",since):   # typed in by hand since, or the tenant's details were added since
            try:
                if r['status']=='open':settle(r['client'],r['id'])
                else:
                    with INL:
                        x=recorded(r['client'],r['id'])
                        if x and x[3]=='payments':finish(r,x[0],x[1],x[2],'already recorded')
            except Exception as x:print('Payment %s still not matched: %r'%(r['id'],x),flush=True)
        for t in rows('select * from tills where pull=1'):
            try:
                n=catch_up(t)
                if n:print('Catch-up found %d payments.'%n,flush=True)
            except Exception as x:run('update tills set pullmsg=? where id=?',str(x)[:200],t['id'])
        time.sleep(int(num(os.environ.get('BOMALY_CATCH_UP')) or 600))
# ---- whose payment is it ----
def phone_fit(seen,tel):
    """How many digits of a (partly hidden) number agree with a tenant's number. 0 when one of them differs."""
    m=msisdn(tel);s=re.sub(r'[\s+()-]','',str(seen or '')).lower()
    if not m or not s:return 0
    if re.fullmatch(r'[0-9a-f]{64}',s):return 9 if hashlib.sha256(m.encode()).hexdigest()==s else 0
    if not re.search(r'[*x•]',s):return 9 if msisdn(s)==m else 0
    a=re.match(r'\d*',s)[0];z=re.search(r'\d*$',s)[0];a='254'+a[1:] if a.startswith('0') else a if a.startswith('254') else '254'+a
    return max(0,len(a)-3)+len(z) if m.startswith(a) and m.endswith(z) and len(a)+len(z)<=12 else 0
def payer_key(r):
    d=re.sub(r'\D','',r['phone'] or '');n=' '.join(words(r['name']));return n+'|'+d[-3:] if n and (len(words(r['name']))>1 or d) else 'p|'+d if len(d)>=9 else ''
def pool(r):
    """Buildings this payment can belong to."""
    B=[b for b in rows('select * from buildings where client=? order by name',r['client']) if opens(b)]
    if r['owner']:B=[b for b in B if b['owner']==r['owner'] and confirmer(b)=='owner']   # pasted by an owner: only where the rent comes to them
    t=one('select * from tills where id=?',r['till']) if r['till'] else None
    if t:B=[b for b in B if keys_of(b).get('SHORTCODE')==t['short'] or pay_number(b)==norm(t['short'])] or B
    return B
def people(B):
    """Everybody living in these buildings now."""
    out=[]
    for b in B:
        e=eng(b['id'])
        with e['LOCK']:
            for tid,t in e['DB']['tenants'].items():
                if t.get('moveOut') or not t.get('moveIn'):continue
                out.append({'b':b,'tid':tid,'name':t.get('name') or '','label':str(e['unit_label'](t)),'tels':[t.get('phone'),t.get('whatsapp'),t.get('altPhone')],'payers':t.get('payers') or [],'kin':t.get('kinPhone'),'kinname':t.get('kinName') or ''})
    return out
def by_account(ref,B,P):
    """The house somebody meant by what they typed. More than one answer means none."""
    if msisdn(ref):
        L=[p for p in P if any(msisdn(x)==msisdn(ref) for x in p['tels'])]
        if L:return L
    many=len(B)>1
    for f in(norm,loose):
        a=f(ref);S={a}
        for w in('HOUSENUMBER','HOUSENO','HOUSE','HSENO','HSE','ROOM','RM','UNIT','FLAT','APT','DOOR','RENT','NO'):
            if a.startswith(w) and len(a)>len(w):S.add(a[len(w):])
            if a.endswith(w) and len(a)>len(w):S.add(a[:-len(w)])
        full=[p for p in P if S&{f(short_name(p['b'])+p['label']),f(p['b']['name']+p['label']),f(p['label']+p['b']['name']),f(p['label']+short_name(p['b']))}] if a else []
        if len(full)==1:return full
        L=[p for p in P if p['label'] and f(p['label']) in S] if a else []
        if L or full:return L or full
    return []
def who_paid(r,B):
    """(person, how) when it is certain, else (None, best guess or None)."""
    P=people(B);A=by_account(r['ref'],B,P) if r['ref'] else [];W=set(words(r['name']));sure=lambda L:L[0] if len(L)==1 else None
    fit=[(max(phone_fit(r['phone'],t) for t in p['tels']),p) for p in P];kin=[(phone_fit(r['phone'],p['kin']),p) for p in P]   # their own numbers, then a parent's or next of kin's
    if sure(A):return A[0],'account number '+r['ref'].strip()
    if len(A)>1:   # the same house number in two buildings: the payer may settle it
        n=[p for p in A if any(phone_fit(r['phone'],t)>=6 for t in p['tels']+[p['kin']]) or W&set(words(p['name']+' '+p['kinname']))]
        if sure(n):return n[0],'account number and name'
    k=payer_key(r);m=one('select * from payers where client=? and k=?',r['client'],k) if k else None
    if m and m['tenant']=='*':return None,None   # pays for more than one house, so the account number must say which
    top=[p for n,p in fit if n>=6]
    if sure(top):return top[0],'phone number'
    if m:
        L=[p for p in P if p['tid']==m['tenant'] and p['b']['id']==m['building']]
        if L:return L[0],'paid for this house before'
    if not top:
        L=[p for n,p in kin if n>=6]
        if sure(L):return L[0],'next of kin’s phone number'
        if L:return None,None
    n=' '.join(words(r['name']))
    if len(W)>1:
        L=[p for p in P if n in [' '.join(words(x)) for x in p['payers']]]
        if sure(L):return L[0],'paid for this house before'
    L=[p for n_,p in fit if n_>=3 and W&set(words(p['name']))]
    if sure(L):return L[0],'name and phone number'
    L=L or [p for n_,p in kin if n_>=3 and W&set(words(p['kinname']))]
    if sure(L):return L[0],'next of kin’s name and phone number'
    g=sure(A) or sure([p for p in P if len(W&set(words(p['name'])))>=2])
    if g:return None,g
    g=sure([p for p in P if W&set(words(p['name']))]) or sure([p for n_,p in fit if n_>=4]);return None,{**g,'weak':1} if g else None   # one shared name is only mentioned, never chosen beforehand
def recorded(client,code):
    """Is this M-Pesa code on a receipt already, in any of the client's buildings? A cancelled one is told only when there is no other."""
    gone=None
    for b in rows('select * from buildings where client=?',client):
        if not opens(b):continue
        e=eng(b['id'])
        with e['LOCK']:
            for c in('payments','voided'):
                for pid,p in e['DB'][c].items():
                    if str(p.get('ref') or '').upper()==code:
                        if c=='payments':return b,p.get('tenantId'),pid,c
                        gone=gone or(b,p.get('tenantId'),pid,c)
    return gone
def finish(r,b,tid,pid,how,status='done'):
    run('update incoming set status=?,building=?,tenant=?,pid=?,how=?,hint=? where client=? and id=?',status,b['id'] if b else None,tid,pid,how,'',r['client'],r['id'])
    if status=='done' and b:run("update codes set status='ok',by=coalesce(by,'Bomaly') where building=? and tenant=? and code=? and status='wait'",b['id'],tid,r['id'])
def code_for_prompt(b,tid,code,amount,day):
    """A prompt was paid, but Safaricom's code never reached us (no https address yet, or the internet was off). Somebody who has the
    message gives the code: it goes on that receipt. The money itself was confirmed by Safaricom, so nothing is added."""
    e=eng(b['id']);d0=datetime.date.fromisoformat(day)
    with e['LOCK']:
        L=[(abs((e['pdate'](p.get('date'))-d0).days),-num(p.get('created')),pid) for pid,p in e['DB']['payments'].items() if p.get('via')=='stk' and p.get('tenantId')==tid and not p.get('ref') and abs(num(p.get('amount'))-amount)<.01 and e['pdate'](p.get('date')) and abs((e['pdate'](p.get('date'))-d0).days)<=1]
        if not L:return False
        pid=min(L)[2];e['DB']['payments'][pid]['ref']=code
        for s in e['STK'].values():
            if s.get('pid')==pid:s['code']=code
        e['mp_save']();e['log']('M-Pesa code added to the receipt',kes(amount)+' · '+code,tid);e['commit']();return True
def record(r,b,tid,how,by=''):
    """Put it on the tenant's account. A payment typed in by hand without its code gets the code instead of being added twice."""
    e=eng(b['id']);day=r['at'][:10];a=int(r['amount']) if r['amount']==int(r['amount']) else round(r['amount'],2);d0=datetime.date.fromisoformat(day)
    if r['at'][11:19]=='12:00:00' and code_for_prompt(b,tid,r['id'],a,day):   # a message without a time: the prompt of that day
        pid=next(k for k,p in e['DB']['payments'].items() if p.get('ref')==r['id']);finish(r,b,tid,pid,'M-Pesa prompt');return pid
    with e['LOCK']:
        for pid,p in e['DB']['payments'].items():
            d=e['pdate'](p.get('date'))
            if p.get('tenantId')==tid and not p.get('ref') and p.get('via')!='stk' and p.get('method')!='Cash' and abs(num(p.get('amount'))-a)<.01 and d and abs((d-d0).days)<=1:
                p['ref']=r['id'];e['log']('M-Pesa code added by Bomaly',kes(a)+' · '+r['id'],tid);e['commit']();finish(r,b,tid,pid,'already typed in by hand');return pid
        pid=add_payment(e,tid,a,day,'M-Pesa' if r['src']!='bank' else 'Bank',r['id'],by,('From '+r['name']+'. ' if r['name'] else '')+'Matched by '+how+'.',{'via':'auto','payPhone':r['phone'] if re.fullmatch(r'\d{9,12}',r['phone'] or '') else ''})
    finish(r,b,tid,pid,how);return pid
def settle(client,i):
    with INL:
        r=one("select * from incoming where client=? and id=? and status in('new','open')",client,i)
        if not r:return
        x=recorded(client,i)
        if x:return finish(r,x[0],x[1],x[2],'already recorded' if x[3]=='payments' else 'cancelled before','done' if x[3]=='payments' else 'skip')
        B=pool(r)
        try:ts=datetime.datetime.fromisoformat(r['at']).replace(tzinfo=TZ).timestamp()
        except ValueError:ts=0
        for b in B:   # an M-Pesa prompt that Bomaly sent: give it its code
            e=eng(b['id'])
            with e['LOCK']:
                L=[(abs(ts-s['ts']),k) for k,s in e['STK'].items() if s.get('amount')==r['amount'] and not s.get('code') and -300<=ts-s['ts']<=3600 and (not r['phone'] or phone_fit(r['phone'],s['phone']))
                    and (s.get('st') in('sent','unknown') or s.get('st')=='error' and s.get('unsure') or s.get('st')=='paid' and s.get('pid') in e['DB']['payments'] and not e['DB']['payments'][s['pid']].get('ref'))]
                if L:
                    k=min(L)[1];s=e['STK'][k];s['code']=i;e['mp_paid'](k,i);e['mp_save']();return finish(r,b,s['tid'],s.get('pid'),'M-Pesa prompt')
        c=next((c for c in rows("select * from codes where code=? and status='wait'",i) if c['building'] in {b['id'] for b in B}),None)
        if c and any(p['tid']==c['tenant'] and p['b']['id']==c['building'] for p in people(B)):return record(r,next(b for b in B if b['id']==c['building']),c['tenant'],'the code the tenant sent')
        p,how=who_paid(r,B)
        if p:return record(r,p['b'],p['tid'],how)
        run("update incoming set status='open',hint=? where client=? and id=?",('?' if how.get('weak') else '')+how['b']['id']+':'+how['tid'] if how else '',client,i)
def pays_for(client,k):
    """The houses this payer has paid for, among tenants who still live there."""
    L={(x['building'],x['tenant']) for x in rows("select * from incoming where client=? and status='done' and building is not null",client) if payer_key(x)==k}
    return {(b,t) for b,t in L if not (eng(b)['DB']['tenants'].get(t) or {'moveOut':1}).get('moveOut')}
def choose(r,b,tid,by):
    """A person says whose it is. The same payer is recognised next time."""
    with INL:
        r=one("select * from incoming where client=? and id=? and status in('open','held')",r['client'],r['id'])
        if not r:return 'That payment was already matched.'
        x=recorded(r['client'],r['id'])
        if x and x[3]=='payments':finish(r,x[0],x[1],x[2],'already recorded');return ''
        record(r,b,tid,'matched by '+by,by);k=payer_key(r)
        if k:   # somebody who has paid for another house too (a parent with two children) is asked about each time, unless the account number says
            own=pays_for(r['client'],k)|{(b['id'],tid)};x=(b['id'],tid) if len(own)==1 else ('','*');run('insert into payers values(?,?,?,?) on conflict(client,k) do update set building=excluded.building,tenant=excluded.tenant',r['client'],k,*x)
    return ''
def undo(r,by):
    """Wrong house: take it off that account (the receipt stays in the history as cancelled) and let a person choose."""
    with INL:
        r=one("select * from incoming where client=? and id=? and status='done'",r['client'],r['id']);b=one('select * from buildings where id=?',r['building']) if r else None
        if not b:return False
        e=eng(b['id'])
        with e['LOCK']:
            if r['pid'] in e['DB']['payments']:e['db_write']('payments',r['pid'],None,'Wrong house, changed by '+by);e['commit']()
        k=payer_key(r)
        if k and not one("select 1 from payers where client=? and k=? and tenant='*'",r['client'],k):run('delete from payers where client=? and k=?',r['client'],k)
        run("update incoming set status='held',building=null,tenant=null,pid=null,how='',hint='' where client=? and id=?",r['client'],r['id']);return True
def code_came(b,tid,code):
    """A tenant sent a code. If Safaricom has already reported it and nobody has claimed it, it is theirs."""
    with INL:
        r=one("select * from incoming where client=? and id=? and status in('open','held')",b['client'],code)
        if not r or b['id'] not in {x['id'] for x in pool(r)} or recorded(b['client'],code):return False
        record(r,b,tid,'the code the tenant sent');return True
def inbox(u,status=('open','held'),limit=60):
    """Payments this login may match. An owner gets those for buildings where tenants pay the owner."""
    B={b['id'] for b in buildings(u)};L=rows('select * from incoming where client=? and status in(%s) order by at desc limit ?'%','.join('?'*len(status)),u['client'],*status,limit)
    if u['role']=='holder':return L
    mine={b['id'] for b in buildings(u) if confirmer(b)=='owner'}
    return [r for r in L if (r['building'] in mine if r['building'] else mine and {b['id'] for b in pool(r)}<=mine)]
# ---- M-Pesa and bank messages ----
AMT=r'(?:KSHS?|KES)\.?\s?([\d,]+(?:\.\d{1,2})?)'
def sms_date(t):
    m=re.search(r'\bon\s+(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})(?:\s+at\s+(\d{1,2}):(\d\d)\s*([AP]M)?)?',t,re.I) or re.search(r'\b(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})()()()',t)
    if m:
        try:
            h=int(m[4] or 12);h=h%12+(12 if (m[6] or '').upper()=='PM' else 0) if m[6] else h
            d=datetime.datetime(int(m[3])+(2000 if len(m[3])<3 else 0),int(m[2]),int(m[1]),h,int(m[5] or 0))
            if d.date()<=today()+datetime.timedelta(days=1):return d.isoformat()
        except ValueError:pass
    return now().replace(tzinfo=None).isoformat(timespec='seconds')
def read_messages(text,incoming=True):
    """Payments in pasted messages. incoming: money received (landlord's side); else money sent (tenant's side)."""
    text=str(text or '')[:60000].replace('\r','').replace('\u00a0',' ');out=[];seen=set()
    for raw in re.split(r'(?=\b[A-Z0-9]{10}\s+Confirmed)',text,flags=re.I):
        m=re.match(r'\s*([A-Z0-9]{10})\s+Confirmed',raw,re.I);a=re.search(AMT,raw,re.I)
        if not m or not a:continue
        got=bool(re.search(r'received|deposited',raw,re.I))
        if got!=incoming or m[1].upper() in seen or not re.search(r'\d',m[1]):continue
        name=phone='';T=r'(?:\+?254|0)[\d*]{8,11}';N=r"([A-Z][A-Z .'\-]+?)"
        x=re.search(r'from\s+(?:\d{5,7}\s*-?\s*)?('+T+r')\s*-?\s*'+N+r'(?=\s*(?:\.|\bon\b|Account|Acc\b|New|$))',raw,re.I)
        if x:phone,name=x[1],x[2]
        else:
            x=re.search(r'from\s+'+N+r'\s+('+T+')',raw,re.I)
            if x:name,phone=x[1],x[2]
            else:
                x=re.search(r'from\s+'+N+r'(?=\s+on\b|\.|\s+Account)',raw,re.I);name=x[1] if x else ''
        c=re.search(r'\bAcc(?:ount)?\.?\s*(?:Number|No\.?)?[:.\s]*([A-Z0-9][A-Z0-9\-/ ]{0,18}?)(?=\s+(?:on|New|at)\b|[.,\n]|$)',raw,re.I);ref=c[1].strip() if c and not re.match(r'bal',c[1],re.I) else ''
        seen.add(m[1].upper());out.append({'id':m[1].upper(),'amount':float(a[1].replace(',','')),'at':sms_date(raw),'ref':ref,'phone':phone,'name':name.strip(),'src':'paste'})
    if not out and incoming:   # a bank or SACCO message, one at a time
        a=re.search(AMT,text,re.I);c=re.search(r'\b(?:ref(?:erence)?|trans(?:action)?(?:\s*id)?|receipt|code)\b(?:\s*(?:no|number|id))?[\s:.#-]*([A-Z0-9]*\d[A-Z0-9]{5,20})\b',text,re.I)
        if a and c and re.search(r'credited|received|deposit',text,re.I):
            x=re.search(r"\b(?:from|by)\s+([A-Z][A-Z .'\-]+?)(?=\s*(?:\.|,|\bon\b|\bref|\d|$))",text,re.I);p=re.search(r'\b(?:\+?254|0)[17][\d*]{8}\b',text)
            out.append({'id':c[1].upper(),'amount':float(a[1].replace(',','')),'at':sms_date(text),'ref':'','phone':p[0] if p else '','name':x[1].strip() if x else '','src':'bank'})
    return out[:200]
