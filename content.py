"""What the website says, and which screen of the admin section edits it. The words here are only the starting point:
once something is saved in the admin section, the saved words count."""
import copy
SITES=('health','software','iot','solar')
PRIVACY='''This page explains what Medsuite Systems Ltd does with the details you give us on this website.

What we collect: your name, your phone number, what you are asking about and anything you add in the message. We ask for nothing else, and we do not use advertising or tracking cookies.

Why: to call you or write to you about your request, and to prepare a quotation if you ask for one.

Who sees it: the people at Medsuite who answer enquiries. We do not sell your details or give them to other companies for marketing.

How long: we delete enquiries that we no longer need. If you become a client, we keep the records that the law requires for business and tax.

Your rights: you can ask us what we hold about you, ask us to correct it, or ask us to delete it. Use the contacts on this website. If you are not satisfied, you can complain to the Office of the Data Protection Commissioner of Kenya.'''
def site(name,short,headline,intro,button,ftitle,ftext,fq,opts,fb):
    return dict(on=True,name=name,short=short,door='',headline=headline,intro=intro,button=button,hero='',ftitle=ftitle,ftext=ftext,fq=fq,fopts=[{'name':x} for x in opts],fbutton=fb)
R=lambda k,rows:[dict(zip(k,x)) for x in rows]
DEFAULT=dict(
 general=dict(company='Medsuite Systems Ltd',phone='',whatsapp='',email='',pobox='P.O. Box 49357-00100, Nairobi',address='',map='',hours='',pay='',facebook='',instagram='',linkedin='',tiktok='',x='',youtube='',links=[]),
 look=dict(word='MEDSUITE',logo='',logo_dark='',icon='',color='#1d3c9c',share=''),
 home=dict(headline='Medical equipment, software, IoT solutions and solar energy',intro='Medsuite Systems supplies, installs and maintains all four. Choose a solution to open its website.',
  who_title='Who we serve',who=R(('name',)+SITES,[('Hospitals and clinics','Equipment and repair','equipment records','oxygen and fridge monitoring','solar backup'),('Landlords and agents','','Rent collection','room alarms and access','solar for buildings'),('Shops and restaurants','','Sales and stock','freezer monitoring','solar backup'),('Farms','','','Poultry house monitoring','solar water pumping')]),
  work_title='Our work',about_title='One company behind all four',about='Medsuite Systems Ltd is a Kenyan company based in Nairobi.\n\nThe four often meet. A health centre can buy its oxygen equipment from us, run it on solar, and get a message if the pressure drops.',
  ftitle='Contact the office',ftext='Tell us what you need and we will call you back.'),
 health=dict(site('Medical equipment','Hospital equipment sales, installation, service and repair.','Hospital equipment, sold and kept working','We supply it, install it and train your staff on it. When it breaks down, we repair it.','Ask for a quotation','Ask us','Tell us what you need and we will call you back.','What do you need?',['A quotation for equipment','A repair','A service contract','Medical gas piping'],'Ask us to call'),
  equip_title='Equipment we supply',equipment=[{'name':x,'photo':''} for x in('Patient monitors','Oxygen concentrators','Autoclaves','Ultrasound machines','X-ray machines','Theatre equipment','Laboratory equipment','Maternity equipment')],
  steps_title='When a machine breaks down',steps=R(('name','text'),[('Tell us','Which machine, where it is and what it is doing.'),('We come and look','A technician checks it and tells you what is wrong.'),('You approve the cost','You get the price before any part is bought.'),('We repair and test','You sign for it once it is working.')]),
  steps_note='To avoid breakdowns, take a service contract. We visit on fixed dates and leave a signed report for each machine.',
  extra_on=True,extra_title='Medical gas piping',extra_text='Oxygen from the manifold to the bed: piping, outlets, pressure testing and the papers that go with it.',extra_photo='',work_title='Jobs we have done'),
 software=dict(site('Software','Systems for rentals, shops, restaurants and hospitals.','Software for rentals, shops and hospitals','Three products, each made for one kind of work. Each has its own website and login.','','See it working','Tell us which one and we will show it to you.','Which product?',['Bomaly, for rentals','Mboka360, for shops and restaurants','MedMaint Pro, for hospitals','I need something else built'],'Ask for a demonstration'),
  products=R(('name','who','text','note','button','link','photo','pic'),[('Bomaly','For landlords and agents','Records every rent payment against the right house, gives the receipt, and shows who has not paid.','Works on any phone or computer with internet.','Go to Bomaly','https://bomaly.medsuite.co.ke/about','','rent'),
   ('Mboka360','For shops and restaurants','Sells, counts your stock and does the accounts. Also for chemists, salons and workshops.','Keeps selling when the internet is off.','Go to Mboka360','https://mboka360.co.ke','','till'),
   ('MedMaint Pro','For biomedical departments','Keeps each machine’s faults, repairs, service dates and documents in one place.','Runs on the hospital’s own network.','Go to MedMaint Pro','/medmaint','','tag')]),
  steps_title='How we set it up',rows=R(('name','text'),[('We start it with you','Your houses, stock or machines go in first, and your people learn to use it.'),('Your money comes to you','Rent and sales are paid to your own till or Paybill. We never hold it.'),('Your records stay yours','Each client’s records are kept apart, and you can take a copy.')]),work_title='Where it is in use'),
 medmaint=dict(on=True,name='MedMaint Pro',headline='Know the state of every machine in the hospital',intro='Scan the label on a machine and see its faults, its repairs and when it is next due for service.',button='Ask for a demonstration',hero='',
  rows_title='What the department does with it',rows=R(('name','text'),[('Faults and repairs','A ward reports a fault, a technician takes the job and closes it when it is done.'),('Planned service','Service dates come up on time, and each visit is signed for.'),('Calibration and contracts','Dates and papers for each machine and each supplier.'),('Spare parts','What is in the store and which repair used it.'),('Manuals and certificates','Kept with the machine they belong to.')]),
  photo='',end_title='It stays inside the hospital',end_text='We install it on a computer in the hospital. Staff open it over the hospital’s own network, so it works without internet.'),
 iot=dict(site('IoT solutions','Smart monitoring, security, vehicle and farm devices.','Devices that watch, control and alert','We build and install IoT devices for hospitals, buildings, vehicles and farms. You follow them from your phone.','Tell us what you need','Tell us what you need','If it is not on the list, ask. We build devices to order.','Which IoT solution?',['Smart monitoring','Security and access','Vehicles','Smart farming','Something else'],'Ask us to call'),
  sms=R(('text','time'),[('Mains power is off. The generator has not started.','2:14 am'),('Vaccine fridge is at 9°C. The limit is 8°C.','2:39 am'),('Generator is running. Fridge is cooling.','2:51 am')]),
  rows_title='Our IoT solutions',rows=R(('name','text'),[('Smart monitoring','Watches oxygen, fridges, power and generators, and sends a message when something is wrong.'),('Security and access','Room alarms, and doors or room power that work only for the right person.'),('Vehicles','Shows where a vehicle is and when its engine starts.'),('Smart farming','Watches heat and power in poultry houses.')]),
  table_title='Smart monitoring',table=R(('name','checks','when'),[('Hospital oxygen','Pressure in the cylinders and in the ward pipe','A bank is running low, or ward pressure drops'),('Fridges and cold rooms','Temperature, all the time','It gets too warm or too cold'),('Power and generators','Mains, generator and battery','Power goes off, or the generator does not start')]),
  extra_on=True,extra_menu='SmartGuard alarm',extra_title='Security: the SmartGuard room alarm',extra_text='A small alarm you carry with you when you move. It uses a SIM card, so it needs no internet.',extra_photo='',extra_button='Ask about SmartGuard',extra_topic='Security and access',
  steps_title='How it works',steps=R(('name','text'),[('We visit','We see what you need and check the phone signal there.'),('We fit the device','It works on mains or a battery, and sends by SIM card or Wi-Fi.'),('You choose who is told','You, the caretaker, the technician, or all of them.')]),work_title='Devices we have installed'),
 solar=dict(site('Solar energy','Solar power for homes, businesses and health centres.','What do you want to keep on?','Pick what you use and see roughly how much solar you need. We confirm it when we visit.','Ask for a quotation','Ask for a quotation','Tell us where it is and we will arrange a visit.','What is it for?',['A home','A shop or business','A health centre or school','A farm'],'Ask us to call'),
  calc_on=True,calc=R(('name','units','start'),[('Lights','0.3','yes'),('TV and decoder','0.5','yes'),('Fridge','1.2','yes'),('Wi-Fi','0.25','yes'),('Computer','0.6','no'),('Shop freezer','2.4','no'),('Water pump','1.5','no'),('CCTV cameras','0.7','no')]),watts='450',
  rows_title='Who it is for',rows=R(('name','text'),[('Homes','Lights, fridge, TV and Wi-Fi stay on when the power goes.'),('Shops and businesses','Keep the till, freezer and lights running, and cut the power bill.'),('Health centres','Oxygen equipment, vaccine fridges and lights, including places with no mains power.'),('Farms','Water pumping, poultry house lights and heating controls.')]),
  steps_title='How we work',steps=R(('name','text'),[('We visit','We check the roof, the wiring and what you use.'),('You get a written price','Panels, battery, inverter and labour, each on its own line.'),('We install','We connect it, test it and show you how to use it.'),('We look after it','We come back to clean, check and repair.')]),work_title='Systems we have installed'),
 jobs=[],
 docs=dict(profile='',privacy=PRIVACY,terms='',warranty=''),
 addr=dict(main='',health='',software='',iot='',solar=''))
