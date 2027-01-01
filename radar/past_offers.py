"""Earlier adverts per car for Side by side in My Wish List (user's request, 1 Jan 2027, v357).

build() gives {'p': {Carnomics row: Classic-Analytics row of the same car}, 'a': {row: [[price, km or null, year, last seen], ...]}}, rows as
'make|model|years'. Only adverts that are NOT in today's offers (radar.json, offers of wish.json) are listed; the app adds today's offers itself, so
every car counts once. Same rules as analysis.py: no auctions, no double adverts, no uncertain match, no project or modified car, EU only.
Called by analysis.py, which writes the result to market.json ('hist').
"""
import json, os, re
import samecar, tracked
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
# same car, although power or model years in the two databases differ (checked by hand, 1 Jan 2027)
SAME = {'BMW|Z3 M Coupe|1998-2002': 'BMW|Z3 M Coupé|1997-2000', 'BMW|8 Series 840Ci|1992-1999': 'BMW|840 Ci|1993-1996', 'Toyota|Supra Turbo|1993-2002': 'Toyota|Supra Coupé|1993-2002'}
name = lambda k: '|'.join(str(k).split('|')[:3])


def load(p, d):
    try: return json.load(open(p))
    except Exception: return d


def build(H, T, skip):
    """H: history listings without double adverts; skip(x): True when an advert is no market price."""
    CA = [t for t in T if t['ca']]; nm = lambda t: '|'.join([t['mk'], t['md'], t['y']]); pair, own = {}, {}
    for c in T:
        a = None if c['ca'] else samecar.partner(c, CA)
        if a: pair[nm(c)] = nm(a)
    for d in tracked.TRACK:                                   # tracked models: their rows are known, also where the names differ too much for samecar
        R = [t for k in d['rows'] for t in T if (t['mk'], t['md']) == k[:2]]
        cn = next((nm(t) for t in R if not t['ca']), None); ca = next((nm(t) for t in R if t['ca']), None)
        if cn: own[d['c']] = cn
        if cn and ca: pair[cn] = ca
    for c, a in SAME.items(): pair.setdefault(c, a)
    back = {}                                                 # adverts are kept under the Carnomics row when there is one
    for c, a in pair.items(): back.setdefault(a, c)
    home = lambda k: back.get(k, k)
    W = load(os.path.join(HERE, 'wish.json'), {}); R = load(os.path.join(ROOT, 'radar.json'), {}).get('listings', [])
    now, urls = set(), set()
    for x in R:
        urls.add(x['u'])
        for k in (x.get('k'), x.get('kcs')):
            if k and x.get('km') is not None: now.add((home(name(k)), x['y'], x['km']))
    for x in W.get('offers', []):
        urls.add(x['u'])
        if x.get('km') is not None: now.add((home(name(x['kc'])), x['y'], x['km']))
    seen = {}
    def add(k, p, km, y, last, u=None):
        if not p or (u and u in urls) or (km is not None and (k, y, km) in now): return
        i = (k, y, km) if km is not None and km >= 500 else (k, y, km, p, u)      # new cars share a mileage
        if i not in seen or seen[i][3] <= last: seen[i] = [p, km, y, last]
    for b in load(os.path.join(HERE, 'tracked_base.json'), []):
        if not b.get('n') and b['c'] in own and b.get('cc') != 'GB': add(own[b['c']], b['p'], b.get('km'), b['y'], b['d'])
    for x in W.get('past', []): add(home(name(x['kc'])), x['p'], x.get('km'), x['y'], x['last'], x['u'])
    for x in H:
        if x.get('cc') == 'GB' or x.get('rg') or skip(x): continue
        d = tracked.which(x)
        if d and d.get('not') and re.search(d['not'], (x.get('t') or '').lower()): continue
        if d and d.get('need') and not re.search(d['need'], (x.get('t') or '').lower()): d = None
        k = own.get(d['c']) if d else None
        if not k and x.get('cf') != 'low' and x.get('k'): k = home(name(x.get('kcs') or x['k']))
        if k: add(k, x['p'], x.get('km'), x.get('y'), x.get('last') or x.get('seen') or '', x['u'])
    out = {}
    for i, v in seen.items(): out.setdefault(i[0], []).append(v)
    return {'p': dict(sorted(pair.items())), 'a': {k: sorted(v, key=lambda r: (r[3], r[0])) for k, v in sorted(out.items())}}
