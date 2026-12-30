import json,re,glob,html as H
from bs4 import BeautifulSoup, NavigableString, Tag
SIMILAR=re.compile(r'vergelijkbare|ähnliche|similar|Das könnte dich auch',re.I)
def events(h):
    soup=BeautifulSoup(h,'html.parser')
    for s in soup(['style','script','head']): s.decompose()
    ev=[]
    for el in soup.descendants:
        if isinstance(el,Tag) and el.name=='img':
            src=el.get('src','')
            a=el.find_parent('a'); href=a.get('href') if a else None
            ev.append(('img',src,href,int(el.get('width') or 0) if str(el.get('width','')).isdigit() else 0))
        elif isinstance(el,NavigableString) and el.parent.name not in ('style','script'):
            t=' '.join(str(el).replace('\ufeff','').replace('\u00a0',' ').split())
            if t: ev.append(('txt',t,el.find_parent('a').get('href') if el.find_parent('a') else None))
    return ev
def is_listing_img(src):
    return ('listing-images' in src) or ('img.classistatic.de' in src) or ('mobile.de' in src and re.search(r'\.(jpe?g|webp)',src,re.I) and 'logo' not in src.lower()) or ('i.ebayimg' in src)
PRICE=re.compile(r'(?:€\s*([\d\.]+)|([\d\.]+)\s*€)')
REG=re.compile(r'\b(0?[1-9]|1[0-2])/((?:19|20)\d\d)\b')
KM=re.compile(r'([\d\.]+)\s*km\b')
KW=re.compile(r'(\d+)\s*kW')
PS=re.compile(r'(\d+)\s*PS')
FUEL=re.compile(r'\b(Benzin|Benzine|Diesel|Petrol|Essence|Gasoline|LPG|Elektro|Electric|Hybrid|Autogas)\b',re.I)
GEAR=re.compile(r'\b(Automatik|Schaltgetriebe|Automaat|Handgeschakeld|Automatic|Manual|Manuell|Automatique|Manuelle)\b',re.I)
CONS=re.compile(r'(\d+[,\.]\d+)\s*l/100\s*km')
CO2=re.compile(r'(\d{2,3})\s*g\s*CO.?\s*/km|(\d{2,3})\s*\(g/km\)|(\d{2,3})\s*g/km')
FUELMAP={'benzin':'Petrol','benzine':'Petrol','petrol':'Petrol','essence':'Petrol','gasoline':'Petrol','diesel':'Diesel','lpg':'LPG','autogas':'LPG','elektro':'Electric','electric':'Electric','hybrid':'Hybrid'}
def extras(joined):
    e={}
    m=FUEL.search(joined); 
    if m: e['fu']=FUELMAP.get(m.group(1).lower(),m.group(1))
    m=GEAR.search(joined)
    if m: e['tr']='Automatic' if m.group(1).lower().startswith('auto') else 'Manual'
    m=CONS.search(joined)
    if m: e['cons']=float(m.group(1).replace(',','.'))
    m=CO2.search(joined)
    if m: e['co2']=int(next(g for g in m.groups() if g))
    return e
def parse_classicdriver(m):
    ev=events(m.get('htmlBody') or ''); res=[]; cur=None
    for e in ev:
        if e[0]=='img' and 'cars_images' in e[1]:
            if cur: res.append(cur)
            cur={'img':e[1],'href':e[2],'txt':[]}
        elif e[0]=='txt' and cur is not None:
            if e[1].startswith(('and ','View all')): res.append(cur); cur=None; continue
            cur['txt'].append(e[1])
    if cur: res.append(cur)
    out=[]
    for c in res:
        T=c['txt']
        yc=next((re.match(r'^((?:19|20)\d\d)\s*·\s*([A-Z]{2})$',t) for t in T if re.match(r'^((?:19|20)\d\d)\s*·\s*([A-Z]{2})$',t)),None)
        pr=next((t for t in T if re.match(r'^(EUR|€)\s*[\d ]',t)),None)
        if not yc or not pr: continue
        nums=[int(x.replace(' ','').replace('\u202f','')) for x in re.findall(r'\d[\d \u202f]*\d',pr)]
        if not nums: continue
        price=nums[0] if len(nums)==1 else round(sum(nums[:2])/2)
        title=re.sub(r'^(19|20)\d\d\s+','',T[0]).replace(' - ',' ').strip()
        out.append({'site':'classicdriver','msg':m['id'],'date':m['date'],'title':title,'price':price,'reg_m':None,
                    'year':int(yc.group(1)),'km':(int(re.search(r'([\d\.]+)\s*kms?\b',T[0]).group(1).replace('.','')) if re.search(r'([\d\.]+)\s*kms?\b',T[0]) else None),'kw':None,'img':c['img'],'url':(c['href'] or '').split('?')[0],
                    'similar':False,'loc':yc.group(2),'seller':None,'pricedrop':False,'range':len(nums)>1,'extra':extras(' | '.join(T))})
    return out

