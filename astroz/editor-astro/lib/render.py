"""Render de cada plano como clipe intermediário (1920x1080, 30 fps, h264 veryfast).

Imagens/memes/palavras: compostos quadro a quadro em Python (Pillow) com recorte em
coordenadas fracionárias (resize com box float), o que dá o push-in sub-pixel sem o
tremido do zoompan; os quadros vão por pipe para o ffmpeg.
Vídeos: o ffmpeg só decodifica; o movimento é o mesmo da imagem (classe Mov)."""
import hashlib
import json
import math
import os
import queue
import subprocess
import tempfile
import threading

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

from .util import FONTE_KW, FONTES_FALLBACK, FPS, H, W, run

X264 = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p",
        "-r", str(FPS), "-video_track_timescale", "15360"]


# ----------------------------------------------------------------------------- helpers
def ease_out(x):
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def colar(canvas, src, x, y, w, h, resample=Image.BICUBIC, alpha=1.0):
    """Cola `src` esticado no retângulo fracionário (x,y,w,h) da tela, só a parte visível."""
    sw, sh = src.size
    X0, Y0 = max(0, math.ceil(x - 1e-6)), max(0, math.ceil(y - 1e-6))
    X1, Y1 = min(W, math.floor(x + w + 1e-6)), min(H, math.floor(y + h + 1e-6))
    if X1 - X0 < 1 or Y1 - Y0 < 1 or w <= 0 or h <= 0:
        return
    sx, sy = sw / w, sh / h
    box = (max(0.0, (X0 - x) * sx), max(0.0, (Y0 - y) * sy),
           min(float(sw), (X1 - x) * sx), min(float(sh), (Y1 - y) * sy))
    if box[2] - box[0] <= 0 or box[3] - box[1] <= 0:
        return
    part = src.resize((X1 - X0, Y1 - Y0), resample, box=box)
    if part.mode == "RGBA":
        if alpha < 0.999:
            a = part.getchannel("A").point(lambda v: int(v * alpha))
            part.putalpha(a)
        canvas.paste(part, (X0, Y0), part)
    else:
        if alpha < 0.999:
            canvas.paste(Image.blend(canvas.crop((X0, Y0, X1, Y1)), part, alpha), (X0, Y0))
        else:
            canvas.paste(part, (X0, Y0))


def cor_rgb(c):
    c = str(c).lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def abrir_imagem(path):
    im = Image.open(path)
    im = ImageOps.exif_transpose(im)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        if im.getchannel("A").getextrema()[0] == 255:
            im = im.convert("RGB")
    else:
        im = im.convert("RGB")
    return im


def fundo_desfocado(im, escuro=0.62, raio=12):
    """Cópia da própria imagem ampliada para cobrir a tela, desfocada e escurecida (pequena)."""
    rgb = im.convert("RGB") if im.mode != "RGB" else im
    small = ImageOps.fit(rgb, (640, 360), Image.BILINEAR)
    small = small.filter(ImageFilter.GaussianBlur(raio))
    return ImageEnhance.Brightness(small).enhance(escuro)


class Encoder:
    """Quadros RGB por pipe para o ffmpeg. O stderr vai para arquivo (não para pipe) e o fim
    tem timeout: num teste o processo travou com Python e ffmpeg ociosos esperando um ao outro."""

    def __init__(self, out, n):
        self.n, self.k = n, 0
        self.errp = out + ".err.txt"
        self.errf = open(self.errp, "wb")
        self.p = subprocess.Popen(["ffmpeg", "-y", "-v", "error",
                                   "-f", "rawvideo", "-pix_fmt", "rgb24",
                                   "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-frames:v", str(n), "-an"]
                                  + X264 + [out], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                  stderr=self.errf)
        # escrita numa thread: se o pipe travar, put() estoura o timeout em vez de pendurar
        self.q = queue.Queue(maxsize=6)
        self.falha = None
        self.th = threading.Thread(target=self._escritor, daemon=True)
        self.th.start()

    def _escritor(self):
        try:
            while True:
                b = self.q.get()
                if b is None:
                    break
                self.p.stdin.write(b)
        except OSError as e:
            self.falha = e
        finally:
            try:
                self.p.stdin.close()
            except OSError:
                pass

    def put(self, img):
        if self.k < self.n:
            try:
                self.q.put(img.tobytes(), timeout=90)
            except queue.Full:
                self.p.kill()
                raise RuntimeError("ffmpeg (encoder) parou de ler os quadros (timeout)")
        self.k += 1

    def close(self):
        try:
            self.q.put(None, timeout=90)
        except queue.Full:
            self.p.kill()
        self.th.join(timeout=90)
        try:
            rc = self.p.wait(timeout=max(60, self.n / 3))
        except subprocess.TimeoutExpired:
            self.p.kill()
            rc = -9
        self.errf.close()
        with open(self.errp, "rb") as f:
            err = f.read().decode("utf-8", "replace")
        try:
            os.remove(self.errp)
        except OSError:
            pass
        if rc != 0:
            raise RuntimeError(f"ffmpeg (encoder) saiu com {rc}: {err[-2000:]}")


# ----------------------------------------------------------------------------- movimento (imagem e vídeo)
class Mov:
    """Geometria + movimento de um plano, igual para imagem e vídeo.

    O movimento é função do tempo ABSOLUTO dentro do "grupo" (t_ofs + t, duração T_mov):
    um plano retomado depois de meme/palavra continua o mesmo push de onde estaria, em vez
    de recomeçar ou pular para outro enquadramento."""

    def __init__(self, c, sw, sh, n):
        self.c = c
        mov, esc = c["mov"], c["escala"]
        self.mov, self.cheia = mov, esc == "cheia"
        ar = sw / sh
        if self.cheia:
            s = max(W / sw, H / sh)
            bw, bh = sw * s, sh * s
        elif mov == "pan_baixo":
            bw = W * float(esc)
            bh = bw / ar
        else:
            s = min(W / sw, H / sh) * float(esc)
            bw, bh = sw * s, sh * s
        self.bw, self.bh = bw, bh
        self.bx, self.by = (W - bw) / 2, (H - bh) / 2
        self.pan = mov == "pan_baixo" and bh > H - 80
        self.y_top, self.y_bot = 40.0, H - 40.0 - bh
        self.z0, self.z1 = float(c["z0"]), float(c["z1"])
        if self.pan:
            self.z0, self.z1 = 1.0, 1.03
        self.zmax = max(self.z0, self.z1, 1.0)
        fx, fy = c.get("foco", [0.5, 0.5])
        self.Px, self.Py = self.bx + fx * bw, self.by + fy * bh
        self.n = n
        self.t_ofs = float(c.get("t_ofs", 0.0))
        self.T = max(1.0 / FPS, float(c.get("T_mov") or n / FPS))
        if "k0" in c:
            self.k0, self.k1 = float(c["k0"]), float(c["k1"])
        elif c.get("deriva"):
            self.k0, self.k1 = 0.0, 1.0
        else:
            k = 1.0 if (self.z0 > 1.001 or mov == "punch") else 0.0
            self.k0 = self.k1 = k

    def u(self, f):
        """fração (0..1) do movimento do grupo no quadro f deste clipe."""
        return min(1.0, max(0.0, (self.t_ofs + f / FPS) / self.T))

    def zoom(self, f):
        t = self.t_ofs + f / FPS
        z0, z1 = self.z0, self.z1
        if self.mov == "zoom_out" and z0 > z1:
            dz = 0.5
            if t < dz:
                return z0 + (1.0 - z0) * ease_out(t / dz)
            resto = max(0.1, self.T - dz)
            # depois do zoom-out, push de pelo menos 6% (antes ficava ~3% e parecia parado)
            return 1.0 + max(0.06, 0.025 * resto) * min(1.0, (t - dz) / resto)
        return z0 + (z1 - z0) * self.u(f)

    def rect(self, f):
        z = self.zoom(f)
        a = self.u(f)
        if self.pan:
            ry = self.y_top + (self.y_bot - self.y_top) * a
            x = W / 2 + (self.bx - W / 2) * z
            y = H / 2 + (ry - H / 2) * z
        else:
            k = self.k0 + (self.k1 - self.k0) * a
            Tx, Ty = W / 2 + (self.Px - W / 2) * k, H / 2 + (self.Py - H / 2) * k
            x = W / 2 + (self.bx - Tx) * z
            y = H / 2 + (self.by - Ty) * z
        w, h = self.bw * z, self.bh * z
        if self.cheia:
            x = min(0.0, max(W - w, x))
            y = min(0.0, max(H - h, y))
        elif self.c.get("cobre"):   # zoom de detalhe: a imagem ampliada não deixa ver a borda
            if w >= W:
                x = min(0.0, max(W - w, x))
            if h >= H:
                y = min(0.0, max(H - h, y))
        return x, y, w, h


