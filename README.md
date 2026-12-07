# Senhor dos Sonhos

> Um jogo de dedução social e sobrevivência onírica para 5 jogadores + 1 Mestre, rodando em Python (Flask), SWI-Prolog e frontend vanilla JS.

---

## 1. Sobre o Jogo

**Senhor dos Sonhos** é uma partida de dedução social ambientada em um sonho coletivo que dura a noite inteira — das **19:00 até o amanhecer às 07:00** (5 rodadas jogáveis). O grupo precisa descobrir quem é o **Senhor dos Sonhos** antes que ele domine todos os sonhadores.

### Objetivo
- **Sonhadores + Detetive**: identificar e deter o Senhor dos Sonhos (votando nele ou prendendo-o) e sobreviver até o amanhecer (após a 5ª rodada / 07:00).
- **Senhor dos Sonhos**: permanecer livre e ativo até as 07:00, eliminando sonhadores com suas habilidades.

### A Carta do Jogador (5 Atributos)
Cada participante recebe uma **carta** com 5 atributos fixos para a rodada (sorteados no início e atualizados a cada virada de rodada pelo Prolog):

| Atributo | Descrição |
|----------|-----------|
| **Localização** | Onde o personagem está no cenário (ex.: `biblioteca`, `cupula_principal`, `galeria_egipcia`). |
| **Ação** | O que o personagem está fazendo (ex.: `organizando_livros`, `calibrando_lentes`, `catalogando_pecas`). |
| **Horário** | Janela de tempo da rodada (ex.: `21:00`, `23:00`, `01:00`). |
| **Profissão** | O papel narrativo do personagem (ex.: `bibliotecario`, `astronomo`, `curador`). |
| **Item** | Objeto característico (ex.: `chave_mestra`, `lente_de_quartzo`, `lupa_de_joalheiro`). |

> **Visual dinâmico por gênero** — ao entrar na sala, o jogador escolhe **Masculino** ou **Feminino**. A ilustração da carta (frente/verso) muda automaticamente para a versão correspondente (`*_mulher.png` para feminino).

---

## 2. Como Funciona Cada Papel

### 🌙 Senhor dos Sonhos (1 por partida)
- **Fase de Habilidades**: pode usar **uma** das duas habilidades (cada uma **1× por partida**):
  - **Sono Permanente**: escolhe um alvo ativo → na virada da rodada, o alvo entra em `morto_sono_eterno` (eliminado) e o SD copia sua `localização`, `horário` e ganha o `item_especial_sd`.
  - **Sabotagem**: altera **um** atributo de outro jogador ativo (`localização`, `ação`, `horário` ou `item` — nunca `profissão`) para um valor válido da rodada. A sabotagem é revertida automaticamente na virada da rodada.
  - **Pular**: avança para a fase de perguntas sem usar habilidade.
- **Fase de Perguntas**: **obrigado a responder** como qualquer jogador ativo. Pode dizer a **verdade** (atributo real da carta) ou gastar a **Mentira (1×/partida)** para responder qualquer valor válido da categoria sorteada. Se mentir, o Mestre recebe aviso privado *"alguém mentiu nesta rodada!"* após todos responderem.
- **Tasks/Minigames (disfarce)**: recebe minigame **após agir na fase de habilidades** (enquanto os demais completam suas tasks) e **durante o fechamento** (enquanto o Detetive decide). Nunca durante "pergunta" ou "votação".
- **Vitória**: chega às 07:00 (após rodada 5) **livre e ativo** OU elimina todos os sonhadores ativos antes.

### 🕵️ Detetive (1 por partida)
- **Investigação (max 2/partida, 1/rodada)**: escolhe um alvo → recebe os **5 atributos atuais** daquele jogador na rodada. O alvo não pode ser investigado duas vezes.
- **Fechamento (após votação)**: decide o destino da custódia:
  - **Prender** um suspeito ativo (apenas quem não está preso).
  - **Libertar** o preso atual.
  - **Manter** a situação.
  - Se prender o SD → motivo `detetive` (vitória dos sonhadores no amanhecer se SD permanecer preso).
- **Tasks**: executa minigames nas fases de **habilidades** (enquanto SD age) e **fechamento** (enquanto decide).

### 💤 Sonhadores (3 por partida)
- **Respostas sinceras**: na fase de perguntas, **só podem responder com o atributo real** da sua carta (não têm Mentira).
- **Tasks/Minigames**: recebem minigame na fase de **habilidades** (ligado à sua `localização` via `minigames_por_local`) e no **fechamento**.
- **Votação**: votam para colocar alguém para dormir (maioria absoluta > 50% dos votos, vencendo abstenções e empates).
- **Dedução**: usam as respostas reveladas, investigações do Detetive e histórico para identificar o SD.

