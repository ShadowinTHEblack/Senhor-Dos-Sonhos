# Senhor dos Sonhos — estrutura reorganizada

## Estrutura

```text
SenhorDosSonhos/
├── Prolog/
│   ├── servidor_prolog.pl
│   ├── regras.pl
│   └── Cenarios/
│       └── cenario_escola.pl
├── Server/
│   ├── app.py
│   ├── requirements.txt
│   ├── config/
│   │   ├── settings.py
│   │   └── scenarios.py
│   └── services/
│       ├── prolog_client.py
│       └── tasks.py
├── Web/
│   ├── index.html
│   ├── jogador.html
│   ├── mestre.html
│   ├── assets/
│   │   ├── css/
│   │   └── js/
│   └── img/
├── tasks.py                 # compatibilidade com importações antigas
└── README.md
```

## Requisitos

- Python 3.10 ou superior
- SWI-Prolog instalado e disponível no PATH como `swipl`
- Navegador moderno

## Instalação

No terminal, na pasta `Server`:

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Abra `http://localhost:5000`.

## Isolamento das salas

Cada sala iniciada recebe seu próprio processo/porta SWI-Prolog. Isso evita que `limpar_estado/0` de uma partida apague o estado de outra. O processo é iniciado quando o Mestre inicia a sala; salas ainda no lobby não consomem instância Prolog.

## O que foi reorganizado

- Os três HTMLs foram preservados e tiveram CSS e JavaScript extraídos para arquivos separados.
- A comunicação HTTP com SWI-Prolog foi isolada em `Server/services/prolog_client.py`.
- Os minigames/tarefas ficam em `Server/services/tasks.py`.
- A configuração inicial do cenário Escola está documentada em `Server/config/scenarios.py`.
- Os arquivos Prolog foram movidos para `Prolog/` e o cenário para `Prolog/Cenarios/`.
- O avanço do motor Prolog foi alinhado às quatro rodadas jogáveis e à quinta rodada de amanhecer.
- A votação agora detém o alvo (não o coloca em sono permanente), valida eleitores/targets ativos e mantém custódia única.
- A investigação está limitada a uma por rodada e duas por partida.

## Limites conhecidos desta entrega

- O cenário Escola é o único com perfis, mapa, eventos e minigames completos. Hospital e Mansão continuam como expansão futura; não foram preenchidos com conteúdo inventado.
- A persistência em banco/arquivo e recuperação de partidas após reiniciar o Flask ainda não foram adicionadas.
- A autenticação de ações continua baseada no fluxo de sessão/token já existente no frontend; antes de publicar na internet, é necessário endurecer autenticação/autorização de cada ação no servidor.
- As instâncias Prolog são isoladas por processo, mas ainda precisam de política de encerramento/limpeza para salas antigas em partidas longas.

## Importante

O conteúdo dos arquivos originais foi preservado sempre que possível. Esta é uma reorganização funcional inicial, não uma certificação de produção. Faça primeiro um teste local com cinco abas/dispositivos antes de hospedar publicamente.
