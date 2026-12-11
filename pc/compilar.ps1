# Gera pc/MontadorDBL.exe (instalador + atualizador) com o catálogo atual embutido.
# Quando mudar o .exe (este código), aumente Versao em MontadorDBL.cs: quem já
# instalou recebe o .exe novo sozinho. Mudanças só no catálogo não precisam disto.
param([string]$Repo = (Get-Content "$PSScriptRoot\repo.txt" -ErrorAction SilentlyContinue))
$ErrorActionPreference = 'Stop'
$raiz = Split-Path $PSScriptRoot
Set-Location $raiz
if (-not $Repo) { $Repo = '__REPO__' }

python ferramentas/montar_catalogo.py
if ($LASTEXITCODE) { throw 'montar_catalogo.py falhou' }

$build = Join-Path $PSScriptRoot 'build'
New-Item -ItemType Directory -Force $build | Out-Null
$zip = Join-Path $build 'catalogo.zip'
if (Test-Path $zip) { Remove-Item $zip }
python -c "import zipfile,os,sys;z=zipfile.ZipFile(sys.argv[2],'w',zipfile.ZIP_DEFLATED);[z.write(os.path.join(b,f),os.path.relpath(os.path.join(b,f),sys.argv[1]).replace(os.sep,'/')) for b,_,fs in os.walk(sys.argv[1]) for f in fs if f not in ('data.json','aviso.js')];z.close()" catalogo $zip
if ($LASTEXITCODE) { throw 'zip falhou' }

$cs = Join-Path $build 'MontadorDBL.cs'
(Get-Content pc\MontadorDBL.cs -Raw -Encoding UTF8).Replace('__REPO__', $Repo) | Set-Content $cs -Encoding UTF8
$fw = 'C:\Windows\Microsoft.NET\Framework64\v4.0.30319'
& "$fw\csc.exe" /nologo /target:winexe /optimize+ /out:pc\MontadorDBL.exe /win32icon:pc\icone.ico `
  /resource:"$zip,catalogo.zip" `
  /reference:System.Windows.Forms.dll /reference:System.Drawing.dll /reference:System.Web.Extensions.dll `
  /reference:"$fw\System.IO.Compression.dll" /reference:"$fw\System.IO.Compression.FileSystem.dll" `
  $cs
if ($LASTEXITCODE) { throw 'csc falhou' }

# O manifest guarda o sha256 do .exe novo (para a autoatualização).
python ferramentas/montar_catalogo.py
Get-Item pc\MontadorDBL.exe | Select-Object Name, Length
"Repositorio: $Repo"
