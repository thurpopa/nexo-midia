#!/usr/bin/env python3
"""ASTRO - editor no estilo de edição do Diggo (só voz + b-roll com muito movimento).

Uso:
  python editar_astro.py voz.wav --montagem montagem.json [--musica fundo.mp3] [--saida video.mp4]
  python editar_astro.py voz.m4a --auto pasta_de_imagens [--musica fundo.mp3]
  --estilo opiniao: Diggo + YouTopia (tópicos numerados, presença ASTRO, detalhe, P&B, CTA);
  ver lib/estilos.py e MODO_OPINIAO.md. Sem ele (ou com "diggo") nada muda.

Etapas: limpa a voz (jump cuts) -> whisper (palavras) -> linha do tempo -> clipes por plano
-> mix (música com sidechain, -14 LUFS) -> concat + encode final.
"""
import argparse
import concurrent.futures as cf
import glob
import json
import os
import subprocess
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)

from lib import audio, montagem, render, voz  # noqa: E402
from lib.util import FPS, log, nvenc_disponivel, run, utf8_stdout  # noqa: E402

RAIZ = os.path.dirname(AQUI)
MEMES_IMG = os.path.join(RAIZ, "vava", "memes", "recortes")
MEMES_SOM = os.path.join(RAIZ, "vava", "memes", "norm")


def carimbo(path, **extra):
    st = os.stat(path)
    return {"arq": os.path.abspath(path), "mtime": st.st_mtime, "tam": st.st_size, **extra}


