"""Market check of the Carnomics models that Classic-Analytics does not have (user's request, 31 Dec 2026). Proposals only; nothing is changed.

  python3 radar/cn_check.py DUMP [DUMP ...]     same dump format as market_check.py (AutoScout24, eight EU countries, no UK)

An advert counts for the row (of either database) that fits it best; a car that Classic-Analytics has belongs to that row and never counts here.
Writes radar/cn_market.json: per model 'mk|md|y' n, med, q1, q3 (asking prices at 70,000 km), cn (value now, condition 2), m = med / CAL, rel,
p = proposal (medium only): the market value from 20 adverts, else two thirds market and one third present value; shown when 10% or more off.
"""
import json, os, re, sys, statistics as st
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import samecar, tracked
from ca_check import BAD
from market_check import MKS, BODYQ
CAL = 1.11           # asking price / value on 97 models both databases agree on, with the same mileage limit (all mileages: 1.10)
MKS = dict(MKS, **{'land-rover': 'Land Rover', 'iso-rivolta': 'Iso Rivolta', 'seat': 'SEAT', 'daf': 'DAF', 'dkw': 'DKW', 'delorean': 'DeLorean'})

# checked by hand (31 Dec 2026): 'make|model': (pattern model + version must have, pattern it must not have). These replace the automatic assignment.
RULE = {
 'Alfa Romeo|Alfasud Ti': (r'alfasud.*\bti\b', r'sprint'), 'Alfa Romeo|Giulietta TI': (r'giulietta.*(\bti\b|t\.i)', r'sprint|spider'), 'Alfa Romeo|Giulietta Spider': (r'giulietta.*spider|spider.*giulietta', r'veloce|sprint'),
 'Aston Martin|DB7 Vantage': (r'vantage', r'volante|cabrio|conv'), 'BMW|E46 330i': (r'330', r'\d ?x?d\b|diesel|cab|touring|\bci\b|330 ?ci|coup|xi'), 'BMW|318is Coupé (E36)': (r'318 ?-?i ?s\b', r'procar|class ii'), 'BMW|E36 318i': (r'318', r'318 ?-?i ?s\b|cab|compact|\bti\b|touring|tds'),
 'BMW|E36 316i': (r'316', r'compact|cab|touring'), 'BMW|E36 320i': (r'320', r'cab|touring'), 'BMW|E36 328i': (r'328', r'cab|touring|race|clubsport'), 'BMW|E30 320i': (r'320', r'cab|touring|320 ?is\b'), 'BMW|E30 318i': (r'318', r'cab|touring|318 ?-?i ?s\b'),
 'Borgward|Isabella TS': (r'isabella', r'coup'), 'Citroën|2CV AZ': (r'2 ?cv', r'azu|bestel|fourgon|camion|\b4x4|sahara|ak'), 'Citroën|2CV': (r'2 ?cv', r'azu|bestel|fourgon|camion|\b4x4|sahara|voisin|burton|cabrio'), 'Citroën|Méhari': (r'm[eé]hari', r'4x4|4 x 4|e-m'),
 'Ferrari|308 GTS': (r'308.*gts', r'gts ?i|gtsi|\bqv\b|quattro|rankl|2\.0'), 'Fiat|500 F': (r'500.*\b(f|110f)\b', r'\bl\b|lusso|giardin|abarth'), 'Fiat|500 L': (r'500.*(\bl\b|lusso)', r'abarth|giardin'), 'Fiat|Panda 4x4': (r'4 ?x ?4|sisley|todoterreno', None),
 'Fiat|Ritmo Abarth 125TC': (r'125', r'130'), 'Jaguar|XJ12': (r'xj ?-?12|v12', r'daimler|double'), 'Jaguar|Daimler Double Six': (r'double ?six|daimler', None), 'Jaguar|XJS Convertible': (r'xj.*(conv|cab)|(conv|cab).*xj', r'4[.,]0|3[.,]6'),
 'Lancia|Fulvia Coupe': (r'fulvia', r'\bhf\b|zagato|sport|berlina|\bgte?\b|1[.,]6'), 'Lancia|Appia': (r'appia', r'zagato|vignale|farina|conv|cab|coup|furgon'), 'Land Rover|Range Rover Classic': (r'range', None), 'Land Rover|Series I': (r'serie.{0,12}(\b1\b|\bi\b|\b80|\b86|\b107|\b88)', r'fire|serie[s]? ?(ii|2|3|iii)\b|discov|defender|range'),
 'Land Rover|Series III': (r'serie.{0,4}(iii|3)\b|\b(88|109)\b', r'defender|range|disc'), 'MG|Midget': (r'midget', r'auction|\btd\b|\btf\b'), 'MG|TD': (r'\btd\b', r'\btf\b'), 'MG|MGA': (r'mga|\ba\b|1500|1600', r'twin|coup|mgb'),
 'Mercedes-Benz|W180 220 S': (r'220', r'coup|cab|\bse\b|w ?111'), 'Mini|1275 GT': (r'1275 ?gt', None), 'Porsche|356 A Cabriolet': (r'356.*\ba\b|1600', r'roadster|356 ?b|\bb\b|pre|speedster|replica|coup|convertible d'), 'Porsche|911 T 2.4': (r'2[.,]4|911 ?t\b', r'targa|rsr|2[.,]7|carrera|\be\b|\bs\b'),
 'Rolls-Royce|Silver Shadow': (r'shadow', r'\bii\b|\bll\b|\b2\b|rhd|droite|corniche'), 'Subaru|Impreza Turbo 2000': (r'turbo|\bgt\b', r'\bsti\b|\bwrx\b|station|wagon'), 'Triumph|Spitfire Mk3': (r'mk ?(3|iii)|\biii\b', None), 'Triumph|Spitfire Mk4': (r'spitfire', r'1500|mk ?(1|2|3|i|ii|iii)\b|gt6'),
 'Volkswagen|Beetle 1300': (r'(k.fer|maggiol|kever|coccin|beetle).*130[0-3]', r'cab|t2'), 'Volkswagen|Beetle 1600': (r'(k.fer|maggiol|kever|coccin|beetle).*(1302 ?s|1303 ?s|1600)', r'cab|t2'), 'Volkswagen|Beetle Cabriolet': (r'(k.fer|maggiol|kever|coccin|beetle).*cab', r'ghia'),
 'Volkswagen|Type 2 T2 Bus': (r'\bt2|bus|bulli|westfalia|kombi', r'pritsche|pick|doka|t3|t1\b|cassone'), 'Volvo|1800E': (r'1800', r'\bes\b|1800 ?es|es ?1800|1800 ?s\b|break|144|schnee'), 'Volvo|P1800 ES': (r'\bes\b|1800 ?es|es ?1800|break|schnee', None), 'Volvo|262C Bertone': (r'262', None), 'Nissan|300ZX Twin Turbo Z32': (r'300.*(tbo|turbo)|300 ?zx', None),
 'Toyota|Supra Turbo': (r'supra.*(turbo|2jz)', None), 'Mercedes-Benz|E 55 AMG (W210)': (r'e 55', r't-mod|\bt\b|kombi|kompressor'), 'Ford|Fiesta RS Turbo': (r'fiesta.*rs.*turbo', None), 'Alpina|B10 Bi-Turbo': (r'b10.*bi', None), 'Volkswagen|Golf Mk3': (r'golf', r'gti|vr6|cab|td'), 'Rolls-Royce|Corniche': (r'corniche', r'auction|rhd'),
}
DROP = {'Jaguar|XJ-S V12 HE': 'mixed with the six-cylinder 4.0', 'Porsche|930 Turbo SE (factory flat-nose)': 'normal 930s, not the flat-nose', 'Triumph|2500 PI': 'the adverts are TR6s', 'Honda|CR-X 1.6i-16': 'the adverts are Preludes', 'Land Rover|Defender 90': 'only cars up to 1996 read', 'Land Rover|Defender 110': 'only cars up to 1996 read',
        'Autobianchi|Bianchina': 'cheap Panoramicas mixed with cabriolets', 'AC|Cobra 427': 'replicas', 'Austin-Healey|100S': 'normal 100s'}
