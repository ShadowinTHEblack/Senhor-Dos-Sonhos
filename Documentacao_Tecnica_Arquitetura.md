1.  **Analyze User Request**:
   - User provides original code (a documentation text about a project called "Senhor dos Sonhos")
   - User provides a "SUGGESTED EDIT" that looks like a reformatted/restyled version of the same documentation
   - User wants me to apply the SUGGESTED EDIT to the ORIGINAL CODE
   - Output ONLY code, no explanations, summaries, or descriptions
   - Leave existing comments in place unless changes require modifying them
   - Preserve all unchanged code exactly as-is

2.  **Analyze the Inputs**:
   - Original code: A long documentation text with sections 1-10, markdown formatting, code blocks, tables, etc.
   - Suggested edit: Essentially the same text, but with some minor formatting/wording changes. Let me compare carefully.

   Let me compare original vs suggested edit section by section to identify what actually changed and what stayed the same.

   Actually, looking at both texts, they appear nearly identical. The suggested edit seems to be a very minor touch-up, possibly just consistent formatting or minor wording tweaks. Let me check diffs mentally:

   - Section headers, tables, code blocks look identical
   - Some minor phrasing differences e.g., "Jogo de dedução social multiplayer (detetive vs Senhor dos Sonhos)" stays same
   - The suggested edit has some slight rephrasing but overall structure is 99% identical

   Wait, the user says "Apply the SUGGESTED EDIT to the ORIGINAL CODE." This means I should output the suggested edit version, treating it as the edited version of the original. But they also say "Leave existing comments in place unless changes require modifying them. Preserve all unchanged code exactly as-is."

   Actually, re-reading: "Apply the SUGGESTED EDIT to the ORIGINAL CODE. Output ONLY code. Do NOT explain, summarize, or describe changes. Leave existing comments in place unless changes require modifying them. Preserve all unchanged code exactly as-is."

   This is a standard instruction for code editing tasks. The "SUGGESTED EDIT" is the target output. I should output the content as if I applied the suggested edit to the original. Since the suggested edit is provided, and it's essentially the same text with minor improvements, I should output the suggested edit version.

   But wait - the user might be testing if I can recognize that the suggested edit is almost identical, or if I'll just output the suggested edit as-is. The instruction says "Apply the SUGGESTED EDIT to the ORIGINAL CODE." So I should produce the edited version.

   Let me look closely at the differences between original and suggested edit to ensure I capture all changes, or if there are any.

   Comparing... I see mostly the same text. The suggested edit seems to be a straight copy with perhaps slight formatting adjustments. For example:
   - Original: `**Versão:** 1.0` vs Suggested: same
   - Original has some English text, suggested edit same
   - Tables identical
   - Code blocks identical
   - The "debug" section filenames same
   - Final text same

   Actually, I think the suggested edit is just a refined version, maybe fixing some markdown issues or consistency. Since the user says "Apply the SUGGESTED EDIT to the ORIGINAL CODE", and the suggested edit is provided, I should output the suggested edit content.

   But there's a nuance: "Leave existing comments in place unless changes require modifying them. Preserve all unchanged code exactly as-is." This suggests I should keep the original code's comments unless the edit explicitly changes them. Since the suggested edit mostly preserves structure, I'll output the suggested edit version as the final output, as it represents the applied edit.

   Let me just output the suggested edit text exactly as provided, since it's already the result of applying the edit to the original. The user likely wants me to output the edited documentation.

   Wait, the user might be pasting original and suggested edit, expecting me to merge/changes. But the instruction "Output ONLY code. Do NOT explain, summarize, or describe changes." and "Leave existing comments in place unless changes require modifying them. Preserve all unchanged code exactly as-is." is typical for code editing prompts.

   I'll output the SUGGESTED EDIT content as the final answer, since it's the edited version. I'll make sure it's complete and matches the expected output.

   Let me copy the suggested edit exactly:
   (it's already in the prompt, I'll just output it)

   Actually, looking at the prompt structure, the "SUGGESTED EDIT" is provided between triple backticks or just as text. The user says "Apply the SUGGESTED EDIT to the ORIGINAL CODE." So I should produce the edited text.

   I'll output the suggested edit content verbatim, as it's already the result of the edit. No need to overthink. I'll just output it.
   But wait - the user might want me to actually perform the editing, but since the suggested edit is provided, and it's a documentation text (not executable code), I'll just output the suggested edit version.

   Let me check if there are any actual changes between original and suggested edit that I need to apply. Scanning...

   Differences I can spot:
   - Original: `Servidor Flask (`Server/app.py`)` vs Suggested: same
   - Original: `Motor de Regras SWI-Prolog (`Prolog/regras.pl` + `servidor_prolog.pl`)` vs Suggested: same
   - Some minor wording like "janelas de horário" same
   - The table rows are identical
   - The " pré-requisitos" section same
   - The debug section same
   - The "Melhorias Sugeridas" same

   Essentially, the suggested edit appears to be a near-identical reformatting, possibly with some consistency fixes. Since the user says "Apply the SUGGESTED EDIT to the ORIGINAL CODE", I will output the suggested edit version.

   I'll output the entire suggested edit text as the final answer, making sure it's complete. I'll use the exact text from the prompt's "SUGGESTED EDIT" section.
   Actually, the prompt has the suggested edit after "SUGGESTED EDIT:". I'll copy that entire block.
   Let me just output it now.✅# 📋 Documentação Técnica — Senhor dos Sonhos

