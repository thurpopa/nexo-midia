"""Mix: voz (com pausas nas inserções), sons de meme/clipe, música em loop ~14 dB abaixo
com sidechain da voz, master loudnorm -14 LUFS / TP -1."""
import os

import numpy as np

from .util import SR, escrever_audio, ler_audio, log, loudnorm_2p, medir_loudness, run


def _rampa(x, n_in, n_out):
    if n_in and len(x) > n_in:
        x[:n_in] *= np.linspace(0, 1, n_in, dtype=np.float32)
    if n_out and len(x) > n_out:
        x[-n_out:] *= np.linspace(1, 0, n_out, dtype=np.float32)
    return x


def _rms_ativo_db(x, janela=0.02, piso_db=-45.0):
    """RMS (dBFS) só das janelas de 20 ms acima do piso: nível 'quando soa'."""
    n = int(janela * SR)
    if len(x) < n:
        return None
    k = len(x) // n
    e = (x[:k * n].reshape(k, n) ** 2).mean(axis=1)
    e = e[e > 10 ** (piso_db / 10)]
    if not len(e):
        return None
    return 10 * np.log10(e.mean())


def envelope_db(path, janela=0.02):
    """RMS (dBFS) da voz limpa em janelas de 20 ms (para achar vales antes de pausar)."""
    x = ler_audio(path)
    n = int(janela * SR)
    k = len(x) // n
    e = (x[:k * n].reshape(k, n) ** 2).mean(axis=1)
    return 10 * np.log10(e + 1e-12)


