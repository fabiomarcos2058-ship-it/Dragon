"""Uso: python scrape.py catalogo [times]   ex.: universe-rep:56,god-ki:40 (time no dblvault:id da tag no dblegends)
Depois: python zparse.py catalogo/data.json  e  python montar_catalogo.py
Com DBL_CACHE=1 guarda as páginas em ferramentas/cache (só para testes locais).
Se alguma página falhar, sai com erro e não escreve nada.
Build the DBL team-helper library: characters of the teams plus every Ultra and Legends Limited, vault equipment picks, equipment details, images."""
import re, json, html, os, sys, urllib.request, time
from concurrent.futures import ThreadPoolExecutor

SCR = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1]  # app folder
IMG = os.path.join(OUT, 'img')
os.makedirs(IMG, exist_ok=True)
UA = {'User-Agent': 'Mozilla/5.0 (team-helper personal use)'}

CACHE = os.path.join(SCR, 'cache') if os.environ.get('DBL_CACHE') else None
if CACHE: os.makedirs(CACHE, exist_ok=True)
FALHAS = []
def get(url, binary=False):
    cf = CACHE and os.path.join(CACHE, re.sub(r'\W', '_', url.split('//')[1]))
    if cf and not binary and os.path.exists(cf):
        return open(cf, encoding='utf8').read()
    err = None
    if 'dblvault.com' in url:
        time.sleep(1.2)  # o dblvault limita acessos seguidos
    for i in range(6):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40).read()
            if binary: return r
            s = r.decode('utf8')
            if cf: open(cf, 'w', encoding='utf8').write(s)
            return s
        except Exception as e:
            err = e
            espera = 2 + i * 2
            if getattr(e, 'code', None) == 429:  # pediu para esperar
                ra = e.headers.get('Retry-After') if getattr(e, 'headers', None) else None
                espera = int(ra) if ra and ra.isdigit() else 15 * (i + 1)
            time.sleep(min(espera, 120))
    print('FAIL', url, err); FALHAS.append(url); return None

def jscript(page, sid):
    m = re.search(r'<script id="%s"\s+type="application/json">(.*?)</script>' % sid, page, re.S)
    return json.loads(m.group(1)) if m else None

# Times do catálogo: slug no dblvault, id da tag no dblegends. Para adicionar um time, inclua aqui.
TIMES_PADRAO = 'universe-rep:56,god-ki:40,gt:32,hybrid-saiyan:8,son-family:1,vegeta-clan:2'
TEAMS = [(t.split(':')[0], int(t.split(':')[1])) for t in (sys.argv[2] if len(sys.argv) > 2 else TIMES_PADRAO).split(',')]

# ---------- all characters ----------
ch = get('https://dblegends.net/characters')
tagmap = {}
for m in re.finditer(r'\[(\d+),"((?:[^"\\]|\\.)*)","Tags"\]', ch):
    tagmap[int(m.group(1))] = json.loads('"%s"' % m.group(2))
allc = []
for m in re.finditer(r'<a href="character/(\d+)" class="chara-list[^"]*"([^>]*)><div title="([^"]+)">(.*?)</a>', ch, re.S):
    attrs = dict(re.findall(r'data-([\w-]+)="([^"]*)"', m.group(2)))
    icons = re.findall(r'src="/assets/card_icons/([^"]+)"', m.group(4))
    allc.append(dict(id=int(m.group(1)), code=m.group(3), name=html.unescape(attrs.get('charaname', '')),
                     form=html.unescape(attrs.get('charaformname', '')), el=attrs.get('element'),
                     rar=attrs.get('rarity'), zk=attrs.get('zenkai') == '1', ll=attrs.get('lf') == '1',
                     tags=[int(t) for t in attrs.get('tags', '').split()], icon=icons[0] if icons else None))
print('characters', len(allc), 'tags', len(tagmap))
# nomes das tags no jogo em português (Brasil), pelo mesmo número
tpt = {}
chpt = get('https://pt-br.dblegends.net/characters') or ''
# nomes dos personagens no jogo em português (Brasil), pelo mesmo id
npt = {}
for m in re.finditer(r'<a href="character/(\d+)" class="chara-list[^"]*"([^>]*)>', chpt):
    nome = html.unescape(dict(re.findall(r'data-([\w-]+)="([^"]*)"', m.group(2))).get('charaname', ''))
    if nome: npt[int(m.group(1))] = nome