def _canvas_base(c, mv, bg_small, f):
    if bg_small is not None:
        canvas = Image.new("RGB", (W, H))
        zb = 1.06 + 0.04 * mv.u(f)
        colar(canvas, bg_small, W / 2 - W * zb / 2, H / 2 - H * zb / 2, W * zb, H * zb, Image.BILINEAR)
        return canvas
    return Image.new("RGB", (W, H), cor_rgb(c.get("fundo_cor", "#000000")))


def _bloco(c):
    return 10.0 if c["pixel"] is True else max(2.0, float(c["pixel"]))


# ----------------------------------------------------------------------------- imagem
def quadros_imagem(c, n):
    """Gera os n quadros (RGB 1920x1080) de um plano de imagem."""
    src = abrir_imagem(c["arquivo"])
    sw, sh = src.size
    ar = sw / sh
    mv = Mov(c, sw, sh, n)
    # reduz a fonte uma vez para o tamanho máximo necessário (resize por quadro fica barato)
    need_w = mv.bw * mv.zmax * 1.05 * float(c.get("zmul", 1.0))
    if c.get("pixel"):
        # bloco de ~10 px na tela (pixel: true) ou o tamanho pedido (pixel: 16)
        tw = max(8, int(mv.bw * mv.zmax / _bloco(c)))
        src = src.resize((tw, max(1, int(tw / ar))), Image.BILINEAR)
    elif sw > need_w * 1.15:
        src = src.resize((int(need_w), max(1, int(need_w / ar))), Image.LANCZOS)
    resample = Image.NEAREST if c.get("pixel") else Image.BICUBIC
    usar_bg = (not mv.cheia) and c.get("fundo", "blur") == "blur"
    bg_small = fundo_desfocado(src) if usar_bg else None
    enf = bool(c.get("zmul")) or bool(c.get("pb"))
    for f in range(n):
        canvas = _canvas_base(c, mv, bg_small, f)
        colar(canvas, src, *(_rect_enf(c, mv, f) if enf else mv.rect(f)), resample)
        if c.get("pb"):
            canvas = _pb(canvas)
        yield canvas


def render_imagem(c, n, out):
    enc = Encoder(out, n)
    for canvas in com_overlays(c, quadros_imagem(c, n)):
        enc.put(canvas)
    enc.close()


# ----------------------------------------------------------------------------- fundo vindo do plano anterior
def ultimo_quadro(clip):
    tmp = clip + ".last.png"
    if not os.path.exists(tmp):
        run(["ffmpeg", "-y", "-v", "error", "-sseof", "-0.08", "-i", clip, "-frames:v", "1", "-update", "1", tmp])
        if not os.path.exists(tmp):
            run(["ffmpeg", "-y", "-v", "error", "-i", clip, "-frames:v", "1", tmp])
    return Image.open(tmp).convert("RGB")


def preparar_fundo(c, prev_clip, escuro):
    if c.get("fundo", "blur") == "blur" and prev_clip:
        return fundo_desfocado(ultimo_quadro(prev_clip), escuro=escuro, raio=10)
    return None


def canvas_fundo(bg_small, cor, a):
    if bg_small is None:
        return Image.new("RGB", (W, H), cor)
    canvas = Image.new("RGB", (W, H))
    zb = 1.04 + 0.03 * a
    colar(canvas, bg_small, W / 2 - W * zb / 2, H / 2 - H * zb / 2, W * zb, H * zb, Image.BILINEAR)
    return canvas


# ----------------------------------------------------------------------------- meme
def ease_out_back(x, s=1.5):
    x = min(1.0, max(0.0, x)) - 1
    return 1 + (s + 1) * x ** 3 + s * x ** 2


def adesivo(m, alvo_h, contorno=True):
    """Recorte com contorno branco (adesivo) e sombra suave, já reduzido para o uso."""
    m = m.convert("RGBA")
    k = alvo_h * 1.1 / m.size[1]
    m = m.resize((max(1, int(m.size[0] * k)), max(1, int(m.size[1] * k))), Image.LANCZOS)
    if not contorno:
        return m
    a = m.getchannel("A")
    if a.getextrema()[0] == 255:      # imagem sem transparência: borda branca fina
        r = max(4, int(alvo_h * 0.012))
        out = Image.new("RGBA", (m.size[0] + 2 * r, m.size[1] + 2 * r), (255, 255, 255, 255))
        out.paste(m, (r, r))
        return out
    r = max(3, int(alvo_h * 0.011))
    pad = r * 3
    big = Image.new("L", (m.size[0] + 2 * pad, m.size[1] + 2 * pad), 0)
    big.paste(a, (pad, pad))
    borda = big.point(lambda v: 255 if v > 40 else 0).filter(ImageFilter.MaxFilter(2 * r + 1))
    borda = borda.filter(ImageFilter.GaussianBlur(0.8))
    sombra = borda.filter(ImageFilter.GaussianBlur(r * 1.5)).point(lambda v: int(v * 0.55))
    out = Image.new("RGBA", big.size, (0, 0, 0, 0))
    out.paste((0, 0, 0, 255), (int(r * 0.6), int(r * 0.9)), sombra)
    out.paste((255, 255, 255, 255), (0, 0), borda)
    out.alpha_composite(m, (pad, pad))
    return out