def fresh():return copy.deepcopy(DEFAULT)
def filled(d,base=None):
    """Saved content, with anything a newer version of the website has added."""
    base=fresh() if base is None else base
    for k,v in base.items():
        if k not in d or type(d[k])!=type(v):d[k]=v
        elif isinstance(v,dict):filled(d[k],v)
    return d
# ---- the admin screens. A field: (kind, where, label, help, longest)
T=lambda k,l,h='',n=120:('text',k,l,h,n)
A=lambda k,l,h='',n=600:('area',k,l,h,n)
I=lambda k,l,h='':('img',k,l,h,0)
H=lambda l,h='':('head','',l,h,0)
ON=lambda k,l,h='':('tick',k,l,h,0)
L=lambda k,l,one,fields,h='':('list',k,l,h,(one,fields))
ROW=[T('name','Name'),A('text','Text','',400)]
def basics(s,hero='Picture beside the headline'):
    return [H('Top of the page'),T(s+'.name','Name of this solution','Shown in the menus and on the front page.',40),T(s+'.short','One line for the front page','',140),I(s+'.door','Picture on the front page','Leave empty to show the line drawing.'),T(s+'.headline','Headline','',90),A(s+'.intro','Text under the headline','',300)]+([I(s+'.hero',hero,'Leave empty to show the example messages.' if s=='iot' else 'Leave empty to show the drawing.')] if hero else [])
