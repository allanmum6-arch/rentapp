"""The admin section: screens made from the list in content.py."""
import re,json,copy,datetime
import store as S,content as C
from pages import E,intl,mix
MENU=[('Website',['contacts','logo','front','jobs','documents']),('Solutions',['health','software','medmaint','iot','solar'])]
def page(title,body,csrf='',at='',flash=None,count=0,ver=''):
    nav=''
    if csrf:
        l=lambda k,u,n,x='':'<a href="%s"%s>%s%s</a>'%(u,' aria-current="page"' if at==k else '',n,x)
        nav=('<nav class="menu" aria-label="Admin"><a class="site" href="/" target="_blank">Open the website</a>'+l('home','/admin','Start')+l('enquiries','/admin/enquiries','Enquiries','<b>%d</b>'%count if count else '')
         +''.join('<h2>%s</h2>'%h+''.join(l(k,'/admin/edit/'+k,E(S.DOC[k]['name'] if k in C.SITES else C.SCREENS[k][0])) for k in L) for h,L in MENU)+'<h2>Settings</h2>'+l('addresses','/admin/addresses','Web addresses')+l('history','/admin/history','Undo changes')+l('safety','/admin/safety','Password and backup')
         +'<form method="post" action="/admin/logout">'+tok(csrf)+'<button class="out">Log out</button></form></nav>')
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>'+E(title)+' | Website admin</title><link rel="icon" href="/icon.svg" type="image/svg+xml"><link rel="stylesheet" href="/admin.css?'+ver+'"><script src="/admin.js?'+ver+'" defer></script></head><body'+(' data-csrf="'+csrf+'"' if csrf else ' class="out"')+'>'
     +('<header class="bar"><a href="/admin"><b>Medsuite website</b></a><button type="button" id="mb" aria-expanded="false">Menu</button></header>' if csrf else '')+'<div class="wrap">'+nav+'<main>'+('<p class="flash%s" role="status">%s</p>'%(' bad' if flash[1] else '',E(flash[0])) if flash else '')+body+'</main></div></body></html>')
tok=lambda c:'<input type="hidden" name="csrf" value="'+c+'">'
def login(err='',ver=''):return page('Log in','<form class="login" method="post" action="/admin/login"><h1>Website admin</h1>'+('<p class="flash bad" role="alert">'+E(err)+'</p>' if err else '')+'<label>Password<input type="password" name="password" autocomplete="current-password" required autofocus></label><button class="b">Log in</button><p><a href="/">Back to the website</a></p></form>',ver=ver)
def get(d,k):
    for p in k.split('.'):d=d[p]
    return d
def put(d,k,v):
    *a,z=k.split('.')
    for p in a:d=d[p]
    d[z]=v