class Reacao:
    """Recorte que "brota" de baixo (estilo Diggo): sobe rápido com um leve passo do ponto,
    cresce de leve e desce rápido no fim. desenhar(canvas, k): k = quadro da animação
    (0..n_total-1), então a reação atravessa cortes do b-roll sem recomeçar."""
    _cache = {}

    def __init__(self, o):
        self.n = int(o.get("n_total", 30))
        alvo_h = H * float(o.get("escala", 0.6))
        chave = (o["arquivo"], round(alvo_h), bool(o.get("contorno", True)))
        if chave not in Reacao._cache:
            Reacao._cache[chave] = adesivo(abrir_imagem(o["arquivo"]), alvo_h, o.get("contorno", True))
        self.m = Reacao._cache[chave]
        mw0, mh0 = self.m.size
        sc = min(alvo_h / mh0, W * 0.46 / mw0)
        self.mw, self.mh = mw0 * sc, mh0 * sc
        margem = W * 0.045
        pos = o.get("pos", "dir")
        self.x0 = {"dir": W - self.mw - margem, "esq": margem}.get(pos, (W - self.mw) / 2)
        self.y_fim = H - self.mh * 0.97      # a base do recorte passa um pouco da borda de baixo
        self.t_in = 0.2
        self.n_out = int(round(0.13 * FPS)) if self.n > int(0.75 * FPS) else 0

    def desenhar(self, canvas, k):
        if k < 0 or k >= self.n:
            return
        t = k / FPS
        e = ease_out_back(t / self.t_in) if t < self.t_in else 1.0
        y = self.y_fim + (self.mh + 30) * (1 - e)
        if self.n_out and k >= self.n - self.n_out:
            q = (k - (self.n - self.n_out) + 1) / self.n_out
            y = self.y_fim + (self.mh + 30) * q * q
        z = 1.0 + 0.03 * min(1.0, k / max(1, self.n))
        colar(canvas, self.m, self.x0 - self.mw * (z - 1) / 2, y - self.mh * (z - 1), self.mw * z, self.mh * z)


def com_overlays(c, frames):
    """Desenha por cima dos quadros de um b-roll o que está em c["overlays"]: reações "sobe"
    (sem "kind", como sempre), número/título do tópico no canto, PIP de presença e pílula CTA.
    Ordem: canto do tópico, reações, PIP, CTA. Enquanto a CTA está na tela, o PIP some."""
    lista = c.get("overlays") or []
    if all(o.get("kind", "reacao") == "reacao" for o in lista):   # caminho antigo, intocado
        ovs = [(Reacao(o), o) for o in lista]
        for f, canvas in enumerate(frames):
            for r, o in ovs:
                if o["s0"] <= f < o["s1"]:
                    r.desenhar(canvas, o["k0"] + f - o["s0"])
            yield canvas
        return
    ordem = {"topico": 0, "reacao": 1, "pip": 2, "cta": 3}
    ovs = []
    for o in lista:
        kind = o.get("kind", "reacao")
        obj = {"topico": TopicoCanto, "pip": PipPresenca, "cta": CtaPilula}.get(kind, Reacao)(o)
        ovs.append((ordem.get(kind, 1), kind, obj, o))
    ovs.sort(key=lambda x: x[0])
    ctas = [o for _, k, _, o in ovs if k == "cta"]
    for f, canvas in enumerate(frames):
        cta_on = any(o["s0"] <= f < o["s1"] for o in ctas)
        for _, kind, obj, o in ovs:
            if kind == "pip":
                if not cta_on:
                    obj.desenhar(canvas, f)
            elif o.get("s0", 0) <= f < o.get("s1", 1 << 30):
                obj.desenhar(canvas, o.get("k0", 0) + f - o.get("s0", 0) if kind in ("reacao", "cta") else f)
        yield canvas


# ----------------------------------------------------------------------------- estilo opinião
def sprite_texto(texto, px=None, cor="#FFFFFF", altura=None, sombra=0.5, off=3, blur=6, ref=None):
    """Texto (RGBA) recortado com sombra preta suave. `altura`: altura visível desejada (px) das
    letras de `ref` (padrão o próprio texto) -> calcula o tamanho da fonte. Caixa vertical fixa
    (maiúscula com acento até descendente) para as linhas de um título alinharem."""
    d = ImageDraw.Draw(Image.new("L", (8, 8)))
    if altura:
        bb = d.textbbox((0, 0), ref or texto, font=fonte(400))
        px = max(8, int(round(400 * altura / max(1, bb[3] - bb[1]))))
    ft = fonte(int(px))
    bb = d.textbbox((0, 0), texto, font=ft)
    if altura:          # número / texto de uma linha: recorte justo
        top, bot = bb[1], bb[3]
    else:               # linha de título: caixa vertical fixa
        vb = d.textbbox((0, 0), "ÁÉHgjp", font=ft)
        top, bot = min(bb[1], vb[1]), max(bb[3], vb[3])
    pad = int(blur * 1.5 + off + 2)
    w, h = bb[2] - bb[0] + 2 * pad, bot - top + 2 * pad
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).text((pad - bb[0], pad - top), texto, font=ft, fill=255)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if sombra:
        s = m.filter(ImageFilter.GaussianBlur(blur / 2)).point(lambda v: int(v * sombra))
        out.paste((0, 0, 0, 255), (off, off, w, h), s.crop((0, 0, w - off, h - off)))
    out.paste(cor_rgb(cor) + (255,), (0, 0), m)
    return out, pad


_AV = {}


def avatar_disco(path, raio, diam):
    """Avatar recortado em círculo (RGBA diam x diam). raio = fração do lado usada (b_led: 0,355,
    só o "A", porque o anel é desenhado pelo editor)."""
    diam = max(8, int(round(diam)))
    key = (path, round(raio, 4), diam)
    if key not in _AV:
        im = abrir_imagem(path).convert("RGBA")
        w, h = im.size
        r = raio * min(w, h)
        box = (int(round(w / 2 - r)), int(round(h / 2 - r)), int(round(w / 2 + r)), int(round(h / 2 + r)))
        big = im.crop(box).resize((diam * 3, diam * 3), Image.LANCZOS)
        mask = Image.new("L", big.size, 0)
        ImageDraw.Draw(mask).ellipse((0, 0, big.size[0] - 1, big.size[1] - 1), fill=255)
        from PIL import ImageChops
        big.putalpha(ImageChops.multiply(big.getchannel("A"), mask))
        _AV[key] = big.resize((diam, diam), Image.LANCZOS)
    return _AV[key]


_ANEL = {}


