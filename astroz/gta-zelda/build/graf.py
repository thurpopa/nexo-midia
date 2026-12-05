"""Cartões de dados (midia/graf) do vídeo GTA 6 vs Zelda. Visual próprio (não imita site nenhum):
fundo = frame oficial escurecido e desfocado, número grande em Anton, rótulo em Inter, fonte embaixo.
Uso: python3 graf.py PASTA_IMG PASTA_SAIDA"""
import os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageEnhance

IMG, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
W, H = 1920, 1080
ANTON = "/mnt/project-files/astroz/fonts/Anton-Regular.ttf"
INTER = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
INTER_R = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
GTA = (255, 79, 163); ZEL = (120, 220, 110); AZUL = (46, 168, 255); AMAR = (255, 214, 0); BR = (255, 255, 255); CINZA = (170, 170, 180)


def f(p, s): return ImageFont.truetype(p, s)


def fundo(nome, esc=0.22):
    if nome is None:
        return Image.new("RGB", (W, H), (8, 8, 12))
    im = Image.open(os.path.join(IMG, nome)).convert("RGB")
    r = max(W / im.width, H / im.height); im = im.resize((int(im.width * r) + 1, int(im.height * r) + 1))
    x, y = (im.width - W) // 2, (im.height - H) // 2
    im = im.crop((x, y, x + W, y + H)).filter(ImageFilter.GaussianBlur(18))
    return ImageEnhance.Brightness(im).enhance(esc)


def centro(d, xy, txt, ft, cor, anchor="mm"):
    d.text(xy, txt, font=ft, fill=cor, anchor=anchor)


