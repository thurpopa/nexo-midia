"""Trilha: música de fundo em trechos (com crossfade entre faixas) e "impactos" que tiram a
música com fade curto, opcionalmente com um whoosh/riser cujo pico cai no corte, e a trazem
de volta com fade depois.

montagem.json:
  "config": {
    "musica": "faixa.mp3"                       # modo antigo: uma faixa no vídeo todo
    "musica": [ {"arquivo": "midia/musica/a.mp3", "de": 0, "ate": 120},
                {"arquivo": "midia/musica/b.mp3", "de": 120, "ate": {"em": "Riemann"}}, ... ],
    "impactos": [ {"t": 61.2, "dur": 1.5, "som": "whoosh"}, {"em": "volta", "dur": 2} ],
    "musica_db_abaixo": 17
  }
  plano: "musica": "sai" | "baixa"  (+ "musica_som", "musica_dur", "musica_nivel_db")
  plano marcador: {"tipo": "impacto", "em": "palavra", "dur": 1.2, "som": "riser"}
Tempos de "de"/"ate"/"t" são da VOZ LIMPA (como os planos); aqui viram tempo de vídeo.
"""
import os

import numpy as np

from .util import FPS, SR, ler_audio, log, medir_loudness

AQUI = os.path.dirname(os.path.abspath(__file__))
SONS_TRANSICAO = os.path.join(os.path.dirname(AQUI), "sons_transicao")
BANCO_MUSICAS = os.path.join(os.path.expanduser("~"), "Documents", "BancoYouTube", "musicas")

# atalhos de som de transição (pasta sons_transicao/, cópias do banco Mixkit)
SONS = {
    "whoosh": "whoosh.mp3",     # cinematic-whoosh-fast-transition: sobe e estoura no corte
    "swoosh": "swoosh.mp3",     # fast-whoosh-transition: passada rápida
    "riser": "riser.mp3",       # swirling-whoosh: ~1,5 s subindo até o corte
    "impacto": "impacto.mp3",   # cinematic-whoosh-deep-impact: whoosh + boom grave
    "tech": "tech.mp3",         # fast-sci-fi-transition-sweep: varredura digital curta
    "grave": "grave.mp3",       # quick-zoom-impact: batida seca
}

# Com trechos: música 13,5 dB abaixo da voz ANTES do sidechain, e sidechain suave (ratio 2):
# medido em 40 s de voz, a música fica ~17-18 dB abaixo da voz enquanto ele fala (LUFS
# momentâneo, mediana) e sobe para ~13 dB abaixo nas brechas. (O sidechain antigo, ratio 8,
# enterrava a música ~28 dB abaixo.)
DB_ABAIXO_TRECHOS = 13.5
SIDECHAIN_TRECHOS = {"threshold": 0.1, "ratio": 2, "attack": 30, "release": 400}

PADRAO = {
    "musica_xf": 2.0,          # crossfade entre faixas vizinhas (s)
    "musica_fade_in": 1.2,      # entrada de trecho que não emenda em outro
    "musica_fade_out": 1.5,     # saída de trecho que não emenda em outro (2 s no fim do vídeo)
    "impacto_dur": 1.5,         # duração padrão do impacto (s de vídeo)
    "impacto_fade_out": 0.3,    # música some em 0,3 s ANTES do corte (chega a zero no corte)
    "impacto_fade_in": 0.8,     # volta em 0,8 s depois do impacto
    "impacto_nivel_db": None,   # None = some; número = só baixa (ex.: -12)
    "impacto_som": None,        # som padrão dos impactos (None = nenhum)
    "impacto_som_db": -9.0,     # som de transição em relação à voz
}


def _num(cfg, k):
    v = cfg.get(k, PADRAO[k])
    return PADRAO[k] if v is None and PADRAO[k] is not None else v


def achar_som(nome, base_dir):
    if not nome:
        return None
    if nome is True:
        nome = "whoosh"
    nome = str(nome)
    if nome in SONS:
        p = os.path.join(SONS_TRANSICAO, SONS[nome])
        if os.path.isfile(p):
            return p
    for c in (nome, os.path.join(base_dir, nome), os.path.join(SONS_TRANSICAO, nome)):
        if os.path.isfile(c):
            return os.path.abspath(c)
    log(f"AVISO: som de transição '{nome}' não encontrado; impacto sem som")
    return None


