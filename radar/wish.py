#!/usr/bin/env python3
"""Current offers for the cars of the user's wish list (radar/wish.json; user's request, 1 Jan 2027, v354).

The tab My Wish List > Current offers shows every advert of a car on the wish list: the adverts of the Deal Radar (radar.json) plus
the complete AutoScout24 offering read here (EU countries only, never GB). A full reading replaces the offers of a model; cars
that were sold or removed move to 'past' (without photo) and keep counting in the averages of Side by side.

  python3 radar/wish.py links [all]      the result page of the models to read today (all: every model) (add &page=2, 3, ... up to the number of pages)
  python3 radar/wish.py js               the JavaScript that turns a result page into one line per advert
  python3 radar/wish.py apply FILE       FILE: the lines of ALL pages of one or more models. First line of a page: '@@L results pages path page'.
                                         A model whose pages are not all in FILE is left as it was.
Seller names and phone numbers are not read. tracked.py counts these adverts in the tracked models.
"""
import json, os, re, sys, datetime
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); OUT = os.path.join(HERE, 'wish.json')
import tracked
PATHS = ['/lst/ferrari/456', '/lst/honda/s-2000', '/lst/honda/integra', '/lst/lotus/emira']       # read every day
# added 1 Jan 2027 (user's request, v358): about 37 pages together, so 'links' gives the two that were read longest ago; the daily alert mails bring new cars in between
MORE = ['/lst/honda/crx', '/lst/bmw/z1', '/lst/bmw/z8', '/lst/bmw/z3-m', '/lst/bmw/840', '/lst/bmw/850', '/lst/porsche/928', '/lst/toyota/supra']
OLD = {'/lst/bmw/840', '/lst/bmw/850', '/lst/toyota/supra'}                                     # also names of new cars: first registration up to 2003
Q = '?atype=C&cy=D%2CA%2CB%2CE%2CF%2CI%2CL%2CNL&damaged_listing=exclude&sort=standard&page=1'
JS = r"""var p=JSON.parse(document.getElementById('__NEXT_DATA__').textContent).props.pageProps;'@@L '+p.numberOfResults+' '+p.numberOfPages+' '+location.pathname+' '+p.pageQuery.page+'\n'+p.listings.map(x=>[x.url,x.price.priceRaw,x.tracking.mileage,x.tracking.firstRegistration,x.vehicle.make+' '+x.vehicle.model,x.vehicle.modelVersionInput||'',x.vehicle.transmission||'',(x.vehicleDetails.find(d=>d.iconName=='speedometer')||{}).data||'',x.vehicle.engineDisplacementInCCM||'',x.location.countryCode,x.location.zip||'',x.location.city||'',x.seller.type,((x.images||[])[0]||'').split('/')[4]||'',x.searchResultSection].join('\u00a6')).join('\n')"""
ROW = {d['c']: d['rows'][-1][:2] + (False,) for d in tracked.TRACK}          # the Carnomics row of a tracked model
ROW.update({'crxvti': ('Honda', 'CR-X 1.6 VTi (VTEC)', False), 'delsolvti': ('Honda', 'CRX VTi del Sol', True), 'z1': ('BMW', 'Z1', False), 'z8': ('BMW', 'Z8', False),
            'z3m': ('BMW', 'Z3 M', False), 'z3mc': ('BMW', 'Z3 M Coupe', False), 'bmw840': ('BMW', '8 Series 840Ci', False), 'bmw850i': ('BMW', '8 Series 850i', False),
            'bmw850ci': ('BMW', '850 Ci', True), 'bmw850csi': ('BMW', '8 Series 850CSi', False), 'p928': ('Porsche', '928', True), 'p928s': ('Porsche', '928 S', True),
            'p928s4': ('Porsche', '928 S4', False), 'p928gt': ('Porsche', '928 GT', True), 'p928gts': ('Porsche', '928 GTS', False),
            'supratt': ('Toyota', 'Supra Turbo', False), 'suprana': ('Toyota', 'Supra Mk4 NA', False)})      # True: only Classic-Analytics has this version
ODD = re.compile(r'tuning|umbau|umgebaut|strosek|dp ?28|dp motorsport|manhart|schnitzer|mosselman|hamann|rieger|optik|alpina rle|originaler alpina|weissach|widebody|race|stroker|single[ -]?turbo|na\+t|elaborata|brun racing|fast and furious|garret', re.I)


