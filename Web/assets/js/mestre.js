const params = new URLSearchParams(window.location.search);
const salaId = (params.get("sala") || "").toUpperCase();

let ultimaChaveJogadores = "";
let ultimaChaveRespostas = "";
let ultimaChaveHistorico = "";

function formatarTexto(valor) {
  return String(valor || "-").replaceAll("_", " ");
}

function traduzirStatus(status) {
  const mapa = {
    ativo: { texto: "Ativo", cor: "#4ade80" },
    conectado: { texto: "Conectado", cor: "#4ade80" },
    aguardando: { texto: "Aguardando", cor: "#94a3b8" },
    preso: { texto: "Preso (Sob Custódia)", cor: "#fbbf24" },
    morto_sono_eterno: { texto: "Dormindo (Sono Eterno)", cor: "#f87171" }
  };
  return mapa[status] || { texto: formatarTexto(status), cor: "#94a3b8" };
}

function traduzirPapel(papel) {
  const mapa = {
    senhor_dos_sonhos: "Senhor dos Sonhos",
    detetive: "Detetive",
    sonhador: "Sonhador",
    oculto: "Oculto"
  };
  return mapa[papel] || formatarTexto(papel);
}

function traduzirFase(fase) {
  const mapa = {
    aguardando: "Aguardando Início",
    habilidades: "Habilidades (Senhor dos Sonhos)",
    pergunta: "Pergunta da Rodada",
    revelacao: "Revelação das Respostas",
    votacao: "Votação em Andamento",
    fechamento: "Fechamento (Detetive)",
    encerrada: "Partida Encerrada"
  };
  return mapa[fase] || formatarTexto(fase);
}

function mostrarAvisoMestre(mensagem, ehErro = true) {
  let box = document.getElementById("avisoMestre");
  if (!box) {
    box = document.createElement("div");
    box.id = "avisoMestre";
    box.style.padding = "12px 16px";
    box.style.borderRadius = "10px";
    box.style.marginBottom = "14px";
    box.style.fontWeight = "600";
    const grid = document.querySelector(".grid") || document.body;
    grid.parentNode.insertBefore(box, grid);
  }
  box.style.background = ehErro ? "rgba(239, 68, 68, 0.2)" : "rgba(34, 197, 94, 0.2)";
  box.style.border = ehErro ? "1px solid #ef4444" : "1px solid #22c55e";
  box.style.color = ehErro ? "#fca5a5" : "#86efac";
  box.innerText = mensagem;
  box.style.display = "block";
}

function ocultarAvisoMestre() {
  const box = document.getElementById("avisoMestre");
  if (box) box.style.display = "none";
}

async function iniciarPartida() {
  if (!salaId) {
    mostrarAvisoMestre("Erro: Código da sala não encontrado na URL.");
    return;
  }

  const btn = document.getElementById("btnIniciar");
  if (btn) {
    btn.disabled = true;
    btn.innerText = "Iniciando Prolog...";
  }
  ocultarAvisoMestre();

  try {
    const res = await fetch(`/api/sala/${salaId}/iniciar`, {
      method: "POST",
      headers: { "Content-Type": "application/json" }
    });
    const data = await res.json().catch(() => ({}));

    if (!res.ok || !data.ok) {
      mostrarAvisoMestre(
        `Falha ao iniciar a partida: ${data.erro || `Erro HTTP ${res.status}`}`,
        true
      );
      return;
    }

    await atualizar(true);
  } catch (err) {
    mostrarAvisoMestre(`Erro de conexão com o servidor Python: ${err.message}`, true);
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerText = "Iniciar Partida";
    }
  }
}

