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
    registrarEventosCanvas();
    state.salaId = salaId;
    state.jogadorId = jogadorId;

    const painel = el("painelTask");
    if (painel) painel.style.display = "block";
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