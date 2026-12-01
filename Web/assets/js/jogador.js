const params = new URLSearchParams(window.location.search);
const salaId = (params.get("sala") || "").toUpperCase();
const jogadorId = parseInt(params.get("id") || "1", 10);

const chaveSessao = `sds_token_${salaId}_${jogadorId}`;
let tokenSessao = sessionStorage.getItem(chaveSessao);
if (!tokenSessao) {
  tokenSessao = `${Date.now()}_${Math.random().toString(36).slice(2, 9)}`;
  sessionStorage.setItem(chaveSessao, tokenSessao);
}

const FRASES_PAPEL = {
  detetive: "Sempre em busca da verdade, mesmo quando ela se esconde nos sonhos.",
  senhor_dos_sonhos: "O relógio corre até as 07:00 — e os sonhos obedecem à minha vontade.",
  sonhador: "Cada detalhe guarda um fio para despertar antes do amanhecer."
};

const IMAGENS_PAPEL = {
  detetive: "/img/card_detetive.png",
  senhor_dos_sonhos: "/img/card_senhor_dos_sonhos.png",
  sonhador: "/img/card_sonhador.png"
};

const ICONES_ATTR = {
  localizacao: { icone: "📍", rotulo: "Localização" },
  acao: { icone: "⚡", rotulo: "Ação" },
  horario: { icone: "🕒", rotulo: "Horário" },
  profissao: { icone: "💼", rotulo: "Profissão" },
  item: { icone: "⭐", rotulo: "Item" }
};

let seqAtualizacao = 0;
let seqAplicada = 0;
let ultimoPapelAplicado = "";
let opcoesRodadaAtuais = {};
let chaveOpcoesRespostaAtual = "";
let mapaNomesJogadores = {};
let dossieAtual = [];
let mentiuNestaRodadaLocal = false;
let rodadaUltimoEnvio = 0;

function formatarTexto(valor) {
  return String(valor || "-").replaceAll("_", " ");
}

function abrirModalDossie() {
  renderizarConteudoDossie();
  document.getElementById("modalDossie").style.display = "flex";
}

function fecharModalDossie() {
  document.getElementById("modalDossie").style.display = "none";
}

function renderizarConteudoDossie() {
  const box = document.getElementById("conteudoModalDossie");
  if (!dossieAtual || dossieAtual.length === 0) {
    box.innerHTML = '<div class="snap">Nenhum participante investigado ainda (0/2).</div>';
    return;
  }
  box.innerHTML = dossieAtual.map(item => {
    const a = item.atributos || {};
    return `
      <div class="snap">
        <div style="display:flex; justify-content:space-between; align-items:center;">
          <strong style="font-size:15px; color:#93c5fd;">${item.alvo_nome}</strong>
          <span style="font-size:11px; color:#fde047;">Investigado na Rodada ${item.rodada_investigada}</span>
        </div>
        <div class="timeline-rodada">
          📍 Local: <b>${formatarTexto(a.localizacao)}</b><br>
          ⚡ Ação: <b>${formatarTexto(a.acao)}</b><br>
          🕒 Horário: <b>${formatarTexto(a.horario)}</b><br>
          💼 Profissão: <b>${formatarTexto(a.profissao)}</b><br>
          ⭐ Item: <b>${formatarTexto(a.item)}</b>
        </div>
      </div>
    `;
  }).join("");
}

function liberarSessaoAoSair() {
  if (!salaId || !jogadorId || !tokenSessao) return;
  const payload = JSON.stringify({ jogador_id: jogadorId, token: tokenSessao });
  navigator.sendBeacon(
    `/api/sala/${salaId}/sair`,
    new Blob([payload], { type: "application/json" })
  );
}

window.addEventListener("pagehide", liberarSessaoAoSair);
window.addEventListener("beforeunload", liberarSessaoAoSair);
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) atualizar(true);
});

function alternarSelectPrisao() {
  const op = document.getElementById("opcaoPrisao").value;
  document.getElementById("alvoPrisao").style.display = (op === "prender") ? "block" : "none";
}

