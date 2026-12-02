# CRÔNICAS DE UM NOVO MUNDO — STORY ARCHIVE

## Operação diária: LOAD → SAVE → PLAY

**Contrato de execução simplificado (02/12/2026).** A autoridade é a branch privada `story-archive` e o pin vivo em `ops/ENGINE_PUBLISHING_POLICY.json`. Não usar snapshots impressos neste README como estado atual. As 130 regras editoriais, todos os gates nativos, escolhas reais e artefatos imutáveis continuam vigentes; esta orientação não modifica código, cânone ou esquema.

1. **LOAD:** no início de todo turno narrativo, o assistente chama realmente o conector GitHub e lê `canon/HEAD.json`, `ops/RESUME.json`, política/pin e recibo do último episódio. Recupera as fontes relevantes à escolha; não carrega todo o corpus sem necessidade. Em conflito ou indisponibilidade, não inventa estado.
2. **SAVE:** ao receber a escolha real, fecha a parte anterior pelo runtime. Prepara a parte seguinte pelo mecanismo vigente. Grava os segmentos exatos em `production/<id>/segments/` conforme o contrato R35, antes de apresentação final; preserva o manuscrito e o menu completos no inbox autenticado. Cada escrita tem retorno verificado. A gravação dos segmentos é proteção contra perda, não aprovação literária ou promoção canônica. Não regenerar nem sobrescrever segmento imutável para corrigir metadado.
3. **PLAY:** chama os validadores existentes pelo runtime e aguarda resultado efetivo dentro da execução disponível. Relê o texto arquivado, manifesto e recibo SHA-256. Só entrega como episódio oficial salvo após confirmação; se falhar, conserva a fonte, informa pendência e corrige o metadado específico. O usuário não precisa pedir save manual. A escolha seguinte continua sendo a única autorização de fechamento.

**Limite real:** não existe hook automático ChatGPT → GitHub; o conector precisa ser chamado em cada turno. Este README documenta a disciplina de execução, não garante que todo chat a invocará. A futura simplificação de gates deve separar persistência bruta de homologação editorial, sem reduzir integridade, autorização ou continuidade; mudanças de código exigem testes e aprovação específica. Não iniciar D599 sem a escolha real do D598.


**WORLDROOT R27 · CONTRATO OBRIGATÓRIO DE GRAVAÇÃO INTEGRAL**

Antes de começar qualquer Parte, consulte o **HEAD canônico** em canon/HEAD.json, o **estado de retomada** em ops/RESUME.json e o **contrato aprovado pelo autor** em ops/ENGINE_PUBLISHING_POLICY.json.

Não considere um episódio finalizado sem salvar a narrativa integral por meio de uma chamada real ao conector GitHub em inbox/<EPISODE_ID>.json, verificar o workflow, reabrir episodes/<ID>/draft/narrativa_integral.md e validar manifesto SHA-256 e delivery/reader_receipts/<ID>.json. O resumo editorial não substitui o episódio. Se a etapa falhar, interrompa a conclusão narrativa e informe a pendência.

**A escolha do autor promove a Parte imediatamente anterior**, após a confirmação do fechamento pelo canon/HEAD.json. Não avance o HEAD por uma nova narração sem escolha real.

Motor e testes: branch main, worldroot/turn_continuity.py e docs/worldroot-r27-persistencia-integral.md.

**Limite:** o GitHub não lê mensagens do ChatGPT sozinho. O assistente deve executar a integração durante cada turno narrativo. Esta política não inventa um hook de captura inexistente.
