# ASTRO: modo "opiniao" (YouTopia + Diggo, sem rosto)

Especificação do estilo `opiniao` do editor ASTRO. Ela junta a **estrutura e o ritmo** do YouTopia21 (lista numerada, corte a cada ~2,5 s, prova em tela com zoom, ênfase curta em P&B) com a **pele** do Diggo (fundo preto, movimento constante, palavra-chave grande, prova real, meme pequeno depois da frase, cama musical que sai nos impactos). O dono não aparece. Onde o YouTopia mostra o rosto, entra a **presença ASTRO**: o avatar com o anel azul pulsando junto com a voz.

Fontes: `youtopia/guia-estilo-youtopia.md` (39 janelas medidas), `e-se/guia-estilo-diggo.md` e os quadros das janelas 01, 31 e 35. Os números marcados **[decidido]** são escolhas de direção, calibradas a partir das medidas e conferidas num render de teste.

**Retrocompatibilidade**: o estilo padrão continua `diggo`. Sem `"estilo": "opiniao"` (na `config` da montagem ou em `--estilo`), nenhum parâmetro, tipo ou chave de cache muda. As montagens antigas, o `--auto` antigo e o vídeo da IA v4 renderizam igual, byte a byte nos clipes já em cache.

---

## 0. Revisão depois do 1º teste (o que mudou em relação ao texto abaixo)
Os valores abaixo continuam valendo, menos estes (preset em `lib/estilos.py`, documentados em `COMO_USAR.md` §6):
- Título do tópico no canto: **5 s** (não 12). O número some também no zoom de detalhe, no punch ≥1,4x e na ênfase, e um trecho visível de menos de 2,5 s entre dois sumiços some junto (não pisca).
- Canto medido no 1º quadro de cada plano: fundo claro ou com texto = número/título sobre **placa escura arredondada**; vídeo com HUD/texto forte no canto = sem número naquele plano.
- PIP: no máximo 1 a cada 3 prints, nunca em planos seguidos nem em plano < 1,4 s, antes quando a fala aponta ("olha", "aqui", "esse"); canto de baixo com menos texto (ou sem PIP); pulso de 1,00 a 1,06.
- Gráficos de `midia/graf`: entram no 1º quadro com conteúdo (sem flash preto) e, parados por mais de 5 s, quebram em pedaços de ~3,5 s com reenquadramento de 1,06x.
- Avisos novos: mais de 2 cartões pretos seguidos, palavra-chave igual ao título do tópico ativo, mais de ~1 impacto com som por minuto. O log mostra também as trocas de mídia por minuto.
- Presença em tela cheia sempre com `texto` (sem ele parecia um logo parado).

---

## 1. Ideia em 6 linhas
1. O vídeo é uma **lista de tópicos numerados**. Cada tópico abre com um cartão rápido no preto (número grande e frase-título). Depois o número "pousa" no canto superior direito e **fica lá até o próximo tópico**, e a frase-título continua embaixo dele por ~12 s.
2. O **corte é a cada ~2,5 s** (gancho a ~1,7 s), sempre em começo de palavra, de preferência num conector ("então", "só que", "mas"). Todo plano mantém um push leve, de 3 a 6%: o ritmo vem do corte e o movimento constante vem do Diggo.
3. A **prova é real** (print, paper, gráfico) e aparece primeiro inteira. Depois um corte seco leva a um **zoom de 2 a 3x no detalhe**, como a tela do Studio do YouTopia.
4. A **presença ASTRO** é o avatar redondo com anel azul `#2EA8FF` que pulsa com a voz. Ele fica num PIP pequeno sobre os prints e ocupa a tela cheia no preto nos momentos pessoais ("pra mim", "fala, rapaziada"), na CTA e no fecho.
5. Ênfase: punch-in seco de ~1,7x e **P&B curto (2 a 4 s, no máximo 2 por vídeo)** em ironia ou erro. Uma palavra-chave grande no preto aparece a cada ~1 min, e há poucos memes: ~1/min, sempre depois da frase.
6. Visual limpo: preto, branco e azul, com uma fonte pesada só (Segoe UI Black). Não entram legenda, seta, círculo, emoji, shake ou flash. A cama musical fica ~16,5 dB abaixo da voz e sai nos cartões de tópico e nos impactos.

