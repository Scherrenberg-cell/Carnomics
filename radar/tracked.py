"""Tracked models: asking prices of a few exact models over time (user's request, 30 Dec 2026), to improve their values.

tracked_base.json holds the complete AutoScout24 offering on 30 Dec 2026 (EU countries of the saved searches: D A B E F I L NL).
New adverts come in through the daily alert mails (history.json) and are recognised by TRACK. analysis.py calls build()
and writes the result to market.json ("tracked"), so the daily task needs no extra step.
The usual asking price at a mileage comes from a line through log(asking price) against mileage. Adverts count for
WINDOW days after they were last seen. "n" in the base: 1.8 / special / turbo / bad-km = left out of the line.
Asking prices are not sale prices. Values in the database are never changed by this script.
"""
import json, os, re, math, datetime, statistics as st
HERE = os.path.dirname(os.path.abspath(__file__)); WINDOW = 180; MIN_FIT = 5
TUNED = r'turbo|kompressor|supercharg|compressor|umbau|widebody|wide body|swap|race ?car|rennwagen|unfall|accident|project|schade'
FOUR = r'\b2[.,]0|\bi4\b|turbo|\bamg\b|\bdct\b|4[ -]?cyl|four[ -]?cyl'      # the advert must name the four-cylinder
TRACK = [
    {'c': 'fl5', 'mk': 'Honda', 'md': 'Civic Type R FL5', 'rows': [('Honda', 'Civic Type R FL5')], 'kms': [5000, 20000, 50000],
     'mkre': r'honda', 're': r'civic.*type[ -]?r|type[ -]?r.*civic', 'not': None, 'y': (2022, 2027)},
    {'c': 'elise240', 'mk': 'Lotus', 'md': 'Elise 240 Final Edition', 'rows': [('Lotus', 'Elise 240 Final Edition')], 'kms': [5000, 10000, 20000],
     'mkre': r'lotus', 're': r'elise.*\b240\b|\b240\b.*elise', 'not': None, 'y': (2020, 2023)},
    {'c': 'mx5na', 'mk': 'Mazda', 'md': 'MX-5 NA 1.6', 'rows': [('Mazda', 'MX-5'), ('Mazda', 'MX-5 NA')], 'kms': [60000, 100000, 160000],
     'mkre': r'mazda', 're': r'mx[ -]?5|miata|eunos', 'y': (1989, 1994),
     'not': r'turbo|\b1[.,][89]|131 ?p|\bspecial|speciale|limited|british racing|\bbrg\b|black|mata hari'},
    # added 31 Dec 2026 at the user's request; full AutoScout24 offering read that day ('all': adverts of every site count)
    {'c': 's2000ap1', 'mk': 'Honda', 'md': 'S2000 AP1', 'rows': [('Honda', 'S2000 AP1')], 'kms': [50000, 100000, 150000], 'all': True, 'start': '2026-12-31',
     'mkre': r'honda', 're': r'\bs[ -]?2000\b', 'y': (1999, 2003), 'not': TUNED},
    {'c': 's2000ap2', 'mk': 'Honda', 'md': 'S2000 AP2', 'rows': [('Honda', 'S2000 AP2')], 'kms': [50000, 100000, 150000], 'all': True, 'start': '2026-12-31',
     'mkre': r'honda', 're': r'\bs[ -]?2000\b', 'y': (2004, 2010), 'not': TUNED},
    {'c': 'integradc2', 'mk': 'Honda', 'md': 'Integra Type R DC2', 'rows': [('Honda', 'Integra Type-R'), ('Honda', 'Integra Type R DC2')],
     'kms': [80000, 130000, 180000], 'all': True, 'start': '2026-12-31', 'mkre': r'honda', 're': r'integra.*type[ -]?r\b|type[ -]?r\b.*integra',
     'y': (1995, 2001), 'not': TUNED},
    # Emira: the V6 is left out; the Turbo SE (about 406 hp) is followed apart from the 360-365 hp car (First Edition, Turbo).
    # New cars without registration, and cars without a mileage, are not in the starting stock.
    {'c': 'emirase', 'mk': 'Lotus', 'md': 'Emira 2.0 Turbo SE', 'rows': [('Lotus', 'Emira 2.0 Turbo SE')], 'kms': [2000, 10000, 20000], 'all': True, 'start': '2026-12-31',
     'mkre': r'lotus', 're': r'^(?!.*(v6|3[.,]5)).*\bemira\b.*(\bse\b|\b40[056] ?(cv|ps|hp|pk))', 'y': (2024, 2028), 'not': None, 'need': FOUR},
    {'c': 'emira20', 'mk': 'Lotus', 'md': 'Emira 2.0 (360-365 hp)', 'rows': [('Lotus', 'Emira 4-Cylinder')], 'kms': [2000, 10000, 25000], 'all': True, 'start': '2026-12-31',
     'mkre': r'lotus', 're': r'^(?!.*(v6|3[.,]5)).*\bemira\b', 'y': (2022, 2028), 'not': r'\b420\b|1 of 12|type 25', 'need': FOUR},
] + [
    # added 1 Jan 2027 at the user's request; full AutoScout24 offering read that day (wish.json). Four versions with their own values: f456() tells them apart.
    {'c': c, 'mk': 'Ferrari', 'md': md, 'rows': rows, 'kms': [30000, 60000, 90000], 'all': True, 'start': '2027-01-01', 'f456': True,
     'mkre': r'ferrari', 're': r'\b456\s?(m|gta?)?\b', 'y': (1992, 2005), 'not': TUNED}
    for c, md, rows in (('f456gt', '456 GT (manual)', [('Ferrari', '456 GT', True), ('Ferrari', '456 GT', False)]),
                        ('f456gta', '456 GTA (automatic)', [('Ferrari', '456 GTA', False)]),
                        ('f456mgt', '456M GT (manual)', [('Ferrari', '456 M GT', True), ('Ferrari', '456M GT', False)]),
                        ('f456mgta', '456M GTA (automatic)', [('Ferrari', '456M GTA', False)]))
]
M456 = re.compile(r'\bm[ -]?gta?\b|456 ?m\b|\bgta? m\b|^m\b|\bm \*')


