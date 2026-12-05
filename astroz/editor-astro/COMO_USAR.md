# ASTRO: como usar

O editor monta o vídeo no jeito de editar do Diggo, com movimento em tudo. Não tem card nem vinheta.
**Vídeos novos do ASTRO usam o estilo `opiniao`** (Diggo + YouTopia, sem rosto): o `--auto` já sai nele e grava `"estilo": "opiniao"` na `montagem_auto.json`. Montagens antigas sem `estilo` (como a v4 do vídeo da IA) continuam no Diggo puro. Veja a seção 6; `--estilo diggo` volta ao jeito antigo.

## 1. Gravar
- Grave só a voz, no celular ou no microfone, num quarto silencioso e a uns 15 cm da boca.
- Pode errar e repetir a frase: as pausas acima de 0,25 s são cortadas sozinhas (jump cut).
- O limiar do silêncio é medido na própria gravação (piso de ruído e nível da fala), então voz baixa de celular ou quarto com um pouco de ruído funcionam. O log mostra o limiar usado; `--limiar -40` força um valor fixo.
- Leia o roteiro direto. No fim de cada frase de piada, dê meio segundo de respiro: é ali que o meme entra.
- Formatos aceitos: wav, mp3, m4a ou mp4 do celular.

## 2. Pasta do vídeo
```
meu_video/
  voz.m4a
  montagem.json      (veja exemplo/montagem.json)
  midia/             prints, fotos e vídeos
  musica.mp3         (opcional, calma, sem vocal)
```
- Memes que podem ser chamados só pelo nome: `vava/memes/recortes` (imagens) e `vava/memes/norm` (sons).

## 3. Comandos
Rascunho automático. Espalha as mídias da pasta a cada 3–4 s e salva um `montagem_auto.json` para você editar:
```
python editar_astro.py meu_video/voz.m4a --auto meu_video/midia --musica meu_video/musica.mp3
```

Versão final, a partir da montagem:
```
python editar_astro.py meu_video/voz.m4a --montagem meu_video/montagem.json
```

Opções úteis:
- `--so-plano`: só mostra a lista de planos com a fala de cada um, sem renderizar.
- `--codec x264`: força a CPU (o padrão tenta NVENC).
- `--refazer`: refaz a limpeza da voz e o whisper.
- `--limiar auto` (padrão) ou um número em dB.
- `--workers N`: clipes em paralelo (padrão: núcleos − 2).
- `--stems`: salva a música (com sidechain) e a voz+sons separadas no cache, para conferir níveis.

Saída: o vídeo sai como `voz_ASTRO.mp4`, ao lado da voz. O cache fica em `_astro_voz/`. Lá também ficam `frases.txt` (cada frase com o tempo) e `palavras.json`, úteis para escrever a montagem, e `timeline.json` (ou `timeline_auto.json` no `--auto`) com cada plano.
- A âncora usa a palavra como o whisper escreveu: confira em `frases.txt` (nomes estrangeiros e números saem diferentes, ex.: "2" em vez de "dois").

## 4. montagem.json em 1 minuto
Cada plano começa numa palavra falada. O plano dura até o próximo começar.

**Onde o plano começa:**
- `"em": "dinheiro"`: no início da palavra. Sem `ocorrencia`, vale a próxima vez que ela é dita. `"ocorrencia": 2` pega a 2ª vez no vídeo todo.
- `"depois": "pobre"`: no fim da palavra.
- `"t": 12.3`: num tempo fixo, em segundos da voz limpa.
- `"mais": 0.2`: desloca o início.
- `"ate"` ou `"dur"`: fim explícito. Se sobrar um buraco depois dele, o editor reaproveita o último b-roll com outro enquadramento.

**Tipos de plano:**
- `imagem`:
  - `movimento`: `push` (padrão), `pan_baixo` (print comprido), `punch` (com `zoom` 1.5–2.5, `foco` [x,y] = ponto da imagem que vai para o centro, 0–1, e `pixel` opcional: `true` = blocos de ~10 px, ou um número = tamanho do bloco), `zoom_out` (encolhe em 0,5 s e depois segue com push de pelo menos 6%) ou `parado` (na verdade um push mínimo de 4%: print parado não existe no estilo).
  - Imagem alta (print de conversa) sem `pan_baixo` fica pequena na tela: para destacar uma mensagem, use `punch` com `"escala": "cheia"` e o `foco` na mensagem.
  - `fundo`: `blur` ou `preto`.
  - `escala`: `"cheia"` ou um número de 0 a 1.
- `video`:
  - `arquivo` e `inicio` (segundo do clipe onde começa).
  - `mudo` (padrão `true`), `escala` e `movimento` (`push`, `punch` ou `parado`). O movimento do vídeo é o mesmo da imagem (sub-pixel, sem tremido).
  - `"pausa": true`: pausa a voz e toca o áudio original (prova). Use com `"mudo": false` e `dur`.
  - `volume_db`: volume do áudio original **em relação à voz** (padrão 0 numa pausa, −14 por baixo da voz).
- `meme`:
  - `arquivo` (ex.: `"sad_pablo"`) e `som` opcional (ex.: `"bruh"`).
  - Com `em`, ele entra no **fim da frase**.
  - Com som, a voz SEMPRE pausa enquanto o meme toca (o editor procura o fim real da palavra, até 0,35 s depois do que o whisper marcou, para não comer a sílaba). Sem som, a voz continua por baixo; `"pausa": true` faz um meme mudo pausar a voz (útil no fim do vídeo).
  - Meme com som: no máximo ~1 por minuto (o editor avisa se passar).
  - Duração de 0,5 a 3 s.
  - `"entrada": "sobe"`: a reação **brota de baixo** (sobe em 0,2 s com um passinho do ponto, cresce de leve e desce rápido no fim), com contorno branco de adesivo. Melhor com recorte PNG transparente (anime, chill guy, nerd emoji...). `pos`: `dir` (padrão), `esq` ou `centro`; `escala`: altura em fração da tela (0,5–0,7); `"contorno": false` tira a borda.
    - Sem `fundo`: a reação fica **por cima do b-roll**, que continua rodando por baixo (e pode até cortar para o próximo plano no meio dela). A voz continua.
    - Com `som` (voz pausa): por baixo continua o plano anterior, do ponto onde parou.
    - Com `fundo` (`blur`/`preto`): fica sobre o fundo, como um meme normal.
    ```json
    {"em": "provas", "tipo": "meme", "arquivo": "midia/novas/anime/anime_triste_4.png", "dur": 0.9, "entrada": "sobe", "pos": "dir", "escala": 0.5}
    ```
  - O som do meme é nivelado pela voz (`volume_db`, padrão −2 dB em relação à voz), então sons curtos ou sem normalizar não estouram.
- `palavra`:
  - `texto` (vira caixa alta), `dur`, `fade` e `fundo` (`blur` ou `preto`).
  - Use pouco: 2–4 por minuto, nunca duas a menos de 6 s uma da outra (o editor avisa). Guarde 1–2 por vídeo como "dramáticas": `"dur": 3.5`–`6`, `"fade": true`, `"fundo": "preto"`.
  - `"cor": "#FF2D95"` (magenta) só numa palavra do vídeo inteiro.
- `preto`: tela preta, para um respiro curto (`"dur": 0.3`). Depois do `dur` volta o último b-roll, nunca mais preto.

**O que o editor faz sozinho:**
- No gancho (primeiros 40 s, ou `config.gancho`) planos longos são quebrados a cada ~2 s, com outro enquadramento da mesma mídia: fechado na área com conteúdo (título, texto) ou aberto, alternando.
- No miolo um print fica inteiro com UM push contínuo (até 8 s; só passa de 12 s é que ele quebra). Vídeo longo é quebrado pulando para um trecho novo do clipe, sem trocar a escala.
- Depois de um meme ou palavra por cima, o b-roll volta continuando o mesmo movimento de onde estaria (não recomeça nem pula de enquadramento).
- Sobras de menos de 0,7 s de b-roll entre um meme/palavra e o próximo plano não viram "pisca": o meme ou a palavra seguram até o corte.
- Música de um arquivo só (`--musica` ou `"musica": "arquivo.mp3"`): entra ~14 dB abaixo da voz, com sidechain, e é emendada com crossfade (o silêncio do começo e do fim do arquivo é cortado), então a cama nunca some. Para música só em alguns trechos e saindo nos impactos, veja a seção 5.
- A voz volta de cada pausa com fade de 5 ms (sem clique).
- O master sai em −14 LUFS.

## 5. Música em trechos e impactos
A música toca por baixo enquanto você só está falando. Nos momentos de impacto ela não corta seco: some em ~0,3 s (chega a zero exatamente no corte), pode ter um whoosh/riser com o pico em cima do corte, e volta em ~0,8 s depois. O código fica em `lib/trilha.py`.

**Trechos de música** (`config.musica` como lista; os tempos são da voz limpa, como os planos):
```json
"config": {
  "musica": [
    {"arquivo": "midia/musica/digital-clouds_175.mp3", "de": 0, "ate": 95.0},
    {"arquivo": "midia/musica/sleepy-cat_135.mp3", "de": 95.0},
    {"arquivo": "midia/musica/unforgiven_890.mp3", "de": {"em": "Riemann"}, "ate": {"depois": "Detroit", "ocorrencia": 2}, "inicio": 40},
    {"arquivo": "midia/musica/deep-meditation_109.mp3", "de": 420.0, "ate": "fim", "inicio": 22, "db": -1}
  ]
}
```
- `de`: número (s da voz limpa) ou âncora igual à dos planos (`{"em": ...}`, `{"depois": ...}`, `ocorrencia`, `mais`, `t_orig`). Sem `de`, começa no `ate` do trecho anterior (colado, com crossfade); o primeiro começa em 0.
- `ate`: número, âncora ou `"fim"`. Sem `ate`, vai até o `de` do próximo trecho (ou até o fim do vídeo).
- Trechos colados (o `ate` de um = o `de` do próximo) fazem **crossfade de 2 s** (`config.musica_xf`). Se for a mesma faixa, ela só continua.
- Entre trechos com brecha não há música: o trecho sai em 1,5 s (`musica_fade_out`) e o próximo entra em 1,2 s (`musica_fade_in`). No fim do vídeo sai em 2 s.
- `inicio`: segundo da faixa onde começar (pula intro baixa); o loop volta para esse ponto. Sem `inicio`, a faixa usada de novo continua de onde parou.
- `db`: ajuste fino do trecho (ex.: `-2` para uma faixa que soa mais cheia).
- `arquivo` procura na pasta da montagem, em `midia/musica/` e no `BancoYouTube/musicas/`.
- Nível: cada faixa é normalizada por loudness; com trechos o padrão é 13,5 dB abaixo da voz antes do sidechain (`musica_db_abaixo`) e um sidechain suave (`musica_sidechain`: `{"threshold": 0.1, "ratio": 2, "attack": 30, "release": 400}`). Medido: a música fica ~17 dB abaixo da voz enquanto você fala e ~13 dB abaixo nas brechas. O modo de um arquivo só continua com 14 dB e o sidechain forte antigo.

**Impactos** (onde a música sai). Três jeitos, use o que for mais cômodo:
1. No plano: `"musica": "sai"` (ou `"baixa"`, que só abaixa 12 dB, ou outro valor com `musica_nivel_db`). O impacto cobre o plano (meme, palavra, vídeo-prova...) e a música volta depois dele. Opcionais: `"musica_som": "whoosh"` e `"musica_dur": 1.5` (limita a duração; útil num print/vídeo longo).
   ```json
   {"em": "seis", "tipo": "palavra", "texto": "6 ANOS", "dur": 3.5, "fade": true, "fundo": "preto", "musica": "sai", "musica_som": "impacto"}
   ```
2. Marcador na lista de planos (não vira imagem, só mexe na música): `{"tipo": "impacto", "em": "volta", "dur": 1.2, "som": "riser"}`.
3. Lista na config: `"impactos": [{"t": 61.2, "dur": 1.5, "som": "whoosh"}, {"em": "grandeza", "dur": 1.0}]`.

Campos de um impacto: `dur` (s de vídeo, padrão 1,5), `som`, `som_db` (padrão −9 dB em relação à voz), `nivel_db` (`null` = some; número = só abaixa), `fade_out` (0,3), `fade_in` (0,8). Padrões globais em `config`: `impacto_dur`, `impacto_fade_out`, `impacto_fade_in`, `impacto_nivel_db`, `impacto_som` (som de todos os impactos sem `som`), `impacto_som_db`.

Sons de transição (pasta `sons_transicao/`, Mixkit): `whoosh` (sobe e estoura no corte), `swoosh` (passada rápida), `riser` (~1,5 s subindo), `impacto` (whoosh + boom grave, para o momento mais forte), `tech` (varredura digital curta, combina com IA), `grave` (batida seca). Também aceita caminho de arquivo. O pico do som é alinhado com o início do impacto.

Dicas:
- Música só onde você está falando normal. Tire nos impactos: palavra dramática, meme com som, vídeo-prova com áudio (`"pausa": true, "mudo": false`), revelação.
- Uma faixa por bloco do roteiro (3–4 calmas revezando) e a tensa só no bloco pesado; troque de faixa num impacto, que a troca some no corte.
- `timeline.json` mostra `musica` e `impactos` já em tempo de vídeo. `--stems` salva `stem_musica.wav` (já com sidechain) e `stem_frente.wav` no cache para conferir.

## 6. Estilo opinião (Diggo + YouTopia)
Junta a estrutura e o ritmo do YouTopia21 (lista numerada, corte a cada ~2,5 s, prova com zoom no detalhe, P&B curto) com a pele do Diggo (fundo preto, push em tudo, palavra-chave grande, meme pequeno depois da frase, cama musical que sai nos impactos). Você não aparece: no lugar do rosto entra a **presença ASTRO**, o avatar com um anel azul que pulsa junto com a sua voz. A especificação completa está em `MODO_OPINIAO.md`.

**Como ligar**: `"config": {"estilo": "opiniao"}` na montagem, ou `--estilo opiniao` no comando (tem prioridade). Sem isso tudo continua igual ao estilo Diggo: as montagens antigas renderizam igual e reaproveitam o cache.
```
python editar_astro.py meu_video/voz.m4a --montagem meu_video/montagem.json --estilo opiniao
python editar_astro.py meu_video/voz.m4a --auto meu_video/midia --estilo opiniao --so-plano
```
- `--avatar arquivo.png`: troca o avatar (padrão `perfil/ASTRO_perfil_b_led.png`; dele só o "A" é usado, porque o anel é desenhado pelo editor). Também vale `"avatar"` na config, e `"avatar_raio"` (fração do lado usada no recorte, padrão 0,5 para outras imagens).
- O log mostra os planos por minuto contra a meta (20–26) e as **trocas de mídia por minuto** (quantas vezes a imagem muda de verdade; reenquadrar a mesma mídia não conta). O `--so-plano` mostra entre colchetes o que vai em cada plano: `#3` (número do tópico no canto), `pip`, `P&B`, `x1.7`, `CTA`, `reação`.
- `--ate S`: teste curto com só os primeiros S segundos da voz limpa. A voz e as palavras são cortadas dentro do próprio cache (`<cache>/ate_S/`) e os clipes ficam no cache comum, então o teste reaproveita o render do vídeo inteiro e vice-versa.

**O que muda sozinho no estilo opinião** (tudo pode ser sobrescrito na `config`, ver `lib/estilos.py`):
- Ritmo: gancho (30 s) com planos de ~1,7 s (máx. 2,4); no miolo ~2,6 s (máx. 3,6; print até 5,5 s antes de quebrar). Os cortes caem no começo de um conector ("então", "só que", "mas", "porque"...) quando há um a até 0,8 s.
- Push mais suave (3–6% por plano) e enquadramentos alternativos mais contidos.
- PIP de presença (`"presenca"` na config): `"provas"` (padrão: prints em janela e o 1º segundo dos planos de detalhe), `"sempre"` (todo b-roll, menos gráficos de `midia/graf`), `"manual"` (só onde o plano tem `"pip": true`) ou `"nunca"`. Num plano: `"pip": false` desliga, `"pip": true`/`"esq"` força (e troca de canto). Com o PIP à direita, a reação "sobe" brota do lado esquerdo.
  - O PIP é "o narrador apontando a prova", não marca d'água: no máximo 1 a cada 3 prints (`"pip_cada": 3`), nunca em 2 planos seguidos nem em plano de menos de 1,4 s, e entra antes quando a fala aponta ("olha", "aqui", "esse", "tá vendo"...).
  - Some no zoom de detalhe, no punch-in de 1,4x ou mais e na ênfase (no YouTopia o PIP some no zoom de tela).
  - O canto é escolhido no 1º quadro do plano: o de baixo com menos texto; se os dois têm texto, o PIP não entra (`"pip_auto_lado": false` desliga).
  - O anel pulsa com a sua voz (escala de 1,00 a 1,06 e brilho do anel pelo nível da voz).
- Música 16,5 dB abaixo da voz e cada cartão de tópico vira um impacto (a música some no cartão e volta).
- Pedaço de b-roll com menos de 0,27 s vira parte do plano anterior (não pisca antes de um cartão).
- Gráficos de `midia/graf` começam no 1º quadro com conteúdo (sem o flash preto do fade de entrada; medido uma vez e guardado em `<cache>/_entrada_graf.json`; `"inicio"` no plano manda). Gráfico parado por mais de 5 s (`"graf_max"`) é quebrado em pedaços de ~3,5 s com um reenquadramento leve (1,06x) em palavra; `"dividir_graf": false` no plano desliga.
- Avisos mais rígidos: palavra-chave ≤1,5/min (≥12 s entre duas), meme com som ≤0,5/min, no máximo 2 P&B, presenças em tela cheia com ≥60 s entre elas, **mais de 2 cartões pretos seguidos** (gráfico, palavra, cartão de tópico: ponha uma prova no meio), **palavra-chave que repete o título do tópico** do canto e **SFX demais** (~1/min: o cartão de tópico já tira a música; deixe no máximo 1 impacto com som por bloco).

**Tipos e campos novos** (funcionam em qualquer estilo; montagens antigas não os usam):

Tópico numerado (marcador, não ocupa a base). Cartão de 1,4 s no preto com o número grande e o título; depois o número voa para o canto superior direito e fica lá até o próximo tópico. O título fica embaixo dele por ~5 s, com fade (com 12 s ele caía em cima do texto dos prints).
```json
{"tipo": "topico", "em": "programador", "titulo": "O tio do churrasco."}
{"tipo": "topico", "em": "Agora", "ocorrencia": 3, "numero": "6", "titulo": "Os problemas\ndo milênio."}
```
- `numero` (padrão: contador 1, 2, 3...), `titulo` (quebrado sozinho em linhas de ~12 letras; `\n` força), `cartao: false` (só o canto, com fade), `titulo_dur` (padrão 5), `ate` (âncora onde o número some; padrão: o próximo tópico), `musica` (`"sai"` padrão, `"baixa"` ou `null`) e `musica_som`.
- Nos gráficos de tela cheia (`midia/graf/`, ou `"grafico": true`) o número e o título somem, porque o gráfico já tem título e conteúdo no canto de cima (no YouTopia o número também some na tela cheia de b-roll). `"canto": false` num plano esconde o número ali; `"canto": true` força ele a aparecer. Para desligar a regra: `"topico_esconde_grafico": false` na config.
- O número também some no zoom de detalhe, no punch-in de 1,4x ou mais e na ênfase (ele cortava o texto ampliado). Para não piscar, um trecho visível de menos de 2,5 s entre dois sumiços some junto (`"topico_min_visivel"`).
- O canto é medido no 1º quadro de cada plano: fundo escuro e limpo = número branco com sombra (como no YouTopia); **fundo claro ou com texto** (print, paper) = número e título sobre uma **placa escura arredondada** (sem a mancha cinza); **vídeo com texto/HUD forte no canto** (o "JERICHO" do Detroit) = o número não é desenhado nesse plano. `"topico_placa": false` volta ao visual antigo.

Prova com zoom no detalhe. O print entra inteiro por 1 s e depois um corte seco leva a um zoom de 2 a 3x na região, que segura até ~4,5 s (depois volta a um enquadramento aberto do mesmo print).
```json
{"tipo": "imagem", "em": "decisão", "arquivo": "midia/decisao.png", "movimento": "detalhe", "regiao": [0.28, 0.66, 0.34, 0.14]}
```
- `regiao`: [x, y, largura, altura] em frações da imagem (0–1). Sem `regiao`, o editor procura sozinho a área com mais texto. `abre` muda o tempo aberto (padrão 1,0 s). `zmin`/`zmax` no plano mudam a faixa de zoom só dele (padrão 2–3x; num documento com linhas longas, 1,6–1,9x corta menos).

