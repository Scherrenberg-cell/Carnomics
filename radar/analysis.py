"""Market analysis for the Carnomics Deal Radar.

Reads radar/history.json (every listing ever seen) and radar/table.json (Carnomics models) and
writes market.json in the repository root:
  models      per matched Carnomics model: number of adverts, asking-price median and spread,
              median mileage, and asking price relative to the Carnomics value at condition 3
  sources     per source: number of adverts and median asking/value ratio
  candidates  car types that are not in the Carnomics database yet, grouped by make and model,
              with a rough value estimate (median asking price / typical asking-to-value ratio)
  gaps        adverts whose asking price is far from the Carnomics value (2x the typical ratio or more, or half or
              less), with possible reasons read from the advert, so they can be checked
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

GAP_HI, GAP_LO = 2.0, 0.5
SPECIAL = ['restomod', 'replica', 'umbau', 'tuning', 'amg', 'alpina', 'brabus', 'cosworth', 'evo', 'turbo', 'limited',
           'edition', 'm roadster', 'm coupe', 'competition', 'clubsport', 'rs', 'gti', 'v12', 'carrera']

def gap_reasons(x, m, dev):
    """Possible reasons, read from the advert, why its asking price is far from the Carnomics value."""
    r, t = [], x.get('t') or ''
    nt, nmd = norm(t), norm(m['md'])
    ys = [int(v) for v in re.findall(r'(?:19|20)\d\d', m['y'])]
    if x.get('y') and ys and not (min(ys) <= x['y'] <= max(ys)):
        r.append(f"build year {x['y']} is outside the matched model's years ({m['y']})")
    rest = [w for w in nt.split() if w not in norm(m['mk']).split() and not re.fullmatch(r'(19|20)\d\d', w)]
    mdt = nmd.split()
    if rest and not any(w in mdt for w in rest) and not any(len(t) >= 2 and t in w for t in mdt for w in rest):
        r.append(f"none of the title words appear in the matched model name ({m['md']}): check the model match")
    elif len(rest) <= 1 or (len(rest) < len(mdt) and all(w in mdt for w in rest)):
        r.append(f"the advert title only names the model family (\u201c{t.strip()}\u201d), so the car may be a rarer or "
                 f"stronger version than the matched {m['md']}")
    odd = [w for w in rest if re.search(r'\d', w) and re.search(r'[a-z]', w) and w not in nmd.split()]
    if odd:
        r.append(f"the title mentions \u201c{odd[0].upper()}\u201d, which is not in the matched model name ({m['md']})")
    kws = [k for k in SPECIAL if re.search(r'\b' + k + r'\b', nt) and not re.search(r'\b' + k + r'\b', nmd)]
    if kws and dev >= GAP_HI:
        r.append(f"the title mentions \u201c{kws[0]}\u201d: a special, faster or modified version is worth more")
    if x.get('cf') == 'medium':
        r.append('the model match is uncertain')
    if x.get('km') is None:
        r.append('no mileage given, so no mileage correction')
    elif x['km'] < 10000 and dev >= GAP_HI:
        r.append(f"very low mileage ({x['km']:,} km): collectors pay a premium")
    if x.get('rg'):
        r.append('the advert gives a price range; the midpoint is used')
    if x.get('src') == 'Classic Driver' and dev >= GAP_HI:
        r.append('Classic Driver is a premium dealer platform: cars there are often in top condition (1\u20132) and priced accordingly')
    if dev <= GAP_LO:
        r.append('price far below value: possibly matched to a more expensive model, or a project car needing work')
    if not r:
        r.append('no clear cause in the advert: check the advert itself; the Carnomics base value may be low for this model')
    return r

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
    gaps = []
    for x, m, f3 in rows:
        if not f3 or not gq: continue
        dev = x['p'] / f3 / gq
        if dev >= GAP_HI or dev <= GAP_LO:
            gaps.append({'t': x.get('t'), 'u': x.get('u'), 'src': x['src'], 'p': x['p'], 'y': x.get('y'),
                         'mk': m['mk'], 'md': m['md'], 'my': m['y'], 'val3': round(f3), 'ratio': round(x['p'] / f3, 2),
                         'dev': round(dev, 1), 'why': gap_reasons(x, m, dev)})
    gaps.sort(key=lambda g: -g['dev'])
    srcs = {}
    for x, m, f3 in rows:
        s = srcs.setdefault(x['src'], {'n': 0, 'q': []}); s['n'] += 1
        if f3: s['q'].append(x['p'] / f3)
    out_s = {}
    for k, v in srcs.items():
        ratio = round(st.median(v['q']), 2) if v['q'] else None
        out_s[k] = {'n': v['n'], 'ratio': ratio, 'gaps': sum(1 for g in gaps if g['src'] == k),
                    'flag': bool(ratio and gq and (ratio / gq > 1.3 or ratio / gq < 0.77))}
    res = {'updated': datetime.date.today().strftime('%d %b %Y'), 'adverts': len(H),
           'matched': sum(1 for r in rows if r[1]), 'ratio_all': round(gq, 2) if gq else None,
           'sources': out_s, 'models': out_models, 'candidates': out_c, 'gaps': gaps, 'review': review}
    json.dump(res, open(os.path.join(ROOT, 'market.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    print(f"adverts {len(H)}, models with {MIN_MODEL}+ adverts {len(out_models)}, "
          f"candidate types {len(out_c)}, price gaps {len(gaps)}, review {len(review)}, asking/value {res['ratio_all']}")

if __name__ == '__main__':
    main()