def sprite_presenca(path, raio, diam, n, acento="#2EA8FF", sombra=False):
    """Avatar + anel azul que pulsa com o nível da voz n (0..1): espessura 3,4->6,8% do
    diâmetro (0,55->1,1% de H no PIP de 16% H), glow com alpha 0,25->0,90, escala 1,00->1,04.
    Anel interno fino branco a 60%, como no logo b_led. Sprite quadrado, centrado."""
    q = round(max(0.0, min(1.0, n)) * 20) / 20
    key = (path, round(raio, 4), int(diam), q, acento, sombra)
    if key in _ANEL:
        return _ANEL[key]
    n = q
    S = 3
    d = diam * (1.0 + 0.06 * n)
    esp = diam * (0.030 + 0.045 * n)
    sig = diam * 0.07
    R = d / 2 + esp
    pad = int(sig * 3 + 6)
    size = int(math.ceil(2 * R + 2 * pad))
    cx = size / 2
    ring = Image.new("L", (size * S, size * S), 0)
    dr = ImageDraw.Draw(ring)
    ro = (d / 2 + esp) * S
    dr.ellipse((cx * S - ro, cx * S - ro, cx * S + ro, cx * S + ro), outline=255, width=max(1, int(round(esp * S))))
    fino = Image.new("L", ring.size, 0)
    rf = (d / 2 + esp * 0.62) * S
    ImageDraw.Draw(fino).ellipse((cx * S - rf, cx * S - rf, cx * S + rf, cx * S + rf), outline=255,
                                 width=max(1, int(round(esp * 0.26 * S))))
    ring = ring.resize((size, size), Image.LANCZOS)
    fino = fino.resize((size, size), Image.LANCZOS)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    if sombra:   # sombra preta a 50% (raio ~1,5% de H)
        sm = Image.new("L", (size, size), 0)
        ImageDraw.Draw(sm).ellipse((cx - R, cx - R + 3, cx + R, cx + R + 3), fill=255)
        sm = sm.filter(ImageFilter.GaussianBlur(H * 0.015 / 2)).point(lambda v: int(v * 0.5))
        out.paste((0, 0, 0, 255), (0, 0), sm)
    ag = 0.20 + 0.80 * n
    glow = ring.filter(ImageFilter.GaussianBlur(sig)).point(lambda v: min(255, int(v * 2.2 * ag)))
    out.paste(cor_rgb(acento) + (255,), (0, 0), glow)
    disco = avatar_disco(path, raio, d)
    out.alpha_composite(disco, (int(round(cx - disco.size[0] / 2)), int(round(cx - disco.size[1] / 2))))
    camada = Image.new("RGBA", (size, size), cor_rgb(acento) + (255,))
    camada.putalpha(ring)
    out.alpha_composite(camada)
    branco = Image.new("RGBA", (size, size), (255, 255, 255, 255))
    branco.putalpha(fino.point(lambda v: int(v * 0.6)))
    out.alpha_composite(branco)
    _ANEL[key] = out
    return out


class PipPresenca:
    """PIP redondo da presença ASTRO (16% de H) no canto inferior; entra com pop de 0,2 s
    quando o plano anterior não tinha PIP, sai em corte seco."""

    def __init__(self, o):
        self.o = o
        self.diam = int(round(H * float(o.get("diam", 0.16))))
        r = self.diam / 2
        self.cx = (W * 0.03 + r) if o.get("pos") == "esq" else (W - W * 0.03 - r)
        self.cy = H - H * 0.05 - r
        self.niv = o.get("nivel") or []
        self.pop = int(round(0.2 * FPS)) if o.get("pop") else 0
        self._lado = None if o.get("auto_lado") else o.get("pos", "dir")

    def _escolher(self, canvas):
        """Canto de baixo com menos texto (densidade de borda); os dois cheios -> sem PIP."""
        r = self.diam / H
        mx, my = 0.03, 0.05
        bw = (self.diam * 1.25) / W
        dens = {}
        for lado in ("dir", "esq"):
            x0 = (1 - mx - bw) if lado == "dir" else mx
            dens[lado] = medir_regiao(canvas, (x0, 1 - my - r * 1.15, x0 + bw, 1 - my))[1]
        pref = self.o.get("pos", "dir")
        outro = "esq" if pref == "dir" else "dir"
        if dens[pref] <= 0.05 or dens[pref] <= dens[outro] + 0.02:
            lado = pref
        else:
            lado = outro
        if dens[lado] > 0.12:
            return "nenhum"
        return lado

    def desenhar(self, canvas, f):
        if self._lado is None:
            self._lado = self._escolher(canvas)
            r = self.diam / 2
            self.cx = (W * 0.03 + r) if self._lado == "esq" else (W - W * 0.03 - r)
        if self._lado == "nenhum":
            return
        n = self.niv[min(f, len(self.niv) - 1)] if self.niv else 0.0
        sp = sprite_presenca(self.o["avatar"], self.o["avatar_raio"], self.diam, n,
                             self.o.get("acento", "#2EA8FF"), sombra=True)
        s = 1.0
        if self.pop and f < self.pop:
            s = 0.6 + 0.4 * ease_out_back((f + 1) / self.pop)
        w = sp.size[0] * s
        colar(canvas, sp, self.cx - w / 2, self.cy - w / 2, w, w)