def fonte_txt(d, txt):
    centro(d, (W // 2, H - 60), txt, f(INTER_R, 30), CINZA)


def salvar(im, nome): im.save(os.path.join(OUT, nome + ".png"))


def card_num(nome, bg, topo, num, sub, fonte, cor=BR, num_size=360):
    im = fundo(bg); d = ImageDraw.Draw(im)
    centro(d, (W // 2, 250), topo, f(INTER, 64), CINZA)
    centro(d, (W // 2, 560), num, f(ANTON, num_size), cor)
    centro(d, (W // 2, 850), sub, f(INTER, 60), BR)
    fonte_txt(d, fonte); salvar(im, nome)


def card_duplo(nome, bg, esq, dir_, meio, fonte, titulo=None):
    """esq/dir = (rótulo, número, cor, sub)"""
    im = fundo(bg); d = ImageDraw.Draw(im)
    if titulo:
        centro(d, (W // 2, 140), titulo, f(INTER, 62), BR)
    for (rot, num, cor, sub), cx in ((esq, W // 4 + 40), (dir_, 3 * W // 4 - 40)):
        centro(d, (cx, 300), rot, f(INTER, 56), cor)
        centro(d, (cx, 590), num, f(ANTON, 330), BR)
        if sub:
            centro(d, (cx, 850), sub, f(INTER_R, 44), CINZA)
    centro(d, (W // 2, 590), meio, f(ANTON, 110), AMAR)
    fonte_txt(d, fonte); salvar(im, nome)


def card_lista(nome, bg, titulo, linhas, fonte, destaque=None):
    """linhas = [(texto_esq, texto_dir, cor_dir)]"""
    im = fundo(bg); d = ImageDraw.Draw(im)
    centro(d, (W // 2, 150), titulo, f(INTER, 70), BR)
    y0 = 330; dy = min(150, 560 // max(1, len(linhas) - 1)) if len(linhas) > 1 else 0
    for k, (a, b, cor) in enumerate(linhas):
        y = y0 + k * dy
        if destaque == k:
            d.rounded_rectangle((260, y - 62, W - 260, y + 62), 22, fill=(30, 30, 40))
        d.text((320, y), a, font=f(INTER, 62), fill=BR, anchor="lm")
        d.text((W - 320, y), b, font=f(ANTON, 86), fill=cor, anchor="rm")
    fonte_txt(d, fonte); salvar(im, nome)


def card_barras(nome, bg, titulo, barras, fonte, maxv):
    """barras = [(rótulo, valor, cor, texto)]"""
    im = fundo(bg); d = ImageDraw.Draw(im)
    centro(d, (W // 2, 150), titulo, f(INTER, 70), BR)
    x0, x1 = 700, W - 200
    for k, (rot, v, cor, txt) in enumerate(barras):
        y = 360 + k * 210
        d.text((x0 - 40, y), rot, font=f(INTER, 54), fill=BR, anchor="rm")
        w = int((x1 - x0) * v / maxv)
        d.rounded_rectangle((x0, y - 55, x0 + w, y + 55), 18, fill=cor)
        d.text((x0 + w + 30, y), txt, font=f(ANTON, 96), fill=BR, anchor="lm")
    fonte_txt(d, fonte); salvar(im, nome)


def card_6em10(nome, bg):
    im = fundo(bg); d = ImageDraw.Draw(im)
    centro(d, (W // 2, 160), "NO DIA DO LANÇAMENTO, NOS EUA", f(INTER, 60), CINZA)
    for k in range(10):
        cx = 360 + k * 133; cor = GTA if k < 6 else (70, 70, 80)
        d.ellipse((cx - 40, 330, cx + 40, 410), fill=cor)
        d.rounded_rectangle((cx - 52, 430, cx + 52, 600), 40, fill=cor)
    centro(d, (W // 2, 760), "6 EM CADA 10", f(ANTON, 170), BR)
    centro(d, (W // 2, 900), "jogadores de PS5 jogaram GTA 6", f(INTER, 56), BR)
    fonte_txt(d, "Fonte: Circana"); salvar(im, nome)


def card_conta(nome, bg):
    im = fundo(bg); d = ImageDraw.Draw(im)
    centro(d, (W // 2, 170), "UMA CONTA, DUAS AVALIAÇÕES", f(INTER, 64), BR)
    for k, (jogo, nota, cor) in enumerate((("GTA 6", "0", (230, 60, 60)), ("ZELDA: OCARINA", "10", ZEL))):
        y = 430 + k * 260
        d.rounded_rectangle((360, y - 100, W - 360, y + 100), 26, fill=(22, 22, 30))
        d.text((430, y), jogo, font=f(INTER, 76), fill=BR, anchor="lm")
        d.text((W - 430, y), nota, font=f(ANTON, 150), fill=cor, anchor="rm")
    fonte_txt(d, "Relato: Dexerto, 21/11 (nota de usuário no Metacritic)"); salvar(im, nome)


def card_seta(nome, bg, topo, a, b, sub, fonte):
    im = fundo(bg); d = ImageDraw.Draw(im)
    centro(d, (W // 2, 240), topo, f(INTER, 64), CINZA)
    centro(d, (W // 2 - 380, 560), a, f(ANTON, 300), BR)
    centro(d, (W // 2, 560), "→", f(INTER, 200), AMAR)
    centro(d, (W // 2 + 380, 560), b, f(ANTON, 300), (230, 60, 60))
    centro(d, (W // 2, 860), sub, f(INTER, 56), BR)
    fonte_txt(d, fonte); salvar(im, nome)


Z = "zelda_link_bau.jpg"; G = "duo-close-vice-city.jpg"
card_num("g01_99_ocarina", Z, "OCARINA OF TIME · 1998", "99", "a maior nota do Metacritic por 28 anos", "Fonte: Metacritic", ZEL)
card_duplo("g02_99_99", G, ("GTA 6", "99", GTA, "2026"), ("OCARINA", "99", ZEL, "1998"), "=", "Fonte: Metacritic (crítica)")
card_num("g03_remake96", "zelda_epona.jpg", "OCARINA OF TIME · REMAKE SWITCH 2", "96", "42 críticas · 25 notas máximas", "Fonte: GamesRadar, 04/11", ZEL)
card_num("g04_379bi", "duo-carro-sorrindo.jpg", "GTA 6 · PRIMEIRO DIA", "US$ 3,79 BI", "em vendas em 24 horas", "Fonte: Game Developer, 20/11", AMAR, 250)
card_num("g05_325mi", "jason-lucia-carro-4k.jpg", "ANTES DE LANÇAR", "32,5 MI", "de cópias na pré-venda", "Fonte: Game Developer, 20/11", BR, 300)
card_6em10("g06_6em10", "lucia-carro-noite.jpg")
card_num("g07_8h30", "jason-moto-palmeiras.jpg", "TEMPO MÉDIO NO DIA 1", "8H30", "jogando GTA 6", "Fonte: Circana", AMAR, 340)
card_num("g08_user5", "jason-grade-policia-close.jpg", "GTA 6 · NOTA DOS JOGADORES", "5.0", "em menos de um dia", "Fonte: Metacritic, via Dexerto (21/11)", (230, 60, 60))
card_conta("g09_conta", "lucia-mirando-arma-close.jpg")
card_seta("g10_96a9", "zelda_link_bau.jpg", "OCARINA · NOTA DOS JOGADORES", "9.6", "9.0", "era a maior da história do site", "Fonte: Dexerto, 21/11")
card_barras("g11_fps", "zelda_ganon.jpg", "QUADROS POR SEGUNDO", [("Ocarina 1998", 20, (110, 110, 120), "20"), ("GTA 6 (console)", 30, GTA, "30"), ("Ocarina remake", 60, ZEL, "60")], "Fontes: Rockstar · GamesRadar", 60)
card_lista("g12_remakes", "zelda_ganon.jpg", "REMAKES INDICADOS A JOGO DO ANO", [("Final Fantasy 7 Remake · 2020", "PERDEU", (230, 60, 60)), ("Resident Evil 4 · 2023", "PERDEU", (230, 60, 60)), ("Zelda: Ocarina · 2026", "?", AMAR)], "The Game Awards", destaque=2)
card_barras("g13_voto", "jason-lucia-cobertura-armados-4k.jpg", "QUEM ESCOLHE O JOGO DO ANO", [("Júri de imprensa", 90, AZUL, "90%"), ("Público", 10, AMAR, "10%")], "Fonte: VGC, 17/11 · voto do público até 9/12", 100)
card_lista("g14_indicados", None, "JOGO DO ANO · THE GAME AWARDS", [("GTA 6", "", GTA), ("Zelda: Ocarina of Time", "", ZEL), ("007 First Light", "", BR), ("Control Resonant", "", BR), ("Phantom Blade Zero", "", BR), ("Resident Evil Requiem", "", BR)], "Fonte: VGC, 17/11")
card_duplo("g15_indicacoes", G, ("GTA 6", "8", GTA, "indicações"), ("ZELDA", "4", ZEL, "indicações"), "VS", "Fonte: VGC, 17/11")
print("ok", len(os.listdir(OUT)))
