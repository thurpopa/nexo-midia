"""Gera montagem.json do vídeo "O que é a vida" (astroz), no estilo Diggo do editor ASTRO
(o mesmo da v4 do vídeo da IA), com respiros sem voz entre os blocos.

Tempos em segundos da voz limpa (_astro_voz/frases.txt). Respiro = inserções que pausam a
voz (vídeo/imagem mudos) com a música subindo ("musica": "sobe", patch em lib/trilha.py).
"""
import json
import os
import subprocess

AQUI = os.path.dirname(os.path.abspath(__file__))
M = "midia/"
I = "midia/img/"
planos = []
respiros = []   # (t_voz, [(arquivo, dur, inicio)], legenda) -> usado também pelo gerador de legendas


def dur_video(arq):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                        os.path.join(AQUI, arq)], capture_output=True, text=True)
    return float(r.stdout.strip())


def img(t, nome, **kw):
    planos.append({"t": t, "tipo": "imagem", "arquivo": I + nome + ".jpg", **kw})


def vid(t, nome, inicio=0.0, **kw):
    planos.append({"t": t, "tipo": "video", "arquivo": M + nome + ".mp4", "inicio": inicio, "mudo": True, **kw})


def pal(t, texto, dur, **kw):
    planos.append({"t": t, "tipo": "palavra", "texto": texto, "dur": dur, "fundo": kw.pop("fundo", "preto"), **kw})


def respiro(t, itens, legenda, nivel=9.0, som=None):
    """Bloco sem narração: cada item vira uma inserção que pausa a voz, a música sobe."""
    respiros.append({"t": t, "itens": itens, "legenda": legenda})
    for k, (nome, dur, ini) in enumerate(itens):
        eh_img = nome.startswith("img:")
        p = {"t": t, "tipo": "imagem" if eh_img else "video", "pausa": True, "dur": dur,
             "musica": "sobe", "musica_nivel_db": nivel}
        if eh_img:
            p["arquivo"] = I + nome[4:] + ".jpg"
        else:
            p.update(arquivo=M + nome + ".mp4", inicio=ini, mudo=True)
        if k == 0 and som:
            p["musica_som"] = som
        planos.append(p)


# ---------------------------------------------------------------- abertura: Apollo 8 (áudio real)
planos.append({"t": 0.0, "tipo": "video", "arquivo": M + "apollo8_intro.mp4", "inicio": 0, "mudo": False,
               "pausa": True, "dur": 23.2, "movimento": "parado", "musica": "sai", "volume_db": 0})

# ---------------------------------------------------------------- bloco 1: gancho
img(0.0, "bebe", movimento="punch", zoom=1.4, foco=[0.5, 0.45])
img(1.55, "multidao")
vid(2.98, "apollo11-astronauta", 0.5)
img(5.6, "piramides")
img(7.9, "multidao", movimento="punch", zoom=1.6, foco=[0.45, 0.55])
img(10.45, "bebe", movimento="zoom_out")
vid(13.3, "terra-iss-1", 1.0)
pal(16.7, "O QUE É ESTAR VIVO?", 2.2)
vid(18.9, "artemis2-janela-terra", 0.0)
img(21.0, "olhar-ceu")
img(23.3, "astro-banner", movimento="zoom_out")
respiro(25.62, [("artemis2-tripulacao-caminhando", 2.6, 0.2), ("saturnv-ignicao", 3.6, 0.2), ("saturnv-motores", 3.6, 0.8), ("saturnv-decolagem", 6.4, 1.0),
                ("saturnv-subida", 6.4, 2.5)], "Saturn V · Apollo · NASA", som="riser")

# ---------------------------------------------------------------- bloco 2: o que é vida
img(25.8, "terra", movimento="zoom_out")
img(27.5, "celulas")
img(29.5, "laboratorio")
img(32.9, "dna", movimento="punch", zoom=1.5)
vid(35.4, "fogo-1", 2.0)
pal(39.2, "E NÃO TÁ VIVO.", 1.0)
img(40.18, "virus")
img(42.4, "mimivirus", movimento="punch", zoom=1.5, foco=[0.5, 0.35])
img(44.3, "bacteria")
pal(46.5, "TÁ VIVO?", 1.0, cor="#FF2D95")
img(47.5, "celulas", movimento="punch", zoom=1.8, foco=[0.4, 0.5])
vid(48.46, "apollo11-lua", 0.5)
vid(52.0, "terra-iss-3", 2.0)
pal(52.96, "QUÍMICA QUE MUDA", 3.4, fade=True)
img(56.88, "olhar-ceu", movimento="punch", zoom=1.4, foco=[0.5, 0.35])
img(58.48, "via-lactea")
img(60.16, "dna", movimento="zoom_out")
respiro(61.3, [("hubble-orbita", 5.0, 2.0), ("img:nebulosa", 4.2, 0), ("img:pilares-criacao", 4.0, 0),
               ("img:supernova", 4.0, 0), ("img:via-lactea", 3.0, 0), ("sol-1", 3.6, 1.0)], "Hubble · Webb · SDO — NASA/ESA")

