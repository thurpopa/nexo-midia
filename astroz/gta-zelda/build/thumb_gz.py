"""Thumb GTA 6 vs Zelda: frames reais (trailer oficial Nintendo + screenshot oficial Rockstar),
corte diagonal, texto curto com contorno grosso. Sem glow, sem fundo desfocado."""
import sys, math
from PIL import Image, ImageDraw, ImageFont, ImageEnhance, ImageFilter
import numpy as np

link_p, gta_p, out, texto = sys.argv[1], sys.argv[2], sys.argv[3], (sys.argv[4] if len(sys.argv) > 4 else "QUEM LEVA?")
W, H = 1280, 720
FONT = "/mnt/project-files/astroz/fonts/Anton-Regular.ttf"

def cover(img, w, h, cx, cy, zoom):
    iw, ih = img.size
    s = max(w / iw, h / ih) * zoom
    img = img.resize((int(iw * s), int(ih * s)), Image.LANCZOS)
    x = int(cx * img.width - w / 2); y = int(cy * img.height - h / 2)
    x = max(0, min(img.width - w, x)); y = max(0, min(img.height - h, y))
    return img.crop((x, y, x + w, y + h))

def pop(img, b=1.0, c=1.18, s=1.25):
    img = ImageEnhance.Brightness(img).enhance(b)
    img = ImageEnhance.Contrast(img).enhance(c)
    return ImageEnhance.Color(img).enhance(s)

link = pop(cover(Image.open(link_p).convert("RGB"), W, H, 0.53, 0.40, 1.55), b=1.55, c=1.25, s=1.3)
src = Image.open(gta_p).convert("RGB")
GX, GY, GH = [float(v) for v in (sys.argv[5] if len(sys.argv) > 5 else "0.69,0.39,0.50").split(",")]
pw = int(W * 0.60)
ch = int(src.height * GH); cw = int(ch * pw / H)
x0 = int(GX * src.width - cw / 2); y0 = int(GY * src.height - ch / 2)
x0 = max(0, min(src.width - cw, x0)); y0 = max(0, min(src.height - ch, y0))
panel = src.crop((x0, y0, x0 + cw, y0 + ch)).resize((pw, H), Image.LANCZOS)
gta = Image.new("RGB", (W, H)); gta.paste(panel, (W - pw, 0))
gta = pop(gta, b=1.05, c=1.15, s=1.2)

# Link ocupa a esquerda, GTA a direita, com corte diagonal
canvas = gta.copy()
mask = Image.new("L", (W, H), 0)
md = ImageDraw.Draw(mask)
xt, xb = int(W * 0.56), int(W * 0.46)
md.polygon([(0, 0), (xt, 0), (xb, H), (0, H)], fill=255)
link_shift = Image.new("RGB", (W, H)); link_shift.paste(link, (-int(W * 0.06), 0))
canvas.paste(link_shift, (0, 0), mask)
d = ImageDraw.Draw(canvas)
d.line([(xt, -10), (xb, H + 10)], fill="black", width=14)
d.line([(xt, -10), (xb, H + 10)], fill="white", width=5)

def texto_contorno(img, xy, txt, size, fill, stroke=10, ang=0, anchor="mm", box=None):
    f = ImageFont.truetype(FONT, size)
    tmp = Image.new("RGBA", (W * 2, H * 2), (0, 0, 0, 0))
    td = ImageDraw.Draw(tmp)
    if box:
        bb = td.textbbox((W, H), txt, font=f, anchor="mm")
        pad = int(size * 0.16)
        td.rectangle([bb[0] - pad, bb[1] - pad, bb[2] + pad, bb[3] + pad], fill=box, outline="black", width=6)
        td.text((W, H), txt, font=f, anchor="mm", fill=fill)
    else:
        td.text((W, H), txt, font=f, anchor="mm", fill=fill, stroke_width=stroke, stroke_fill="black")
    tmp = tmp.rotate(ang, resample=Image.BICUBIC, center=(W, H))
    img.paste(tmp, (xy[0] - W, xy[1] - H), tmp)

texto_contorno(canvas, (300, 92), "1998", 118, "white", ang=4, box=(220, 20, 20))
texto_contorno(canvas, (1040, 92), "GTA 6", 118, "white", ang=-3, box=(20, 20, 20))
texto_contorno(canvas, (640, 615), texto, 170, (255, 214, 0), stroke=12, ang=-2)

# grão leve, cara de print de vídeo e não de render
a = np.asarray(canvas).astype(np.int16)
a = np.clip(a + np.random.default_rng(7).normal(0, 4, a.shape), 0, 255).astype(np.uint8)
canvas = Image.fromarray(a)
canvas.save(out.replace(".jpg", ".png"))
canvas.save(out, quality=92)
print("ok", out)