---

## 2. O que vem de cada um

### 2.1 Do YouTopia21
| Elemento | Medido no YouTopia | Como fica no ASTRO opinião |
|---|---|---|
| Lista numerada | número branco bold com ~15% da altura, centro em x 86%, y 19%; frase-título de 2 a 4 linhas e 2 a 7 palavras, com ponto final, centralizada no eixo do número, fade-in de 1 s, ~14 s na tela, fade-out de 1 a 1,5 s; 2 a 5 itens de 60 a 120 s | Igual na geometria. Como não há rosto, o fundo é b-roll em movimento, então entra uma **sombra de canto** (gradiente radial preto, ver §6) para dar leitura. O tópico também ganha um **cartão de entrada** de 1,4 s no preto (herança do Diggo: palavra grande no preto), de onde o número encolhe até o canto. Em vídeo cronológico (como o da IA), o "tópico" é o capítulo: "1 · O tio do churrasco." |
| Ritmo de corte | ~20 planos/min, mediana de 2,5 s, p90 de 5,5 s; gancho com corte a cada 1,5 a 2 s até ~7 s; corte ~0,1 s antes da palavra, em conector | Miolo com alvo de 2,6 s e máximo de 3,6 s por plano (5,5 s para print, quebrado em outro enquadramento). Gancho de 30 s com alvo de 1,7 s. Corte em início de palavra, preferindo conector num raio de 0,8 s. Meta no log: **20 a 26 planos/min**. |
| Prova em tela + zoom | tela cheia, depois zoom digital de 2 a 3x no detalhe (cartão de métrica, barra de endereço) por 4 a 6 s, com corte seco de entrada e saída | Novo movimento `detalhe`: o print aparece inteiro por 1,0 s e um corte seco leva ao zoom de 2 a 3x calculado pela `regiao`, que segura 3 a 5 s com push de 2%. Sem seta e sem círculo. |
| Facecam / PIP | PIP sem moldura com 35 a 45% da largura, no canto inferior ou superior direito; rosto em 75 a 95% do tempo nos vídeos de opinião | **Presença ASTRO** (§4): PIP redondo com 16% da altura no canto inferior direito, sobre os prints. Tela cheia no preto em 3 a 6 momentos por vídeo. Não tenta imitar os 75 a 95% de rosto: o b-roll real ocupa esse tempo. |
| P&B de ênfase | `hue=s=0` por 2 a 4 s, até 2 por vídeo, em piada, exemplo ruim ou erro (WuU 428 s, com punch-in de 1,6 a 1,8x) | Marcador `enfase` com `pb: true`, 2 a 4 s, no máximo 2 por vídeo (o editor avisa a partir do 3º). |
| Punch-in | 1,6 a 1,8x no CTA de piada; 1 a 3 por vídeo | `enfase` com `zoom: 1.7`, 0,8 a 2 s, corte seco. Fica em ~1/min, porque o Diggo tem 2 a 4/min na ironia e a média dos dois é essa. |
| CTA de inscrição | verbal em ~25 s (4rr, g1z); banner "INSCREVA-SE" no WuU | Pílula `cta` ASTRO (§6) quando ele fala "se inscreve", e uma 2ª pílula "COMENTA AÍ" na pergunta final. |
| Visual limpo | zero meme, SFX, emoji, seta ou shake; texto editorial com menos de 1 evento/min | Memes em ~1/min (Diggo: 2 a 3), meme com som em no máximo 0,5/min, palavra-chave em no máximo 1,5/min. Sem legenda contínua. |
| Fim | corte ~2 s depois do "tchau" | Presença em tela cheia no fecho, com 1,5 s de cauda depois da última palavra (já existe como sobra do último plano). |

