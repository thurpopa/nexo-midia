"""Preenche os capítulos de postagem.md a partir do timeline.json do ASTRO. Uso: python3 capitulos.py timeline.json"""
import json, sys
t = json.load(open(sys.argv[1]))
tp = [x["v0"] for x in t["topicos"]]
ap = [s["ini"] for s in t["segmentos"] if s["tipo"] == "presenca" and "APOSTA" in s.get("arquivo", "")]
marcas = tp + ap[:1]
fmt = lambda s: f"{int(s // 60)}:{int(s % 60):02d}"
p = "/mnt/project-files/astroz/gta-zelda/postagem.md"
txt = open(p, encoding="utf-8").read()
for k, s in enumerate(marcas, 1):
    txt = txt.replace("{cap%d}" % k, fmt(s))
open(p, "w", encoding="utf-8").write(txt)
print("duração", fmt(t["total"]), "capítulos", [fmt(s) for s in marcas])