if len(npt) < len(allc) * 0.9: FALHAS.append('nomes pt-br incompletos')
for m in re.finditer(r'\[(\d+),"((?:[^"\\]|\\.)*)","Tags"\]', chpt):
    if int(m.group(1)) in tagmap: tpt[tagmap[int(m.group(1))]] = json.loads('"%s"' % m.group(2))
if len(tpt) < len(tagmap) * 0.9: FALHAS.append('tags pt-br incompletas')

# ---------- vault team ----------
def vault_team(team):
    p = get('https://dblvault.com/teams/' + team)
    order, sec = [], ''
    for m in re.finditer(r'<h3[^>]*>(.*?)</h3>|data-char-id="(\d+)"[^>]*>(?:(?!data-char-id).)*?character_images/([\w-]+)\.webp', p, re.S):
        if m.group(1):
            sec = re.sub('<[^>]+>', '', m.group(1)).strip()
        else:
            order.append((sec, int(m.group(2)), m.group(3)))
    return order

def vault_char(team, vid):
    p = get('https://dblvault.com/teams/%s/%d' % (team, vid))
    if not p: return dict(must=[], pick=[], extra=[])  # a falha já foi anotada: a coleta será recusada no fim
    secs, cur = [], None
    for m in re.finditer(r'<h[234][^>]*>(.*?)</h[234]>|<img[^>]*src="https://images\.dblvault\.com/equipment_images/\d+\.webp"[^>]*>|<textarea[^>]*>(.*?)</textarea>', p, re.S):
        if m.group(1) is not None:
            cur = {'h': html.unescape(re.sub('<[^>]+>', '', m.group(1)).strip()), 'eq': []}; secs.append(cur)
        elif m.group(2) is not None:
            if cur is not None and cur['eq'] and m.group(2).strip():
                cur['eq'][-1]['note'] = html.unescape(m.group(2).strip())
        else:
            alt = html.unescape(re.search(r'alt="([^"]*)"', m.group(0)).group(1))
            if cur is not None: cur['eq'].append({'n': alt})
    must, pick, extra = [], [], []
    for s in secs:
        if s['h'].upper() == 'MUST USE': must = s['eq']
        elif s['h'].startswith('Best to Worst'): pick = s['eq']
        elif s['h'].startswith('Note Worthy'): extra = s['eq']
    return dict(must=must, pick=pick, extra=extra)

# vt[code][time] = {role, rec}
vt, jobs_v = {}, []
for slug, _tag in TEAMS:
    seen = {}
    for sec, vid, code in vault_team(slug):
        if sec.upper().startswith('NOTES'): sec = 'Escolhas'
        if code not in seen:
            seen[code] = vid
            vt.setdefault(code, {})[slug] = {'role': sec}
    print('vault team', slug, len(seen))
    jobs_v += [(slug, code, vid) for code, vid in seen.items()]
with ThreadPoolExecutor(1) as ex:  # um por vez: o dblvault limita acessos
    for (slug, code, _), rec in zip(jobs_v, ex.map(lambda j: vault_char(j[0], j[2]), jobs_v)):
        vt[code][slug]['rec'] = rec

# ---------- character details ----------
bycode = {c['code']: c for c in allc}
team_tags = {tag for _, tag in TEAMS}
# também todos os Ultra e Legends Limited do jogo (LL antigos têm a marca lf; os novos são raridade LEGEND)
def topo(c): return c['ll'] or c['rar'] in ('ULTRA', 'LEGEND')
want = [c for c in allc if team_tags & set(c['tags']) or c['code'] in vt or topo(c)]
print('Ultra e LL', sum(map(topo, allc)), 'fora dos times', sum(1 for c in want if topo(c) and not team_tags & set(c['tags']) and c['code'] not in vt))
print('library chars', len(want))

def clean(t):
    t = re.sub(r'\{\{ICN:ChaTag\}\}', '', t)
    t = re.sub(r'\{\{ICN:(\w+)\}\}', r'[\1]', t)
    return t.replace('\r\n', '\n').strip()

