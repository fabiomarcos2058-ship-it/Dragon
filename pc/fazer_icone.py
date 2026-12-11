"""Gera pc/icone.ico (Goku sobre fundo azul arredondado)."""
import os
from PIL import Image, ImageDraw
AQUI = os.path.dirname(os.path.abspath(__file__))
S = 256
fundo = Image.new('RGBA', (S, S), (0, 0, 0, 0))
grad = Image.new('RGBA', (S, S))
d = ImageDraw.Draw(grad)
for y in range(S):
    t = y / (S - 1)
    d.line([(0, y), (S, y)], fill=(int(30 + 10 * t), int(80 - 40 * t), int(220 - 90 * t), 255))
mask = Image.new('L', (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=52, fill=255)
fundo.paste(grad, (0, 0), mask)
goku = Image.open(os.path.join(AQUI, '..', 'app', 'img', 'c527.webp')).convert('RGBA')
goku.thumbnail((232, 232), Image.LANCZOS)
fundo.alpha_composite(goku, ((S - goku.width) // 2, (S - goku.height) // 2))
fundo.save(os.path.join(AQUI, 'icone.ico'), sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
fundo.save(os.path.join(AQUI, 'build', 'icone_preview.png'))
print('ok')