### 2.2 Do Diggo
| Elemento | Como fica |
|---|---|
| Fundo preto `#000000` e fundo desfocado do próprio print | Mantidos: são a base de todo plano que não é cheia. |
| Movimento constante (push sub-pixel, `Mov`) | Mantido, mas mais suave: ~1,5%/s, entre 3 e 6% por plano (no Diggo é 4 a 12%), porque os planos têm metade da duração. "Print parado não existe" continua valendo. |
| Palavra-chave grande no preto | Mantida, mas mais rara: ≤1,5/min, com ≥12 s entre duas. Reservada para número/data como personagem ("6 ANOS", "US$ 1 MILHÃO CADA") e para 1 ou 2 dramáticas por vídeo. |
| Provas reais | Mantidas: são o "rosto" do vídeo. |
| Meme pequeno depois da frase | Mantido no momento (fim de frase) e no tamanho (42% da altura; reação "sobe" com 45%). A frequência cai para ~1/min. Com o PIP visível, a reação "sobe" passa para `pos: "esq"`. |
| Cama musical baixa que sai nos impactos | Mantida (`lib/trilha.py`): 16,5 dB abaixo da voz antes do sidechain suave (~19 dB enquanto ele fala). **Cada cartão de tópico vira um impacto automático**: a música some em 0,3 s até o corte e volta em 0,8 s depois do cartão, sem som por padrão. |
| Master em −14 LUFS, LRA ≤4, voz sem pausa | Mantido. |

### 2.3 O que fica de fora, e por quê
**Do YouTopia**
- Talking head, cenário de placas e gesto de autoridade: não há rosto. A autoridade vem da prova real e do PIP ASTRO.
- "Sem música": a voz sozinha sobre b-roll fica seca. O Diggo prova que a cama baixa segura o ritmo sem rosto, e o dono já aprovou isso na v4.
- Pitch de produto e página de vendas 3D: o canal não tem produto.
- Card de capítulo ciano `#5BC8E8` sobre overlay de 45%: troca de cor de identidade. Vira o cartão de tópico no preto, com azul ASTRO.
- Adesivos pixelados do gancho do g1z, inserção relâmpago de 0,25 s e slide horizontal: são exceções de um vídeo só, viram ruído.
- Reenquadramento estático entre cortes (crop fixo): sem rosto, plano estático parece slide. Fica o push leve.
- Blur de privacidade automático: fica para depois. Por enquanto, borre o print antes de colocar em `midia/`.

**Do Diggo**
- Vinheta de ~57 s com glitch e VHS, créditos sobre gameplay e pós-créditos: contrariam o "primeira palavra no quadro 0" e o visual limpo.
- Rajadas de meme (3,5/min), meme de anime com legenda Comic Sans/Impact e "zoom de deboche" 4x pixelado como rotina: deixam o vídeo com cara de meme-canal. O `pixel` continua disponível à mão, sem uso automático.
- Magenta `#FF2D95` como destaque: troca pelo azul `#2EA8FF` da marca (uma palavra por vídeo, no máximo).
- Dupla exposição irônica e dissolve: só corte seco, com fade apenas em texto.
- Push de 8 a 12% e planos de print de 8 s: brigam com o ritmo de 2,5 s.

---

