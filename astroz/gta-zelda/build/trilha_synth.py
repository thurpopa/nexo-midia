"""Trilha original sintetizada (synthwave de fim de tarde, clima Vice City), sem sample de ninguém.
Gera loops de 4 compassos e emenda em seções. Uso: python3 trilha_synth.py saida_dir"""
import os, sys, wave
import numpy as np

SR = 44100; BPM = 96; BEAT = 60 / BPM; BAR = 4 * BEAT; LOOP = 4 * BAR
N = int(round(LOOP * SR)); t = np.arange(N) / SR
rng = np.random.default_rng(11)
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)


def hz(m): return 440 * 2 ** ((m - 69) / 12)


def saw(f, tt, nh=10, ph=0.0):
    y = np.zeros_like(tt)
    for k in range(1, nh + 1):
        if f * k > 9000: break
        y += np.sin(2 * np.pi * f * k * tt + ph * k) / k
    return y


def lowpass(x, fc):
    X = np.fft.rfft(x); fr = np.fft.rfftfreq(len(x), 1 / SR)
    X *= 1 / np.sqrt(1 + (fr / fc) ** 4)
    return np.fft.irfft(X, len(x))


def env_adsr(n, a, d, s, r):
    e = np.ones(n) * s
    A, D, R = int(a * SR), int(d * SR), int(r * SR)
    e[:A] = np.linspace(0, 1, A); e[A:A + D] = np.linspace(1, s, D)
    if R: e[-R:] *= np.linspace(1, 0, R)
    return e


# Am - F - C - G (uma por compasso)
CH = [[57, 60, 64, 69], [53, 57, 60, 65], [48, 55, 60, 64], [55, 59, 62, 67]]
ROOT = [45, 41, 48, 43]


def pad():
    y = np.zeros((N, 2))
    for b, ch in enumerate(CH):
        a0 = int(b * BAR * SR); n = int(BAR * SR) + int(0.4 * SR)
        n = min(n, N - a0); tt = np.arange(n) / SR
        e = env_adsr(n, 0.35, 0.3, 0.8, 0.45)
        for m in ch:
            for det, pan in ((-0.09, 0.25), (0.09, 0.75)):
                v = saw(hz(m) * (1 + det / 100 * 6), tt, 8, rng.uniform(0, 6)) * e
                y[a0:a0 + n, 0] += v * (1 - pan); y[a0:a0 + n, 1] += v * pan
    y[:, 0] = lowpass(y[:, 0], 1400); y[:, 1] = lowpass(y[:, 1], 1400)
    return y / np.abs(y).max()


def baixo():
    y = np.zeros(N); step = BEAT / 2
    for k in range(int(LOOP / step)):
        b = int(k * step // BAR); m = ROOT[b] + (12 if k % 4 == 3 else 0)
        a0 = int(k * step * SR); n = int(step * SR * 0.9); tt = np.arange(n) / SR
        v = (saw(hz(m), tt, 6) + 0.6 * np.sin(2 * np.pi * hz(m - 12) * tt)) * env_adsr(n, 0.005, 0.12, 0.5, 0.03)
        y[a0:a0 + n] += v
    y = lowpass(y, 500); return y / np.abs(y).max()


def arp():
    y = np.zeros((N, 2)); step = BEAT / 4
    for k in range(int(LOOP / step)):
        b = int(k * step // BAR); ch = CH[b]; m = ch[[0, 1, 2, 3, 2, 1][k % 6]] + 12
        a0 = int(k * step * SR); n = int(step * SR * 1.6); n = min(n, N - a0); tt = np.arange(n) / SR
        v = np.sign(np.sin(2 * np.pi * hz(m) * tt)) * 0.5 + np.sin(2 * np.pi * hz(m) * tt)
        v = v * env_adsr(n, 0.003, 0.09, 0.15, 0.05)
        pan = 0.3 if k % 2 else 0.7
        y[a0:a0 + n, 0] += v * (1 - pan); y[a0:a0 + n, 1] += v * pan
    # eco 3/16
    dl = int(BEAT * 0.75 * SR)
    for c in range(2):
        e = np.zeros(N); e[dl:] = y[:-dl, 1 - c] * 0.35; y[:, c] += e
    y[:, 0] = lowpass(y[:, 0], 2600); y[:, 1] = lowpass(y[:, 1], 2600)
    return y / np.abs(y).max()


def bateria():
    y = np.zeros(N)
    def put(at, s):
        a0 = int(at * SR); n = min(len(s), N - a0); y[a0:a0 + n] += s[:n]
    nk = int(0.35 * SR); tk = np.arange(nk) / SR
    kick = np.sin(2 * np.pi * (45 + 90 * np.exp(-tk * 30)) * tk) * np.exp(-tk * 9)
    ns = int(0.25 * SR); sn = lowpass(rng.standard_normal(ns), 5000) * np.exp(-np.arange(ns) / SR * 18)
    sn = sn / np.abs(sn).max() * 0.55
    nh = int(0.05 * SR); hat = rng.standard_normal(nh) * np.exp(-np.arange(nh) / SR * 90)
    hat = hat - lowpass(hat, 7000); hat = hat / np.abs(hat).max() * 0.18
    for k in range(int(LOOP / BEAT)):
        if k % 2 == 0: put(k * BEAT, kick)
        else: put(k * BEAT, sn)
        put(k * BEAT, hat); put(k * BEAT + BEAT / 2, hat * 0.7)
    return y / np.abs(y).max()


P, B, A, D = pad(), baixo(), arp(), bateria()


def mix(pad_g, bx_g, arp_g, dr_g):
    y = P * pad_g + A * arp_g
    y[:, 0] += B * bx_g + D * dr_g; y[:, 1] += B * bx_g + D * dr_g
    return y


def sec(n_loops, **g): return np.concatenate([mix(**g)] * n_loops)


def salvar(y, nome):
    y = y / np.abs(y).max() * 0.85
    fi = int(2 * SR); y[:fi] *= np.linspace(0, 1, fi)[:, None]; y[-fi:] *= np.linspace(1, 0, fi)[:, None]
    with wave.open(os.path.join(OUT, nome), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((y * 32767).astype(np.int16).tobytes())


# faixa 1 (calma): pad + arp + baixo leve; faixa 2 (pulso): com bateria
salvar(np.concatenate([sec(2, pad_g=.6, bx_g=0, arp_g=.35, dr_g=0), sec(6, pad_g=.5, bx_g=.45, arp_g=.35, dr_g=0)]), "vice_calma.wav")
salvar(np.concatenate([sec(1, pad_g=.5, bx_g=.5, arp_g=.3, dr_g=0), sec(7, pad_g=.45, bx_g=.5, arp_g=.3, dr_g=.45)]), "vice_pulso.wav")
print("ok", LOOP * 8)
