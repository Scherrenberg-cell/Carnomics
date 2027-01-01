#!/usr/bin/env python3
"""Current offers for the cars of the user's wish list (radar/wish.json; user's request, 1 Jan 2027, v354).

The tab My Wish List > Current offers shows every advert of a car on the wish list: the adverts of the Deal Radar (radar.json) plus
the complete AutoScout24 offering read here (EU countries only, never GB). A full reading replaces the offers of a model; cars
that were sold or removed move to 'past' (without photo) and keep counting in the averages of Side by side.

  python3 radar/wish.py links            the result page of every model (add &page=2, 3, ... up to the number of pages)
  python3 radar/wish.py js               the JavaScript that turns a result page into one line per advert
  python3 radar/wish.py apply FILE       FILE: the lines of ALL pages of one or more models. First line of a page: '@@L results pages path page'.
                                         A model whose pages are not all in FILE is left as it was.
Seller names and phone numbers are not read. tracked.py counts these adverts in the tracked models.
"""
import json, os, re, sys, datetime
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); OUT = os.path.join(HERE, 'wish.json')
import tracked
PATHS = ['/lst/ferrari/456', '/lst/honda/s-2000', '/lst/honda/integra', '/lst/lotus/emira']
Q = '?atype=C&cy=D%2CA%2CB%2CE%2CF%2CI%2CL%2CNL&damaged_listing=exclude&sort=standard&page=1'
JS = r"""var p=JSON.parse(document.getElementById('__NEXT_DATA__').textContent).props.pageProps;'@@L '+p.numberOfResults+' '+p.numberOfPages+' '+location.pathname+' '+p.pageQuery.page+'\n'+p.listings.map(x=>[x.url,x.price.priceRaw,x.tracking.mileage,x.tracking.firstRegistration,x.vehicle.make+' '+x.vehicle.model,x.vehicle.modelVersionInput||'',x.vehicle.transmission||'',(x.vehicleDetails.find(d=>d.iconName=='speedometer')||{}).data||'',x.vehicle.engineDisplacementInCCM||'',x.location.countryCode,x.location.zip||'',x.location.city||'',x.seller.type,((x.images||[])[0]||'').split('/')[4]||'',x.searchResultSection].join('\u00a6')).join('\n')"""
ROW = {d['c']: d['rows'][-1] for d in tracked.TRACK}          # the Carnomics row of a tracked model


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
    if re.search(r'v6|3[.,]5', s) or (cc and cc > 2100): return None, None, 'V6'
    if '420' in s: return None, None, '420 Sport, no value yet'
    if not cc and kw and kw > 290 and not re.search(r'\bse\b', s): return None, None, 'V6'
    sp = 'special edition' if re.search(r'1 of 12|type 25', s) else None
    if re.search(r'\bse\b', s) or (kw and kw > 290): return 'emirase', g if re.search(r'\bse\b|40\d', s) else 'medium', sp
    return 'emira20', 'medium' if sp else g, sp


def apply(path):
    today = datetime.date.today().isoformat(); old = json.load(open(OUT)) if os.path.exists(OUT) else {'read': {}, 'offers': []}
    pages, lines, cur = {}, {}, None
    for l in open(path, encoding='utf-8'):
        l = l.rstrip('\n')
        if l.startswith('@@L '):
            _, n, np, p, pg = l.split(' '); cur = p; pages.setdefault(p, {'n': int(n), 'np': int(np), 'seen': set()})['seen'].add(int(pg)); continue
        if cur and '¦' in l: lines.setdefault(cur, []).append(l)
    T = json.load(open(os.path.join(HERE, 'table.json'))); by = {(t['mk'], t['md']): t for t in T if not t['ca']}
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
            k = (c, price, km, y); t = by[ROW[c][:2]]
            if k in seen: seen[k]['also'] = seen[k].get('also', 0) + 1; continue       # the same car at more branches of a dealer
            o = {'u': 'https://www.autoscout24.com' + url, 't': title, 'y': y, 'km': km, 'p': price, 'cc': ctry, 'loc': (zp + ' ' + city).strip() + ', ' + ctry,
                 'sl': 'private' if sl == 'PrivateSeller' else 'dealer', 'tr': tr or None, 'src': 'AutoScout24', 'c': c, 'cf': cf, 'note': why,
                 'kc': '|'.join([t['mk'], t['md'], t['y'], str(t['b'])]), 'img': 'https://prod.pictures.autoscout24.net/listing-images/%s/720x540.webp' % img if img else None,
                 'new': 1 if new else None, 'last': today}
            o['first'] = first.get(o['u'], today); seen[k] = o; out.append({a: b for a, b in o.items() if b is not None})
            seen[k] = out[-1]
        old['read'][p] = today
    cs = {c for p in full for c in codes(p)}
    live = {o['u'] for o in out}; same = {(o['c'], o['y'], o.get('km')) for o in out}      # offers that disappeared are kept in 'past' (v357): past_offers.py and tracked.py count them
    P = {o['u']: o for o in old.get('past', [])}
    for o in old['offers']:
        if o['c'] in cs: P[o['u']] = {k: o[k] for k in ('u', 't', 'y', 'km', 'p', 'cc', 'c', 'cf', 'kc', 'new', 'first', 'last') if k in o}
    old['past'] = [o for u, o in P.items() if u not in live and not (o.get('km') and (o['c'], o['y'], o['km']) in same)]
    old['offers'] = [o for o in old['offers'] if o['c'] not in cs] + out
    json.dump(old, open(OUT, 'w'), ensure_ascii=False, indent=0)
    import collections
    print('read in full:', full, '| not complete:', [p for p in pages if p not in full])
    print('offers per model:', dict(collections.Counter(o['c'] for o in old['offers'])), '| left out:', left)


def tracked_new(mm): return 'Emira' in mm
def codes(p): return {'456': ['f456gt', 'f456gta', 'f456mgt', 'f456mgta'], 's-2000': ['s2000ap1', 's2000ap2'], 'integra': ['integradc2'], 'emira': ['emirase', 'emira20']}[p.split('/')[-1]]


if __name__ == '__main__':
    a = sys.argv[1:]
    if a == ['links']: print('\n'.join('https://www.autoscout24.com' + p + Q for p in PATHS))
    elif a == ['js']: print(JS)
    elif len(a) == 2 and a[0] == 'apply': apply(a[1])
    else: print(__doc__)
