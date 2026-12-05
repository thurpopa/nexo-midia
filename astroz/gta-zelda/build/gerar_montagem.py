"""Gera montagem.json (editor ASTRO, estilo opiniao) do vídeo GTA 6 vs Zelda.
Âncoras em t_orig (tempo da narração ORIGINAL), tiradas de frases.json (alinhar.py), sem whisper.
Só imagem oficial: trailers da Rockstar e da Nintendo, screenshots/artes oficiais e cartões de dados próprios.
Respiros: trailer MUDO com a trilha própria subindo (sem música licenciada = sem Content ID).
Uso: python3 gerar_montagem.py frases.json narracao.txt saida/montagem.json"""
import json, sys

FR = json.load(open(sys.argv[1]))
TXT = open(sys.argv[2], encoding="utf-8").read()
SAIDA = sys.argv[3]
F = FR["frases"]
planos = []
ESTICA = 1.2   # respiros um pouco mais longos (vídeo de 7+ min)


def at(trecho, oc=1, mais=0.0):
    """Tempo (orig) em que `trecho` começa a ser dito: interpola dentro da frase pela posição do caractere."""
    k = -1
    for _ in range(oc):
        k = TXT.index(trecho, k + 1)
    for f in F:
        if f["c0"] <= k < f["c1"] + 1:
            fr = (k - f["c0"]) / max(1, f["c1"] - f["c0"])
            return round(f["ini"] + fr * (f["fim"] - f["ini"]) + mais, 3)
    raise ValueError(trecho)


def fim_par(p):
    """Fim da fala do parágrafo p (pausa antes do próximo)."""
    fs = [f for f in F if f["par"] == p]
    nx = [f for f in F if f["par"] == p + 1]
    return round((nx[0]["ini"] - 0.12) if nx else fs[-1]["fim"], 3)


V = lambda n: f"midia/vid/{n}.mp4"
I = lambda n: f"midia/img/{n}.jpg"
C = lambda n: f"midia/cards/{n}.png"


def vid(t, n, ini, **kw): planos.append({"t_orig": t, "tipo": "video", "arquivo": V(n), "inicio": ini, "mudo": True, **kw})
def img(t, n, **kw): planos.append({"t_orig": t, "tipo": "imagem", "arquivo": I(n), **kw})
def card(t, n, **kw): planos.append({"t_orig": t, "tipo": "imagem", "arquivo": C(n), "escala": "cheia", "canto": False, "pip": False, "movimento": "parado", **kw})
def pal(t, txt, dur, **kw): planos.append({"t_orig": t, "tipo": "palavra", "texto": txt, "dur": dur, "fundo": kw.pop("fundo", "preto"), **kw})
def top(t, titulo, **kw): planos.append({"t_orig": t, "tipo": "topico", "titulo": titulo, **kw})
def pres(t, txt, dur=2.4): planos.append({"t_orig": t, "tipo": "presenca", "dur": dur, "texto": txt})
def cta(t, txt=None, dur=3.0): planos.append({"t_orig": t, "tipo": "cta", "dur": dur, **({"texto": txt} if txt else {})})
def enf(t, dur, **kw): planos.append({"t_orig": t, "tipo": "enfase", "dur": dur, **kw})


def respiro(t, itens, nivel=9.0, som="riser"):
    for k, (n, ini, dur) in enumerate(itens):
        p = {"t_orig": t, "tipo": "video", "arquivo": V(n), "inicio": ini, "mudo": True, "pausa": True,
             "dur": round(dur * ESTICA, 2), "musica": "sobe", "musica_nivel_db": nivel, "pip": False}
        if k == 0 and som:
            p["musica_som"] = som
        planos.append(p)


# ======================================================= 0. gancho
vid(at("Dia 10"), "gta2c", 141.0)                       # Jason de moto com o avião
img(at("o jogo mais caro"), "jason-lucia-abracados-praia-4k", movimento="punch", zoom=1.3, foco=[0.5, 0.45])
vid(at("vai disputar"), "gta1", 36.0)
vid(at("E quem pode tirar"), "zelda", 15.3, movimento="punch", zoom=1.25)   # Link arregalado
pal(at("1998", 1), "1998", 1.1)
img(at("Sim."), "zelda_link_careta", movimento="punch", zoom=1.6, foco=[0.5, 0.45])
vid(at("O GTA 6, que fez"), "gta1", 12.0)
card(at("quase quatro bilhões", 1), "g04_379bi")
vid(at("na mesma categoria"), "zelda", 6.0)
img(at("um elfo de túnica"), "zelda_link_susto", movimento="punch", zoom=1.8, foco=[0.5, 0.4])
vid(at("que não fala uma palavra"), "zelda", 9.5)
pres(at("E sinceramente?"), "SINCERAMENTE?", 1.8)
img(at("Eu não sei quem ganha"), "duo-close-vice-city", movimento="zoom_out")
vid(at("Fica comigo"), "gta2c", 144.5)
vid(at("E se você caiu"), "gta1", 30.0)
cta(at("se inscreve"), dur=3.0)
vid(at("game, polêmica"), "gta2c", 117.0)
respiro(fim_par(0), [("gta2c", 6.0, 4.0), ("gta2c", 18.0, 3.0), ("zelda", 21.5, 3.5), ("gta2c", 63.0, 4.5)])