## 3. Estrutura de um vídeo de opinião (molde)
| Trecho | Tempo | O que o editor faz |
|---|---|---|
| Gancho | 0 a ~30 s (`gancho: 30`) | Primeira palavra no quadro 0, sem vinheta. Prova já no 1º plano. Cortes a cada ~1,7 s (máx. 2,4 s). Virada entre 7 e 9 s num corte forte: palavra-chave no preto ou `enfase`. Sem número de tópico. |
| Apresentação | ~30 a 50 s | `presenca` em tela cheia por 2 a 3 s em "Fala, rapaziada" e `cta` em "se inscreve" (ou no fim da 1ª frase depois de 25 s se `cta_auto` estiver ligado e não houver fala de inscrição). |
| Corpo | 3 a 8 tópicos de 40 a 120 s | `topico` no início de cada bloco: cartão de 1,4 s, depois número no canto, título por 12 s e impacto na música. Dentro do bloco: prova, `detalhe`, PIP sobre os prints, 1 palavra-chave ou meme por minuto, presença cheia nas frases "pra mim / eu acho / sinceramente". |
| Fecho | últimos ~30 s | Tópico final (tese), palavra dramática, `presenca` em tela cheia com a pergunta e `cta` "COMENTA AÍ". |

Exemplo no vídeo da IA (voz limpa de `_astro_voz_editada`, 631 s). São 7 capítulos que viram tópicos, com títulos de 2 a 5 palavras e ponto final:
`1 "O tio do churrasco."` em "programador" (56 s) · `2 "Errar custa caro."` em "2023" (110,5 s) · `3 "Virou corrida."` em "internet ria" (138,9 s) · `4 "Onde estão os androides?"` em "pergunta pra vocês" (201,7 s) · `5 "Robô com estagiário."` em "parece Detroit" (268,1 s) · `6 "Os problemas do milênio."` em "segura" (296,0 s) · `7 "A máquina confere."` em "20 de novembro" (382,6 s) · `8 "O perigo é a gente dormir."` em "Detroit chega" (537,7 s). P&B em "na cara dura" (84,7 s) e "erro na propaganda" (135,2 s, com 1,7x). Presença cheia em "Fala, rapaziada" (44,7 s), "Pra mim" (260,5 s e 586,0 s) e "sinceramente" (451,3 s). CTA "COMENTA AÍ" em "Escreve aí" (612,8 s).

---

## 4. Presença ASTRO (no lugar do rosto)
- **Avatar**: `config.avatar` (padrão `astro/perfil/ASTRO_perfil_b_led.png`), recortado em círculo. O **anel é desenhado pelo editor** (não o do PNG), para poder pulsar.
- **Nível da voz**: `audio.envelope_db(voz_limpa)` (janela de 20 ms) vira `n = clamp((dB + 42) / 30, 0, 1)`, suavizado com ataque de 40 ms e soltura de 180 ms, e amostrado por quadro de vídeo pelo mapa voz→vídeo. Dentro das inserções (meme com som, vídeo-prova) n = 0. O cálculo é feito em `construir` e cada segmento recebe `nivel: [..]` com 2 casas.
- **Pulso**: espessura do anel de 0,55% a 1,1% de H, glow (gaussiano com raio de 2,5% de H) com alpha de 0,25 a 0,90, escala do avatar de 1,00 a 1,04, tudo linear em n. Cor `#2EA8FF`; anel interno fino branco a 60%, como no logo b_led.
- **PIP** (sobre b-roll): diâmetro de **16% de H** (173 px), centro em x = W − 3% W − r, y = H − 5% H − r. Entra com pop de 0,2 s (escala 0,6→1, `ease_out_back`) quando o plano anterior não tinha PIP, e sai em corte seco. Sombra preta a 50%, raio de 1,5% de H.
  - Quando aparece: `config.presenca` com `"provas"` (padrão: planos `imagem` que não são `cheia` e planos `detalhe`), `"sempre"` (todo plano de b-roll, menos `video` de gráfico em tela cheia), `"manual"` (só onde há `"pip": true`) ou `"nunca"`. `"pip": false` num plano desliga.
  - Nunca aparece em `palavra`, `meme`, `preto`, `presenca` ou no cartão de tópico.
- **Tela cheia** (`tipo: "presenca"`, plano de base): fundo `#000000` com halo radial `#2EA8FF` a 12% (raio de 45% de H), avatar com **40% de H** de diâmetro centrado em y = 46%, push lento de 1,00→1,04 e `texto` opcional embaixo (caixa alta, 5,5% de H, branco, y = 80%). Duração de 1,5 a 4 s, 3 a 6 por vídeo, **≥60 s entre duas** (o editor avisa).

