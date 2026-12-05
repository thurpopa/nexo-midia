"""Estilos de edição do ASTRO.

"diggo"   (padrão): o PADRAO de lib/montagem.py, intocado. Montagens antigas renderizam igual.
"opiniao": estrutura e ritmo do YouTopia21 (tópicos numerados, corte a cada ~2,5 s, prova com
           zoom no detalhe, P&B curto) com a pele do Diggo (preto, push constante, palavra-chave,
           meme pequeno depois da frase, cama musical que sai nos impactos) e a presença ASTRO
           (avatar com anel azul que pulsa com a voz) no lugar do rosto. Ver MODO_OPINIAO.md.

Liga com "config": {"estilo": "opiniao"} na montagem ou --estilo opiniao.
Qualquer chave do preset pode ser sobrescrita na config.
"""
import re
import unicodedata

from .util import AZUL

OPINIAO = {
    "estilo": "opiniao",
    # ritmo (YouTopia: mediana 2,5 s; gancho 1,5-2 s)
    "gancho": 30.0, "alvo_gancho": 1.7, "max_gancho": 2.4,
    "alvo_plano": 2.6, "max_plano": 3.6, "max_imagem_miolo": 5.5,
    "meta_planos_min": [20, 26],
    # push constante mais suave que o Diggo (planos têm metade da duração)
    "push_taxa": 0.015, "push_min": 0.03, "push_max": 0.06,
    "variante_cheia": [1.15, 1.25], "variante_janela": [1.25, 1.35], "variante_push": 1.04,
    "conector_raio": 0.8,
    "min_quadros": 8,          # pedaço de b-roll com menos que isso (0,27 s) cola no plano anterior
    # tópicos numerados
    # título no canto por 5 s (com 12 s ele caía em cima do texto dos prints; o número fica)
    "topico_cartao": 1.4, "topico_titulo_dur": 5.0, "topico_musica": "sai",
    "topico_esconde_grafico": True,   # número/título somem nos gráficos de tela cheia (midia/graf)
    "topico_esconde_zoom": 1.4,       # ...e no zoom de detalhe, no punch >= 1,4x e na ênfase
    "topico_min_visivel": 2.5,        # trecho visível mais curto que isso some junto (não pisca)
    "topico_placa": True,             # fundo claro/com texto no canto: placa escura atrás do número
    # gráficos HyperFrames (midia/graf): começa no 1º quadro com conteúdo (sem flash preto) e
    # gráfico parado > graf_max s é quebrado com um reenquadramento leve (1,06x; mais que isso cortava o selo de data)
    "graf_pula_preto": True, "graf_max": 5.0, "graf_reenquadra": 1.06,
    "max_cartoes_seguidos": 2,        # aviso: mais que isso de fundo preto em sequência vira "slide"
    "sfx_max_min": 1.0,               # aviso: impactos COM som por minuto
    # presença ASTRO
    "presenca": "provas", "pip_diam": 0.16, "presenca_intervalo": 60.0, "presenca_dur": 2.4,
    # PIP: no máximo 1 a cada `pip_cada` prints, nunca em 2 planos seguidos; entra antes quando a
    # fala aponta para a prova ("olha", "aqui", "esse"...); canto pelo lado com menos texto
    "pip_cada": 3, "pip_auto_lado": True,
    # prova com zoom no detalhe
    "detalhe_abre": 1.0, "detalhe_zmin": 2.0, "detalhe_zmax": 3.0, "detalhe_seg": 4.5,
    # ênfase
    "enfase_zoom": 1.7, "max_pb": 2,
    # densidade (avisos)
    "palavra_max_min": 1.5, "palavra_intervalo": 12.0,
    "meme_intervalo_auto": 60.0, "meme_som_max_min": 0.5, "reacao_escala": 0.45,
    "cta_auto": True, "cta_dur": 3.2,
    "musica_db_abaixo": 16.5,
    "acento": AZUL,
}

PRESETS = {"diggo": {}, "opiniao": OPINIAO}


def aplicar(cfg, estilo):
    """cfg (PADRAO) + preset do estilo. A config da montagem é aplicada DEPOIS, por quem chama."""
    estilo = (estilo or "diggo").lower()
    if estilo not in PRESETS:
        raise SystemExit(f"estilo desconhecido: {estilo} (use {', '.join(PRESETS)})")
    cfg.update(PRESETS[estilo])
    return cfg