def jobsites():return [(k,S.DOC[k]['name']) for k in C.SITES]
# ---- one box
def box(f,name,v,n):
    kind,_,label,hp,mx=f;i='f'+str(n[0]);n[0]+=1;h='<small>'+E(hp)+'</small>' if hp else '';a=' id="%s" name="%s"'%(i,name)
    lab='<label for="%s">%s</label>'%(i,E(label));m=' maxlength="%d"'%mx if mx else ''
    if kind=='keep':return '<input type="hidden" name="%s" value="%s">'%(name,E(v))
    if kind=='area':return '<div class="f">'+lab+h+'<textarea%s%s rows="%d">%s</textarea></div>'%(a,m,14 if mx>5000 else 6 if mx>1000 else 3,E(v))
    if kind=='tick':return '<div class="f"><label class="tick"><input type="checkbox"%s value="yes"%s>%s</label>%s</div>'%(a,' checked' if v else '',E(label),h)
    if kind=='yes':return '<div class="f">'+lab+h+'<select%s><option value="yes"%s>Yes</option><option value="no"%s>No</option></select></div>'%(a,' selected' if v=='yes' else '','' if v=='yes' else ' selected')
    if kind=='pick':return '<div class="f">'+lab+h+'<select%s>%s</select></div>'%(a,''.join('<option value="%s"%s>%s</option>'%(k,' selected' if v==k else '',E(x)) for k,x in jobsites()))
    if kind=='color':return '<div class="f">'+lab+h+'<input type="color"%s value="%s"></div>'%(a,E(v))
    if kind in('img','logo','pdf'):
        ok=S.has(v);w='a PDF' if kind=='pdf' else 'a picture'
        return ('<div class="f up" data-kind="%s"><span class="lb" id="%sl">%s</span>%s<input type="hidden" name="%s" value="%s"><div class="pv">%s</div><div class="ub"><label class="b l">Choose %s<input type="file" accept="%s" aria-labelledby="%sl"></label><button type="button" class="b l rm"%s>Remove</button></div><p class="st" role="status"></p></div>'
         %(kind,i,E(label),h,name,E(v if ok else ''),('<a href="/media/%s" target="_blank">Open the file</a>'%v if kind=='pdf' else '<img src="/media/%s" alt="">'%v) if ok else '',w,'application/pdf' if kind=='pdf' else 'image/*',i,'' if ok else ' hidden'))
    t,x={'tel':('tel',' inputmode="tel"'),'email':('email',''),'url':('text',' inputmode="url" autocapitalize="none" placeholder="https://"'),'link':('text',' inputmode="url" autocapitalize="none"'),'num':('text',' inputmode="decimal"')}.get(kind,('text',''))
    return '<div class="f">'+lab+h+'<input type="%s"%s%s%s value="%s"></div>'%(t,a,m,x,E(v))
def item(k,f,x,n):
    one,F=f[4];return '<li class="it"><div class="ih"><b></b><button type="button" data-do="up" aria-label="Move up">Up</button><button type="button" data-do="down" aria-label="Move down">Down</button><button type="button" data-do="del">Remove</button></div>'+''.join(box(g,k+':'+g[1],x.get(g[1],''),n) for g in F)+'</li>'
def edit(k,csrf,doc=None,err=''):
    title,intro,view,F=C.SCREENS[k];d=doc or S.DOC;n=[0];o='';title=S.DOC[k]['name'] if k in C.SITES else title
    for f in F:
        kind,w,l,h,x=f
        if kind=='head':o+='<h2>'+E(l)+'</h2>'+('<p class="hp">'+E(h)+'</p>' if h else '')
        elif kind=='list':
            blank={g[1]:'yes' if g[0]=='yes' else 'health' if g[0]=='pick' else '' for g in x[1]}
            o+='<fieldset class="ls" data-one="'+E(x[0])+'"><legend>'+E(l)+'</legend>'+('<p class="hp">'+E(h)+'</p>' if h else '')+'<ol>'+''.join(item(w,f,y,n) for y in get(d,w))+'</ol><template>'+item(w,f,blank,[90000+n[0]*100])+'</template><button type="button" class="b l add">Add a '.replace('Add a ','Add '+('an ' if x[0][0] in 'aeiou' else 'a '))+E(x[0])+'</button></fieldset>'
        else:o+=box(f,w,get(d,w),n)
    return '<h1>'+E(title)+'</h1>'+('<p class="in">'+E(intro)+'</p>' if intro else '')+('<p class="flash bad" role="alert">'+E(err)+'</p>' if err else '')+'<form class="ed" method="post" action="/admin/edit/'+k+'">'+tok(csrf)+o+'<div class="sv"><button class="b">Save</button><a class="b l" href="'+view+'" target="_blank">See it on the website</a><span id="un" hidden>Not saved yet</span></div></form>'
