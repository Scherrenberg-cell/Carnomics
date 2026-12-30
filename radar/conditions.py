#!/usr/bin/env python3
"""Condition proposals per advert, estimated from the advert text and photos (radar/conditions.json).

  python3 radar/conditions.py todo [MAX]     adverts shown in radar.json (value >= EUR 10,000) without a proposal,
                                              newest first, as JSON with what is already known (title, year, km,
                                              price, source, seller, page details from details.json, main photo)
  python3 radar/conditions.py apply FILE     FILE: JSON list or JSON Lines of {"u", "c", "cf", "r"}:
        c  = proposed condition on the Classic-Analytics scale 1-4 in half steps (1 concours, 2 excellent,
             3 good, 4 fair; a project or non-runner is 4), or null when there is too little to judge
        cf = confidence: "high" (specific facts in the text and several photos), "medium" (specific facts in the
             text: owners, service work, inspection, historic plate, restoration, "stood since...", non-runner),
             "low" (photo or title only)
        r  = the main reasons, at most about 12 words
     Rules: photos alone never give better than 2 and never more than low confidence; 1 only with documented
     evidence (concours results, restoration file); vague praise ("Top Zustand") counts for nothing.
     update_radar.py copies the proposals into the listings (ce, cec, cer). The app uses a proposal of medium or
     high confidence instead of the seller-type default; a condition set by hand (overrides.json "cond") wins.
     Adverts whose page cannot be read (mobile.de, often AutoScout24) get a proposal only when the title itself
     carries strong facts (e.g. "Projekt", "Restaurationsobjekt", "Scheunenfund", "Vollrestauriert"). A low-confidence
     proposal is listed again once the advert page has been read (details.json) on or after its date.
"""
import json, os, sys, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CON = os.path.join(HERE, 'conditions.json')
CONF = ('high', 'medium', 'low')


def load(p, d):
    return json.load(open(p)) if os.path.exists(p) else d


def read_items(path):
    txt = open(path).read().strip()
    if txt.startswith('['): return json.loads(txt)
    return [json.loads(l) for l in txt.splitlines() if l.strip().startswith('{')]


def todo(n):
    C = load(CON, {}); D = load(os.path.join(HERE, 'details.json'), {})
    T = {r['mk'] + '|' + r['md'] + '|' + r['y'] + '|' + str(r['b']): r for r in load(os.path.join(HERE, 'table.json'), [])}
    out = []
    for x in load(os.path.join(ROOT, 'radar.json'), {'listings': []})['listings']:
        c0 = C.get(x['u'])
        if x.get('co'): continue
        if c0 and not (c0.get('cf') == 'low' and ((D.get(x['u']) or {}).get('d') or '') >= (c0.get('d') or '9')):
            continue                      # has a proposal; a low one is redone once the advert page has been read since
        m = T.get(x.get('k'))
        if m and m['b'] * m['cf']['2.5'] < 10000: continue
        if not m and (x.get('p') or 0) < 10000: continue
        d = D.get(x['u']) or {}
        out.append({'u': x['u'], 't': x.get('t'), 'y': x.get('y'), 'km': x.get('km'), 'p': x.get('p'), 'src': x.get('src'),
                    'sl': x.get('sl'), 'first': x.get('first'), 'img': x.get('img'),
                    'page': {k: d[k] for k in ('cond', 'notes', 'desc', 'seller', 'loc', 'avail') if d.get(k)} or None,
                    'photos': (d.get('photos') or [])[:8]})
    out = sorted(out, key=lambda o: o['first'] or '', reverse=True)
    out = sorted(out, key=lambda o: o['page'] is None)          # adverts with page details first, then newest first
    print(json.dumps(out[:n], ensure_ascii=False, indent=1))
    print(f'# {len(out)} adverts without a condition proposal; {min(n, len(out))} listed', file=sys.stderr)


def apply(path):
    C = load(CON, {}); today = datetime.date.today().isoformat(); n = 0
    for it in read_items(path):
        u = it.get('u')
        if not u: continue
        c = it.get('c'); cf = it.get('cf') if it.get('cf') in CONF else 'low'
        if c is not None:
            c = max(1.0, min(4.0, round(float(c) * 2) / 2))
        C[u] = {'c': c, 'cf': cf, 'r': (it.get('r') or '')[:120], 'd': today}; n += 1
    json.dump(C, open(CON, 'w'), ensure_ascii=False, indent=0, sort_keys=True)
    use = sum(1 for v in C.values() if v.get('c') is not None and v.get('cf') in ('high', 'medium'))
    print(f'condition proposals stored: {n}; in total {len(C)} ({use} with medium or high confidence, used by the app)')


if __name__ == '__main__':
    if len(sys.argv) >= 2 and sys.argv[1] == 'todo': todo(int(sys.argv[2]) if len(sys.argv) > 2 else 30)
    elif len(sys.argv) >= 3 and sys.argv[1] == 'apply': apply(sys.argv[2])
    else: print(__doc__)
