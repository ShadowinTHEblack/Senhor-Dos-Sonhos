const MinigameEngine = (() => {
  const RUNAS_SIMBOLOS = ["🔮", "📜", "🕯️", "🗝️", "🌙", "⚗️", "⏳", "✨"];
  const PARES_ICONES = ["🌙", "🕯️", "🗝️", "🔮"];
  const CORES_ECO = ["#38bdf8", "#a855f7", "#22c55e", "#facc15"];

  const state = {
    ativo: false,
    modo: "",
    salaId: "",
    jogadorId: 0,
    pontos: 0,
    combo: 0,
    recorde: 0,
    rafId: null,
    ultimoSync: 0,
    bursts: [],

    // calibrar / pulso
    cursor: 0.1,
    dir: 1,
    alvoCentro: 0.5,
    alvoLargura: 0.22,

    // poeira
    particulas: [],

    // runas
    runaAlvo: "🔮",
    tempoRuna: 1.0,

    // memoria
    cartasMemoria: [],
    viradasMemoria: [],
    bloqueioMemoria: false,

    // sequencia
    seqAlvo: [],
    seqUsuario: [],
    seqMostrando: false,
    seqIndiceHighlight: -1,

    // cifra
    cifraAlvos: [],
    cifraProximo: 1,

    // reflexo
    reflexoAlvo: null,

    // relogio_onirico
    relogioPonteiros: [],
    relogioSequencia: [],
    relogioIndice: 0,
    relogioTempo: 0,
    relogioMostrando: false,

    // alibi_fragmentado
    alibiPistas: [],
    alibiOrdem: [],
    alibiArrastando: null,
    alibiOffsetX: 0,
    alibiOffsetY: 0,

    // filtro_pesadelos
    filtroItens: [],
    filtroTempo: 0,
    filtroSpawnTimer: 0,
  };

  function el(id) {
    return document.getElementById(id);
  }

  function atualizarHud() {
    if (el("mgPontos")) el("mgPontos").innerText = state.pontos;
    if (el("mgCombo")) el("mgCombo").innerText = state.combo;
    if (el("mgRecorde")) el("mgRecorde").innerText = state.recorde;
  }

  function feedback(texto, cor) {
    const box = el("mgFlash");
    if (!box) return;
    box.innerText = texto;
    box.style.color = cor;
  }

  function adicionarBurst(x, y, cor) {
    for (let i = 0; i < 10; i++) {
      const ang = (Math.PI * 2 * i) / 10;
      state.bursts.push({
        x,
        y,
        vx: Math.cos(ang) * (1.5 + Math.random() * 2.5),
        vy: Math.sin(ang) * (1.5 + Math.random() * 2.5),
        vida: 1.0,
        cor,
      });
    }
  }

  function sincronizarPontos(forcar = false) {
    const agora = Date.now();
    if (!forcar && agora - state.ultimoSync < 2500) return;
    if (!state.salaId || !state.jogadorId) return;
    state.ultimoSync = agora;
    fetch(`/api/sala/${state.salaId}/concluir_task`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        jogador_id: state.jogadorId,
        pontos: state.recorde,
        combo: state.combo,
      }),
    }).catch(() => {});
  }

  function registrarAcerto(x, y, msg, bonus = 0) {
    state.combo += 1;
    const ganho = 10 + bonus + Math.min(state.combo * 2, 30);
    state.pontos += ganho;
    state.recorde = Math.max(state.recorde, state.pontos);
    atualizarHud();
    feedback(`${msg} (+${ganho} pts)`, "#4ade80");
    adicionarBurst(x, y, "#fde047");
    sincronizarPontos(false);
  }

  function registrarErro(x, y, msg) {
    state.combo = 0;
    atualizarHud();
    feedback(msg, "#f87171");
    adicionarBurst(x, y, "#ef4444");
  }

  // --- MODO: RUNAS ---
  function sortearNovaRuna() {
    const embaralhado = [...RUNAS_SIMBOLOS].sort(() => Math.random() - 0.5).slice(0, 4);
    state.runaAlvo = embaralhado[Math.floor(Math.random() * embaralhado.length)];
    state.tempoRuna = 1.0;
    const box = el("mgRunasBox");
    if (!box) return;
    box.innerHTML = embaralhado
      .map(sym => `<button type="button" class="mg-runa-btn" data-runa="${sym}">${sym}</button>`)
      .join("");
    box.querySelectorAll("button").forEach(btn => {
      btn.onclick = () => {
        if (!state.ativo || state.modo !== "runas") return;
        if (btn.dataset.runa === state.runaAlvo) {
          registrarAcerto(210, 85, "Selo alinhado!");
        } else {
          registrarErro(210, 85, "Símbolo incorreto!");
        }
        sortearNovaRuna();
      };
    });
  }

  // --- MODO: POEIRA ---
  function spawnParticulaPoeira() {
    const ehPesadelo = Math.random() < 0.25;
    state.particulas.push({
      x: 30 + Math.random() * 360,
      y: 25 + Math.random() * 120,
      vx: (Math.random() - 0.5) * 2.2,
      vy: (Math.random() - 0.5) * 1.8,
      r: ehPesadelo ? 14 : 16,
      pesadelo: ehPesadelo,
      pulso: Math.random() * Math.PI * 2,
    });
  }

  // --- MODO: MEMORIA ---
  function iniciarTabuleiroMemoria() {
    const deck = [...PARES_ICONES, ...PARES_ICONES].sort(() => Math.random() - 0.5);
    state.cartasMemoria = deck.map((simbolo, idx) => ({
      idx,
      simbolo,
      revelada: false,
      resolvida: false,
    }));
    state.viradasMemoria = [];
    state.bloqueioMemoria = false;
  }

  // --- MODO: SEQUENCIA ---
  function novaRodadaSequencia() {
    const len = Math.min(3 + Math.floor(state.combo / 2), 6);
    state.seqAlvo = Array.from({ length: len }, () => Math.floor(Math.random() * 4));
    state.seqUsuario = [];
    state.seqMostrando = true;
    state.seqIndiceHighlight = -1;

    let step = 0;
    const timer = setInterval(() => {
      if (!state.ativo || state.modo !== "sequencia") {
        clearInterval(timer);
        return;
      }
      if (step < state.seqAlvo.length) {
        state.seqIndiceHighlight = state.seqAlvo[step];
        setTimeout(() => { state.seqIndiceHighlight = -1; }, 320);
        step += 1;
      } else {
        clearInterval(timer);
        state.seqMostrando = false;
        state.seqIndiceHighlight = -1;
      }
    }, 550);
  }

  // --- MODO: CIFRA ---
  function iniciarCifra() {
    const nums = [1, 2, 3, 4, 5, 6].sort(() => Math.random() - 0.5);
    state.cifraProximo = 1;
    state.cifraAlvos = nums.map((num, idx) => {
      const col = idx % 3;
      const row = Math.floor(idx / 3);
      return {
        num,
        x: 90 + col * 120,
        y: 52 + row * 68,
        r: 22,
        feito: false,
      };
    });
  }

  // --- MODO: REFLEXO ---
  function spawnReflexo() {
    state.reflexoAlvo = {
      x: 45 + Math.random() * 330,
      y: 35 + Math.random() * 100,
      r: 22,
      vida: 1.0,
    };
  }

  // --- MODO: RELÓGIO ONÍRICO ---
  function iniciarRelogioOnirico() {
    const horarios = ["19:00", "21:00", "23:00", "01:00", "03:00", "05:00", "07:00"].sort(() => Math.random() - 0.5);
    state.relogioSequencia = horarios.slice(0, 4);
    state.relogioIndice = 0;
    state.relogioTempo = 3.0;
    state.relogioMostrando = true;
    state.relogioPonteiros = state.relogioSequencia.map((h, i) => ({
      horario: h,
      angulo: (i * 90) + Math.random() * 45 - 22.5,
      correto: false,
    }));
    setTimeout(() => { state.relogioMostrando = false; }, 3000);
  }

  // --- MODO: ÁLIBI FRAGMENTADO ---
  function iniciarAlibiFragmentado() {
    const pistas = [
      { texto: "📚 Livro caiu na biblioteca às 21:24", hora: "21:24", ordem: 1 },
      { texto: "🧪 Frasco quebrou no laboratório às 23:48", hora: "23:48", ordem: 2 },
      { texto: "👣 Passos no pátio às 02:12", hora: "02:12", ordem: 3 },
      { texto: "💡 Lanterna acesa na enfermaria às 04:36", hora: "04:36", ordem: 4 },
    ];
    state.alibiPistas = [...pistas].sort(() => Math.random() - 0.5);
    state.alibiOrdem = [];
    state.alibiArrastando = null;
  }

  // --- MODO: FILTRO DE PESADELOS ---
  function spawnFiltroItem() {
    const isSonho = Math.random() < 0.6;
    const simbolosSonho = ["✨", "🌟", "💫", "🌈", "☁️"];
    const simbolosPesadelo = ["👻", "💀", "🕷️", "🌪️", "🔥"];
    state.filtroItens.push({
      x: 30 + Math.random() * 360,
      y: -30,
      vx: (Math.random() - 0.5) * 2,
      vy: 1.5 + Math.random() * 1.5,
      r: 24,
      simbolo: isSonho ? simbolosSonho[Math.floor(Math.random() * simbolosSonho.length)] : simbolosPesadelo[Math.floor(Math.random() * simbolosPesadelo.length)],
      ehSonho: isSonho,
    });
  }
  function iniciarFiltroPesadelos() {
    state.filtroItens = [];
    state.filtroTempo = 30.0;
    state.filtroSpawnTimer = 0;
    for (let i = 0; i < 4; i++) spawnFiltroItem();
  }

  function acionarBotaoPrincipal() {
    if (!state.ativo) return;
    if (state.modo === "calibrar" || state.modo === "pulso") {
      const dist = Math.abs(state.cursor - state.alvoCentro);
      const cx = 40 + state.cursor * 340;
      if (dist <= state.alvoLargura / 2) {
        registrarAcerto(cx, 85, "Sincronia perfeita!");
        state.alvoCentro = 0.2 + Math.random() * 0.6;
      } else {
        registrarErro(cx, 85, "Fora da faixa! Tente novamente.");
      }
    }
  }

  function registrarEventosCanvas() {
    const canvas = el("mgCanvas");
    if (!canvas || canvas.dataset.bound === "1") return;
    canvas.dataset.bound = "1";

    const btnAcao = el("mgAcaoBtn");
    if (btnAcao) btnAcao.onclick = acionarBotaoPrincipal;

    canvas.addEventListener("pointerdown", (ev) => {
      if (!state.ativo) return;
      const rect = canvas.getBoundingClientRect();
      const mx = (ev.clientX - rect.left) * (420 / rect.width);
      const my = (ev.clientY - rect.top) * (170 / rect.height);

      if (state.modo === "calibrar" || state.modo === "pulso") {
        acionarBotaoPrincipal();
        return;
      }

      if (state.modo === "poeira") {
        for (let i = state.particulas.length - 1; i >= 0; i--) {
          const p = state.particulas[i];
          if (Math.hypot(mx - p.x, my - p.y) <= p.r + 10) {
            state.particulas.splice(i, 1);
            spawnParticulaPoeira();
            if (p.pesadelo) registrarErro(p.x, p.y, "Sombra do pesadelo!");
            else registrarAcerto(p.x, p.y, "Essência coletada!");
            return;
          }
        }
      }

      if (state.modo === "memoria" && !state.bloqueioMemoria) {
        const col = Math.floor((mx - 30) / 92);
        const row = Math.floor((my - 15) / 72);
        if (col >= 0 && col < 4 && row >= 0 && row < 2) {
          const idx = row * 4 + col;
          const carta = state.cartasMemoria[idx];
          if (carta && !carta.revelada && !carta.resolvida) {
            carta.revelada = true;
            state.viradasMemoria.push(carta);
            if (state.viradasMemoria.length === 2) {
              const [c1, c2] = state.viradasMemoria;
              if (c1.simbolo === c2.simbolo) {
                c1.resolvida = true;
                c2.resolvida = true;
                state.viradasMemoria = [];
                registrarAcerto(mx, my, "Par encontrado!");
                if (state.cartasMemoria.every(c => c.resolvida)) {
                  setTimeout(iniciarTabuleiroMemoria, 500);
                }
              } else {
                state.bloqueioMemoria = true;
                registrarErro(mx, my, "Cartas diferentes!");
                setTimeout(() => {
                  c1.revelada = false;
                  c2.revelada = false;
                  state.viradasMemoria = [];
                  state.bloqueioMemoria = false;
                }, 650);
              }
            }
          }
        }
      }

      if (state.modo === "sequencia" && !state.seqMostrando) {
        for (let i = 0; i < 4; i++) {
          const bx = 65 + i * 95;
          const by = 92;
          if (Math.hypot(mx - bx, my - by) <= 32) {
            state.seqIndiceHighlight = i;
            setTimeout(() => { state.seqIndiceHighlight = -1; }, 180);
            const esperado = state.seqAlvo[state.seqUsuario.length];
            if (i === esperado) {
              state.seqUsuario.push(i);
              if (state.seqUsuario.length === state.seqAlvo.length) {
                registrarAcerto(bx, by, "Sequência completa!", 10);
                setTimeout(novaRodadaSequencia, 450);
              }
            } else {
              registrarErro(bx, by, "Ordem incorreta!");
              setTimeout(novaRodadaSequencia, 550);
            }
            return;
          }
        }
      }

      if (state.modo === "cifra") {
        for (const item of state.cifraAlvos) {
          if (!item.feito && Math.hypot(mx - item.x, my - item.y) <= item.r + 6) {
            if (item.num === state.cifraProximo) {
              item.feito = true;
              state.cifraProximo += 1;
              registrarAcerto(item.x, item.y, `Nó ${item.num} destravado!`);
              if (state.cifraProximo > 6) setTimeout(iniciarCifra, 400);
            } else {
              registrarErro(item.x, item.y, `Clique no número ${state.cifraProximo}!`);
            }
            return;
          }
        }
      }

      if (state.modo === "reflexo" && state.reflexoAlvo) {
        const a = state.reflexoAlvo;
        if (Math.hypot(mx - a.x, my - a.y) <= a.r + 8) {
          registrarAcerto(a.x, a.y, "Reflexo rápido!");
          spawnReflexo();
        }
      }

      // --- MODO: RELÓGIO ONÍRICO ---
      if (state.modo === "relogio_onirico" && !state.relogioMostrando) {
        for (let i = 0; i < state.relogioPonteiros.length; i++) {
          const p = state.relogioPonteiros[i];
          const cx = 210;
          const cy = 85;
          const dist = Math.hypot(mx - cx, my - cy);
          if (dist <= 60 && dist >= 25) {
            // Verificar se clicou no ângulo correto (aproximadamente)
            const angulo = Math.atan2(my - cy, mx - cx);
            const diff = Math.abs(angulo - p.angulo);
            if (diff < 0.3 || Math.abs(diff - Math.PI * 2) < 0.3) {
              if (!p.correto) {
                p.correto = true;
                state.relogioIndice++;
                registrarAcerto(cx, cy, `Ponteiro ${state.relogioIndice}/4 alinhado!`);
                if (state.relogioIndice >= state.relogioPonteiros.length) {
                  registrarAcerto(210, 85, "Relógio decifrado!", 20);
                  setTimeout(iniciarRelogioOnirico, 800);
                }
              }
            }
          }
        }
      }

      // --- MODO: ÁLIBI FRAGMENTADO ---
      if (state.modo === "alibl_fragmentado") {
        for (let i = 0; i < state.alibiPistas.length; i++) {
          const p = state.alibiPistas[i];
          const px = 40 + (i % 2) * 180;
          const py = 40 + Math.floor(i / 2) * 60;
          if (mx >= px && mx <= px + 160 && my >= py && my <= py + 45) {
            state.alibiArrastando = { idx: i, offsetX: mx - px, offsetY: my - py };
            return;
          }
        }
      }

      // --- MODO: FILTRO DE PESADELOS ---
      if (state.modo === "filtro_pesadelos") {
        for (let i = state.filtroItens.length - 1; i >= 0; i--) {
          const item = state.filtroItens[i];
          if (Math.hypot(mx - item.x, my - item.y) <= item.r + 8) {
            state.filtroItens.splice(i, 1);
            spawnFiltroItem();
            if (item.ehSonho) {
              registrarAcerto(item.x, item.y, `Sonho lúcido ${item.simbolo} capturado!`);
            } else {
              registrarErro(item.x, item.y, `Pesadelo ${item.simbolo} tocou você!`);
            }
            return;
          }
        }
      }

    }); // fecha pointerdown

    // pointermove para arrastar pistas no álibi fragmentado
    canvas.addEventListener("pointermove", (ev) => {
      if (!state.ativo || state.modo !== "alibl_fragmentado" || !state.alibiArrastando) return;
      const rect = canvas.getBoundingClientRect();
      const mx = (ev.clientX - rect.left) * (420 / rect.width);
      const my = (ev.clientY - rect.top) * (170 / rect.height);
      state.alibiArrastando.offsetX = mx - (40 + (state.alibiArrastando.idx % 2) * 180);
      state.alibiArrastando.offsetY = my - (40 + Math.floor(state.alibiArrastando.idx / 2) * 60);
    });

    // pointerup para soltar pistas no álibi fragmentado
    canvas.addEventListener("pointerup", (ev) => {
      if (!state.ativo || state.modo !== "alibl_fragmentado" || !state.alibiArrastando) return;
      const rect = canvas.getBoundingClientRect();
      const mx = (ev.clientX - rect.left) * (420 / rect.width);
      const my = (ev.clientY - rect.top) * (170 / rect.height);

      const idx = state.alibiArrastando.idx;
      const pista = state.alibiPistas[idx];
      const dropped = false;

      // Verificar se soltou em algum slot
      for (let slot = 0; slot < 4; slot++) {
        const sx = 40 + (slot % 2) * 180;
        const sy = 40 + Math.floor(slot / 2) * 60;
        if (mx >= sx && mx <= sx + 160 && my >= sy && my <= sy + 45) {
          state.alibiOrdem[slot] = idx;
          break;
        }
      }

      state.alibiArrastando = null;
    });

  }

  function loop() {
    if (!state.ativo) {
      state.rafId = null;
      return;
    }
    const canvas = el("mgCanvas");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    ctx.clearRect(0, 0, 420, 170);

    // Fundo estrelado sutil
    ctx.fillStyle = "rgba(192, 132, 252, 0.14)";
    for (let i = 0; i < 12; i++) {
      const sx = ((i * 73 + Date.now() * 0.01) % 420);
      const sy = ((i * 41) % 170);
      ctx.beginPath();
      ctx.arc(sx, sy, 1.5, 0, Math.PI * 2);
      ctx.fill();
    }

    const vel = 0.012 + Math.min(state.combo * 0.0012, 0.018);

    if (state.modo === "calibrar" || state.modo === "pulso") {
      state.cursor += state.dir * vel;
      if (state.cursor >= 1) { state.cursor = 1; state.dir = -1; }
      if (state.cursor <= 0) { state.cursor = 0; state.dir = 1; }

      const barX = 40, barY = 72, barW = 340, barH = 26;
      ctx.fillStyle = "#0f172a";
      ctx.strokeStyle = "#475569";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.roundRect(barX, barY, barW, barH, 12);
      ctx.fill();
      ctx.stroke();

      const zW = barW * state.alvoLargura;
      const zX = barX + (barW * state.alvoCentro) - zW / 2;
      ctx.fillStyle = state.modo === "pulso" ? "rgba(56, 189, 248, 0.55)" : "rgba(34, 197, 94, 0.55)";
      ctx.fillRect(zX, barY + 2, zW, barH - 4);

      const px = barX + state.cursor * barW;
      ctx.fillStyle = "#fde047";
      ctx.fillRect(px - 3, barY - 6, 6, barH + 12);
    } else if (state.modo === "runas") {
      state.tempoRuna -= 0.004 + Math.min(state.combo * 0.0004, 0.006);
      if (state.tempoRuna <= 0) {
        state.combo = 0;
        atualizarHud();
        sortearNovaRuna();
      }
      ctx.fillStyle = "#e9d5ff";
      ctx.font = "bold 14px system-ui";
      ctx.textAlign = "center";
      ctx.fillText("TOQUE NO SÍMBOLO CORRESPONDENTE:", 210, 32);
      ctx.font = "54px system-ui";
      ctx.fillText(state.runaAlvo, 210, 96);

      ctx.fillStyle = "#1e293b";
      ctx.fillRect(70, 125, 280, 12);
      ctx.fillStyle = state.tempoRuna > 0.35 ? "#a855f7" : "#ef4444";
      ctx.fillRect(70, 125, 280 * Math.max(0, state.tempoRuna), 12);
    } else if (state.modo === "poeira") {
      state.particulas.forEach(p => {
        p.x += p.vx;
        p.y += p.vy;
        p.pulso += 0.08;
        if (p.x < 22 || p.x > 398) p.vx *= -1;
        if (p.y < 22 || p.y > 148) p.vy *= -1;
        const raio = p.r + Math.sin(p.pulso) * 2.5;
        ctx.beginPath();
        ctx.arc(p.x, p.y, raio, 0, Math.PI * 2);
        ctx.fillStyle = p.pesadelo ? "rgba(239, 68, 68, 0.85)" : "rgba(250, 204, 21, 0.9)";
        ctx.fill();
      });
    } else if (state.modo === "memoria") {
      state.cartasMemoria.forEach((c, idx) => {
        const col = idx % 4;
        const row = Math.floor(idx / 4);
        const x = 30 + col * 92;
        const y = 15 + row * 72;
        ctx.fillStyle = c.resolvida ? "rgba(34, 197, 94, 0.25)" : (c.revelada ? "#312e81" : "#1e293b");
        ctx.strokeStyle = c.resolvida ? "#4ade80" : "#6366f1";
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.roundRect(x, y, 80, 62, 10);
        ctx.fill();
        ctx.stroke();

        ctx.font = "28px system-ui";
        ctx.textAlign = "center";
        ctx.fillStyle = "#f8fafc";
        ctx.fillText(c.revelada || c.resolvida ? c.simbolo : "❓", x + 40, y + 41);
      });
    } else if (state.modo === "sequencia") {
      ctx.fillStyle = "#e9d5ff";
      ctx.font = "bold 13px system-ui";
      ctx.textAlign = "center";
      ctx.fillText(state.seqMostrando ? "OBSERVE A SEQUÊNCIA..." : "SUA VEZ! REPITA A ORDEM:", 210, 28);

      for (let i = 0; i < 4; i++) {
        const bx = 65 + i * 95;
        const by = 92;
        const ativo = state.seqIndiceHighlight === i;
        ctx.beginPath();
        ctx.arc(bx, by, ativo ? 34 : 28, 0, Math.PI * 2);
        ctx.fillStyle = ativo ? CORES_ECO[i] : "rgba(30, 41, 59, 0.9)";
        ctx.fill();
        ctx.strokeStyle = CORES_ECO[i];
        ctx.lineWidth = 3;
        ctx.stroke();
      }
    } else if (state.modo === "cifra") {
      state.cifraAlvos.forEach(item => {
        ctx.beginPath();
        ctx.arc(item.x, item.y, item.r, 0, Math.PI * 2);
        ctx.fillStyle = item.feito ? "rgba(34, 197, 94, 0.35)" : "#1e1b4b";
        ctx.fill();
        ctx.strokeStyle = item.feito ? "#4ade80" : "#a855f7";
        ctx.lineWidth = 2.5;
        ctx.stroke();

        ctx.fillStyle = "#f8fafc";
        ctx.font = "bold 18px system-ui";
        ctx.textAlign = "center";
        ctx.fillText(String(item.num), item.x, item.y + 6);
      });
    } else if (state.modo === "reflexo" && state.reflexoAlvo) {
      const a = state.reflexoAlvo;
      a.vida -= 0.008 + Math.min(state.combo * 0.0008, 0.01);
      if (a.vida <= 0) {
        registrarErro(a.x, a.y, "Alvo escapou!");
        spawnReflexo();
      } else {
        ctx.beginPath();
        ctx.arc(a.x, a.y, a.r * a.vida + 6, 0, Math.PI * 2);
        ctx.fillStyle = "rgba(250, 204, 21, 0.85)";
        ctx.fill();
        ctx.strokeStyle = "#fef08a";
        ctx.lineWidth = 2;
        ctx.stroke();
      }
    } else if (state.modo === "relogio_onirico") {
      // Atualizar timer
      if (state.relogioMostrando) {
        state.relogioTempo -= 0.016;
        if (state.relogioTempo <= 0) state.relogioMostrando = false;
      }
      state.relogioTempo -= 0.016;
      if (state.relogioTempo <= 0 && state.relogioIndice < state.relogioPonteiros.length) {
        registrarErro(210, 85, "Tempo esgotado!");
        setTimeout(iniciarRelogioOnirico, 800);
      }

      // Desenhar relógio
      ctx.fillStyle = "#e9d5ff";
      ctx.font = "bold 14px system-ui";
      ctx.textAlign = "center";
      ctx.fillText(state.relogioMostrando ? "MEMORIZE A ORDEM DOS PONTEIROS:" : `TOQUE NO PONTEIRO ${state.relogioIndice + 1}: ${state.relogioPonteiros[state.relogioIndice]?.horario || ""}`, 210, 28);

      // Desenhar relógio central
      const cx = 210, cy = 85, raio = 55;
      ctx.beginPath();
      ctx.arc(cx, cy, raio, 0, Math.PI * 2);
      ctx.fillStyle = "rgba(30, 41, 59, 0.5)";
      ctx.fill();
      ctx.strokeStyle = "#a855f7";
      ctx.lineWidth = 3;
      ctx.stroke();

      // Marcadores de horas
      for (let h = 0; h < 12; h++) {
        const ang = (h * Math.PI * 2 / 12) - Math.PI / 2;
        const x1 = cx + Math.cos(ang) * (raio - 10);
        const y1 = cy + Math.sin(ang) * (raio - 10);
        const x2 = cx + Math.cos(ang) * (raio - 2);
        const y2 = cy + Math.sin(ang) * (raio - 2);
        ctx.beginPath();
        ctx.moveTo(x1, y1);
        ctx.lineTo(x2, y2);
        ctx.strokeStyle = "#64748b";
        ctx.lineWidth = 2;
        ctx.stroke();
      }

      // Desenhar ponteiros
      state.relogioPonteiros.forEach((p, i) => {
        const ang = p.angulo;
        const len = raio - 15;
        const x = cx + Math.cos(ang) * len;
        const y = cy + Math.sin(ang) * len;
        ctx.beginPath();
        ctx.moveTo(cx, cy);
        ctx.lineTo(x, y);
        ctx.strokeStyle = p.correto ? "#4ade80" : "#fde047";
        ctx.lineWidth = 4;
        ctx.lineCap = "round";
        ctx.stroke();
        // Ponteiro
        ctx.beginPath();
        ctx.arc(x, y, 6, 0, Math.PI * 2);
        ctx.fillStyle = p.correto ? "#4ade80" : "#fde047";
        ctx.fill();
      });

      // Timer
      if (!state.relogioMostrando) {
        ctx.fillStyle = state.relogioTempo > 5 ? "#4ade80" : "#ef4444";
        ctx.fillRect(70, 145, 280 * Math.max(0, state.relogioTempo / 10), 8);
      }

    } else if (state.modo === "alibl_fragmentado") {
      // Desenhar pistas arrastáveis
      state.alibiPistas.forEach((p, i) => {
        const px = 40 + (i % 2) * 180;
        const py = 40 + Math.floor(i / 2) * 60;
        const isDragging = state.alibiArrastando && state.alibiArrastando.idx === i;
        const dx = isDragging ? (state.alibiArrastando.offsetX) : 0;
        const dy = isDragging ? (state.alibiArrastando.offsetY) : 0;

        ctx.fillStyle = isDragging ? "rgba(56, 189, 248, 0.3)" : "#1e293b";
        ctx.strokeStyle = isDragging ? "#38bdf8" : "#6366f1";
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.roundRect(px + dx, py + dy, 160, 45, 8);
        ctx.fill();
        ctx.stroke();

        ctx.fillStyle = "#f8fafc";
        ctx.font = "12px system-ui";
        ctx.textAlign = "left";
        ctx.fillText(p.texto, px + 8 + dx, py + 24 + dy);
      });

      // Slots de destino
      for (let slot = 0; slot < 4; slot++) {
        const sx = 40 + (slot % 2) * 180;
        const sy = 40 + Math.floor(slot / 2) * 60;
        ctx.strokeStyle = "#334155";
        ctx.lineWidth = 2;
        ctx.setLineDash([6, 4]);
        ctx.beginPath();
        ctx.roundRect(sx, sy, 160, 45, 8);
        ctx.stroke();
        ctx.setLineDash([]);

        ctx.fillStyle = "#64748b";
        ctx.font = "11px system-ui";
        ctx.textAlign = "center";
        ctx.fillText(`Slot ${slot + 1}`, sx + 80, sy + 28);
      }

      // Verificar se completou
      if (state.alibiOrdem.length >= 4) {
        const correto = state.alibiOrdem.every((idx, i) => state.alibiPistas[idx].ordem === i + 1);
        if (correto) {
          registrarAcerto(210, 85, "Álibi reconstruído!", 20);
          setTimeout(iniciarAlibiFragmentado, 800);
        } else {
          registrarErro(210, 85, "Ordem incorreta!");
          state.alibiOrdem = [];
        }
      }

    } else if (state.modo === "filtro_pesadelos") {
      state.filtroTempo -= 0.016;
      state.filtroSpawnTimer -= 0.016;

      if (state.filtroSpawnTimer <= 0) {
        spawnFiltroItem();
        state.filtroSpawnTimer = 0.8 + Math.random() * 0.6;
      }

      if (state.filtroTempo <= 0) {
        registrarAcerto(210, 85, "Filtro concluído!", 15);
        setTimeout(iniciarFiltroPesadelos, 800);
      }

      // Mover e desenhar itens
      state.filtroItens.forEach(item => {
        item.y += item.vy;
        item.x += item.vx;

        // Desenhar item
        ctx.fillStyle = item.ehSonho ? "rgba(34, 197, 94, 0.9)" : "rgba(239, 68, 68, 0.9)";
        ctx.beginPath();
        ctx.arc(item.x, item.y, item.r, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = item.ehSonho ? "#86efac" : "#fca5a5";
        ctx.lineWidth = 2;
        ctx.stroke();

        ctx.fillStyle = "#f8fafc";
        ctx.font = "20px system-ui";
        ctx.textAlign = "center";
        ctx.fillText(item.simbolo, item.x, item.y + 7);
      });

      // Timer
      ctx.fillStyle = state.filtroTempo > 5 ? "#4ade80" : "#ef4444";
      ctx.fillRect(70, 145, 280 * Math.max(0, state.filtroTempo / 30), 8);

      ctx.fillStyle = "#cbd5e1";
      ctx.font = "12px system-ui";
      ctx.textAlign = "center";
      ctx.fillText("Toque em ✨ 🌟 💫 | Evite 👻 💀 🕷️", 210, 165);

    }

    for (let i = state.bursts.length - 1; i >= 0; i--) {
      const b = state.bursts[i];
      b.x += b.vx;
      b.y += b.vy;
      b.vida -= 0.045;
      if (b.vida <= 0) {
        state.bursts.splice(i, 1);
        continue;
      }
      ctx.globalAlpha = b.vida;
      ctx.fillStyle = b.cor;
      ctx.beginPath();
      ctx.arc(b.x, b.y, 3.5, 0, Math.PI * 2);
      ctx.fill();
      ctx.globalAlpha = 1.0;
    }

    state.rafId = requestAnimationFrame(loop);
  }

  function parar() {
    const painel = el("painelTask");
    if (painel) painel.style.display = "none";
    if (state.rafId) {
      cancelAnimationFrame(state.rafId);
      state.rafId = null;
    }
    state.ativo = false;
  }

  function iniciar(taskInfo, salaId, jogadorId) {
    if (!taskInfo) {
      parar();
      return;
    }
    try {
      registrarEventosCanvas();
    } catch (e) {
      console.warn('[minigames.js] registrarEventosCanvas falhou:', e);
    }
    state.salaId = salaId;
    state.jogadorId = jogadorId;

    const painel = el("painelTask");
    if (painel) {
      painel.style.display = "block";
      painel.style.visibility = "visible";
      painel.style.opacity = "1";
    } else {
      console.error('[minigames.js] painelTask não encontrado no DOM');
    }
    if (el("taskTitulo")) el("taskTitulo").innerText = taskInfo.titulo || "Minigame";
    if (el("taskInstrucao")) el("taskInstrucao").innerText = taskInfo.instrucao || "";
    state.recorde = Math.max(state.recorde, Number(taskInfo.pontos || 0));
    atualizarHud();

    const modo = taskInfo.modo || "poeira";
    if (state.ativo && state.modo === modo) return;

    state.ativo = true;
    state.modo = modo;
    state.pontos = 0;
    state.combo = 0;
    state.bursts = [];
    atualizarHud();

    const btnAcao = el("mgAcaoBtn");
    const boxRunas = el("mgRunasBox");
    if (btnAcao) btnAcao.style.display = "none";
    if (boxRunas) boxRunas.style.display = "none";

    if (modo === "runas") {
      if (boxRunas) boxRunas.style.display = "grid";
      sortearNovaRuna();
    } else if (modo === "calibrar" || modo === "pulso") {
      if (btnAcao) {
        btnAcao.style.display = "block";
        btnAcao.innerText = modo === "pulso" ? "💓 SINCRONIZAR PULSO" : "⚗️ ESTABILIZAR AGORA";
      }
      state.alvoCentro = 0.3 + Math.random() * 0.4;
    } else if (modo === "memoria") {
      iniciarTabuleiroMemoria();
    } else if (modo === "sequencia") {
      novaRodadaSequencia();
    } else if (modo === "cifra") {
      iniciarCifra();
    } else if (modo === "reflexo") {
      spawnReflexo();
    } else if (modo === "relogio_onirico") {
      iniciarRelogioOnirico();
    } else if (modo === "alibl_fragmentado") {
      iniciarAlibiFragmentado();
    } else if (modo === "filtro_pesadelos") {
      iniciarFiltroPesadelos();
    } else {
      state.particulas = [];
      for (let i = 0; i < 6; i++) spawnParticulaPoeira();
    }

    if (!state.rafId) {
      state.rafId = requestAnimationFrame(loop);
    }
  }

  return { iniciar, parar };
})();