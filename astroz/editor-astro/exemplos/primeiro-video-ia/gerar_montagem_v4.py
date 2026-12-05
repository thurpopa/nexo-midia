"""Montagem v4 do vídeo da IA (ASTRO).

Parte da v3 aprovada (gerar_montagem.py) e:
  1) remapeia os tempos da v3 para a voz nova (sem "volta"/retomadas e respiradas) alinhando
     a sequência de palavras antiga (_astro_voz_editada_v3/palavras.json) com a nova
     (_astro_voz_editada/palavras.json) por difflib, com interpolação linear entre palavras;
  2) troca os memes repetidos por memes atuais variados e reações de anime que "brotam"
     de baixo por cima do b-roll ("entrada": "sobe");
  3) troca prints de Wikipedia/notícia por fotos reais e páginas reais dos papers;
  4) música em trechos com impactos (a música some com transição nos momentos fortes).

Saída: montagem.json (a v3 fica em v3_ref/montagem.json).
Tempos "t" dos planos da v3 estão em segundos da voz limpa da v3; os planos novos usam
âncoras de palavra na voz nova: A("palavra", tempo_aprox) / D(...) = início / fim da palavra.
"""
import bisect
import difflib
import json
import os
import re
import sys
import unicodedata

AQUI = os.path.dirname(os.path.abspath(__file__))
os.chdir(AQUI)


def norm(s):
    s = unicodedata.normalize("NFD", str(s).lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "", s)


VELHA = json.load(open("_astro_voz_editada_v3/palavras.json", encoding="utf-8"))["palavras"]
NOVA = json.load(open("_astro_voz_editada/palavras.json", encoding="utf-8"))["palavras"]

# ------------------------------------------------------------------ remapeamento v3 -> v4
_na, _nb = [norm(w["w"]) for w in VELHA], [norm(w["w"]) for w in NOVA]
_sm = difflib.SequenceMatcher(None, _na, _nb, autojunk=False)
_pts = []
for a, b, n in _sm.get_matching_blocks():
    for k in range(n):
        _pts.append((VELHA[a + k]["ini"], NOVA[b + k]["ini"]))
        _pts.append((VELHA[a + k]["fim"], NOVA[b + k]["fim"]))
_pts.sort()
_xs, _ys = [], []
for x, y in _pts:            # monotônico
    if _xs and (x <= _xs[-1] or y < _ys[-1]):
        continue
    _xs.append(x)
    _ys.append(y)


def remap(t):
    i = bisect.bisect_right(_xs, t)
    if i == 0:
        return max(0.0, _ys[0] - (_xs[0] - t))
    if i >= len(_xs):
        return _ys[-1] + (t - _xs[-1])
    x0, x1, y0, y1 = _xs[i - 1], _xs[i], _ys[i - 1], _ys[i]
    return y0 if x1 == x0 else y0 + (y1 - y0) * (t - x0) / (x1 - x0)


# ------------------------------------------------------------------ âncoras na voz nova
def _achar(palavra, aprox):
    alvo = norm(palavra)
    c = [w for w in NOVA if norm(w["w"]) == alvo] or \
        [w for w in NOVA if norm(w["w"]).startswith(alvo) or (alvo.startswith(norm(w["w"])) and norm(w["w"]))]
    if not c:
        raise SystemExit(f"palavra não encontrada: {palavra}")
    w = min(c, key=lambda w: abs(w["ini"] - aprox))
    if abs(w["ini"] - aprox) > 4.0:
        raise SystemExit(f"'{palavra}' mais perto de {aprox} está em {w['ini']}")
    return w


def A(palavra, aprox, mais=0.0):
    """Início da palavra (voz nova)."""
    return round(_achar(palavra, aprox)["ini"] + mais, 3)


def D(palavra, aprox, mais=0.04):
    """Fim da palavra (voz nova): meme entra depois da frase."""
    return round(_achar(palavra, aprox)["fim"] + mais, 3)


# ------------------------------------------------------------------ atalhos de mídia
G = lambda n: f"midia/graf/{n}.mp4"
P = lambda n: f"midia/prints/{n}.png"
D_ = lambda n: f"midia/detroit_bruto/{n}.mp4"
NV = "midia/novas/"
ART = lambda n: f"{NV}artigos/{n}.png"
FOT = lambda n: f"{NV}fotos/{n}"
ANI = lambda n: f"{NV}anime/anime_{n}.png"
MEM = lambda n: f"{NV}memes/meme_{n}.png"
SOM = lambda n: f"{NV}sons/{n}.wav"