def parse_classictrader(m):
    """Classic Trader saved-search mails: each car appears twice (640 and 960 px image); the 960 block has the full title and '(year)'."""
    ev=events(m.get('htmlBody') or ''); segs=[]; cur=None
    for e in ev:
        if e[0]=='img' and 'vehicle_ad_standard_image' in e[1]:
            cur={'img':e[1],'href':e[2],'txt':[]}; segs.append(cur)
        elif e[0]=='txt' and cur is not None:
            if e[1].startswith(('Verander en beheer','Zoekopdrachten beheren','Change and manage','Suchaufträge')): cur=None; continue
            cur['txt'].append(e[1])
    best={}
    for sg in segs:
        iid=re.search(r'vehicle_ad_standard_image_([0-9a-f]+)',sg['img']).group(1)
        T=sg['txt']; yi=next((i for i,t in enumerate(T) if re.fullmatch(r'\(((?:19|20)\d\d)\)',t)),None)
        if yi is None and iid in best: continue
        if iid not in best or yi is not None:
            small=best.get(iid,{}).get('small') or (sg['img'] if '/640_480/' in sg['img'] else None)
            best[iid]=dict(sg,yi=yi,small=small or sg['img'])
    out=[]
    for iid,sg in best.items():
        T=sg['txt']; yi=sg['yi']
        if yi is None: continue
        title=' '.join(T[:yi]).strip(); year=int(T[yi][1:5])
        try: pi=T.index('EUR'); price=int(T[pi+1].replace('.','').replace(',','').replace(' ',''))
        except Exception: continue
        rest=T[yi+1:pi]; joined=' | '.join(T)
        km=next((int(x.group(1).replace('.','')) for x in (re.fullmatch(r'([\d\.]+)\s*km',t) for t in rest) if x),None)
        kw=next((int(x.group(1)) for x in (re.fullmatch(r'(\d+)/\d+\s*kW/(?:PK|PS|HP|CV|ch)',t) for t in rest) if x),None)
        sl=' '.join(T[pi+2:pi+3]).lower()
        seller='dealer' if re.search(r'handel|dealer|händler|professionnel',sl) else 'private' if re.search(r'particul|privat|private',sl) else None
        out.append({'site':'classictrader','msg':m['id'],'date':m['date'],'title':title,'price':price,'reg_m':None,'year':year,
                    'km':km,'kw':kw,'img':sg['small'],'url':sg['href'],'similar':False,'loc':None,'seller':seller,
                    'pricedrop':False,'range':False,'extra':extras(joined)})
    return out