function popularSelects(jogadores) {
  jogadores.forEach(j => {
    mapaNomesJogadores[j.id] = j.nome || `Jogador ${j.id}`;
  });

  const outrosAtivos = jogadores.filter(j => Number(j.id) !== jogadorId && j.status === "ativo");
  const todosAtivos = jogadores.filter(j => j.status === "ativo");

  const elVoto = document.getElementById("alvoVoto");
  if (elVoto) {
    const prev = elVoto.value;
    let html = '<option value="abstencao">Abster-se</option>';
    html += todosAtivos.map(j => `<option value="${j.id}">${j.nome ?? "Jogador"}</option>`).join("");
    elVoto.innerHTML = html;
    if (prev && (prev === "abstencao" || todosAtivos.some(x => String(x.id) === String(prev)))) {
      elVoto.value = prev;
    }
  }

  ["alvoSab", "alvoSono"].forEach(id => {
    const el = document.getElementById(id);
    if (!el) return;
    const prev = el.value;
    el.innerHTML = outrosAtivos.length
      ? outrosAtivos.map(j => `<option value="${j.id}">${j.nome ?? "Jogador"}</option>`).join("")
      : '<option value="">Nenhum alvo ativo disponível</option>';
    if (prev && outrosAtivos.some(x => String(x.id) === String(prev))) {
      el.value = prev;
    }
  });

  const jaInvestIds = new Set(dossieAtual.map(x => String(x.alvo_id)));
  ["alvoInv", "alvoPrisao"].forEach(id => {
    const el = document.getElementById(id);
    if (!el) return;
    const prev = el.value;
    let listaFiltrada = outrosAtivos;
    if (id === "alvoInv") {
      listaFiltrada = listaFiltrada.filter(j => !jaInvestIds.has(String(j.id)));
    }
    el.innerHTML = listaFiltrada.length
      ? listaFiltrada.map(j => `<option value="${j.id}">${j.nome ?? "Jogador"}</option>`).join("")
      : '<option value="">Nenhum alvo disponível</option>';
    if (prev && listaFiltrada.some(x => String(x.id) === String(prev))) {
      el.value = prev;
    }
  });
}

function atualizarOpcoesSabotagem() {
  const attr = document.getElementById("attrSab").value;
  const sel = document.getElementById("valSab");
  const lista = opcoesRodadaAtuais[attr] || [];
  const prev = sel.value;
  sel.innerHTML = lista.map(v => `<option value="${v}">${formatarTexto(v)}</option>`).join("");
  if (prev && lista.includes(prev)) sel.value = prev;
}

function atualizarOpcoesResposta(categoria, attrs, isSD, mentiraUsada, jaRespondeu, rodadaAtual) {
  const valorCarta = String(attrs[categoria] || "");
  const listaRodada = opcoesRodadaAtuais[categoria] || (valorCarta ? [valorCarta] : []);
  const chave = `${categoria}|${valorCarta}|${isSD}|${mentiraUsada}|${jaRespondeu}|${rodadaAtual}|${listaRodada.join(",")}`;

  if (chave === chaveOpcoesRespostaAtual) return;
  chaveOpcoesRespostaAtual = chave;

  const sel = document.getElementById("respostaSelect");
  const dica = document.getElementById("dicaResposta");

  if (jaRespondeu) {
    dica.innerText = (mentiuNestaRodadaLocal && rodadaUltimoEnvio === rodadaAtual)
      ? "Sua mentira foi registrada! O aviso ao Mestre aparecerá assim que todos responderem."
      : "Sua resposta já foi enviada nesta rodada. Aguardando os demais participantes...";
    return;
  }

  if (!isSD || mentiraUsada) {
    sel.innerHTML = `<option value="${valorCarta}">${formatarTexto(valorCarta)} (Sua carta)</option>`;
    dica.innerText = isSD
      ? "Você já gastou sua mentira anteriormente; agora deve responder com o atributo da sua carta."
      : "Como Sonhador/Detetive, você só pode responder com o atributo presente na sua carta.";
  } else {
    const outrasOpcoes = Array.from(new Set(listaRodada.filter(op => op && op !== valorCarta)));
    let html = `
      <option value="${valorCarta}">${formatarTexto(valorCarta)} (Sua carta — Verdade)</option>
      <option value="MENTIRA|${valorCarta}">${formatarTexto(valorCarta)} (Usar Mentira falando a verdade — 1x)</option>
    `;
    html += outrasOpcoes
      .map(op => `<option value="MENTIRA|${op}">${formatarTexto(op)} (Usar Mentira — 1x)</option>`)
      .join("");
    sel.innerHTML = html;
    dica.innerText = "Como Senhor dos Sonhos, você pode falar a verdade normalmente ou gastar sua Mentira (1x).";
  }
}

