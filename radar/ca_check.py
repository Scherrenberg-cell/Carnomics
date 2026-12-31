"""External check of Carnomics and Classic-Analytics values that differ (user's rule, 31 Dec 2026: Classic-Analytics is not followed blindly).

  python3 radar/ca_check.py DUMP      DUMP: AutoScout24 result pages read in the browser, '#id¦n' then lines price¦km¦year¦cc¦version¦model¦country

Each asking price is brought back to 70,000 km with the model's own mileage factors; the median is compared with the condition 2 values of both
databases. How far asking prices lie above real values is not assumed but measured on CONTROL models, where both databases agree within 6%.
"""
import json, os, re, sys, statistics as st
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import samecar, tracked
# id: (make, Carnomics model, extra pattern the version must have, pattern it must not have)
M = {
 'capri28t': ('Ford', 'Capri 2.8 Turbo (Werksturbo)', r'turbo', None), 'cosw': ('Ford', 'Escort RS Cosworth', r'cosw', None), 'e36_325': ('BMW', 'E36 325i', r'.', r'cab|touring|td|e30|xi?\b|ix|conv'),
 'p996': ('Porsche', '911 996', r'.', r'turbo|gt3|gt2|targa|\b4s|x51'), 'elise2': ('Lotus', 'Elise S2', r'.', r'111r|exige|\bs1\b|type|race'), 'r32': ('Nissan', 'Skyline GT-R R32', r'gt-?r|gtr', r'gts|r33|r34'),
 'rs2': ('Audi', 'RS2 Avant', r'.', None), 'slk230': ('Mercedes-Benz', 'SLK 230', r'.', None), 'g1gti': ('Volkswagen', 'Golf GTI Mk1', r'gti', r'cab|ii\b|2\b'), 'sl500': ('Mercedes-Benz', 'R129 500SL', r'.', r'amg|sl ?55|sl ?60'),
 'puntogt': ('Fiat', 'Punto GT', r'\bgt\b', None), 'p993t': ('Porsche', '911 Turbo 993', r'turbo', r'turbo ?s\b|look'), 'm3e36': ('BMW', 'E36 M3', r'.', r'cab|gt\b|conv'), 'f355b': ('Ferrari', 'F355 Berlinetta', r'.', r'gts|spider|challenge'),
 'mx5nb': ('Mazda', 'MX-5 NB', r'.', None), 'xkr': ('Jaguar', 'XKR', r'.', None), 'mgb': ('MG', 'MGB Roadster', r'.', r'\bgt\b|v8|coup'), 'a310': ('Alpine', 'A310 V6', r'.', r'1600|1\.6|4 ?cyl|gt pack'),
 'g1cab': ('Volkswagen', 'Golf I Cabriolet', r'.', None), 'mr2w30': ('Toyota', 'MR2 Spyder', r'.', r'turbo'), 'f365': ('Ferrari', '365 GT4 2+2', r'gt4|2\+2', r'bb'), 'testa': ('Ferrari', 'Testarossa', r'.', r'512|tr\b'),
 'm5e39': ('BMW', 'E39 M5', r'.', r'e34'), 'focusrs': ('Ford', 'Focus RS Mk1', r'rs', r'st'), 'p306': ('Peugeot', '306 S16', r's16', None), 'dino24': ('Fiat', 'Dino 2400 Coupe', r'2[.,]?4', r'spi'),
 'mga': ('MG', 'MGA Twin Cam', r'twin', None), 'mantaa': ('Opel', 'Manta A', r'.', r'gt/?e'), 'd8v': ('Lancia', 'Delta HF Integrale 8V', r'8 ?v', r'16|evo'), 'sp1300': ('Alfa Romeo', 'Spider 1300 Junior', r'1[.,]?3|junior', None),
 'alpine': ('Sunbeam', 'Alpine', r'.', r'tiger'), '928gts': ('Porsche', '928 GTS', r'gts', None), '3000gt': ('Mitsubishi', '3000GT VR4', r'.', None), 'vanq': ('Aston Martin', 'Vanquish', r'.', r'\bs\b|volante|zagato'),
 's900t': ('Saab', '900 Turbo', r'turbo', r'cab|16 ?s|aero|conv'), '528e12': ('BMW', 'E12 528i', r'i\b|528', None), '450slc': ('Mercedes-Benz', 'R107 450SLC', r'.', r'5[.,]0'), 'z3m': ('BMW', 'Z3 M Coupe', r'coup', None), 'z3mr': ('BMW', 'Z3 M', r'.', r'coup'),
 'espv8': ('Lotus', 'Esprit V8', r'v8', None), 'celica': ('Toyota', 'Celica TA22 GT', r'.', None), '400gt': ('Ferrari', '400 GT', r'.', r'400 ?i|412|\bi\b'), '504': ('Peugeot', '504 Cabriolet', r'cab', r'v6'), '4c': ('Alfa Romeo', '4C', r'.', r'spider|spyder|cab'),
 'f130': ('Fiat', '130 Coupe', r'coup', None), 'opelgt': ('Opel', 'GT', r'.', r'1[.,]?1'), 'db7': ('Aston Martin', 'DB7 Coupe', r'.', r'volante|vantage|v12|cab'), 'etype2': ('Jaguar', 'E-Type Series 2', r'coup|fhc', r'2 ?\+ ?2|ots|roadster|cab'),
 'rspider': ('Renault', 'Sport Spider', r'.', None), 'ah100': ('Austin-Healey', '100 BN1', r'.', r'bn2|100 ?m|100/?6|bn4|100s'), '633': ('BMW', 'E24 633 CSi', r'.', None), 'rx7fd': ('Mazda', 'RX-7 FD', r'.', None), '650': ('BMW', '650i S', r'.', r'cab|conv'),
 'm635': ('BMW', 'M635CSi', r'.', None), '280e': ('Mercedes-Benz', 'W123 280E', r'\be\b|280 ?e', r'ce\b|te\b|se|sl|coup|116'), 'mondt': ('Ferrari', 'Mondial t', r'\bt\b|3[.,]4', r'cab|3[.,]2|qv|quattro|spider'), '164q4': ('Alfa Romeo', '164 Q4', r'q4', None),
 'omega': ('Opel', 'Lotus Omega', r'lotus', None), 'pologt': ('Volkswagen', 'Polo G40', r'g40', None), '850i': ('BMW', '8 Series 850i', r'.', r'csi|\bci\b|850ci|alpina'), 'sciro1': ('Volkswagen', 'Scirocco Mk1 GTI', r'gti|gli', None),
 'f850': ('Fiat', '850 Spider', r'spi', None), 'tr3': ('Triumph', 'TR3A', r'.', None), 'xj6b': ('Jaguar', 'Mk2 3.8', r'3[.,]8', None), 's96': ('Saab', '96 V4', r'.', r'sport|monte'), 'corr': ('Volkswagen', 'Corrado VR6', r'vr6|2[.,]9', None),
 'cti': ('Peugeot', '205 CTI', r'.', None), 'giulia': ('Alfa Romeo', 'Giulia Super', r'super', r'nuova|1[.,]?3'), 'elan': ('Lotus', 'Elan S3', r's3', None), 'p912': ('Porsche', '912', r'.', r'targa'), '4cv': ('Renault', '4CV', r'.', None),
 '403': ('Peugeot', '403', r'.', r'cab'), 'mgtc': ('MG', 'TC', r'.', None)}