def detail(c):
    p = get('https://dblegends.net/character/%d' % c['id'])
    if not p: return c
    ab = jscript(p, 'ab') or {}
    tr = jscript(p, 'tr') or {}
    z = {v[0]: clean(v[1]) for k, v in ab.items() if re.match(r'(Z Ability|Zenkai Ability) ', v[0])}
    zkeys = sorted([k for k in z if k.startswith('Zenkai')], key=lambda k: len(k.split()[-1]) * 10 + ['I','II','III','IV','V','VI','VII'].index(k.split()[-1]) if k.split()[-1] in ['I','II','III','IV','V','VI','VII'] else 0)
    c['z'] = z.get('Z Ability IV') or z.get('Z Ability III')
    c['zen'] = z[zkeys[-1]] if zkeys else None
    c['tagn'] = [v[0] for v in tr.values() if v[0]]
    # mesmas tags em português (Brasil), pelo mesmo número: vira o dicionário inglês → jogo em português
    ppt = get('https://pt-br.dblegends.net/character/%d' % c['id'])
    trpt = (jscript(ppt, 'tr') or {}) if ppt else {}
    c['_tpt'] = {v[0]: trpt[k][0] for k, v in tr.items() if v[0] and k in trpt and trpt[k][0]}
    # equipamentos que ele pode usar (o site confere as condições de cada um)
    m = re.search(r'<script id="eq"[^>]*>(.*?)</script>', p, re.S)
    try: c['_usa'] = {e[0] for e in json.loads(m.group(1))} if m else set()
    except ValueError: c['_usa'] = set()
    return c

with ThreadPoolExecutor(4) as ex:
    want = list(ex.map(detail, want))

# ---------- guias de outros times do dblvault: só para quem não está nos guias acima ----------
GUIAS_EXTRA = ('fusion-warrior,saiyan,sagas-from-the-movies,future,lineage-of-evil,majin-buu-saga-z,powerful-opponent,'
               'regeneration,frieza-force,android,saiyan-saga-z,daima,dragon-ball,game-originals,super-warrior').split(',')
slug_tag = {re.sub(r'[^a-z0-9]+', '-', v.lower()).strip('-'): v for v in tagmap.values()}
slug_tag.update({'dragon-ball': 'Dragon Ball Saga', 'game-originals': 'Game Originals', 'majin-buu-saga-z': 'Majin Buu Saga (Z)',
                 'sagas-from-the-movies': 'Sagas From the Movies', 'saiyan-saga-z': 'Saiyan Saga (Z)'})  # episódios, não tags
semguia = {c['code'] for c in want} - set(vt)
xg, jobs_x = {}, []
for slug in GUIAS_EXTRA:
    if slug in dict(TEAMS): continue
    for sec, vid, code in vault_team(slug):
        if code in semguia and code not in xg:
            xg[code] = {'t': slug_tag.get(slug, slug), 'role': 'Escolhas' if sec.upper().startswith('NOTES') else sec}
            jobs_x.append((slug, code, vid))
with ThreadPoolExecutor(1) as ex:
    for (slug, code, _), rec in zip(jobs_x, ex.map(lambda j: vault_char(j[0], j[2]), jobs_x)):
        xg[code]['rec'] = rec
print('guias extra', len(xg))

# ---------- equipment ----------
eqh = get('https://dblegends.net/equipment')
eqlist = []
for m in re.finditer(r'<a href="/equip/(\d+)" class="eqc"[^>]*title="([^"]*)">\s*<span class="eqx-thumb"><img class="eqx-art" src="assets/equips/(\w+)\.webp"[^>]*/><span class="eqx-frame (\w+)"', eqh):
    eqlist.append(dict(id=int(m.group(1)), n=html.unescape(m.group(2)), icon=m.group(3), fr=m.group(4)))
print('equipment list', len(eqlist))
# nomes oficiais em português (Brasil), como aparecem no jogo
eqpt = {}
for m in re.finditer(r'<a href="/equip/(\d+)" class="eqc"[^>]*title="([^"]*)"', get('https://pt-br.dblegends.net/equipment') or ''):
    eqpt[int(m.group(1))] = html.unescape(m.group(2))
