"""Market analysis for the Carnomics Deal Radar.

Reads radar/history.json (every listing ever seen) and radar/table.json (Carnomics models) and
writes market.json in the repository root:
  models      per matched Carnomics model: number of adverts, asking-price median and spread,
              median mileage, and asking price relative to the Carnomics value at condition 3
  sources     per source: number of adverts and median asking/value ratio
  candidates  car types that are not in the Carnomics database yet, grouped by make and model,
              with a rough value estimate (median asking price / typical asking-to-value ratio)
  review      Carnomics-database models (never Classic-Analytics ones) whose adverts suggest the
              base value may be off; listed for review only, nothing is changed automatically
Asking prices are not sale prices: treat all of this as market indication.
"""
import json, os, re, statistics as st, datetime, unicodedata
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
KM = [10000, 30000, 50000, 70000, 100000, 130000, 170000]
MIN_MODEL, MIN_CAND, MIN_REVIEW = 2, 2, 3

def mf(m, km):
    if km is None: return 1.0
    a = m['mf']
    if km <= KM[0]: return a[0]
    for i in range(1, len(KM)):
        if km <= KM[i]:
            t = (km - KM[i-1]) / (KM[i] - KM[i-1]); return a[i-1] + t * (a[i] - a[i-1])
    return a[-1]

def q(v, p):
    v = sorted(v); k = (len(v) - 1) * p; f = int(k); c = min(f + 1, len(v) - 1)
    return v[f] + (v[c] - v[f]) * (k - f)

def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', ' ', s).strip()

STOPW = set('lhd rhd original restored the and with new top only one of uniek unique sehr guter zustand '
            'top zustand very good condition oldtimer youngtimer h kennzeichen tuv tuev'.split())

def cand_key(x, makes):
    t = x.get('t') or ''
    t = re.sub(r'^(19|20)\d\d\s+', '', t)
    mk = x.get('mk') or next((m for m in makes if norm(t).startswith(norm(m))), None) or t.split(' ')[0]
    rest = norm(t)[len(norm(mk)):] if norm(t).startswith(norm(mk)) else norm(t)
    toks = [w for w in rest.split() if w not in STOPW and w != norm(mk)
            and not re.fullmatch(r'(19|20)\d\d|\d', w)][:2]
    return mk, ' '.join(toks).upper() if toks else '?'

def main():
    T = json.load(open(os.path.join(HERE, 'table.json')))
    tab = {r['mk'] + '|' + r['md'] + '|' + r['y'] + '|' + str(r['b']): r for r in T}
    makes = sorted({r['mk'] for r in T}, key=len, reverse=True)
    H = json.load(open(os.path.join(HERE, 'history.json')))['listings']
    rows = []
    for x in H:
        m = tab.get(x.get('k')) if x.get('k') and x.get('cf') != 'low' else None
        f3 = m['b'] * m['cf']['3'] * mf(m, x.get('km')) if m else None
        rows.append((x, m, f3))
    allq = [x['p'] / f3 for x, m, f3 in rows if f3]
    gq = st.median(allq) if allq else None
    models = {}
    for x, m, f3 in rows:
        if not m: continue
        g = models.setdefault(x['k'], {'mk': m['mk'], 'md': m['md'], 'y': m['y'], 'ca': m['ca'], 'b': m['b'],
                                       'p': [], 'km': [], 'q': [], 'src': {}, 'yrs': []})
        g['p'].append(x['p']); g['q'].append(x['p'] / f3); g['yrs'].append(x.get('y'))
        if x.get('km') is not None: g['km'].append(x['km'])
        g['src'][x['src']] = g['src'].get(x['src'], 0) + 1
    out_models, review = [], []
    for k, g in models.items():
        n = len(g['p'])
        if n < MIN_MODEL: continue
        rec = {'k': k, 'mk': g['mk'], 'md': g['md'], 'y': g['y'], 'ca': g['ca'], 'n': n,
               'med': round(st.median(g['p'])), 'p25': round(q(g['p'], .25)), 'p75': round(q(g['p'], .75)),
               'min': min(g['p']), 'max': max(g['p']), 'km': round(st.median(g['km'])) if g['km'] else None,
               'ratio': round(st.median(g['q']), 2), 'src': g['src'],
               'yr': [min(v for v in g['yrs'] if v), max(v for v in g['yrs'] if v)] if any(g['yrs']) else None}
        out_models.append(rec)
        # review: Carnomics-db rows only, enough adverts, asking/value far from the market-wide norm
        if not g['ca'] and n >= MIN_REVIEW and gq:
            dev = rec['ratio'] / gq
            if dev > 1.5 or dev < 0.67:
                review.append({'k': k, 'mk': g['mk'], 'md': g['md'], 'y': g['y'], 'n': n, 'base': g['b'],
                               'implied_base': round(g['b'] * dev / 100) * 100, 'dev': round(dev, 2)})
    out_models.sort(key=lambda r: (-r['n'], r['mk'], r['md']))
    cands = {}
    for x, m, f3 in rows:
        if m or x.get('k'): continue          # low-confidence matches are not 'missing' types
        mk, md = cand_key(x, makes)
        g = cands.setdefault((mk, md), {'mk': mk, 'md': md, 'p': [], 'yrs': [], 'km': [], 'ex': []})
        g['p'].append(x['p']); g['yrs'].append(x.get('y'))
        if x.get('km') is not None: g['km'].append(x['km'])
        if len(g['ex']) < 3: g['ex'].append({'t': x.get('t'), 'u': x.get('u'), 'p': x['p'], 'src': x['src']})
    out_c = []
    for g in cands.values():
        n = len(g['p']); med = st.median(g['p'])
        out_c.append({'mk': g['mk'], 'md': g['md'], 'n': n, 'med': round(med),
                      'p25': round(q(g['p'], .25)), 'p75': round(q(g['p'], .75)),
                      'yr': [min(v for v in g['yrs'] if v), max(v for v in g['yrs'] if v)] if any(g['yrs']) else None,
                      'km': round(st.median(g['km'])) if g['km'] else None,
                      'est': round(med / gq / 100) * 100 if gq else None, 'ex': g['ex'],
                      'ready': n >= MIN_CAND})
    out_c.sort(key=lambda r: (-r['n'], r['mk']))
    srcs = {}
    for x, m, f3 in rows:
        s = srcs.setdefault(x['src'], {'n': 0, 'q': []}); s['n'] += 1
        if f3: s['q'].append(x['p'] / f3)
    out_s = {k: {'n': v['n'], 'ratio': round(st.median(v['q']), 2) if v['q'] else None} for k, v in srcs.items()}
    res = {'updated': datetime.date.today().strftime('%d %b %Y'), 'adverts': len(H),
           'matched': sum(1 for r in rows if r[1]), 'ratio_all': round(gq, 2) if gq else None,
           'sources': out_s, 'models': out_models, 'candidates': out_c, 'review': review}
    json.dump(res, open(os.path.join(ROOT, 'market.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    print(f"adverts {len(H)}, models with {MIN_MODEL}+ adverts {len(out_models)}, "
          f"candidate types {len(out_c)}, review {len(review)}, asking/value {res['ratio_all']}")

if __name__ == '__main__':
    main()
