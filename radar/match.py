import json,re,unicodedata,sys
t=json.load(open('table.json')); L=json.load(open(sys.argv[1])) if (len(sys.argv)>1 and sys.argv[1].endswith('.json')) else []
def norm(s): return unicodedata.normalize('NFKD',s or '').encode('ascii','ignore').decode().lower()
ALIAS={'mercedes':'mercedes-benz','vw':'volkswagen','citroen':'citroen','range rover':'land rover','dmc':'delorean'}
def toks(s):
    s=norm(s); s=re.sub(r'[^a-z0-9]+',' ',s)
    out=[]
    for x in s.split():
        out.append(x)
        parts=re.findall(r'[a-z]+|\d+',x)
        if len(parts)>1 and not re.fullmatch(r'[a-z]\d{2,3}',x): out+= [p for p in parts if len(p)>=2]
    return [x for x in out if len(x)>=2 or x in ('e','c','s','m')]
SPECIAL=set('m evo evolution evoluzione csl clubsport finale superleggera scuderia speciale black gts'.split())
SUF=set('sl slc se sel sec ce te cl clk slk sls gt gti gtd rs amg turbo csi ci c e s g ml'.split())
STOP=set('the and with lhd rhd original restored saloon sedan klasse class series serie gen 1st 2nd new only km mi'.split())
BODY={'convertible':'open','cabrio':'open','cabriolet':'open','roadster':'open','spider':'open','spyder':'open','volante':'open','coupe':'coupe','coupé':'coupe','targa':'targa','estate':'estate','touring':'estate','avant':'estate','kombi':'estate'}
bymake={}
for r in t: bymake.setdefault(norm(r['mk']),[]).append(r)
def yr(r):
    m=re.findall(r'(\d{4})',r['y']); 
    return (int(m[0]), int(m[-1]) if len(m)>1 else int(m[0])+8) if m else (0,9999)