print('equipment pt-br', len(eqpt))
if len(eqpt) < len(eqlist) * 0.9: FALHAS.append('lista pt-br de equipamentos incompleta')

def find_eq(name):
    aw = name.startswith('[Awakened] ')
    n = name.replace('[Awakened] ', '')
    cands = [e for e in eqlist if e['n'] == n]
    if aw:
        cands = [e for e in cands if 'awaken' in e['fr']] or cands
    else:
        cands = [e for e in cands if 'awaken' not in e['fr']] or cands
    cands.sort(key=lambda e: e['id'] >= 70000)  # prefer non-ToP
    return cands[0] if cands else None

names = set()
for por_time in vt.values():
    for v in por_time.values():
        for k in ('must', 'pick', 'extra'):
            for e in v['rec'][k]: names.add(e['n'])
for v in xg.values():
    for k in ('must', 'pick', 'extra'):
        for e in v['rec'][k]: names.add(e['n'])

def obter(p, txt):
    """Onde obter: fontes do equipamento (troca, evento, PvP...)."""
    get_ = []
    for a in re.finditer(r'<article class="obt-c (s-\w+)" data-k="([^"]*)">(.*?)</article>', p, re.S):
        st, kind, b = a.groups()
        nm = re.search(r'class="obt-nm"[^>]*>(.*?)</a>', b, re.S)
        ln = re.findall(r'<p class="obt-ln"[^>]*>(.*?)</p>', b, re.S)
        tm = re.findall(r'<time[^>]*>(.*?)</time>', b, re.S)
        g = dict(st=st[2:], k=html.unescape(kind), n=txt(nm.group(1)) if nm else '', ln=txt(ln[0]) if ln else '', t=txt(tm[-1]) if tm else '')
        ev = re.search(r'class="obt-nm" href="/event/(\d+)"', b)
        if ev: g['ev'] = int(ev.group(1))
        sh = re.search(r'class="obt-nm" href="/shops/(\d+)"', b)
        if sh: g['sh'] = int(sh.group(1))
        ms = re.search(r'class="obt-nm" href="/mission/(\d+)"', b)
        if ms: g['ms'] = int(ms.group(1))
        fim = re.search(r'data-e="([1-9]\d*)"', b)  # quando acaba (epoch): o app confere na hora
        if fim: g['e'] = int(fim.group(1))
        # fases onde cai e a chance de cair em cada uma
        stg = re.findall(r'<li><span>(.*?)</span><span><b>(.*?)</b>', b, re.S)
        if stg: g['stg'] = [[txt(a), txt(c)] for a, c in stg]
        get_.append(g)
    return get_

def receita(p, txt):
    """Receita do despertar: Memória do equipamento + fragmentos + Zeni."""
    aw = re.search(r'<article class="eqd-cc aw">(.*?)</article>', p, re.S)
    if not aw: return {}
    its = []
    for it in re.finditer(r'class="eqd-it"[^>]*title="([^"]*)"[^>]*>\s*<img src="/assets/cmn_items/(\w+)\.webp"[^>]*>\s*<b>(.*?)</b>', aw.group(1), re.S):
        its.append(dict(n=html.unescape(it.group(1)), ic=it.group(2), q=txt(it.group(3)).replace('×', '').strip()))
    mem = re.search(r'<small>Memory</small><b>(.*?)</b>', aw.group(1), re.S)
    return {'awk': dict(mem=txt(mem.group(1)).replace('×', '').strip() if mem else '', its=its)}

def req_slots(p, txt):
    """Requisitos (quem pode equipar) e efeitos dos slots de uma página de equipamento."""
    req = re.search(r'class="eqd-req">(.*?)</section>', p, re.S)
    grps = re.findall(r'<div class="eqd-grp">(.*?)</div>', req.group(1), re.S) if req else []
    if req and not grps:
        grps = [req.group(1).split('eqd-aw')[0]]
    who = [[txt(c) for c in re.findall(r'class="eqd-chip[^"]*"[^>]*>(.*?)</a>', g, re.S)] for g in grps]
    slots = []
    for sm in re.finditer(r'<div class="eqd-slot" data-s="(\d)">(.*?)(?=<div class="eqd-slot"|</div>\s*<aside)', p, re.S):
        body = sm.group(2)
        opts = re.split(r'<div class="eqd-optc">', body)[1:] if 'eqd-optc' in body else [body]
        slots.append([[txt(x) for x in re.findall(r'<div class="eqd-etx">(.*?)</div>', o, re.S)] for o in opts])
    return who, slots