---

## 5. Marcação no montagem.json

### 5.1 Ligar o estilo
```json
{"config": {"estilo": "opiniao", "presenca": "provas", "avatar": "../perfil/ASTRO_perfil_b_led.png",
            "musica": [ ... ]},
 "planos": [ ... ]}
```
`--estilo opiniao` na linha de comando faz o mesmo e tem prioridade sobre a config. Qualquer chave do preset (§7) pode ser sobrescrita na `config`.

### 5.2 Tipos e campos novos (todos ignorados no estilo `diggo`, com aviso)
```json
{"tipo": "topico", "em": "programador", "numero": "1", "titulo": "O tio do churrasco."}
```
- `topico` é um **marcador**, como `impacto`: não ocupa base. Ele cria (a) o cartão de 1,4 s como sobreposição que fura a base, com a voz continuando; (b) o overlay de canto em todos os planos de b-roll até o próximo `topico` (ou até `"ate"`); (c) um impacto de música na duração do cartão.
- Campos: `numero` (texto livre, padrão = contador automático), `titulo` (quebrado sozinho em linhas de até ~12 caracteres, 2 a 4 linhas; `\n` força a quebra), `cartao` (padrão `true`; `false` = só o canto, com fade-in de 1 s), `titulo_dur` (padrão 12 s depois do cartão), `musica` (padrão `"sai"`; `null` = não mexe), `musica_som` (padrão nenhum).

```json
{"tipo": "imagem", "em": "decisão", "arquivo": "midia/novas/artigos/artigo_mata_avianca_trecho_chatgpt.png",
 "movimento": "detalhe", "regiao": [0.08, 0.41, 0.84, 0.12], "abre": 1.0}
```
- Movimento `detalhe`: o print entra inteiro (push normal) por `abre` segundos (padrão 1,0). No corte seco seguinte, o zoom vai para o centro da `regiao` [x, y, w, h] (frações da imagem), com `z = clamp(0,9 / max(w·bw/W, h·bh/H), 2, 3)` e push de 2% até o fim do plano. Sem `regiao`, usa `foco_conteudo(arquivo, 2.2)`. O PIP aparece com `presenca: "provas"`.
- Em `imagem`/`video`: `"pip": true|false|"esq"` força ou desliga o PIP, ou troca o canto.

```json
{"tipo": "enfase", "em": "cara dura", "dur": 2.5, "pb": true}
{"tipo": "enfase", "em": "erro na propaganda", "dur": 1.6, "pb": true, "zoom": 1.7, "foco": [0.5, 0.45]}
```
- `enfase` é um **marcador que altera a base** em [t, t+dur]: corta o b-roll em dois pontos (corte seco) e aplica `pb` (escala de cinza com contraste de 1,1x) e/ou `zoom` (multiplica o zoom do plano no `foco`). O overlay de tópico e o PIP continuam por cima, sem P&B. `dur` de 0,8 a 4 s. O editor avisa a partir de 3 `pb` por vídeo e de 2 `zoom` por minuto.

```json
{"tipo": "presenca", "em": "Fala", "dur": 2.4}
{"tipo": "presenca", "em": "Pra mim", "ocorrencia": 2, "dur": 3.0, "texto": "O BOTÃO AINDA É NOSSO"}
```
- `presenca` é um plano de **base** (§4), que aceita `dur`/`ate` como imagem. Depois do `dur` volta o último b-roll.

```json
{"tipo": "cta", "em": "inscreve", "dur": 3.0}
{"tipo": "cta", "em": "Escreve", "texto": "COMENTA AÍ", "dur": 3.5}
```
- `cta` é uma **sobreposição por cima** (como a reação "sobe"): o b-roll continua por baixo e a voz não pausa. Enquanto ela está na tela, o PIP some, porque o avatar está dentro da pílula. Texto padrão "INSCREVA-SE".