def g(t, n, **k): return dict(t=t, tipo="video", arquivo=G(n), mudo=True, **k)
def p(t, n, mov="push", **k): return dict(t=t, tipo="imagem", arquivo=P(n), movimento=mov, **k)
def img(t, arq, mov="push", **k): return dict(t=t, tipo="imagem", arquivo=arq, movimento=mov, **k)
def d(t, n, ini, **k): return dict(t=t, tipo="video", arquivo=D_(n), inicio=ini, mudo=True, **k)
def w(t, txt, dur, **k): return dict(t=t, tipo="palavra", texto=txt, dur=dur, **k)


def sai(som=None, dur=None):
    """Impacto: a música some (fade 0,3 s até o corte) e volta 0,8 s depois do plano."""
    k = {"musica": "sai"}
    if som:
        k["musica_som"] = som
    if dur:
        k["musica_dur"] = dur
    return k


# ------------------------------------------------------------------ planos da v3 (tempo v3)
# Comentário "v4:" = o que mudou em relação à v3.
V3 = [
 img(0.0, ART("lacker_post_topo"), "zoom_out"),                     # v4: post real do Lacker (era print baixo)
 g(6.6, "g01_terminal_pe"),
 img(9.3, ART("artigo_riemann_alpoge_claude_titulo")),             # v4: paper real (era notícia)
 g(16.0, "g02_lean_17mi"),
 p(21.9, "p14_lean_cert"),
 g(25.4, "g03_ninguem_entende", **sai("whoosh")),
 g(28.6, "g04_seis_anos", **sai("impacto")),
 g(32.3, "g02b_lean_fundo"),
 g(35.1, "g05_pergunta_errada", **sai("swoosh")),
 d(38.4, "markus", 74), d(43.3, "hank_cenas", 80.5),               # revisão: 66 entrava no trecho preto (68,3 s do clipe)
 p(46.4, "p09_imo"),
 img(50.5, ART("nobel_2024_hassabis_jumper_comunicado")),           # v4: era Wikipedia (Milênio)
 img(54.5, ART("lean_navier_repositorio_github")),                  # v4: era Wikipedia (Buckmaster)
 img(58.4, FOT("foto_lacker_github.png"), escala=0.72),             # v4: foto real do Kevin Lacker
 img(60.7, ART("artigo_gpt3_titulo_autores")),                      # v4: paper real do GPT-3
 g(64.0, "g07_175bi"), g(67.7, "g08_nao_sei"),
 img(69.8, ART("lacker_post_olhos_trecho"), "punch", zoom=1.6, foco=[0.3, 0.74]),  # v4: trecho real (sol)
 g(74.2, "g62_chat_sol"),
 p(78.8, "p01_lacker", "pan_baixo"),
 g(80.9, "g63_chat_1700"),
 # v3: meme monkey_puppet (87.0) -> v4: The Rock + som (abaixo)
 # v3: palavra TIO DO CHURRASCO (88.7) -> v4: na palavra "tio" (abaixo)
 img(91.1, ART("artigo_gpt3_pagina1"), "punch", zoom=1.9, foco=[0.5, 0.11]),
 g(94.0, "g55_chatgpt"), g(100.0, "g09_1mi_5dias"), g(104.9, "g10_barras_100mi"),
 # v3: harold + "O MUNDO INTEIRO OUVINDO" -> v4: Megamind + palavra em "mundo" (abaixo)
 img(115.4, ART("artigo_mata_avianca_cabecalho"), escala=0.86),   # revisão: escala p/ não cortar a margem                  # v4: decisão real do tribunal
 g(119.8, "g11_6_casos"),
 img(123.7, ART("artigo_mata_avianca_trecho_chatgpt"), escala=0.92),  # v4: trecho "ChatGPT" da decisão
 w(127.8, "GUARDA ESSE ADVOGADO", 2.3, fundo="preto"),
 p(130.2, "p04_bard"),
 g(136.1, "g12_100bi", **sai("grave", 2.6)),
 g(140.3, "g13_na_propaganda"),
 p(142.1, "p04b_bard"),
 # v3: pikachu + vine_boom -> v4: gato gargalhando + risadinha (abaixo)
 p(144.4, "p26_gemini"), g(147.5, "g14_corrida_2023"), g(153.4, "g56_sora"),
 g(159.0, "g15_encerrado", **sai("tech", 2.6)),
 w(164.7, "DEEPFAKE E CUSTO", 2.6, fundo="preto"), g(167.9, "g16_acertar_demais"),
 w(173.4, "QUASE NINGUÉM COMENTOU", 2.0, fundo="preto"), d(175.4, "cidade", 50), g(181.3, "g57_o1"),
 g(187.0, "g17_aime"),
 g(189.9, "g18_trocar_de_time", **sai("impacto")),
 img(193.0, ART("nobel_2024_hassabis_jumper_comunicado"), "punch", zoom=1.5, foco=[0.35, 0.22]),  # v4: comunicado real
 g(197.8, "g19_nobel"), g(201.0, "g01b_terminal_pe_cinza"),
 img(202.2, FOT("foto_hassabis_nobel.jpg")),                         # v4: foto real (Hassabis)
 # v3: roll_safe -> v4: hamster encarando (abaixo)
 d(207.7, "cidade", 36),                                            # v4: era Wikipedia do Detroit
 d(213.9, "abertura", 2.0),                                         # v4: tela-título do jogo no nome
 d(217.6, "cidade", 20), d(222.0, "cidade", 26),
 g(225.7, "g44_divergente"), d(228.0, "hank_cenas", 86), d(234.5, "hank_cenas", 98),
 d(242.2, "markus", 2), g(245.9, "g58_escada1"), p(250.0, "p26_gemini", "punch", zoom=1.4, foco=[0.5, 0.6]),
 g(253.5, "g59_escada2"),
 d(258.4, "kara_alice", 56), g(261.8, "g60_escada3"), g(266.7, "g61_escada_final"),
 g(271.5, "g22_icones"), g(274.4, "g21_agi_chegou"), d(276.4, "cidade", 110),
 p(280.3, "p07b_figure"), g(283.9, "g23_11meses"), g(285.0, "g24_turnos"), g(286.4, "g25_30mil"),
 g(289.3, "g26_neo"),                                               # v4: era Wikipedia (NEO); gráfico NEO inteiro
 d(295.8, "kara_alice", 8.0),                                      # revisão: era print da Wikipedia (NEO); Kara = androide doméstica
 g(301.3, "g27_estagiario"),
 # v3: monkey_puppet + huh_gato -> v4: torcedor decepcionado + bruh (abaixo)
 w(304.7, "AGORA SEGURA", 1.5, fundo="preto", **sai("riser")),
 p(306.3, "p09_imo"), g(314.6, "g28_imo"), g(320.5, "g01b_terminal_pe_cinza"), p(323.7, "p26_gemini"),
 p(327.0, "p10_clay"), w(332.1, "US$ 1 MILHÃO CADA", 2.8, fundo="preto"), g(335.0, "g29_milenio"),
 img(340.6, FOT("foto_perelman_1993.jpg"), "punch", zoom=1.25, foco=[0.5, 0.42]),  # v4: foto real do Perelman
 g(344.4, "g30_fatura"),
 # v3: sad_pablo -> v4: gato banana chorando + violino (abaixo)
 p(348.2, "p11_navier"), g(354.0, "g31_navier"),
 w(359.0, "EXPLODIR", 2.3, fundo="preto", **sai("impacto")),
 g(361.4, "g32_10mil_agentes"),
 g(365.5, "g33_mas"), g(366.7, "g34_forca_externa"), p(372.3, "p11_navier", "punch", zoom=1.6, foco=[0.5, 0.85]),
 g(375.2, "g35_treta", **sai("grave")),
 img(376.6, FOT("foto_buckmaster_2024.jpg"), escala=0.86),          # v4: foto real (era Wikipedia)
 # v3: monkey_puppet -> v4: Mr. Incredible sombrio + dun dun (abaixo)
 img(385.2, FOT("foto_buckmaster_2024_grupo.jpg"), escala=0.8),     # v4: foto real de Oberwolfach
 g(390.0, "g36_alpoge"),
 img(393.5, ART("artigo_alpoge_carta_pagina1"), "punch", zoom=1.35, foco=[0.5, 0.2]),  # v4: texto do Alpöge
 p(398.7, "p11_navier", "punch", zoom=1.4, foco=[0.5, 0.3]), g(403.6, "g37_rascunho"),
 p(406.6, "p13b_riemann", "punch", zoom=1.8, foco=[0.4, 0.88]),
 g(407.9, "g38_riemann", **sai("riser")),
 img(411.4, ART("lean_riemann_teorema_main")),                       # v4: Lean real (era gráfico genérico)
 img(415.8, ART("lean_riemann_verificacao_175187_modulos"), escala=0.9),  # revisão: não cortar o título          # v4: verificação real
 g(421.6, "g40_ta_correta", **sai("tech")),
 img(423.0, ART("artigo_riemann_alpoge_claude_pagina1")),             # v4: paper real ("working draft")
 p(427.8, "p10_clay", "punch", zoom=1.6, foco=[0.35, 0.35]), g(431.5, "g29b_milenio_ativo"),
 g(437.4, "g41_ativo", **sai("grave")),
 p(438.3, "p10_clay", "push", zoom=1.15, foco=[0.55, 0.6]),          # v4: era Wikipedia (Milênio)
 g(446.1, "g02b_lean_fundo"),
 g(447.8, "g29b_milenio_ativo"),
 g(453.7, "g42_podem", **sai("swoosh")),
 img(454.5, FOT("foto_perelman_1993.jpg"), "punch", zoom=1.5, foco=[0.5, 0.4]),  # v4: Perelman de novo (callback)
 img(457.9, ART("lean_riemann_teorema_main"), "punch", zoom=1.5, foco=[0.3, 0.3]),
 g(461.1, "g43_maquina_confere", **sai("tech")),
 d(463.1, "cidade", 72), d(467.9, "cidade", 1.5), d(471.0, "cidade", 9.0),                 # revisão: 8,0 caía no fade para preto
 d(477.1, "cidade", 110), d(480.0, "kara_alice", 26), d(481.9, "markus", 74), d(482.6, "cidade", 92),
 d(483.1, "kara_alice", 62), d(485.9, "markus", 44), d(491.7, "hank_cenas", 62), d(497.7, "hank_cenas", 17.5),
 d(501.8, "kara_alice", 68), d(505.6, "markus", 80), w(508.2, "STANFORD · 22 A 25 ANOS", 3.0, fundo="preto"),
 p(511.4, "p26_gemini", "punch", zoom=1.3, foco=[0.5, 0.62]), g(513.8, "g45_menos19"),
 # v3: this_is_fine -> v4: anime chorando + emotional damage (abaixo)
 d(522.6, "hank_cenas", 66), p(524.8, "p16_end_conv"), g(534.0, "g46_altamente_incerta"),
 p(538.2, "p17_regra"), g(539.5, "g47_12nov"), p(545.4, "p17_regra", "punch", zoom=1.5, foco=[0.4, 0.45]),
 # v3: roll_safe -> v4: nerd emoji (abaixo)
 g(554.0, "g48_relogio"), p(556.9, "p07b_figure"),
 g(560.0, "g26_neo", inicio=1.0),                                    # v4: era Wikipedia (NEO)
 g(561.9, "g02b_lean_fundo"),
 d(564.5, "markus", 50), d(567.4, "hank_cenas", 107.0), g(571.8, "g05_pergunta_errada"),  # revisão: hank 68 tinha 0,7 s preto
 g(575.4, "g49_dormir", **sai("impacto")),
 img(577.2, ART("artigo_mata_avianca_decisao_pagina1"), "punch", zoom=1.7, foco=[0.5, 0.6]),  # v4: decisão real
 g(582.3, "g02b_lean_fundo"), g(587.6, "g01b_terminal_pe_cinza"),
 g(591.0, "g43_maquina_confere"), d(593.8, "hank_cenas", 4), d(597.0, "hank_cenas", 55.0), d(602.7, "cidade", 92),
 g(606.8, "g50_hank", **sai("whoosh", 2.6)),
 p(610.3, "p17_regra", "punch", zoom=1.7, foco=[0.4, 0.7]), g(617.0, "g51_botao"),
 d(619.8, "markus", 92), g(621.8, "g02b_lean_fundo"),
 g(625.0, "g52_quem_resolveu", **sai("impacto", 2.2)),
 dict(t=630.4, tipo="video", arquivo=G("g53_posc"), mudo=True, pausa=True, dur=5.0),
]
for x in V3:
    x["t"] = round(remap(x["t"]), 3)