def eq_detail(e):
    p = get('https://dblegends.net/equip/%d' % e['id'])
    txt = lambda s: re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s))).replace(' %', '%').replace('% ~ ', '% ~ ').strip()
    d = dict(id=e['id'], n=e['n'], icon=e['icon'], fr=e['fr'])
    if eqpt.get(e['id']): d['pt'] = eqpt[e['id']]
    d['who'], d['slots'] = req_slots(p, txt)
    # textos oficiais do jogo em português (Brasil): só para mostrar; a lógica usa os em inglês
    ppt = get('https://pt-br.dblegends.net/equip/%d' % e['id'])
    if ppt:
        wpt, spt = req_slots(ppt, txt)
        forma = lambda sl: [[len(o) for o in x] for x in sl]
        if forma(spt) == forma(d['slots']) and [len(g) for g in wpt] == [len(g) for g in d['who']]:
            d['whopt'], d['slotspt'] = wpt, spt
    d['get'] = obter(p, txt)
    d.update(receita(p, txt))
    if ppt:  # nomes de eventos, moedas e fragmentos em português, na mesma ordem
        gpt = obter(ppt, txt)
        if [g['k'] for g in gpt] == [g['k'] for g in d['get']]:
            for g, gp in zip(d['get'], gpt):
                if gp['n']: g['np'] = gp['n']
                if gp['ln']: g['lp'] = gp['ln']
                if gp.get('stg') and len(gp['stg']) == len(g.get('stg', [])): g['sp'] = gp['stg']
        rpt = receita(ppt, txt)
        if 'awk' in d and 'awk' in rpt and len(rpt['awk']['its']) == len(d['awk']['its']):
            for it, ip in zip(d['awk']['its'], rpt['awk']['its']): it['np'] = ip['n']
    return d

eqs = {}
with ThreadPoolExecutor(4) as ex:
    found = {n: find_eq(n) for n in sorted(names)}
    for n, f in found.items():
        if not f: print('NO MATCH', n)
    res = list(ex.map(eq_detail, [f for f in found.values() if f]))
for n, d in zip([n for n, f in found.items() if f], res):
    eqs[n] = d
# gold (non-awakened) versions of awakened picks
base_ids = {}
for n, d in eqs.items():
    if 'awaken' in d['fr']:
        b = [e for e in eqlist if e['n'] == d['n'] and 'awaken' not in e['fr'] and e['id'] < 70000]
        if b: base_ids[n] = b[0]
with ThreadPoolExecutor(4) as ex:
    bres = list(ex.map(eq_detail, base_ids.values()))
for n, d in zip(base_ids, bres):
    eqs[n]['base'] = d

# ---------- sugestão do app para quem nenhum guia usa ----------
# Entre os equipamentos que ele pode usar, os que os guias mais indicam para os personagens mais parecidos com ele.
GEN = {'Male', 'Female', 'Other', 'SPARKING', 'EXTREME', 'ULTRA', 'HERO', 'LEGENDS LIMITED', 'RED', 'YEL', 'PUR', 'GRN', 'BLU', 'LGT', 'DRK'}
def estilo(c): return next((t for t in c.get('tagn', []) if t.endswith('Type')), '')
guiados = []
for c in want:
    for r in [v['rec'] for v in vt.get(c['code'], {}).values() if 'rec' in v] + ([xg[c['code']]['rec']] if c['code'] in xg else []):
        if r['must'] or r['pick']: guiados.append((c, r))
