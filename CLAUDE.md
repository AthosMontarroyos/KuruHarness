# CLAUDE.md — KuruHarness

Kit de subagents do Claude Code. Fases e critérios: `SPEC.md`. Estado: `TASKS.md`.
**Você decide sozinho quando delegar; nenhum comando é necessário.** O procedimento detalhado está na skill `delegar` (só carrega quando você precisar).
**Mapa visual do kit: artefato "Anatomia do KuruHarness"** https://claude.ai/artifact/VTo4HsiJ79nrqdJGR3oEnu (mantenha-o em dia se a política mudar).

## Escopo
O kit mora em `.claude/` (agents e skills), `harness/`, `bin/kuru` (launcher que acha o Python, também no Windows) e `scripts/`. Não é plugin (plugin exige prefixo e não carrega este arquivo). Fora do escopo: o agente pessoal do usuário e a migração dele para a Cloudflare.

## Regras gerais
- Só avance de fase quando o critério de pronto passar; registre o resultado em `TASKS.md`.
- Máximo de 3 tentativas por tarefa; na terceira falha, pare e reporte. Não tente uma quarta.
- Commits coesos por intenção, em português, sem push forçado nem reescrita de histórico.
- Teto de US$ 5/mês na Higgsfield. O kit NÃO soma gasto: o limite real é o saldo pré-pago na conta do provedor e a aprovação do usuário a cada geração. Jev sem teto, mas sem loops.
- Agentes em paralelo: de 3 a 5.

## Autonomia: quando delegar
Modelo: sessão principal em Sonnet 5.5 com Opus 5.5 de advisor (`model` e `advisorModel` no settings). O advisor vê a conversa inteira; consulte-o antes de fechar abordagem, em erro recorrente e antes de dar por pronto. Sem advisor (é experimental), o `planner` cobre.
Delegar custa tokens: só compensa se poupar o seu contexto ou melhorar a qualidade.
**Faça você mesmo, sem agente:** tarefa trivial, o que já está no seu contexto, perguntas, texto e ajustes pequenos.
**Delegue quando:**
- for buscar no repo ou rodar testes: `search` (mapa), `grep` (chamadores) e `audit` (aplica o diff num worktree isolado, roda regras e testes), todos Haiku 5.5, para o seu contexto ficar pequeno; só fica com você o que já está nele;
- for explorar mais de 6 arquivos para implementar: `implementer-sonnet`;
- for a mesma mudança mecânica em muitos arquivos, sem decisão: `implementer-haiku`;
- a tarefa for complexa ou de arquitetura: decida a abordagem com o advisor (sem advisor: `planner`);
- a tarefa for longa (8+ arquivos, reescrita): `planner` e depois de 3 a 5 `implementer-sonnet` em paralelo, um grupo independente de arquivos cada;
- precisar de revisão independente de mudança NÃO trivial: `reviewer` (contexto limpo);
- precisar checar se instruções e código ainda batem: `auditor`, sob demanda ou antes de fechar fase. Passe só a raiz e o foco e NÃO releia o que ele leu;
- for bifurcação fechada e reversível (qual ferramenta, qual caminho, tentar de novo?): Jev direto, `bash bin/kuru ask-jev` (regras na skill `delegar`); imagem ou vídeo: `creative`.
**Antes de editar qualquer tarefa que toque 3+ arquivos ou tenha decisão de design, rode `bash bin/kuru route "<tarefa>" --files <todos os arquivos que a mudança toca>` (grátis, sem modelo; a lista incompleta engana o roteador) e siga o `acao` e os `agents` dele; se for `agente`, carregue a skill `delegar`.** Troca mecânica que um `sed` ou script resolve você faz direto, sem `implementer-haiku`.
**Isolamento:** todo agente começa SEM contexto. Dê só um briefing autocontido (`bash bin/kuru brief ...`), nunca a conversa, e peça resposta curta (até 15 linhas). Cada agente já carrega o que precisa na própria definição.
**Revisão:** mudança trivial: `bash bin/kuru check-rules` basta (o hook de fim de tarefa também roda). Não trivial: fluxo de 3 estágios da skill `delegar`; o revisor recebe só diff + regras relevantes.

## Provedores e chaves
Variáveis de ambiente: `JEV_API_KEY` e `CLOUDFLARE_ACCOUNT_ID` (Jev, Workers AI), `HIGGSFIELD_API_KEY` (só gera com `--yes` e com a aprovação do usuário). Conferir sem gastar: `bash bin/kuru ask-jev --dry-run`. O Jev erra com confiança alta (87,5% de acerto contra 97,5% do Haiku): é indício, nunca prova, e não serve de porteiro de diffs. Os formatos completos estão nas definições de `jev-judge` e `creative` e em `bash bin/kuru ask-jev --example`.

## Cursor + Claude (em paralelo)
O usuário programa na IDE (Cursor, que lê as mesmas skills de `.claude/`) enquanto você roda tarefas longas. A árvore principal é DELE.
- Antes de editar nela, `git status --short`: arquivo sujo que não é seu é trabalho dele; não edite, avise ou use worktree.
- Tarefa longa (planner + implementers) ou que demora: `bash bin/kuru worktree create <id>` e trabalhe SÓ lá (branch `kuru/<id>`, nasce do último commit; o briefing leva `--workdir`). Você commita lá; quem mescla é o usuário (ou você, se ele pedir). Terminou: `bash bin/kuru worktree remove <id>` só depois de mesclado.
- Na árvore principal nunca `git stash`, `reset`, `checkout --`, `clean`, `add -A` nem `commit -a`: `git add` só dos seus caminhos.
- O hook de fim de tarefa confere o worktree ativo, não a árvore principal. O Cursor não roda hook nem subagents deste kit.

## Regras para quem codifica (entram por extenso no briefing de qualquer agente)
- Siga o estilo do código ao redor: nomes, idioma e densidade de comentários do arquivo. Comentários, mensagens e documentação em português, a menos que o arquivo já use outro idioma.
- Faça a menor mudança que cumpre a tarefa. Não refatore nem renomeie o que não foi pedido.
- Se o projeto tem testes, escreva ou atualize os testes junto e rode a suíte antes de terminar.
- Todo arquivo em `.claude/agents/` declara `model` no frontmatter.
- Em `TASKS.md`, só marque `[x]` com o comando e o resultado na mesma linha.
- O limite de 3 tentativas por tarefa não pode ser aumentado nem removido, em código, hook ou documentação.
- Arquivos de trabalho temporários (prompts, saídas) vão em `.kuru/` (ignorada pelo git), nunca em `.claude/`, que o Claude Code protege. `.claude/state/` é só dos scripts do kit; os worktrees de `kuru worktree` ficam em `.kuru/worktrees/`.
- Nunca grave chaves, tokens ou senhas em arquivo.
