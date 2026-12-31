"""The public pages. Everything typed in the admin section is escaped here, and an empty part is left out."""
import html,re,math,os
from urllib.parse import quote,urlencode
from content import SITES
from art import DRAW,QR
E=lambda x:html.escape(str(x or ''),quote=True)
def intl(p):
    """A Kenyan number as 254..., or a full number from elsewhere. '' when it is not a phone number."""
    d=re.sub(r'\D','',str(p or ''))
    if re.fullmatch(r'0[17]\d{8}',d):return '254'+d[1:]
    if re.fullmatch(r'[17]\d{8}',d):return '254'+d
    if d.startswith('00'):d=d[2:]
    if re.fullmatch(r'2540[17]\d{8}',d):return '254'+d[4:]
    return d if re.fullmatch(r'[1-9]\d{8,14}',d) or re.fullmatch(r'0\d{8,9}',d) else ''
def tel(p):n=intl(p);return ('tel:'+n if n.startswith('0') else 'tel:+'+n) if n else ''
def paras(t):return ''.join('<p>'+E(x.strip()).replace('\n','<br>')+'</p>' for x in re.split(r'\n\s*\n',t or '') if x.strip())
def mix(c,k):return '#'+''.join('%02x'%round(255-(255-int(c[i:i+2],16))*k) for i in(1,3,5))
class Page:
    """d: the content. here: the site this address belongs to ('' for the main one). known: the address is one of the saved ones."""
    def __init__(s,d,known,base,admin=False,has=lambda f:False,ver=''):s.d,s.known,s.base,s.admin,s.has,s.ver=d,known,base,admin,has,ver
    # ---- addresses
    def url(s,site,topic='',at=''):
        a=s.d['addr'];q='?'+urlencode({'topic':topic}) if topic else '';h='#'+at if at else '';sub=site=='medmaint';k='software' if sub else site
        if s.known and k!='main' and a.get(k):p='https://'+a[k]+('/medmaint' if sub else '/')
        else:
            p='/' if k=='main' else '/software/medmaint' if sub else '/'+k
            if s.known and a['main']:p='https://'+a['main']+p
        return E(p+q+h)
    def on(s,k):return s.d[k]['on']
    def sites(s):return [k for k in SITES if s.on(k)]
    def pic(s,f,alt='',lazy=True,cls=''):return '<img src="/media/%s" alt="%s"%s%s>'%(E(f),E(alt),' loading="lazy"' if lazy else '',cls) if f and s.has(f) else ''
    def art(s,k,h=0):return '<svg class="dr" aria-hidden="true" viewBox="0 0 320 216"><g>'+DRAW[k]+'</g></svg>'
    # ---- the parts every page has
    def logo(s,dark=False):
        L=s.d['look'];f=(L['logo_dark'] if dark and s.has(L['logo_dark']) else L['logo']);img=s.pic(f,s.d['general']['company'],False)
        return '<a class="logo%s" href="%s">%s</a>'%(' on' if dark and img and f==L['logo'] else '',s.url('main'),img or '<b>'+E(L['word'] or s.d['general']['company'])+'</b>')
    def wa(s,about=''):
        n=intl(s.d['general']['whatsapp']);return 'https://wa.me/'+n+'?text='+quote('Hello, I would like to ask about '+(about or s.d['general']['company'])+'.') if n else ''
    def head(s,me,nav,name=''):
        G=s.d['general'];l=''.join('<a href="%s"%s>%s</a>'%(s.url(k),' aria-current="page"' if k==me else '',E(s.d[k]['name'])) for k in s.sites());ph=tel(G['phone'])
        return ('<a class="skip" href="#main">Skip to the page</a><div class="strip"><div class="w"><nav aria-label="Solutions">'+l+'</nav>'+('<a class="now" href="%s">Call %s</a>'%(E(ph),E(G['phone'])) if ph else '')+('<a class="now" href="%s" rel="noopener">WhatsApp</a>'%E(s.wa(name)) if s.wa() else '')+'</div></div>'
         '<header class="top"><div class="w">'+s.logo()+('<span class="in">'+E(name)+'</span>' if name else '')+'<nav aria-label="On this page">'+''.join('<a href="#%s">%s</a>'%x for x in nav if x)+'</nav></div></header>')
    def reach(s,full=True):
        G=s.d['general'];o=[]
        if tel(G['phone']):o.append(('Phone','<a href="%s">%s</a>'%(E(tel(G['phone'])),E(G['phone']))))
        if s.wa():o.append(('WhatsApp','<a href="%s" rel="noopener">%s</a>'%(E(s.wa()),E(G['whatsapp']))))
        if G['email']:o.append(('Email','<a href="mailto:%s">%s</a>'%(E(G['email']),E(G['email']))))
        if G['hours']:o.append(('Open',E(G['hours'])))
        if full and G['address']:o.append(('Visit',E(G['address']).replace('\n','<br>')+('<br><a href="%s" rel="noopener">Open the map</a>'%E(G['map']) if G['map'] else '')))
        if full and G['pobox']:o.append(('Post',E(G['pobox'])))
        if full and G['pay']:o.append(('Ways to pay',E(G['pay'])))
        if full and s.has(s.d['docs']['profile']):o.append(('For tenders','<a href="/company-profile.pdf">Company profile (PDF)</a>'))
        return '<div class="ct">'+''.join('<div><b>%s</b>%s</div>'%x for x in o)+'</div>' if o else ''
    def foot(s):
        G=s.d['general'];D=s.d['docs'];c=lambda h,L:'<div><h2>%s</h2><ul>%s</ul></div>'%(h,''.join('<li><a href="%s"%s>%s</a></li>'%(u,' rel="noopener"' if u.startswith('http') else '',E(n)) for n,u in L)) if L else '';M=lambda at:s.url('main',at=at)
        about=[('About us',M('about')),(s.d['home']['who_title'] or 'Who we serve',M('clients'))]+([(s.d['home']['work_title'] or 'Our work',M('work'))] if s.jobs('front') else [])+([('Company profile','/company-profile.pdf')] if s.has(D['profile']) else [])+[('Contact us',M('contact'))]
        sol=[]
        for k in s.sites():
            sol.append((s.d[k]['name'],s.url(k)))
            if k=='health' and s.d[k]['extra_on'] and s.d[k]['extra_title']:sol.append((s.d[k]['extra_title'],s.url(k,at='more')))
        pr=[(p['name'],s.link(p['link'])) for p in s.d['software']['products'] if s.link(p['link'])] if s.on('software') else []
        if s.on('iot') and s.d['iot']['extra_on'] and s.d['iot']['extra_menu']:pr.append((s.d['iot']['extra_menu'],s.url('iot',at='more')))
        he=[]
        if s.on('health'):he+=[(n,s.url('health',x['name'],'contact')) for w,n in(('repair|break','Report a breakdown'),('contract','Service contracts')) for x in s.d['health']['fopts'] if re.search(w,x['name'],re.I)][:4]
        if s.on('solar') and s.d['solar']['calc_on']:he.append(('Solar calculator',s.url('solar')))
        if s.on('software'):he.append((s.d['software']['ftitle'] or 'See it working',s.url('software',at='contact')))
        soc=[(n,E(G[k])) for k,n in(('facebook','Facebook'),('instagram','Instagram'),('linkedin','LinkedIn'),('tiktok','TikTok'),('x','X'),('youtube','YouTube')) if G[k]]+[(x['name'],E(x['link'])) for x in G['links'] if x['link']]
        ad='<br>'.join(x for x in(E(G['company']),E(G['address']).replace('\n','<br>'),E(G['pobox']),'<a href="%s">%s</a>'%(E(tel(G['phone'])),E(G['phone'])) if tel(G['phone']) else '','<a href="%s" rel="noopener">WhatsApp %s</a>'%(E(s.wa()),E(G['whatsapp'])) if s.wa() else '','<a href="mailto:%s">%s</a>'%(E(G['email']),E(G['email'])) if G['email'] else '') if x)
        q=('<a class="b" href="%s">Call</a>'%E(tel(G['phone'])) if tel(G['phone']) else '')+('<a class="b l" href="%s" rel="noopener">WhatsApp</a>'%E(s.wa()) if s.wa() else '')
        return ('<footer><div class="w"><div class="fa"><div>'+s.logo(True)+'<address>'+ad+'</address></div><div class="fb">'+c('About us',about)+c('Solutions',sol)+c('Products',pr)+c('Service and support',he)+c('Follow us',soc)+'</div></div>'
         '<div class="fz"><span>© '+E(G['company'])+'</span>'+''.join('<a href="/%s">%s</a>'%(k,n) for k,n in(('warranty','Warranty and returns'),('terms','Terms and conditions'),('privacy','Privacy policy')) if D[k].strip())+'</div></div></footer>'+('<div class="quick">'+q+'</div>' if q else ''))
    def wrap(s,title,desc,body,path='',screen='',index=True):
        L=s.d['look'];c=L['color'];sh=L['share'] if s.has(L['share']) else '';co=s.d['general']['company'];main=s.d['addr']['main']
        can='https://'+main+path if main and path.startswith('/') else path;t=E(title)+(' | '+E(co) if co and co not in title else '')
        return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+t+'</title><meta name="description" content="'+E(desc[:200])+'">'
         +('<link rel="canonical" href="'+E(can)+'">' if main and can else '')+('' if index and main else '<meta name="robots" content="noindex">')+'<meta name="theme-color" content="#12161f"><meta property="og:title" content="'+t+'"><meta property="og:description" content="'+E(desc[:200])+'"><meta property="og:type" content="website">'
         +('<meta property="og:image" content="'+E(s.base)+'/media/'+E(sh)+'">' if sh else '')+('<link rel="icon" href="/media/'+E(L['icon'])+'">' if s.has(L['icon']) else '<link rel="icon" href="/icon.svg" type="image/svg+xml">')
         +'<link rel="preload" href="/onest.woff2" as="font" type="font/woff2" crossorigin><link rel="stylesheet" href="/style.css?'+s.ver+'"><link rel="stylesheet" href="/look.css?'+c[1:]+'"><script src="/site.js?'+s.ver+'" defer></script></head><body>'+body+('<a class="edit" href="/admin/edit/'+screen+'">Edit this page</a>' if s.admin and screen else '')+'</body></html>')
    # ---- parts of a page
    def rows(s,L):return '<dl class="rows">'+''.join('<div><dt>%s</dt><dd>%s</dd></div>'%(E(x['name']),E(x['text']).replace('\n','<br>')) for x in L)+'</dl>'
    def two(s,at,h,L,grey):return '<section%s%s><div class="w sec two"><h2>%s</h2>%s</div></section>'%(' id="%s"'%at if at else '',' class="g"' if grey else '',E(h),s.rows(L)) if L else ''
    def steps(s,at,h,L,note='',grey=True):return '<section id="%s"%s><div class="w sec"><h2 class="m">%s</h2><ol class="steps">%s</ol>%s</div></section>'%(at,' class="g"' if grey else '',E(h),''.join('<li><b>%d. %s</b>%s</li>'%(i,E(x['name']),E(x['text'])) for i,x in enumerate(L,1)),'<p class="note">'+E(note)+'</p>' if note else '') if L else ''
    def jobs(s,k):return [x for x in s.d['jobs'] if (x['front']=='yes' if k=='front' else x['site']==k)][:6 if k=='front' else 24]
    def work(s,k,h):
        J=s.jobs(k);return '<section id="work"><div class="w sec"><h2 class="m">%s</h2><ul class="cards j">%s</ul></div></section>'%(E(h or 'Our work'),''.join('<li>%s<b>%s</b>%s</li>'%(s.pic(x['photo'],x['title']),E(x['title']),''.join('<span>'+E(x[f])+'</span>' for f in('place','detail') if x[f])) for x in J)) if J else ''
    def more(s,k,button=''):
        S=s.d[k]
        if not S['extra_on'] or not S['extra_title']:return ''
        i=s.pic(S['extra_photo'],S['extra_title']);t=paras(S['extra_text']);b='<a class="b" href="%s">%s</a>'%(s.url(k,S.get('extra_topic',''),'contact'),E(button)) if button else ''
        return '<section id="more"><div class="w sec %s">%s</div></section>'%(('pair',(i+'<div class="t"><h2>'+E(S['extra_title'])+'</h2>'+t+b+'</div>')) if i else ('two','<h2>'+E(S['extra_title'])+'</h2><div class="txt big">'+t+('<div>'+b+'</div>' if b else '')+'</div>'))
    def link(s,x):
        x=(x or '').strip()
        if x.strip('/')=='medmaint':return s.url('medmaint') if s.d['medmaint']['on'] else ''
        return E(x) if re.match(r'https?://',x) or re.match(r'/(?!/)',x) else ''
    def form(s,k,S,q,opts,sent=None,err='',f={},topic='',grey=False):
        v=lambda n:E(f.get(n,''));pick=f.get('topic') or topic;act=s.url(k) if k!='main' else s.url('main')
        if sent is not None:
            w=s.wa(sent);b='<div class="ok" role="status"><h3>We have your number</h3><p>We will call you back'+(', or you can write to us now' if w else '')+'.</p>'+('<a class="b" href="'+E(w)+'" rel="noopener">Write on WhatsApp</a>' if w else '')+'</div>'
        else:
            b=('<form class="ask" method="post" action="/enquiry"><input type="hidden" name="site" value="'+k+'">'+('<p class="err" role="alert">'+E(err)+'</p>' if err else '')+'<label>Your name<input type="text" name="name" autocomplete="name" maxlength="80" required value="'+v('name')+'"></label><label>Phone number<input type="tel" name="phone" autocomplete="tel" maxlength="24" required placeholder="0712 345 678" value="'+v('phone')+'"></label>'
             +('<label class="full">'+E(q or 'What is it about?')+'<select name="topic">'+''.join('<option%s>%s</option>'%(' selected' if x==pick else '',E(x)) for x in opts)+'</select></label>' if opts else '')
             +'<label class="full">Anything to add?<textarea name="more" maxlength="1000" rows="3">'+v('more')+'</textarea></label><label class="hp" aria-hidden="true">Leave this empty<input type="text" name="website" tabindex="-1" autocomplete="off"></label><button class="b">'+E(S.get('fbutton') or 'Ask us to call')+'</button>'
             +('<small>We use your details only to answer you. <a href="/privacy">Privacy policy</a></small>' if s.d['docs']['privacy'].strip() else '')+'</form>')
        c=s.reach(k=='main')
        return '<section id="contact"%s><div class="w sec two"><div class="side"><h2>%s</h2>%s%s</div><div>%s</div></div></section>'%(' class="g"' if grey else '',E(S['ftitle'] or 'Contact us'),'<p>'+E(S['ftext'])+'</p>' if S['ftext'] else '',c,b)
    def hero(s,k,right,extra=''):
        S=s.d[k];b='<a class="b" href="#contact">'+E(S['button'])+'</a>' if S.get('button') else ''
        return '<section class="w hero"><div class="t"><h1>'+E(S['headline'])+'</h1><p class="lead">'+E(S['intro'])+'</p>'+('<div class="btns">'+b+extra+'</div>' if b or extra else '')+'</div><div class="s">'+right+'</div></section>'
    # ---- the pages
    def main(s,**k):
        H=s.d['home'];d=''.join('<a class="door" href="%s">%s<span><h2 class="d">%s</h2><p>%s</p></span><i>%s</i></a>'%(s.url(x),s.pic(s.d[x]['door'],'',False) or s.art(x),E(s.d[x]['name']),E(s.d[x]['short']),E(s.d['addr'][x] or 'Open '+s.d[x]['name'])) for x in s.sites())
        who=''
        for r in H['who']:
            c=', '.join('<a href="%s">%s</a>'%(s.url(x),E(r[x])) for x in SITES if r[x] and s.on(x))
            if c:who+='<div><dt>%s</dt><dd>%s</dd></div>'%(E(r['name']),c)
        job=s.work('front',H['work_title'])
        return s.wrap(H['headline'],H['intro'],s.head('main',[who and('clients',E(H['who_title'] or 'Who we serve')),job and('work',E(H['work_title'] or 'Our work')),H['about'].strip() and('about','About us'),('contact','Contact')])+'<main id="main"><section class="w first"><h1>'+E(H['headline'])+'</h1><p class="lead">'+E(H['intro'])+'</p></section><section class="w doors" aria-label="Our solutions">'+d+'</section>'
         +('<section id="clients" class="g"><div class="w sec two"><h2>'+E(H['who_title'])+'</h2><dl class="rows">'+who+'</dl></div></section>' if who else '')+job
         +('<section id="about"%s><div class="w sec two"><h2>'%(' class="g"' if job or not who else '')+E(H['about_title'])+'</h2><div class="txt big">'+paras(H['about'])+'</div></div></section>' if H['about'].strip() else '')
         +s.form('main',H,'What is it about?',[s.d[x]['name'] for x in s.sites()]+['Something else'],grey=not(job or not who),**k)+'</main>'+s.foot(),'/','front')
    def solution(s,k,**q):
        S=s.d[k];T=lambda at,h:(at,E(h));O=[x['name'] for x in S['fopts']];F=lambda **g:s.form(k,S,S['fq'],O,**g,**q);W=s.work(k,S['work_title']);X=s.more(k,S.get('extra_button','')) if 'extra_on' in S else '';N=[]
        img=s.pic(S['hero'],S['name'],False) or s.art(k)
        if k=='health':
            L=S['equipment'];a=[x for x in L if s.has(x['photo'])];b=[x for x in L if x not in a]
            e='<section id="equipment"><div class="w sec"><h2 class="m">'+E(S['equip_title'])+'</h2>'+('<ul class="cards">'+''.join('<li>'+s.pic(x['photo'],x['name'])+'<b>'+E(x['name'])+'</b></li>' for x in a)+'</ul>' if a else '')+('<ul class="plain">'+''.join('<li>'+E(x['name'])+'</li>' for x in b)+'</ul>' if b else '')+'</div></section>' if L else ''
            brk=next((x for x in O if re.search('repair|break',x,re.I)),'');M=s.d['medmaint'];st=s.steps('service',S['steps_title'],S['steps'],S['steps_note'])
            body=s.hero(k,img,'<a class="b l" href="'+s.url(k,brk,'contact')+'">Report a breakdown</a>' if brk else '')+e+st+X+W+('<section class="g"><div class="w call"><p>Want to keep track of all your machines yourself? '+E(M['name'])+' is our software for that.</p><a class="b" href="'+s.url('medmaint')+'">See '+E(M['name'])+'</a></div></section>' if M['on'] and s.on('software') else '')+F()
            N=[e and T('equipment','Equipment'),st and T('service','Service and repair'),X and T('more',S['extra_title'])]
        elif k=='software':
            p=''.join('<article class="prod">%s<div><h3>%s</h3><b>%s</b><p>%s</p>%s</div>%s</article>'%(s.pic(x['photo'],x['name']) or s.mini(x['pic']),E(x['name']),E(x['who']),E(x['text']),'<p>'+E(x['note'])+'</p>' if x['note'] else '','<a class="go" href="%s">%s</a>'%(s.link(x['link']),E(x['button'] or 'Open '+x['name'])) if s.link(x['link']) else '') for x in S['products'])
            r=s.two('how',S['steps_title'],S['rows'],True)
            body='<section class="w first"><h1>'+E(S['headline'])+'</h1><p class="lead">'+E(S['intro'])+'</p></section><section id="products" class="w prods" aria-label="Products">'+p+'</section>'+r+W+F();N=[p and T('products','Products'),r and T('how',S['steps_title'])]
        elif k=='iot':
            m=s.pic(S['hero'],S['name'],False) or('<ul class="msgs" aria-label="Example messages">'+''.join('<li><span>%s</span><i>%s</i></li>'%(E(x['text']),E(x['time'])) for x in S['sms'])+'</ul>' if S['sms'] else s.art(k));r=s.two('areas',S['rows_title'],S['rows'],False)
            t='<section id="watch" class="g"><div class="w sec"><h2 class="m">'+E(S['table_title'])+'</h2><div class="tw"><table><thead><tr><th scope="col">Place</th><th scope="col">What the device checks</th><th scope="col">You get a message when</th></tr></thead><tbody>'+''.join('<tr><th scope="row">%s</th><td data-l="Checks">%s</td><td data-l="Tells you when">%s</td></tr>'%(E(x['name']),E(x['checks']),E(x['when'])) for x in S['table'])+'</tbody></table></div></div></section>' if S['table'] else ''
            body=s.hero(k,m)+r+t+X+s.steps('how',S['steps_title'],S['steps'])+W+F();N=[r and T('areas','Solutions'),t and T('watch',S['table_title']),X and T('more',S['extra_menu'] or S['extra_title'])]
        else:
            r=s.two('who',S['rows_title'],S['rows'],False);st=s.steps('how',S['steps_title'],S['steps']);cal=s.calc() if S['calc_on'] and S['calc'] else ''
            top='<section class="w hero"><div class="t"><h1>'+E(S['headline'])+'</h1><p class="lead">'+E(S['intro'])+'</p>'+img+'</div><div class="s">'+cal+'</div></section>' if cal else s.hero(k,img)
            body=top+r+W+st+F();N=[r and T('who',S['rows_title']),st and T('how',S['steps_title'])]
        a=s.d['addr'][k];return s.wrap(S['headline'] if S['name'] in S['headline'] else S['name']+': '+S['headline'],S['intro'],s.head(k,N+[W and('work','Our work'),('contact','Contact')],S['name'])+'<main id="main">'+body+'</main>'+s.foot(),'https://'+a+'/' if a else '/'+k,k)
    def calc(s):
        S=s.d['solar'];num=lambda x:float(x) if re.fullmatch(r'\d+(\.\d+)?',x or '') else 0;w=(num(S['watts']) or 450)/1000;u=sum(num(x['units']) for x in S['calc'] if x['start']=='yes')
        return ('<div class="calc" data-watts="%g"><fieldset><legend class="sr">What do you use?</legend><div class="p">'%(w*1000))+''.join('<label><input type="checkbox" value="%s"%s>%s</label>'%(E(x['units']),' checked' if x['start']=='yes' else '',E(x['name'])) for x in S['calc'])+'</div></fieldset><dl aria-live="polite"><div><dt>Power you use in a day</dt><dd data-c="u">%s units</dd></div><div><dt>Solar panels, %g watts each</dt><dd data-c="p">%d</dd></div><div><dt>Battery for the night</dt><dd data-c="b">%s kWh</dd></div></dl><a class="b" href="#contact">%s</a></div>'%('%.1f'%u,w*1000,math.ceil(u/(4.5*.75)/w-1e-9),'%.1f'%(math.ceil(u*.6/.85/.5-1e-9)*.5),E(S['button'] or 'Ask for a quotation'))
    def mini(s,k,solo=False):
        if k=='rent':x='<div class="rent">'+''.join('<p><b>%s</b><span>%s</span><em%s>%s</em></p>'%r for r in(('A1','6,500','','Paid'),('A2','6,500','','Paid'),('A3','7,000',' class="n"','Not paid'),('A4','6,500','','Paid')))+'</div>'
        elif k=='till':x='<div class="till"><div><span>Unga 2kg<b>210</b></span><span>Sugar<b>165</b></span><span>Milk<b>60</b></span></div><p>3 items<b>KES 435</b></p><div><span>Cash</span><span>M-Pesa</span></div></div>'
        elif k=='tag':x='<div class="tag"><p><span><b>Patient monitor</b>Maternity ward, bed 4</span>'+QR+'</p>'+('<p>Last repair<b>2 Nov 2026</b></p>' if solo else '')+'<p>Next service<b>14 Mar 2027</b></p></div>'
        else:return s.art('software')
        return '<div class="pic%s" aria-hidden="true">%s</div>'%(' solo' if solo else '',x)
    def medmaint(s):
        M=s.d['medmaint'];S=s.d['software'];t=next((x['name'] for x in S['fopts'] if M['name'].lower() in x['name'].lower()),'');u=s.url('software',t,'contact');b='<a class="b" href="'+u+'">'+E(M['button'] or 'Ask for a demonstration')+'</a>';r=s.two('what',M['rows_title'],M['rows'],False);i=s.pic(M['photo'],M['name']+' screen')
        a=s.d['addr']['software'];return s.wrap(M['name']+': '+M['headline'],M['intro'],s.head('software',[r and('what',E(M['rows_title']))],M['name'])+'<main id="main"><section class="w hero"><div class="t"><h1>'+E(M['headline'])+'</h1><p class="lead">'+E(M['intro'])+'</p>'+b+'</div><div class="s">'+(s.pic(M['hero'],M['name'],False) or s.mini('tag',True))+'</div></section>'+r
         +('<section class="w shot">'+i+'</section>' if i else '')+('<section class="g"><div class="w sec end"><div class="txt"><h2>'+E(M['end_title'])+'</h2>'+paras(M['end_text'])+'</div>'+b+'</div></section>' if M['end_title'] else '')+'</main>'+s.foot(),'https://'+a+'/medmaint' if a else '/software/medmaint','medmaint')
    def doc(s,k,title):return s.wrap(title,title+' of '+s.d['general']['company'],s.head('',[])+'<main id="main"><div class="w sec doc"><h1>'+E(title)+'</h1><div class="txt">'+paras(s.d['docs'][k])+'</div></div></main>'+s.foot(),'/'+k,'documents')
    def lost(s):return s.wrap('Page not found','',s.head('',[])+'<main id="main"><div class="w sec doc"><h1>That page is not here</h1><p class="lead">It may have moved. Start from the front page.</p><p class="lead"><a class="b" href="'+s.url('main')+'">Front page</a></p></div></main>'+s.foot(),'','',False)