def achar_musica(nome, base_dir):
    cands = [nome, os.path.join(base_dir, nome), os.path.join(base_dir, "midia", "musica", nome),
             os.path.join(BANCO_MUSICAS, nome)]
    for c in cands:
        if os.path.isfile(c):
            return os.path.abspath(c)
    import glob   # nome solto: procura nas pastas de estilo do banco (musicas/<estilo>/nome)
    achados = sorted(glob.glob(os.path.join(glob.escape(BANCO_MUSICAS), "*", os.path.basename(nome))))
    if achados:
        return os.path.abspath(achados[0])
    raise FileNotFoundError(f"música não encontrada: {nome} (procurado em {base_dir}, midia/musica e {BANCO_MUSICAS})")


def _pico(path):
    """Segundos até o pico de energia do som (janelas de 20 ms): alinha o pico com o corte."""
    try:
        x = ler_audio(path)
    except Exception:
        return 0.0
    n = int(0.02 * SR)
    k = len(x) // n
    if k < 1:
        return 0.0
    e = (x[:k * n].reshape(k, n) ** 2).mean(axis=1)
    return float(np.argmax(e)) * 0.02


def resolver(tl, cfg, itens, marcas, segs, v, fala, mapa, base_dir, ancora):
    """Preenche tl.musica (trechos em tempo de vídeo) e tl.impactos; põe os sons de transição
    em tl.eventos. `v(t, strict)` converte voz limpa -> vídeo; `ancora` é montagem._ancora."""
    T = tl.total
    tl.musica, tl.impactos = [], []

    # --- música em trechos
    mus = cfg.get("musica")
    if isinstance(mus, list):
        prev, prev_ate = 0.0, None
        brutos = []
        for k, m in enumerate(mus):
            if isinstance(m, str):
                m = {"arquivo": m}
            # sem "de": começa onde o trecho anterior terminou (ou no início do vídeo)
            de = m.get("de", prev_ate if prev_ate is not None else (prev if k else 0.0))
            a = ancora(de, fala, prev, None, mapa) if not isinstance(de, (int, float)) else float(de)
            if a is None:
                log(f"AVISO: música {k + 1}: início não encontrado; trecho ignorado")
                continue
            ate = m.get("ate")
            b = None
            if ate not in (None, "fim"):
                b = ancora(ate, fala, a, None, mapa) if not isinstance(ate, (int, float)) else float(ate)
            brutos.append({"arquivo": achar_musica(m["arquivo"], base_dir), "de_v": a, "ate_v": b,
                           "db": float(m.get("db", 0.0)), "inicio": m.get("inicio")})
            prev, prev_ate = a, b
        for k, m in enumerate(brutos):
            a = 0.0 if m["de_v"] <= 1e-6 else v(m["de_v"], strict=True)
            if m["ate_v"] is not None:
                b = v(m["ate_v"], strict=True)
            elif k + 1 < len(brutos):
                b = v(brutos[k + 1]["de_v"], strict=True)
            else:
                b = T
            a, b = max(0.0, a), min(T, b)
            if b - a < 0.5:
                continue
            tl.musica.append({"arquivo": m["arquivo"], "a": round(a, 3), "b": round(b, 3),
                              "db": m["db"], "inicio": m["inicio"]})

    # --- impactos
    fo, fi = float(_num(cfg, "impacto_fade_out")), float(_num(cfg, "impacto_fade_in"))
    nivel_padrao = cfg.get("impacto_nivel_db", PADRAO["impacto_nivel_db"])
    som_padrao = cfg.get("impacto_som", PADRAO["impacto_som"])
    som_db = float(_num(cfg, "impacto_som_db"))

    def add(v0, v1, d, origem):
        if v1 - v0 < 0.05 or v0 >= T:
            return
        nivel = d.get("nivel_db", nivel_padrao)
        som = achar_som(d.get("som", som_padrao), base_dir)
        imp = {"v0": round(v0, 3), "v1": round(min(T, v1), 3), "nivel_db": nivel,
               "fade_out": float(d.get("fade_out", fo)), "fade_in": float(d.get("fade_in", fi)),
               "origem": origem}
        if som:
            pk = _pico(som)
            ini = max(0.0, v0 - pk)
            imp["som"] = os.path.basename(som)
            tl.eventos.append({"v": round(ini, 3), "arquivo": som, "de": round(ini - (v0 - pk), 3),
                               "dur": 12.0, "ganho_db": float(d.get("som_db", som_db)),
                               "transicao": True})
        tl.impactos.append(imp)

    dur_padrao = float(_num(cfg, "impacto_dur"))
    for d in cfg.get("impactos", []) or []:
        spec = {k: d[k] for k in ("t", "t_orig", "em", "depois", "fim_frase", "ocorrencia", "mais") if k in d}
        t = ancora(spec, fala, 0.0, None, mapa)
        if t is None:
            log(f"AVISO: impacto {d}: âncora não encontrada")
            continue
        v0 = v(t, strict=True)
        add(v0, v0 + float(d.get("dur", dur_padrao)), d, "config")
    for t, p in marcas:   # planos {"tipo": "impacto"}
        v0 = v(t, strict=True)
        add(v0, v0 + float(p.get("dur", dur_padrao)), p, "marcador")
    # planos com "musica": "sai"/"baixa": o impacto cobre o plano (primeiro trecho contínuo dele)
    alvo = {it["i"]: it for it in itens if str(it["p"].get("musica", "")).lower() in ("sai", "baixa", "sobe")}
    vistos = set()
    for k, s in enumerate(segs):
        pi = s["cfg"].get("_plano")
        if pi not in alvo or pi in vistos:
            continue
        vistos.add(pi)
        f1 = s["f1"]
        j = k + 1
        while j < len(segs) and segs[j]["cfg"].get("_plano") == pi:
            f1 = segs[j]["f1"]
            j += 1
        p = alvo[pi]["p"]
        v0 = s["f0"] / FPS
        v1 = f1 / FPS
        if "musica_dur" in p:
            v1 = v0 + float(p["musica_dur"])
        d = {"som": p.get("musica_som", som_padrao)}
        if str(p["musica"]).lower() == "sobe":   # respiro sem voz: a música cresce (nível positivo)
            d["nivel_db"] = float(p.get("musica_nivel_db", 10.0))
            d["fade_out"] = float(p.get("musica_rampa", 1.0))
            d["fade_in"] = float(p.get("musica_volta", 1.2))
            d["som"] = p.get("musica_som")
        elif str(p["musica"]).lower() == "baixa":
            d["nivel_db"] = float(p.get("musica_nivel_db", -12.0))
        elif "musica_nivel_db" in p:
            d["nivel_db"] = float(p["musica_nivel_db"])
        add(v0, v1, d, f"plano {pi}")
    tl.impactos.sort(key=lambda x: x["v0"])
    if tl.musica or tl.impactos:
        log(f"   trilha: {len(tl.musica)} trecho(s) de música, {len(tl.impactos)} impacto(s)")