def f456(t, y, auto=False):
    """Version of a 456: M from the title or the year (the 456M came in 1998), automatic from the title or the gearbox."""
    m = y >= 1998; a = auto or bool(re.search(r'gta\b|automat', t))
    return 'f456' + ('m' if m else '') + 'gt' + ('a' if a else '')
KM = [10000, 30000, 50000, 70000, 100000, 130000, 170000]


def which(x):
    t = ((x.get('mk') or '') + ' ' + (x.get('t') or '')).lower()
    for d in TRACK:
        if re.search(d['mkre'], t) and re.search(d['re'], t) and d['y'][0] <= (x.get('y') or 0) <= d['y'][1]:
            if d.get('f456') and f456(t, x['y'], (x.get('tr') or '').lower().startswith('auto')) != d['c']: continue
            return d
    return None


def mf(a, km, K=None):
    if K:                                          # the model's own mileage factors, as in MARKET_CURVE of the app
        for (p, f), (q, g) in zip(K, K[1:]):
            if km <= q: return f + (g - f) * (km - p) / (q - p)
        return K[-1][1]
    if km <= KM[0]: return a[0]
    for i in range(1, len(KM)):
        if km <= KM[i]: return a[i-1] + (km - KM[i-1]) / (KM[i] - KM[i-1]) * (a[i] - a[i-1])
    return a[-1]


def fit(R):
    if len(R) < MIN_FIT: return None
    x = [r['km'] / 1e4 for r in R]; y = [math.log(r['p']) for r in R]; mx, my = st.mean(x), st.mean(y)
    sxx = sum((a - mx) ** 2 for a in x)
    if not sxx: return None
    b = min(0, sum((a - mx) * (c - my) for a, c in zip(x, y)) / sxx)
    return lambda km: math.exp(my + b * (km / 1e4 - mx))