# ---------------------------------------------------------------- bloco 3: você é química
img(61.54, "celulas", movimento="zoom_out")
img(63.14, "multidao")
img(65.32, "supernova", movimento="punch", zoom=1.4)
vid(67.9, "sol-2", 0.5)
img(71.02, "crianca")
img(74.74, "celulas")
img(77.12, "dna")
pal(79.8, "VOCÊ AINDA É VOCÊ?", 1.5)
img(81.34, "abraco")
img(83.1, "olhar-ceu", movimento="zoom_out")
respiro(85.95, [("oceano-1", 4.0, 1.0), ("floresta-1", 4.0, 1.0), ("agua-viva-1", 3.6, 0.5),
                ("passaros-1", 4.0, 2.0), ("tardigrado-1", 4.4, 1.0), ("tardigrado-2", 3.0, 3.0)], "Natureza · Wikimedia Commons")

# ---------------------------------------------------------------- bloco 4: o universo se pergunta
vid(86.14, "vulcao-1", 1.0)
vid(88.2, "floresta-2", 0.5)
img(91.4, "bacteria", movimento="punch", zoom=1.6, foco=[0.5, 0.45])
img(92.9, "tubarao")
img(94.62, "samambaia")
img(98.18, "multidao", movimento="zoom_out")
img(100.36, "olhar-ceu")
img(102.86, "via-lactea", movimento="punch", zoom=1.3, foco=[0.5, 0.3])
pal(104.6, "POR QUÊ?", 1.0)
vid(105.54, "terra-iss-2", 1.0)
vid(107.5, "artemis2-janela-terra", 0.0)
respiro(109.72, [("artemis1-lancamento", 7.0, 3.0), ("artemis2-decolagem", 3.4, 0.0),
                 ("artemis2-horizonte", 3.4, 0.0), ("artemis2-lua", 3.1, 0.0), ("artemis2-eclipse", 0.9, 0.0),
                 ("artemis2-terra", 3.4, 0.0)], "Artemis I e II · NASA", som="riser")

# ---------------------------------------------------------------- bloco 5: Apollo 8 e Voyager
img(109.88, "apollo8-tripulacao", movimento="punch", zoom=1.3, foco=[0.5, 0.35])
vid(111.94, "saturnv-subida", 2.0)
img(115.18, "apollo8-lua")
vid(117.2, "er-nave", 0.0)
vid(119.08, "er-terra-nascendo", 1.0)
img(121.44, "earthrise", movimento="punch", zoom=2.4, foco=[0.52, 0.4])
img(124.8, "earthrise", movimento="zoom_out")
pal(128.2, "FOI DA TERRA.", 1.0)
vid(129.16, "artemis2-terra-longe", 0.0)
vid(131.5, "terra-iss-4", 1.0)
img(134.9, "voyager")
img(136.46, "voyager-lancamento")
vid(138.5, "orion-terra", 4.0)
vid(140.5, "hubble-terra-ponto", 0.0, movimento="parado")
img(142.84, "pale-blue-dot")
img(145.12, "pale-blue-dot", movimento="punch", zoom=3.0, foco=[0.594, 0.519])
vid(146.54, "apollo11-lancamento", 1.0)
img(147.74, "piramides", movimento="punch", zoom=1.5, foco=[0.45, 0.55])
img(148.86, "abraco", movimento="punch", zoom=1.4)
img(150.58, "crianca", movimento="zoom_out")
img(152.4, "pale-blue-dot", movimento="punch", zoom=4.0, foco=[0.594, 0.519])
respiro(154.05, [("terra-iss-5", 5.0, 1.0), ("terra-iss-4", 5.0, 4.5), ("terra-iss-7", 5.0, 1.0),
                 ("terra-iss-6", 5.0, 1.0), ("terra-iss-2", 3.0, 6.5)], "Terra vista da Estação Espacial · NASA")

# ---------------------------------------------------------------- bloco 6: tudo acaba
vid(154.18, "sol-2", 4.0)
pal(157.04, "TUDO ISSO ACABA.", 2.0, fade=True, musica="sai", musica_som="impacto")
vid(159.14, "sol-3", 0.5)
img(161.54, "gigante-vermelha")
img(164.44, "multidao", movimento="punch", zoom=1.5)
img(166.14, "piramides", movimento="zoom_out")
img(167.98, "astro-banner")
img(170.18, "astro-banner", movimento="punch", zoom=1.8, foco=[0.5, 0.5])
pal(172.2, "POR QUE ALGUMA COISA IMPORTA?", 2.9, fade=True)
img(175.18, "epicuro")
img(178.44, "epicuro", movimento="punch", zoom=1.7, foco=[0.5, 0.35])
vid(181.06, "terra-iss-3", 5.0)
img(183.88, "via-lactea", movimento="zoom_out")
img(186.38, "camus")
img(188.44, "sisifo")
img(190.6, "sisifo-stuck")
img(193.72, "sisifo", movimento="punch", zoom=1.8, foco=[0.45, 0.4])
img(195.52, "sisifo-stuck", movimento="punch", zoom=1.6, foco=[0.5, 0.35])
img(197.7, "camus", movimento="punch", zoom=1.5, foco=[0.5, 0.35])
pal(199.3, "IMAGINE SÍSIFO FELIZ.", 2.8, fade=True, musica="sai", musica_som="riser")
img(202.1, "sisifo", movimento="zoom_out")
vid(204.68, "saturnv-motores", 0.5)
respiro(206.0, [("img:por-do-sol", 4.4, 0), ("passaros-1", 4.0, 6.0), ("oceano-1", 4.0, 4.0),
                ("floresta-1", 4.0, 6.0), ("vulcao-2", 4.0, 2.0)], "Natureza · Wikimedia Commons")