function mostrarFeedback(elementId, tipo, mensagemHtml) {
  const box = document.getElementById(elementId);
  box.className = tipo === "erro" ? "feedback-erro" : "feedback-ok";
  box.innerHTML = mensagemHtml;
  box.style.display = "block";
}

function renderizarHistoricoRodadas(historicoRodadas) {
  const card = document.getElementById("cardHistRodadas");
  const box = document.getElementById("histRodadasBox");

  if (!historicoRodadas || historicoRodadas.length === 0) {
    card.style.display = "none";
    return;
  }

  card.style.display = "block";
  box.innerHTML = historicoRodadas.map(r => {
    const eventosHtml = (r.eventos || []).length
      ? `<ul class="sub-list">${r.eventos.map(ev => `<li>${ev}</li>`).join("")}</ul>`
      : "";

    const respostasHtml = (r.respostas || []).length
      ? `<div style="margin-top:6px;"><strong>Respostas (${formatarTexto(r.categoria)}):</strong>
           <ul class="sub-list">
             ${r.respostas.map(resp => `<li><b>${resp.nome}:</b> ${formatarTexto(resp.valor)}</li>`).join("")}
           </ul>
         </div>`
      : "";

    const votosIndivHtml = (r.votos_individuais || []).length
      ? `<ul class="sub-list">
           ${r.votos_individuais.map(v => `<li>${v.eleitor} votou em <b>${v.alvo}</b></li>`).join("")}
         </ul>`
      : "";

    const votacaoHtml = (r.resultado_votacao || votosIndivHtml)
      ? `<div style="margin-top:6px;"><strong>Decisões de Voto:</strong>
           ${r.resultado_votacao ? `<div>${r.resultado_votacao}</div>` : ""}
           ${votosIndivHtml}
         </div>`
      : "";

    return `
      <div class="round-history-box">
        <div class="round-history-title">Rodada ${r.rodada}</div>
        ${eventosHtml}
        ${respostasHtml}
        ${votacaoHtml}
      </div>
    `;
  }).join("");
}

async function pularHabilidade() {
  const res = await fetch(`/api/sala/${salaId}/habilidade`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ acao_tipo: "pular", sd_id: jogadorId }),
  });
  const data = await res.json();
  if (!data.ok && data.erro) {
    mostrarFeedback("feedbackSD", "erro", data.erro);
  }
  atualizar(true);
}

async function usarSono() {
  const alvoId = parseInt(document.getElementById("alvoSono").value || "0", 10);
  if (!alvoId) {
    mostrarFeedback("feedbackSD", "erro", "Selecione um alvo ativo para o Sono Permanente.");
    return;
  }
  const res = await fetch(`/api/sala/${salaId}/habilidade`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      acao_tipo: "sono_permanente",
      sd_id: jogadorId,
      alvo_id: alvoId,
    }),
  });
  const data = await res.json();
  if (!data.ok && data.erro) {
    mostrarFeedback("feedbackSD", "erro", data.erro);
  } else {
    mostrarFeedback("feedbackSD", "ok", "Sono Permanente preparado! O efeito será aplicado na virada da rodada.");
  }
  atualizar(true);
}

