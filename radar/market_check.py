"""Market value for every model that is in both databases (user's rule, 31 Dec 2026: Classic-Analytics is always shown; where it differs 10% or
more from the market the Carnomics value is shown too; that value weighs the market AND Classic-Analytics).

  python3 radar/market_check.py DUMP [DUMP ...]     writes radar/market_raw.json (asking prices per model) and prints a report

DUMP lines, read in the browser from AutoScout24 result pages: price|km|year|cc|kW|fuel|model|version|country|id (separator is the broken bar).
Lines '#make_modelid_from_to_body' start a query; body 2 = convertible, 3 = coupe. No seller data is read.
An advert counts for the Carnomics model that fits it best (samecar.fits + closeness); a tie between different cars is left out.
"""
import json, os, re, sys, statistics as st
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import samecar, tracked
from ca_check import BAD
MKS = {'bmw': 'BMW', 'mg': 'MG', 'tvr': 'TVR', 'nsu': 'NSU', 'ac': 'AC', 'mercedes-benz': 'Mercedes-Benz', 'alfa-romeo': 'Alfa Romeo', 'aston-martin': 'Aston Martin',
       'rolls-royce': 'Rolls-Royce', 'austin-healey': 'Austin-Healey', 'de-tomaso': 'De Tomaso', 'citroen': 'Citroën', 'dodge': 'Dodge'}
BODYQ = {'2': 'cabrio', '3': 'coupe'}

def main(files):
    T = json.load(open(os.path.join(HERE, 'table.json'))); CA = [t for t in T if t['ca']]; by = {}
    pair = {}
    for t in T:
        by.setdefault(t['mk'], []).append(t)
        if not t['ca']:
            a = samecar.partner(t, CA)
            if a: pair[t['i']] = a
    seen = set(); R = {}; n = 0
    for f in files:
        raw = open(f).read()
        if raw.lstrip().startswith('['): raw = json.loads(raw)[0]['text']
        raw = raw.replace('\\n', '\n'); mk = bd = None
        for l in raw.split('\n'):
            l = l.strip('"')
            if l.startswith('#'):
                k = l[1:].split('_'); mk = MKS.get(k[0], k[0].replace('-', ' ').title()); bd = BODYQ.get(k[4]); continue
            p = l.split('¦')
            if len(p) < 10 or p[9] in seen or mk not in by: continue
            seen.add(p[9]); n += 1
            try: pr, km, y, cc, kw = (int(z or 0) for z in p[:5])
            except ValueError: continue
            v = samecar.norm(p[7])
            if pr < 1500 or not y or re.search(BAD, v): continue
            title = f"{mk} {p[6]} {p[7]}" + (' ' + bd if bd and not samecar.body(v) else '')
            info = {'engine': f"{cc} cc" if cc else None, 'body': bd}
            F = []
            for t in by[mk]:
                if t['ca']: continue
                if cc and t.get('disp') and abs(cc / t['disp'] - 1) > 0.06: continue
                if kw and t.get('kw') and abs(kw / t['kw'] - 1) > 0.2: continue
                w = samecar.fits(title, y, info, t)
                if w and not (w.startswith('~engine') and cc): continue
                F.append((samecar.closeness(title, info, t), t))
            if not F: continue
            m = min(c for c, _ in F); B = [t for c, t in F if c == m]
            if len(B) > 1:
                P = [t for t in B if t['i'] in pair]; val = [t['b'] * t['cf']['2'] for t in B]
                if max(val) / min(val) > 1.25: continue
                B = P or B
            for t in B:
                if t['i'] in pair: R.setdefault(t['i'], []).append((round(pr / (tracked.mf(t['mf'], km, t.get('k')) if km else 1)), pr, km, y, p[6] + ' ' + p[7]))
    print('adverts read', n, 'models with adverts', len(R), 'of', len(pair))
    return T, pair, R

if __name__ == '__main__':
    T, pair, R = main(sys.argv[1:]); ti = {t['i']: t for t in T}
    out = {}
    for i, L in R.items():
        c, a = ti[i], pair[i]; v = sorted(x[0] for x in L)
        out['|'.join([c['mk'], c['md'], c['y']])] = {'n': len(v), 'med': st.median(v), 'q1': v[len(v) // 4], 'q3': v[(3 * len(v)) // 4], 'cn': round(c['b'] * c['cf']['2']), 'ca': round(a['b'] * a['cf']['2'])}
    json.dump(out, open(os.path.join(HERE, 'market_raw.json'), 'w'), ensure_ascii=False, indent=0)
    json.dump({str(i): L for i, L in R.items()}, open('/tmp/mk_ex.json', 'w'), ensure_ascii=False)
    C = sorted(x['med'] / ((x['cn'] + x['ca']) / 2) for x in out.values() if x['n'] >= 8 and abs(x['cn'] / x['ca'] - 1) < 0.1)
    if C: print('calibration', len(C), round(C[len(C) // 4], 2), round(st.median(C), 3), round(C[3 * len(C) // 4], 2))
    for k, x in sorted(out.items()): print(k, x['n'], x['q1'], round(x['med']), x['q3'], '| CN', x['cn'], 'CA', x['ca'], '| r', round(x['med'] / ((x['cn'] + x['ca']) / 2), 2))
