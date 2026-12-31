"""Everything the website keeps, in one folder outside the app: the words, pictures, enquiries and the admin login."""
import os,json,re,time,threading,secrets,hashlib,hmac,zipfile,datetime,copy
import content as C
ROOT=os.path.dirname(os.path.abspath(__file__));DATA=os.path.abspath(os.path.expanduser(os.environ.get('MEDSUITE_DATA') or ROOT+'/data'))
MEDIA=DATA+'/media';HIST=DATA+'/history';LOCK=threading.RLock();EAT=datetime.timezone(datetime.timedelta(hours=3))
for p in(DATA,MEDIA,HIST):os.makedirs(p,exist_ok=True)
try:os.chmod(DATA,0o700)
except OSError:pass
now=lambda:datetime.datetime.now(EAT)
def write(name,b):
    """Whole or not at all, also when the phone goes off in the middle."""
    t=name+'.new'
    with open(t,'wb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    os.replace(t,name)
def load(name,other):
    try:
        with open(DATA+'/'+name,encoding='utf-8') as f:return json.load(f)
    except FileNotFoundError:return other
    except ValueError:   # a damaged file is put aside, never written over
        os.replace(DATA+'/'+name,DATA+'/'+name+'.damaged-%d'%time.time());print(name,'was damaged and has been put aside.',flush=True);return None
def save(name,x):write(DATA+'/'+name,json.dumps(x,ensure_ascii=False,indent=1).encode())
def newest():
    for n in sorted(os.listdir(HIST),reverse=True):
        try:return json.load(open(HIST+'/'+n,encoding='utf-8'))['doc']
        except(ValueError,KeyError,OSError):continue
_d=load('content.json',{});DOC=C.filled(_d if _d is not None else newest() or {})
ASK=load('enquiries.json',[]) or [];ADMIN=load('admin.json',{}) or {}
FILE=re.compile(r'[0-9a-f]{20}\.(jpg|png|webp|pdf)')
def has(f):return bool(f and FILE.fullmatch(str(f)) and os.path.isfile(MEDIA+'/'+f))
# ---- the words
def keep(doc,what):
    """Save new content. The content before it goes to history, so it can be brought back."""
    global DOC
    with LOCK:
        if doc==DOC:return False
        write(HIST+'/%s-%s.json'%(now().strftime('%Y%m%d-%H%M%S'),secrets.token_hex(3)),json.dumps({'before':what,'at':now().isoformat(timespec='seconds'),'doc':DOC},ensure_ascii=False).encode())
        save('content.json',doc);DOC=doc
        for n in sorted(os.listdir(HIST))[:-40]:os.remove(HIST+'/'+n)
        return True
def history():
    out=[]
    for n in sorted(os.listdir(HIST),reverse=True):
        if n.endswith('.json'):
            try:x=json.load(open(HIST+'/'+n,encoding='utf-8'));out.append((n,x['at'],x['before']))
            except(ValueError,KeyError,OSError):pass
    return out
def bring_back(n):
    if not re.fullmatch(r'[\d-]+-[0-9a-f]{6}\.json',n or '') or not os.path.isfile(HIST+'/'+n):return False
    d=json.load(open(HIST+'/'+n,encoding='utf-8'));keep(C.filled(d['doc']),'going back');return True
# ---- pictures
def kind(b):
    if b[:3]==b'\xff\xd8\xff':return 'jpg'
    if b[:8]==b'\x89PNG\r\n\x1a\n':return 'png'
    if b[:4]==b'RIFF' and b[8:12]==b'WEBP':return 'webp'
    if b[:5]==b'%PDF-':return 'pdf'
def add_file(b,want):
    k=kind(b)
    if not k or (k=='pdf')!=(want=='pdf'):return None
    n=secrets.token_hex(10)+'.'+k;write(MEDIA+'/'+n,b);return n
READY=(('health','door','health'),('health','hero','health'),('software','door','software'),('iot','door','iot'),('iot','hero','iot'),('solar','door','solar'),('solar','hero','solar'),('medmaint','hero','medmaint'),('look','share','share'))
def ready_pictures():
    """Once: the pictures that come with the website go into the boxes that are still empty. After that they are like any other
    picture, so one that is taken off stays off, and Undo changes can take them all out again."""
    if ADMIN.get('pictures'):return 0
    with LOCK:
        d=copy.deepcopy(DOC);got={};n=0
        for part,box,name in READY:
            p=ROOT+'/pictures/'+name+'.jpg'
            if d[part][box] or not os.path.isfile(p):continue
            if name not in got:got[name]=add_file(open(p,'rb').read(),'img')
            if got[name]:d[part][box]=got[name];n+=1
        if n:keep(d,'the ready pictures went in')
        ADMIN['pictures']=1;save('admin.json',ADMIN);return n
def tidy():
    """Files that nothing uses any more, not even an older version, go after two days."""
    with LOCK:
        used=set(FILE_ANY.findall(json.dumps(DOC)))
        for n in os.listdir(HIST):used|=set(FILE_ANY.findall(open(HIST+'/'+n,encoding='utf-8').read()))
        for n in os.listdir(MEDIA):
            if n not in used and time.time()-os.path.getmtime(MEDIA+'/'+n)>172800:os.remove(MEDIA+'/'+n)
FILE_ANY=re.compile(r'[0-9a-f]{20}\.(?:jpg|png|webp|pdf)')
# ---- enquiries
def ask(name,phone,topic,site,more):
    with LOCK:
        t=now().isoformat(timespec='seconds')
        for x in ASK:
            if (x['name'],x['phone'],x['topic'],x['more'])==(name,phone,topic,more) and time.time()-x['ts']<600:return   # the same one sent twice
        ASK.append({'id':secrets.token_hex(6),'name':name,'phone':phone,'topic':topic,'site':site,'more':more,'at':t,'ts':time.time(),'done':False,'note':''});del ASK[:-1000];save('enquiries.json',ASK)
def change_ask(i,**k):
    with LOCK:
        for x in ASK:
            if x['id']==i:
                if k.get('delete'):ASK.remove(x)
                else:x.update(k)
                save('enquiries.json',ASK);return True
# ---- the login
def hashed(pw,salt):return hashlib.pbkdf2_hmac('sha256',pw.encode(),bytes.fromhex(salt),300_000).hex()
sha=lambda x:hashlib.sha256(x.encode()).hexdigest()
def set_password(pw):
    with LOCK:s=secrets.token_hex(16);ADMIN.update(salt=s,hash=hashed(pw,s),sessions={});save('admin.json',ADMIN)
def good(pw):return bool(ADMIN.get('hash')) and hmac.compare_digest(hashed(pw,ADMIN['salt']),ADMIN['hash'])
def start_admin(pw):
    """The password in the deployment is used the first time, and again whenever it is changed there."""
    if not ADMIN.get('hash') and not pw:raise SystemExit('No admin password yet. Add MEDSUITE_ADMIN_PASSWORD (10 characters or more) to the deployment, then restart.')
    if pw and len(pw)<10:raise SystemExit('MEDSUITE_ADMIN_PASSWORD needs 10 characters or more.')
    if pw and not(ADMIN.get('env') and hmac.compare_digest(hashed(pw,ADMIN['env'][:32]),ADMIN['env'][32:])):
        set_password(pw);s=secrets.token_hex(16);ADMIN['env']=s+hashed(pw,s);save('admin.json',ADMIN);print('Admin password set from the deployment.',flush=True)
def open_session(days=14):
    with LOCK:
        t=secrets.token_urlsafe(32);S={k:v for k,v in ADMIN.get('sessions',{}).items() if v['exp']>time.time()};S=dict(sorted(S.items(),key=lambda x:x[1]['exp'])[-9:]);S[sha(t)]={'exp':time.time()+days*86400,'csrf':secrets.token_urlsafe(24)};ADMIN['sessions']=S;save('admin.json',ADMIN);return t
def session(t):
    s=ADMIN.get('sessions',{}).get(sha(t)) if t else None;return s if s and s['exp']>time.time() else None
def close_session(t):
    with LOCK:
        if ADMIN.get('sessions',{}).pop(sha(t),None):save('admin.json',ADMIN)
# ---- backup
def backup(path):
    with LOCK,zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('content.json',json.dumps(DOC,ensure_ascii=False,indent=1));z.writestr('enquiries.json',json.dumps(ASK,ensure_ascii=False,indent=1))
        for n in sorted(set(FILE_ANY.findall(json.dumps(DOC)))):
            if has(n):z.write(MEDIA+'/'+n,'media/'+n,zipfile.ZIP_STORED)
def same(a,b):
    """b has the shape of a: only our own kind of content is let in."""
    if isinstance(a,dict):return isinstance(b,dict) and all(k in a and same(a[k],v) for k,v in b.items())
    if isinstance(a,list):return isinstance(b,list) and len(b)<=80 and all(isinstance(x,dict) and all(isinstance(k,str) and isinstance(v,str) and len(v)<20000 for k,v in x.items()) for x in b)
    return type(a)==type(b) and (not isinstance(b,str) or len(b)<20000)
def restore(path,clean):
    """clean(doc) checks every field the way the admin screens do."""
    try:
        with zipfile.ZipFile(path) as z:
            N=z.namelist()
            if sum(i.file_size for i in z.infolist())>400_000_000 or len(N)>2000:return 'That backup is too large.'
            d=json.loads(z.read('content.json'));q=json.loads(z.read('enquiries.json')) if 'enquiries.json' in N else []
            if not same(C.DEFAULT,d):return 'That file is not a backup of this website.'
            d=clean(C.filled(d));keys={'id','name','phone','topic','site','more','at','ts','done','note'}
            if not isinstance(q,list) or not all(isinstance(x,dict) and set(x)==keys and isinstance(x['ts'],(int,float)) and all(isinstance(x[k],str) and len(x[k])<3000 for k in keys-{'ts','done'}) for x in q):return 'The enquiries in that backup cannot be read.'
            for n in N:
                m=re.fullmatch(r'media/('+FILE.pattern+')',n)
                if m and not has(m[1]):
                    b=z.read(n)
                    if kind(b)==m[1].rsplit('.',1)[1]:write(MEDIA+'/'+m[1],b)
            with LOCK:
                keep(d,'restoring a backup');ids={x['id'] for x in ASK};ASK.extend(x for x in q if x['id'] not in ids);ASK.sort(key=lambda x:x['ts']);del ASK[:-1000];save('enquiries.json',ASK)
    except(zipfile.BadZipFile,KeyError,ValueError,OSError,NotImplementedError,RuntimeError):return 'That file is not a backup of this website.'
    return ''
