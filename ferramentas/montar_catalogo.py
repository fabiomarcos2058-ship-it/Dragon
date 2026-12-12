"""Monta catalogo/ para o app do PC a partir de fonte/index.html e catalogo/data.json.

Gera: catalogo/index.html (app local), catalogo/data.js, catalogo/manifest.json.
O manifest lista cada arquivo com seu sha256: o lançador baixa só o que mudou.
Só muda a versão quando algo mudou de verdade (a data de coleta sozinha não conta).
"""
import hashlib, json, os, re, sys, time

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
CAT = os.path.join(RAIZ, 'catalogo')
MAN = os.path.join(CAT, 'manifest.json')


def sha(caminho):
    return hashlib.sha256(open(caminho, 'rb').read()).hexdigest()


def escrever(caminho, texto):
    with open(caminho, 'w', encoding='utf8', newline='\n') as f:
        f.write(texto)


velho = json.load(open(MAN, encoding='utf8')) if os.path.exists(MAN) else {}

# ---------- dados ----------
dados = json.load(open(os.path.join(CAT, 'data.json'), encoding='utf8'))
sem_data = dict(dados); sem_data.pop('updated', None)
conteudo = hashlib.sha256(json.dumps(sem_data, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
if velho.get('conteudo') == conteudo and velho.get('data'):
    dados['updated'] = velho['data']  # nada novo: mantém a data antiga
# sort_keys: a ordem dos equipamentos muda a cada coleta; assim o arquivo só muda se o conteúdo mudar.
txt = json.dumps(dados, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
escrever(os.path.join(CAT, 'data.json'), txt)
escrever(os.path.join(CAT, 'data.js'), 'window.__DBL_DATA=' + txt.replace('</', '<\\/') + ';\n')

# ---------- imagens: remove as que ninguém usa ----------
usadas = {'c%d.webp' % c['id'] for c in dados['chars']}
for e in dados['eq'].values():
    usadas.add(e['icon'] + '.webp')
    if e.get('base'): usadas.add(e['base']['icon'] + '.webp')
    for it in e.get('awk', {}).get('its', []): usadas.add('i_%s.webp' % it['ic'])
    for x in [e] + ([e['base']] if e.get('base') else []):
        for g in x.get('get', []):
            if g.get('mi'): usadas.add('m_%s.webp' % g['mi'])  # moeda da loja de troca
            if g.get('bn'): usadas.add('b_%s.webp' % g['bn'])  # banner do evento, missão ou loja
pasta_img = os.path.join(CAT, 'img')
for f in os.listdir(pasta_img):
    if f not in usadas: os.remove(os.path.join(pasta_img, f))
faltando = [f for f in usadas if not os.path.exists(os.path.join(pasta_img, f))]
if faltando: sys.exit('Imagens faltando: %s' % faltando[:5])

# ---------- app local ----------
html = open(os.path.join(RAIZ, 'fonte', 'index.html'), encoding='utf8').read()
ALVO = "fetch('data.json').then(r=>r.json())"
if html.count(ALVO) != 1: sys.exit('Não achei o carregamento do data.json em fonte/index.html')
html = html.replace(ALVO, 'Promise.resolve(window.__DBL_DATA)')
cab = ('<script>window.claude=window.claude||{use:async()=>null};window.__DBL_LOCAL=true;</script>\n'
       '<script src="data.js"></script>\n<script src="aviso.js" onerror="0"></script>\n'
       '<style>#photoL{display:none!important}</style>\n')
html = html.replace('</head>', cab + '</head>', 1)
html = html.replace('Salvo neste aparelho', 'Salvo neste PC', 1)
escrever(os.path.join(CAT, 'index.html'), html)

# ---------- manifest ----------
arquivos = {}
for base, _, fs in os.walk(CAT):
    for f in fs:
        p = os.path.relpath(os.path.join(base, f), CAT).replace(os.sep, '/')
        if p in ('manifest.json', 'data.json', 'aviso.js'): continue  # data.json é só do site; aviso.js é do PC
        arquivos[p] = sha(os.path.join(base, f))
arquivos = dict(sorted(arquivos.items()))
versao = hashlib.sha256(json.dumps(arquivos, sort_keys=True).encode()).hexdigest()[:12]

exe = None
cs = open(os.path.join(RAIZ, 'pc', 'MontadorDBL.cs'), encoding='utf8').read()
exe_path = os.path.join(RAIZ, 'pc', 'MontadorDBL.exe')
if os.path.exists(exe_path):
    exe = {'versao': int(re.search(r'const string Versao = "(\d+)"', cs).group(1)), 'sha256': sha(exe_path)}
apk = None  # app de celular: android/compilar.py diz a versão
apk_path = os.path.join(RAIZ, 'android', 'MontadorDBL.apk')
if os.path.exists(apk_path):
    with open(os.path.join(RAIZ, 'android', 'compilar.py'), encoding='utf8') as f:
        apk = {'versao': int(re.search(r'^VERSAO = (\d+)', f.read(), re.M).group(1)), 'sha256': sha(apk_path)}

personagens = {c['code']: c['n'] for c in dados['chars']}
equips = sorted(dados['eq'])
if versao != velho.get('versao'):
    antigos = set(velho.get('personagens', {}))
    novos = [n for code, n in personagens.items() if code not in antigos] if antigos else []
    eq_novos = [n for n in equips if n not in set(velho.get('equips', []))] if velho else []
    partes = []
    if novos:
        partes.append('%d personage%s novo%s: %s' % (len(novos), 'ns' if len(novos) > 1 else 'm', 's' if len(novos) > 1 else '',
                                                    ', '.join(novos[:6]) + ('…' if len(novos) > 6 else '')))
    if eq_novos:
        partes.append('%d equipamento%s novo%s' % (len(eq_novos), 's' if len(eq_novos) > 1 else '', 's' if len(eq_novos) > 1 else ''))
    if not partes:
        partes.append('recomendações e textos revisados' if velho.get('conteudo') != conteudo else 'melhorias no app')
    novidades = 'Catálogo atualizado: ' + '; '.join(partes) + '.'
    if not velho: novidades = ''  # primeira versão: nada a anunciar
    gerado = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
else:
    novidades, gerado = velho.get('novidades', ''), velho.get('gerado')

man = dict(versao=versao, gerado=gerado, data=dados['updated'], conteudo=conteudo, novidades=novidades,
           exe=exe, apk=apk, arquivos=arquivos, personagens=personagens, equips=equips)
escrever(MAN, json.dumps(man, ensure_ascii=False, indent=1))
print('versao', versao, '(igual)' if versao == velho.get('versao') else '(nova)', '|', novidades, '|', len(arquivos), 'arquivos')