async function abrirVotacao() {
  if (!salaId) return;
  const btn = document.getElementById("btnVotacao");
  if (btn) btn.disabled = true;

  try {
    const res = await fetch(`/api/sala/${salaId}/abrir_votacao`, {
      method: "POST",
      headers: { "Content-Type": "application/json" }
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.ok) {
      mostrarAvisoMestre(data.erro || "Não foi possível abrir a votação agora.", true);
    } else {
      ocultarAvisoMestre();
    }
    await atualizar(true);
  } catch (err) {
    mostrarAvisoMestre(`Erro de rede ao abrir votação: ${err.message}`, true);
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function atualizar(forcar = false) {
  if (!salaId) return;
  if (!forcar && document.hidden) return;

  // Garante que o botão de iniciar esteja visível no lobby (fallback visual)
  const btnIniciar = document.getElementById("btnIniciar");
  if (btnIniciar) btnIniciar.style.display = "inline-block";

  try {
    const res = await fetch(`/api/sala/${salaId}/estado`);
    const data = await res.json();
    if (!data.ok) {
      mostrarAvisoMestre(data.erro || "Sala não encontrada.", true);
      // Mesmo com erro, garante que o botão está visível no lobby
      if (btnIniciar) btnIniciar.style.display = "inline-block";
      return;
    }

    const s = data.sala || {};
    const p = data.publico || {};
    const totalRodadas = Number(s.total_rodadas || 5);

    const elTitulo = document.getElementById("tituloSala");
    if (elTitulo) elTitulo.innerText = `${s.nome || "Sala"} (${s.id || salaId})`;

    const elRodada = document.getElementById("rodadaBadge");
    if (elRodada) {
      elRodada.innerText = !s.iniciada
        ? "Rodada: Lobby (19:00)"
        : s.fase === "encerrada"
          ? "Rodada: Fim (07:00)"
          : `Rodada: ${p.rodada || 1}/${totalRodadas}`;
    }

    const elHorario = document.getElementById("horarioBadge");
    if (elHorario) elHorario.innerText = `Horário: ${p.horario || "19:00"}`;

    const elFase = document.getElementById("faseBadge");
    if (elFase) {
      let extra = "";
      if (s.fase === "pergunta") {
        extra = ` (${s.respostas_count || 0}/${s.ativos_count || 5})`;
      } else if (s.fase === "votacao") {
        extra = ` (${s.votos_count || 0}/${s.ativos_count || 5})`;
      }
      elFase.innerText = `Fase: ${traduzirFase(s.fase)}${extra}`;
    }

    const elVencedor = document.getElementById("vencedorBadge");
    if (elVencedor) {
      if (s.fase === "encerrada") {
        elVencedor.innerText = p.vencedor === "sonhadores"
          ? "Vitória: Sonhadores!"
          : "Vitória: Senhor dos Sonhos!";
      } else {
        elVencedor.innerText = s.iniciada ? "Status: Em andamento" : "Status: Aguardando";
      }
    }

// Helper seguro para contar jogadores conectados (suporta objeto, array ou null)
    function contarConectados(sala) {
      const jo = sala?.jogadores_ocupados;
      if (!jo) return 0;
      if (typeof jo === "number") return jo; // já é um contador
      if (Array.isArray(jo)) return jo.length;
      if (typeof jo === "object") return Object.keys(jo).length;
      return 0;
    }

    const btnIniciar = document.getElementById("btnIniciar");
    if (btnIniciar) {
      const iniciada = (s && s.iniciada === true);
      btnIniciar.style.display = iniciada ? "none" : "inline-block";
      // Se não iniciada, verifica se todos os 5 jogadores entraram
      const conectados = contarConectados(s);
      const total = s.total_jogadores ?? 5;
      if (!iniciada) {
        if (conectados >= total) {
          btnIniciar.disabled = false;
          btnIniciar.innerText = "Iniciar Partida";
        } else {
          btnIniciar.disabled = true;
          btnIniciar.innerText = `Aguardando jogadores (${conectados}/${total})`;
        }
      }
    }

    const btnVotacao = document.getElementById("btnVotacao");
    if (btnVotacao) {
      btnVotacao.style.display = (s.fase === "revelacao") ? "inline-block" : "none";
    }

    const catBox = document.getElementById("categoriaBox");
    if (catBox) {
      if (s.fase === "encerrada") {
        catBox.innerText = s.mensagem_fim || "Partida encerrada.";
      } else if (!s.iniciada) {
        const conectados = contarConectados(s);
        const total = s.total_jogadores ?? 5;
        if (conectados >= total) {
          catBox.innerText = "Todos os 5 jogadores conectados. Pronto para iniciar!";
        } else {
          catBox.innerText = `Aguardando jogadores entrarem (${conectados}/${total} conectados)...`;
        }
      } else {
        catBox.innerText = `Atributo sorteado: ${formatarTexto(s.categoria_sorteada).toUpperCase()}`;
      }
    }

    // 1. Participantes (jogadoresBox)
    const metaMap = {};
    (s.jogadores_meta || []).forEach(m => {
      metaMap[m.id] = m;
    });
    const tasksMap = s.tasks_concluidas || {};
    const jogadoresLista = p.jogadores || [];

    const chaveJog = JSON.stringify({ jogadoresLista, metaMap, tasksMap, fase: s.fase });
    if (chaveJog !== ultimaChaveJogadores) {
      ultimaChaveJogadores = chaveJog;
      const boxJog = document.getElementById("jogadoresBox");
      if (boxJog) {
        boxJog.innerHTML = jogadoresLista.map(j => {
          const st = traduzirStatus(j.status);
          const meta = metaMap[j.id] || {};
          const papelStr = traduzirPapel(meta.papel || "oculto");
          const taskInfo = tasksMap[String(j.id)];
          const ptsStr = taskInfo ? ` • Minigame: ${taskInfo.pontos} pts` : "";
          return `
            <div style="padding:10px; margin-bottom:8px; border-radius:8px; background:rgba(255,255,255,0.05); border-left:4px solid ${st.cor};">
              <div style="display:flex; justify-content:space-between; align-items:center;">
                <strong style="font-size:15px;">${j.nome}</strong>
                <span style="font-size:12px; color:${st.cor}; font-weight:600;">${st.texto}</span>
              </div>
              <div style="font-size:12px; color:#cbd5e1; margin-top:4px;">
                Papel: <b>${papelStr}</b>${ptsStr}
              </div>
            </div>
          `;
        }).join("");
      }
    }

    // 2. Respostas Reveladas (respostasBox)
    const revLista = s.revelacao_atual || [];
    const chaveRev = JSON.stringify(revLista);
    if (chaveRev !== ultimaChaveRespostas) {
      ultimaChaveRespostas = chaveRev;
      const boxResp = document.getElementById("respostasBox");
      if (boxResp) {
        if (!revLista.length) {
          boxResp.innerHTML = "Nenhuma resposta revelada ainda.";
        } else {
          boxResp.innerHTML = revLista.map(r => `
            <div style="padding:8px 10px; margin-bottom:6px; border-radius:6px; background:rgba(255,255,255,0.05);">
              <strong>${r.nome}:</strong> <span style="color:#fde047;">${formatarTexto(r.valor)}</span>
            </div>
          `).join("");
        }
      }
    }

    // 3. Histórico Público & Eventos (historicoBox)
    const feedLista = p.historico_publico || [];
    const histRodadas = s.historico_rodadas || [];
    const chaveHist = JSON.stringify({ feedLista, histRodadas });
    if (chaveHist !== ultimaChaveHistorico) {
      ultimaChaveHistorico = chaveHist;
      const boxHist = document.getElementById("historicoBox");
      if (boxHist) {
        if (!feedLista.length) {
          boxHist.innerHTML = "Nenhum evento registrado ainda.";
        } else {
          boxHist.innerHTML = feedLista.map(ev => `
            <div style="padding:8px 10px; margin-bottom:6px; border-radius:6px; background:rgba(255,255,255,0.04);">
              <span style="color:#93c5fd; font-weight:700;">[R${ev.rodada}]</span> ${ev.mensagem}
            </div>
          `).join("");
        }
      }
    }

    // 4. Indicador de pendências (respostas/votos faltando)
    const pendBox = document.getElementById("pendenciasBox");
    const pendList = document.getElementById("pendenciasLista");
    if (pendBox && pendList && s.iniciada && s.fase !== "encerrada") {
      const jogadoresAtivos = (p.jogadores || []).filter(j => j.status === "ativo");
      let pendenciasHtml = "";
      if (s.fase === "pergunta") {
        const jaResponderam = new Set(Object.keys(s.respostas_enviadas || {}));
        const faltando = jogadoresAtivos.filter(j => !jaResponderam.has(String(j.id)));
        if (faltando.length) {
          pendenciasHtml += "<li>📝 Resposta: " + faltando.map(j => j.nome).join(", ") + "</li>";
        }
      }
      if (s.fase === "votacao") {
        const jaVotaram = new Set(Object.keys(s.votos_enviados || {}));
        const faltando = jogadoresAtivos.filter(j => !jaVotaram.has(String(j.id)));
        if (faltando.length) {
          pendenciasHtml += "<li>🗳️ Voto: " + faltando.map(j => j.nome).join(", ") + "</li>";
        }
      }
      if (s.fase === "habilidades") {
        // SD pode estar decidindo habilidade
        const sd = jogadoresAtivos.find(j => {
          const meta = (s.jogadores_meta || []).find(m => m.id === j.id);
          return meta && meta.papel === "senhor_dos_sonhos";
        });
        if (sd) {
          pendenciasHtml += "<li>🌙 Habilidade SD: " + sd.nome + "</li>";
        }
      }
      if (s.fase === "fechamento") {
        const det = jogadoresAtivos.find(j => {
          const meta = (s.jogadores_meta || []).find(m => m.id === j.id);
          return meta && meta.papel === "detetive";
        });
        if (det) {
          pendenciasHtml += "<li>🔍 Fechamento Detetive: " + det.nome + "</li>";
        }
      }
      if (pendenciasHtml) {
        pendBox.style.display = "block";
        pendList.innerHTML = pendenciasHtml;
      } else {
        pendBox.style.display = "none";
      }
    }
  } catch (_) {}
}

async function copiarConvite() {
  if (!salaId) return;
  const url = `${window.location.origin}/jogador?sala=${salaId}`;
  try {
    await navigator.clipboard.writeText(url);
    mostrarAvisoMestre("Link da sala copiado para a área de transferência!", false);
  } catch (_) {
    // Fallback para navegadores sem clipboard API
    const input = document.createElement("input");
    input.value = url;
    document.body.appendChild(input);
    input.select();
    document.execCommand("copy");
    document.body.removeChild(input);
    mostrarAvisoMestre("Link da sala copiado!", false);
  }
}

atualizar(true);
setInterval(() => atualizar(false), 2000);