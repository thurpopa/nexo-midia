"""Alinha o roteiro com a narração sem whisper: frases -> pausas reais do áudio.
Uso: python3 alinhar.py narracao.(mp3|wav) narracao.txt saida.json
Saída: {"dur": D, "frases": [{"i","par","texto","c0","c1","ini","fim"}]}, tempos do áudio ORIGINAL
(use como "t_orig" na montagem do ASTRO, que converte para a voz limpa)."""
import json, re, subprocess, sys
import numpy as np

SR = 16000


def ler(p):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)


def frases(texto):
    out, c = [], 0
    pars = texto.split("\n\n")
    pos = 0
    for pi, par in enumerate(pars):
        base = texto.index(par, pos); pos = base + len(par)
        if not par.strip():
            continue
        # quebra depois de . ? ! quando vem maiúscula/número (reticências seguidas de minúscula não quebram)
        partes = re.split(r"(?<=[.?!])\s+(?=[A-ZÀ-Ú0-9\"“])", par.strip())
        off = base + (len(par) - len(par.lstrip()))
        for s in partes:
            k = texto.index(s, off); off = k + len(s)
            out.append({"par": pi if False else None, "texto": s, "c0": k, "c1": k + len(s)})
    # índice de parágrafo
    starts = [m.end() for m in re.finditer(r"\n\n", texto)]
    for f in out:
        f["par"] = sum(1 for s in starts if s <= f["c0"])
    return out


def peso(s):
    return len(s) + 6 * len(re.findall(r"\.\.\.|[,;:]", s)) + 10


def main(audio, txt, saida):
    x = ler(audio); D = len(x) / SR
    hop = SR // 100; n = len(x) // hop
    en = 20 * np.log10(np.sqrt((x[:n * hop].reshape(n, hop) ** 2).mean(1)) + 1e-7)
    en = np.convolve(en, np.ones(3) / 3, mode="same")
    fala = np.percentile(en, 70); piso = np.percentile(en, 5)
    thr = max(piso + 12, fala - 22)
    sil = en < thr
    # trechos de silêncio
    cands, i = [], 0
    while i < n:
        if sil[i]:
            j = i
            while j < n and sil[j]:
                j += 1
            if (j - i) >= 9:   # >= 90 ms
                cands.append((i / 100, j / 100))
            i = j
        else:
            i += 1
    voz = np.where(~sil)[0]
    t0, t1 = voz[0] / 100, (voz[-1] + 1) / 100
    texto = open(txt, encoding="utf-8").read()
    F = frases(texto)
    W = [peso(f["texto"]) for f in F]
    # duração de fala útil = total menos pausas longas estimadas
    ini = [t0]
    for k in range(1, len(F)):
        resto_t = t1 - ini[-1]
        est = ini[-1] + resto_t * W[k - 1] / sum(W[k - 1:])
        janela = max(1.2, 0.35 * (est - ini[-1]))
        novo_par = F[k]["par"] != F[k - 1]["par"]
        best, bs = None, -1e9
        for a, b in cands:
            if b <= ini[-1] + 0.6:
                continue
            m = (a + b) / 2
            if abs(m - est) > janela:
                continue
            sc = (b - a) * (3.0 if novo_par else 2.0) - abs(m - est) / janela * 0.6
            if sc > bs:
                bs, best = sc, (a, b)
        v = best[1] - 0.04 if best else est
        ini.append(min(v, t1 - 0.4))
    for k, f in enumerate(F):
        f["i"] = k
        f["ini"] = round(ini[k], 3)
        f["fim"] = round(ini[k + 1] if k + 1 < len(F) else t1, 3)
    json.dump({"dur": round(D, 3), "fala_ini": t0, "fala_fim": t1, "frases": F}, open(saida, "w"),
              ensure_ascii=False, indent=1)
    for f in F:
        print(f"[{f['ini']:7.2f}-{f['fim']:7.2f}] p{f['par']} {f['texto'][:70]}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