eid = {n: f['id'] for n, f in found.items() if f}
for c in want:
    if c['code'] in vt or c['code'] in xg or not c.get('_usa'): continue
    meus = set(c.get('tagn', [])) - GEN
    def sim(g): return len(meus & (set(g.get('tagn', [])) - GEN)) + (3 if estilo(g) == estilo(c) else 0)
    ordem = sorted(guiados, key=lambda x: -sim(x[0]))
    pts, quem = {}, {}
    for k, (g, r) in enumerate(ordem):
        perto = k < 12  # os 12 mais parecidos valem muito mais; os outros só desempatam e completam a lista
        lst = [(e, 3) for e in r['must']] + [(e, 2.5 - i * .4) for i, e in enumerate(r['pick'])] + [(e, .8) for e in r['extra']]
        for e, w in lst:
            n = e['n']
            if n in eqs and eid.get(n) in c['_usa']:
                pts[n] = pts.get(n, 0) + max(w, .5) * sim(g) * (1 if perto else .02)
                quem.setdefault(n, [])
                if g['id'] not in quem[n] and perto: quem[n].append(g['id'])
    def tipo(n): f = eqs[n]['fr']; return 'u' if 'unique' in f else 'g' if 'gold' in f else None
    ra = []
    for k in ('u', 'g'):  # 3 Únicos e 3 Ouro
        ra += [{'n': n, 'k': k, 'q': len(quem[n]), **({'ex': quem[n][0]} if quem[n] else {})}
               for n in sorted((n for n in pts if tipo(n) == k), key=lambda n: -pts[n])[:3]]
    if ra: c['ra'] = ra
print('sugestões do app', sum(1 for c in want if c.get('ra')), 'com 3+3:', sum(1 for c in want if len(c.get('ra', [])) == 6))

# ---------- fases dos eventos: número da fase e chefe, para achar no jogo ----------
FASES = {}
def fases(ev):
    """{nome da fase em PT: [número, chefe]} da página do evento."""
    if ev not in FASES:
        p = get('https://pt-br.dblegends.net/event/%d' % ev) or ''
        m = {}
        for st in re.finditer(r'<details class="stg"><summary><span class="stg-n">(\d+)</span><span class="stg-nm">(.*?)</span>(.*?)</details>', p, re.S):
            nomes = re.findall(r'class="card-header name"[^>]*>(.*?)</div>', st.group(3), re.S)
            nm = html.unescape(re.sub(r'<[^>]+>', '', st.group(2))).strip()
            info = [int(st.group(1)), html.unescape(nomes[-1]).strip() if nomes else '', nm]
            m.setdefault(nm, info)
            m.setdefault('#' + st.group(1), info)  # quando o equipamento só diz "Stage 3"
        FASES[ev] = m
    return FASES[ev]
def com_fases(d):
    for g in d.get('get', []):
        if g.get('ev') and g.get('sp'):
            f = fases(g['ev'])
            g['fs'] = []
            for nm, pc in g['sp']:
                num = re.fullmatch(r'Stage (\d+)', nm)
                i = f.get(nm) or (f.get('#' + num.group(1)) if num else None)
                g['fs'].append(dict(n=i[0], nm=i[2], boss=i[1], p=pc) if i else dict(n=None, nm=nm, boss='', p=pc))
for d in eqs.values():
    com_fases(d)
    if 'base' in d: com_fases(d['base'])
print('fases de eventos', len(FASES), sum(len(v) for v in FASES.values()))

# ---------- moeda de cada loja de troca (miniatura no "Onde pegar") ----------
MOEDAS = {}
def moeda(sh):
    if sh not in MOEDAS:
        p = get('https://dblegends.net/shops/%d' % sh) or ''
        m = re.search(r'<img src="/assets/(medals|cmn_items)/(\w+)\.webp"[^>]*title="[^"]*"', p)
        MOEDAS[sh] = m.groups() if m else None
    return MOEDAS[sh]
for d in list(eqs.values()) + [d['base'] for d in eqs.values() if 'base' in d]:
    for g in d.get('get', []):
        if g.get('sh') and moeda(g['sh']): g['mi'] = moeda(g['sh'])[1]
print('moedas de lojas', len(MOEDAS), sum(1 for v in MOEDAS.values() if v))

