# Senhor dos Sonhos

Jogo multiplayer de dedução social em tempo real, inspirado em dinâmicas de mistério e investigação, construído com **SWI-Prolog** (motor lógico e validação de verdades), **Python / Flask** (orquestração de salas, API e minigames) e **HTML/CSS/JavaScript** puro.

---

## Sobre o Jogo

Em uma noite de mistério, um grupo de personagens fica preso em um local isolado após a vítima principal cair em um sono inexplicável cercada por poeira dourada. Entre os presentes, esconde-se o **Senhor dos Sonhos**, enquanto os demais tentam sobreviver até o amanhecer (**07:00**) e descobrir a identidade do culpado antes que todos sejam colocados para dormir.

Cada jogador recebe secretamente uma **carta de personagem** (com visual dinâmico adaptado ao gênero escolhido no lobby) contendo **4 atributos verdadeiros**:
- **Profissão**
- **Local**
- **Ação**
- **Item**

---

## Como Funciona Cada Papel

### 🌙 Senhor dos Sonhos (O Vilão)
- **Objetivo:** Colocar os demais jogadores em sono profundo ou sobreviver oculto até o final da 5ª rodada (amanhecer às **07:00**).
- **Habilidades e Mecânicas:**
  - **Colocar para Dormir / Sabotar:** Na fase de habilidades, pode agir contra um alvo ou optar por pular a ação na rodada.
  - **Mentira Estratégica:** Na fase de perguntas do Mestre, precisa responder normalmente junto com os outros jogadores, podendo afirmar a verdade ou **mentir** sobre seu atributo (1x por resposta) para despistar o grupo.
  - **Disfarce em Tarefas:** Recebe minigames normalmente nos intervalos das rodadas (após agir na fase de habilidades e durante a fase de fechamento) para não levantar suspeitas por ociosidade.

### 🔍 Detetive (O Investigador)
- **Objetivo:** Identificar o Senhor dos Sonhos e coordenar a detenção correta antes do amanhecer.
- **Habilidades e Mecânicas:**
  - **Investigação de Atributo:** Pode investigar um jogador suspeito para verificar a veracidade de informações (limitado a **1 investigação por rodada** e **2 por partida**).
  - **Decisão de Fechamento:** Conduz a etapa final da rodada junto ao veredito do grupo.
  - **Tarefas:** Participa dos minigames temáticos do cenário para ajudar a manter a estabilidade do local.

### 💭 Sonhador (Os Inocentes)
- **Objetivo:** Sobreviver até as **07:00**, cumprir tarefas e cruzar depoimentos para desmascarar o Senhor dos Sonhos.
- **Habilidades e Mecânicas:**
  - **Depoimento Sincero:** Na fase de perguntas do Mestre, responde com base nos atributos reais da sua carta.
  - **Minigames:** Executa tarefas interativas vinculadas aos locais do cenário durante as fases de ação.
  - **Dedução e Voto:** Analisa contradições entre os relatos dos jogadores e os eventos da noite para votar em quem deve ser detido.

---

## Como Jogar (Fluxo da Partida)

1. **Criação da Sala (Mestre):**
   - O Mestre acessa a tela inicial, escolhe o **cenário** e cria a sala.
   - Um link de convite é gerado e compartilhado com os participantes (mínimo de 5 jogadores).
2. **Entrada dos Jogadores:**
   - Cada participante entra pelo link, informa seu nome, escolhe o gênero da carta e aguarda o início.
3. **Ciclo das Rodadas (Das 20:00 às 07:00):**
   - **Prólogo e Eventos:** O Mestre narra o acontecimento da rodada e revela a categoria de atributo que será questionada.
   - **Fase de Habilidades e Tarefas:** O Senhor dos Sonhos decide sua ação secreta enquanto os jogadores realizam minigames nos painéis individuais.
   - **Fase de Perguntas (Ordem do Mestre):** Todos os jogadores ativos (incluindo o Senhor dos Sonhos) respondem sobre o atributo sorteado na rodada.
   - **Votação e Custódia:** O grupo debate e vota em um suspeito. O mais votado é **detido** (custódia única, sem eliminação permanente imediata).
   - **Fechamento e Amanhecer:** A partida segue em suspense até o fim da **5ª rodada (07:00)**, momento em que o desfecho final e a vitória dos Sonhadores ou do Senhor dos Sonhos são revelados.

---

## Cenários Disponíveis

- **Escola:** O clássico mistério noturno nos corredores, laboratórios e biblioteca do colégio.
- **Observatório Astronômico:** Uma expedição científica isolada no topo da serra durante um eclipse lunar, com atributos e minigames ligados à cúpula, telescópios e torre de rádio.
- **Museu de Antiguidades:** Um turno da madrugada com portas blindadas travadas, envolvendo galerias históricas, restauração e cofre subterrâneo.

---

## Estrutura do Projeto

```text
Senhor-Dos-Sonhos/
├── Prolog/
│   ├── servidor_prolog.pl
│   ├── regras.pl
│   └── Cenarios/
│       ├── cenario_escola.pl
│       ├── cenario_observatorio.pl
│       └── cenario_museu.pl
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
├── tests/
│   ├── test_10_simulacoes.py
│   ├── test_frontend_e2e.py
│   └── test_http_simulacoes.py
└── README.md
