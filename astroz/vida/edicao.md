# Como "O que é a vida" foi editado

**Programa:** o editor ASTRO (`astroz/editor-astro/`), no **estilo Diggo**, o mesmo da v4 de "A IA pode se rebelar contra nós?", o primeiro vídeo do canal. Ele monta tudo a partir da narração e de uma `montagem.json` com os planos ancorados no tempo da voz (`astroz/editor-astro/exemplos/o-que-e-a-vida/`). Depois, uma passada final no ffmpeg queima a legenda e as etiquetas (ASS) e comprime para menos de 95 MB, em H.264 + AAC 1080p30.

**Estrutura (7min21s, 1080p30, 86 MB)**
1. **Abertura (0:00–0:23):** o áudio real da Apollo 8 ("Oh my God, look at that picture over there!") sobre os ângulos da NASA SVS (a nave sobre a Lua e a Terra nascendo), terminando na foto AS08-14-2383. Tem legenda em português com o nome de quem fala e não tem música.
2. **Narração em 8 blocos**, com corte a cada ~2,8 s em média e nenhuma imagem parada. Cada plano tem push contínuo, punch-in no detalhe (o pálido ponto azul, a Terra no Earthrise, Sísifo) ou zoom-out. No gancho (primeiros 25 s), os planos são quebrados a cada ~2 s.
3. **7 respiros de ~20 s entre os blocos, sem narração.** A música cresce (+9 dB, com rampa de 1 s) sobre filmagem real: Saturn V, Hubble/Webb/SDO, natureza, Artemis I e II, a Terra vista da ISS, pôr do sol e o encerramento. Cada respiro tem a etiqueta da fonte no canto. O primeiro traz o título "O QUE É A VIDA?".
4. **Fim:** a pergunta para os comentários e a Terra nascendo de novo, só com música.

**Motion graphics e retenção**
- 13 palavras-chave e perguntas na tela, em Segoe UI Black, com zoom de entrada. Alguns exemplos: "O QUE É ESTAR VIVO?", "TÁ VIVO?", "VOCÊ AINDA É VOCÊ?", "POR QUÊ?", "TUDO ISSO ACABA.", "POR QUE ALGUMA COISA IMPORTA?", "IMAGINE SÍSIFO FELIZ." e "QUEM SEGURA A CANETA É VOCÊ.". Duas delas ficaram em magenta: "TÁ VIVO?" e a frase final. As dramáticas entram com fade no fundo preto.
- A voz tem jump cut automático nas pausas acima de 0,25 s.
- Música Mixkit, com uma faixa por bloco: deep-meditation, discover, echoes, silent-descent e secret-garden. Ela fica ~16,5 dB abaixo da voz, com sidechain, e sobe nos respiros. Nos impactos ("TUDO ISSO ACABA.", "IMAGINE SÍSIFO FELIZ.") ela sai, com o som de impacto ou riser no corte.
- O master sai em −14 LUFS.

**Mudança no editor:** foi acrescentado `"musica": "sobe"` em `lib/trilha.py`, para a música crescer nos respiros. O resto do editor está igual ao do 1º vídeo.

**Fontes:** só NASA (domínio público), ESA/Webb e Wikimedia Commons. Não há trecho de outro canal. A lista completa, com link e licença, está em `fontes.md`.
