"""Turn Z / Zenkai ability texts into rules: [{"c": [[atom, ...] (AND) , ...] (OR), "s": {"sa": 38, ...}}]."""
import re, json, sys

STAT = {('Strike', 'Attack'): 'sa', ('Blast', 'Attack'): 'ba', ('Strike', 'Defense'): 'sd', ('Blast', 'Defense'): 'bd'}

def stats_of(s):
    s = s.strip().rstrip('.')
    if 'Health' in s: return ['hp']
    parts = [p.strip() for p in s.split('&')]
    out = []
    if len(parts) == 1:
        t, n = parts[0].split()
        return [STAT[(t, n)]]
    a, b = parts
    aw, bw = a.split(), b.split()
    if len(aw) == 1: aw = [aw[0], bw[-1]]
    if len(bw) == 1: bw = [aw[0], bw[0]]
    return [STAT[tuple(aw)], STAT[tuple(bw)]]

def atom(s):
    s = s.strip().strip('"').strip()
    m = re.match(r'\[(RED|YEL|PUR|GRN|BLU|LGT|DRK)\]$', s)
    if m: return ['el', m.group(1)]
    m = re.match(r'\[Epi\](.+)', s)
    if m: return ['ep', m.group(1).strip()]
    m = re.match(r'(Tag|Element|Episode|Character): (.+)', s)
    if m:
        k = {'Tag': 'tag', 'Element': 'el', 'Episode': 'ep', 'Character': 'tag'}[m.group(1)]
        return [k, m.group(2).strip()]
    return ['tag', s]

def cond_short(c):
    if ' & ' in c:
        return [[atom(x) for x in c.split(' & ')]]
    return [[atom(x)] for x in re.split(r',\s*or\s+|,\s*|\s+or\s+', c) if x.strip()]

def cond_long(c):
    c = c.strip()
    m = re.match(r'characters that are both (".*?") and (".*?")$', c)
    if m: return [[atom(m.group(1)), atom(m.group(2))]]
    return [[atom(x)] for x in re.findall(r'"[^"]+"', c)]

def parse(text):
    if not text: return [], []
    rules, skipped = [], []
    t = text.replace('\r', '')
    if t.startswith('If ') or '\nIf ' in t:
        for blk in re.split(r'\n\s*\n', t):
            lines = [l for l in blk.split('\n') if l.strip()]
            if not lines or not lines[0].startswith('If '): skipped.append(blk); continue
            st = {}
            for l in lines[1:]:
                m = re.match(r'・Base (.+?) \+(\d+)%', l)
                if m:
                    for k in stats_of(m.group(1)): st[k] = st.get(k, 0) + int(m.group(2))
                else: skipped.append(l)
            rules.append({'c': cond_short(lines[0][3:]), 's': st})
        return rules, skipped
    m = re.match(r'Increases the following stats of (.*?) during battle:\n(.*)', t, re.S)
    if m:
        st = {}
        for l in m.group(2).split('\n'):
            mm = re.match(r'\+(\d+)% to (?:max )?base (.+?)\.?$', l.strip())
            if mm:
                for k in stats_of(mm.group(2)): st[k] = st.get(k, 0) + int(mm.group(1))
            elif l.strip(): skipped.append(l)
        return [{'c': cond_long(m.group(1)), 's': st}], skipped
    body = re.sub(r'\s*during battle\.?\s*$', '', t.strip())
    for cl in re.split(r' and (?=\+\d+%)', body):
        mm = re.match(r'\+(\d+)% to (.*?) (?:max )?base (.+)$', cl.strip())
        if not mm or 'damage' in cl: skipped.append(cl); continue
        rules.append({'c': cond_long(mm.group(2)), 's': {k: int(mm.group(1)) for k in stats_of(mm.group(3))}})
    return rules, skipped

if __name__ == '__main__':
    path = sys.argv[1]
    d = json.load(open(path, encoding='utf8'))
    bad = 0
    for c in d['chars']:
        for k in ('z', 'zen'):
            r, sk = parse(c.get(k))
            c[k + 'r'] = r
            if c.get(k) and (not r or any(not x['s'] for x in r)):
                bad += 1; print('UNPARSED', c['n'], k, repr(c[k])[:200])
            for s in sk:
                if 'damage' not in s and 'Damage Guard' not in s: print('skip', c['n'], k, s[:120])
    json.dump(d, open(path, 'w', encoding='utf8'), ensure_ascii=False, separators=(',', ':'))
    print('bad', bad)