---

## 3. Como Jogar (Fluxo da Partida)

1. **Mestre cria a sala** (`/`)
   - Define nome, cenário (5 disponíveis), modo de votação (pública/secreta) e 5 jogadores (nome + gênero).
2. **Jogadores entram** (`/jogador?sala=ID&id=N`)
   - Cada um escolhe seu gênero (define a arte da carta) e confirma.
3. **Mestre inicia a partida** (`/mestre?sala=ID` → "Iniciar Partida")
   - Prolog sorteia papéis, atributos e gera o prólogo narrativo.
4. **Ciclo de cada rodada (1 a 5)**:

   | Fase | O que acontece |
   |------|----------------|
   | **Prólogo / Eventos** (início da rodada) | Mestre vê evento narrativo; SD vê alerta privado se houver. |
   | **Habilidades** | **SD** usa Sono/Sabotagem/Pular → **todos ativos** (incl. SD) recebem **task/minigame** enquanto aguardam. |
   | **Perguntas do Mestre** | Categoria sorteada (ex.: `ação`). **Todos ativos** (incl. SD) respondem. SD pode usar Mentira 1×. |
   | **Revelação** | Mestre abre → respostas ficam visíveis (modo pública) ou só para Mestre (secreta). Aviso se houve mentira. |
   | **Votação** | Todos ativos votam (maioria absoluta). Quem dorme vira `morto_sono_eterno`. Se SD dormir → **não encerra**; jogo continua até amanhecer. |
   | **Fechamento** | **Detetive** investiga (se tiver quota) e decide prisão/libertação/mantém. **Todos ativos** (exceto Detetive) recebem **task**. |
   | **Amanhecer / Virada** | Sabotagem revertida, Sono aplicado, nova rodada (horário avança). Na rodada 6 → **07:00** → verificação de vitória. |

5. **Condições de Vitória (apenas no amanhecer / após rodada 5)**
   - **Sonhadores + Detetive**: SD `preso` ou `morto_sono_eterno` às 07:00.
   - **Senhor dos Sonhos**: SD `ativo` e livre às 07:00 **OU** nenhum sonhador ativo restar antes.

---

## 4. Cenários Disponíveis

Os 5 cenários estão registrados em `Server/config/scenarios.py` (e têm módulos Prolog em `Prolog/Cenarios/`):

| ID | Nome Exibição | Item Especial do SD | Tema / Ambientação |
|----|---------------|---------------------|-------------------|
| `escola` | **Escola Noturna** | `pega_sonhos` | Biblioteca, laboratório, pátio, enfermaria — professores, zelador, enfermeiro. |
| `hospital` | **Hospital Central** | `ampola_onirica` | UTI, farmácia, centro cirúrgico — médico, farmacêutico, instrumentador. |
| `mansao` | **Mansão Blackwood** | `ampulheta_sombria` | Salão, adega, estufa, galeria — mordomo, sommelier, jardineiro, curador. |
| `observatorio` | **Observatório Astronômico** | `lente_de_quartzo` | Cúpula, telescópios, torre de rádio, mirante — astrônomo, engenheiro de rádio, meteorologista. |
| `museu` | **Museu de Antiguidades** | `lupa_de_joalheiro` | Galeria egípcia, cofre, salão de estátuas — curador, arqueólogo, historiador, vigia. |

> Cada cenário define: 5–6 locais, 5–6 profissões, 5–6 ações, 5–6 itens, perfis coerentes (`profissão + local + ação + item`), eventos de rodada progressivos (19:00 → 07:00) e minigames mapeados por local.

---

## 5. Estrutura do Projeto, Requisitos e Instalação

### Árvore de Diretórios (resumo)

```
Senhor-Dos-Sonhos/
├── Prolog/
│   ├── regras.pl                 # Regras centrais (partida, habilidades, vitória)
│   └── Cenarios/
│       ├── cenario_escola.pl
│       ├── cenario_hospital.pl
│       ├── cenario_mansao.pl
│       ├── cenario_observatorio.pl
│       └── cenario_museu.pl
├── Server/
│   ├── app.py                    # Flask + endpoints REST + orquestração
│   ├── config/
│   │   ├── scenarios.py          # 5 cenários completos (dados + perfis + minigames)
│   │   └── settings.py
│   └── services/
│       ├── prolog_client.py      # Pool de processos SWI-Prolog isolados por sala
│       └── tasks.py              # Catálogo de minigames + atribuição de tasks
├── Web/
│   ├── index.html                # Lobby (criar/entrar salas)
│   ├── mestre.html               # Tela do Mestre (estado, votos, histórico)
│   ├── jogador.html              # Carta do jogador + painéis dinâmicos
│   ├── assets/
│   │   ├── css/                  # Estilos (index, mestre, jogador)
│   │   ├── js/                   # index.js, mestre.js, jogador.js, minigames.js
│   │   └── img/                  # Cartas (versões masculino/feminino)
│   └── assets/img/               # card_*.png, card_*_mulher.png
├── tests/
│   ├── test_10_simulacoes.py     # 13 simulações E2E (Flask test_client + Prolog isolado)
│   └── test_frontend_e2e.py      # Playwright (6 abas reais: 1 Mestre + 5 jogadores)
└── AGENTS.md                     # Regras do projeto para agentes
```