# ----------------------------------------------------------------------------- texto
def _n(s):
    """minúsculas, sem acento, só letras/números/espaço."""
    s = unicodedata.normalize("NFD", str(s).lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", s)).strip()


# conectores de 2 palavras: a 1ª palavra precisa ser seguida da 2ª
CONECTOR2 = {"so": "que", "por": "exemplo", "e": "ai", "ou": "seja"}
CONECTOR1 = {"entao", "mas", "porque", "agora", "enquanto", "tipo", "olha"}

ORDINAIS = {"primeir": 1, "segund": 2, "terceir": 3, "quart": 4, "quint": 5, "sext": 6,
            "setim": 7, "oitav": 8}
RE_TOPICO = re.compile(r"\b(primeir|segund|terceir|quart|quint|sext|setim|oitav)[oa]s?\b((?: \w+){0,2}?) "
                       r"(motivo|sinal|ponto|erro|coisa|passo|parte|estrategia|problema|lugar)s?\b(.*)")
RE_NUMERO = re.compile(r"\bnumero (\d+)\b(.*)")
RE_1A_PESSOA = re.compile(r"^(fala (rapaziada|galera|pessoal)|pra mim|eu acho|na minha opiniao|sinceramente|"
                          r"e sinceramente|olha so)\b")
RE_ERRO = re.compile(r"\b(errou|erro|inventou|mentira|fake|multa|nunca existiram|ironia|na cara dura)\b")
RE_INSCREV = re.compile(r"\binscrev")
RE_COMENTA = re.compile(r"\b(coment|escreve ai)")
RE_APONTA = re.compile(r"\b(olha|aqui|esse|essa|esses|essas|ta vendo|repara|veja)\b")   # fala que aponta a prova

_SOBRA = {"e", "que", "eh", "foi", "sao", "seria", "vai", "ser", "de", "da", "do"}


def eh_conector(fala, i):
    """A palavra i da fala abre um conector ("então", "só que", "mas", "por exemplo"...)?"""
    w = _n(fala.p[i]["w"])
    if w in CONECTOR1:
        return True
    if w in CONECTOR2 and i + 1 < len(fala.p):
        return _n(fala.p[i + 1]["w"]) == CONECTOR2[w]
    return False


def _titulo(resto, orig_resto):
    pal = [w for w in orig_resto.split() if _n(w)]
    while pal and _n(pal[0]) in _SOBRA:
        pal.pop(0)
    pal = pal[:6]
    if len(pal) < 2:
        return None
    t = " ".join(pal).strip(" ,;:.!?")
    return t[:1].upper() + t[1:] + "."


def detectar_topicos(fala):
    """Anúncios falados ("o primeiro motivo é...", "número 3...") -> [{t, numero, titulo}].
    Menos de 2 anúncios => [] (número errado é pior que nenhum)."""
    out = []
    frs = fala.frases()
    for k, (a, b, txt) in enumerate(frs):
        n = _n(txt)
        m = RE_TOPICO.search(n)
        num = None
        if m:
            num, resto = ORDINAIS[m.group(1)], m.group(4)
        else:
            m = RE_NUMERO.search(n)
            if m:
                num, resto = int(m.group(1)), m.group(2)
        if num is None:
            continue
        # título: o fim da frase do anúncio, nas palavras originais (com acento)
        orig = txt.split()
        tit =_titulo(resto, " ".join(orig[max(0, len(orig) - len(resto.split())):]))
        if not tit and k + 1 < len(frs):   # "O segundo motivo: ..." -> título na frase seguinte
            tit = _titulo(_n(frs[k + 1][2]), frs[k + 1][2])
        tit = tit or f"Ponto {num}."
        if out and out[-1]["numero"] == str(num):
            continue
        out.append({"t": round(a, 2), "numero": str(num), "titulo": tit})
    return out if len(out) >= 2 else []


def detectar_presencas(fala, intervalo=60.0, maximo=6):
    out, ult = [], -1e9
    for a, b, txt in fala.frases():
        if RE_1A_PESSOA.search(_n(txt)) and a - ult >= intervalo:
            out.append({"t": round(a, 2), "frase": txt})
            ult = a
            if len(out) >= maximo:
                break
    return out


def detectar_enfases(fala, maximo=2, intervalo=90.0, dur=2.5):
    out, ult = [], -1e9
    for a, b, txt in fala.frases():
        if RE_ERRO.search(_n(txt)) and a - ult >= intervalo:
            t0 = max(a, b - dur)
            out.append({"t": round(t0, 2), "dur": round(min(dur, max(0.8, b - t0 + 0.4)), 2), "frase": txt})
            ult = a
            if len(out) >= maximo:
                break
    return out


def detectar_ctas(fala, cta_auto=True, depois_de=25.0):
    frs = fala.frases()
    out = []
    ins = next(((a, b, t) for a, b, t in frs if RE_INSCREV.search(_n(t))), None)
    if ins:
        out.append({"t": round(ins[0], 2), "texto": "INSCREVA-SE", "frase": ins[2]})
    elif cta_auto:
        fr = next(((a, b, t) for a, b, t in frs if a >= depois_de and re.search(r"[.!?…]$", t.strip())), None)
        if fr:
            out.append({"t": round(fr[1], 2), "texto": "INSCREVA-SE", "frase": fr[2]})
    com = [(a, b, t) for a, b, t in frs if RE_COMENTA.search(_n(t))]
    if com:
        a, b, t = com[-1]
        if not out or a - out[0]["t"] > 20:
            out.append({"t": round(a, 2), "texto": "COMENTA AÍ", "frase": t})
    return out