async function usarSabotagem() {
  const alvoId = parseInt(document.getElementById("alvoSab").value || "0", 10);
  const atributo = document.getElementById("attrSab").value;
  const novoValor = document.getElementById("valSab").value;
  if (!alvoId) {
    mostrarFeedback("feedbackSD", "erro", "Selecione um participante ativo para sabotar.");
    return;
  }
  const btn = document.getElementById("btnUsarSab");
  btn.disabled = true;

  try {
    const res = await fetch(`/api/sala/${salaId}/habilidade`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        acao_tipo: "sabotagem",
        sd_id: jogadorId,
        alvo_id: alvoId,
        atributo,
        novo_valor: novoValor,
      }),
    });
    const data = await res.json();
    if (!data.ok) {
      mostrarFeedback("feedbackSD", "erro", data.erro || "Não foi possível sabotar.");
    } else {
      mostrarFeedback("feedbackSD", "ok", "Sabotagem aplicada! A pergunta desta rodada será sobre o atributo sabotado.");
    }
    await atualizar(true);
  } finally {
    btn.disabled = false;
  }
}

async function enviarResposta() {
  const valor = document.getElementById("respostaSelect").value;
  const ehMentira = valor.startsWith("MENTIRA|");
  const btn = document.getElementById("btnEnviarResp");
  btn.disabled = true;

  try {
    const res = await fetch(`/api/sala/${salaId}/responder`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ jogador_id: jogadorId, valor }),
    });
    const data = await res.json();
    if (!data.ok) {
      mostrarFeedback("feedbackResposta", "erro", data.erro || "Erro ao registrar resposta.");
    } else {
      if (ehMentira) {
        mentiuNestaRodadaLocal = true;
        rodadaUltimoEnvio = Number(document.getElementById("metaRodada").dataset.rodada || 1);
        mostrarFeedback("feedbackResposta", "ok", "<strong>Mentira registrada!</strong> O aviso será exibido ao Mestre assim que todos responderem.");
      } else {
        mostrarFeedback("feedbackResposta", "ok", "Resposta confirmada e enviada!");
      }
    }
    await atualizar(true);
  } finally {
    btn.disabled = false;
  }
}

async function enviarVoto() {
  const btn = document.getElementById("btnEnviarVoto");
  btn.disabled = true;
  try {
    const res = await fetch(`/api/sala/${salaId}/votar`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        jogador_id: jogadorId,
        alvo: document.getElementById("alvoVoto").value,
      }),
    });
    const data = await res.json();
    if (!data.ok && data.erro) {
      const stEl = document.getElementById("statusVoto");
      stEl.style.color = "#f87171";
      stEl.innerText = `Erro: ${data.erro}`;
    }
    await atualizar(true);
  } finally {
    btn.disabled = false;
  }
}

async function investigar() {
  const alvoId = parseInt(document.getElementById("alvoInv").value || "0", 10);
  if (!alvoId) {
    mostrarFeedback("feedbackDetetive", "erro", "Nenhum participante disponível para investigar.");
    return;
  }
  const nomeAlvo = mapaNomesJogadores[alvoId] || `Jogador #${alvoId}`;
  const btn = document.getElementById("btnInvestigar");
  btn.disabled = true;

  try {
    const res = await fetch(`/api/sala/${salaId}/investigar`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        detetive_id: jogadorId,
        alvo_id: alvoId,
      }),
    });
    const data = await res.json();
    if (!data.ok) {
      mostrarFeedback("feedbackDetetive", "erro", `Não foi possível investigar: ${data.erro || "ação indisponível."}`);
    } else {
      if (data.dados && data.dados.dossie) {
        dossieAtual = data.dados.dossie;
      }
      mostrarFeedback(
        "feedbackDetetive",
        "ok",
        `<strong>Investigação concluída em ${nomeAlvo} (Rodada ${data.dados?.rodada || ""})!</strong> Os dados desta rodada foram salvos em <em>Ver Investigados</em>.`
      );
    }
    await atualizar(true);
  } finally {
    btn.disabled = false;
  }
}

