# Regras do Projeto — Senhor dos Sonhos

## Ambiente (Fedora Linux)
- Python 3 + Flask (`Server/app.py`) e SWI-Prolog (`swipl`, servidor em `Prolog/servidor_prolog.pl`, regras em `Prolog/regras.pl`).
- Frontend desacoplado em `Web/` (`index.html`, `mestre.html`, `jogador.html` e `Web/assets/js/`).

## Regras de Edição e Execução
1. **Integridade de Código:** Sempre valide qualquer alteração em arquivos `.py` rodando `python3 -m py_compile Server/app.py` (ou no arquivo alterado).
2. **Sem Processos Zumbis:** Todo script de teste que iniciar processos `swipl` ou servidores Flask deve usar `try/finally` e encerrar todos os subprocessos ao final (`pkill -f servidor_prolog.pl` se necessário).
3. **Fonte da Verdade:** O Prolog controla `status` (`ativo`, `preso`, `morto_sono_eterno`), rodadas e histórico público. O endpoint `/api/sala/<id>/estado` oculta papéis por segurança; testes automatizados que precisem inspecionar papéis iniciais devem consultar `SALAS[sala_id]` no módulo `app`.
4. **Autonomia:** Ao encontrar um erro em testes, diagnostique a causa raiz, corrija o código, recompile e reexecute o teste até atingir 100% de aprovação antes de responder.