# ---------------------------------------------------------------- bloco 7: porque acaba
vid(206.12, "oceano-1", 6.0)
img(207.26, "via-lactea")
vid(209.04, "terra-iss-1", 5.0)
vid(210.56, "artemis2-abraco", 0.0)
img(212.0, "abraco")
img(212.52, "por-do-sol")
img(214.68, "por-do-sol", movimento="punch", zoom=1.5)
img(215.84, "crianca")
img(218.2, "bebe", movimento="zoom_out")
pal(220.8, "PORQUE ACABA.", 1.6, fade=True)
img(222.42, "olhar-ceu")
img(224.54, "escrita")
img(226.56, "bebe")
img(228.66, "laboratorio", movimento="punch", zoom=1.4)
img(231.02, "dna")
img(232.58, "terra", movimento="zoom_out")
vid(235.5, "terra-iss-2", 4.0)
img(237.54, "escrita", movimento="punch", zoom=2.0, foco=[0.45, 0.45])
pal(240.38, "QUEM SEGURA A CANETA É VOCÊ.", 2.4, fade=True, cor="#FF2D95")
respiro(242.78, [("artemis1-lancamento", 5.0, 10.0), ("terra-iss-6", 4.0, 5.0), ("artemis2-terra", 3.4, 0.0),
                 ("apollo11-terra", 4.0, 1.0), ("terra-iss-5", 3.0, 6.0), ("img:earthrise", 4.4, 0)], "Artemis I · ISS · Apollo — NASA",
        som="riser", nivel=11.0)

# ---------------------------------------------------------------- bloco 8: pergunta final
img(242.98, "olhar-ceu", movimento="zoom_out")
img(244.9, "pale-blue-dot", movimento="punch", zoom=2.2, foco=[0.594, 0.519])
img(246.58, "escrita", movimento="punch", zoom=1.6, foco=[0.45, 0.45])
img(248.42, "multidao")
pal(249.96, "PRA VOCÊ, O QUE É A VIDA?", 2.0)
img(252.0, "earthrise", movimento="zoom_out")
# saída: a Terra nascendo de novo, só com música
planos.append({"t": 253.9, "tipo": "video", "arquivo": M + "er-terra-alta.mp4", "inicio": 0, "mudo": True,
               "pausa": True, "dur": 6.0, "musica": "sobe", "musica_nivel_db": 6.0})

# ---------------------------------------------------------------- checagens
for p in planos:
    if p["tipo"] == "video" and "dur" in p:
        d = dur_video(p["arquivo"])
        assert p["inicio"] + p["dur"] <= d + 0.05, (p["arquivo"], p["inicio"], p["dur"], d)

config = {
    "gancho": 25.6,
    "musica_db_abaixo": 16.5,
    "musica": [
        # troca de faixa logo DEPOIS de cada respiro (o respiro toca a faixa do bloco, já cheia)
        {"arquivo": "midia/musica/deep-meditation_109.mp3", "de": 0, "ate": 61.4, "inicio": 22},
        {"arquivo": "midia/musica/discover_587.mp3", "ate": 109.8, "inicio": 18},
        {"arquivo": "midia/musica/echoes_188.mp3", "ate": 154.1, "inicio": 20},
        {"arquivo": "midia/musica/silent-descent_614.mp3", "ate": 206.06, "inicio": 45},
        {"arquivo": "midia/musica/secret-garden_595.mp3", "ate": "fim", "inicio": 0, "db": -1},
    ],
}
with open(os.path.join(AQUI, "montagem.json"), "w", encoding="utf-8") as f:
    json.dump({"config": config, "planos": planos}, f, ensure_ascii=False, indent=1)
with open(os.path.join(AQUI, "respiros.json"), "w", encoding="utf-8") as f:
    json.dump(respiros, f, ensure_ascii=False, indent=1)
n_pal = sum(1 for p in planos if p["tipo"] == "palavra")
print(f"{len(planos)} planos, {n_pal} palavras, {len(respiros)} respiros "
      f"({sum(sum(i[1] for i in r['itens']) for r in respiros):.1f} s)")
