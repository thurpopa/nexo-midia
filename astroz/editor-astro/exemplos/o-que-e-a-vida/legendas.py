"""Gera overlay.ass (tempo do vídeo final) a partir da timeline do editor ASTRO:
legenda em português da Apollo 8 na abertura, título, e a etiqueta de fonte em cada respiro.
Uso: python legendas.py <trabalho>/timeline.json"""
import json
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
tl = json.load(open(sys.argv[1], encoding="utf-8"))
mont = json.load(open(os.path.join(AQUI, "montagem.json"), encoding="utf-8"))
resp = json.load(open(os.path.join(AQUI, "respiros.json"), encoding="utf-8"))


def ts(t):
    t = max(0.0, t)
    h, r = divmod(t, 3600)
    m, s = divmod(r, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


ini_plano = {}
for s in tl["segmentos"]:
    ini_plano.setdefault(s["plano"], s["ini"])

L = []


def ev(a, b, estilo, txt):
    L.append(f"Dialogue: 0,{ts(a)},{ts(b)},{estilo},,0,0,0,,{txt}")


# --- abertura: áudio real da Apollo 8 (trecho 1:03–1:26 do vídeo da NASA SVS); t = áudio - 63
A = 63.0
ev(0.15, 2.55, "Rotulo", r"{\fad(250,250)}24 DE DEZEMBRO DE 1968  ·  APOLLO 8, ÓRBITA DA LUA")
falas = [(65.6, 67.5, "ANDERS", "Meu Deus, olha aquilo ali!"),
         (68.0, 70.5, "ANDERS", "A Terra tá nascendo. Nossa, que lindo!"),
         (72.6, 74.5, "BORMAN", "Ei, não tira essa. Não tá no cronograma."),
         (78.7, 80.4, "ANDERS", "Tem filme colorido, Jim?"),
         (81.6, 82.7, "ANDERS", "Me passa um rolo colorido!"),
         (82.7, 84.4, "LOVELL", "Nossa, que demais!"),
         (84.7, 86.0, "ANDERS", "Rápido!")]
for a, b, quem, txt in falas:
    ev(a - A, b - A, "Legenda", r"{\fad(120,120)}{\c&H9AD7FF&\fs34}" + quem + r"{\r}\N" + txt)
ev(18.4, 23.0, "Fonte", r"{\fad(300,300)}A foto de verdade: AS08-14-2383 · NASA")
ev(0.15, 23.0, "Fonte2", r"{\fad(300,300)}Áudio original da Apollo 8 · visualização NASA SVS (2013)")

# --- título sobre o primeiro respiro (Saturn V)
idx_resp = []
for r in resp:
    k = next(i for i, p in enumerate(mont["planos"]) if p.get("pausa") and abs(p["t"] - r["t"]) < 1e-6
             and p.get("musica") == "sobe")
    idx_resp.append(k)
v0 = ini_plano[idx_resp[0]]
ev(v0 + 2.4, v0 + 7.6, "Titulo",
   r"{\fad(400,500)\fscx88\fscy88\t(0,5200,\fscx104\fscy104)}O QUE É A VIDA?")

# --- CTA dos comentários ("Me fala aí nos comentários")
k_cta = next(i for i, p in enumerate(mont["planos"]) if abs(p["t"] - 248.42) < 1e-6)
v = ini_plano[k_cta]
ev(v, v + 3.4, "CTA", r"{\fad(150,250)\fscx70\fscy70\t(0,180,\fscx100\fscy100)}  COMENTA AÍ: O QUE É A VIDA PRA VOCÊ?  ")

# --- etiqueta de fonte em cada respiro
for r, k in zip(resp, idx_resp):
    v = ini_plano[k]
    ev(v + 0.6, v + 4.6, "Rotulo", r"{\fad(300,400)}" + r["legenda"])

cab = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Legenda,Segoe UI Semibold,54,&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,0,0,0,0,100,100,0,0,1,3.5,1.5,2,160,160,70,1
Style: Rotulo,Segoe UI Black,34,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,2,0,1,2.5,1,1,70,70,60,1
Style: Fonte,Segoe UI Semibold,30,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,2.2,1,9,60,60,50,1
Style: Fonte2,Segoe UI Semibold,26,&H00DDDDDD,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,2,1,7,60,60,50,1
Style: CTA,Segoe UI Black,46,&H00FFFFFF,&H00FFFFFF,&H00952DFF,&H00952DFF,0,0,0,0,100,100,1,0,3,14,0,2,60,60,150,1
Style: Titulo,Segoe UI Black,150,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,0,0,0,0,100,100,4,0,1,6,4,5,60,60,60,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
with open(os.path.join(AQUI, "overlay.ass"), "w", encoding="utf-8-sig") as f:
    f.write(cab + "\n".join(L) + "\n")
print(f"{len(L)} eventos; respiros em", [round(ini_plano[k], 1) for k in idx_resp])
