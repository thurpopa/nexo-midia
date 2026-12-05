"""Utilidades comuns: ffmpeg/ffprobe, leitura/escrita de áudio, constantes."""
import json
import os
import subprocess
import sys

import numpy as np

W, H, FPS = 1920, 1080, 30
SR = 48000

IMG_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
VID_EXT = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi", ".gif"}
AUD_EXT = {".wav", ".mp3", ".m4a", ".aac", ".ogg", ".flac", ".opus"}

FONTE_KW = "C:/Windows/Fonts/seguibl.ttf"      # Segoe UI Black (fallbacks abaixo)
FONTES_FALLBACK = ["C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/impact.ttf"]

# estilo "opiniao" (lib/estilos.py): acento azul da marca e avatar da presença ASTRO
AZUL = "#2EA8FF"
AVATAR_PADRAO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                             "perfil", "ASTRO_perfil_b_led.png")
AVATAR_RAIO_PADRAO = 0.355   # b_led: o "A" cabe num círculo de 35,5% do lado (o anel do PNG fica de fora)


def log(*a):
    print("[astro]", *a, flush=True)


def run(cmd, quiet=True, input_bytes=None):
    """Roda um comando; em erro mostra o fim do stderr e levanta."""
    # stdin=DEVNULL quando não há entrada: o ffmpeg lê o console (tecla 'q') e, com vários
    # processos em paralelo herdando o mesmo stdin, pode ficar esperando.
    kw = {"input": input_bytes} if input_bytes is not None else {"stdin": subprocess.DEVNULL}
    r = subprocess.run(cmd, stdout=subprocess.PIPE if quiet else None, stderr=subprocess.PIPE, **kw)
    if r.returncode != 0:
        err = r.stderr.decode("utf-8", "replace")[-2500:]
        raise RuntimeError(f"falhou: {' '.join(map(str, cmd[:6]))} ...\n{err}")
    return r


def ffmpeg_stderr(cmd):
    r = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    return r.returncode, r.stderr.decode("utf-8", "replace")


def probe(path):
    r = run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format",
             "-show_streams", str(path)])
    return json.loads(r.stdout.decode("utf-8", "replace"))


def duracao(path):
    info = probe(path)
    try:
        return float(info["format"]["duration"])
    except (KeyError, ValueError):
        for s in info.get("streams", []):
            if "duration" in s:
                return float(s["duration"])
    return 0.0


def tem_audio(path):
    return any(s.get("codec_type") == "audio" for s in probe(path).get("streams", []))


def dims_video(path):
    """(largura, altura) já considerando rotação de vídeo de celular."""
    for s in probe(path).get("streams", []):
        if s.get("codec_type") == "video":
            w, h = int(s["width"]), int(s["height"])
            rot = 0
            for sd in s.get("side_data_list", []) or []:
                if "rotation" in sd:
                    rot = int(float(sd["rotation"]))
            rot = int(s.get("tags", {}).get("rotate", rot))
            if abs(rot) % 180 == 90:
                w, h = h, w
            return w, h
    raise RuntimeError(f"sem vídeo em {path}")


def ler_audio(path, sr=SR, mono=True, af=None, inicio=None, dur=None):
    cmd = ["ffmpeg", "-v", "error"]
    if inicio:
        cmd += ["-ss", f"{inicio:.3f}"]
    if dur:
        cmd += ["-t", f"{dur:.3f}"]
    cmd += ["-i", str(path), "-vn", "-ac", "1" if mono else "2", "-ar", str(sr)]
    if af:
        cmd += ["-af", af]
    cmd += ["-f", "f32le", "-"]
    r = run(cmd)
    x = np.frombuffer(r.stdout, dtype=np.float32).copy()
    if not mono:
        x = x.reshape(-1, 2)
    return x


def escrever_audio(path, x, sr=SR):
    ch = 1 if x.ndim == 1 else x.shape[1]
    run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(sr), "-ac", str(ch), "-i", "-",
         "-c:a", "pcm_s24le", str(path)], input_bytes=np.ascontiguousarray(x, dtype=np.float32).tobytes())


def medir_loudness(path, pre=""):
    """Primeira passada do loudnorm: devolve dict com input_i etc."""
    af = (pre + "," if pre else "") + "loudnorm=I=-16:TP=-1.5:LRA=7:print_format=json"
    _, err = ffmpeg_stderr(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", af,
                            "-f", "null", "-"])
    i = err.rfind("{")
    j = err.rfind("}")
    return json.loads(err[i:j + 1])


def loudnorm_2p(entrada, saida, I=-16.0, TP=-1.5, LRA=7.0, pre="", extra=None):
    """Loudnorm em duas passadas (linear quando possível)."""
    af_pre = (pre + ",") if pre else ""
    _, err = ffmpeg_stderr(["ffmpeg", "-hide_banner", "-nostats", "-i", str(entrada), "-af",
                            f"{af_pre}loudnorm=I={I}:TP={TP}:LRA={LRA}:print_format=json",
                            "-f", "null", "-"])
    m = json.loads(err[err.rfind("{"):err.rfind("}") + 1])
    ln = (f"loudnorm=I={I}:TP={TP}:LRA={LRA}:measured_I={m['input_i']}:measured_TP={m['input_tp']}"
          f":measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}"
          f":offset={m['target_offset']}:linear=true:print_format=summary")
    cmd = ["ffmpeg", "-y", "-hide_banner", "-nostats", "-i", str(entrada), "-af", af_pre + ln,
           "-ar", str(SR)] + (extra or ["-c:a", "pcm_s24le"]) + [str(saida)]
    run(cmd)
    return m


def nvenc_disponivel():
    try:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-v", "error", "-f", "lavfi", "-i",
                            "color=black:s=256x256:d=0.2", "-c:v", "h264_nvenc", "-f", "null", "-"], stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
        return r.returncode == 0
    except Exception:
        return False


def ext(path):
    return os.path.splitext(str(path))[1].lower()


def utf8_stdout():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