# ---- checking what was typed
class Bad(Exception):pass
class Broken(Exception):pass
def one(f,v,where=''):
    kind,k,label,_,mx=f;v=re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u202a-\u202e\u2066-\u2069]','',str(v)).replace('\r\n','\n').replace('\r','\n').strip();l=(where+label) if label else k
    if kind=='area':v=re.sub(r'\n{3,}','\n\n',v)
    elif kind not in('tick',):v=re.sub(r'\s+',' ',v)
    if mx and len(v)>mx:raise Bad('%s is too long. Keep it under %d letters.'%(l,mx))
    if kind=='tel' and v and not intl(v):raise Bad('%s: check the number. It should look like 0712 345 678.'%l)
    if kind=='email' and v and not re.fullmatch(r"[\w.+'-]+@[\w-]+(\.[\w-]+)+",v):raise Bad('%s: check the email address.'%l)
    if kind in('url','link') and v:
        if kind=='link' and v.startswith('/') and not v.startswith('//'):return v
        if not re.match(r'https?://',v,re.I) and re.match(r'[\w-]+(\.[\w-]+)+(/|$)',v):v='https://'+v
        if not re.fullmatch(r"https?://[\w-]+(\.[\w-]+)+(:\d+)?([/?#][^\s\"<>\\]*)?",v,re.I):raise Bad('%s: paste the full link, starting with https://'%l)
    if kind=='num':
        v=v.replace(',','.')
        if v and (not re.fullmatch(r'\d{1,5}(\.\d{1,3})?',v)):raise Bad('%s: type a number, for example 1.2.'%l)
    if kind=='color':
        v=v.lower()
        if not re.fullmatch('#[0-9a-f]{6}',v):raise Bad('Choose a colour.')
        c=[int(v[i:i+2],16)/255 for i in(1,3,5)];c=[x/12.92 if x<=.03928 else ((x+.055)/1.055)**2.4 for x in c]
        if 1.05/(.2126*c[0]+.7152*c[1]+.0722*c[2]+.05)<4.5:raise Bad('That colour is too light for white words on the buttons. Choose a darker one.')
    if kind in('img','logo','pdf') and v:
        if not S.has(v) or v.endswith('.pdf')!=(kind=='pdf'):v=''
    if kind=='yes':v='yes' if v=='yes' else 'no'
    if kind=='pick' and v not in C.SITES:v='health'
    if kind=='keep' and not re.fullmatch('[a-z]*',v):v=''
    return v
NEED={'general.company':'Type the company name.','look.word':'Type the name for the box.'}
def screen(k,read,rows,doc):
    """Puts one screen's boxes into doc. read(name) and rows(name, fields) give what was typed."""
    first=''
    for f in C.SCREENS[k][3]:
        kind,w,l,h,x=f
        try:
            if kind=='head':continue
            if kind=='tick':put(doc,w,bool(read(w)))
            elif kind=='list':
                L=[]
                for r in rows(w,x[1]):
                    y={};name=next((r[g[1]] for g in x[1] if g[0] in('text','area')),'')
                    if not any(str(r[g[1]]).strip() for g in x[1] if g[0] not in('yes','pick','keep')):continue   # left empty
                    for g in x[1]:
                        try:y[g[1]]=one(g,r[g[1]],'%s, %s: '%(l,name[:30] or 'one without a name'))
                        except Bad as e:first=first or str(e);y[g[1]]=str(r[g[1]])
                    if not str(y[x[1][0][1]]).strip():first=first or '%s: one %s has no %s.'%(l,x[0],x[1][0][2].lower())
                    L.append(y)
                if len(L)>60:first=first or '%s: 60 is the most.'%l;L=L[:60]
                put(doc,w,L)
            else:
                v=one(f,read(w));put(doc,w,v)
                if w in NEED and not v:first=first or NEED[w]
                if w.endswith(('.name','.headline')) and not v:first=first or '%s cannot be empty.'%l
        except Bad as e:first=first or str(e);put(doc,w,str(read(w)))
    return first
def take(k,q):
    """q: what the form sent, name to list. Returns the new content and what is wrong, if anything."""
    doc=copy.deepcopy(S.DOC)
    def rows(w,F):
        c=[q.get(w+':'+g[1],[]) for g in F]
        if len({len(x) for x in c})>1:raise Broken('Some boxes did not arrive. Go back and save again.')
        return [dict(zip([g[1] for g in F],r)) for r in zip(*c)]
    err=screen(k,lambda w:q.get(w,[''])[0],rows,doc);return doc,err