async function concluirFechamento() {
  const opcao = document.getElementById("opcaoPrisao").value;
  const alvoId = parseInt(document.getElementById("alvoPrisao").value || "0", 10);
  if (opcao === "prender" && !alvoId) {
    mostrarFeedback("feedbackDetetive", "erro", "Nenhum participante disponível para prender.");
    return;
  }
  const nomeAlvo = mapaNomesJogadores[alvoId] || `Jogador #${alvoId}`;
  const btn = document.getElementById("btnConcluirFech");
  btn.disabled = true;

  try {
    const res = await fetch(`/api/sala/${salaId}/prisao_e_avancar`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        detetive_id: jogadorId,
        opcao,
        alvo_id: alvoId,
      }),
    });
    const data = await res.json();
    if (!data.ok) {
      mostrarFeedback("feedbackDetetive", "erro", `Erro na decisão: ${data.erro || "não foi possível concluir."}`);
    } else {
      const msgAcao = opcao === "prender"
        ? `Você prendeu <strong>${nomeAlvo}</strong> e avançou a rodada!`
        : opcao === "libertar"
          ? "Você libertou o participante preso e avançou a rodada!"
          : "Fechamento concluído sem alterar prisões. Avançando rodada...";
      mostrarFeedback("feedbackDetetive", "ok", msgAcao);
    }
    await atualizar(true);
  } finally {
    btn.disabled = false;
  }
}