### Requisitos
- **Python 3.10+** (testado no 3.11/3.12)
- **SWI-Prolog** (`swipl` no PATH) — usado via pool de processos isolados por sala
- **pip packages**: `flask`, `requests`, `pytest` (opcional), `playwright` (para teste E2E frontend)

### Instalação e Execução Local

```bash
# 1. Clone e entre no diretório
git clone https://github.com/seu-usuario/Senhor-Dos-Sonhos.git
cd Senhor-Dos-Sonhos

# 2. (Opcional) Virtualenv
python3 -m venv .venv && source .venv/bin/activate

# 3. Dependências Python
pip install -r requirements.txt  # ou: pip install flask requests

# 4. Playwright (apenas para test_frontend_e2e.py)
playwright install chromium

# 5. Suba o servidor
python3 Server/app.py
# → http://127.0.0.1:5000
```

### Jogando com Amigos em Outra Rede (4G / Wi-Fi diferente)

O servidor Flask roda em HTTP simples. Para expor via HTTPS público sem configurar firewall/port-forward:

**Opção A — `localhost.run` (mais simples, sem cadastro)**
```bash
# No terminal onde o Flask está rodando (porta 5000):
ssh -R 80:localhost:5000 nokey@localhost.run
# → URL pública https://xxxx.localhost.run
```

**Opção B — `cloudflared` (Cloudflare Tunnel)**
```bash
# Instale: https://developers.cloudflare.com/cloudflare-one/connections/connect-apps/install-and-setup/
cloudflared tunnel --url http://localhost:5000
# → URL pública https://xxxx.trycloudflare.com
```

> Compartilhe a URL gerada. Os amigos abrem no navegador, entram na sala e jogam normalmente. O WebSocket/long-polling do frontend funciona sobre HTTPS.

---

## 6. Arquitetura e Testes

### Isolamento de Processos SWI-Prolog (`Server/services/prolog_client.py`)
- Cada sala ganha **um processo `swipl` dedicado** (`PrologRoomPool`).
- O processo carrega `regras.pl` + o módulo do cenário (`cenario_<id>.pl`).
- Comunicação via **HTTP interno** (POST `/api/acao`, GET `/api/estado_publico`, POST `/api/estado_jogador`).
- Ao encerrar a sala (vitória, erro ou timeout), o processo Prolog é **finalizado e removido do pool** — sem zumbis.
- `prolog_client.py` gerencia: `start_room(sala_id)`, `post/get`, `close_room(sala_id)`, `close_all()`.

### Testes Automatizados (`tests/`)

| Arquivo | Descrição |
|---------|-----------|
| `test_10_simulacoes.py` | **13 simulações** ponta-a-ponta usando `Flask.test_client` + `PrologRoomPool` real. Cenários: vitória por votação, amanhecer, sono permanente, sabotagem, detetive (investigação+prisão), SD preso, conflito de alvo, empate/abstenção, bloqueio de presos/eliminados, fuzzing caótico, investigar preso, **observatorio**, **museu**. Roda em ~30s. |
| `test_frontend_e2e.py` | **Playwright (Chromium headless)** abre **6 abas reais** (1 Mestre + 5 jogadores). Verifica: cartas de gênero correto, painéis visíveis por fase/papeis (habilidades, tasks, perguntas, votação, fechamento), SD respondendo na fase de perguntas, tasks do SD após agir e no fechamento, nenhum erro de console/HTTP ≥ 400. |

**Executar todos os testes:**
```bash
# Backend + Prolog (13 simulações)
python3 tests/test_10_simulacoes.py

# Frontend E2E (6 abas Playwright)
python3 tests/test_frontend_e2e.py
```

> Ambos limpam processos `swipl` ao final (`try/finally` + `proc.terminate()` / `pool.close_all()`).

---

**Divirta-se nas noites oníricas!** 🌙✨