def clean(doc):
    """The same checks for a whole backup. What is not right is left as it was at the start."""
    for k in C.SCREENS:
        trial=copy.deepcopy(doc)
        def rows(w,F):return [{g[1]:r.get(g[1],'') for g in F} for r in get(doc,w)]
        if screen(k,lambda w:get(doc,w),rows,trial):raise ValueError('content')
        doc=trial
    if not all(v=='' or HOST.fullmatch(v) for v in doc['addr'].values()):raise ValueError('address')
    return doc
HOST=re.compile(r'(?=.{4,100}$)[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*\.[a-z]{2,}')
# ---- the other screens
def todo():
    G=S.DOC['general'];D=S.DOC;t=[]
    def a(ok,what,why,u):t.append((ok,what,why,u))
    a(bool(G['phone']),'Phone number','Without it nobody can call you from the website.','edit/contacts');a(bool(G['whatsapp']),'WhatsApp number','Adds a WhatsApp button to every page.','edit/contacts');a(bool(G['email']),'Email','','edit/contacts')
    a(S.has(D['look']['logo']),'Logo','Until then the name is shown in a box, like your stamp.','edit/logo');a(any(S.has(x['photo']) for x in D['health']['equipment']),'Equipment you sell, with photos','The list there now is only a suggestion. Keep what you really sell.','edit/health')
    a(any(S.has(x['photo']) for x in D['jobs']),'Real jobs, with photos','This part stays hidden until you add the first job.','edit/jobs');a(D['iot']['rows']!=C.DEFAULT['iot']['rows'],'IoT solutions','Keep only what you can deliver today.','edit/iot')
    a(S.has(D['docs']['profile']),'Company profile (PDF)','For tenders.','edit/documents');a(bool(D['addr']['main']),'Web addresses','The last step, when you are happy with the pages.','addresses');return t
def home(csrf):
    T=todo();n=sum(1 for x in T if x[0]);w=[x for x in S.ASK if not x['done']]
    return ('<h1>Start</h1>'+('<a class="card" href="/admin/enquiries"><b>%d new %s</b><span>Latest: %s, %s</span></a>'%(len(w),'enquiry' if len(w)==1 else 'enquiries',E(w[-1]['name']),E(w[-1]['topic'] or 'no subject')) if w else '<p class="in">No new enquiries.</p>')
     +('<h2>To finish the website</h2><p class="in">%d of %d done.</p><ul class="todo">'%(n,len(T))+''.join('<li class="%s"><a href="/admin/%s"><b>%s</b><span>%s</span></a></li>'%('y' if ok else 'n',u,E(a),'Done' if ok else E(b) or 'Not added yet') for ok,a,b,u in T)+'</ul>' if n<len(T) else ''))
def when(t):
    try:d=datetime.datetime.fromisoformat(t);return d.strftime('%d %b %Y, %H:%M').lstrip('0')
    except ValueError:return t
def enquiries(csrf):
    o='<h1>Enquiries</h1>'
    if not S.ASK:return o+'<p class="in">Nobody has written yet. What people send with the form on the website comes here.</p>'
    A=sorted(S.ASK,key=lambda x:(x['done'],-x['ts']))[:300];o+='<p class="in"><a href="/admin/enquiries.csv">Download the list for Excel</a></p><ul class="enq">'
    for x in A:
        n=intl(x['phone']);o+=('<li class="%s"><div><b>%s</b><span>%s</span></div><p>%s%s</p>%s<div class="ub"><a class="b" href="tel:+%s">Call %s</a><a class="b l" href="https://wa.me/%s" target="_blank" rel="noopener">WhatsApp</a>'%('d' if x['done'] else '',E(x['name']),when(x['at']),E(x['topic'] or 'No subject'),', from the '+E(S.DOC[x['site']]['name'])+' page' if x['site'] in C.SITES else '','<p class="m">'+E(x['more']).replace('\n','<br>')+'</p>' if x['more'] else '',E(n),E(x['phone']),E(n))
         +''.join('<form method="post" action="/admin/enquiries">'+tok(csrf)+'<input type="hidden" name="id" value="%s"><button class="b l" name="do" value="%s"%s>%s</button></form>'%(E(x['id']),d,' data-sure="Delete this enquiry? It cannot be brought back."' if d=='delete' else '',t) for d,t in([('new','Not done yet')] if x['done'] else [('done','Mark as done')])+[('delete','Delete')])+'</div></li>')
    return o+'</ul>'