### 5.3 O que o `--auto` faz sozinho no estilo opinião
Ele grava tudo em `montagem_auto.json`, com `"_auto": true` em cada item gerado, para o dono revisar.
1. **Ritmo**: planos de 1,4 a 2,0 s no gancho e de 2,2 a 3,0 s no miolo. Cada corte vai para o início da palavra mais próxima, preferindo um conector (`entao|so que|mas|porque|por exemplo|e ai|agora|ou seja|so que`) num raio de 0,8 s.
2. **Tópicos**: procura anúncios falados com a regex `\b(primeir|segund|terceir|quart|quint|sext|setim|oitav)[oa]s?\b( \w+){0,2}` seguida de substantivo (`motivo|sinal|ponto|erro|coisa|passo|parte|estrategia|problema|lugar`), ou `\bnumero (\d+)\b`. O título é o fim da frase do anúncio, com 2 a 6 palavras, inicial maiúscula e ponto final. Se não achar ≥2 anúncios, **não inventa tópico**: só avisa no log ("marque os tópicos à mão: tipo topico"), porque um número errado é pior do que nenhum.
3. **Detalhe**: 35% dos prints do miolo (imagens não-16:9 ou com bordas fortes) recebem `movimento: "detalhe"`, com `regiao` vinda de `foco_conteudo(arq, 2.2)`. Prints sem área de conteúdo ficam em `push`.
4. **Presença**: `presenca` com 2,2 s no começo das frases que abrem com `fala,? (rapaziada|galera|pessoal)|pra mim|eu acho|na minha opiniao|sinceramente|olha so`, com ≥60 s entre duas e até 6 por vídeo. O PIP segue `config.presenca`.
5. **Ênfase P&B**: no fim das frases com `errou|erro|inventou|mentira|fake|multa|nunca existiram|ironia|na cara dura`, com 2,5 s, no máximo 2 por vídeo, nas primeiras ocorrências separadas por ≥90 s. O punch-in automático passa de 30% para 15% dos prints, com zoom de 1,6 a 1,8.
6. **CTA**: na 1ª ocorrência de `inscrev`. Se não houver, e `cta_auto` estiver ligado (padrão `true` no preset), entra no fim da 1ª frase depois de 25 s. Na última ocorrência de `coment|escreve ai`, entra "COMENTA AÍ".
7. **Memes**: só em fim de frase com ponto, com ≥60 s entre dois (antes eram 22 s), mudos. Palavras-chave continuam sem colocação automática.

---