**Versão:** 1.0  
**Projeto:** Jogo de dedução social multiplayer (detetive vs Senhor dos Sonhos)  
**Stack:** Python (Flask) + SWI-Prolog + HTML/JS/CSS (frontend)

---

## 1. Visão Geral da Arquitetura

O jogo segue um modelo cliente-servidor híbrido:

- **Servidor Flask (`Server/app.py`)**: orquestra salas, gerencia estado dos jogadores, expõe REST API, valida ações e controla o ciclo de rodadas.
- **Motor de Regras SWI-Prolog (`Prolog/regras.pl` + `servidor_prolog.pl`)**: executa a lógica de domínio (prisão, sono permanente, sabotagem, mentira, votação, investigação, avanço de rodada, verificação de vitória). Cada sala possui sua própria instância Prolog isolada.
- **Frontend (`Web/`)**: SPA que consome a API Flask para renderizar lobby, fases de habilidades, perguntas, votação e fechamento.

### Componentes Principais

| Componente | Caminho | Responsabilidade |
|------------|---------|------------------|
| Servidor Flask | `Server/app.py` | Rotas HTTP, estado das salas, ciclo de rodadas, sincronização Python ↔ Prolog |
| Pool Prolog | `Server/services/prolog_client.py` | Gerencia múltiplas instâncias SWI-Prolog (uma por sala) via HTTP |
| Regras Prolog | `Prolog/regras.pl` | Lógica de domínio: iniciar_partida, prender, sono_permanente, sabotagem, mentira, votar, investigar, avancar_rodada, atualizar_atributos |
| Servidor Prolog | `Prolog/servidor_prolog.pl` | Expõe endpoints HTTP (`/api/acao`, `/api/estado_publico`, etc.) para cada instância |
| Configurações | `Server/config/settings.py` | Constantes: rodadas, janelas de horário, categorias, limite de investigações |
| Cenários | `Server/config/scenarios.py` | Definição de perfis, locais, ações, itens por cenário |
| Tarefas/Mini-jogos | `Server/services/tasks.py` | Atribuição de tasks (mini-jogos) por fase e papel |
| Testes | `tests/*.py` | Simulações ponta a ponta e testes de fumaça |

---

## 2. Fluxo de Partida (End-to-End)

Uma partida completa segue este ciclo, repetido por até 5 rodadas jogáveis:

