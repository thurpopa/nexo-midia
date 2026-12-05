# Editor ASTRO

Este é o editor que montou o primeiro vídeo do canal astroz, "A IA pode se rebelar contra nós?" (v4, 10:31). Ele parte de uma narração e de uma lista de planos ancorados nas palavras faladas e entrega o MP4 pronto. O resultado tem b-roll com movimento em tudo, palavra-chave grande na tela, música que sai nos impactos e master em −14 LUFS.

Esta pasta é uma cópia da original, que está na máquina do Arthur, na pasta `scratch-2026-11-12-6f49a9/astro`. Ela não traz chave de API, senha nem mídia de terceiros. Só vêm junto os sons de transição do Mixkit, que têm uso livre.

## O que tem aqui

| Arquivo | O que é |
|---|---|
| `editar_astro.py` | O editor (linha de comando). |
| `lib/` | Limpeza da voz e jump cuts (`voz.py`), whisper (`transcrever.py`), linha do tempo (`montagem.py`), render quadro a quadro (`render.py`), música e impactos (`trilha.py`), mix (`audio.py`) e estilos (`estilos.py`). |
| `COMO_USAR.md` | Manual completo: todos os tipos de plano e campos da `montagem.json`. |
| `MODO_OPINIAO.md` | Especificação do estilo "opinião" (Diggo + YouTopia), usado depois do 1º vídeo. |
| `sons_transicao/` | whoosh, swoosh, riser, impacto, tech e grave (Mixkit). |
| `perfil/ASTRO_perfil_b_led.png` | Avatar da "presença ASTRO" (só o estilo opinião usa). |
| `exemplos/primeiro-video-ia/` | `montagem.json` e `gerar_montagem_v4.py` do 1º vídeo: estilo Diggo puro, com 5 faixas Mixkit em trechos. |
| `exemplos/o-que-e-a-vida/` | Montagem do vídeo "O que é a vida", no mesmo estilo e com respiros de música. |

## Requisitos

- Python 3.12 com `numpy` e `pillow`.
- ffmpeg no PATH. Ele usa NVENC se houver GPU NVIDIA; senão, passe `--codec x264`.
- `openai-whisper` num Python qualquer. O editor procura em `~/.venvs/*/`, ou você indica com `--python-whisper CAMINHO`.
- No Windows, a fonte das palavras-chave é a Segoe UI Black (`C:/Windows/Fonts/seguibl.ttf`), com Arial Bold e Impact de reserva.

## Uso rápido

```
# 1) rascunho automático só para ver a transcrição e os tempos (gera _astro_voz/frases.txt)
python editar_astro.py meu_video/voz.mp3 --montagem meu_video/montagem.json --so-plano

# 2) vídeo final (estilo do 1º vídeo = diggo)
python editar_astro.py meu_video/voz.mp3 --montagem meu_video/montagem.json --estilo diggo --saida final.mp4
```

Cada plano começa numa palavra (`"em": "palavra"`) ou num tempo da voz limpa (`"t": 12.3`). Os tipos são `imagem` (push/punch/zoom_out), `video`, `palavra` (texto grande no preto, 2–4 por minuto), `meme`, `preto`, `impacto` e, no estilo opinião, `topico`, `enfase`, `presenca` e `cta`. Os detalhes estão em `COMO_USAR.md`.

## Regras de estilo do 1º vídeo (Diggo)

- Corte a cada 2–4 s, sem imagem parada. Todo plano tem push contínuo, punch-in em detalhe ou zoom-out.
- Nos primeiros ~40 s (o gancho), os planos longos são quebrados a cada ~2 s com outro enquadramento.
- Palavra-chave em caixa alta no fundo preto, sem repetir o que a voz já diz, com no máximo ~2 por minuto e pelo menos 6 s entre duas. Guarde 1–2 "dramáticas" (fade, 3–6 s) e use o magenta `#FF2D95` em uma só.
- Música Mixkit em trechos (uma faixa por bloco do roteiro), 16,5 dB abaixo da voz, com sidechain. Ela sai nos impactos (palavra dramática, prova com áudio) com whoosh, riser ou impacto no corte.
- Jump cut automático nas pausas de mais de 0,25 s da voz. O master sai em −14 LUFS.

## Mudança feita para "O que é a vida" (dez/2026)

`lib/trilha.py` ganhou `"musica": "sobe"` num plano. A música **cresce** durante ele (`musica_nivel_db`, padrão +10 dB, com rampa de 1 s), em vez de só sair ou baixar. Isso serve para os **respiros**: trechos sem narração em que a voz pausa (inserções com `"pausa": true`) e entram imagens de missão ou natureza com a música em primeiro plano. As montagens antigas renderizam exatamente igual.

```json
{"t": 25.62, "tipo": "video", "arquivo": "midia/saturnv-decolagem.mp4", "inicio": 1.0,
 "mudo": true, "pausa": true, "dur": 6.4, "musica": "sobe", "musica_nivel_db": 9}
```