# ajustes finos depois do remapeamento (o gráfico entra junto da fala dele, não antes)
AJUSTE = {"g18_trocar_de_time": A("Isso", 184.48)}
for x in V3:
    nome = os.path.splitext(os.path.basename(x.get("arquivo", "")))[0]
    if nome in AJUSTE:
        x["t"] = AJUSTE[nome]
# revisão: cartelas que entravam ~1 s antes da palavra falada -> entram NA palavra
CARTELA = {"QUASE NINGUÉM COMENTOU": ("quase", None), "EXPLODIR": ("EXPLODIR", 1.7)}
for x in V3:
    if x["tipo"] == "palavra" and x["texto"] in CARTELA:
        pal, dur = CARTELA[x["texto"]]
        x["t"] = A(pal, x["t"] + 1.0)
        if dur:
            x["dur"] = dur


# ------------------------------------------------------------------ planos novos (voz nova)
def meme(t, arq, dur, **k):
    return dict(t=t, tipo="meme", arquivo=arq, dur=dur, **k)


def anime(t, nome, dur=0.9, pos="dir", **k):
    """Reação de anime que brota de baixo por cima do b-roll (o b-roll continua)."""
    k.setdefault("escala", 0.5)
    return dict(t=t, tipo="meme", arquivo=ANI(nome), dur=dur, entrada="sobe", pos=pos, **k)


