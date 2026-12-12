"""Gera android/MontadorDBL.apk sem Gradle: aapt2 + javac + d8 + zipalign + apksigner.

Uso: python android/compilar.py
Precisa da pasta de ferramentas (Java 17 + Android SDK) ao lado do repositório:
  ../ferramentas-android/jdk-17*/  e  ../ferramentas-android/sdk/{platforms/android-34,build-tools/34.0.0}
A chave de assinatura fica em android/assinatura/ (fora do git). Guarde uma cópia:
sem ela, versões novas não instalam por cima da antiga.

Aumente VERSAO quando mudar o app (o catálogo não precisa: ele se atualiza sozinho).
"""
import glob, hashlib, json, os, shutil, subprocess, sys, zipfile

VERSAO = 1
NOME_VERSAO = '1.0'
MIN_SDK, ALVO_SDK = 24, 34

AQUI = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(AQUI)
FERR = os.path.join(os.path.dirname(REPO), 'ferramentas-android')
JDK = glob.glob(os.path.join(FERR, 'jdk-17*'))[0]
SDK = os.path.join(FERR, 'sdk')
BT = os.path.join(SDK, 'build-tools', '34.0.0')
ANDROID_JAR = os.path.join(SDK, 'platforms', 'android-34', 'android.jar')
BUILD = os.path.join(AQUI, 'build')
CHAVE = os.path.join(AQUI, 'assinatura', 'montadordbl.jks')
SENHA = 'montadordbl'  # chave só de assinatura do app, não é segredo de conta
SAIDA = os.path.join(AQUI, 'MontadorDBL.apk')

env = dict(os.environ, JAVA_HOME=JDK, PATH=os.path.join(JDK, 'bin') + os.pathsep + os.environ['PATH'])


def rodar(*cmd):
    r = subprocess.run([str(c) for c in cmd], env=env, capture_output=True, text=True)
    if r.returncode:
        print(r.stdout, r.stderr)
        sys.exit('falhou: ' + os.path.basename(str(cmd[0])))


def icones(res):
    from PIL import Image
    ico = Image.open(os.path.join(REPO, 'pc', 'icone.ico'))
    ico.size = (256, 256)
    ico = ico.convert('RGBA')
    for pasta, px in [('mdpi', 48), ('hdpi', 72), ('xhdpi', 96), ('xxhdpi', 144), ('xxxhdpi', 192)]:
        d = os.path.join(res, 'mipmap-' + pasta)
        os.makedirs(d, exist_ok=True)
        ico.resize((px, px), Image.LANCZOS).save(os.path.join(d, 'ic_launcher.png'))


def main():
    shutil.rmtree(BUILD, ignore_errors=True)
    res, gen, cls, dex = (os.path.join(BUILD, x) for x in ('res', 'gen', 'classes', 'dex'))
    for d in (res, gen, cls, dex):
        os.makedirs(d)
    icones(res)

    # 1. Recursos (ícone) e manifesto
    rodar(os.path.join(BT, 'aapt2.exe'), 'compile', '--dir', res, '-o', os.path.join(BUILD, 'res.zip'))
    base = os.path.join(BUILD, 'base.apk')
    rodar(os.path.join(BT, 'aapt2.exe'), 'link', '-o', base, '-I', ANDROID_JAR,
          '--manifest', os.path.join(AQUI, 'AndroidManifest.xml'), '--java', gen,
          '--min-sdk-version', MIN_SDK, '--target-sdk-version', ALVO_SDK,
          '--version-code', VERSAO, '--version-name', NOME_VERSAO, os.path.join(BUILD, 'res.zip'))

    # 2. Código Java
    pkg = os.path.join(gen, 'com', 'montadordbl', 'app')
    with open(os.path.join(pkg, 'BuildConfig.java'), 'w', encoding='utf8') as f:
        f.write('package com.montadordbl.app;\nfinal class BuildConfig { static final int VERSAO = %d; }\n' % VERSAO)
    fontes = glob.glob(os.path.join(AQUI, 'src', '**', '*.java'), recursive=True) + \
        glob.glob(os.path.join(gen, '**', '*.java'), recursive=True)
    rodar(os.path.join(JDK, 'bin', 'javac.exe'), '-encoding', 'UTF-8', '--release', '8',
          '-classpath', ANDROID_JAR, '-d', cls, *fontes)
    classes = glob.glob(os.path.join(cls, '**', '*.class'), recursive=True)
    rodar(os.path.join(BT, 'd8.bat'), '--release', '--min-api', MIN_SDK, '--lib', ANDROID_JAR,
          '--output', dex, *classes)

    # 3. Junta: dex + catálogo (assets) no apk base
    cru = os.path.join(BUILD, 'cru.apk')
    shutil.copy(base, cru)
    catalogo = os.path.join(REPO, 'catalogo')
    with open(os.path.join(catalogo, 'manifest.json'), encoding='utf8') as f:
        arquivos = list(json.load(f)['arquivos']) + ['manifest.json']
    with zipfile.ZipFile(cru, 'a', zipfile.ZIP_DEFLATED) as z:
        z.write(os.path.join(dex, 'classes.dex'), 'classes.dex')
        for a in arquivos:
            # imagens já são comprimidas: guardar sem compressão abre mais rápido
            modo = zipfile.ZIP_STORED if a.endswith('.webp') else zipfile.ZIP_DEFLATED
            z.write(os.path.join(catalogo, a), 'assets/catalogo/' + a, compress_type=modo)

    # 4. Alinha e assina
    alinhado = os.path.join(BUILD, 'alinhado.apk')
    rodar(os.path.join(BT, 'zipalign.exe'), '-f', '-p', '4', cru, alinhado)
    if not os.path.isfile(CHAVE):
        os.makedirs(os.path.dirname(CHAVE), exist_ok=True)
        rodar(os.path.join(JDK, 'bin', 'keytool.exe'), '-genkeypair', '-keystore', CHAVE, '-alias', 'montadordbl',
              '-keyalg', 'RSA', '-keysize', '2048', '-validity', '10000', '-storepass', SENHA, '-keypass', SENHA,
              '-dname', 'CN=Montador DBL')
    rodar(os.path.join(BT, 'apksigner.bat'), 'sign', '--ks', CHAVE, '--ks-pass', 'pass:' + SENHA,
          '--out', SAIDA, alinhado)
    rodar(os.path.join(BT, 'apksigner.bat'), 'verify', SAIDA)
    shutil.rmtree(BUILD, ignore_errors=True)

    with open(SAIDA, 'rb') as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    print('ok', SAIDA, os.path.getsize(SAIDA) // 1024, 'KB', 'versao', VERSAO, 'sha256', sha)


if __name__ == '__main__':
    main()
