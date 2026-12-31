"""Market value and proposed Carnomics value for every model that is in both databases (user's rule, 31 Dec 2026).

  python3 radar/weigh.py      reads market_raw.json (asking prices, see market_check.py and ca_check.py), sales.json and table.json; writes verified.json

Market value (condition 2, 70,000 km): median asking price / CAL; with real sales two thirds sales, one third asking prices.
Reliability: high = asking prices (8+) and sales, medium = 8+ asking prices or a sales check, low = 3-7 asking prices or a doubtful sample, none.
Carnomics value: W of the market + the rest Classic-Analytics. Classic-Analytics is never ignored, but counts as at most CLIP away from the market
(further away it is usually another version or an error). A low reliability only gives a proposal; none gives no proposal.
use = CN (the radar shows the Carnomics value next to Classic-Analytics) when Classic-Analytics is 10% or more off a high/medium market value.
"""
import json, os, statistics as st
import samecar, tracked
HERE = os.path.dirname(os.path.abspath(__file__))
CAL = 1.10            # asking price / value, median of 102 models with 8+ adverts on which both databases agree (quartiles 0.99-1.26)
W = {'high': 2 / 3, 'medium': 0.6, 'low': 0.4}; CLIP = 0.30; SPREAD = {'high': .08, 'medium': .12, 'low': .18}
DOUBT = {'Mazda|RX-7 FD|1992-2002': 'US sales are lower than the asking prices here',
         'Porsche|928 GTS|1991-1995': 'the two EU sales found are far below the asking prices',
         'Audi|Coupe Quattro|1984-1991': 'the earlier check leaned on UK sales'}
# EU market only (user's rule, 31 Dec 2026): UK prices differ (right-hand drive, import duty and VAT). Asking prices come from D A B E F I L NL;
# sales in pounds stay out of the calculation (kept under 'uk' in sales.json for reference). At least 3 EU sales are needed to count.

def load(f): return json.load(open(os.path.join(HERE, f)))
def main():
    T, RAW, SALES = load('table.json'), load('market_raw.json'), load('sales.json'); CA = [t for t in T if t['ca']]; out = {}
    try: OLD = load('verified.json')
    except Exception: OLD = {}
    for c in T:
        a = None if c['ca'] else samecar.partner(c, CA)
        if not a: continue
        k = '|'.join([c['mk'], c['md'], c['y']]); cn, ca = c['b'] * c['cf']['2'], a['b'] * a['cf']['2']; r, s = RAW.get(k), SALES.get(k) or {}
        first = (OLD.get(k) or {}).get('cn0') or cn              # Carnomics value before this rule changed it
        ask = r['med'] / CAL if r else None; e = {'cn0': round(first), 'na': r['n'] if r else 0, 'ns': len(s.get('s', [])) if len(s.get('s', [])) >= 3 else 0}
        sold = st.median(p / tracked.mf(c['mf'], km, c.get('k')) for p, km in s['s']) if e['ns'] >= 3 else s.get('value')
        ok = bool(r) and r['q3'] <= 2 * r['q1'] and 0.6 <= ask / (sold or (first + ca) / 2) <= 1.6
        rel = 'medium' if ok and r['n'] >= 8 else 'low' if ok else 'none'; m = ask if ok else None
        if sold: m, rel = ((2 * sold + ask) / 3, 'high') if rel == 'medium' else (sold, 'medium' if s.get('value') else 'low')
        if r and not ok: e['why'] = 'asking prices too far apart' if r['q3'] > 2 * r['q1'] else 'adverts are probably other versions'
        if k in DOUBT: rel = 'low'; e['why'] = DOUBT[k]
        if s.get('note'): e['note'] = s['note']
        e['rel'] = rel; e['use'] = 'CA'
        if m:
            p = W[rel] * m + (1 - W[rel]) * min(max(ca, m * (1 - CLIP)), m * (1 + CLIP)); d = ca / m - 1
            e.update({'m': round(m, -2), 'lo': round(m * (1 - SPREAD[rel]), -2), 'hi': round(m * (1 + SPREAD[rel]), -2), 'p': round(p, -2), 'dev': round(d, 3), 'd': (r or s).get('d')})
            if rel in ('high', 'medium') and abs(d) >= 0.10: e['use'] = 'CN'
        out[k] = e
    json.dump(out, open(os.path.join(HERE, 'verified.json'), 'w'), ensure_ascii=False, indent=1)
    n = lambda f: sum(1 for e in out.values() if f(e))
    print(f"models in both databases {len(out)}: market value high {n(lambda e: e['rel'] == 'high')}, medium {n(lambda e: e['rel'] == 'medium')}, low {n(lambda e: e['rel'] == 'low')}, none {n(lambda e: e['rel'] == 'none')}; Classic-Analytics 10%+ off {n(lambda e: e['use'] == 'CN')}")
    return out
if __name__ == '__main__': main()