Ênfase (marcador que altera o b-roll embaixo, com corte seco nas bordas). P&B de 2–4 s em ironia ou erro (no máximo 2 por vídeo), e/ou punch-in seco.
```json
{"tipo": "enfase", "em": "inventou", "dur": 2.0, "pb": true}
{"tipo": "enfase", "em": "erro", "dur": 1.6, "pb": true, "zoom": 1.7, "foco": [0.5, 0.45]}
```
- `zoom` multiplica o zoom do plano (`true` = 1,7), centrado em `foco` (ponto da TELA, 0–1). O número do tópico e o PIP continuam por cima, coloridos.

Presença ASTRO em tela cheia (plano de base no preto, com halo azul). Para os momentos pessoais: "Fala, rapaziada", "pra mim", "sinceramente", a pergunta final. Depois do `dur` volta o último b-roll.
```json
{"tipo": "presenca", "em": "Fala", "dur": 2.4}
{"tipo": "presenca", "em": "Pra", "ocorrencia": 2, "dur": 2.6, "texto": "SER O HANK"}
```
- `dur` padrão 2,4 s; `texto` embaixo do avatar (use: sem ele a presença parece um logo parado; ex.: "ASTRO" no "Fala, rapaziada", "OLHA A IRONIA", a frase da sua opinião). Use 3–6 por vídeo, com ≥60 s entre elas.

CTA (pílula por cima do b-roll; a voz não pausa e o PIP some enquanto ela está na tela).
```json
{"tipo": "cta", "em": "inscreve", "dur": 3.0}
{"tipo": "cta", "em": "Escreve", "texto": "COMENTA AÍ", "dur": 3.5}
```

**`--auto` no estilo opinião** (o rascunho sai em `montagem_auto.json`, com `"_auto": true` no que ele inventou):
- Ritmo novo, `detalhe` em ~35% dos prints do miolo e punch-in em ~15%.
- Tópicos só quando você ANUNCIA pelo menos 2 ("o primeiro motivo é...", "segundo ponto", "número 3"); o título vem do fim da frase. Se não achar, ele não inventa e avisa no log: marque os tópicos à mão.
- Presença em tela cheia nas frases que começam com "fala, rapaziada", "pra mim", "eu acho", "sinceramente", "olha só" (≥60 s entre elas, até 6).
- P&B no fim das frases com "erro", "errou", "inventou", "mentira", "fake", "multa", "ironia", "na cara dura" (até 2, ≥90 s entre elas).
- CTA "INSCREVA-SE" quando você fala "inscreve" (ou no fim da 1ª frase depois do gancho) e "COMENTA AÍ" na última vez que você fala "comenta"/"escreve aí".
- Memes mudos só em fim de frase, ≥60 s entre dois.

**Exemplo atual**: `video_ia/gerar_montagem_opiniao.py` (a versão revisada, com as correções da avaliação do teste) gera `montagem_opiniao_ia.json`; com `--ate 267.95` também gera o teste curto `montagem_opiniao_teste.json`:
```
cd video_ia
python gerar_montagem_opiniao.py --ate 267.95
python ../editar_astro.py _astro_teste/voz_limpa.wav --trabalho _astro_teste --montagem montagem_opiniao_teste.json --saida ASTRO_IA_opiniao_teste.mp4
```
Selos de data maiores nos gráficos: `graficos_tarja.json` (variantes `_o` com `"tarja_tam": 60`; `python render_graf.py graficos_tarja.json`). Os gráficos antigos não mudam.

**Exemplo antigo**: `video_ia/gerar_montagem_v5.py` pega a v4 aprovada (`montagem.json`) e gera `montagem_opiniao.json` com 8 tópicos, 2 ênfases, 4 presenças, 1 CTA e 2 prints com detalhe:
```
cd video_ia
python gerar_montagem_v5.py
python ../editar_astro.py voz_editada.wav --montagem montagem_opiniao.json --saida ASTRO_IA_v5_opiniao.mp4
```