MAXKM = 200000       # above this the mileage factors are flat, so the asking price says little about 70,000 km

def main(files):
    T = json.load(open(os.path.join(HERE, 'table.json'))); CA = [t for t in T if t['ca']]; by = {}; own = set()
    for t in T:
        by.setdefault(t['mk'], []).append(t)
        if not t['ca'] and not samecar.partner(t, CA): own.add(t['i'])
    seen = set(); same = set(); R = {}; n = 0
    rk = {k: next((t for t in T if not t['ca'] and t['mk'] + '|' + t['md'] == k and t['i'] in own), None) for k in RULE}
    for f in files:
        mk = bd = None
        for l in open(f).read().split('\n'):
            if l.startswith('#'):
                k = l[1:].split('_'); mk = MKS.get(k[0], k[0].replace('-', ' ').title()); bd = BODYQ.get(k[4]) if len(k) > 4 else None; continue
            p = l.split('¦')
            if len(p) < 10 or p[9] in seen or mk not in by: continue
            seen.add(p[9]); n += 1
            try: pr, km, y, cc, kw = (int(z or 0) for z in p[:5])
            except ValueError: continue
            v = samecar.norm(p[7])
            if pr < 1500 or pr > 900000 and pr % 111111 == 0 or not y or re.search(BAD, v) or km > MAXKM: continue
            if km and (mk, pr, km, y) in same: continue          # the same car advertised twice
            same.add((mk, pr, km, y))
            m2 = 'Mini' if mk == 'Rover' and re.search(r'\bmini\b', samecar.norm(p[6]) + ' ' + v) else mk
            tv = (p[6] + ' ' + p[7]).lower()
            for k, t in rk.items():
                if not t or t['mk'] != m2: continue
                a, b = samecar.row_years(t); inc, exc = RULE[k]
                if a <= y <= b + 1 and re.search(inc, tv) and not (exc and re.search(exc, tv)) and not (cc and t.get('disp') and abs(cc / t['disp'] - 1) > 0.06) and not (kw and t.get('kw') and abs(kw / t['kw'] - 1) > 0.2) and p[5] not in ('D',):
                    R.setdefault(t['i'], {'l': [], 'amb': 0})['l'].append((round(pr / (tracked.mf(t['mf'], km, t.get('k')) if km else 1)), pr, km, y, p[6] + ' ' + p[7], p[8]))
            title = f"{m2} {p[6]} {p[7]}" + (' ' + bd if bd and not samecar.body(v) else ''); info = {'engine': f"{cc} cc" if cc else None, 'body': bd}; F = []
            for t in by.get(m2, []):
                if t['ca'] and not cc and not kw: pass
                if cc and t.get('disp') and abs(cc / t['disp'] - 1) > 0.06: continue
                if kw and t.get('kw') and abs(kw / t['kw'] - 1) > 0.15: continue
                w = samecar.fits(title, y, info, t)
                if w and not (w.startswith('~engine') and cc): continue
                a, b = samecar.row_years(t); F.append((samecar.closeness(title, info, t) + (0.25 if kw and t.get('kw') and abs(kw / t['kw'] - 1) > 0.05 else 0), t))
            if not F: continue
            m = min(c for c, _ in F); B = [t for c, t in F if c == m]
            if not any(t['i'] in own for t in B): continue
            val = [t['b'] * t['cf']['2'] for t in B]
            if len(B) > 1 and max(val) / min(val) > 1.3: 
                for t in B:
                    if t['i'] in own: R.setdefault(t['i'], {'l': [], 'amb': 0})['amb'] += 1
                continue
            for t in B:
                if t['i'] in own and t['mk'] + '|' + t['md'] not in RULE and t['mk'] + '|' + t['md'] not in DROP: R.setdefault(t['i'], {'l': [], 'amb': 0})['l'].append((round(pr / (tracked.mf(t['mf'], km, t.get('k')) if km else 1)), pr, km, y, p[6] + ' ' + p[7], p[8]))
    return T, own, R, n