def adverts(H):
    """Base plus the adverts from the mails, each car once (same build year and mileage); the newest price counts."""
    out = {}
    for r in json.load(open(os.path.join(HERE, 'tracked_base.json'))):
        out[(r['c'], r['y'], r['km'])] = dict(r, first=r['d'], last=r['d'], ok=not r.get('n'))
    for x in H:
        d = which(x)
        if not d or (x.get('src') != 'AutoScout24' and not d.get('all')) or x.get('dup') or x.get('km') is None or not x.get('p') or x.get('rg'): continue
        k = (d['c'], x['y'], x['km']); o = out.get(k)
        ok = o['ok'] if o else not (d['not'] and re.search(d['not'], (x.get('t') or '').lower())) and x['km'] < 400000 \
            and not (d.get('need') and not re.search(d['need'], (x.get('t') or '').lower()))
        out[k] = {'c': d['c'], 'p': x['p'], 'km': x['km'], 'y': x['y'], 'cc': x.get('cc') or (o or {}).get('cc'), 'ok': ok,
                  'first': min(o['first'], x['first']) if o else x['first'], 'last': max(o['last'], x['last']) if o else x['last']}
    try: W = json.load(open(os.path.join(HERE, 'wish.json'))); W = W.get('past', []) + W['offers']        # complete AutoScout24 readings for the wish list (wish.py)
    except Exception: W = []
    D = {d['c']: d for d in TRACK}
    for x in W:
        if x['c'] not in D or x.get('km') is None or x.get('new'): continue                       # new cars without registration are left out, as before
        k = (x['c'], x['y'], x['km']); o = out.get(k); d = D[x['c']]
        ok = o['ok'] if o else not (d['not'] and re.search(d['not'], x['t'].lower()))
        out[k] = {'c': x['c'], 'p': x['p'], 'km': x['km'], 'y': x['y'], 'cc': x['cc'], 'ok': ok,
                  'first': min(o['first'], x['first']) if o else x['first'], 'last': max(o['last'], x['last']) if o else x['last']}
    return list(out.values())


def build(H, T, today=None):
    today = today or datetime.date.today(); A = adverts(H); res = []
    for d in TRACK:
        L = [r for r in A if r['c'] == d['c']]
        def at(day):
            lo = (day - datetime.timedelta(days=WINDOW)).isoformat()
            return [r for r in L if r['ok'] and lo <= r['last'] and r['first'] <= day.isoformat()]
        R = at(today); f = fit(R)
        rows = [next((t for t in T if (t['mk'], t['md']) == k[:2] and (len(k) < 3 or bool(t['ca']) == k[2])), None) for k in d['rows']]
        # one point per month end since the start, plus today: usual asking price at the middle mileage
        trend, m = [], datetime.date(2026, 12, 31)
        while m < today:
            g = fit(at(m))
            if g: trend.append({'d': m.isoformat()[:7], 'n': len(at(m)), 'ask': round(g(d['kms'][1]), -2)})
            m = (m + datetime.timedelta(days=32)).replace(day=1) - datetime.timedelta(days=1)
        p = sorted(r['p'] for r in R)
        res.append({'c': d['c'], 'mk': d['mk'], 'md': d['md'], 'start': d.get('start', '2026-12-30'), 'n': len(R), 'out': len(L) - len(R),
                    'new': sum(1 for r in L if r['first'] > d.get('start', '2026-12-30')), 'med': round(st.median(p)) if p else None,
                    'min': p[0] if p else None, 'max': p[-1] if p else None, 'trend': trend,
                    'at': [{'km': k, 'ask': round(f(k), -2) if f else None,
                            'v': [{'ca': bool(t['ca']), 'v2': round(t['b'] * t['cf']['2'] * mf(t['mf'], k, t.get('k')), -2),
                                   'v3': round(t['b'] * mf(t['mf'], k, t.get('k')), -2)} for t in rows if t]} for k in d['kms']]})
    return res