## 6. Tabela de parâmetros (1920×1080, 30 fps)
| Item | Valor |
|---|---|
| Cores | fundo `#000000`, texto `#FFFFFF`, acento `#2EA8FF` (anel, barra do cartão, borda da pílula), sombra `#000000` |
| Fonte | `FONTE_KW` (Segoe UI Black; fallback Arial Bold); uma só no vídeo todo |
| **Cartão de tópico** (sobreposição no preto, 1,4 s) | número com **30% de H** de altura visível (fonte ≈ 0,42 H), centrado em y = 40%; barra azul de 8% de W × 0,6% de H em y = 58%; título em caixa normal com 6,5% de H, linhas com passo de 7,2% de H a partir de y = 63%, centralizado; fade-in de 0,2 s; o push do fundo preto vai de 1,00 a 1,03 |
| **Número no canto** | altura visível de **15% de H** (fonte ≈ 0,21 H = 227 px), centro em **x = 86,5% W, y = 19% H**, branco, sombra preta a 50% (deslocamento de 3 px, blur de 6 px). Nos primeiros 0,35 s depois do cartão ele **voa** do centro (escala 2→1, posição do cartão até o canto, `ease_out`); sem cartão, fade-in de 0,5 s |
| **Título no canto** | 2 a 4 linhas de ≤12 caracteres, fonte com 5,5% de H, centro de cada linha em x = 86,5% W, 1ª linha com topo em y = 30% H e passo de 5,8% de H, fade-in de 1,0 s (começa no fim do cartão), **12 s** na tela, fade-out de 1,5 s |
| Sombra de canto | elipse radial centrada em (86,5% W, 30% H), raios de 24% de W × 36% de H, preto com alpha de 0,30 + 0,20 × alpha do título, borda gaussiana |
| Visibilidade do canto | em `imagem`, `video` e `presenca` não; some em `palavra`, `meme` com fundo, `preto`, `presenca` e no cartão; continua por cima das reações "sobe" e da `enfase` |
| **PIP presença** | diâmetro de 16% de H, inferior direito, margem de 3% de W × 5% de H; anel de 0,55 a 1,1% de H; glow com alpha de 0,25 a 0,90; pop de 0,2 s; sai em corte seco |
| **Presença em tela cheia** | avatar com 40% de H, centro em y = 46%; halo azul a 12%; texto de 5,5% de H em y = 80%; 1,5 a 4 s; ≥60 s entre duas |
| **Detalhe** | aberto por 1,0 s, depois zoom de **2 a 3x** com push de 2%, segurando 3 a 5 s (corte seco nos dois lados) |
| **Ênfase** | P&B de 2 a 4 s (≤2/vídeo); punch-in de **1,7x** (1,6 a 1,8), 0,8 a 2 s (≤1/min); corte seco |
| **CTA** | pílula preta a 85% com raio de 50% da altura, borda azul de 3 px, **34% de W × 9% de H**, centro em x = 50%, y = 85%; avatar de 7% de H à esquerda dentro dela; texto em caixa alta com 4,2% de H; sobe em 0,25 s (`ease_out_back`), fica `dur` (3 a 3,5 s) e desce em 0,2 s |
| Palavra-chave | igual à atual (190 px, animação Diggo); ≤1,5/min, ≥12 s entre duas; `"cor": "#2EA8FF"` no máximo em 1 por vídeo |
| Meme | 42% de H no preto ou blur; reação "sobe" com escala de 0,45, `pos: "esq"` quando há PIP; ~1/min; com som ≤0,5/min |
| Push | z1 = z0 × (1 + clamp(0,015 × dur, 0,03, 0,06)); variante fechada de 1,15 a 1,25 (cheia) ou de 1,25 a 1,35 (janela) |
| Música | 16,5 dB abaixo da voz em trechos, com `SIDECHAIN_TRECHOS`; impacto em cada cartão de tópico (sai em 0,3 s, volta em 0,8 s) |
| Master | −14 LUFS, LRA ≤4, TP −1,5 (sem mudança) |

---

## 7. Preset `opiniao` (valores da config, sobrescrevíveis)
```python
OPINIAO = {
  "gancho": 30.0, "alvo_gancho": 1.7, "max_gancho": 2.4,
  "alvo_plano": 2.6, "max_plano": 3.6, "max_imagem_miolo": 5.5,
  "push_taxa": 0.015, "push_min": 0.03, "push_max": 0.06,
  "conector_raio": 0.8,
  "topico_cartao": 1.4, "topico_titulo_dur": 12.0, "topico_musica": "sai",
  "presenca": "provas", "pip_diam": 0.16, "presenca_intervalo": 60.0,
  "detalhe_abre": 1.0, "detalhe_zmin": 2.0, "detalhe_zmax": 3.0,
  "enfase_zoom": 1.7, "max_pb": 2,
  "palavra_max_min": 1.5, "palavra_intervalo": 12.0,
  "meme_intervalo_auto": 60.0, "meme_som_max_min": 0.5, "reacao_escala": 0.45,
  "cta_auto": True, "musica_db_abaixo": 16.5,
  "acento": "#2EA8FF",
}
```
O preset `diggo` = `{}` (o `PADRAO` atual, intocado).

---

