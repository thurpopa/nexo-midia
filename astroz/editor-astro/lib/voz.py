"""Limpeza da voz: highpass, corte de silêncios (jump cut) com folga e crossfade,
compressor e normalização. Salva voz_limpa.wav e mapa_tempo.json."""
import json
import os

import numpy as np

from .util import SR, escrever_audio, log, ler_audio, loudnorm_2p


def detectar_silencios(x, thr_db=-40.0, min_dur=0.25, jan=0.02, passo=0.01):
    """Silêncios pelo RMS em janelas de 20 ms (passo 10 ms) do sinal já com highpass.
    (O silencedetect do ffmpeg compara amostra a amostra: com ruído de quarto os picos do
    ruído passam do limiar e ele não acha nada, mesmo com o RMS do ruído bem abaixo.)"""
    n, h = int(jan * SR), int(passo * SR)
    if len(x) < n:
        return [], None
    k = 1 + (len(x) - n) // h
    c = np.concatenate([[0.0], np.cumsum(x.astype(np.float64) ** 2)])
    idx = np.arange(k) * h
    e = 10 * np.log10((c[idx + n] - c[idx]) / n + 1e-12)
    baixo = e < thr_db
    sil, i = [], 0
    while i < k:
        if not baixo[i]:
            i += 1
            continue
        j = i
        while j < k and baixo[j]:
            j += 1
        ini, fim = i * passo, (j - 1) * passo + jan
        if fim - ini >= min_dur:
            if j >= k:
                return sil, ini            # silêncio até o fim
            sil.append((ini, fim))
        i = j
    return sil, None


def limiar_auto(entrada):
    """Limiar de silêncio pela própria gravação (antes era -40 dB fixo, aplicado antes de
    normalizar: voz baixa de celular perdia fim de palavra e quarto com ruído não cortava).
    RMS em janelas de 50 ms com highpass: piso = p10, fala = p90,
    limiar = min(fala - 18, max(piso + 8, fala - 35))."""
    x = ler_audio(entrada, af="highpass=f=80")
    n = int(0.05 * SR)
    k = len(x) // n
    if k < 10:
        return -40.0, None, None
    e = 10 * np.log10((x[:k * n].reshape(k, n) ** 2).mean(axis=1) + 1e-10)
    piso, fala = float(np.percentile(e, 10)), float(np.percentile(e, 90))
    thr = min(fala - 18.0, max(piso + 8.0, fala - 35.0))
    return round(thr, 1), round(piso, 1), round(fala, 1)


def limpar_voz(entrada, pasta, thr_db=None, min_sil=0.25, folga=0.10, xfade=0.010,
               lufs_voz=-16.0):
    os.makedirs(pasta, exist_ok=True)
    saida = os.path.join(pasta, "voz_limpa.wav")
    mapa_path = os.path.join(pasta, "mapa_tempo.json")

    if thr_db is None:
        thr_db, piso, fala = limiar_auto(entrada)
        log(f"voz: piso {piso} dB, fala {fala} dB -> limiar de silêncio {thr_db} dB")
    x = ler_audio(entrada, af="highpass=f=80")
    dur = len(x) / SR
    sil, sil_final = detectar_silencios(x, thr_db, min_sil)
    if sil_final is not None:
        sil.append((sil_final, dur))

    # trechos mantidos = complemento dos silêncios encolhidos pela folga
    manter, cur = [], 0.0
    for s, e in sil:
        if s <= 0.001:                       # silêncio no começo
            cur = max(cur, e - folga)
            continue
        a = s + folga
        if e >= dur - 0.001:                 # silêncio no fim
            if a > cur:
                manter.append((cur, a))
            cur = dur
            break
        b = e - folga
        if b - a <= 0.02:
            continue
        if a > cur:
            manter.append((cur, a))
        cur = max(cur, b)
    if cur < dur:
        manter.append((cur, dur))
    if not manter:
        manter = [(0.0, dur)]

    n_x = int(round(xfade * SR))
    pecas = [x[int(a * SR):int(b * SR)] for a, b in manter]
    total = sum(len(p) for p in pecas) - n_x * (len(pecas) - 1)
    out = np.zeros(max(total, 1), dtype=np.float32)
    fade_in = np.sqrt(np.linspace(0, 1, n_x, dtype=np.float32)) if n_x else None
    fade_out = fade_in[::-1] if n_x else None
    pos, mapa = 0, []
    for k, p in enumerate(pecas):
        p = p.copy()
        if k > 0 and n_x and len(p) > n_x:
            p[:n_x] *= fade_in
            out[pos - n_x:pos] *= fade_out
            pos -= n_x
        out[pos:pos + len(p)] += p
        mapa.append({"orig_ini": round(manter[k][0], 4), "orig_fim": round(manter[k][1], 4),
                     "novo_ini": round(pos / SR, 4)})
        pos += len(p)
    out = out[:pos]

    bruto = os.path.join(pasta, "_voz_cortada.wav")
    escrever_audio(bruto, out)
    # compressor (guia: threshold -20, ratio 4, attack 5, release 100) + limiter, depois -16 LUFS
    pre = ("acompressor=threshold=-20dB:ratio=4:attack=5:release=100:makeup=2,"
           "alimiter=limit=0.89:level=disabled")
    loudnorm_2p(bruto, saida, I=lufs_voz, TP=-1.5, LRA=7, pre=pre)
    os.remove(bruto)

    removido = dur - pos / SR
    with open(mapa_path, "w", encoding="utf-8") as f:
        json.dump({"entrada": os.path.abspath(entrada), "limiar_db": thr_db, "dur_original": round(dur, 3),
                   "dur_limpa": round(pos / SR, 3), "trechos": mapa}, f, ensure_ascii=False, indent=1)
    log(f"voz: {dur:.1f}s -> {pos / SR:.1f}s ({removido:.1f}s de silêncio removidos, "
        f"{len(manter) - 1} jump cuts)")
    return saida, mapa_path


def orig_para_limpo(mapa, t):
    """Converte um tempo da gravação original para o tempo da voz limpa."""
    trechos = mapa["trechos"]
    for tr in trechos:
        if t < tr["orig_ini"]:
            return tr["novo_ini"]
        if t <= tr["orig_fim"]:
            return tr["novo_ini"] + (t - tr["orig_ini"])
    return mapa["dur_limpa"]