CONTROL = {'c_m5e34': ('BMW', 'E34 M5', r'.', r'touring|e39'), 'c_golfr32': ('Volkswagen', 'Golf R32 Mk4', r'r ?32', None), 'c_boxster': ('Porsche', 'Boxster 986', r'.', r'\bs\b|3[.,]2'), 'c_993': ('Porsche', '911 Carrera 993', r'coup|carrera', r'cab|turbo|targa|\bs\b|4s|rs|wls'),
 'c_911sc': ('Porsche', '911 SC', r'.', r'cab|turbo|targa|speed|look'), 'c_500sl': ('Mercedes-Benz', 'R107 500SL', r'.', r'r129|amg'), 'c_280sl': ('Mercedes-Benz', 'R107 280SL', r'.', None), 'c_tr6': ('Triumph', 'TR6', r'.', None),
 'c_348': ('Ferrari', '348 ts', r'\bts\b', None), 'c_205gti': ('Peugeot', '205 GTI 1.9', r'1[.,]9', None), 'c_s2': ('Audi', 'S2', r'coup', r'avant'), 'c_928s4': ('Porsche', '928 S4', r's4', None), 'c_924t': ('Porsche', '924 Turbo', r'turbo', r'gt\b'),
 'c_supra': ('Toyota', 'Supra Mk3 Turbo', r'turbo', None), 'c_964': ('Porsche', '911 Carrera 964', r'.', r'cab|turbo|targa|rs|speed|look'), 'c_quattroporte': ('Maserati', 'Quattroporte V', r'.', r'gts|\bs\b'), 'c_evo': ('Mitsubishi', 'Lancer Evolution VI', r'\bvi\b|\b6\b', None),
 'c_ds': ('Citroën', 'DS 21', r'21', r'cab|chap|decap'), 'c_e30325': ('BMW', 'E30 325i', r'.', r'cab|touring|ix|conv|\be\b|325e|baur'), 'c_mantab': ('Opel', 'Manta B GT/E', r'gt/?e', r'400|i200')}