# Types that share their name with a different model: an advert of such a type may only match the model named here
# (30 Dec 2026). (make, title pattern, first year, last year, model name in the database or None when it has no such model)
# BMW 318is: the E30 318 iS (1989-91) and the E36 318is (from 1992) are different cars.
# Mercedes CLK 55 AMG: matched the CLS 55 and CL 55 AMG; only the C209 coupe (from 2002) is in the database, not the C208.
ONLY=[('bmw',re.compile(r'318 ?i ?s\b'),1992,1999,'318is Coupé (E36)'),
      ('mercedes-benz',re.compile(r'clk ?55\b'),2002,2007,'CLK 55 AMG (209)'),
      ('mercedes-benz',re.compile(r'clk ?55\b'),0,2001,None),
      # types whose name Carnomics only has for a different, usually far more valuable, car (30 Dec 2026)
      ('mercedes-benz',re.compile(r'\b190\b.*\b(1[.,]8|2[.,]0)\b'),1982,1993,None),
      ('mercedes-benz',re.compile(r'\b190.*2[.,]5.{0,3}16'),1986,1993,'190 E 2.5 16'),
      ('morgan',re.compile(r'\bplus ?8\b'),1973,1983,'Plus 8 (overzicht 1968-2004)'),
      ('peugeot',re.compile(r'\b406\b(?!.*coup)'),1995,2004,None),
      ('bmw',re.compile(r'\b320 ?ci?\b'),1999,2007,None),
      ('bmw',re.compile(r'\bz4\b.*\b2[.,][25]'),2002,2009,None),
      ('alfa romeo',re.compile(r'\b75\b.*\b1[.,]?6'),1985,1992,None),
      ('pontiac',re.compile(r'trans[ -]?am\b(?!.*gta)'),1982,1992,None),
      ('citroen',re.compile(r'\bburton\b'),0,2100,None),
      ('ac',re.compile(r'look|replica|kit ?car'),1975,2100,None),
      # Lotus Emira: V6, Turbo SE (406 hp) and the 360-365 hp four-cylinder apart (31 Dec 2026); the 420 Sport is not in Carnomics
      ('lotus',re.compile(r'\bemira\b.*(v6|3[.,]5)'),2021,2100,'Emira V6'),
      ('lotus',re.compile(r'\bemira\b.*\b420\b'),2021,2100,None),
      ('lotus',re.compile(r'\bemira\b.*(\bse\b|\b40[056] ?(cv|ps|hp|pk))'),2024,2100,'Emira 2.0 Turbo SE'),
      ('lotus',re.compile(r'\bemira\b.*(\b2[.,]0|\bi4\b|turbo|\bamg\b|\bdct\b|4[ -]?cyl|four[ -]?cyl)'),2021,2100,'Emira 4-Cylinder'),
      # user remarks of 30 Dec 2026, handled 31 Dec 2026. A tuple names the models of both databases ('model' or 'model|years')
      ('mercedes-benz',re.compile(r'\b(300[ -]?sl|sl[ -]?300)\b'),1990,2001,('300 SL|1988-1993','R129 300SL')),
      ('mercedes-benz',re.compile(r'\b(300[ -]?sl|sl[ -]?300)\b.*(r129|24)'),1989,1989,('300 SL|1988-1993','R129 300SL')),
      ('mercedes-benz',re.compile(r'\b(300[ -]?sl|sl[ -]?300)\b'),1985,1988,('300 SL|1985-1989',)),
      ('mercedes-benz',re.compile(r'\bc ?-?240\b'),1993,2007,None),
      ('bmw',re.compile(r'\b520 ?i\b'),1982,1987,('520i (E28)','E28 520i')),
      ('fiat',re.compile(r'\b124\b.*(spider|spyder)'),1975,1982,('124 US-Spider Injection',)),
      ('maserati',re.compile(r'biturbo.*(spider|spyder|zagato)|(spider|spyder|zagato).*biturbo'),1984,1993,('Biturbo Spider','Biturbo Spyder')),
      ('alfa romeo',re.compile(r'\bspider\b.*\b2[.,]0'),1989,1993,('Spider 2.0','Spider Series 4')),
      ('alfa romeo',re.compile(r'\bspider\b.*\b1[.,]6'),1989,1993,('Spider 1.6','Spider Series 4')),
      ('citroen',re.compile(r'\b2 ?cv\b.*(4 ?x ?4|voisin)'),1972,1992,None),
      ('bentley',re.compile(r'\barnage t\b'),2002,2010,'Arnage T'),
      ('bentley',re.compile(r'\barnage\b'),1998,2010,None),
      ('honda',re.compile(r'\bs[ -]?2000\b'),1999,2003,'S2000 AP1'),
      ('honda',re.compile(r'\bs[ -]?2000\b'),2004,2010,'S2000 AP2'),
      ('ferrari',re.compile(r'mondial.*(quattrovalvole|\bqv\b)'),1982,1986,'Mondial QV'),
      # new rows from the list "No valuation yet", approved by the user on 31 Dec 2026
      ('bmw',re.compile(r'\bz3\b.*\b2[.,]2'),2000,2003,'Z3 2.2i'),
      ('ferrari',re.compile(r'^(?!.*(gt ?/?4|dino)).*\b208\b.*turbo'),1982,1990,'208 GTB/GTS Turbo'),
      ('ferrari',re.compile(r'^(?!.*(gt ?/?4|dino|turbo)).*\b208\b'),1980,1982,'208 GTB/GTS'),
      ('ferrari',re.compile(r'^(?!.*(gt ?/?4|dino)).*\b208\b'),1983,1990,'208 GTB/GTS Turbo'),
      ('fiat',re.compile(r'\buno\b.*turbo'),1990,1995,('Uno Turbo i.e. 1.4',)),
      ('jaguar',re.compile(r'double ?six.*\b6[.,]0'),1992,1994,'Daimler Double Six 6.0 (XJ81)'),
      ('lotus',re.compile(r'\belan\b.*(turbo|\bse\b)'),1989,1993,'Elan M100 SE Turbo'),
      ('mercedes-benz',re.compile(r'^(?!.*(kompressor|coupe)).*(?<![a-z])s ?-?55\b'),1999,2002,'S 55 AMG (W220)'),
      ('mercedes-benz',re.compile(r'\b(380 ?-?sl|sl ?-?380)\b'),1980,1986,'R107 380SL'),
      ('mercedes-benz',re.compile(r'\b(280 ?-?sl|sl ?-?280)\b'),1993,2002,'R129 280SL'),
      ('mercedes-benz',re.compile(r'^(?!.*(cabrio|coupe|\be ?220 ?(c|t|d|te|ce)\b|\b220 ?(te|ce)\b|kombi|t-modell|diesel|cdi)).*\b(e ?-?220|220 ?e)\b'),1993,1996,'W124 E 220'),
      ('nissan',re.compile(r'\b300 ?-?zx\b.*turbo'),1984,1989,'300ZX Turbo Z31'),
      ('toyota',re.compile(r'\b[bfh]j ?-?45\b'),1960,1986,'Land Cruiser 45 Pick-up'),
      ('toyota',re.compile(r'\b[bf]j ?-?4[0236]\b|\b40 ?-?series\b'),1960,1986,'Land Cruiser 40 Series'),
      ('porsche',re.compile(r'\bboxster\b.*\b2[.,]7'),1999,2004,'Boxster 2.7 (986)'),
      ('mercedes-benz',re.compile(r'\bslk ?-?230\b'),2001,2004,('SLK 230',)),      # facelift: same car
      ('volkswagen',re.compile(r'golf.*\b25 ?-?(jahre|jaar|years|ans|anni|th)|golf.*jubi'),2001,2003,'Golf GTI 25 Jahre (Mk4)')]