def form(s):return [H('Enquiry form'),T(s+'.ftitle','Heading','',60),A(s+'.ftext','Text beside the form','',200),T(s+'.fq','The question','',60),L(s+'.fopts','Choices','choice',[T('name','Choice','',60)]),T(s+'.fbutton','Words on the button','',40)]
SHOW=lambda s:ON(s+'.on','Show this solution on the website','Untick to hide it everywhere until you are ready.')
SCREENS={
 'contacts':('Contacts and address','Shown at the top, in the contact part and at the bottom of every page. Anything left empty is not shown.','/',[
   T('general.company','Company name','',60),('tel','general.phone','Phone number','For example 0712 345 678',20),('tel','general.whatsapp','WhatsApp number','Visitors tap it to write to you.',20),('email','general.email','Email','',90),
   T('general.pobox','Postal address','',90),A('general.address','Office or workshop','Street, building and town, so people can visit.',200),('url','general.map','Google Maps link','Open the place in Google Maps, tap Share, and paste the link.',400),T('general.hours','Opening hours','For example: Monday to Friday, 8 am to 5 pm',90),T('general.pay','Ways to pay','For example: M-Pesa, bank transfer',120),
   H('Social media','Paste the full link of each page you have.'),*[('url','general.'+k,n,'',300) for k,n in(('facebook','Facebook'),('instagram','Instagram'),('linkedin','LinkedIn'),('tiktok','TikTok'),('x','X'),('youtube','YouTube'))],
   L('general.links','Extra links at the bottom','link',[T('name','Name','',50),('url','link','Address','',300)])]),
 'logo':('Logo and colour','Without a logo, the website shows the company name in a box, like your stamp.','/',[
   T('look.word','Name in the box','Used when there is no logo.',24),('logo','look.logo','Logo','A PNG with a clear background looks best.',0),('logo','look.logo_dark','Logo for the dark part at the bottom','A white or light version. Leave empty to use the first one.',0),('logo','look.icon','Small icon for the browser tab','A square picture.',0),
   ('color','look.color','Main colour','Used for buttons, links and small details.',7),I('look.share','Picture when the link is shared','Shows on WhatsApp and Facebook. Wide pictures work best.')]),
 'front':('Front page','','/',[H('Top of the page'),T('home.headline','Headline','',110),A('home.intro','Text under the headline','',300),H('Who we serve'),T('home.who_title','Heading','',60),L('home.who','Kinds of clients','client',[T('name','Client','',50),T('health','From medical equipment','',60),T('software','From software','',60),T('iot','From IoT','',60),T('solar','From solar','',60)],'Each filled box becomes a link to that solution.'),
   H('Our work'),T('home.work_title','Heading','The jobs are added under Jobs done.',60),H('About the company'),T('home.about_title','Heading','',60),A('home.about','Text','Leave an empty line between paragraphs.',2500),H('Contact'),T('home.ftitle','Heading','',60),A('home.ftext','Text','',200)]),
 'health':('Medical equipment','','/health',[SHOW('health')]+basics('health')+[T('health.button','Words on the main button','',40),H('Equipment'),T('health.equip_title','Heading','',60),L('health.equipment','Equipment','item',[T('name','Name','',60),I('photo','Photo')],'Items with a photo are shown first, as pictures. The rest are a plain list.'),
   H('Steps'),T('health.steps_title','Heading','',60),L('health.steps','Steps','step',ROW),A('health.steps_note','Text under the steps','',400),H('Medical gas piping'),ON('health.extra_on','Show this part'),T('health.extra_title','Heading','',60),A('health.extra_text','Text','',600),I('health.extra_photo','Photo'),T('health.work_title','Heading over the jobs','',60)]+form('health')),
 'software':('Software','','/software',[SHOW('software')]+basics('software','')+[H('Products'),L('software.products','Products','product',[T('name','Name','',50),T('who','For whom','',60),A('text','Text','',300),T('note','Second line','',120),T('button','Words on the link','',40),('link','link','Where the link goes','A full address, or /medmaint for the MedMaint Pro page.',300),I('photo','Picture','Leave empty to keep the small drawing.'),('keep','pic','','',10)]),
   H('How we set it up'),T('software.steps_title','Heading','',60),L('software.rows','Points','point',ROW),T('software.work_title','Heading over the jobs','',60)]+form('software')),
 'medmaint':('MedMaint Pro page','','/software/medmaint',[ON('medmaint.on','Show this page'),T('medmaint.name','Name','',40),T('medmaint.headline','Headline','',90),A('medmaint.intro','Text under the headline','',300),T('medmaint.button','Words on the button','',40),I('medmaint.hero','Picture beside the headline','Leave empty to keep the label.'),H('What it does'),T('medmaint.rows_title','Heading','',60),L('medmaint.rows','Points','point',ROW),I('medmaint.photo','Screen picture'),H('End of the page'),T('medmaint.end_title','Heading','',60),A('medmaint.end_text','Text','',400)]),
 'iot':('IoT solutions','','/iot',[SHOW('iot')]+basics('iot','Picture beside the headline')+[T('iot.button','Words on the main button','',40),L('iot.sms','Example messages','message',[T('text','Message','',120),T('time','Time','',12)],'Shown beside the headline when there is no picture.'),H('The solutions'),T('iot.rows_title','Heading','',60),L('iot.rows','Solutions','solution',ROW),
   H('Smart monitoring table'),T('iot.table_title','Heading','',60),L('iot.table','Lines','line',[T('name','Place','',60),T('checks','What the device checks','',120),T('when','You get a message when','',120)]),H('Security'),ON('iot.extra_on','Show this part'),T('iot.extra_menu','Name in the menus','',30),T('iot.extra_title','Heading','',60),A('iot.extra_text','Text','',600),I('iot.extra_photo','Photo'),T('iot.extra_button','Words on the button','',40),T('iot.extra_topic','Choice it picks in the form','Must be one of the choices below.',60),
   H('Steps'),T('iot.steps_title','Heading','',60),L('iot.steps','Steps','step',ROW),T('iot.work_title','Heading over the jobs','',60)]+form('iot')),
 'solar':('Solar energy','','/solar',[SHOW('solar')]+basics('solar','Picture under the text')+[T('solar.button','Words on the main button','',40),H('Calculator'),ON('solar.calc_on','Show the calculator'),L('solar.calc','Things to choose from','thing',[T('name','Name','',40),('num','units','Units it uses in a day','kWh, for example 1.2',8),('yes','start','Chosen at the start','',3)]),('num','solar.watts','Watts of one panel','',5),
   H('Who it is for'),T('solar.rows_title','Heading','',60),L('solar.rows','Clients','client',ROW),H('Steps'),T('solar.steps_title','Heading','',60),L('solar.steps','Steps','step',ROW),T('solar.work_title','Heading over the jobs','',60)]+form('solar')),
 'jobs':('Jobs done','Real jobs with a photo do the most to win clients. Ask the client before you name them. The first ones in the list show first.','/#work',[
   L('jobs','Jobs','job',[T('title','What you did','For example: 5 kW solar system',80),T('place','Client or place','',80),T('detail','Size and date','',80),I('photo','Photo'),('pick','site','Show under','',''),('yes','front','Also on the front page','',3)])]),
 'documents':('Documents','A page that is left empty has no link on the website. Leave an empty line between paragraphs.','/privacy',[
   ('pdf','docs.profile','Company profile','A PDF. Visitors can open it from the bottom of every page.',0),('area','docs.privacy','Privacy policy','A draft that matches what this website does. Read it before you go live.',12000),('area','docs.terms','Terms and conditions','',12000),('area','docs.warranty','Warranty and returns','',12000)]),
}