def medir_regiao(canvas, box):
    """(luma média 0..1, densidade de texto/borda 0..1) da região box=(x0,y0,x1,y1) em frações
    da tela: fração de pixels com gradiente forte (> 36 níveis) na metade da resolução."""
    import numpy as np
    x0, y0, x1, y1 = int(W * box[0]), int(H * box[1]), int(W * box[2]), int(H * box[3])
    g = canvas.crop((x0, y0, x1, y1)).convert("L")
    g = g.reduce(2)
    a = np.asarray(g, dtype=np.float32)
    gx = np.abs(np.diff(a, axis=1))[:-1, :]
    gy = np.abs(np.diff(a, axis=0))[:, :-1]
    e = ((gx > 36) | (gy > 36)).astype(np.float32)
    # densidade = a do pior ladrilho de uma grade 4x3 (um "JERICHO" fino num canto escuro
    # some na média da região inteira)
    hh, ww = e.shape
    dens = 0.0
    for i in range(3):
        for j in range(4):
            t = e[i * hh // 3:(i + 1) * hh // 3, j * ww // 4:(j + 1) * ww // 4]
            if t.size:
                dens = max(dens, float(t.mean()))
    return float(a.mean()) / 255.0, dens


_PLACA = {}


def placa(w, h, cor=(15, 15, 15), alfa=0.85):
    """Retângulo arredondado escuro (RGBA) para pôr atrás de texto sobre fundo claro/com texto."""
    w, h = int(round(w)), int(round(h))
    key = (w, h, cor, alfa)
    if key not in _PLACA:
        S = 3
        big = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
        r = int(min(w, h) * 0.16 * S)
        ImageDraw.Draw(big).rounded_rectangle((0, 0, w * S - 1, h * S - 1), radius=r,
                                              fill=tuple(cor) + (int(255 * alfa),))
        _PLACA[key] = big.resize((w, h), Image.LANCZOS)
    return _PLACA[key]


_SOMBRA_CANTO = {}


def _sombra_canto():
    """Máscara (L) da sombra radial do canto: elipse centrada em (86,5% W, 30% H), raios
    24% W x 36% H, queda suave. Devolve (máscara recortada, x0, y0)."""
    if "m" not in _SOMBRA_CANTO:
        import numpy as np
        k = 4
        w, h = W // k, H // k
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        r = np.sqrt(((xx * k - 0.865 * W) / (0.24 * W)) ** 2 + ((yy * k - 0.30 * H) / (0.36 * H)) ** 2)
        a = np.clip(1.15 * (1 - r), 0, 1) ** 1.3
        m = Image.fromarray((a * 255).astype("uint8"), "L").resize((W, H), Image.BILINEAR)
        bb = m.getbbox() or (0, 0, W, H)
        _SOMBRA_CANTO["m"] = (m.crop(bb), bb[0], bb[1])
        _SOMBRA_CANTO["lut"] = {}
    return _SOMBRA_CANTO["m"]


def _sombra_alpha(alpha):
    m, x0, y0 = _sombra_canto()
    q = round(alpha * 50) / 50
    lut = _SOMBRA_CANTO["lut"]
    if q not in lut:
        lut[q] = m.point(lambda v: int(v * q))
    return lut[q], x0, y0


def _halo_texto(sp, pad, dil, blur):
    """Halo preto (RGBA) que acompanha a forma do sprite: alfa dilatado + desfocado."""
    a = sp.getchannel("A")
    m = Image.new("L", (a.size[0] + 2 * pad, a.size[1] + 2 * pad), 0)
    m.paste(a, (pad, pad))
    m = m.filter(ImageFilter.MaxFilter(dil | 1)).filter(ImageFilter.GaussianBlur(blur))
    out = Image.new("RGBA", m.size, (0, 0, 0, 0))
    out.putalpha(m.point(lambda v: min(255, int(v * 1.25))))
    return out, pad


class TopicoCanto:
    """Número do tópico no canto superior direito (15% de H visível, centro em 86,5% W / 19% H),
    que "voa" do cartão em 0,35 s, + frase-título embaixo (5,5% de H, fade-in 1 s, ~12 s, fade-out
    1,5 s) + sombra radial de canto para dar leitura sobre o b-roll."""
    _cache = {}

    def __init__(self, o):
        self.o = o
        num = str(o["numero"])
        if num not in TopicoCanto._cache:
            TopicoCanto._cache[num] = (sprite_texto(num, altura=H * 0.30, off=5, blur=10),
                                       sprite_texto(num, altura=H * 0.15, off=3, blur=6))
        (self.n2, self.p2), (self.n1, self.p1) = TopicoCanto._cache[num]
        self.linhas = []
        for l in o.get("linhas") or []:
            k = ("L", l)
            if k not in TopicoCanto._cache:
                TopicoCanto._cache[k] = sprite_texto(l, px=int(H * 0.055), off=2, blur=5)
            self.linhas.append(TopicoCanto._cache[k])
        # halo escuro justo em volta das letras (leitura sobre print branco sem "mancha" cinza)
        kg = ("G", num)
        if kg not in TopicoCanto._cache:
            TopicoCanto._cache[kg] = _halo_texto(self.n1, 12, 11, 9)
        self.g1 = TopicoCanto._cache[kg]
        self.glinhas = []
        for l in o.get("linhas") or []:
            kg = ("GL", l)
            if kg not in TopicoCanto._cache:
                TopicoCanto._cache[kg] = _halo_texto(TopicoCanto._cache[("L", l)][0], 10, 7, 7)
            self.glinhas.append(TopicoCanto._cache[kg])
        self.cx, self.cy = W * 0.865, H * 0.19
        self.tdur = float(o.get("titulo_dur", 12.0))
        self._lum = None
        self._modo = None if o.get("placa") else "livre"   # livre | placa | some (medido no 1º quadro)

    def _decidir(self, canvas, tt):
        """Mede o canto no 1º quadro do plano (antes de desenhar): fundo claro ou com texto ->
        placa escura atrás do número/título; vídeo com texto/HUD forte no canto -> não desenha
        (o número colado num HUD do jogo vira "3RICHO")."""
        tit = self.linhas and tt < self.tdur + 1.5
        lum_n, den_n = medir_regiao(canvas, (0.80, 0.07, 0.93, 0.31))
        lum, den = lum_n, den_n
        if tit:
            lum_t, den_t = medir_regiao(canvas, (0.74, 0.29, 0.99, 0.29 + 0.058 * len(self.linhas) + 0.02))
            lum, den = max(lum_n, lum_t), max(den_n, den_t)
        if self.o.get("fonte") == "video" and den_n > 0.08 and lum_n < 0.5:
            return "some"
        if lum > 0.42 or den > 0.06:
            return "placa"
        return "livre"

    def alpha_titulo(self, tt):
        if tt < 0:
            return 0.0
        if tt < 1.0:
            return tt
        if tt < self.tdur:
            return 1.0
        return max(0.0, 1.0 - (tt - self.tdur) / 1.5)

    def desenhar(self, canvas, f):
        tt = (self.o["r0"] + f - self.o["s0"]) / FPS
        voa = self.o.get("voa", True)
        at = self.alpha_titulo(tt)
        if self._modo is None:
            self._modo = self._decidir(canvas, tt)
        if self._modo == "some":
            return
        if self._modo == "placa":
            return self._desenhar_placa(canvas, tt, at, voa)
        # sombra de canto: mais forte quando o fundo do canto é claro (print branco)
        if f % 4 == 0 or self._lum is None:
            reg = canvas.crop((int(W * 0.66), int(H * 0.06), W, int(H * 0.58))).reduce(16).convert("L")
            self._lum = sum(reg.getdata()) / (255.0 * reg.size[0] * reg.size[1])
        claro = min(1.0, max(0.0, (self._lum - 0.30) / 0.55))
        ent = min(1.0, tt / 0.35) if voa else min(1.0, tt / 0.5)
        # fundo escuro: sombra radial suave; fundo claro: a radial quase some (no branco ela vira
        # uma mancha cinza) e quem dá a leitura é o halo justo das letras
        sa = (0.30 + 0.20 * at) * (1.0 - 0.8 * claro) * ent
        if sa > 0.01:
            m, x0, y0 = _sombra_alpha(sa)
            canvas.paste((0, 0, 0), (x0, y0, x0 + m.size[0], y0 + m.size[1]), m)
        ga = 0.35 + 0.6 * claro
        # título (centrado no eixo do número, sem passar da borda direita)
        if at > 0.01 and self.linhas:
            larg = max(sp.size[0] - 2 * pd for sp, pd in self.linhas)
            cx = min(self.cx, W - 28 - larg / 2)
            for k, (sp, pd) in enumerate(self.linhas):
                y = H * 0.30 + k * H * 0.058 - pd
                x = cx - sp.size[0] / 2
                g, gp = self.glinhas[k]
                colar(canvas, g, round(x) - gp, round(y) - gp, g.size[0], g.size[1], alpha=at * ga)
                colar(canvas, sp, round(x), round(y), sp.size[0], sp.size[1], alpha=at)
        # número
        if voa and tt < 0.35:
            e = ease_out(tt / 0.35)
            s = 2.0 - e                     # escala relativa ao tamanho do canto
            x = W / 2 + (self.cx - W / 2) * e
            y = H * 0.40 + (self.cy - H * 0.40) * e
            sw, sh = self.n2.size[0] * s / 2, self.n2.size[1] * s / 2
            colar(canvas, self.n2, x - sw / 2, y - sh / 2, sw, sh)
        else:
            al = 1.0 if voa else min(1.0, tt / 0.5)
            sw, sh = self.n1.size
            g, gp = self.g1
            colar(canvas, g, round(self.cx - sw / 2) - gp, round(self.cy - sh / 2) - gp, g.size[0], g.size[1],
                  alpha=al * ga * ent)
            colar(canvas, self.n1, round(self.cx - sw / 2), round(self.cy - sh / 2), sw, sh, alpha=al)


def _desenhar_placa_canto(self, canvas, tt, at, voa):
    """Número/título brancos sobre placa escura arredondada (sem sombra radial nem halo, que no
    branco viravam uma mancha cinza)."""
    ent = min(1.0, tt / 0.35) if voa else min(1.0, tt / 0.5)
    if at > 0.01 and self.linhas:
        larg = max(sp.size[0] - 2 * pd for sp, pd in self.linhas)
        cx = min(self.cx, W - 40 - larg / 2)
        y0 = H * 0.30 - H * 0.012
        alt = (len(self.linhas) - 1) * H * 0.058 + H * 0.068 + H * 0.016
        pw = larg + H * 0.05
        colar(canvas, placa(pw, alt), cx - pw / 2, y0, pw, alt, alpha=at)
        for k, (sp, pd) in enumerate(self.linhas):
            y = H * 0.30 + k * H * 0.058 - pd
            colar(canvas, sp, round(cx - sp.size[0] / 2), round(y), sp.size[0], sp.size[1], alpha=at)
    if voa and tt < 0.35:
        e = ease_out(tt / 0.35)
        s = 2.0 - e
        x = W / 2 + (self.cx - W / 2) * e
        y = H * 0.40 + (self.cy - H * 0.40) * e
        sw, sh = self.n2.size[0] * s / 2, self.n2.size[1] * s / 2
        colar(canvas, self.n2, x - sw / 2, y - sh / 2, sw, sh)
        return
    al = 1.0 if voa else min(1.0, tt / 0.5)
    sw, sh = self.n1.size
    vw, vh = sw - 2 * self.p1, sh - 2 * self.p1
    pw, ph = vw + H * 0.06, vh + H * 0.045
    colar(canvas, placa(pw, ph), self.cx - pw / 2, self.cy - ph / 2, pw, ph, alpha=al * ent)
    colar(canvas, self.n1, round(self.cx - sw / 2), round(self.cy - sh / 2), sw, sh, alpha=al)


TopicoCanto._desenhar_placa = _desenhar_placa_canto


class CtaPilula:
    """Pílula preta (85%) com borda azul, avatar à esquerda e texto em caixa alta
    (34% W x 9% H, centro em 50% W / 85% H). Sobe em 0,25 s, fica, desce em 0,2 s."""
    _cache = {}

    def __init__(self, o):
        self.o = o
        self.n = int(o.get("n_total", 90))
        key = (o.get("texto", "INSCREVA-SE"), o["avatar"], o.get("acento", "#2EA8FF"))
        if key not in CtaPilula._cache:
            CtaPilula._cache[key] = self._sprite(o)
        self.sp = CtaPilula._cache[key]
        self.y_fim = H * 0.85 - self.sp.size[1] / 2
        self.y_ini = H + 10
        self.n_out = int(round(0.2 * FPS))

    @staticmethod
    def _sprite(o):
        pw, ph = int(W * 0.34), int(H * 0.09)
        S = 3
        acento = cor_rgb(o.get("acento", "#2EA8FF"))
        big = Image.new("RGBA", (pw * S, ph * S), (0, 0, 0, 0))
        d = ImageDraw.Draw(big)
        d.rounded_rectangle((0, 0, pw * S - 1, ph * S - 1), radius=ph * S // 2, fill=(0, 0, 0, 217),
                            outline=acento + (255,), width=3 * S)
        sp = big.resize((pw, ph), Image.LANCZOS)
        ad = int(H * 0.07)
        disco = sprite_presenca(o["avatar"], o["avatar_raio"], ad * 0.86, 0.5, o.get("acento", "#2EA8FF"))
        cx = ph // 2 + 4
        sp.alpha_composite(disco, (int(cx - disco.size[0] / 2), int(ph / 2 - disco.size[1] / 2)))
        txt, pad = sprite_texto(str(o.get("texto", "INSCREVA-SE")).upper(), altura=H * 0.042, ref="H",
                                sombra=0, off=0, blur=0)
        livre0, livre1 = ph + 4, pw - ph * 0.45
        tw = txt.size[0] - 2 * pad
        if tw > livre1 - livre0:
            k = (livre1 - livre0) / tw
            txt = txt.resize((max(1, int(txt.size[0] * k)), max(1, int(txt.size[1] * k))), Image.LANCZOS)
            pad = pad * k
        x = (livre0 + livre1) / 2 - txt.size[0] / 2
        y = ph / 2 - txt.size[1] / 2
        sp.alpha_composite(txt, (int(round(x)), int(round(y))))
        return sp

    def desenhar(self, canvas, k):
        if k < 0 or k >= self.n:
            return
        t = k / FPS
        e = ease_out_back(t / 0.25) if t < 0.25 else 1.0
        y = self.y_ini + (self.y_fim - self.y_ini) * e
        if k >= self.n - self.n_out:
            q = (k - (self.n - self.n_out) + 1) / self.n_out
            y = self.y_fim + (self.y_ini - self.y_fim) * q * q
        sw, sh = self.sp.size
        colar(canvas, self.sp, round(W / 2 - sw / 2), y, sw, sh)


def render_topico_cartao(c, n, out):
    """Cartão de entrada do tópico (1,4 s no preto): número com 30% de H visível em y = 40%,
    barra azul (8% W x 0,6% H) em y = 58%, título (6,5% de H) a partir de y = 63%.
    Fade-in de 0,2 s e push do conteúdo 1,00 -> 1,03."""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    num, pd = sprite_texto(str(c["numero"]), altura=H * 0.30, off=5, blur=10)
    lay.alpha_composite(num, (int(round(W / 2 - num.size[0] / 2)), int(round(H * 0.40 - num.size[1] / 2))))
    bw, bh = int(W * 0.08), max(3, int(H * 0.006))
    ImageDraw.Draw(lay).rectangle((W // 2 - bw // 2, int(H * 0.58 - bh / 2), W // 2 + bw // 2, int(H * 0.58 + bh / 2)),
                                  fill=cor_rgb(c.get("acento", "#2EA8FF")) + (255,))
    from .montagem import quebrar_titulo
    linhas = quebrar_titulo(" ".join(c.get("linhas") or []), maxc=24, maxl=2)
    for k, l in enumerate(linhas):
        sp, p = sprite_texto(l, px=int(H * 0.065), off=3, blur=6)
        lay.alpha_composite(sp, (int(round(W / 2 - sp.size[0] / 2)), int(round(H * 0.63 + k * H * 0.072 - p))))
    cor = cor_rgb(c.get("fundo_cor", "#000000"))
    enc = Encoder(out, n)
    nin = max(1, int(round(0.2 * FPS)))
    for f in range(n):
        s = 1.0 + 0.03 * f / max(1, n - 1)
        canvas = Image.new("RGB", (W, H), cor)
        colar(canvas, lay, W / 2 - W * s / 2, H / 2 - H * s / 2, W * s, H * s, alpha=min(1.0, (f + 1) / nin))
        enc.put(canvas)
    enc.close()


_HALO = {}


def _halo(acento):
    """Fundo preto com halo radial azul a 12% (raio 45% de H) atrás do avatar (y = 46%)."""
    if acento not in _HALO:
        import numpy as np
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.sqrt((xx - W / 2) ** 2 + (yy - H * 0.46) ** 2) / (H * 0.45)
        a = (np.clip(1 - r, 0, 1) ** 2 * 0.12)[..., None]
        rgb = np.array(cor_rgb(acento), dtype=np.float32)[None, None, :]
        _HALO[acento] = Image.fromarray((a * rgb).astype("uint8"), "RGB")
    return _HALO[acento]


def quadros_presenca(c, n):
    acento = c.get("acento", "#2EA8FF")
    diam = int(round(H * 0.40))
    niv = c.get("nivel") or []
    txt = None
    if c.get("texto"):
        txt = sprite_texto(c["texto"], px=int(H * 0.055), off=3, blur=6)
    bg = _halo(acento)
    for f in range(n):
        nv = niv[min(f, len(niv) - 1)] if niv else 0.0
        sp = sprite_presenca(c["avatar"], c["avatar_raio"], diam, nv, acento)
        s = 1.0 + 0.04 * f / max(1, n - 1)
        canvas = bg.copy()
        w = sp.size[0] * s
        colar(canvas, sp, W / 2 - w / 2, H * 0.46 - w / 2, w, w)
        if txt:
            t, p = txt
            colar(canvas, t, round(W / 2 - t.size[0] / 2), round(H * 0.80 - t.size[1] / 2), t.size[0], t.size[1],
                  alpha=min(1.0, (f + 1) / 6))
        yield canvas


def render_presenca(c, n, out):
    enc = Encoder(out, n)
    for canvas in com_overlays(c, quadros_presenca(c, n)):
        enc.put(canvas)
    enc.close()


def _rect_enf(c, mv, f):
    """Retângulo do plano no quadro f; com "zmul" (ênfase) o zoom é multiplicado no ponto
    foco_enf (fração da TELA), que vai para o centro: punch-in seco."""
    x, y, w, h = mv.rect(f)
    zm = c.get("zmul")
    if zm:
        fx, fy = c.get("foco_enf", [0.5, 0.45])
        Px, Py = fx * W, fy * H
        x, y, w, h = W / 2 + (x - Px) * zm, H / 2 + (y - Py) * zm, w * zm, h * zm
        if w >= W:
            x = min(0.0, max(W - w, x))
        if h >= H:
            y = min(0.0, max(H - h, y))
    return x, y, w, h


def _pb(canvas):
    """P&B de ênfase: escala de cinza com contraste 1,1x."""
    g = ImageEnhance.Contrast(ImageOps.grayscale(canvas)).enhance(1.1)
    return g.convert("RGB")


def render_meme_sobe(c, n, out, prev_clip):
    """Meme "sobe" que pausa a voz (com som) ou tem fundo: por baixo o b-roll anterior
    continua (c["base"]) ou fica o último quadro do plano anterior."""
    base = c.get("base")
    gen, fixo = None, None
    if base:
        gen = quadros_video(base, n) if base["tipo"] == "video" else quadros_imagem(base, n)
        if c.get("overlays"):   # estilo opinião: número do tópico no canto continua por baixo da reação
            gen = com_overlays({"overlays": c["overlays"]}, gen)
    else:
        bgq = ultimo_quadro(prev_clip) if prev_clip else Image.new("RGB", (W, H), cor_rgb(c.get("fundo_cor", "#000000")))
        fixo = bgq.resize((W, H), Image.BILINEAR) if bgq.size != (W, H) else bgq
    r = Reacao(dict(c, n_total=n))
    enc = Encoder(out, n)
    try:
        for f in range(n):
            canvas = next(gen) if gen is not None else fixo.copy()
            r.desenhar(canvas, f)
            enc.put(canvas)
    finally:
        if gen is not None:
            gen.close()
    enc.close()


def render_meme(c, n, out, prev_clip):
    if c.get("entrada") == "sobe":
        return render_meme_sobe(c, n, out, prev_clip)
    bg = preparar_fundo(c, prev_clip, 0.7)
    cor = cor_rgb(c.get("fundo_cor", "#000000"))
    m = abrir_imagem(c["arquivo"])
    mw0, mh0 = m.size
    s = min(W * 0.7 / mw0, H * float(c.get("escala", 0.42)) / mh0)
    mw, mh = mw0 * s, mh0 * s
    if mw0 > mw * 2.4 * 1.2:
        m = m.resize((int(mw * 2.4), int(mh * 2.4)), Image.LANCZOS)
    enc = Encoder(out, n)
    for f in range(n):
        a = f / max(1, n - 1)
        t = f / FPS
        z = 1.0 + 0.06 * a
        if c.get("entrada") == "encolhe":
            z *= 1.0 + 1.4 * (1 - ease_out(t / 0.25))
        canvas = canvas_fundo(bg, cor, a)
        colar(canvas, m, W / 2 - mw * z / 2, H / 2 - mh * z / 2, mw * z, mh * z)
        enc.put(canvas)
    enc.close()


# ----------------------------------------------------------------------------- palavra-chave
def fonte(tam):
    for f in [FONTE_KW] + FONTES_FALLBACK:
        if os.path.exists(f):
            return ImageFont.truetype(f, tam)
    return ImageFont.load_default()


def imagem_texto(texto, tam, cor, escala_render=1.45):
    """Texto branco caixa alta, sem contorno, com sombra suave (RGBA)."""
    T = int(tam * escala_render)
    ft = fonte(T)
    linhas = texto.split("\n")
    d = ImageDraw.Draw(Image.new("L", (8, 8)))
    boxes = [d.textbbox((0, 0), l, font=ft) for l in linhas]
    lw = max(b[2] - b[0] for b in boxes)
    lh = int(T * 1.05)
    pad = int(T * 0.25)
    Wt, Ht = lw + 2 * pad, lh * len(linhas) + 2 * pad
    sombra = Image.new("L", (Wt, Ht), 0)
    txt = Image.new("L", (Wt, Ht), 0)
    ds, dt = ImageDraw.Draw(sombra), ImageDraw.Draw(txt)
    off = max(2, int(T * 0.03))
    for k, (l, b) in enumerate(zip(linhas, boxes)):
        x = pad + (lw - (b[2] - b[0])) / 2 - b[0]
        y = pad + k * lh - b[1] + (lh - (b[3] - b[1])) / 2
        ds.text((x + off, y + off * 1.5), l, font=ft, fill=200)
        dt.text((x, y), l, font=ft, fill=255)
    sombra = sombra.filter(ImageFilter.GaussianBlur(T * 0.05))
    out = Image.new("RGBA", (Wt, Ht), (0, 0, 0, 0))
    out.paste((0, 0, 0, 255), (0, 0), sombra)
    out.paste(cor_rgb(cor) + (255,), (0, 0), txt)
    return out, escala_render


def render_palavra(c, n, out, prev_clip):
    bg = preparar_fundo(c, prev_clip, 0.5)
    cor_bg = cor_rgb(c.get("fundo_cor", "#000000"))
    tam = int(c.get("tamanho", 190))
    img, er = imagem_texto(c["texto"], tam, c.get("cor", "#FFFFFF"))
    # cabe na tela no pico (1.35x)
    base_w = img.size[0] / er
    if base_w * 1.35 > W * 0.92:
        k = W * 0.92 / (base_w * 1.35)
        img, er = imagem_texto(c["texto"], int(tam * k), c.get("cor", "#FFFFFF"))
    tw, th = img.size[0] / er, img.size[1] / er
    cy = H * 0.72 if c.get("pos") == "baixo" else H / 2
    anim, fade = c.get("anim", True), c.get("fade", False)
    saida = 4 if (anim and not fade and n > 24) else 0
    enc = Encoder(out, n)
    for f in range(n):
        a = f / max(1, n - 1)
        al = 1.0
        if anim:
            if f < 10:
                s = 1.0 + 0.2 * ease_out(f / 10)
            else:
                s = 1.2 + 0.15 * (f - 10) / max(1, n - 10 - saida)
            e = f - (n - saida)
            if saida and e >= 0:
                q = (e + 1) / saida
                s *= 1 + 2.5 * q * q
                al = max(0.0, 1 - q)
        else:
            s = 1.0 + 0.04 * a
        if fade:
            al = min(al, f / 8.0, (n - 1 - f) / 8.0, 1.0)
        canvas = canvas_fundo(bg, cor_bg, a)
        colar(canvas, img, W / 2 - tw * s / 2, cy - th * s / 2, tw * s, th * s, alpha=max(0.0, al))
        enc.put(canvas)
    enc.close()


# ----------------------------------------------------------------------------- vídeo
def quadros_video(c, n):
    """Vídeo com a MESMA matemática de movimento da imagem (Pillow, sub-pixel).

    Antes o push era scale(eval=frame)+crop no ffmpeg: o crop avaliava a posição com o
    tamanho do 1º quadro (âncora no canto sup. esquerdo) e o arredondamento em pixel par
    travava 1 quadro a cada 3. Agora o ffmpeg só decodifica (uma vez, já no tamanho de
    trabalho) e cada quadro é recortado em coordenadas fracionárias."""
    dur = n / FPS
    de = float(c.get("de", 0.0))
    fd = float(c.get("fonte_dur", 0) or 0)
    if fd and de + dur > fd:
        de = max(0.0, fd - dur - 0.05)
    sw, sh = c["src_wh"]
    mv = Mov(c, sw, sh, n)
    # tamanho de decodificação: o necessário no zoom máximo, sem passar da resolução nativa
    # (acima disso é só interpolação, que o recorte por quadro já faz)
    if c.get("pixel"):
        dw = mv.bw * mv.zmax / _bloco(c)
    else:
        dw = max(mv.bw, min(mv.bw * mv.zmax * 1.05 * float(c.get("zmul", 1.0)), float(sw)))
    dw = max(16, int(round(dw / 2) * 2))
    dh = max(16, int(round(dw * sh / sw / 2) * 2))
    vf = f"fps={FPS},scale={dw}:{dh}:flags=bicubic,setsar=1,tpad=stop_mode=clone:stop_duration=30"
    errf = tempfile.TemporaryFile()
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{de:.3f}", "-i", c["arquivo"], "-vf", vf,
                            "-frames:v", str(n), "-an", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=errf)
    tam = dw * dh * 3
    resample = Image.NEAREST if c.get("pixel") else Image.BICUBIC
    usar_bg = (not mv.cheia) and c.get("fundo", "blur") == "blur"
    ultimo = None
    try:
        for f in range(n):
            buf = dec.stdout.read(tam)
            if buf and len(buf) == tam:
                ultimo = Image.frombuffer("RGB", (dw, dh), buf, "raw", "RGB", 0, 1)
            if ultimo is None:
                ultimo = Image.new("RGB", (dw, dh))
            bg = None
            if usar_bg:
                bg = ImageEnhance.Brightness(ImageOps.fit(ultimo, (640, 360), Image.BILINEAR)
                                             .filter(ImageFilter.GaussianBlur(10))).enhance(0.88)
            canvas = _canvas_base(c, mv, bg, f)
            colar(canvas, ultimo, *(_rect_enf(c, mv, f) if c.get("zmul") else mv.rect(f)), resample)
            if c.get("pb"):
                canvas = _pb(canvas)
            yield canvas
    finally:
        try:
            dec.stdout.close()
        except OSError:
            pass
        try:
            dec.wait(timeout=30)
        except subprocess.TimeoutExpired:
            dec.kill()
        errf.close()


def render_video(c, n, out):
    enc = Encoder(out, n)
    for canvas in com_overlays(c, quadros_video(c, n)):
        enc.put(canvas)
    enc.close()


def render_preto(c, n, out):
    cor = c.get("cor", "#000000").lstrip("#")
    run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c=0x{cor}:s={W}x{H}:r={FPS}",
         "-frames:v", str(n), "-an"] + X264 + [out])


