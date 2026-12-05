"""Montagem: resolve âncoras em palavras, monta a linha do tempo (base + sobreposições +
inserções que pausam a voz), quebra planos longos, preenche buracos reaproveitando o
último b-roll com outro enquadramento, e gera montagem automática (--auto)."""
import glob
import math
import os
import random
import re
import unicodedata

from .estilos import aplicar
from .util import (AVATAR_PADRAO, AVATAR_RAIO_PADRAO, AZUL, FPS, H, IMG_EXT, VID_EXT, W, dims_video,
                   duracao, ext, log)

PADRAO = {
    "gancho": 40.0,        # primeiros N s: planos de 1-3 s
    "alvo_gancho": 2.0,
    "max_gancho": 3.0,
    "alvo_plano": 5.0,     # miolo: print 3-8 s com UM push contínuo (Diggo ~4 s/plano)
    "max_plano": 8.0,
    "max_imagem_miolo": 12.0,   # imagem no miolo só é quebrada se passar disso
    "fundo_cor": "#000000",
    "meme_dur": 1.4,
    "palavra_dur": 1.6,
    "meme_volume_db": -2.0,
    "musica": None,
    "musica_db_abaixo": 14.0,
}

BASE = ("imagem", "video", "preto", "presenca")
MARCADORES = ("impacto", "topico", "enfase", "cta")   # não ocupam a base


# ----------------------------------------------------------------------------- fala
def norm(s):
    s = unicodedata.normalize("NFD", str(s).lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "", s)


class Fala:
    def __init__(self, palavras):
        self.p = palavras or []
        self.n = [norm(w["w"]) for w in self.p]

    def achar(self, texto, ocorrencia=None, apos=0.0):
        alvo = [norm(x) for x in str(texto).split() if norm(x)]
        if not alvo or not self.p:
            return None
        L = len(alvo)
        hits = [i for i in range(len(self.n) - L + 1) if self.n[i:i + L] == alvo]
        if not hits:  # tolerância: prefixo (whisper às vezes cola pontuação/sufixo)
            hits = [i for i in range(len(self.n) - L + 1)
                    if all(self.n[i + k].startswith(alvo[k]) or alvo[k].startswith(self.n[i + k])
                           for k in range(L)) and self.n[i]]
        if not hits:
            return None
        if isinstance(ocorrencia, int):
            return (hits[ocorrencia - 1], hits[ocorrencia - 1] + L - 1) if 0 < ocorrencia <= len(hits) else None
        for i in hits:
            if self.p[i]["ini"] >= apos - 0.05:
                return (i, i + L - 1)
        return None

    def fim_frase(self, i, gap=0.15, max_pal=14):
        for j in range(i, min(len(self.p), i + max_pal)):
            w = self.p[j]
            if re.search(r"[.!?…;:]$", w["w"]):
                return w["fim"]
            if j + 1 < len(self.p) and self.p[j + 1]["ini"] - w["fim"] >= gap:
                return w["fim"]
        return self.p[min(len(self.p) - 1, i + max_pal - 1)]["fim"]

    def inicio_mais_proximo(self, t, raio=0.45):
        """Para cortar em cima de palavra: início de palavra mais perto de t."""
        best, bd = t, raio
        for w in self.p:
            d = abs(w["ini"] - t)
            if d < bd:
                best, bd = w["ini"], d
            if w["ini"] > t + raio:
                break
        return best

    def inicio_conector(self, t, raio=0.8, raio_palavra=0.45):
        """Corte no estilo opinião: começo de um conector ("então", "só que", "mas"...) a até
        `raio` s de t; sem conector, o início de palavra mais perto (como inicio_mais_proximo)."""
        from .estilos import eh_conector
        best, bd = None, raio
        for i, w in enumerate(self.p):
            if w["ini"] > t + raio:
                break
            d = abs(w["ini"] - t)
            if d <= bd and eh_conector(self, i):
                best, bd = w["ini"], d
        return best if best is not None else self.inicio_mais_proximo(t, raio_palavra)

    def texto_entre(self, a, b):
        return " ".join(w["w"] for w in self.p if a - 0.01 <= w["ini"] < b)

    def frases(self, gap=0.15):
        out, ini, buf = [], None, []
        for k, w in enumerate(self.p):
            if ini is None:
                ini = w["ini"]
            buf.append(w["w"])
            fim = re.search(r"[.!?…]$", w["w"]) or (k + 1 < len(self.p) and self.p[k + 1]["ini"] - w["fim"] >= gap)
            if fim or k == len(self.p) - 1:
                out.append((ini, w["fim"], " ".join(buf)))
                ini, buf = None, []
        return out


# ----------------------------------------------------------------------------- arquivos
def achar_arquivo(nome, base_dir, pastas_extra=(), exts=()):
    if not nome:
        return None
    cands = [nome] if os.path.isabs(nome) else [os.path.join(base_dir, nome)]
    for p in pastas_extra:
        cands.append(os.path.join(p, nome))
    for c in list(cands):
        if not os.path.splitext(c)[1]:
            cands += [c + e for e in exts]
    for c in cands:
        if c and os.path.isfile(c):
            return os.path.abspath(c)
    raise FileNotFoundError(f"arquivo não encontrado: {nome} (procurado em {base_dir} {list(pastas_extra)})")


# ----------------------------------------------------------------------------- âncoras
def _ancora(spec, fala, apos, tipo=None, mapa=None):
    """spec: número | dict com t / t_orig / em / depois / fim_frase (+ocorrencia, mais)."""
    if spec is None:
        return None
    if isinstance(spec, (int, float)):
        return float(spec)
    ofs = float(spec.get("mais", 0.0))
    if "t" in spec:
        return float(spec["t"]) + ofs
    if "t_orig" in spec and mapa:
        from .voz import orig_para_limpo
        return orig_para_limpo(mapa, float(spec["t_orig"])) + ofs
    for k in ("em", "depois", "fim_frase"):
        if k in spec:
            r = fala.achar(spec[k], spec.get("ocorrencia"), apos)
            if r is None:
                log(f"AVISO: palavra '{spec[k]}' (ocorrência {spec.get('ocorrencia', 'próxima')}) "
                    f"não encontrada depois de {apos:.1f}s")
                return None
            i, j = r
            if k == "em":
                if tipo == "meme" and spec.get("colar", "frase") == "frase":
                    return fala.fim_frase(i) + ofs   # meme entra DEPOIS da frase
                return fala.p[i]["ini"] + ofs
            if k == "depois":
                return fala.p[j]["fim"] + ofs
            return fala.fim_frase(i) + ofs
    return None


# ----------------------------------------------------------------------------- variações
def _rng(*k):
    return random.Random("|".join(map(str, k)))


_FOCO_CACHE = {}


def foco_conteudo(arquivo, z):
    """Centro da janela 1/z com mais bordas (texto, rosto, detalhe) numa miniatura 160 px.
    Devolve None se a melhor janela for quase lisa (desvio < 10): fechar ali daria tela vazia."""
    key = (arquivo, round(z, 2))
    if key in _FOCO_CACHE:
        return _FOCO_CACHE[key]
    import numpy as np
    from PIL import Image, ImageFilter
    try:
        with Image.open(arquivo) as im:
            g = im.convert("L")
            w0, h0 = g.size
            tw = 160
            th = max(8, int(round(tw * h0 / w0)))
            g = g.resize((tw, th), Image.BILINEAR)
    except Exception:
        return None
    arr = np.asarray(g, dtype=np.float32)
    ed = np.asarray(g.filter(ImageFilter.FIND_EDGES), dtype=np.float32)
    ed[:1, :] = ed[-1:, :] = 0
    ed[:, :1] = ed[:, -1:] = 0
    ww, wh = max(4, int(tw / z)), max(4, int(th / z))
    ii = ed.cumsum(0).cumsum(1)
    ii = np.pad(ii, ((1, 0), (1, 0)))
    best, bxy = -1.0, None
    for y in range(0, th - wh + 1, 2):
        for x in range(0, tw - ww + 1, 2):
            e = ii[y + wh, x + ww] - ii[y, x + ww] - ii[y + wh, x] + ii[y, x]
            e *= 1.0 - 0.15 * (y + wh / 2) / th      # leve preferência pelo alto (título)
            if e > best:
                best, bxy = e, (x, y)
    if bxy is None:
        return None
    x, y = bxy
    if arr[y:y + wh, x:x + ww].std() < 10:
        r = None
    else:
        r = [round((x + ww / 2) / tw, 3), round((y + wh / 2) / th, 3)]
    _FOCO_CACHE[key] = r
    return r