## 8. Mudanças no código (lista exata)
1. **`lib/estilos.py` (novo)**: `PRESETS = {"diggo": {}, "opiniao": OPINIAO}`, as constantes de cor e as regex de conector, anúncio de tópico, primeira pessoa, erro/ironia e CTA. Funções `aplicar(cfg, estilo)`, `detectar_topicos(fala)`, `detectar_presencas(fala)`, `detectar_enfases(fala)` e `detectar_ctas(fala)`.
2. **`lib/montagem.py`**
   - `construir`: `cfg = PADRAO + PRESETS[estilo] + config`. Os novos marcadores `topico` e `enfase` são coletados como o `impacto`. `cta` entra na lista `sobres`. `presenca` entra em `BASE`.
   - Passo novo depois do 6: aplicar as ênfases (cortar a base nas bordas e marcar `pb`/`zmul`/`foco_enf` nos pedaços).
   - `overlays` passa a ter `kind`: `reacao` (atual, padrão), `topico`, `pip` ou `cta`. O `topico` recebe `numero`, `linhas`, `f_rel` (quadro relativo ao fim do cartão) e `alpha_titulo` por intervalo. O `pip` recebe `nivel[]` do segmento.
   - `nivel_voz(env, segs, t_voz, inserts)`.
   - `Fala.inicio_conector(t, raio)`: só é usado quando `cfg["conector_raio"]` existe.
   - Movimento `detalhe` em `_cfg_base`: expande em dois pedaços, usando `dividir` forçado no `abre`.
   - Push com `push_taxa/min/max` quando presentes (senão continua 0,02/0,04/0,12).
   - Variantes com faixas do preset.
   - `_avisos(estilo)`: limites de palavra, meme com som, P&B, zoom e presença.
   - `montagem_auto(..., estilo)`: aplica o §5.3 quando o estilo é `opiniao`. O ramo `diggo` fica idêntico.
   - `trilha.resolver` recebe os cartões de tópico como `marcas` de impacto.
3. **`lib/render.py`**
   - Classes `TopicoCanto`, `PipPresenca` e `CtaPilula`, despachadas por `kind` em `com_overlays`. `Reacao` continua como padrão quando falta `kind`.
   - `render_topico_cartao` (tipo de sobreposição `topico`, na onda dos memes/palavras, sem depender do quadro anterior).
   - `render_presenca` (base).
   - Em `quadros_imagem` e `quadros_video`: `zmul` no `Mov.rect` e `pb` (escala de cinza) aplicados antes dos overlays.
   - Avatar em cache por processo, como `Reacao._cache`.
   - `chave()`: sem mudança de `v` (os campos novos só existem no estilo opinião, então as chaves antigas não mudam).
4. **`lib/util.py`**: `AZUL = "#2EA8FF"`, `AVATAR_PADRAO = <astro>/perfil/ASTRO_perfil_b_led.png`.
5. **`editar_astro.py`**
   - `--estilo {diggo,opiniao}` (padrão: `config.estilo` ou `diggo`) e `--avatar`.
   - `topico`, `cta` e `presenca` entram nas listas de render certas: `topico` vai nas ondas como `palavra`, `presenca` vai nos jobs de base.
   - `db_abaixo` considera o preset quando a config não traz o valor (o `diggo` continua 13,5/14).
   - Log de planos/min com a meta do estilo e `timeline.json` com `topicos`.
6. **`COMO_USAR.md`**: nova seção "6. Modo opinião", com os exemplos do §5.
7. **Teste**: `video_ia/gerar_montagem_v5.py` copia a v4 e acrescenta `"estilo": "opiniao"` e os 8 tópicos, 2 ênfases, 4 presenças e 1 CTA do §3 → `montagem_opiniao.json`. Rodar `--so-plano` (meta de 20 a 26 planos/min), depois o render completo, e conferir em quadros que o número visível mede ~15% de H. Conferir também que `montagem.json` (v4) renderiza com 100% dos clipes vindos do cache.