def csv():
    q=lambda v:'"'+("'" if re.match(r'[=+\-@\t\r]',str(v)) else '')+str(v).replace('"','""')+'"'
    return '\ufeff'+'\r\n'.join(','.join(map(q,r)) for r in [('Date','Name','Phone','About','Page','Message','Done')]+[(when(x['at']),x['name'],x['phone'],x['topic'],x['site'],x['more'],'Yes' if x['done'] else 'No') for x in reversed(S.ASK)])
def addresses(csrf,v=None,msg=''):
    a=v or S.DOC['addr'];ex={'main':'medsuite.co.ke','health':'health.medsuite.co.ke','software':'software.medsuite.co.ke','iot':'iot.medsuite.co.ke','solar':'solar.medsuite.co.ke'}
    return ('<h1>Web addresses</h1><p class="in">In Cloudflare, first add each address to the tunnel, all with the same service. Then type them here and save. Links on the website start using them, and Google may list the pages.</p>'+('<p class="flash bad" role="alert">'+E(msg)+'</p>' if msg else '')
     +'<form class="ed" method="post" action="/admin/addresses">'+tok(csrf)+''.join('<div class="f"><label for="a%s">%s</label><input id="a%s" name="%s" value="%s" placeholder="%s" autocapitalize="none" autocorrect="off" spellcheck="false"></div>'%(k,'Front page' if k=='main' else E(S.DOC[k]['name']),k,k,E(a[k]),ex[k]) for k in ex)
     +'<p class="hp">Each address is tested before it is saved, so no link leads nowhere. A solution without its own address opens on the front page’s address, for example medsuite.co.ke/solar.</p><div class="sv"><button class="b">Test and save</button></div></form>')
def hist(csrf):
    L=S.history();return '<h1>Undo changes</h1><p class="in">The last 40 versions are kept. Going back changes the words and pictures, not the enquiries, and can itself be undone.</p>'+('<ul class="hs">'+''.join('<li><span><b>%s</b>Before %s</span><form method="post" action="/admin/history">%s<input type="hidden" name="n" value="%s"><button class="b l" data-sure="Go back to how the website was before this change?">Go back to this</button></form></li>'%(when(t),E(w),tok(csrf),E(n)) for n,t,w in L)+'</ul>' if L else '<p>Nothing has been changed yet.</p>')
def safety(csrf):
    return ('<h1>Password and backup</h1><h2>Backup</h2><p class="in">One file with the words, pictures and enquiries. It holds people’s phone numbers, so keep it private.</p><p><a class="b" href="/admin/backup.zip">Download a backup</a></p><h2>Restore a backup</h2><p class="in">Puts back the words and pictures from the file. Enquiries are added to the ones you have.</p><form class="ed" id="rs">'+'<div class="f"><label for="rf">Backup file</label><input type="file" id="rf" accept=".zip"></div><button class="b l" data-sure="Replace the words and pictures on the website with this backup?">Restore</button><p class="st" role="status"></p></form>'
     '<h2>Change the password</h2><form class="ed" method="post" action="/admin/password">'+tok(csrf)+'<input type="text" name="u" value="Website admin" autocomplete="username" hidden><div class="f"><label for="p0">Password now</label><input type="password" id="p0" name="old" autocomplete="current-password" required></div><div class="f"><label for="p1">New password</label><small>10 characters or more.</small><input type="password" id="p1" name="new" minlength="10" autocomplete="new-password" required></div><div class="f"><label for="p2">New password again</label><input type="password" id="p2" name="again" autocomplete="new-password" required></div><button class="b">Change the password</button></form>')