# ---------- banners (só do que ainda dá para pegar) ----------
def banner(cam):
    """Baixa o banner e devolve o nome dele; se o site não tiver, devolve None sem derrubar a coleta."""
    nome = cam.split('/')[-1]
    arq = os.path.join(IMG, 'b_%s.webp' % nome)
    if os.path.exists(arq): return nome
    for i in range(3):
        try:
            b = urllib.request.urlopen(urllib.request.Request('https://dblegends.net/assets/%s.webp' % cam, headers=UA), timeout=40).read()
            if b[:4] != b'RIFF': return None
            open(arq, 'wb').write(b)
            return nome
        except Exception as e:
            if getattr(e, 'code', None) == 404: return None
            time.sleep(2 + i * 2)
    return None
BANNERS = {}
def banner_de(g):
    if g.get('ev'): ch = 'events/story_event_%d' % g['ev']
    elif g.get('ms'): ch = 'missions/mission_elist_%d' % g['ms']
    elif g.get('sh'): ch = 'shop:%d' % g['sh']
    else: return None
    if ch not in BANNERS:
        if g.get('sh'):  # a loja tem o banner em português
            p = get('https://pt-br.dblegends.net/shops/%d' % g['sh']) or ''
            m = re.search(r'<img src="/assets/(shop/\w+)\.webp"', p)
            BANNERS[ch] = banner(m.group(1)) if m else None
        else: BANNERS[ch] = banner(ch)
    return BANNERS[ch]
for d in list(eqs.values()) + [d['base'] for d in eqs.values() if 'base' in d]:
    for g in d.get('get', []):
        if g['st'] != 'end' and banner_de(g): g['bn'] = banner_de(g)
print('banners', len(BANNERS), 'sem imagem:', [k for k, v in BANNERS.items() if not v])

# ---------- images ----------
jobs = []
for c in want:
    if c.get('icon'): jobs.append(('https://dblegends.net/assets/card_icons/' + c['icon'], os.path.join(IMG, 'c%d.webp' % c['id'])))
for d in list(eqs.values()) + [d['base'] for d in eqs.values() if 'base' in d]:
    jobs.append(('https://dblegends.net/assets/equips/%s.webp' % d['icon'], os.path.join(IMG, '%s.webp' % d['icon'])))
for d in eqs.values():
    for it in d.get('awk', {}).get('its', []):
        jobs.append(('https://dblegends.net/assets/cmn_items/%s.webp' % it['ic'], os.path.join(IMG, 'i_%s.webp' % it['ic'])))
for pasta, nome in [v for v in MOEDAS.values() if v]:
    jobs.append(('https://dblegends.net/assets/%s/%s.webp' % (pasta, nome), os.path.join(IMG, 'm_%s.webp' % nome)))
def dl(j):
    if os.path.exists(j[1]): return
    b = get(j[0], True)
    if b: open(j[1], 'wb').write(b)
with ThreadPoolExecutor(4) as ex: list(ex.map(dl, jobs))

# ---------- write ----------
if FALHAS or len(allc) < 500 or not eqlist:
    sys.exit('Coleta incompleta (%d falhas, %d personagens): nada foi escrito.' % (len(FALHAS), len(allc)))
for c in want: tpt.update(c.pop('_tpt', {})); c.pop('_usa', None)
lib = dict(
    tpt=tpt,
    teams=[dict(s=slug, n=tagmap.get(tag, slug), tag=tagmap.get(tag, slug)) for slug, tag in TEAMS],
    updated=time.strftime('%Y-%m-%d'),
    tags={str(k): v for k, v in tagmap.items()},
    chars=[dict(id=c['id'], code=c['code'], n=c['name'], np=npt.get(c['id'], c['name']), f=c['form'], el=c['el'], r=c['rar'], ll=c['ll'], zk=c['zk'],
                tags=c.get('tagn') or [tagmap.get(t, '') for t in c['tags'] if t in tagmap],
                z=c.get('z'), zen=c.get('zen'), vt=vt.get(c['code'], {}),
                **({'vx': xg[c['code']]} if c['code'] in xg else {}), **({'ra': c['ra']} if c.get('ra') else {})) for c in want],
    eq=eqs,
    index=[[c['id'], c['code'], c['name'], c['el'], npt.get(c['id'], c['name'])] for c in allc],
)
open(os.path.join(OUT, 'data.json'), 'w', encoding='utf8').write(json.dumps(lib, ensure_ascii=False, separators=(',', ':')))
print('wrote', len(lib['chars']), 'chars', len(eqs), 'equips', len(jobs), 'images')
