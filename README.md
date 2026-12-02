# CRÔNICAS DE UM NOVO MUNDO — STORY ARCHIVE

## Operação diária: LOAD → SAVE → PLAY

**Visibilidade pública aprovada pelo autor (02/12/2026).** Todo o projeto, incluindo `story-archive`, permanece público por decisão expressa registrada em `ops/ENGINE_PUBLISHING_POLICY.json#repository_visibility`. Não confundir visibilidade com permissão de escrita; segredos, tokens e dados pessoais alheios ao projeto não devem ser publicados. Os identificadores históricos do cânone permanecem imutáveis. A aprovação não ativa o candidato R36.1 nem permite promover escolhas sintéticas.

**Contrato de execução simplificado (02/12/2026).** A autoridade é a branch `story-archive` e o pin vivo em `ops/ENGINE_PUBLISHING_POLICY.json`. Não usar snapshots impressos neste README como estado atual. As 130 regras editoriais, todos os gates nativos, escolhas reais e artefatos imutáveis continuam vigentes; esta orientação não modifica código, cânone ou esquema.

1. **LOAD:** no início de todo turno narrativo, o assistente chama realmente o conector GitHub e lê `canon/HEAD.json`, `ops/RESUME.json`, política/pin e recibo do último episódio. Recupera as fontes relevantes à escolha; não carrega todo o corpus sem necessidade. Em conflito ou indisponibilidade, não inventa estado.
2. **SAVE:** ao receber a escolha real, fecha a parte anterior pelo runtime. Prepara a parte seguinte pelo mecanismo vigente. Grava os segmentos exatos em `production/<id>/segments/` conforme o contrato R35, antes de apresentação final; preserva o manuscrito e o menu completos no inbox autenticado. Cada escrita tem retorno verificado. A gravação dos segmentos é proteção contra perda, não aprovação literária ou promoção canônica. Não regenerar nem sobrescrever segmento imutável para corrigir metadado.
3. **PLAY:** chama os validadores existentes pelo runtime e aguarda resultado efetivo dentro da execução disponível. Relê o texto arquivado, manifesto e recibo SHA-256. Só entrega como episódio oficial salvo após confirmação; se falhar, conserva a fonte, informa pendência e corrige o metadado específico. O usuário não precisa pedir save manual. A escolha seguinte continua sendo a única autorização de fechamento.

**Limite real:** não existe hook automático ChatGPT → GitHub; o conector precisa ser chamado em cada turno. Este README documenta a disciplina de execução, não garante que todo chat a invocará. A política operacional vigente já distingue persistência bruta de homologação editorial; a nova rotina ponta a ponta ainda requer comprovação. Mudanças de código exigem testes e aprovação específica. Não iniciar D599 sem a escolha real do D598.


## WORLDROOT Command System — interface operacional R36 (02/12/2026)

Comandos são atalhos interpretados pelo assistente conectado, não novos endpoints ou um runtime paralelo. A política viva em `ops/ENGINE_PUBLISHING_POLICY.json` prevalece; nenhum comando ignora gates, escolhe pelo autor ou autoriza retcon.

| Comando | Operação |
|---|---|
| /PLAY | LOAD → escolha real (quando presente) → fechamento anterior → preparação → geração e SAVE bruto → inbox → validação nativa → leitura remota → entrega. |
| /LOAD | Consultar HEAD, RESUME, política/pin, recibo e fontes necessárias; somente leitura. |
| /SAVE | Persistir fonte exata disponível e conferir retorno; se já salva, verificar idempotentemente. Não inventar texto nem promover cânone. |
| /STATUS | Informar estado remoto, save bruto/validado/canônico e falhas reais; somente leitura. |
| /REPAIR | Reexecutar somente a fase pendente mediante os gatilhos vigentes, conservando fonte e escolhas; sem gerar nova narrativa. |
| /AUDIT | Auditoria explícita; não alterar cânone nem iniciar episódio. |
| /SYNC | Comparar chat e fonte remota quando a fonte literal estiver acessível; recuperar somente conteúdo comprovado, não inferir lacunas. |
| /CODEX | Consultar fontes verificadas do elenco, mundo, poderes, inventário e conhecimento; somente leitura. |

Linguagem natural equivalente também aciona os comandos. Uma escolha real do autor implica /PLAY; /PLAY sem nova escolha apenas retoma a apresentação do último episódio salvo e seu menu, sem avançar HEAD. Em todo turno narrativo, executar LOAD e SAVE como etapas obrigatórias, não como solicitações adicionais ao jogador. Em falha: manter o texto bruto já persistido, declarar status real, corrigir somente o necessário e impedir entrega oficial até o recibo. Não confundir memória contextual com banco canônico. Não prometer captura automática de chat: a chamada real do conector é obrigatória.


### Menu permanente da experiência de jogo

Ao retomar uma sessão com /PLAY ou /LOAD, apresentar o menu operacional WORLDROOT R36, com checkpoint consultado e estado real do save. Ao entregar cada episódio oficial, preservar integralmente o design narrativo vigente, o checkpoint e as quatro opções numeradas mais ação livre; depois dessas escolhas, acrescentar o menu operacional compacto com Continuar história (/PLAY sem selecionar por conta própria), Carregar jogo (/LOAD), Salvar jogo (/SAVE), Status (/STATUS), Codex (/CODEX), Reparar (/REPAIR) e Auditoria (/AUDIT). /SYNC permanece disponível por comando. Quando houver suporte aos botões do chat, vinculá-los aos comandos reais; caso contrário, apresentar os comandos textuais equivalentes. Não indicar save confirmado sem recibo e leitura de retorno. O menu não substitui escolhas narrativas, não entra na prosa canônica e não altera menus históricos já arquivados. Não iniciar outro episódio sem uma escolha autoral real.



**WORLDROOT R27 · CONTRATO OBRIGATÓRIO DE GRAVAÇÃO INTEGRAL**

Antes de começar qualquer Parte, consulte o **HEAD canônico** em canon/HEAD.json, o **estado de retomada** em ops/RESUME.json e o **contrato aprovado pelo autor** em ops/ENGINE_PUBLISHING_POLICY.json.

Não considere um episódio finalizado sem salvar a narrativa integral por meio de uma chamada real ao conector GitHub em inbox/<EPISODE_ID>.json, verificar o workflow, reabrir episodes/<ID>/draft/narrativa_integral.md e validar manifesto SHA-256 e delivery/reader_receipts/<ID>.json. O resumo editorial não substitui o episódio. Se a etapa falhar, interrompa a conclusão narrativa e informe a pendência.

**A escolha do autor promove a Parte imediatamente anterior**, após a confirmação do fechamento pelo canon/HEAD.json. Não avance o HEAD por uma nova narração sem escolha real.

Motor e testes: branch main, worldroot/turn_continuity.py e docs/worldroot-r27-persistencia-integral.md.

**Limite:** o GitHub não lê mensagens do ChatGPT sozinho. O assistente deve executar a integração durante cada turno narrativo. Esta política não inventa um hook de captura inexistente.