def preparar_musica(musica, T, pasta, xf=1.5, thr_db=-50.0):
    """Cama contínua: apara o silêncio do começo/fim do arquivo e emenda as repetições com
    crossfade de 1,5 s (o -stream_loop deixava ~0,8 s de buraco a cada volta)."""
    x = ler_audio(musica, mono=False)
    n = int(0.02 * SR)
    k = len(x) // n
    if k < 2:
        return musica
    e = 10 * np.log10((x[:k * n].reshape(k, n, 2) ** 2).mean(axis=(1, 2)) + 1e-12)
    vivo = np.where(e > thr_db)[0]
    if not len(vivo):
        return musica
    x = x[vivo[0] * n:(vivo[-1] + 1) * n]
    N = int(round(T * SR)) + SR
    nx = min(int(xf * SR), len(x) // 3)
    if len(x) >= N or nx < 1:
        out = x[:N]
    else:
        fi = np.sqrt(np.linspace(0, 1, nx, dtype=np.float32))[:, None]
        fo = np.sqrt(np.linspace(1, 0, nx, dtype=np.float32))[:, None]
        out = np.zeros((N + len(x), 2), dtype=np.float32)
        out[:len(x)] = x
        pos = len(x)
        while pos < N:
            ini = pos - nx
            out[ini:pos] *= fo
            y = x.copy()
            y[:nx] *= fi
            out[ini:ini + len(y)] += y
            pos = ini + len(y)
        out = out[:N]
    path = os.path.join(pasta, "_musica_loop.wav")
    escrever_audio(path, out)
    return path


def mixar(tl, voz_limpa, pasta, musica=None, db_abaixo=14.0, lufs_voz=-16.0, lufs_final=-14.0,
          cfg=None, sidechain=None, stems=False):
    """musica: arquivo (modo antigo, vídeo todo) ou None; se tl.musica (trechos, ver
    lib/trilha.py) vier preenchido, ele manda. tl.impactos tira/baixa a música com fades."""
    voz = ler_audio(voz_limpa)
    N = int(round(tl.total * SR))
    frente = np.zeros(N + SR, dtype=np.float32)

    # voz com as pausas das inserções
    src, dst = 0, 0
    # a voz retomada entra com fade-in de 5 ms (antes voltava seca e dava clique)
    for t_i, d_i in sorted(tl.inserts):
        s = min(len(voz), int(round(t_i * SR)))
        seg = _rampa(voz[src:s].copy(), int(0.005 * SR) if src else 0, int(0.004 * SR))
        frente[dst:dst + len(seg)] += seg
        dst += len(seg) + int(round(d_i * SR))
        src = s
    seg = _rampa(voz[src:].copy(), int(0.005 * SR) if src else 0, 0)
    frente[dst:dst + len(seg)] += seg

    # ducking da voz (tl.ducks): hoje vazio, porque meme com som sempre pausa a voz
    for v0, v1, db in tl.ducks:
        a, b = int(v0 * SR), int(v1 * SR)
        g = np.ones(b - a, dtype=np.float32) * (10 ** (db / 20))
        r = min(len(g) // 2, int(0.03 * SR))
        if r:
            g[:r] = np.linspace(1, g[r], r)
            g[-r:] = np.linspace(g[-r - 1], 1, r)
        frente[a:b] *= g

    # sons (memes, áudio original de clipes): nivelados pela VOZ (ganho_db é relativo ao nível
    # ativo da voz), porque sons curtos (<0,4 s) não têm LUFS válido e vêm sem normalizar.
    ref_voz = _rms_ativo_db(voz)
    for ev in tl.eventos:
        try:
            x = ler_audio(ev["arquivo"], inicio=ev.get("de") or None, dur=ev["dur"])
        except Exception as e:
            log(f"AVISO: som {ev['arquivo']}: {e}")
            continue
        r = _rms_ativo_db(x)
        if r is None or ref_voz is None:
            continue
        g = 10 ** ((ref_voz + ev.get("ganho_db", 0.0) - r) / 20)
        pk = float(np.abs(x).max()) * g
        if pk > 0.89:                     # nada acima de -1 dBFS antes do master
            g *= 0.89 / pk
        x = _rampa(x * g, int(0.005 * SR), int(0.04 * SR))
        a = int(round(ev["v"] * SR))
        frente[a:a + len(x)] += x[:max(0, len(frente) - a)]
    frente = frente[:N]
    fr_path = os.path.join(pasta, "_frente.wav")
    escrever_audio(fr_path, frente)

    mix_path = os.path.join(pasta, "_mix_bruto.wav")
    T = N / SR
    trechos = list(getattr(tl, "musica", None) or [])
    impactos = list(getattr(tl, "impactos", None) or [])
    if not trechos and musica and isinstance(musica, str):   # modo antigo: uma faixa no vídeo todo
        trechos = [{"arquivo": musica, "a": 0.0, "b": T, "db": 0.0, "inicio": None}]
    if trechos:
        from .trilha import cama
        alvo = lufs_voz - db_abaixo
        mus = cama(trechos, T, alvo, impactos, cfg or {})
        mus_path = os.path.join(pasta, "_musica_loop.wav")
        escrever_audio(mus_path, mus)
        sc = {"threshold": 0.05, "ratio": 8, "attack": 20, "release": 300}
        sc.update(sidechain or {})
        fc = (f"[1:a]aresample={SR},aformat=sample_fmts=fltp:channel_layouts=stereo[mus];"
              f"[0:a]aformat=sample_fmts=fltp:channel_layouts=stereo,asplit[fr][key];"
              f"[mus][key]sidechaincompress=threshold={sc['threshold']}:ratio={sc['ratio']}"
              f":attack={sc['attack']}:release={sc['release']}[md];"
              f"[fr][md]amix=inputs=2:normalize=0:duration=first[out]")
        run(["ffmpeg", "-y", "-v", "error", "-i", fr_path, "-i", mus_path,
             "-filter_complex", fc, "-map", "[out]", "-t", f"{T:.3f}", "-c:a", "pcm_s24le", mix_path])
        if stems:   # para conferir níveis: música já com sidechain, sozinha
            fc2 = fc.replace("[fr][md]amix=inputs=2:normalize=0:duration=first[out]", "[fr]anullsink;[md]anull[out]")
            run(["ffmpeg", "-y", "-v", "error", "-i", fr_path, "-i", mus_path, "-filter_complex", fc2,
                 "-map", "[out]", "-t", f"{T:.3f}", "-c:a", "pcm_s24le", os.path.join(pasta, "stem_musica.wav")])
            escrever_audio(os.path.join(pasta, "stem_frente.wav"), frente)
        nomes = sorted({os.path.basename(m["arquivo"]) for m in trechos})
        log(f"música: {len(trechos)} trecho(s) ({', '.join(nomes)}), alvo {alvo:.0f} LUFS "
            f"({db_abaixo:g} dB abaixo da voz antes do sidechain ratio {sc['ratio']}); "
            f"{len(impactos)} impacto(s)")
    else:
        run(["ffmpeg", "-y", "-v", "error", "-i", fr_path, "-ac", "2", "-c:a", "pcm_s24le", mix_path])

    final = os.path.join(pasta, "mix.wav")
    m = loudnorm_2p(mix_path, final, I=lufs_final, TP=-1.5, LRA=7, extra=["-ac", "2", "-c:a", "pcm_s16le"])  # -1,5: o AAC sobe o pico ~0,3-0,5 dB; no mp4 fica <= -1
    log(f"master: entrada {m['input_i']} LUFS, LRA {m['input_lra']} -> {lufs_final} LUFS / TP -1.5 (no wav)")
    for p in (fr_path, mix_path, os.path.join(pasta, "_musica_loop.wav")):
        try:
            os.remove(p)
        except OSError:
            pass
    return final