def python_com_whisper(pref=None):
    home = os.path.expanduser("~")
    cands = ([pref] if pref else []) + [sys.executable]
    cands += sorted(glob.glob(os.path.join(home, ".venvs", "*", "Scripts", "python.exe")))
    cands += sorted(glob.glob(os.path.join(home, ".venvs", "*", "bin", "python")))
    for c in cands:
        if c and os.path.exists(c):
            r = subprocess.run([c, "-c", "import whisper"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if r.returncode == 0:
                return c
    raise SystemExit("não achei um Python com openai-whisper (use --python-whisper CAMINHO)")


def etapa_voz(args, trab):
    os.makedirs(trab, exist_ok=True)
    stamp_path = os.path.join(trab, "_voz.stamp.json")
    st = carimbo(args.voz, thr=args.limiar, sil=args.silencio, folga=args.folga, v=2)  # v: versão da limpeza
    limpa = os.path.join(trab, "voz_limpa.wav")
    mapa = os.path.join(trab, "mapa_tempo.json")
    pal = os.path.join(trab, "palavras.json")
    velho = None
    if os.path.exists(stamp_path):
        with open(stamp_path, encoding="utf-8") as f:
            velho = json.load(f)
    if args.refazer or velho != st or not os.path.exists(limpa):
        log("1/5 limpando a voz (highpass, jump cuts, compressor)...")
        thr = None if str(args.limiar).lower() == "auto" else float(args.limiar)
        voz.limpar_voz(args.voz, trab, thr_db=thr, min_sil=args.silencio, folga=args.folga)
        if os.path.exists(pal):
            os.remove(pal)
        with open(stamp_path, "w", encoding="utf-8") as f:
            json.dump(st, f)
    else:
        log("1/5 voz limpa já existe (use --refazer para refazer)")
    if args.sem_whisper:
        return limpa, mapa, None
    if not os.path.exists(pal):
        py = python_com_whisper(args.python_whisper)
        log(f"2/5 transcrevendo com whisper {args.modelo} ({py})...")
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        subprocess.run([py, os.path.join(AQUI, "lib", "transcrever.py"), limpa, pal, args.modelo, "pt"],
                       check=True, env=env)
    else:
        log("2/5 palavras.json já existe")
    return limpa, mapa, pal


def recortar_ate(ate, limpa, mapa_p, pal_p, trab):
    """--ate S: voz limpa, palavras e mapa só até S s, numa subpasta do cache (os clipes continuam
    no cache comum, então o teste curto reaproveita o render do vídeo inteiro e vice-versa)."""
    sub = os.path.join(trab, f"ate_{ate:g}")
    os.makedirs(sub, exist_ok=True)
    limpa2 = os.path.join(sub, "voz_limpa.wav")
    st = carimbo(limpa, ate=ate)
    sp = os.path.join(sub, "_ate.stamp.json")
    velho = None
    if os.path.exists(sp):
        with open(sp, encoding="utf-8") as f:
            velho = json.load(f)
    if velho != st or not os.path.exists(limpa2):
        run(["ffmpeg", "-y", "-v", "error", "-i", limpa, "-t", f"{ate:.3f}", "-af",
             f"afade=t=out:st={max(0.0, ate - 0.04):.3f}:d=0.04", "-c:a", "pcm_s24le", limpa2])
        with open(sp, "w", encoding="utf-8") as f:
            json.dump(st, f)
    with open(mapa_p, encoding="utf-8") as f:
        mapa = json.load(f)
    mapa["dur_limpa"] = ate
    mapa_p2 = os.path.join(sub, "mapa_tempo.json")
    with open(mapa_p2, "w", encoding="utf-8") as f:
        json.dump(mapa, f)
    pal_p2 = None
    if pal_p:
        with open(pal_p, encoding="utf-8") as f:
            pal = json.load(f)
        pal["palavras"] = [w for w in pal["palavras"] if w["fim"] <= ate + 0.05]
        pal["texto"] = " ".join(w["w"] for w in pal["palavras"])
        pal_p2 = os.path.join(sub, "palavras.json")
        with open(pal_p2, "w", encoding="utf-8") as f:
            json.dump(pal, f, ensure_ascii=False)
    return sub, limpa2, mapa_p2, pal_p2


def montagem_ate(mont, ate):
    """Planos com t numérico depois de `ate` saem; trechos de música e impactos também."""
    mont = json.loads(json.dumps(mont))
    num = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
    mont["planos"] = [p for p in mont.get("planos", []) if not num(p.get("t")) or p["t"] < ate - 0.4]
    cfg = mont.get("config") or {}
    if isinstance(cfg.get("musica"), list):
        mus = []
        for tr in cfg["musica"]:
            if num(tr.get("de")) and tr["de"] >= ate:
                break
            mus.append(tr)
            if not num(tr.get("ate")) or tr["ate"] >= ate - 1.0:
                tr["ate"] = "fim"
                break
        cfg["musica"] = mus
    if isinstance(cfg.get("impactos"), list):
        cfg["impactos"] = [i for i in cfg["impactos"] if not num(i.get("t")) or i["t"] < ate]
    return mont


def cortes_visuais(segs):
    """Trocas de imagem de verdade: mudança de mídia/tipo entre planos vizinhos (o reenquadramento
    da mesma mídia e o pedaço retomado depois de uma reação não contam)."""
    n, ant = 0, None
    for s in segs:
        c = s["cfg"]
        k = (c["tipo"], c.get("arquivo") or c.get("texto") or c.get("numero"))
        if c["tipo"] == "meme" and c.get("base"):
            k = ("meme", c.get("arquivo"))
        if ant is not None and k != ant:
            n += 1
        ant = k
    return n


def escrever_frases(fala, trab):
    with open(os.path.join(trab, "frases.txt"), "w", encoding="utf-8") as f:
        for a, b, txt in fala.frases():
            f.write(f"[{a:7.2f} - {b:7.2f}]  {txt}\n")


def main():
    utf8_stdout()
    ap = argparse.ArgumentParser(description="Editor ASTRO (estilo de edição Diggo)")
    ap.add_argument("voz", help="gravação da voz (wav/mp3/m4a/mp4)")
    ap.add_argument("--montagem", help="montagem.json (planos ancorados em palavras)")
    ap.add_argument("--auto", metavar="PASTA", help="gera montagem automática com as mídias da pasta")
    ap.add_argument("--musica", help="música de fundo (loop, ~14 dB abaixo da voz)")
    ap.add_argument("--saida", help="vídeo final (padrão: <voz>_ASTRO.mp4)")
    ap.add_argument("--trabalho", help="pasta de trabalho (cache)")
    ap.add_argument("--memes-img", default=MEMES_IMG)
    ap.add_argument("--memes-som", default=MEMES_SOM)
    ap.add_argument("--python-whisper", help="Python que tem openai-whisper")
    ap.add_argument("--modelo", default="small")
    ap.add_argument("--sem-whisper", action="store_true", help="não transcreve (só com --auto ou tempos)")
    ap.add_argument("--limiar", default="auto",
                    help="dB do silêncio; 'auto' (padrão) mede piso e fala da gravação")
    ap.add_argument("--silencio", type=float, default=0.25, help="silêncio mínimo a cortar (s)")
    ap.add_argument("--folga", type=float, default=0.10, help="folga mantida em cada lado do corte (s)")
    ap.add_argument("--codec", default="auto", choices=["auto", "nvenc", "x264", "copia"])
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 4) - 2))
    ap.add_argument("--so-plano", action="store_true", help="só monta a linha do tempo (sem render)")
    ap.add_argument("--refazer", action="store_true", help="refaz voz/whisper mesmo com cache")
    ap.add_argument("--stems", action="store_true",
                    help="salva stem_musica.wav (com sidechain) e stem_frente.wav no cache, para conferir níveis")
    ap.add_argument("--estilo", choices=["diggo", "opiniao"],
                    help="estilo de edição (padrão: config.estilo da montagem, 'opiniao' no --auto, senão 'diggo'); "
                         "'opiniao' = Diggo + YouTopia (tópicos numerados, cortes ~2,5 s, presença ASTRO)")
    ap.add_argument("--avatar", help="imagem do avatar da presença ASTRO (padrão: perfil/ASTRO_perfil_b_led.png)")
    ap.add_argument("--ate", type=float, metavar="S",
                    help="teste curto: só os primeiros S s da voz limpa (corta voz/palavras no próprio cache)")
    args = ap.parse_args()

    if not args.montagem and not args.auto:
        ap.error("passe --montagem montagem.json ou --auto PASTA")
    t0 = time.time()
    nome = os.path.splitext(os.path.basename(args.voz))[0]
    # caminho absoluto: lista.txt do concat guarda os clipes e o ffmpeg resolve caminho relativo
    # a partir da pasta da lista (com --trabalho relativo o vídeo final quebrava)
    trab = os.path.abspath(args.trabalho or os.path.join(os.path.dirname(os.path.abspath(args.voz)), f"_astro_{nome}"))
    saida = os.path.abspath(args.saida or os.path.join(os.path.dirname(os.path.abspath(args.voz)), f"{nome}_ASTRO.mp4"))

    limpa, mapa_p, pal_p = etapa_voz(args, trab)
    trab_clipes = trab
    if args.ate:
        trab, limpa, mapa_p, pal_p = recortar_ate(args.ate, limpa, mapa_p, pal_p, trab)
        log(f"   --ate {args.ate:g}: voz e palavras cortadas em {trab}")
    from lib.util import duracao
    dur_voz = duracao(limpa)
    palavras = []
    if pal_p:
        with open(pal_p, encoding="utf-8") as f:
            palavras = json.load(f)["palavras"]
    with open(mapa_p, encoding="utf-8") as f:
        mapa = json.load(f)
    fala = montagem.Fala(palavras)
    if palavras:
        escrever_frases(fala, trab)

    # montagem
    if args.auto:
        # vídeos novos do ASTRO saem no estilo opinião (Diggo + YouTopia); --estilo diggo volta ao antigo
        args.estilo = args.estilo or "opiniao"
        mont = montagem.montagem_auto(args.auto, fala, dur_voz, args.memes_img, estilo=args.estilo)
        mont.setdefault("config", {}).setdefault("estilo", args.estilo)
        base_dir = os.path.abspath(args.auto)
        p = os.path.join(trab, "montagem_auto.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump(mont, f, ensure_ascii=False, indent=1)
        log(f"montagem automática salva em {p} (edite e rode com --montagem)")
    else:
        with open(args.montagem, encoding="utf-8") as f:
            mont = json.load(f)
        base_dir = os.path.dirname(os.path.abspath(args.montagem))
        if args.ate:
            mont = montagem_ate(mont, args.ate)
    if args.avatar:
        mont.setdefault("config", {})["avatar"] = os.path.abspath(args.avatar)
    cfg_m = mont.get("config", {}) or {}
    musica = args.musica or cfg_m.get("musica")
    if args.musica and isinstance(cfg_m.get("musica"), list):
        mont.setdefault("config", {})["musica"] = None   # --musica substitui os trechos
    if isinstance(musica, list):   # trechos: resolvidos na montagem (lib/trilha.py -> tl.musica)
        musica = None
    if musica and not os.path.isabs(musica) and not os.path.exists(musica):
        musica = os.path.join(base_dir, musica)

    log("3/5 montando a linha do tempo...")
    env = audio.envelope_db(limpa)
    tl, cfg = montagem.construir(mont, fala, dur_voz, base_dir, [args.memes_img], [args.memes_som], mapa, env,
                                 estilo=args.estilo, trab=trab_clipes)
    estilo = cfg.get("estilo", "diggo")
    suf = "_auto" if args.auto else ""   # --auto não sobrescreve a timeline da montagem
    clips_dir = os.path.join(trab_clipes, "clipes")
    os.makedirs(clips_dir, exist_ok=True)
    keys, prev = [], None
    for s in tl.segs:
        k = render.chave(s, prev)
        keys.append(k)
        prev = k
    def _rotulo(c):
        if c["tipo"] == "topico":
            return f"{c['numero']}. " + " ".join(c.get("linhas") or [])
        if c["tipo"] == "presenca":
            return "ASTRO " + c.get("texto", "")
        return os.path.basename(c.get("arquivo", "")) or c.get("texto", "")

    def _marcas(c):   # o que vai por cima / efeitos (só para o --so-plano)
        m = []
        if c.get("pb"):
            m.append("P&B")
        if c.get("zmul"):
            m.append(f"x{c['zmul']:g}")
        for o in c.get("overlays") or []:
            k = o.get("kind", "reacao")
            m.append({"topico": f"#{o.get('numero')}", "pip": "pip", "cta": "CTA"}.get(k, "reação"))
        return " ".join(dict.fromkeys(m))

    resumo = [{"id": s["id"], "ini": round(s["f0"] / FPS, 2), "dur": round(s["n"] / FPS, 2),
               "tipo": s["cfg"]["tipo"], "mov": s["cfg"].get("mov", ""),
               "arquivo": _rotulo(s["cfg"]),
               "plano": s["cfg"].get("_plano"), "fala": s.get("texto", "")[:80]} for s in tl.segs]
    tl_json = {"total": tl.total, "inserts": tl.inserts, "segmentos": resumo,
               "eventos": tl.eventos, "musica": getattr(tl, "musica", []),
               "impactos": getattr(tl, "impactos", [])}
    if getattr(tl, "topicos", None):
        tl_json["topicos"] = tl.topicos
    with open(os.path.join(trab, f"timeline{suf}.json"), "w", encoding="utf-8") as f:
        json.dump(tl_json, f, ensure_ascii=False, indent=1)
    durs = [s["n"] / FPS for s in tl.segs]
    log(f"   {len(tl.segs)} planos em {tl.total:.1f}s (média {sum(durs) / max(1, len(durs)):.2f}s/plano, "
        f"{len(tl.inserts)} inserções que pausam a voz)")
    if estilo != "diggo":
        ppm = len(tl.segs) / max(1e-6, tl.total / 60.0)
        meta = cfg.get("meta_planos_min", [20, 26])
        ok = "dentro da meta" if meta[0] <= ppm <= meta[1] else "FORA da meta"
        log(f"   estilo {estilo}: {ppm:.1f} planos/min ({ok} {meta[0]}-{meta[1]}); "
            f"{cortes_visuais(tl.segs) / max(1e-6, tl.total / 60.0):.1f} trocas de mídia/min; "
            f"{len(getattr(tl, 'topicos', []))} tópico(s)")
    if args.so_plano:
        for s, r in zip(tl.segs, resumo):
            mk = _marcas(s["cfg"]) if estilo != "diggo" else ""
            print(f"{r['ini']:7.2f} {r['dur']:5.2f}  {r['tipo']:7} {r['mov']:9} {r['arquivo'][:28]:28} "
                  f"{('[' + mk + '] ') if mk else ''}| {r['fala']}")
        return

    # render
    log(f"4/5 renderizando clipes ({args.workers} em paralelo)...")
    outs = [os.path.join(clips_dir, f"{k}.mp4") for k in keys]
    base_jobs = [(s, outs[i], None) for i, s in enumerate(tl.segs) if s["cfg"]["tipo"] not in ("meme", "palavra")]
    feitos = 0
    with cf.ProcessPoolExecutor(max_workers=args.workers) as ex:
        futs = [ex.submit(render._job, j) for j in base_jobs]
        for fu in cf.as_completed(futs):
            fu.result()
            feitos += 1
            if feitos % 10 == 0 or feitos == len(futs):
                log(f"   base {feitos}/{len(futs)}")
        # memes/palavras usam o último quadro do plano anterior: rodam em ondas paralelas
        # (cada onda = os que já têm o clipe anterior pronto)
        falta = [i for i, s in enumerate(tl.segs) if s["cfg"]["tipo"] in ("meme", "palavra")]
        while falta:
            prontos = [i for i in falta if i == 0 or (i - 1) not in falta]
            jobs = [ex.submit(render._job, (tl.segs[i], outs[i], outs[i - 1] if i > 0 else None))
                    for i in prontos]
            for fu in jobs:
                fu.result()
            falta = [i for i in falta if i not in prontos]
        log(f"   memes/palavras prontos")
    lista = os.path.join(trab, f"lista{suf}.txt")
    with open(lista, "w", encoding="utf-8") as f:
        for o in outs:
            f.write("file '" + o.replace("\\", "/").replace("'", "'\\''") + "'\n")

    log("5/5 mixando áudio e gerando o vídeo final...")
    # trechos de música (config.musica lista): 13,5 dB antes do sidechain suave => ~17-18 dB
    # abaixo da voz enquanto ele fala. Arquivo único (modo antigo): 14 dB + sidechain forte.
    from lib import trilha
    em_trechos = bool(getattr(tl, "musica", None))
    if estilo != "diggo":   # o preset do estilo traz o nível (opinião: 16,5 dB)
        padrao_db = cfg.get("musica_db_abaixo", trilha.DB_ABAIXO_TRECHOS if em_trechos else 14.0)
    else:
        padrao_db = trilha.DB_ABAIXO_TRECHOS if em_trechos else cfg.get("musica_db_abaixo", 14.0)
    db_abaixo = float(cfg_m.get("musica_db_abaixo", padrao_db))
    sc = cfg.get("musica_sidechain") or (trilha.SIDECHAIN_TRECHOS if em_trechos else None)
    mix = audio.mixar(tl, limpa, trab, musica=musica, db_abaixo=db_abaixo, cfg=cfg,
                      sidechain=sc, stems=args.stems)
    codec = args.codec
    if codec == "auto":
        codec = "nvenc" if nvenc_disponivel() else "x264"
    venc = {"nvenc": ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "20", "-b:v", "0",
                      "-profile:v", "high"],
            "x264": ["-c:v", "libx264", "-preset", "medium", "-crf", "20"],
            "copia": ["-c:v", "copy"]}[codec]
    base_cmd = ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lista, "-i", mix,
                "-map", "0:v", "-map", "1:a"]
    tail = ["-pix_fmt", "yuv420p", "-r", str(FPS)] if codec != "copia" else []
    tail += ["-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-t", f"{tl.total:.3f}", saida]
    try:
        run(base_cmd + venc + tail)
    except RuntimeError as e:
        if codec != "nvenc":
            raise
        log(f"NVENC falhou, caindo para x264 ({str(e).splitlines()[-1][:120]})")
        run(base_cmd + ["-c:v", "libx264", "-preset", "medium", "-crf", "20"] + tail)
        codec = "x264"
    log(f"PRONTO: {saida}  ({tl.total:.1f}s de vídeo, {codec}, {time.time() - t0:.0f}s de processamento)")


if __name__ == "__main__":
    main()
