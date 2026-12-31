"""Applies the value proposals the user accepted in the app (tab "Carnomics vs Classic-Analytics"). Work sessions only: it changes index.html.

  python3 radar/apply_proposals.py [--dry]

Reads remarks.json (dec = accept, not resolved, no text: a remark with text needs judgement first; add its key as an argument to include it).
For each model the base value is solved in the app itself, so that condition 2 at 70,000 km gives the accepted value; then index.html, table.json
and history.json are changed and the remark is marked as resolved. Afterwards: raise the version in index.html, run weigh.py, update_radar.py and
analysis.py, test, commit.
"""
import json, os, subprocess, sys, datetime
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
JS = r"""const {chromium}=require('playwright'),fs=require('fs');(async()=>{const td=JSON.parse(fs.readFileSync(0));const b=await chromium.launch();const p=await b.newPage();
await p.route('**/*',r=>r.request().url().startsWith('file:')?r.continue():r.abort());await p.goto('file://'+process.argv[1],{waitUntil:'domcontentloaded'});await p.waitForTimeout(4000);
const o=await p.evaluate(td=>td.map(t=>{const r=DB.rows[t.i],ok=!!r&&r[F.baseValue]===t.b&&r[F.caSegment]==null&&(r[0]+'|'+r[1]+'|'+r[2])===t.k;if(!ok)return {...t,ok};
const f=(c,b)=>{r[F.baseValue]=b;return getConditionFactorUnified(r,c,r[F.tier],b)};let lo=t.b*.1,hi=t.b*6;for(let n=0;n<60;n++){const m=(lo+hi)/2;if(m*f(2,m)<t.p)lo=m;else hi=m}
const nb=Math.round(hi),cf={};[1,1.5,2,2.5,3,3.5,4].forEach(c=>cf[String(c)]=+f(c,nb).toFixed(4));const mf=[10000,30000,50000,70000,100000,130000,170000].map(k=>+mileageFactor(k,buildYearFromYearsStr(r[2]),r).toFixed(4));
const v2=nb*f(2,nb);r[F.baseValue]=t.b;return {...t,ok:Math.abs(v2/t.p-1)<.005,nb,cf,mf}}),td);console.log(JSON.stringify(o));await b.close()})()"""

def main(args):
    dry = '--dry' in args; extra = {a for a in args if a.startswith('var:')}
    P = lambda f: os.path.join(HERE, f); R = json.load(open(P('remarks.json'))); T = json.load(open(P('table.json')))
    todo = []
    for k, v in R.items():
        if v.get('dec') != 'accept' or v.get('resolved') or (v.get('t') and k not in extra): continue
        mk, md = k[4:].split('|')[:2]; c = [t for t in T if not t['ca'] and t['mk'] == mk and t['md'] == md]
        if len(c) != 1: print('skipped, model not found once:', k); continue
        todo.append({'k': '|'.join([mk, md, c[0]['y']]), 'i': c[0]['i'], 'p': v['p'], 'b': c[0]['b'], 'r': k})
    if not todo: print('no accepted proposals to apply'); return
    out = subprocess.run(['node', '-e', JS, os.path.join(ROOT, 'index.html')], input=json.dumps(todo), capture_output=True, text=True)
    if out.returncode: sys.exit(out.stderr[-1500:])
    S = json.loads(out.stdout.strip().split('\n')[0]); by = {t['i']: t for t in T}; h = open(os.path.join(ROOT, 'index.html')).read(); H = open(P('history.json')).read()
    i0 = h.index('const DB={"rows":'); dec = json.JSONDecoder(); day = datetime.date.today().strftime('%d %b %Y'); n = 0
    for x in S:
        if not x['ok']: print('skipped, does not solve or does not match the app:', x['k']); continue
        t = by[x['i']]; old = t['b'] * t['cf']['2']; mk, md, y = x['k'].split('|'); p = i0
        while True:
            p = h.index('[' + json.dumps(mk, ensure_ascii=False) + ',' + json.dumps(md, ensure_ascii=False) + ',' + json.dumps(y) + ',', p + 1); row, q = dec.raw_decode(h, p)
            if row[4] == x['b'] and row[36] is None: break
        print(f"{x['k']}: EUR {old:,.0f} -> {x['p']:,} (base {x['b']:,} -> {x['nb']:,})"); n += 1
        row[32] = (row[32] or '') + f" [{day}, proposal accepted by the user: condition 2 at 70,000 km EUR {x['p']:,} (was EUR {old:,.0f}), from EU asking prices; base value {x['b']:,} -> {x['nb']:,}.]"
        row[4] = x['nb']; h = h[:p] + json.dumps(row, ensure_ascii=False, separators=(',', ':')) + h[q:]
        t['b'], t['cf'], t['mf'] = x['nb'], x['cf'], x['mf']; H = H.replace(f"{x['k']}|{x['b']}\"", f"{x['k']}|{x['nb']}\"")
        R[x['r']]['resolved'] = f"accepted value EUR {x['p']:,} applied ({day})"
    print(n, 'applied' if not dry else 'would be applied (dry run, nothing written)')
    if dry: return
    open(os.path.join(ROOT, 'index.html'), 'w').write(h); open(P('history.json'), 'w').write(H)
    json.dump(T, open(P('table.json'), 'w'), ensure_ascii=False, separators=(',', ':')); json.dump(R, open(P('remarks.json'), 'w'), ensure_ascii=False, indent=0, sort_keys=True)

if __name__ == '__main__': main(sys.argv[1:])