# ----------------------------------------------------------------------------- despacho + cache
def chave(seg, prev_key=None):
    c = dict(seg["cfg"])
    c.pop("_plano", None)
    mt = {}
    for k in ("arquivo",):
        if k in c and os.path.exists(c[k]):
            mt[k] = os.path.getmtime(c[k])
    blob = json.dumps({"c": c, "n": seg["n"], "mt": mt, "prev": prev_key if c["tipo"] in ("meme", "palavra") else None,
                       "v": 5 if c.get("entrada") != "sobe" else 6}, sort_keys=True, default=str)
    return hashlib.sha1(blob.encode()).hexdigest()[:16]


def render_seg(seg, out, prev_clip=None):
    if os.path.exists(out) and os.path.getsize(out) > 0:
        return out
    tmp = out + ".tmp.mp4"
    c, n = seg["cfg"], seg["n"]
    t = c["tipo"]
    for tentativa in (1, 2):   # 1 nova tentativa se o ffmpeg travar/falhar
        try:
            if t == "imagem":
                render_imagem(c, n, tmp)
            elif t == "video":
                render_video(c, n, tmp)
            elif t == "meme":
                render_meme(c, n, tmp, prev_clip)
            elif t == "palavra":
                render_palavra(c, n, tmp, prev_clip)
            elif t == "topico":
                render_topico_cartao(c, n, tmp)
            elif t == "presenca":
                render_presenca(c, n, tmp)
            else:
                render_preto(c, n, tmp)
            break
        except (RuntimeError, OSError):
            if tentativa == 2:
                raise
    os.replace(tmp, out)
    return out


def _job(args):
    seg, out, prev = args
    return render_seg(seg, out, prev)