def som_meme(t, arq, som, dur, **k):
    """Meme com som: a voz pausa; a música sai durante ele."""
    k.setdefault("fundo", "blur")
    return dict(t=t, tipo="meme", arquivo=arq, som=SOM(som), dur=dur, musica="sai", **k)


NOVOS = [
 # gancho
 img(A("quantos", 3.6), ART("lacker_post_pe_dois_olhos"), escala=0.92),
 anime(D("2.", 9.2), "rindo_2", 0.75, pos="dir", escala=0.55),
 # GPT-3 / Lacker
 anime(D("artificial.", 76.3), "desentendida_1", 0.9, pos="dir"),
 anime(D("existia.", 82.9), "confusa_1", 0.85, pos="esq"),
 som_meme(D("dura.", 85.3, 0.0), MEM("the_rock_sobrancelha"), "meme_rock_sobrancelha", 1.7, entrada="encolhe"),
 w(A("tio", 86.3), "TIO DO CHURRASCO", 2.2),
 # ChatGPT
 meme(D("lá.", 107.9), MEM("megamind_espiando"), 0.85, entrada="encolhe"),
 w(A("mundo", 108.8), "O MUNDO INTEIRO OUVINDO", 2.0, fundo="preto"),
 anime(D("IA.", 119.0), "facepalm_1", 1.0, pos="dir"),
 # Bard
 som_meme(D("imagina?", 138.9, 0.0), MEM("gato_gargalhando"), "sfx_risadinha", 1.5, escala=0.5),
 som_meme(D("74.", 184.1, 0.0), ANI("chocada_2"), "meme_anime_ahh", 1.2, entrada="sobe", pos="dir",
          escala=0.6, fundo=None),
 meme(D("mesmo?", 201.5), MEM("hamster_encarando"), 1.0, escala=0.55),
 img(A("prêmio", 199.1), FOT("foto_jumper_nobel.jpg")),             # Jumper no "prêmio Nobel"
 # Degraus / AGI
 anime(D("existe.", 254.0), "decepcionada_1", 0.85, pos="dir"),
 meme(D("respira.", 267.8), MEM("chill_guy"), 1.2, entrada="sobe", pos="centro", escala=0.7),
 som_meme(D("incluso.", 295.5, 0.0), MEM("torcedor_decepcionado"), "meme_bruh", 1.2, escala=0.5),
 # IMO / milênio
 som_meme(D("organizadores.", 311.4, 0.0), MEM("absolute_cinema"), "meme_xbox_achievement", 1.5, entrada="encolhe"),
 som_meme(D("mínimo.", 337.7, 0.0), MEM("banana_cat_chorando"), "meme_sad_violin", 1.9, escala=0.5),
 # Navier-Stokes / briga
 img(A("que", 370.8), ART("lean_navier_teorema_github"), escala=0.95),
 anime(D("nega.", 373.5), "emburrada_1", 0.85, pos="esq"),
 som_meme(D("Anthropic.", 378.6, 0.0), MEM("mr_incredible_sombrio"), "meme_dun_dun", 1.7, fundo="preto", escala=0.6),
 img(A("Guarda", 381.3), FOT("foto_alpoge_2024.jpg"), escala=0.6),
 anime(D("dia.", 387.6), "chocada_3", 0.85, pos="dir", escala=0.62),
 img(A("feita", 398.8), ART("artigo_alpoge_carta_trecho_claude"), escala=0.94),
 # Clay
 anime(D("provas.", 419.2), "triste_4", 0.9, pos="dir"),
 meme(D("espera.", 432.0), MEM("esqueleto_esperando"), 0.9, escala=0.5),
 w(A("versão", 433.0), "A VERSÃO HONESTA", 2.0, fundo="preto"),
 # Detroit / tese
 meme(D("videogame.", 458.7), MEM("anime_escondida_exterminador"), 1.1, escala=0.55),
 som_meme(D("abre.", 509.4, 0.0), ANI("triste_3"), "meme_emotional_damage", 1.9, entrada="sobe", pos="centro",
          escala=0.75, fundo=None),
 anime(D("moral.", 525.06), "pensativa_1", 0.9, pos="dir"),
 meme(D("sabe?", 537.4), MEM("nerd_emoji"), 1.0, entrada="sobe", pos="centro", escala=0.6),
 anime(D("interferir.", 577.2), "triste_1", 0.95, pos="esq", escala=0.55),
 meme(D("enquanto.", 602.8), MEM("wojak_mascara"), 1.0, entrada="sobe", pos="dir", escala=0.6),
 # marcador: troca de bloco no "Fala, rapaziada" (a troca de música some no whoosh)
 dict(tipo="impacto", t=A("Fala", 44.74), dur=0.5),   # revisão: sem swoosh (mascarava "Fala, rapaziada")
]
for x in NOVOS:
    if x.get("fundo", 1) is None:
        del x["fundo"]