# ----------------------------------------------------------------------------- mix da cama
_cache = {}


def _faixa(path, thr_db=-50.0):
    """Faixa estéreo com o silêncio do começo/fim aparado + loudness integrado (cache)."""
    if path in _cache:
        return _cache[path]
    x = ler_audio(path, mono=False)
    n = int(0.02 * SR)
    k = len(x) // n
    if k >= 2:
        e = 10 * np.log10((x[:k * n].reshape(k, n, 2) ** 2).mean(axis=(1, 2)) + 1e-12)
        vivo = np.where(e > thr_db)[0]
        if len(vivo):
            x = x[vivo[0] * n:(vivo[-1] + 1) * n]
    try:
        mi = float(medir_loudness(path)["input_i"])
    except Exception:
        mi = -70.0
    _cache[path] = (x, mi)
    return _cache[path]


def _loop(x, ini, n, xf=1.5):
    """n amostras da faixa x a partir de `ini`, em loop com crossfade de 1,5 s nas voltas."""
    L = len(x)
    nx = min(int(xf * SR), L // 3)
    if L >= ini + n or nx < 1:
        out = x[ini % max(1, L):][:n]
        if len(out) < n:
            out = np.concatenate([out, np.zeros((n - len(out), 2), dtype=np.float32)])
        return out
    fi = np.sqrt(np.linspace(0, 1, nx, dtype=np.float32))[:, None]
    fo = np.sqrt(np.linspace(1, 0, nx, dtype=np.float32))[:, None]
    N = ini + n
    buf = np.zeros((N + L, 2), dtype=np.float32)
    buf[:L] = x
    pos = L
    while pos < N:
        a = pos - nx
        buf[a:pos] *= fo
        y = x.copy()
        y[:nx] *= fi
        buf[a:a + L] += y
        pos = a + L
    return buf[ini:N]


def _curva(n, sobe):
    """Rampa equal-power (seno) de n amostras."""
    t = np.linspace(0, 1, n, dtype=np.float32) if n > 0 else np.zeros(0, dtype=np.float32)
    g = np.sin(t * np.pi / 2)
    return g if sobe else g[::-1]


def cama(trechos, T, alvo_lufs, impactos=(), cfg=None):
    """Monta a cama de música (estéreo, N amostras): cada trecho normalizado para alvo_lufs
    (+db do trecho), crossfade equal-power entre trechos colados, fades nas bordas livres,
    e o envelope dos impactos (some em fade_out antes do corte, volta em fade_in depois)."""
    cfg = cfg or {}
    N = int(round(T * SR))
    out = np.zeros((N, 2), dtype=np.float32)
    xf = float(_num(cfg, "musica_xf"))
    fin, fout = float(_num(cfg, "musica_fade_in")), float(_num(cfg, "musica_fade_out"))
    cursor = {}
    tr = sorted(trechos, key=lambda m: m["a"])
    for k, m in enumerate(tr):
        cola_ant = k > 0 and m["a"] - tr[k - 1]["b"] < 0.05
        cola_prox = k + 1 < len(tr) and tr[k + 1]["a"] - m["b"] < 0.05
        mesma_ant = cola_ant and tr[k - 1]["arquivo"] == m["arquivo"]
        mesma_prox = cola_prox and tr[k + 1]["arquivo"] == m["arquivo"]
        a = m["a"] - (0 if mesma_ant else (xf / 2 if cola_ant else 0.0))
        b = m["b"] + (0 if mesma_prox else (xf / 2 if cola_prox else 0.0))
        a, b = max(0.0, a), min(T, b)
        ia, ib = int(round(a * SR)), int(round(b * SR))
        n = ib - ia
        if n <= 0:
            continue
        x, mi = _faixa(m["arquivo"])
        g = 10 ** ((alvo_lufs + m.get("db", 0.0) - mi) / 20) if mi > -70 else 1.0
        # "inicio": pula a intro e o loop volta para esse ponto (a intro baixa não reaparece)
        i0 = int(float(m["inicio"]) * SR) if m.get("inicio") is not None else 0
        i0 = min(i0, max(0, len(x) - 10 * SR))
        x = x[i0:]
        chave = (m["arquivo"], i0)
        ini = cursor.get(chave, 0)   # a mesma faixa, usada de novo, continua de onde parou
        y = _loop(x, ini, n) * g
        cursor[chave] = (ini + n) % max(1, len(x))
        if not mesma_ant:
            r = int((xf if cola_ant else (fin if ia > 0 else 1.0)) * SR)
            r = min(r, n // 2)
            y[:r] *= _curva(r, True)[:, None]
        if not mesma_prox:
            fim_video = ib >= N - 1
            r = int((xf if cola_prox else (2.0 if fim_video else fout)) * SR)
            r = min(r, n // 2)
            if r:
                y[-r:] *= _curva(r, False)[:, None]
        out[ia:ib] += y
    # impactos: envelope de ganho (mínimo entre impactos sobrepostos)
    if len(impactos):
        env = np.ones(N, dtype=np.float32)
        sobe = np.ones(N, dtype=np.float32)   # respiros: nível > 0 dB (máximo entre eles)
        for im in impactos:
            if im.get("nivel_db") is not None and float(im["nivel_db"]) > 0:
                g = 10 ** (float(im["nivel_db"]) / 20)
                e = np.ones(N, dtype=np.float32)
                a0 = max(0, int(round((im["v0"] - im["fade_out"]) * SR)))
                a1 = max(a0, min(N, int(round(im["v0"] * SR))))
                b0 = max(a1, min(N, int(round(im["v1"] * SR))))
                b1 = max(b0, min(N, int(round((im["v1"] + im["fade_in"]) * SR))))
                if a1 > a0:
                    e[a0:a1] = 1 + (g - 1) * _curva(a1 - a0, True)
                e[a1:b0] = g
                if b1 > b0:
                    e[b0:b1] = 1 + (g - 1) * _curva(b1 - b0, False)
                sobe = np.maximum(sobe, e)
                continue
            nivel = 0.0 if im.get("nivel_db") is None else 10 ** (float(im["nivel_db"]) / 20)
            e = np.ones(N, dtype=np.float32)
            a0 = int(round((im["v0"] - im["fade_out"]) * SR))
            a1 = int(round(im["v0"] * SR))
            b0 = int(round(im["v1"] * SR))
            b1 = int(round((im["v1"] + im["fade_in"]) * SR))
            if a1 > a0:
                c = nivel + (1 - nivel) * _curva(a1 - a0, False)
                s0 = max(0, a0)
                e[s0:max(s0, min(N, a1))] = c[s0 - a0:max(s0, min(N, a1)) - a0]
            e[max(0, a1):max(0, min(N, b0))] = nivel
            if b1 > b0 and b0 < N:
                c = nivel + (1 - nivel) * _curva(b1 - b0, True)
                e[b0:min(N, b1)] = c[:min(N, b1) - b0]
            env = np.minimum(env, e)
        out *= (env * sobe)[:, None]
    return out
