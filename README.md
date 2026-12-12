# Montador de times DBL

App para Windows que ajuda a montar times de **Dragon Ball Legends**: time de 6, buffs das Habilidades Z e Zenkai, e os melhores equipamentos de cada personagem com imagem (Só Ouro ou Ouro + Despertados).

## Baixar

**[MontadorDBL.exe](https://github.com/fabiomarcos2058-ship-it/Dragon/raw/main/pc/MontadorDBL.exe)**: abra e ele se instala sozinho, criando um atalho na Área de Trabalho. Se o Windows mostrar "O Windows protegeu o computador", clique em *Mais informações* → *Executar assim mesmo*.

## Atualizações

- O catálogo se atualiza sozinho: ao abrir, o app baixa só os arquivos que mudaram e mostra as novidades numa faixa no topo.
- O app também se atualiza sozinho quando sai versão nova.
- Um robô (GitHub Actions) coleta personagens e equipamentos todo dia e publica se algo mudou.

## Pastas

| Pasta | O que tem |
|---|---|
| `fonte/` | a tela do app (HTML) |
| `catalogo/` | personagens, equipamentos e imagens, e o `manifest.json` com o sha256 de cada arquivo |
| `ferramentas/` | coletor (`scrape.py` → `zparse.py` → `montar_catalogo.py`) |
| `pc/` | o lançador do Windows (`MontadorDBL.cs`, `compilar.ps1`) |

Dados de [dblegends.net](https://dblegends.net) e [dblvault.com](https://dblvault.com). Projeto de fã, não oficial, sem ligação com a Bandai Namco.

## Celular (Android)

Baixe e instale o APK: https://github.com/fabiomarcos2058-ship-it/Dragon/raw/main/android/MontadorDBL.apk
(na primeira vez o Android pede para permitir instalar apps desta fonte).
O catálogo se atualiza sozinho ao abrir o app, igual ao do PC; quando sair APK novo, o app avisa.

Para gerar o APK: `python android/compilar.py` (usa Java 17 e o Android SDK na pasta
`ferramentas-android` ao lado do repositório). A chave de assinatura fica em `android/assinatura/`,
fora do git: guarde uma cópia, sem ela as próximas versões não instalam por cima.