L = sorted(V3 + NOVOS, key=lambda x: (x["t"], 0 if x["tipo"] in ("imagem", "video") else 1))
for x in L:
    if x["tipo"] == "video" and "graf" in x["arquivo"]:
        x.setdefault("dividir", False)

# ------------------------------------------------------------------ música
MUS = "midia/musica/"
config = {
    "gancho": round(A("Fala", 44.74), 2),
    "musica_db_abaixo": 16.5,   # revisão: 13,5 deixava a cama a ~11 dB da voz em vários trechos
    "musica": [
        {"arquivo": MUS + "digital-clouds_175.mp3", "de": 0, "ate": A("Fala", 44.74)},      # gancho
        {"arquivo": MUS + "sleepy-cat_135.mp3", "ate": A("Em", 110.54)},                   # GPT-3 / ChatGPT
        {"arquivo": MUS + "a-blue-day_150.mp3", "inicio": 26, "ate": A("Uma", 201.68), "db": -2.5},  # revisão: melodia na faixa da voz     # advogado, Bard, corrida, o1, Nobel
        {"arquivo": MUS + "deep-meditation_109.mp3", "inicio": 22, "ate": A("Agora", 296.0)},  # Detroit, degraus, robôs
        {"arquivo": MUS + "digital-clouds_175.mp3", "ate": A("20", 382.58)},                # IMO, milênio, Navier-Stokes
        {"arquivo": MUS + "unforgiven_890.mp3", "inicio": 40, "ate": A("E", 603.04), "db": -1.5},  # revisão: -1,5 (faixa cheia)       # Riemann, Detroit, tese (tensa)
        {"arquivo": MUS + "deep-meditation_109.mp3", "inicio": 22, "ate": "fim"},           # pergunta final + créditos
    ],
    "impactos": [
        {"t": A("20", 382.58), "dur": 0.6, "som": "riser"},     # entra a faixa tensa (Riemann)
        {"t": A("E", 603.04), "dur": 0.5, "som": "swoosh"},     # sai a tensa (pergunta final)
    ],
}
json.dump({"config": config, "planos": L}, open("montagem.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=0)

# ------------------------------------------------------------------ resumo
if "-v" in sys.argv:
    sys.stdout.reconfigure(encoding="utf-8")
    for x in L:
        tx = " ".join(w_["w"] for w_ in NOVA if x["t"] - 0.01 <= w_["ini"] < x["t"] + 2.5)
        nome = os.path.basename(x.get("arquivo", x.get("texto", "")))
        print(f"{x['t']:7.2f} {x['tipo'][:5]:5} {nome[:34]:34} {x.get('musica', ''):3} | {tx[:70]}")
memes = [x for x in L if x["tipo"] == "meme"]
print(len(L), "planos;", len(memes), "memes/reações;", sum(1 for x in memes if x.get("som")), "com som;",
      sum(1 for x in L if x.get("musica") == "sai"), "impactos em plano")