def classify(path, t, y, new, kw, cc, auto):
    """(track code, match high/medium, note) or (None, None, reason it is left out)."""
    s = t.lower(); g = 'high'; note = None
    if path.endswith('/456'):
        c = tracked.f456(s, y, auto)
        if y == 1998 and not tracked.M456.search(s): g, note = 'medium', 'sold as 456, registered 1998: 456M assumed'
        elif tracked.M456.search(s) and y < 1998: g, note = 'medium', 'advert says 456M, but the year is before the 456M'
        return c, g, note
    if path.endswith('/s-2000'):
        if cc and cc < 1900: return None, None, 'not an S2000'
        return ('s2000ap1' if y <= 2003 else 's2000ap2'), g, None
    if path.endswith('/integra'):
        if y > 2001: return None, None, 'DC5, a later Integra'
        if 'db8' in s: return None, None, 'DB8, the four-door car'
        if re.search(r'k2[04]', s): return None, None, 'engine swap'
        if re.search(r'type[ -]?r\b', s): return 'integradc2', g, None
        if kw and kw >= 139: return 'integradc2', 'medium', 'advert does not say Type R; power fits (%d kW)' % kw
        return None, None, 'no Type R'
    if re.search(r'online auction|projectwagen|wasserschaden|\bsuche\b', s): return None, None, 'auction, project, damaged or wanted'
    odd = 'special or modified version' if ODD.search(s) else None; g = 'medium' if odd else 'high'
    if path.endswith('/crx'):
        if cc and cc > 1700: return None, None, 'engine swap'
        if not kw or not 107 <= kw <= 120 or 'esi' in s: return None, None, 'not a VTEC of 150 hp or more'
        if kw >= 115 or 'sol' in s: return 'delsolvti', g, odd
        return 'crxvti', 'high' if g == 'high' and (kw <= 110 and (cc != 1590 or 'vt' in s)) else 'medium', odd or (None if kw <= 110 and (cc != 1590 or 'vt' in s) else 'advert does not say VTEC; power fits (%d kW)' % kw)
    if path.endswith('/z1'): return ('z1', g, odd) if y <= 1995 else (None, None, 'race car')
    if path.endswith('/z8'): return (None, None, 'Alpina Roadster, has its own value') if auto else ('z8', g, odd)
    if path.endswith('/z3-m'):
        eu = kw and kw >= 230 and (not cc or cc > 2900); us = kw and 165 <= kw <= 182 and cc and cc >= 3100
        if y > 2003 or not (eu or us or (not kw and cc and cc >= 3100)) or re.search(r'1[.,]9|3\d\d ?d|touring', s): return None, None, 'not a Z3 M'
        cp = bool(re.search(r'coup', s)); body = cp or y <= 1997 or re.search(r'road|rosd|hard ?top|verdeck', s)
        note = odd or ('American version, 240 hp' if us or 'america' in s else None) or (None if body else 'advert does not say coupe: roadster assumed')
        return 'z3mc' if cp else 'z3m', 'medium' if note else 'high', note
    if path.endswith(('/840', '/850')):
        if y > 2006 or (cc and 4300 < cc < 4400 and kw and kw > 380): return None, None, 'the new 8 Series'
        if re.search(r'\bcsi\b|850 ?csi', s) and not re.search(r'csi[- ](optik|umbau)', s) and (kw or 0) >= 270: return 'bmw850csi', g, odd
        if path.endswith('/840'): return 'bmw840', g, odd
        if re.search(r'860i', s): return 'bmw850i', 'medium', 'special or modified version'
        if (cc and 5300 <= cc <= 5450) or (kw and 236 <= kw <= 245): return 'bmw850ci', g, odd
        if kw and kw > 230: return 'bmw850i', 'medium', 'power in the advert does not fit'
        return 'bmw850i', 'medium' if odd or y >= 1995 else 'high', odd or ('late car, could be the 850Ci 5.4' if y >= 1995 else None)
    if path.endswith('/928'):
        if re.search(r'\bgts\b', s) or (kw and 255 <= kw <= 262): return 'p928gts', g, odd
        gt = re.search(r'\bgt\b', s) and not re.search(r'gt pack', s); s4 = re.search(r's ?-?4\b', s)
        if gt and 1988 < y <= 1992 and not auto and (not kw or kw >= 238): return 'p928gt', 'medium' if odd or s4 else 'high', odd or ('advert says S4 GT' if s4 else None)
        if gt and y >= 1988 and not auto: return 'p928gt', 'medium', odd or 'advert says GT, power does not fit'
        if s4 and y >= 1986 or (y >= 1987 and kw and kw >= 234): return 'p928s4', 'medium' if odd or gt else 'high', odd or ('advert says GT, but it is an automatic' if gt else None)
        if re.search(r'5[.,]0|s ?3\b', s) or (cc and cc >= 4890): return 'p928s', 'medium', odd or 'S3 with the 5.0 engine'
        if kw and 183 > kw > 160 and not re.search(r'4[.,]7', s):
            return 'p928', 'medium' if odd or re.search(r'\bs\b', s) else 'high', odd or ('advert says S, power is that of the 4.5' if re.search(r'\bs\b', s) else None)
        if re.search(r'\bs2?\b|928 ?s\b|4[.,]7', s) or (kw and kw >= 215): return 'p928s', g, odd
        return 'p928', g if y <= 1982 else 'medium', odd
    if path.endswith('/supra'):
        # from 1994 on it is the Mk4, also when the advert gives the engine of the Mk3 (2,954 cc, 235 hp): seen on the photos of all three such cars
        if not 1994 <= y <= 1998: return None, None, 'not built 1994-1998'
        if re.search(r'a90|\bgr\b', s): return None, None, 'other Supra generation'
        if re.search(r'turbo|gte|na\+t|twin|fast', s) or (kw and kw >= 200):
            note = odd or ('Japanese version, 280 hp' if kw and 200 <= kw <= 210 else 'more power than standard' if kw and kw > 250 else None); return 'supratt', 'medium' if note else 'high', note
        return 'suprana', g, odd
    if re.search(r'v6|3[.,]5', s) or (cc and cc > 2100): return None, None, 'V6'
    if '420' in s: return None, None, '420 Sport, no value yet'
    if not cc and kw and kw > 290 and not re.search(r'\bse\b', s): return None, None, 'V6'
    sp = 'special edition' if re.search(r'1 of 12|type 25', s) else None
    if re.search(r'\bse\b', s) or (kw and kw > 290): return 'emirase', g if re.search(r'\bse\b|40\d', s) else 'medium', sp
    return 'emira20', 'medium' if sp else g, sp