BAD = r'replica|race ?car|rally|rhd|projekt|project|restaur.*obj|bastler|schlacht|defekt|umbau|tuning|swap|wide ?body|pandem|trackday|cup car|no reg|motor ?schad|unfall|parts|ls\d'

def main(f):
    raw = json.load(open(f))[0]['text'] if open(f).read(1) == '[' else open(f).read()
    raw = raw.strip().strip('"').replace('\\n', '\n'); D = {}; k = None
    for l in raw.split('\n'):
        p = l.split('¦')
        if l.startswith('#'): k = p[0][1:]; D[k] = {'n': int(p[1]) if p[1].isdigit() else 0, 'l': []}
        elif len(p) >= 7: D[k]['l'].append(p)
    T = json.load(open(os.path.join(HERE, 'table.json'))); CA = [t for t in T if t['ca']]
    out = {}
    for ids, ctl in ((CONTROL, True), (M, False)):
        for i, (mk, md, inc, exc) in ids.items():
            c = next((t for t in T if t['mk'] == mk and t['md'] == md and not t['ca']), None); a = samecar.partner(c, CA) if c else None
            if i == 'z3mr': D[i] = D['z3m']
            if i not in D or not c or not a: print('--', i, bool(c), bool(a)); continue
            a0, a1 = min(samecar.row_years(c)[0], samecar.years(a['y'])[0]), max(samecar.row_years(c)[1], samecar.years(a['y'])[1]); R = []
            for p in D[i]['l']:
                try: pr, km, y, cc = int(p[0]), int(p[1] or 0), int(p[2] or 0), int(p[3] or 0)
                except ValueError: continue
                v = samecar.norm(p[4]); t = v + ' ' + samecar.norm(p[5])
                if pr < 1500 or not re.search(inc, t) or (exc and re.search(exc, v)) or re.search(BAD, v) or (y and not a0 <= y <= a1 + 1): continue
                if cc and c.get('disp') and abs(cc / c['disp'] - 1) > 0.06: continue
                R.append(pr / (tracked.mf(c['mf'], km, c.get('k')) if km else 1))
            R.sort()
            vc, va = c['b'] * c['cf']['2'], a['b'] * a['cf']['2']
            out[i] = {'mk': mk, 'md': md, 'y': c['y'], 'ca': a['md'] + '|' + a['y'], 'n': len(R), 'tot': D[i]['n'], 'med': st.median(R) if R else None, 'q1': R[len(R) // 4] if R else None, 'q3': R[(3 * len(R)) // 4] if R else None, 'cn': vc, 'cav': va, 'ctl': ctl}
    return out
if __name__ == '__main__':
    o = main(sys.argv[1]); C = [x for x in o.values() if x['ctl'] and x['n'] >= 6]
    q = sorted(x['med'] / ((x['cn'] + x['cav']) / 2) for x in C)
    for x in C: print('control', x['mk'], x['md'], x['n'], round(x['med']), round((x['cn'] + x['cav']) / 2), round(x['med'] / ((x['cn'] + x['cav']) / 2), 2))
    cal = st.median(q); print('asking / value on control models: median', round(cal, 2), 'quartiles', round(q[len(q) // 4], 2), round(q[3 * len(q) // 4], 2), 'n', len(q))
    for i, x in o.items():
        if x['ctl']: continue
        if x['n'] < 3: print(f"{x['mk']} {x['md']}: n {x['n']} of {x['tot']}"); continue
        m = x['med'] / cal; print(f"{x['mk']} {x['md']} | n {x['n']} of {x['tot']} | ask {x['q1']:.0f}-{x['med']:.0f}-{x['q3']:.0f} | market {m:.0f} | CN {x['cn']:.0f} ({m / x['cn'] - 1:+.0%}) | CA {x['cav']:.0f} ({m / x['cav'] - 1:+.0%})")
    json.dump({'cal': cal, 'q': q, 'o': o}, open('/tmp/ca_check.json', 'w'))