# ======================================================= 1. o número 99
top(at("Pra entender"), "O número\nmágico.")
vid(at("Pra entender"), "zelda", 24.6)
pal(at("Noventa e nove", 1), "99", 1.0)
card(at("Por vinte e oito anos"), "g01_99_ocarina")
vid(at("Ninguém passava"), "zelda", 51.0)
vid(at("Até que, no dia 19"), "gta2c", 39.0)
card(at("e tirou noventa e nove"), "g02_99_99")
pal(at("Empatou com o rei"), "EMPATOU COM O REI.", 1.6)
vid(at("E o detalhe"), "zelda", 57.0)
img(at("lançado o remake"), "zelda_princesa", movimento="punch", zoom=1.4, foco=[0.5, 0.4])
card(at("Noventa e seis de nota"), "g03_remake96")
vid(at("todas positivas"), "zelda", 66.5, movimento="parado")
vid(at("Ou seja: os dois"), "gta2c", 21.0)
vid(at("o jogo mais esperado"), "gta1", 3.0)
img(at("um jogo que talvez"), "zelda_link_dormindo", movimento="punch", zoom=1.5, foco=[0.5, 0.5])
respiro(fim_par(1), [("zelda", 45.0, 3.0), ("zelda", 54.5, 2.5), ("zelda", 57.0, 5.0), ("gta1", 24.0, 3.0), ("gta1", 27.0, 3.0)], som=None)

# ======================================================= 2. números
top(at("Agora, vamos ser justos"), "Números de\noutro planeta.")
vid(at("Agora, vamos ser justos"), "gta2c", 81.0)
vid(at("Os números são"), "gta1", 21.0)
card(at("Três vírgula"), "g04_379bi")
card(at("Trinta e dois milhões"), "g05_325mi")
vid(at("Nos Estados Unidos"), "gta2c", 45.0)
card(at("seis em cada dez"), "g06_6em10")
card(at("oito horas e meia jogando"), "g07_8h30")
pal(at("Oito horas e meia."), "8 HORAS E MEIA.", 1.2)
img(at("Tem gente que não fica"), "jason-grade-policia-close", movimento="punch", zoom=1.3, foco=[0.45, 0.35])
vid(at("Aliás, tem gente"), "gta2c", 54.0)
enf(at("durante o trabalho"), 1.4, zoom=1.6, foco=[0.5, 0.45])
respiro(fim_par(2), [("gta1", 18.0, 3.0), ("gta1", 51.0, 3.5), ("gta1", 54.0, 3.5), ("gta2c", 126.0, 3.0), ("gta1", 30.0, 3.0)])

# ======================================================= 3. guerra das notas
top(at("Só que aí a internet"), "A guerra\ndas notas.")
vid(at("Só que aí a internet"), "gta1", 63.5)
card(at("Em menos de um dia"), "g08_user5")
card(at("Teve conta que só"), "g09_conta")
vid(at("Os fãs do GTA não"), "gta2c", 114.0)
vid(at("Foram lá e começaram"), "zelda", 30.0)
card(at("nove vírgula seis"), "g10_96a9")
vid(at("E no meio do tiroteio"), "gta2c", 117.5)
img(at("um jogo de luta de 1999"), "jason-tiroteio-faiscas", movimento="punch", zoom=1.3, foco=[0.5, 0.5])
enf(at("Tomou bala perdida"), 2.4, pb=True)
img(at("Ninguém sabe quem"), "lucia-mirando-arma-close", movimento="zoom_out")
vid(at("Os fãs do GTA juram"), "gta2c", 108.0)
vid(at("Os fãs do Zelda juram"), "zelda", 48.0)
pal(at("É briga de torcida"), "BRIGA DE TORCIDA.", 1.5)
vid(at("só que com nota"), "gta2c", 99.0)
respiro(fim_par(3), [("gta2c", 111.0, 3.0), ("gta2c", 114.5, 3.0), ("zelda", 30.5, 3.0), ("zelda", 33.0, 3.0), ("gta2c", 120.0, 3.0)], som="whoosh")

# ======================================================= 4. críticas justas
top(at("Mas olha, nem toda"), "As críticas\nque fazem\nsentido.")
vid(at("Mas olha, nem toda"), "gta2c", 27.0)
vid(at("O GTA 6 roda a trinta"), "gta1", 45.0)
vid(at("Saiu com bug"), "gta2c", 150.0)
vid(at("revoltada com o preço"), "gta2c", 33.0)
vid(at("E aqui tem um detalhe"), "zelda", 39.0)
card(at("rodava a vinte quadros"), "g11_fps")
vid(at("O remake roda a sessenta"), "zelda", 57.5)
img(at("Então, em 2026"), "zelda_link_mestre", movimento="punch", zoom=1.5, foco=[0.5, 0.4])
pal(at("tá mais liso que o GTA"), "MAIS LISO QUE O GTA.", 1.6)
enf(at("Pensa nisso"), 1.4, zoom=1.7, foco=[0.5, 0.45])
respiro(fim_par(4), [("zelda", 39.0, 3.0), ("zelda", 45.5, 3.0), ("gta2c", 138.0, 3.0), ("gta2c", 141.0, 3.0), ("gta2c", 147.0, 3.5)])