def variante_imagem(base, k, fx=None):
    """k=0: o movimento pedido; k>=1: outro enquadramento da mesma imagem (só quando o plano
    é quebrado ou volta depois de um 'dur'). Alterna FECHADO / ABERTO para o corte aparecer.
    fx: faixas do estilo (opinião: variante_cheia/variante_janela/variante_push); None = Diggo."""
    v = dict(base)
    if k == 0 or base["mov"] in ("pan_baixo", "parado"):
        return v
    r = _rng(base["arquivo"], k)
    fechado = (k % 2 == 1) != (base["mov"] == "punch")
    v.update(deriva=False, pixel=False)
    if fx:   # estilo opinião: push de 3-6% por plano (planos têm metade da duração)
        pz = float(fx.get("variante_push", 1.04))
        if fechado:
            z = r.uniform(*fx["variante_cheia"]) if base["escala"] == "cheia" else r.uniform(*fx["variante_janela"])
            foco = foco_conteudo(base["arquivo"], z)
            if foco is None:
                v.update(mov="push", z0=1.0, z1=pz, foco=[0.5, 0.5])
            else:
                v.update(mov="push", z0=z, z1=z * pz, foco=foco)
        elif (k // 2) % 2 == 1:
            v.update(mov="push", z0=1.06, z1=1.0, foco=[0.5, 0.45])
        else:
            v.update(mov="push", z0=1.0, z1=1.0 + (pz - 1.0) * 1.25,
                     foco=[r.uniform(0.4, 0.6), r.uniform(0.35, 0.55)], deriva=True)
        return v
    if fechado:     # mais fechado na área com conteúdo, push lento
        z = r.uniform(1.18, 1.3) if base["escala"] == "cheia" else r.uniform(1.3, 1.45)
        foco = foco_conteudo(base["arquivo"], z)
        if foco is None:          # nada para mostrar fechado: plano aberto com push
            v.update(mov="push", z0=1.0, z1=1.06, foco=[0.5, 0.5])
        else:
            v.update(mov="push", z0=z, z1=z * 1.05, foco=foco)
    elif (k // 2) % 2 == 1:   # afastando devagar
        v.update(mov="push", z0=1.12, z1=1.0, foco=[0.5, 0.45])
    else:           # push com deriva leve
        v.update(mov="push", z0=1.0, z1=1.08, foco=[r.uniform(0.4, 0.6), r.uniform(0.35, 0.55)], deriva=True)
    return v


def variante_video(base, k, fx=None):
    """Vídeo quebrado: pula para um trecho novo do clipe (+0,7 s por variante) e alterna
    fechado/aberto. Nunca troca a escala (cheia <-> janela) no meio, que parecia um salto."""
    v = dict(base)
    if k == 0:
        return v
    v["pula"] = 0.7 * k
    if base["mov"] in ("punch", "parado"):
        return v
    if fx:
        pz = float(fx.get("variante_push", 1.04))
        if k % 2 == 1:
            v.update(mov="push", z0=1.2, z1=1.2 * pz, foco=[0.5, 0.42])
        else:
            v.update(mov="push", z0=1.0, z1=1.0 + (pz - 1.0) * 1.25, foco=[0.5, 0.5])
        return v
    if k % 2 == 1:
        v.update(mov="push", z0=1.28, z1=1.28 * 1.04, foco=[0.5, 0.42])
    else:
        v.update(mov="push", z0=1.0, z1=1.07, foco=[0.5, 0.5])
    return v


# ----------------------------------------------------------------------------- linha do tempo
class Timeline:
    def __init__(self):
        self.segs = []          # segmentos de vídeo (render)
        self.inserts = []       # (t_voz, dur) => pausa a voz
        self.eventos = []       # sons: dict(v, arquivo, de, dur, ganho_db)
        self.ducks = []         # (v0, v1, db) abaixa a voz
        self.musica = []        # trechos de música em tempo de vídeo (lib/trilha.py)
        self.impactos = []      # onde a música some/baixa (lib/trilha.py)
        self.total = 0.0


def _eh_graf(p, arq):
    """Gráfico HyperFrames de tela cheia (midia/graf ou "grafico": true no plano)."""
    return bool((p or {}).get("grafico")) or "/graf/" in str(arq or "").replace("\\", "/")


_ENTRADA = {}


def entrada_conteudo(arq, cache_dir=None, limite=0.8):
    """Segundos até o 1º quadro com conteúdo de um gráfico que nasce do preto (fade/slam):
    1º quadro com >= 45% da fração de pixels claros (luma > 60) que ele tem entre 0,5 e 2 s.
    No máximo `limite` s (animação lenta, como o terminal digitando, é conteúdo). Cache por
    arquivo+mtime em <cache_dir>/_entrada_graf.json."""
    try:
        st = os.stat(arq)
    except OSError:
        return 0.0
    key = f"{os.path.abspath(arq)}|{st.st_mtime:.0f}|{st.st_size}"
    disco = None
    if cache_dir:
        disco = os.path.join(cache_dir, "_entrada_graf.json")
        if not _ENTRADA and os.path.exists(disco):
            try:
                import json
                with open(disco, encoding="utf-8") as f:
                    _ENTRADA.update(json.load(f))
            except (OSError, ValueError):
                pass
    if key in _ENTRADA:
        return _ENTRADA[key]
    import subprocess
    import numpy as np
    w, h = 192, 108
    r = subprocess.run(["ffmpeg", "-v", "error", "-t", "2.0", "-i", arq, "-vf",
                        f"fps={FPS},scale={w}:{h},format=gray", "-f", "rawvideo", "-"],
                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    t = 0.0
    a = np.frombuffer(r.stdout, np.uint8)
    if a.size >= w * h * 4:
        a = a[:a.size // (w * h) * w * h].reshape(-1, h, w)
        frac = (a > 60).mean(axis=(1, 2))
        ref = float(np.median(frac[int(0.5 * FPS):])) if len(frac) > int(0.5 * FPS) else float(frac.max())
        if ref > 0.002:
            k = next((i for i, x in enumerate(frac) if x >= 0.45 * ref), 0)
            t = round(min(limite, k / FPS), 3)
    _ENTRADA[key] = t
    if disco:
        try:
            import json
            os.makedirs(cache_dir, exist_ok=True)
            with open(disco, "w", encoding="utf-8") as f:
                json.dump(_ENTRADA, f)
        except OSError:
            pass
    return t


def _cfg_base(p, tipo, base_dir, cfg):
    if tipo == "preto":
        return {"tipo": "preto", "cor": p.get("cor", cfg["fundo_cor"])}
    if tipo == "presenca":   # avatar ASTRO em tela cheia no preto (anel pulsa com a voz)
        av, raio = _avatar(cfg, base_dir)
        c = {"tipo": "presenca", "avatar": av, "avatar_raio": raio, "acento": cfg.get("acento", AZUL), "v": 2}
        if p.get("texto"):
            c["texto"] = str(p["texto"]).upper()
        return c
    arq = achar_arquivo(p["arquivo"], base_dir)
    if tipo == "imagem":
        from PIL import Image
        with Image.open(arq) as im:
            w, h = im.size
        ar = w / h
        mov = p.get("movimento", "pan_baixo" if h / w > 1.9 else "push")
        esc = p.get("escala")
        if esc is None:
            esc = "cheia" if abs(ar - 16 / 9) < 0.18 else (0.5 if mov == "pan_baixo" else 0.88)
        c = {"tipo": "imagem", "arquivo": arq, "mov": mov, "escala": esc,
             "fundo": p.get("fundo", "blur"), "fundo_cor": p.get("cor", cfg["fundo_cor"]),
             "foco": p.get("foco", [0.5, 0.42 if mov == "punch" else 0.5]),
             "pixel": p.get("pixel", False) or False, "deriva": False}
        if mov == "punch":
            z = float(p.get("zoom", 2.0))
            c.update(z0=z, z1=z * 1.02)
        elif mov == "zoom_out":
            c.update(z0=float(p.get("zoom", 1.6)), z1=1.0)
        elif mov == "parado":     # "parado" = push mínimo: print parado é proibido no estilo
            z = float(p.get("zoom", 1.0))
            c.update(z0=z, z1=z * 1.04)
        else:
            z0 = float(p.get("zoom", 1.0))
            c.update(z0=z0, z1=None)   # z1 definido pela duração (taxa ~2%/s)
            if "foco" in p:
                c["deriva"] = True
        if p.get("_cobre"):   # zoom do detalhe: segura a imagem cobrindo a tela (sem borda)
            c["cobre"] = True
        return c
    # vídeo
    w, h = dims_video(arq)
    esc = p.get("escala")
    if esc is None:
        esc = "cheia" if abs(w / h - 16 / 9) < 0.18 else 1.0
    mov = p.get("movimento", "push")
    de0 = p.get("inicio", p.get("de"))
    if de0 is None:
        de0 = 0.0
        if cfg.get("graf_pula_preto") and _eh_graf(p, arq):   # opinião: sem flash preto na entrada
            de0 = entrada_conteudo(arq, cfg.get("_trab"))
    c = {"tipo": "video", "arquivo": arq, "de": float(de0),
         "fundo": p.get("fundo", "blur"), "fundo_cor": p.get("cor", cfg["fundo_cor"]),
         "mov": mov, "escala": esc, "src_wh": [w, h], "foco": p.get("foco", [0.5, 0.42]),
         "pixel": bool(p.get("pixel", False)), "fonte_dur": duracao(arq)}
    if mov == "punch":
        z = float(p.get("zoom", 1.8))
        c.update(z0=z, z1=z * 1.02)
    elif mov == "parado":
        c.update(z0=1.0, z1=1.03)
    else:
        c.update(z0=float(p.get("zoom", 1.0)), z1=None)
    return c


def _vale(t, env, mapa, busca=0.35, passo=0.02):
    """Fim de palavra do whisper chega cedo: antes de pausar a voz, anda até o primeiro vale
    de energia (janela de 20 ms abaixo do nível ativo - 30 dB) em até 0,35 s; senão usa o
    jump cut mais próximo; senão o tempo original."""
    if env is not None and len(env):
        import numpy as np
        ativo = env[env > -45.0]
        ref = 10 * np.log10(np.mean(10 ** (ativo / 10))) if len(ativo) else -20.0
        i0, i1 = int(t / passo), min(len(env), int((t + busca) / passo) + 1)
        for i in range(i0, i1):
            if env[i] < ref - 30.0:
                return max(t, i * passo)
    if mapa:
        cands = [tr["novo_ini"] for tr in mapa.get("trechos", []) if t <= tr["novo_ini"] <= t + busca]
        if cands:
            return min(cands)
    return t


# ----------------------------------------------------------------------------- estilo opinião: helpers
def _avatar(cfg, base_dir):
    """(caminho do avatar, fração do raio usada no recorte circular)."""
    av = cfg.get("avatar")
    if av:
        av = achar_arquivo(av, base_dir)
    else:
        av = AVATAR_PADRAO
    raio = cfg.get("avatar_raio")
    if raio is None:
        raio = AVATAR_RAIO_PADRAO if "b_led" in os.path.basename(av) else 0.5
    return av, float(raio)


def quebrar_titulo(titulo, maxc=12, maxl=4):
    """Frase-título em linhas de até ~12 caracteres (até 2 a mais se equilibrar melhor as
    linhas); "\\n" força a quebra."""
    def guloso(bloco, mc):
        out, cur = [], ""
        for w in bloco.split():
            if cur and len(cur) + 1 + len(w) > mc:
                out.append(cur)
                cur = w
            else:
                cur = (cur + " " + w).strip()
        if cur:
            out.append(cur)
        return out

    linhas = []
    for bloco in str(titulo).split("\n"):
        cands = [guloso(bloco, mc) for mc in range(maxc, maxc + 3)]
        cands = [c for c in cands if c]
        if cands:   # menos linhas e, empatando, linhas de tamanho parecido
            linhas += min(cands, key=lambda c: (len(c), max(map(len, c)) - min(map(len, c))))
    if len(linhas) > maxl:
        linhas = linhas[:maxl - 1] + [" ".join(linhas[maxl - 1:])]
    return linhas


def _detalhe(p, base_dir, cfg):
    """Plano 'detalhe' -> (p1 aberto com push, p2 zoom 2-3x na região) ou (p1, None) se não
    houver região com conteúdo."""
    from PIL import Image
    p1 = {k: v for k, v in p.items() if k not in ("dur", "ate", "movimento", "regiao", "abre", "zoom", "foco",
                                                  "zmin", "zmax")}
    p1.update(movimento="push", _detalhe=True)
    c1 = _cfg_base(p1, "imagem", base_dir, cfg)
    arq = c1["arquivo"]
    with Image.open(arq) as im:
        sw, sh = im.size
    reg = p.get("regiao")
    zmin = float(p.get("zmin", cfg.get("detalhe_zmin", 2.0)))   # "zmin"/"zmax" no plano: faixa própria
    zmax = float(p.get("zmax", cfg.get("detalhe_zmax", 3.0)))
    if c1["escala"] == "cheia":
        s = max(W / sw, H / sh)
    else:
        s = min(W / sw, H / sh) * float(c1["escala"])
    bw, bh = sw * s, sh * s
    if reg:
        x, y, w, h = [float(q) for q in reg]
        z = 0.9 / max(1e-6, max(w * bw / W, h * bh / H))
        foco = [x + w / 2, y + h / 2]
    else:
        foco = foco_conteudo(arq, 2.2)
        if foco is None:
            log(f"AVISO: detalhe em {os.path.basename(arq)}: sem região com conteúdo; fica push")
            return p1, None
        z = 2.2
    z = min(zmax, max(zmin, z))
    p2 = {k: v for k, v in p1.items()}
    p2.update(movimento="punch", zoom=round(z, 3), foco=[round(foco[0], 4), round(foco[1], 4)],
              escala=c1["escala"], _cobre=True)
    return p1, p2


def _quer_pip(it, cfg, c=None):
    """Canto do PIP de presença neste plano de b-roll ('dir'/'esq') ou None."""
    p = it["p"]
    pip = p.get("pip")
    if pip is False or it["tipo"] not in ("imagem", "video"):
        return None
    if pip in (True, "dir", "esq"):
        return "esq" if pip == "esq" else "dir"
    modo = str(cfg.get("presenca", "manual")).lower()
    if modo in ("provas", "sempre") and _zoom_forte(c or it["cfg"], cfg):
        return None
    if modo == "provas":
        if it["tipo"] == "imagem" and (p.get("_detalhe") or it["cfg"].get("escala") != "cheia"):
            return "dir"
    elif modo == "sempre":
        arq = str(it["cfg"].get("arquivo", "")).replace("\\", "/")
        if not (p.get("grafico") or "/graf/" in arq):
            return "dir"
    return None


def _quer_canto(it, c, cfg):
    """O número do tópico (e o título) aparecem neste plano de b-roll? `"canto": false/true` no
    plano decide; senão, com config.topico_esconde_grafico, somem nos gráficos de tela cheia
    (midia/graf ou "grafico": true), que já têm título e número no canto de cima (no YouTopia
    o número também some na tela cheia de b-roll)."""
    p = (it or {}).get("p") or {}
    if p.get("canto") is not None:
        return bool(p["canto"])
    if c.get("tipo") == "meme" and c.get("base"):   # reação com som: decide pelo b-roll de baixo
        c = c["base"]
    if cfg.get("topico_esconde_grafico") and c.get("tipo") == "video":
        if _eh_graf(p, c.get("arquivo")):
            return False
    if _zoom_forte(c, cfg):
        return False
    return True


def _zoom_forte(c, cfg):
    """Zoom de detalhe, punch >= topico_esconde_zoom ou ênfase (P&B/punch-in): o quadro é a
    prova ampliada, e número/PIP por cima cortam o texto (no YouTopia o PIP some no zoom)."""
    lim = cfg.get("topico_esconde_zoom")
    if lim is None:
        return False
    if c.get("cobre") or c.get("pb") or c.get("zmul"):
        return True
    return c.get("mov") == "punch" and float(c.get("z0") or 1.0) >= float(lim) - 1e-6


def nivel_voz(env, n_frames, t_voz, ins_iv, passo=0.02):
    """Nível da voz por quadro de vídeo, 0..1: n = (dB + 42) / 30, ataque 40 ms, soltura 180 ms.
    Dentro das inserções (meme com som, vídeo-prova) n = 0."""
    import numpy as np
    if env is None or not len(env):
        return [0.0] * n_frames
    x = np.clip((np.asarray(env, dtype=np.float64) + 42.0) / 30.0, 0.0, 1.0)
    ka, kr = 1 - math.exp(-passo / 0.04), 1 - math.exp(-passo / 0.18)
    y = np.empty_like(x)
    s = 0.0
    for i, v in enumerate(x):
        s += (v - s) * (ka if v > s else kr)
        y[i] = s
    out = []
    for f in range(n_frames):
        vt = f / FPS
        if any(a <= vt < b for a, b in ins_iv):
            out.append(0.0)
            continue
        i = int(t_voz(vt) / passo)
        out.append(round(float(y[min(len(y) - 1, max(0, i))]), 2))
    return out


def construir(mont, fala, dur_voz, base_dir, memes_img=(), memes_som=(), mapa=None, env=None, estilo=None,
              trab=None):
    estilo = str(estilo or (mont.get("config") or {}).get("estilo") or "diggo").lower()
    cfg = dict(PADRAO)
    aplicar(cfg, estilo)       # "diggo" = {} (PADRAO intocado)
    cfg.update(mont.get("config", {}) or {})
    cfg["estilo"] = estilo
    if trab:
        cfg["_trab"] = trab   # cache de medições (entrada dos gráficos)
    planos = [p for p in mont.get("planos", []) if not p.get("desligado")]
    tl = Timeline()
    tl.topicos = []

    # 1) âncoras -> tempo da voz
    itens, prev_t, prev_fim = [], 0.0, None
    marcas = []   # planos {"tipo": "impacto"}: só mexem na música (ver lib/trilha.py)
    topicos_m, enfases_m, ctas_m = [], [], []   # marcadores do estilo opinião (valem em qualquer estilo)
    detalhes = []
    for i, p in enumerate(planos):
        tipo = p.get("tipo", "imagem")
        spec = {k: p[k] for k in ("t", "t_orig", "em", "depois", "fim_frase", "ocorrencia", "mais", "colar")
                if k in p}
        t = _ancora(spec, fala, prev_t, tipo, mapa) if spec else None
        if tipo in MARCADORES:
            if t is None:
                if tipo != "impacto":
                    log(f"AVISO: {tipo} (plano {i}) sem âncora encontrada; ignorado")
                continue
            t = min(max(0.0, t), dur_voz)
            {"impacto": marcas, "topico": topicos_m, "enfase": enfases_m, "cta": ctas_m}[tipo].append((t, p, i))
            continue
        if tipo == "imagem" and p.get("movimento") == "detalhe":
            p1, p2 = _detalhe(p, base_dir, cfg)
            if p2 is not None:
                detalhes.append((i, p, p2))
            p = p1
        if t is None:
            t = prev_fim if prev_fim is not None else (prev_t + cfg["alvo_plano"] if itens else 0.0)
        t = min(max(0.0, t), dur_voz)
        it = {"i": i, "p": p, "tipo": tipo, "t": t, "fim": None}
        # meme com som SEMPRE pausa a voz ("quando o meme toca, a voz para")
        it["pausa"] = (tipo == "meme" and bool(p.get("som"))) or bool(p.get("pausa", False))
        if it["pausa"]:
            t = min(dur_voz, _vale(t, env, mapa))
            it["t"] = t
        if "ate" in p:
            it["fim"] = _ancora(p["ate"], fala, t, None, mapa)
        elif "dur" in p and tipo in BASE and not it["pausa"]:
            it["fim"] = t + float(p["dur"])
        elif tipo == "presenca" and not it["pausa"]:
            it["fim"] = t + float(cfg.get("presenca_dur", 2.4))
        # duração das sobreposições/inserções (tempo de vídeo)
        if tipo == "meme" or tipo == "palavra" or it["pausa"]:
            d = p.get("dur")
            som = None
            if tipo == "meme" and p.get("som"):
                som = achar_arquivo(p["som"], base_dir, memes_som, (".wav", ".mp3", ".ogg"))
                it["som"] = som
            if d is None:
                if tipo == "meme":
                    d = min(3.0, max(0.5, duracao(som))) if som else cfg["meme_dur"]
                elif tipo == "palavra":
                    d = (it["fim"] - t) if it["fim"] else cfg["palavra_dur"]
                elif tipo == "video":
                    de = float(p.get("inicio", p.get("de", 0.0)))
                    d = min(15.0, duracao(achar_arquivo(p["arquivo"], base_dir)) - de)
                else:
                    d = cfg["alvo_plano"]
            it["d"] = max(1.0 / FPS * 3, float(d))
        itens.append(it)
        prev_t = t
        prev_fim = it["fim"] if it["fim"] is not None else (t + it["d"] if it.get("d") and not it["pausa"] and tipo in BASE else None)
        if detalhes and detalhes[-1][0] == i and not it["pausa"]:
            # detalhe: aberto por `abre` s, depois corte seco para o zoom 2-3x na região
            _, p0, p2 = detalhes[-1]
            abre = float(p0.get("abre", cfg.get("detalhe_abre", 1.0)))
            t2 = t + abre
            if "ate" in p0:
                fim2 = _ancora(p0["ate"], fala, t, None, mapa)
            elif "dur" in p0:
                fim2 = t + float(p0["dur"])
            else:
                fim2 = t2 + float(cfg.get("detalhe_seg", 4.5))
            if fim2 is not None and fim2 - t2 < 0.6:
                continue
            it["fim"] = None
            it2 = {"i": i, "p": p2, "tipo": "imagem", "t": min(t2, dur_voz), "fim": fim2, "pausa": False,
                   "_det_de": it}
            itens.append(it2)
            prev_fim = fim2

    # detalhe cujo zoom cairia depois do próximo plano: fica só o plano aberto
    for it2 in [x for x in itens if x.get("_det_de")]:
        a0 = it2["_det_de"]["t"]
        if any(o is not it2 and o is not it2["_det_de"] and o["tipo"] in BASE and not o["pausa"]
               and a0 < o["t"] <= it2["t"] + 1e-6 for o in itens):
            itens.remove(it2)

    # 2) inserções (pausam a voz): memes com som, vídeo-prova com áudio etc.
    ins = sorted([it for it in itens if it["pausa"]], key=lambda x: (x["t"], x["i"]))
    tl.inserts = [(it["t"], it["d"]) for it in ins]

    def v(t, strict=False):
        s = 0.0
        for ti, di in tl.inserts:
            if ti < t - 1e-6 or (not strict and abs(ti - t) <= 1e-6):
                s += di
        return t + s

    def t_voz(vt):  # inverso aproximado (fora das inserções)
        s = 0.0
        for ti, di in tl.inserts:
            if v(ti, strict=True) + di <= vt + 1e-6:
                s += di
        return vt - s

    total = dur_voz + sum(d for _, d in tl.inserts)
    tl.total = total

    over = []
    for it in ins:
        vs = v(it["t"], strict=True) + sum(o["d"] for o in ins if abs(o["t"] - it["t"]) <= 1e-6 and o["i"] < it["i"])
        over.append([vs, vs + it["d"], it])
    ins_iv = [(o[0], o[1]) for o in over]   # inserções em tempo de vídeo (nível da voz = 0)
    sobres = []   # memes "sobe" sem fundo e sem pausa: desenhados POR CIMA do b-roll (não furam a base)
    for it in itens:
        if it["tipo"] in ("meme", "palavra") and not it["pausa"]:
            vs = v(it["t"])
            p_ = it["p"]
            if it["tipo"] == "meme" and p_.get("entrada") == "sobe" and "fundo" not in p_:
                sobres.append([vs, vs + it["d"], it])
                continue
            over.append([vs, vs + it["d"], it])
    # tópicos numerados: cartão no preto (fura a base, a voz continua) + número no canto depois
    topicos = []
    cont = 0
    for t, p, i in sorted(topicos_m, key=lambda x: x[0]):
        cont += 1
        num = str(p.get("numero", cont))
        try:
            cont = int(num)
        except ValueError:
            pass
        vs = v(t)
        card = float(p.get("cartao_dur", cfg.get("topico_cartao", 1.4))) if p.get("cartao", True) else 0.0
        tp = {"i": i, "p": p, "tipo": "topico", "t": t, "d": card, "pausa": False, "vs": vs,
              "numero": num, "linhas": quebrar_titulo(p.get("titulo", "")),
              "fim": _ancora(p["ate"], fala, t, None, mapa) if "ate" in p else None}
        topicos.append(tp)
        if card > 0:
            over.append([vs, vs + card, tp])
        mus = p.get("musica", cfg.get("topico_musica", "sai"))
        if mus and card > 0:   # cada cartão vira um impacto de música
            d = {"dur": card}
            if p.get("musica_som"):
                d["som"] = p["musica_som"]
            if str(mus).lower() == "baixa":
                d["nivel_db"] = float(p.get("musica_nivel_db", -12.0))
            marcas.append((t, d, i))
    over.sort(key=lambda o: (o[0], o[2]["i"]))
    for a, b in zip(over, over[1:]):
        if a[1] > b[0]:
            a[1] = b[0]
    over = [o for o in over if o[1] - o[0] > 1.0 / FPS and o[0] < total]

    _avisos(itens, over, total, cfg, enfases_m, topicos_m)

    # 3) camada base. Cada trecho de base é um GRUPO de movimento: o push corre do começo ao
    # fim do grupo, e um pedaço retomado depois de meme/palavra continua o mesmo movimento.
    bases = sorted([it for it in itens if it["tipo"] in BASE and not it["pausa"]], key=lambda x: (x["t"], x["i"]))
    if not bases:
        log("AVISO: nenhum plano de imagem/vídeo; usando tela preta")
        bases = [{"i": -1, "p": {"tipo": "preto"}, "tipo": "preto", "t": 0.0, "fim": None}]
    for it in bases:
        it["cfg"] = _cfg_base(it["p"], it["tipo"], base_dir, cfg)
        it["vs"] = v(it["t"])
    bases[0]["vs"] = 0.0
    grupos, kc = [], {}

    def novo_grupo(it):
        k = kc.get(id(it), 0)
        kc[id(it)] = k + 1
        grupos.append({"it": it, "k": k})
        return len(grupos) - 1

    base_iv = []  # (vs, ve, item, retoma, grupo)
    for k, it in enumerate(bases):
        nxt = bases[k + 1]["vs"] if k + 1 < len(bases) else total
        ve = nxt
        if it["fim"] is not None:
            ve = min(nxt, v(it["fim"], strict=True))
        if ve - it["vs"] > 0.5 / FPS:
            base_iv.append((it["vs"], ve, it, False, novo_grupo(it)))
        if nxt - ve > 2.0 / FPS:   # buraco depois de 'dur'/'ate': volta ao último b-roll (nunca a um preto)
            src = it
            if it["tipo"] in ("preto", "presenca"):   # depois de preto/presença: volta ao b-roll
                src = next((b for b in reversed(bases[:k]) if b["tipo"] not in ("preto", "presenca")),
                           bases[k + 1] if k + 1 < len(bases) else it)
            # pan/parado não têm outro enquadramento: o buraco só estende o mesmo movimento
            mesmo = src is it and it["cfg"].get("mov") in ("pan_baixo", "parado") and base_iv                 and base_iv[-1][2] is it
            base_iv.append((ve, nxt, src, True, base_iv[-1][4] if mesmo else novo_grupo(src)))

    # 4) fura a base com as sobreposições (o pedaço retomado fica no MESMO grupo)
    pecas = []
    for a, b, it, fill, g in base_iv:
        cur, retoma = a, fill
        for oa, ob, _ in over:
            if ob <= cur or oa >= b:
                continue
            if oa > cur:
                pecas.append((cur, oa, it, retoma, g))
            cur, retoma = max(cur, ob), True
        if b > cur:
            pecas.append((cur, b, it, retoma, g))

    # 5) quebra planos longos: no gancho 1-3 s; no miolo só vídeo (trecho novo do clipe) ou
    # imagem muito longa. Print no miolo fica 3-8 s com um push só, como no Diggo.
    def pode_dividir(it, a, D):
        p, c = it["p"], it["cfg"]
        if "dividir" in p:
            return bool(p["dividir"])
        if c["tipo"] not in ("imagem", "video") or c["mov"] in ("pan_baixo", "parado", "punch"):
            return False
        if c["tipo"] == "video" or a < cfg["gancho"]:
            return True
        return D > float(cfg["max_imagem_miolo"])

    def corte_em_palavra(c, a, b):
        if not fala.p:
            return c
        tv = (fala.inicio_conector(t_voz(c), float(cfg["conector_raio"])) if cfg.get("conector_raio")
              else fala.inicio_mais_proximo(t_voz(c)))
        cv = v(tv)
        return cv if a + 0.6 < cv < b - 0.6 else c

    gmax = cfg.get("graf_max")
    final_base = []
    for a, b, it, ret, g in pecas:
        D = b - a
        if (gmax and it["cfg"]["tipo"] == "video" and D > float(gmax) and it["p"].get("dividir_graf") is not False
                and _eh_graf(it["p"], it["cfg"].get("arquivo"))):
            # opinião: gráfico parado > graf_max s vira slide. Quebra em pedaços de ~3,5 s (corte em
            # palavra); o gráfico continua de onde estava e cada pedaço alterna um reenquadramento
            # leve (1,06x, centro), como o corte de câmera do YouTopia. "dividir_graf": false desliga.
            n = max(2, int(round(D / 3.5)))
            pts = [a] + sorted(corte_em_palavra(a + D * q / n, a, b) for q in range(1, n)) + [b]
            zr = float(cfg.get("graf_reenquadra", 1.06))
            for q in range(len(pts) - 1):
                it2 = it
                if q > 0:   # item próprio: grupo novo sem "variante" (que pularia 0,7 s e fecharia 1,2x)
                    it2 = dict(it)
                    if q % 2 == 1:
                        it2["cfg"] = dict(it["cfg"], z0=round(it["cfg"]["z0"] * zr, 4), foco=[0.5, 0.5])
                final_base.append((pts[q], pts[q + 1], it2, ret or q > 0, g if q == 0 else novo_grupo(it2)))
            continue
        gancho = a < cfg["gancho"]
        mx = float(it["p"].get("max", cfg["max_gancho"] if gancho else cfg["max_plano"]))
        alvo = cfg["alvo_gancho"] if gancho else cfg["alvo_plano"]
        if D > mx and pode_dividir(it, a, D):
            n = max(2, int(round(D / alvo)))
            cortes = [a + D * q / n for q in range(1, n)]
            # corta em cima de palavra quando dá
            cortes2 = []
            for c in cortes:
                if not fala.p:
                    tv = t_voz(c)
                elif cfg.get("conector_raio"):   # opinião: corte de preferência num conector
                    tv = fala.inicio_conector(t_voz(c), float(cfg["conector_raio"]))
                else:
                    tv = fala.inicio_mais_proximo(t_voz(c))
                cv = v(tv)
                cortes2.append(cv if a + 0.6 < cv < b - 0.6 else c)
            pts = [a] + sorted(cortes2) + [b]
            for q in range(len(pts) - 1):
                final_base.append((pts[q], pts[q + 1], it, ret or q > 0, g if q == 0 else novo_grupo(it)))
        else:
            final_base.append((a, b, it, ret, g))

    # 5b) ênfases: corte seco nas bordas; o pedaço de dentro ganha P&B e/ou punch-in (zmul)
    enf_iv = []
    for t, p, i in sorted(enfases_m, key=lambda x: x[0]):
        dur = min(4.0, max(0.8, float(p.get("dur", 2.5))))
        fx = {}
        zm = p.get("zoom")
        if zm is True:
            zm = cfg.get("enfase_zoom", 1.7)
        if zm:
            fx["zmul"] = round(float(zm), 3)
            fx["foco_enf"] = [float(q) for q in p.get("foco", [0.5, 0.45])]
        if p.get("pb", not zm):
            fx["pb"] = True
        enf_iv.append((v(t), v(min(dur_voz, t + dur), strict=True), fx))
    if enf_iv:
        nb = []
        for a, b, it, ret, g in final_base:
            if it["cfg"]["tipo"] not in ("imagem", "video"):
                nb.append((a, b, it, ret, g, None))
                continue
            cur, primeiro = a, True
            for ea, eb, fx in enf_iv:
                if eb <= cur or ea >= b:
                    continue
                ea, eb = max(ea, cur), min(eb, b)
                if ea - cur < 0.5:      # sobra curta antes: a ênfase começa no corte
                    ea = cur
                if b - eb < 0.5:        # sobra curta depois: vai até o corte
                    eb = b
                if ea > cur:
                    nb.append((cur, ea, it, ret if primeiro else False, g, None))
                    primeiro = False
                nb.append((ea, eb, it, ret if primeiro else False, g, fx))
                primeiro = False
                cur = eb
            if b > cur:
                nb.append((cur, b, it, ret if primeiro else False, g, None))
        final_base = nb
    else:
        final_base = [(a, b, it, ret, g, None) for a, b, it, ret, g in final_base]

    # 6) junta tudo, quantiza em quadros
    todos = [(a, b, it, ret, False, g, fx) for a, b, it, ret, g, fx in final_base] + \
            [(a, b, it, False, True, None, None) for a, b, it in over]
    todos.sort(key=lambda x: x[0])
    segs = []
    vfx = None
    if any(k in cfg for k in ("variante_cheia", "variante_janela", "variante_push")):
        vfx = {"variante_cheia": [1.15, 1.25], "variante_janela": [1.25, 1.35], "variante_push": 1.04}
        vfx.update({k: cfg[k] for k in vfx if k in cfg})
    min_q = int(cfg.get("min_quadros", 3))   # opinião: 8 (sobra de 0,1 s antes de um cartão piscava)
    for a, b, it, ret, is_over, g, efx in todos:
        f0, f1 = int(round(a * FPS)), int(round(b * FPS))
        if f1 - f0 < 1:
            continue
        if f1 - f0 < min_q and segs and not is_over:   # sobra mínima de b-roll vira parte do anterior
            segs[-1]["f1"] = f1
            continue
        p = it["p"]
        if not is_over:
            c = it["cfg"]
            k = grupos[g]["k"]
            if c["tipo"] == "imagem":
                rc = variante_imagem(c, k, vfx)
            elif c["tipo"] == "video":
                rc = variante_video(c, k, vfx)
                rc["de"] = c["de"] + max(0.0, t_voz(a) - it["t"]) + rc.pop("pula", 0.0)
                if not p.get("mudo", True):
                    tl.eventos.append({"v": f0 / FPS, "arquivo": c["arquivo"], "de": rc["de"],
                                       "dur": (f1 - f0) / FPS,
                                       "ganho_db": float(p.get("volume_db", -14.0))})
            else:
                rc = dict(c)
        else:
            tipo = it["tipo"]
            if tipo == "meme":
                sobe = p.get("entrada") == "sobe"
                rc = {"tipo": "meme", "arquivo": achar_arquivo(p["arquivo"], base_dir, memes_img,
                                                               (".png", ".jpg", ".webp")),
                      "fundo": p.get("fundo", "blur"), "fundo_cor": p.get("cor", cfg["fundo_cor"]),
                      "escala": float(p.get("escala", 0.6 if sobe else 0.42)),
                      "entrada": p.get("entrada", "seco")}
                if sobe:   # "brota" de baixo por cima do b-roll, que continua rodando por baixo
                    rc.update(pos=p.get("pos", "dir"), contorno=bool(p.get("contorno", True)),
                              sobre=p.get("fundo") is None)
                if it.get("som"):   # sempre com a voz pausada (ver it["pausa"])
                    tl.eventos.append({"v": f0 / FPS, "arquivo": it["som"], "de": 0.0,
                                       "dur": (f1 - f0) / FPS,
                                       "ganho_db": float(p.get("volume_db", cfg["meme_volume_db"]))})
            elif tipo == "palavra":
                rc = {"tipo": "palavra", "texto": str(p.get("texto", "")).upper(),
                      "tamanho": int(p.get("tamanho", 190)), "cor": p.get("cor", "#FFFFFF"),
                      "fundo": p.get("fundo", "blur"), "fundo_cor": p.get("cor_fundo", cfg["fundo_cor"]),
                      "anim": bool(p.get("anim", True)), "fade": bool(p.get("fade", False)),
                      "pos": p.get("pos", "centro")}
            elif tipo == "topico":   # cartão de entrada do tópico (número grande + título no preto)
                rc = {"tipo": "topico", "numero": it["numero"], "linhas": it["linhas"],
                      "acento": cfg.get("acento", AZUL), "fundo_cor": p.get("cor_fundo", cfg["fundo_cor"])}
            else:   # inserção de vídeo/imagem que pausa a voz
                rc = _cfg_base(p, tipo, base_dir, cfg)
                if tipo == "video" and not p.get("mudo", False):
                    tl.eventos.append({"v": f0 / FPS, "arquivo": rc["arquivo"], "de": rc["de"],
                                       "dur": (f1 - f0) / FPS, "ganho_db": float(p.get("volume_db", 0.0))})
        if efx:
            rc.update(efx)
        rc["_plano"] = it["i"]
        segs.append({"f0": f0, "f1": f1, "cfg": rc, "retoma": bool(ret) and not is_over, "grupo": g,
                     "texto": fala.texto_entre(t_voz(a), t_voz(b)) if fala.p else "", "_it": it})

    # contíguo e sem buracos
    for s, n in zip(segs, segs[1:]):
        s["f1"] = n["f0"]
    if segs:
        segs[0]["f0"] = 0
        segs[-1]["f1"] = int(round(total * FPS))
    segs = [s for s in segs if s["f1"] > s["f0"]]
    # sobras curtas (< 0,7 s) da base retomada entre sobreposições/planos viram "pisca":
    # o plano anterior (meme, palavra, punch...) segura até o próximo corte.
    MIN_RET = int(round(0.7 * FPS))
    limpos = []
    for s in segs:
        if limpos and s.get("retoma") and s["f1"] - s["f0"] < MIN_RET:
            limpos[-1]["f1"] = s["f1"]
            continue
        limpos.append(s)
    segs = limpos
    # extensão de cada grupo de movimento (em quadros) -> t_ofs / T_mov de cada pedaço
    ext_g = {}
    for s in segs:
        g = s["grupo"]
        if g is not None:
            e = ext_g.setdefault(g, [s["f0"], s["f1"]])
            e[0], e[1] = min(e[0], s["f0"]), max(e[1], s["f1"])
    for k, s in enumerate(segs):
        s["id"] = k
        s["n"] = s["f1"] - s["f0"]
        c = s["cfg"]
        if c["tipo"] in ("imagem", "video"):
            if s["grupo"] is not None:
                g0, g1 = ext_g[s["grupo"]]
                c["t_ofs"] = round((s["f0"] - g0) / FPS, 4)
                c["T_mov"] = round((g1 - g0) / FPS, 4)
            if c.get("z1") is None:
                dur = c.get("T_mov") or s["n"] / FPS
                if "push_taxa" in cfg:   # estilo opinião: 3-6% por plano
                    c["z1"] = c["z0"] * (1.0 + min(float(cfg.get("push_max", 0.06)),
                                                   max(float(cfg.get("push_min", 0.03)),
                                                       float(cfg["push_taxa"]) * dur)))
                else:
                    c["z1"] = c["z0"] * (1.0 + min(0.12, max(0.04, 0.02 * dur)))
        if c["tipo"] in ("meme", "palavra"):
            c["bg_de"] = k - 1 if k > 0 else None
    # meme "sobe" (sem fundo pedido): o b-roll anterior continua rodando por baixo, do ponto
    # exato onde parou (mesmo movimento; vídeo segue do quadro seguinte)
    for k, s in enumerate(segs):
        c = s["cfg"]
        if c["tipo"] != "meme" or not c.get("sobre") or k == 0:
            continue
        pv = segs[k - 1]
        pc = pv["cfg"]
        if pc["tipo"] not in ("imagem", "video"):
            continue
        b = {kk: vv for kk, vv in pc.items() if kk not in ("_plano", "overlays")}
        d_prev = pv["n"] / FPS
        if "t_ofs" in b:
            b["t_ofs"] = round(b["t_ofs"] + d_prev, 4)
        else:
            b["t_ofs"], b["T_mov"] = round(d_prev, 4), round(d_prev + s["n"] / FPS, 4)
        if b["tipo"] == "video":
            b["de"] = b["de"] + d_prev
        c["base"] = b
    # presença ASTRO: PIP nos planos de prova (config.presenca / "pip") + nível da voz por quadro
    nF = int(round(total * FPS))
    pip_pos = {}
    for k, s in enumerate(segs):
        if s["cfg"]["tipo"] in ("imagem", "video"):
            pos = _quer_pip(s["_it"], cfg, s["cfg"])
            if pos:
                pip_pos[k] = pos
    cada = int(cfg.get("pip_cada", 0) or 0)
    if cada > 1 and pip_pos:
        # opinião: o PIP é "o narrador apontando a prova", não marca d'água. No máximo 1 a cada
        # `pip_cada` prints e nunca em 2 planos seguidos; entra antes se a fala aponta ("olha",
        # "aqui", "esse"...). "pip": true no plano sempre vale.
        from .estilos import RE_APONTA, _n
        filtrado, desde, ult = {}, cada - 1, -10
        for k in sorted(pip_pos):
            forcado = segs[k]["_it"]["p"].get("pip") in (True, "dir", "esq")
            aponta = bool(RE_APONTA.search(_n(segs[k].get("texto", ""))))
            curto = segs[k]["f1"] - segs[k]["f0"] < int(1.4 * FPS)   # pop de 0,2 s num plano de 1 s pisca
            if forcado or (not curto and k - ult > 1 and (desde >= cada - 1 or aponta)):
                filtrado[k] = pip_pos[k]
                ult, desde = k, 0
            else:
                desde += 1
        pip_pos = filtrado
    niv = None
    if pip_pos or any(s["cfg"]["tipo"] == "presenca" for s in segs):
        niv = nivel_voz(env, nF, t_voz, ins_iv)
    # memes "sobe" por cima: cada clipe de b-roll que cruza o intervalo ganha um "overlays"
    # com o recorte e o quadro da animação (a reação atravessa cortes do b-roll sem atrasá-los)
    for a, b, it in sorted(sobres, key=lambda o: o[0]):
        p = it["p"]
        f0, f1 = int(round(a * FPS)), int(round(b * FPS))
        if f1 - f0 < 3:
            continue
        pos = p.get("pos", "dir")
        if pip_pos and pos == "dir" and any(pip_pos.get(k) == "dir" for k, s in enumerate(segs)
                                            if s["f1"] > f0 and s["f0"] < f1):
            pos = "esq"   # com o PIP no canto direito, a reação brota do outro lado
        ov = {"arquivo": achar_arquivo(p["arquivo"], base_dir, memes_img, (".png", ".jpg", ".webp")),
              "escala": float(p.get("escala", 0.6)), "pos": pos,
              "contorno": bool(p.get("contorno", True)), "n_total": f1 - f0}
        usado = False
        for s in segs:
            if s["f1"] <= f0 or s["f0"] >= f1:
                continue
            if s["cfg"]["tipo"] not in ("imagem", "video"):
                log(f"AVISO: reação '{os.path.basename(ov['arquivo'])}' em {a:.1f}s cruza um "
                    f"{s['cfg']['tipo']}: some durante ele")
                continue
            o = dict(ov, k0=max(f0, s["f0"]) - f0, s0=max(f0, s["f0"]) - s["f0"],
                     s1=min(f1, s["f1"]) - s["f0"])
            s["cfg"].setdefault("overlays", []).append(o)
            usado = True
        if not usado:
            log(f"AVISO: reação '{os.path.basename(ov['arquivo'])}' em {a:.1f}s não tem b-roll por baixo")

    # tópicos: número no canto (+ título por ~12 s) em todo b-roll até o próximo tópico
    for kt, tp in enumerate(topicos):
        p = tp["p"]
        fs = int(round(tp["vs"] * FPS))
        fe = fs
        if tp["d"] > 0:
            cs = [s for s in segs if s["cfg"]["tipo"] == "topico" and s["cfg"].get("_plano") == tp["i"]]
            fe = cs[-1]["f1"] if cs else int(round((tp["vs"] + tp["d"]) * FPS))
        if tp["fim"] is not None:
            fend = int(round(v(tp["fim"], strict=True) * FPS))
        elif kt + 1 < len(topicos):
            fend = int(round(topicos[kt + 1]["vs"] * FPS))
        else:
            fend = nF
        ob = {"kind": "topico", "numero": tp["numero"], "linhas": tp["linhas"], "voa": tp["d"] > 0,
              "titulo_dur": float(p.get("titulo_dur", cfg.get("topico_titulo_dur", 12.0))), "v": 3}
        if cfg.get("topico_placa"):   # render mede o canto no 1º quadro: placa escura / some no HUD
            ob.update(v=4, placa=True)
        vis = []   # (seg, visível?) no trecho do tópico, em ordem
        for s in segs:
            if s["f1"] <= fe or s["f0"] >= fend:
                continue
            # b-roll, e a reação "sobe" com o b-roll continuando por baixo (meme com som)
            broll = s["cfg"]["tipo"] in ("imagem", "video") or (s["cfg"]["tipo"] == "meme" and s["cfg"].get("base"))
            vis.append([s, bool(broll) and _quer_canto(s.get("_it"), s["cfg"], cfg)])
        mv = float(cfg.get("topico_min_visivel", 0) or 0)
        if mv > 0:
            # número que aparece por < mv s entre dois sumiços pisca: some junto (o 1º trecho,
            # onde ele pousa vindo do cartão, e um "canto": true explícito ficam)
            k = 0
            while k < len(vis):
                if not vis[k][1]:
                    k += 1
                    continue
                j = k
                while j + 1 < len(vis) and vis[j + 1][1]:
                    j += 1
                a_ = max(fe, vis[k][0]["f0"])
                b_ = min(fend, vis[j][0]["f1"])
                primeiro = vis[k][0]["f0"] <= fe + 1
                if (b_ - a_) / FPS < mv and not primeiro:
                    for q in range(k, j + 1):
                        if (vis[q][0].get("_it") or {}).get("p", {}).get("canto") is not True:
                            vis[q][1] = False
                k = j + 1
        for s, ok in vis:
            if not ok:
                continue
            s0, s1 = max(fe, s["f0"]) - s["f0"], min(fend, s["f1"]) - s["f0"]
            o = dict(ob, s0=s0, s1=s1, r0=s["f0"] + s0 - fe)
            if ob.get("placa"):
                base = s["cfg"].get("base") if s["cfg"]["tipo"] == "meme" else s["cfg"]
                o["fonte"] = (base or {}).get("tipo", "imagem")
            s["cfg"].setdefault("overlays", []).append(o)
        tl.topicos.append({"numero": tp["numero"], "titulo": " ".join(tp["linhas"]),
                           "v0": round(fs / FPS, 2), "canto": round(fe / FPS, 2), "v1": round(fend / FPS, 2)})
    # PIP de presença e nível da voz da presença em tela cheia
    if niv is not None:
        av, araio = _avatar(cfg, base_dir)
        for k, pos in pip_pos.items():
            s = segs[k]
            o = {"kind": "pip", "pos": pos, "nivel": niv[s["f0"]:s["f1"]], "pop": (k - 1) not in pip_pos,
                 "avatar": av, "avatar_raio": araio, "diam": float(cfg.get("pip_diam", 0.16)),
                 "acento": cfg.get("acento", AZUL)}
            if cfg.get("pip_auto_lado"):
                # render escolhe o canto de baixo com menos texto (ou tira o PIP se os dois têm);
                # com reação "sobe" no plano ou canto pedido no plano, o lado fica o daqui
                fixo = (s["_it"]["p"].get("pip") in (True, "dir", "esq")
                        or any(ov.get("kind", "reacao") == "reacao" for ov in s["cfg"].get("overlays") or []))
                o.update(v=2, auto_lado=not fixo)
            s["cfg"].setdefault("overlays", []).append(o)
        for s in segs:
            if s["cfg"]["tipo"] == "presenca":
                s["cfg"]["nivel"] = niv[s["f0"]:s["f1"]]
    # CTA: pílula por cima do b-roll (a voz não pausa); o PIP some enquanto ela está na tela
    for t, p, i in sorted(ctas_m, key=lambda x: x[0]):
        a = v(t)
        f0 = int(round(a * FPS))
        f1 = min(nF, int(round((a + float(p.get("dur", cfg.get("cta_dur", 3.2)))) * FPS)))
        if f1 - f0 < 6:
            continue
        av, araio = _avatar(cfg, base_dir)
        ov = {"kind": "cta", "texto": str(p.get("texto", "INSCREVA-SE")).upper(), "n_total": f1 - f0, "v": 2,
              "avatar": av, "avatar_raio": araio, "acento": cfg.get("acento", AZUL)}
        usado = False
        for s in segs:
            if s["f1"] <= f0 or s["f0"] >= f1:
                continue
            if s["cfg"]["tipo"] not in ("imagem", "video", "presenca"):
                log(f"AVISO: CTA em {a:.1f}s cruza um {s['cfg']['tipo']}: some durante ele")
                continue
            s["cfg"].setdefault("overlays", []).append(
                dict(ov, k0=max(f0, s["f0"]) - f0, s0=max(f0, s["f0"]) - s["f0"], s1=min(f1, s["f1"]) - s["f0"]))
            usado = True
        if not usado:
            log(f"AVISO: CTA em {a:.1f}s não tem b-roll por baixo")
    for s in segs:
        s.pop("_it", None)
    tl.segs = segs
    # música em trechos (config.musica lista) e impactos (config.impactos, "musica": "sai",
    # planos {"tipo": "impacto"}, cartões de tópico): preenche tl.musica / tl.impactos e os sons
    from .trilha import resolver
    resolver(tl, cfg, itens, [(t, p) for t, p, _ in marcas], segs, v, fala, mapa, base_dir, _ancora)
    if cfg.get("estilo") == "opiniao":
        _avisos_opiniao(segs, tl, cfg, topicos)
    return tl, cfg


def _avisos_opiniao(segs, tl, cfg, topicos):
    """Avisos do estilo opinião depois da linha do tempo pronta: cartões pretos em sequência,
    palavra-chave que repete o título do tópico ativo e SFX demais."""
    def cartao(c):
        if c["tipo"] in ("palavra", "topico", "preto"):   # presença (narrador) não conta
            return True
        return c["tipo"] == "video" and _eh_graf({}, c.get("arquivo"))

    def ident(c):
        return (c["tipo"], c.get("arquivo") or c.get("texto") or c.get("numero"), c.get("_plano"))

    mx = int(cfg.get("max_cartoes_seguidos", 0) or 0)
    if mx:
        run, ini = [], None
        for s in segs + [None]:
            c = s["cfg"] if s else None
            if c is not None and cartao(c):
                if not run:
                    ini = s["f0"] / FPS
                if not run or run[-1] != ident(c):
                    run.append(ident(c))
                fim = s["f1"] / FPS
                continue
            if len(run) > mx:
                log(f"AVISO: {len(run)} cartões de fundo preto seguidos em {ini:.1f}-{fim:.1f}s "
                    f"({fim - ini:.1f}s); o estilo pede no máximo {mx} (ponha uma prova no meio)")
            run = []
    for tp in topicos:
        tit = _norm_txt(" ".join(tp["linhas"]))
        for s in segs:
            c = s["cfg"]
            if c["tipo"] == "palavra" and len(_norm_txt(c.get("texto", ""))) >= 4 \
                    and _norm_txt(c.get("texto", "")) in tit:
                log(f"AVISO: palavra-chave '{c['texto']}' em {s['f0'] / FPS:.1f}s repete o título do "
                    f"tópico {tp['numero']} ('{' '.join(tp['linhas'])}')")
    com_som = [i for i in getattr(tl, "impactos", []) if i.get("som")]
    mins = max(tl.total / 60.0, 1e-6)
    smax = float(cfg.get("sfx_max_min", 0) or 0)
    if smax and len(com_som) / mins > smax:
        log(f"AVISO: {len(com_som)} impactos com som em {mins:.1f} min ({len(com_som) / mins:.1f}/min); "
            f"o estilo pede ~{smax:g}/min (cartões de tópico + 1 por bloco)")


def _norm_txt(s):
    return " ".join(norm(s).split())


def _avisos(itens, over, total, cfg=None, enfases=(), topicos=()):
    """Avisos de estilo: palavra-chave demais/colada, meme sonoro demais; no estilo opinião
    também P&B, punch-in de ênfase, presença em tela cheia e tópicos."""
    cfg = cfg or {}
    op = cfg.get("estilo") == "opiniao"
    mins = max(total / 60.0, 1e-6)
    gap = float(cfg.get("palavra_intervalo", 12.0)) if op else 6.0
    pmax = float(cfg.get("palavra_max_min", 1.5)) if op else 4.0
    smax = float(cfg.get("meme_som_max_min", 0.5)) if op else 1.0
    pal = sorted(o[0] for o in over if o[2]["tipo"] == "palavra")
    for a, b in zip(pal, pal[1:]):
        if b - a < gap:
            log(f"AVISO: duas palavras-chave a {b - a:.1f}s uma da outra ({a:.1f}s e {b:.1f}s); "
                f"o estilo pede uma de cada vez, espaçadas")
    if len(pal) / mins > pmax:
        log(f"AVISO: {len(pal)} palavras-chave em {mins:.1f} min ({len(pal) / mins:.1f}/min); "
            f"use {'até 1,5' if op else '2-4'}/min")
    som = [it for it in itens if it["tipo"] == "meme" and it.get("som")]
    if len(som) >= 2 and len(som) / mins > smax:
        log(f"AVISO: {len(som)} memes com som em {mins:.1f} min ({len(som) / mins:.1f}/min); "
            f"o estilo pede no máximo ~{smax:g}/min")
    pb = [t for t, p, _ in enfases if p.get("pb", not p.get("zoom"))]
    if len(pb) > int(cfg.get("max_pb", 2)):
        log(f"AVISO: {len(pb)} ênfases em P&B; o estilo pede no máximo {int(cfg.get('max_pb', 2))} por vídeo")
    zm = [t for t, p, _ in enfases if p.get("zoom")]
    if len(zm) >= 2 and len(zm) / mins > 1.0:
        log(f"AVISO: {len(zm)} punch-ins de ênfase em {mins:.1f} min; o estilo pede ~1/min")
    pres = sorted(it["t"] for it in itens if it["tipo"] == "presenca")
    gap_p = float(cfg.get("presenca_intervalo", 60.0))
    for a, b in zip(pres, pres[1:]):
        if b - a < gap_p:
            log(f"AVISO: duas presenças em tela cheia a {b - a:.0f}s ({a:.1f}s e {b:.1f}s); o estilo pede >= {gap_p:.0f}s")
    if op and len(topicos) == 1:
        log("AVISO: só 1 tópico marcado; a lista numerada pede pelo menos 2")


# ----------------------------------------------------------------------------- auto
def montagem_auto(pasta, fala, dur_voz, memes_img_dir=None, gancho=40.0, seed=7, estilo=None):
    """Rascunho: distribui imagens/vídeos da pasta a cada 3,5-5 s (1-3 s no gancho),
    alternando movimentos; põe um meme mudo no fim de frase a cada ~35 s.
    estilo="opiniao": ver _auto_opiniao (o ramo Diggo abaixo fica idêntico)."""
    if str(estilo or "diggo").lower() == "opiniao":
        return _auto_opiniao(pasta, fala, dur_voz, memes_img_dir, seed)
    from PIL import Image
    r = random.Random(seed)
    midias = sorted(f for f in glob.glob(os.path.join(pasta, "*")) if ext(f) in IMG_EXT | VID_EXT)
    if not midias:
        raise SystemExit(f"--auto: nenhuma imagem/vídeo em {pasta}")
    info = {}
    for f in midias:
        if ext(f) in IMG_EXT:
            with Image.open(f) as im:
                info[f] = ("img", im.size)
        else:
            info[f] = ("vid", duracao(f))
    planos, t, i, ultimo_meme = [], 0.0, 0, 8.0
    pos_video = {}
    frases = fala.frases() if fala.p else []
    while t < dur_voz - 0.6:
        alvo = r.uniform(1.4, 2.6) if t < gancho else r.uniform(3.5, 5.0)
        f = midias[i % len(midias)]
        i += 1
        kind, meta = info[f]
        rel = os.path.relpath(f, pasta).replace("\\", "/")
        if kind == "img":
            w, h = meta
            if h / w > 1.9:
                p = {"tipo": "imagem", "arquivo": rel, "movimento": "pan_baixo"}
                alvo = max(alvo, 6.0) if t >= gancho else alvo
            else:
                roda = ["push", "push", "zoom_out", "push"]
                p = {"tipo": "imagem", "arquivo": rel, "movimento": roda[(i - 1) % 4]}
        else:
            de = pos_video.get(f, 0.0)
            if de + alvo > meta:
                de = 0.0
            pos_video[f] = de + alvo + 0.5
            p = {"tipo": "video", "arquivo": rel, "inicio": round(de, 2), "mudo": True}
        p = {"t": round(t, 2), **p}
        p["_fala"] = fala.texto_entre(t, t + alvo) if fala.p else ""
        planos.append(p)
        nt = t + alvo
        if fala.p:
            nt = fala.inicio_mais_proximo(nt)
            if nt <= t + 0.8:
                nt = t + alvo
        # punch-in seco de vez em quando (miolo) na mesma imagem, cortando em começo de palavra
        if kind == "img" and t >= gancho and p["movimento"] == "push" and r.random() < 0.3:
            tp = t + (nt - t) * 0.55
            if fala.p:
                tp = fala.inicio_mais_proximo(tp)
            if t + 1.0 <= tp <= nt - 0.6:
                planos.append({"t": round(tp, 2), "tipo": "imagem", "arquivo": rel, "movimento": "punch",
                               "zoom": round(r.uniform(1.7, 2.3), 2),
                               "foco": [round(r.uniform(0.35, 0.65), 2), round(r.uniform(0.3, 0.5), 2)]})
                if min(nt, dur_voz) - (tp + 0.9) >= 1.2:   # volta ao plano aberto só se sobrar tempo
                    planos.append({"t": round(tp + 0.9, 2), "tipo": "imagem", "arquivo": rel,
                                   "movimento": "push"})
        t = nt
    if memes_img_dir and frases:
        memes = sorted(glob.glob(os.path.join(memes_img_dir, "*.png")))
        extra = []
        inicios = [p["t"] for p in planos]
        for a, b, txt in frases:
            if (b - ultimo_meme >= 22 and b < dur_voz - 2 and memes
                    and re.search(r"[.!?…]$", txt.strip())   # ~2-3 memes/min, só em fim de frase
                    and not any(b - 1.0 < t0 < b for t0 in inicios)):   # sem deixar plano de <1 s antes
                extra.append({"t": round(b, 2), "tipo": "meme", "arquivo": os.path.basename(r.choice(memes)),
                              "dur": 1.2, "_fala": txt[-60:]})
                ultimo_meme = b
        planos = sorted(planos + extra, key=lambda p: p["t"])
    return {"config": {"gancho": gancho}, "planos": planos}


def _auto_opiniao(pasta, fala, dur_voz, memes_img_dir=None, seed=7):
    """Rascunho no estilo opinião (MODO_OPINIAO.md §5.3). Tudo que ele inventa sai com
    "_auto": true para o dono revisar em montagem_auto.json."""
    from PIL import Image
    from .estilos import detectar_ctas, detectar_enfases, detectar_presencas, detectar_topicos
    cfg = aplicar(dict(PADRAO), "opiniao")
    gancho, raio = float(cfg["gancho"]), float(cfg["conector_raio"])
    r = random.Random(seed)
    midias = sorted(f for f in glob.glob(os.path.join(pasta, "*")) if ext(f) in IMG_EXT | VID_EXT)
    if not midias:
        raise SystemExit(f"--auto: nenhuma imagem/vídeo em {pasta}")
    info = {}
    for f in midias:
        if ext(f) in IMG_EXT:
            with Image.open(f) as im:
                info[f] = ("img", im.size)
        else:
            info[f] = ("vid", duracao(f))
    planos, t, i = [], 0.0, 0
    pos_video = {}
    while t < dur_voz - 0.6:
        # 1,4-2,0 s no gancho; 3,0-3,8 s por mídia no miolo: detalhe, punch e cortes em conector
        # quebram em 2-3 planos, e o corte efetivo fica em ~2,5 s (meta 20-26 planos/min)
        alvo = r.uniform(1.4, 2.0) if t < gancho else r.uniform(3.0, 3.8)
        f = midias[i % len(midias)]
        i += 1
        kind, meta = info[f]
        rel = os.path.relpath(f, pasta).replace("\\", "/")
        if kind == "img":
            w, h = meta
            if h / w > 1.9:
                p = {"tipo": "imagem", "arquivo": rel, "movimento": "pan_baixo"}
                alvo = max(alvo, 4.5) if t >= gancho else alvo
            elif (t >= gancho and abs(w / h - 16 / 9) >= 0.18 and r.random() < 0.35
                  and foco_conteudo(f, 2.2) is not None):
                p = {"tipo": "imagem", "arquivo": rel, "movimento": "detalhe"}   # print inteiro -> zoom
                alvo = max(alvo, 3.6)
            else:
                roda = ["push", "push", "zoom_out", "push"]
                p = {"tipo": "imagem", "arquivo": rel, "movimento": roda[(i - 1) % 4]}
        else:
            de = pos_video.get(f, 0.0)
            if de + alvo > meta:
                de = 0.0
            pos_video[f] = de + alvo + 0.5
            p = {"tipo": "video", "arquivo": rel, "inicio": round(de, 2), "mudo": True}
        p = {"t": round(t, 2), **p, "_auto": True}
        p["_fala"] = fala.texto_entre(t, t + alvo) if fala.p else ""
        planos.append(p)
        nt = t + alvo
        if fala.p:
            nt = fala.inicio_conector(nt, raio)
            if nt <= t + 0.8:
                nt = t + alvo
        # punch-in seco mais raro que no Diggo (15% dos prints), 1,6-1,8x
        if kind == "img" and t >= gancho and p["movimento"] == "push" and r.random() < 0.15:
            tp = t + (nt - t) * 0.55
            if fala.p:
                tp = fala.inicio_mais_proximo(tp)
            if t + 1.0 <= tp <= nt - 0.6:
                planos.append({"t": round(tp, 2), "tipo": "imagem", "arquivo": rel, "movimento": "punch",
                               "zoom": round(r.uniform(1.6, 1.8), 2),
                               "foco": [round(r.uniform(0.35, 0.65), 2), round(r.uniform(0.3, 0.5), 2)],
                               "_auto": True})
                if min(nt, dur_voz) - (tp + 0.9) >= 1.2:
                    planos.append({"t": round(tp + 0.9, 2), "tipo": "imagem", "arquivo": rel,
                                   "movimento": "push", "_auto": True})
        t = nt
    extra = []
    if fala.p:
        tops = detectar_topicos(fala)
        if not tops:
            log("AVISO: --auto opinião: não achei >= 2 anúncios de tópico falados ('primeiro motivo', "
                "'número 3'...); marque os tópicos à mão: {\"tipo\": \"topico\", \"em\": ..., \"titulo\": ...}")
        for tp in tops:
            extra.append({"t": tp["t"], "tipo": "topico", "numero": tp["numero"], "titulo": tp["titulo"],
                          "_auto": True})
        pres = []
        for pr in detectar_presencas(fala, float(cfg["presenca_intervalo"])):
            if pr["t"] < dur_voz - 2.5:
                pres.append((pr["t"], pr["t"] + 2.2))
                extra.append({"t": pr["t"], "tipo": "presenca", "dur": 2.2, "_auto": True,
                              "_fala": pr["frase"][:60]})
        # b-roll que começaria dentro da presença: sai (depois dela volta o último b-roll)
        planos = [p for p in planos if not any(a < p["t"] < b for a, b in pres)]
        for en in detectar_enfases(fala, int(cfg["max_pb"])):
            extra.append({"t": en["t"], "tipo": "enfase", "dur": en["dur"], "pb": True, "_auto": True,
                          "_fala": en["frase"][:60]})
        for ct in detectar_ctas(fala, bool(cfg["cta_auto"]), depois_de=max(25.0, gancho)):
            extra.append({"t": ct["t"], "tipo": "cta", "texto": ct["texto"], "dur": float(cfg["cta_dur"]),
                          "_auto": True, "_fala": ct["frase"][:60]})
        if memes_img_dir:   # meme mudo só em fim de frase com ponto, >= 60 s entre dois
            memes = sorted(glob.glob(os.path.join(memes_img_dir, "*.png")))
            inicios = [p["t"] for p in planos]
            ultimo = 8.0
            for a, b, txt in fala.frases():
                if (memes and b - ultimo >= float(cfg["meme_intervalo_auto"]) and b < dur_voz - 2
                        and re.search(r"[.!?…]$", txt.strip())
                        and not any(b - 1.0 < t0 < b for t0 in inicios)
                        and not any(pa - 0.5 < b < pb for pa, pb in pres)):
                    extra.append({"t": round(b, 2), "tipo": "meme", "arquivo": os.path.basename(r.choice(memes)),
                                  "dur": 1.2, "_auto": True, "_fala": txt[-60:]})
                    ultimo = b
    planos = sorted(planos + extra, key=lambda p: (p["t"], 0 if p["tipo"] in ("imagem", "video") else 1))
    return {"config": {"estilo": "opiniao", "gancho": gancho}, "planos": planos}