def parse(path):
    m=json.load(open(path)); h=m.get('htmlBody') or ''
    if 'items' in m: return m['items']   # written by dealer.py (dealer stock) or classifieds.py (Marktplaats, 2dehands)
    if 'classicdriver' in m.get('sender',''): return parse_classicdriver(m)
    if 'classic-trader' in m.get('sender',''): return parse_classictrader(m)
    site='autoscout24' if 'autoscout24' in m['sender'] else 'mobile.de' if 'mobile.de' in m['sender'] else m['sender']
    ev=events(h); out=[]; similar=False; cur=None
    if any(e[0]=='txt' and e[1]=='AD - START' for e in ev):
        segs=[];seg=None
        for e in ev:
            if e[0]=='txt' and e[1]=='AD - START':
                if seg: segs.append(seg)
                seg=[]; continue
            if seg is not None:
                if e[0]=='txt' and e[1].startswith('Benachrichtigungseinstellung'): segs.append(seg); seg=None; continue
                seg.append(e)
        if seg: segs.append(seg)
        for sg in segs:
            imgs=[e for e in sg if e[0]=='img' and is_listing_img(e[1])]
            txt=[e[1] for e in sg if e[0]=='txt' and not e[1].startswith(('Loop through','Fetch listing','AD - '))]
            href=next((e[2] for e in sg if e[2]),None)
            out.append({'img':imgs[0][1] if imgs else None,'href':href,'txt':txt,'similar':False})
        ev=[]
    for e in ev:
        if e[0]=='txt' and SIMILAR.search(e[1]): similar=True
        if e[0]=='img' and is_listing_img(e[1]):
            if cur: out.append(cur)
            cur={'img':e[1],'href':e[2],'txt':[],'similar':similar}
        elif e[0]=='txt' and cur is not None:
            cur['txt'].append(e[1]);
            if not cur['href'] and e[2] and 'Details' not in e[1]: cur['href']=e[2]
            if e[2] and cur.get('href') is None: cur['href']=e[2]
    if cur: out.append(cur)
    res=[]
    for c in out:
        T=[t.replace('\u00ad','') for t in c['txt']]; joined=' | '.join(T)
        p=PRICE.search(joined); r=REG.search(joined); k=KM.search(joined); w=KW.search(joined)
        if not p or not r: continue
        price=int((p.group(1) or p.group(2)).replace('.',''))
        # title: texts before the price token
        tt=[]
        for t in T:
            if PRICE.search(t): break
            tt.append(t)
        title=' '.join(x for x in tt if x.lower() not in ('details','details anzeigen'))
        res.append({'site':site,'msg':m['id'],'date':m['date'],'title':title.strip(),'price':price,
                    'reg_m':int(r.group(1)),'year':int(r.group(2)),'km':int(k.group(1).replace('.','')) if k else None,
                    'kw':int(w.group(1)) if w else (round(int(PS.search(joined).group(1))*0.7355) if PS.search(joined) else None),'img':c['img'],'url':c['href'],'similar':c['similar'],
                    'loc':next((t for t in T if re.match(r'^[A-Z]{2}[ -]\d{4,5}\b',t)),None),
                    'seller':('private' if any(re.search(r'^(Particulier|Privé|Privat|Private)',t,re.I) for t in T) else 'dealer' if any(re.search(r'^(Dealer|Händler|Handelaar|Professionnel|Gewerblich)',t,re.I) for t in T) else None),
                    'extra':extras(joined),
                    'pricedrop':'voordeliger' in m.get('subject','').lower() or 'günstiger' in m.get('subject','').lower()})
    if site=='mobile.de':
        cc=mobile_country(h)
        if cc:
            for l in res:
                if not l['loc'] and not l['similar']: l['loc']=cc
    return res

# mobile.de mails give no location. Since 27 Dec 2026 there is one saved search per country, each with its own
# minimum price; the mail starts its search description with that price ("zu deiner Suche: ab 5.100 € ...").
MOBILE_MIN_PRICE_CC={5000:'DE',5100:'NL',5200:'BE',5300:'FR',5400:'AT',5500:'LU'}
def mobile_country(h):
    t=' '.join(BeautifulSoup(h,'html.parser').get_text(' ').split())
    mm=re.search(r'zu deiner Suche:\s*(?:von|ab)\s*([\d\.]+)\s*€',t)
    return MOBILE_MIN_PRICE_CC.get(int(mm.group(1).replace('.',''))) if mm else None
if __name__=='__main__':
    allr=[]
    for f in sorted(glob.glob('mails/*.txt')):
        r=parse(f); allr+=r
        print(f[-20:], len(r))
    for x in allr: print(x['site'][:6], 'SIM' if x['similar'] else '   ', x['year'], x['km'], x['price'], x['title'][:50], '|', (x['img'] or '-')[:60], (x['url'] or '-')[:50])
    json.dump(allr,open('mail_listings_raw.json','w'),ensure_ascii=False,indent=0)