# ======================================================= 5. o problema do Zelda
top(at("Só que o Zelda tem"), "O problema\ndo Zelda.")
vid(at("Só que o Zelda tem"), "zelda", 14.0)
pal(at("Ele é um remake"), "É UM REMAKE.", 1.2)
vid(at("E nenhum remake"), "zelda", 21.0)
card(at("Final Fantasy 7"), "g12_remakes")
vid(at("Muita gente acha"), "zelda", 27.0)
img(at("a história, o mapa"), "zelda_campo", movimento="zoom_out")
img(at("vinte e oito anos.", 1), "zelda_ganon", movimento="punch", zoom=1.4, foco=[0.5, 0.4])
vid(at("Então, se o Ocarina"), "zelda", 51.5)
img(at("É a primeira vez"), "zelda_logo", movimento="zoom_out")
respiro(fim_par(5), [("zelda", 48.0, 3.0), ("zelda", 51.0, 3.0), ("zelda", 54.0, 3.0), ("zelda", 63.0, 3.0), ("zelda", 72.0, 3.5)], som=None)

# ======================================================= 6. quem decide
top(at("E quem decide isso"), "Quem\ndecide.", ate={"t_orig": at("Então, minha opinião")})
vid(at("E quem decide isso"), "gta2c", 87.0)
card(at("Noventa por cento"), "g13_voto")
vid(at("Ou seja: não adianta"), "gta2c", 129.0)
vid(at("Quem manda é"), "gta2c", 102.0)
card(at("E a crítica deu"), "g02_99_99")
card(at("E ainda tem quatro"), "g14_indicados")
vid(at("Se o júri se dividir"), "gta2c", 90.0)
pal(at("E aí, sim, a internet"), "A INTERNET ACABA.", 1.8)
respiro(fim_par(6), [("gta2c", 96.0, 3.0), ("gta2c", 99.0, 3.0), ("gta1", 33.0, 3.0), ("gta2c", 105.0, 3.0), ("gta1", 39.0, 3.0)])

# ======================================================= 7. opinião
pres(at("Então, minha opinião"), "MINHA APOSTA", 2.4)
vid(at("Se eu tivesse que", mais=0.5), "gta2c", 66.0)
card(at("Maior nota do ano"), "g15_indicacoes")
vid(at("e é o tipo de jogo"), "gta1", 12.0)
img(at("Dar o prêmio"), "jason-lucia-pier-armados-4k", movimento="punch", zoom=1.3, foco=[0.5, 0.4])
vid(at("Mas... se o Link"), "zelda", 15.5, movimento="punch", zoom=1.3)
img(at("Porque aí um menino"), "zelda_link_bau", movimento="punch", zoom=1.4, foco=[0.5, 0.4])
vid(at("vai ter derrotado"), "gta2c", 117.0)
pal(at("Sem dar um pio"), "SEM DAR UM PIO.", 2.2, fade=True, cor="#FF2D95", musica="sai", musica_som="impacto")
vid(at("Agora me fala"), "gta2c", 153.0)
cta(at("nos comentários"), "COMENTA AÍ", 3.5)
img(at("Dia 10 a gente"), "jason-lucia-abracados-praia-com-logo-4k", movimento="zoom_out")
vid(at("Até mais"), "zelda", 72.0)
respiro(fim_par(7) + 0.6, [("gta2c", 153.0, 3.0), ("zelda", 73.0, 3.0)], som=None)

M = {"config": {
    "estilo": "opiniao",
    "musica": [
        {"arquivo": "midia/musica/vice_calma.wav", "de": 0, "ate": at("Só que aí a internet")},
        {"arquivo": "midia/musica/vice_pulso.wav", "de": at("Só que aí a internet"), "ate": at("Só que o Zelda tem")},
        {"arquivo": "midia/musica/vice_calma.wav", "de": at("Só que o Zelda tem"), "ate": at("Então, minha opinião")},
        {"arquivo": "midia/musica/vice_pulso.wav", "de": at("Então, minha opinião"), "ate": "fim"},
    ]},
    "planos": planos}
# trechos de música: tempos em t_orig -> âncora
for tr in M["config"]["musica"]:
    for k in ("de", "ate"):
        if isinstance(tr.get(k), float):
            tr[k] = {"t_orig": tr[k]}
json.dump(M, open(SAIDA, "w"), ensure_ascii=False, indent=1)
print("planos:", len(planos))
