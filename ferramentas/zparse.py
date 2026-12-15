"""Turn Z / Zenkai ability texts into rules: [{"c": [[atom, ...] (AND) , ...] (OR), "s": {"sa": 38, ...}}]."""
import re, json, sys

STAT = {('Strike', 'Attack'): 'sa', ('Blast', 'Attack'): 'ba', ('Strike', 'Defense'): 'sd', ('Blast', 'Defense'): 'bd'}

def stats_of(s):
    try: return _stats_of(s)
    except (ValueError, KeyError): return []  # formato desconhecido: ignora a linha

def _stats_of(s):
    s = re.sub(r'\b(Attack|Defense) and (Attack|Defense)\b', r'\1 & \2', s.strip().rstrip('.'))  # "Attack and Defense" = "Attack & Defense"
    if re.search(r'health', s, re.I) and '&' not in s: return ['hp']
    parts = [re.sub(r'\b(base|max)\b', '', p, flags=re.I).split() for p in s.split('&')]
    parts = [p for p in parts if p]
    out = []
    for i, w in enumerate(parts):
        if len(w) == 1:  # "Strike Attack & Defense" / "Strike & Blast Attack"
            outro = parts[i - 1] if i else parts[i + 1] if i + 1 < len(parts) else w
            w = [outro[0], w[0]] if w[0] in ('Attack', 'Defense') else [w[0], outro[-1]]
        if len(w) == 1 and re.match(r'health', w[0], re.I): out.append('hp'); continue
        k = STAT.get(tuple(w[-2:]))
        if k: out.append(k)  # partes como "Critical" ficam de fora
    return out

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
                m = re.match(r'・(?:Max )?[Bb]ase (.+?) \+(\d+)%', l)
                if m:
                    for k in stats_of(m.group(1)): st[k] = st.get(k, 0) + int(m.group(2))
                else: skipped.append(l)
            if st: rules.append({'c': cond_short(lines[0][3:]), 's': st})  # blocos só de dano (sem status base) ficam de fora
        return rules, skipped
    m = re.match(r'Increases the following stat(?:us)?(?:es|s) (?:of (.*?) )?during battle:\s*\n(.*)', t, re.S)
    if m:
        st, quem, corpo = {}, m.group(1), m.group(2)
        cond = None
        if '[Targets]' in corpo:  # cada linha de alvo: todas as condições juntas (E); linhas diferentes: OU
            corpo, alvos = corpo.split('[Targets]', 1)
            cond = [[atom(x) for x in re.findall(r'"[^"]+"', l)] for l in alvos.split('\n') if '"' in l]
        for l in corpo.split('\n'):
            mm = re.match(r'\+(\d+)% to (?:max )?base (.+?)\.?$', l.strip())
            if mm:
                for k in stats_of(mm.group(2)): st[k] = st.get(k, 0) + int(mm.group(1))
            elif l.strip(): skipped.append(l)
        return ([{'c': cond or cond_long(quem or ''), 's': st}] if st else []), skipped
    body = re.sub(r'\s*during battle\.?\s*$', '', t.strip())
    for cl in re.split(r',?\s+and\s+(?=\+\d+%)|,\s*(?=\+\d+%)', body):
        mm = re.match(r'\+(\d+)% to (.*?) (?:max )?base (.+)$', cl.strip())
        if not mm or 'damage' in cl: skipped.append(cl); continue
        st = {k: int(mm.group(1)) for k in stats_of(mm.group(3))}
        if st: rules.append({'c': cond_long(mm.group(2)), 's': st})
        else: skipped.append(cl)
    return rules, skipped

if __name__ == '__main__':
    path = sys.argv[1]
    d = json.load(open(path, encoding='utf8'))
    bad = 0
    for c in d['chars']:
        for k in ('z', 'zen'):
            r, sk = parse(c.get(k))
            c[k + 'r'] = r
            if c.get(k) and not r and re.search(r'[Bb]ase (Strike|Blast|Health)', c[k]):
                bad += 1; print('UNPARSED', c['n'], k, repr(c[k])[:200])
            for s in sk:
                if not re.search(r'damage|Damage Guard|Ki Recovery|Critical|recover', s, re.I): print('skip', c['n'], k, s[:120])
    json.dump(d, open(path, 'w', encoding='utf8'), ensure_ascii=False, separators=(',', ':'))
    print('bad', bad)