# Of these the title and the year alone settle the model: the match counts as high.
SURE={'Arnage T','S2000 AP1','S2000 AP2','Emira V6','Emira 2.0 Turbo SE','Emira 4-Cylinder'}
def is_only(r,only):
    names=only if isinstance(only,tuple) else (only,)
    return r['md'] in names or r['md']+'|'+r['y'] in names
# A 911 GT3, GT2, RS or Speedster is another car than a plain 911, in both directions (user remarks, 30 Dec 2026)
P911={'gt3','gt2','rs','speedster'}
def fits_911(r,lt):
    if norm(r['mk'])!='porsche' or not re.search(r'911|996|993|964|997|991',r['md']): return True
    a=lt&P911; b=set(toks(r['md']))&P911
    return bool(a)==bool(b) and b<=a if (a or b) else True
def only_model(mk,title,year):
    """(True, model name or None) when the advert is one of these types, else (False, None)."""
    for m,p,y0,y1,md in ONLY:
        if ALIAS.get(norm(mk),norm(mk))==m and p.search(norm(title)) and y0<=(year or 0)<=y1: return True,md
    return False,None
# Classic-Analytics writes these names with dots, so an advert that says SZ, RZ or ES30 never met them (31 Dec 2026, user remark)
MATCHNAME={('alfa romeo','S.Z. (ES 30)'):'SZ',('alfa romeo','R.Z.'):'RZ'}
def best(l,check=None,near=None):
    """check(row) -> None when the row really is this car (samecar.fits); then the best row that passes is taken."""
    mk=norm(l.get('ocd_make_name') or l.get('listing_make')); mk=ALIAS.get(mk,mk)
    cands=bymake.get(mk,[])
    lim,only=only_model(mk,(l.get('listing_model') or '')+' '+(l.get('title') or ''),l.get('year'))
    if lim:
        cands=[r for r in cands if is_only(r,only)]
        if not cands: return None,0,'model not in Carnomics'
        if check:                                    # the type is settled by the rule: only the version (years, body) is left
            yy=l.get('year') or 0; c=sorted(cands,key=lambda r:(0 if yr(r)[0]<=yy<=yr(r)[1] else 1,near(r) if near else 0))[0]
            return c,1.5,'high'
    if mk=='land rover': cands=cands+bymake.get('range rover',[])
    if not cands: return None,0,'make not in Carnomics'
    lt=set(toks(' '.join([l.get('ocd_model_name') or '',l.get('listing_model') or '',l.get('title') or ''])))-STOP-set(toks(mk))
    raw=toks(' '.join([l.get('listing_model') or '',l.get('title') or '']))
    lt|={raw[k]+raw[k+1] for k in range(len(raw)-1)}
    lt={x for x in lt if not re.fullmatch(r'(19|20)\d\d',x)}
    if mk=='mg' and re.search(r'\bb\b',norm(l.get('listing_model') or '')): lt.add('mgb')
    if mk=='jaguar' and re.search(r'\bxj ?-?s\b|\bxj ?-?sc\b',norm(l.get('title') or '')): lt|={'xj','xjs','s'}
    if mk=='alfa romeo':
        ti=norm((l.get('listing_model') or '')+' '+(l.get('title') or ''))
        if re.search(r'\bs\. ?z\b|\bes[ -]?30\b',ti): lt.add('sz')
        if re.search(r'\br\. ?z\b',ti): lt.add('rz')
    if re.search(r'\bamg[ -]*(velgen|felgen|wheels|rims|jantes|cerchi|styling|pakket|paket|package|line|look|optik)',norm(l.get('title') or '')): lt.discard('amg')   # only AMG parts
    if mk=='porsche': cands=[r for r in cands if fits_911(r,lt)]
    lnum={x for x in lt if re.fullmatch(r'\d{2,3}',x)}
    PERF={'amg','rs','m3','m5','turbo','gti','cosworth','integrale','evo','gtr'}
    y=l.get('year') or 0; out=[]
    lbody={BODY[x] for x in lt if x in BODY}
    for r in cands:
      name=MATCHNAME.get((norm(r['mk']),r['md']),r['md'])
      core_all=re.sub(r'\([^)]*\)','',name)
      variants=[v for v in core_all.split('/')] if '/' in core_all else [name]
      for vname in variants:
        mt=[x for x in toks(vname) if x not in STOP and x not in BODY]
        mbody={BODY[x] for x in toks(r['md']) if x in BODY}
        if not mt: continue
        CH=re.compile(r'^(e|w|r|c|f|x|z|g|r)\d{2,3}$|^\d{3}$')
        paren=set(toks(' '.join(re.findall(r'\(([^)]*)\)',r['md']))))
        hit=[x for x in mt if x in lt and not re.fullmatch(r'\d',x)]
        # rare special versions (e.g. 190E Evo II, CSL, Clubsport, Final Edition) are separate models: only an advert
        # that names the special version may match them (29 Dec 2026, user remark on the 190E Evo II)
        EVO={'evo','evolution','evoluzione'}
        if any(x in SPECIAL and x not in lt and not (x in EVO and lt & EVO) for x in mt): continue
        if not hit: continue
        if all((x in paren and CH.match(x)) or re.fullmatch(r'(e|w|r)\d{2,3}',x) for x in hit): continue
        pen=0
        core=vname
        mnum={x for x in toks(core) if re.fullmatch(r'\d{2,3}',x)}
        if mnum and lnum and not (mnum & lnum): pen-=1.0
        for x in (lt & PERF):
            if x not in mt: pen-=0.5
        msuf={x for x in mt if x in SUF}; lsuf={x for x in lt if x in SUF}
        if msuf and lsuf and not (msuf & lsuf): pen-=1.0
        for x in mt:
            if x not in lt and re.search(r'\d',x) and re.search(r'[a-z]',x) and not CH.match(x) and x not in paren: pen-=0.4
            if x in ('m3','m5','m6','amg','rs','gti','gtr','integrale','turbo','cosworth','evo','type') and x not in lt: pen-=0.4
        a,b=yr(r); yok= a-1<=y<=b+1
        if mbody and lbody and not (mbody & lbody): pen-=1.0
        elif mbody and not lbody: pen-=0.3
        s=len(hit)/len(mt) + (0.5 if yok else -0.6) + 0.05*len(hit) + pen
        # numeric model tokens (e.g. 911, 500, 450) weigh more
        if any(re.search(r'\d',x) for x in hit): s+=0.2
        out.append((s,r,hit,yok))
    if not out: return None,0,'model not matched'
    out.sort(key=lambda x:-x[0])
    if check and not lim:
        # inside the model years first, then on score; '~' = fits, but the advert does not tell the version (medium)
        ok=[(check(o[1]),o) for o in out[:80] if o[0]>=-0.5]
        yin=lambda r: 0 if yr(r)[0]<=y<=yr(r)[1] else 1
        for soft in (False,True):
            seen=[o for c,o in ok if (c is None if not soft else (c or '').startswith('~'))]
            if seen: break
        if not seen: return None,0,'no certain match'
        seen.sort(key=lambda o:(near(o[1]) if near else 0,yin(o[1]),-o[0])); return seen[0][1],round(seen[0][0],2),'medium' if soft else 'high'
    s,r,hit,yok=out[0]
    conf='high' if s>=1.4 and yok else 'medium' if s>=1.0 and yok else 'low'
    if lim and (isinstance(only,tuple) or only in SURE): conf='high'
    return r,round(s,2),conf
