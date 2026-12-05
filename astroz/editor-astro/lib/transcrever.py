"""Transcrição com openai-whisper (word_timestamps). Roda sozinho, pode ser chamado
com outro Python (ex.: o venv que tem whisper+torch):
    python transcrever.py voz_limpa.wav palavras.json [modelo] [lingua]
"""
import json
import sys


def transcrever(wav, saida, modelo="small", lingua="pt"):
    import whisper
    try:
        import torch
        cuda = torch.cuda.is_available()
    except Exception:
        cuda = False
    m = whisper.load_model(modelo, device="cuda" if cuda else "cpu")
    r = m.transcribe(wav, language=lingua, word_timestamps=True, fp16=cuda,
                     condition_on_previous_text=False, verbose=None)
    palavras = []
    for seg in r.get("segments", []):
        for w in seg.get("words", []) or []:
            txt = w["word"].strip()
            if txt:
                palavras.append({"w": txt, "ini": round(float(w["start"]), 3),
                                 "fim": round(float(w["end"]), 3)})
    with open(saida, "w", encoding="utf-8") as f:
        json.dump({"texto": r.get("text", "").strip(), "modelo": modelo, "palavras": palavras},
                  f, ensure_ascii=False, indent=1)
    print(f"[whisper] {len(palavras)} palavras ({'GPU' if cuda else 'CPU'})", flush=True)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    a = sys.argv[1:]
    transcrever(a[0], a[1], a[2] if len(a) > 2 else "small", a[3] if len(a) > 3 else "pt")