def removed():
    """Adverts the user removed from the Deal Radar (remarks.json, x): AutoScout24 id, and year, mileage and price of the same car."""
    load = lambda f: json.load(open(os.path.join(HERE, f)))
    try: R, H = load('remarks.json'), load('history.json')['listings']
    except Exception: return set()
    out = set()
    for x in H:
        if not (R.get(x['u']) or {}).get('x'): continue
        m = re.search(r'listing-images/([0-9a-f-]{36})', x.get('img') or '')
        if m: out.add(m.group(1))
        if x.get('km'): out.add((x['y'], x['km'], x['p']))
    return out


def clean(W):
    no = removed(); ok = lambda o: not (o['u'][-36:] in no or (o['y'], o.get('km'), o['p']) in no)
    for k in ('offers', 'past'): W[k] = [o for o in W.get(k, []) if ok(o)]
    return W


def apply(path):
    today = datetime.date.today().isoformat(); old = json.load(open(OUT)) if os.path.exists(OUT) else {'read': {}, 'offers': []}
    pages, lines, cur = {}, {}, None
    for l in open(path, encoding='utf-8'):
        l = l.rstrip('\n')
        if l.startswith('@@L '):
            _, n, np, p, pg = l.split(' '); cur = p; pages.setdefault(p, {'n': int(n), 'np': int(np), 'seen': set()})['seen'].add(int(pg)); continue
        if cur and '¦' in l: lines.setdefault(cur, []).append(l)
    T = json.load(open(os.path.join(HERE, 'table.json'))); by = {(t['mk'], t['md'], bool(t['ca'])): t for t in T}
    first = {o['u']: o['first'] for o in old['offers']}; out, left = [], {}
    full = [p for p, v in pages.items() if len(v['seen']) >= v['np']]
    for p in full:
        seen = {}
        for l in lines.get(p, []):
            f = l.split('¦')
            if len(f) < 15 or f[9] == 'GB': continue
            url, price, km, reg, mm, ver, tr, kw, cc, ctry, zp, city, sl, img, _ = f[:15]
            price = int(price or 0); new = not re.search(r'\d{4}', reg); y = int(reg[-4:]) if not new else datetime.date.today().year
            if new and not tracked_new(mm): left['year unknown'] = left.get('year unknown', 0) + 1; continue
            if new: y = min(y, 2026)
            km = int(km) if km.isdigit() else (0 if new and reg == 'new' else None)
            kwn = int(re.match(r'\d+', kw).group()) if re.match(r'\d+', kw) else None; ccn = int(re.sub(r'\D', '', cc) or 0) or None
            c, cf, why = classify(p, ver, y, new, kwn, ccn, tr.lower() in ('automatic', 'semi-automatic'))
            if not c: left[why] = left.get(why, 0) + 1; continue
            if price < 5000 or price > 400000: left['no real price'] = left.get('no real price', 0) + 1; continue
            if km is not None and km < 1000 and y < 2020: km, why = None, ((why + '; ') if why else '') + 'mileage in the advert is not credible'
            mk, md = mm.split(' ', 1); v = ' '.join(ver.split()); v = re.sub(r'^' + mk + r'\b\s*', '', v, flags=re.I)
            md = {'S 2000': 'S2000'}.get(md, md); v = re.sub(r'^(' + re.escape(md) + (r'|S[ -]?2000' if md == 'S2000' else '') + r')\b\s*', '', v, flags=re.I)
            title = (mk + ' ' + md + ' ' + v).strip()
            k = (c, price, km, y); t = by[ROW[c]]
            if k in seen: seen[k]['also'] = seen[k].get('also', 0) + 1; continue       # the same car at more branches of a dealer
            o = {'u': 'https://www.autoscout24.com' + url, 't': title, 'y': y, 'km': km, 'p': price, 'cc': ctry, 'loc': (zp + ' ' + city).strip() + ', ' + ctry,
                 'sl': 'private' if sl == 'PrivateSeller' else 'dealer', 'tr': tr or None, 'src': 'AutoScout24', 'q': p, 'c': c, 'cf': cf, 'note': why,
                 'kc': '|'.join([t['mk'], t['md'], t['y'], str(t['b'])]), 'img': 'https://prod.pictures.autoscout24.net/listing-images/%s/720x540.webp' % img if img else None,
                 'new': 1 if new else None, 'last': today}
            o['first'] = first.get(o['u'], today); seen[k] = o; out.append({a: b for a, b in o.items() if b is not None})
            seen[k] = out[-1]
        old['read'][p] = today
    gone = lambda o: o['q'] in full if o.get('q') else any(o['c'] in codes(p) for p in full)       # q: the result list it came from
    live = {o['u'] for o in out}; same = {(o['c'], o['y'], o.get('km')) for o in out}      # offers that disappeared are kept in 'past' (v357): past_offers.py and tracked.py count them
    P = {o['u']: o for o in old.get('past', [])}
    for o in old['offers']:
        if gone(o): P[o['u']] = {k: o[k] for k in ('u', 't', 'y', 'km', 'p', 'cc', 'c', 'cf', 'kc', 'new', 'first', 'last') if k in o}
    old['past'] = [o for u, o in P.items() if u not in live and not (o.get('km') and (o['c'], o['y'], o['km']) in same)]
    old['offers'] = [o for o in old['offers'] if not gone(o)] + out
    old = clean(old)
    json.dump(old, open(OUT, 'w'), ensure_ascii=False, indent=0)
    import collections
    print('read in full:', full, '| not complete:', [p for p in pages if p not in full])
    print('offers per model:', dict(collections.Counter(o['c'] for o in old['offers'])), '| left out:', left)


def tracked_new(mm): return 'Emira' in mm
def codes(p): return {**{m: [] for m in ('crx', 'z1', 'z8', 'z3-m', '840', '850', '928', 'supra')}, '456': ['f456gt', 'f456gta', 'f456mgt', 'f456mgta'], 's-2000': ['s2000ap1', 's2000ap2'], 'integra': ['integradc2'], 'emira': ['emirase', 'emira20']}[p.split('/')[-1]]


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['links']:
        rd = (json.load(open(OUT)) if os.path.exists(OUT) else {}).get('read', {})
        L = PATHS + (MORE if a[1:] == ['all'] else sorted(MORE, key=lambda p: rd.get(p, ''))[:2])
        print('\n'.join('https://www.autoscout24.com' + p + (Q.replace('&page', '&fregto=2003&page') if p in OLD else Q) for p in L))
    elif a == ['js']: print(JS)
    elif len(a) == 2 and a[0] == 'apply': apply(a[1])
    else: print(__doc__)