if __name__ == '__main__':
    T, own, R, n = main(sys.argv[1:]); ti = {t['i']: t for t in T}; out = {}
    for i in sorted(own):
        c = ti[i]; L = R.get(i, {'l': [], 'amb': 0}); v = sorted(x[0] for x in L['l']); cn = c['b'] * c['cf']['2']
        e = {'i': i, 'cn': round(cn), 'n': len(v), 'amb': L['amb']}
        if v:
            e.update({'med': round(st.median(v)), 'q1': v[len(v) // 4], 'q3': v[3 * len(v) // 4]}); e['m'] = round(e['med'] / CAL, -2)
            wide = e['q3'] > 2 * e['q1']; far = e['q3'] > 2.7 * e['q1']; e['rel'] = 'medium' if len(v) >= 8 and not wide or len(v) >= 20 and not far else 'low' if len(v) >= 3 and not wide else 'none'; e['wide'] = wide
        else: e['rel'] = 'none'
        if e['rel'] == 'medium':
            w = 1 if e['n'] >= 20 else 2 / 3; e['p'] = round(w * e['m'] + (1 - w) * cn, -2); e['dev'] = round(e['m'] / cn - 1, 3)
        elif e.get('m') and e['rel'] == 'low': e['dev'] = round(e['m'] / cn - 1, 3)
        if c['mk'] + '|' + c['md'] in DROP: e['why'] = DROP[c['mk'] + '|' + c['md']]
        out['|'.join([c['mk'], c['md'], c['y']])] = e
    json.dump(out, open(os.path.join(HERE, 'cn_market.json'), 'w'), ensure_ascii=False, indent=0)
    json.dump({str(i): x['l'] for i, x in R.items()}, open('/tmp/cn_ex.json', 'w'), ensure_ascii=False)
    import collections; print('adverts', n, collections.Counter(e['rel'] for e in out.values()))