FX={'EUR':1,'GBP':1.17,'USD':0.86}
res=[]
for l in L:
    price=l.get('asking_price') or l.get('price')
    if not price: continue
    r,s,conf=best(l)
    km=l.get('mileage')
    if km is not None and (l.get('mileage_unit') or 'km')=='mi': km=round(km*1.609)
    hist=l.get('asking_price_history') or []
    drop=None
    if len(hist)>1 and hist[0]['price'] and hist[-1]['price']!=hist[0]['price']: drop=hist[0]['price']-hist[-1]['price']
    res.append({'id':l['id'],'src':l.get('source'),'type':l.get('sale_type','auction'),'url':l['url'],'title':l['title'],'year':l.get('year'),
      'km':km if km else None,'price':price,'cur':l.get('currency','EUR'),'eur':round(price*FX.get(l.get('currency','EUR'),1)),
      'cc':l.get('country_code'),'loc':l.get('location') or l.get('city'),'seller':l.get('seller_type'),'img':l.get('featured_image_url') or l.get('image_url'),
      'listed':l.get('listed_on'),'end':l.get('auction_end_at'),'bids':(l.get('stats') or {}).get('bids'),'drop':drop,
      'm':None if not r else {'mk':r['mk'],'md':r['md'],'y':r['y'],'by':r['by'],'b':r['b'],'ca':r['ca'],'cf':r['cf'],'mf':r['mf'],'tr':r['tr'],'c':r['c']},
      'conf':conf if r else None,'why':None if r else conf})
json.dump(res,open('scored.json','w'),ensure_ascii=False)
import collections
print(len(res),collections.Counter(x['conf'] for x in res))
for x in res:
    print((x['conf'] or '-').ljust(6), x['title'][:55].ljust(56),'->', (x['m']['mk']+' '+x['m']['md']+' '+x['m']['y']) if x['m'] else x['why'])