async function atualizar(forcar = false) {
  if (!salaId) return;
  if (!forcar && document.hidden) return;

  const minhaSeq = ++seqAtualizacao;
  try {
    const res = await fetch(`/api/sala/${salaId}/estado?jogador_id=${jogadorId}&token=${encodeURIComponent(tokenSessao)}`);
    const data = await res.json();

    if (minhaSeq < seqAplicada) return;
    seqAplicada = minhaSeq;

    if (res.status === 409 || data.ocupado) {
      document.getElementById("conteudoPrincipal").style.display = "none";
      document.getElementById("avisoBloqueio").style.display = "block";
      document.getElementById("textoBloqueio").innerText = data.erro || "Este participante já foi escolhido por outro jogador.";
      return;
    }

    if (!data.ok || !data.jogador) return;

    const s = data.sala || {};
    const p = data.publico || {};
    const j = data.jogador || {};
    const totalRodadas = Number(s.total_rodadas || 5);
    opcoesRodadaAtuais = s.opcoes_rodada || {};

    const nomeExibido = j.nome || (p.jogadores || []).find(x => x.id === jogadorId)?.nome || `Jogador ${jogadorId}`;
    document.getElementById("nomeJogador").innerText = nomeExibido;

    const cardVerso = document.getElementById("cardVerso");
    const imgEl = document.getElementById("imgPapel");

    if (!s.iniciada) {
      document.getElementById("pillPapel").innerText = "Papel: Oculto";
      cardVerso.style.display = "block";
      imgEl.style.display = "none";
      document.getElementById("metaRodada").innerText = "Início: 19:00";
      document.getElementById("metaHorario").innerText = "🕒 19:00";
      document.getElementById("metaStatus").innerText = "aguardando início";
      document.getElementById("frasePapel").innerText = "O sorteio será revelado assim que o Mestre iniciar a partida.";

      const listaLobby = (p.jogadores || []).map(pl =>
        `<div class="attr-row">
          <div class="attr-icon">${pl.status === "conectado" ? "🟢" : "⚪"}</div>
          <div class="attr-label">${pl.nome}</div>
          <div class="attr-val">${pl.status === "conectado" ? "Pronto" : "Aguardando"}</div>
        </div>`
      ).join("");
      document.getElementById("atributosBox").innerHTML = listaLobby;
      document.getElementById("cardHistRodadas").style.display = "none";
      MinigameEngine.parar();
      return;
    }

    const papel = String(j.papel || "sonhador").trim().toLowerCase();
    const statusExibido = j.status || (p.jogadores || []).find(x => x.id === jogadorId)?.status || "ativo";
    const rodadaExibida = Number(p.rodada ?? 1);
    const horarioExibido = p.horario || "19:00";

    const mapaStatusBonito = {
      ativo: "Ativo",
      preso: "Preso (Sob Custódia)",
      morto_sono_eterno: "Dormindo (Eliminado)"
    };

    if (rodadaUltimoEnvio !== rodadaExibida) {
      mentiuNestaRodadaLocal = false;
      document.getElementById("feedbackResposta").style.display = "none";
    }

    const bannerVit = document.getElementById("bannerVitoria");
    if (s.fase === "encerrada") {
      bannerVit.style.display = "block";
      const ganhouSonhadores = (p.vencedor === "sonhadores");
      document.getElementById("tituloVitoria").innerText = ganhouSonhadores
        ? "🏆 Vitória dos Sonhadores e do Detetive!"
        : "🌙 Vitória do Senhor dos Sonhos!";
      document.getElementById("textoVitoria").innerText = s.mensagem_fim || (
        ganhouSonhadores
          ? "Amanheceu (07:00) — O Senhor dos Sonhos estava detido e todos despertaram!"
          : "O Senhor dos Sonhos permaneceu livre até o amanhecer e ninguém mais conseguiu acordar!"
      );
    } else {
      bannerVit.style.display = "none";
    }

    document.getElementById("pillPapel").innerText = `Papel: ${formatarTexto(papel)}`;
    document.getElementById("frasePapel").innerText = FRASES_PAPEL[papel] || FRASES_PAPEL.sonhador;

    cardVerso.style.display = "none";
    imgEl.style.display = "block";
    if (papel !== ultimoPapelAplicado) {
      ultimoPapelAplicado = papel;
      imgEl.src = IMAGENS_PAPEL[papel] || IMAGENS_PAPEL.sonhador;
    }

    const metaRodadaEl = document.getElementById("metaRodada");
    metaRodadaEl.dataset.rodada = String(rodadaExibida);
    metaRodadaEl.innerText = s.fase === "encerrada"
      ? "Fim da Noite"
      : `Rodada ${rodadaExibida}/${totalRodadas}`;
    document.getElementById("metaHorario").innerText = `🕒 ${horarioExibido}`;
    document.getElementById("metaStatus").innerText = `Status: ${mapaStatusBonito[statusExibido] || statusExibido}`;

    const attrs = j.atributos || {};
    document.getElementById("atributosBox").innerHTML = Object.entries(attrs)
      .map(([k, v]) => {
        const cfg = ICONES_ATTR[k] || { icone: "•", rotulo: k };
        return `
          <div class="attr-row">
            <div class="attr-icon">${cfg.icone}</div>
            <div class="attr-label">${cfg.rotulo}:</div>
            <div class="attr-val">${formatarTexto(v)}</div>
          </div>
        `;
      })
      .join("");

    const elegivel = statusExibido === "ativo" && s.fase !== "encerrada";
    const isSD = papel === "senhor_dos_sonhos";
    const isDet = papel === "detetive";

    // Aviso exclusivo caso o jogador tenha sido eliminado ou preso
    let avisoStatusEl = document.getElementById("avisoStatusJogador");
    if (!elegivel && s.fase !== "encerrada") {
      if (!avisoStatusEl) {
        avisoStatusEl = document.createElement("div");
        avisoStatusEl.id = "avisoStatusJogador";
        avisoStatusEl.className = "feedback-erro";
        avisoStatusEl.style.marginBottom = "12px";
        const painelHab = document.getElementById("painelHabilidades");
        painelHab.parentNode.insertBefore(avisoStatusEl, painelHab);
      }
      if (statusExibido === "morto_sono_eterno") {
        avisoStatusEl.innerHTML = "💤 <strong>Você foi colocado(a) para dormir!</strong> Acompanhe o desfecho da noite no histórico abaixo.";
      } else if (statusExibido === "preso") {
        avisoStatusEl.innerHTML = "🔒 <strong>Você está detido(a) sob custódia do Detetive!</strong> Aguarde até ser libertado(a) ou o amanhecer.";
      }
      avisoStatusEl.style.display = "block";
    } else if (avisoStatusEl) {
      avisoStatusEl.style.display = "none";
    }

    let alertaSdEl = document.getElementById("alertaPrivadoSD");
    if (isSD && j.alerta_privado && s.fase !== "encerrada") {
      if (!alertaSdEl) {
        alertaSdEl = document.createElement("div");
        alertaSdEl.id = "alertaPrivadoSD";
        alertaSdEl.className = "feedback-erro";
        alertaSdEl.style.marginBottom = "12px";
        const painelHab = document.getElementById("painelHabilidades");
        painelHab.parentNode.insertBefore(alertaSdEl, painelHab);
      }
      alertaSdEl.innerHTML = `⚠️ <strong>Aviso Privado:</strong> ${j.alerta_privado}`;
      alertaSdEl.style.display = "block";
    } else if (alertaSdEl) {
      alertaSdEl.style.display = "none";
    }

    const btnDossie = document.getElementById("btnAbrirDossie");
    if (isDet) {
      dossieAtual = j.dossie_investigados || [];
      btnDossie.style.display = "block";
      btnDossie.innerText = `🔎 Ver Investigados (${dossieAtual.length}/2)`;
      if (document.getElementById("modalDossie").style.display === "flex") {
        renderizarConteudoDossie();
      }
    } else {
      btnDossie.style.display = "none";
    }

    popularSelects(p.jogadores || []);
    atualizarOpcoesSabotagem();
    alternarSelectPrisao();

    if (data.task_atual && elegivel &&
      ((s.fase === "habilidades" && !isSD) || (s.fase === "fechamento" && !isDet))) {
      MinigameEngine.iniciar(data.task_atual, salaId, jogadorId);
    } else {
      MinigameEngine.parar();
    }

    const exibirHab = (s.fase === "habilidades" && isSD && elegivel);
    document.getElementById("painelHabilidades").style.display = exibirHab ? "block" : "none";
    if (exibirHab) {
      document.getElementById("blocoSono").style.display = s.sono_usado ? "none" : "block";
      document.getElementById("blocoSabotagem").style.display = s.sabotagem_usada ? "none" : "block";
    }

    const catAtual = s.categoria_sorteada || "localizacao";
    document.getElementById("painelResposta").style.display =
      (s.fase === "pergunta" && elegivel) ? "block" : "none";
    document.getElementById("ordemTexto").innerText = `Revele seu atributo: ${formatarTexto(catAtual)}`;
    atualizarOpcoesResposta(catAtual, attrs, isSD, Boolean(s.mentira_usada), Boolean(data.ja_respondeu), rodadaExibida);
    document.getElementById("btnEnviarResp").disabled = Boolean(data.ja_respondeu);

    const exibirVoto = (s.fase === "votacao" && elegivel);
    document.getElementById("painelVotacao").style.display = exibirVoto ? "block" : "none";
    const statusVotoEl = document.getElementById("statusVoto");
    const btnVotoEl = document.getElementById("btnEnviarVoto");
    if (data.ja_votou) {
      statusVotoEl.style.color = "#4ade80";
      statusVotoEl.innerText = "Voto registrado!";
      btnVotoEl.disabled = true;
    } else {
      statusVotoEl.innerText = "";
      btnVotoEl.disabled = false;
    }

    const painelFech = document.getElementById("painelFechamento");
    painelFech.style.display = (s.fase === "fechamento" && isDet && statusExibido !== "morto_sono_eterno" && s.fase !== "encerrada") ? "block" : "none";
    if (isDet) {
      const restantes = Number(j.investigacoes_restantes ?? 0);
      document.getElementById("tituloInvDet").innerText = `1. Investigar Suspeito (restam ${restantes}/2 na partida)`;
      document.getElementById("btnInvestigar").disabled = Boolean(j.ja_investigou_rodada) || restantes <= 0;
    }

    renderizarHistoricoRodadas(s.historico_rodadas || []);
  } catch (_) { }
}

atualizar(true);
setInterval(() => atualizar(false), 2000);