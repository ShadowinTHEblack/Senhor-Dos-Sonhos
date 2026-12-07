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
  senhor_dos_sonhos: "O rel\u{F3}gio corre at\u{E9} as 07:00 \u{2014} e os sonhos obedecem \u{E0} minha vontade.",
  sonhador: "Cada detalhe guarda um fio para despertar antes do amanhecer."
};

const IMAGENS_PAPEL = {
  detetive: { masculino: "/img/card_detetive.png", feminino: "/img/card_detetive_mulher.png" },
  senhor_dos_sonhos: { masculino: "/img/card_senhor_dos_sonhos.png", feminino: "/img/card_senhor_dos_sonhos.png" },
  sonhador: { masculino: "/img/card_sonhador.png", feminino: "/img/card_sonhador_mulher.png" }
};

const ICONES_ATTR = {
  localizacao: { icone: "\u{1F4CD}", rotulo: "Localiza\u{E7}\u{E3}o" },
  acao: { icone: "\u{26A1}", rotulo: "A\u{E7}\u{E3}o" },
  horario: { icone: "\u{1F552}", rotulo: "Hor\u{E1}rio" },
  profissao: { icone: "\u{1F4BC}", rotulo: "Profiss\u{E3}o" },
  item: { icone: "\u{2B50}", rotulo: "Item" }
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
          \u{1F4CD} Local: <b>${formatarTexto(a.localizacao)}</b><br>
          \u{26A1} A\u{E7}\u{E3}o: <b>${formatarTexto(a.acao)}</b><br>
          \u{1F552} Hor\u{E1}rio: <b>${formatarTexto(a.horario)}</b><br>
          \u{1F4BC} Profiss\u{E3}o: <b>${formatarTexto(a.profissao)}</b><br>
          \u{2B50} Item: <b>${formatarTexto(a.item)}</b>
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
      : '<option value="">Nenhum alvo ativo dispon\u{ED}vel</option>';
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
      : '<option value="">Nenhum alvo dispon\u{ED}vel</option>';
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
      ? "Sua mentira foi registrada! O aviso ao Mestre aparecer\u{E1} assim que todos responderem."
      : "Sua resposta j\u{E1} foi enviada nesta rodada. Aguardando os demais participantes...";
    return;
  }

  if (!isSD || mentiraUsada) {
    sel.innerHTML = `<option value="${valorCarta}">${formatarTexto(valorCarta)} (Sua carta)</option>`;
    dica.innerText = isSD
      ? "Voc\u{EA} j\u{E1} gastou sua mentira anteriormente; agora deve responder com o atributo da sua carta."
      : "Como Sonhador/Detetive, voc\u{EA} s\u{F3} pode responder com o atributo presente na sua carta.";
  } else {
    const outrasOpcoes = Array.from(new Set(listaRodada.filter(op => op && op !== valorCarta)));
    let html = `
      <option value="${valorCarta}">${formatarTexto(valorCarta)} (Sua carta \u{2014} Verdade)</option>
      <option value="MENTIRA|${valorCarta}">${formatarTexto(valorCarta)} (Usar Mentira falando a verdade \u{2014} 1x)</option>
    `;
    html += outrasOpcoes
      .map(op => `<option value="MENTIRA|${op}">${formatarTexto(op)} (Usar Mentira \u{2014} 1x)</option>`)
      .join("");
    sel.innerHTML = html;
    dica.innerText = "Como Senhor dos Sonhos, voc\u{EA} pode falar a verdade normalmente ou gastar sua Mentira (1x).";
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
      ? `<div style="margin-top:6px;"><strong>Decis\u{F5}es de Voto:</strong>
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
    mostrarFeedback("feedbackSD", "ok", "Sono Permanente preparado! O efeito ser\u{E1} aplicado na virada da rodada.");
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
      mostrarFeedback("feedbackSD", "erro", data.erro || "N\u{E3}o foi poss\u{ED}vel sabotar.");
    } else {
      mostrarFeedback("feedbackSD", "ok", "Sabotagem aplicada! A pergunta desta rodada ser\u{E1} sobre o atributo sabotado.");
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
        mostrarFeedback("feedbackResposta", "ok", "<strong>Mentira registrada!</strong> O aviso ser\u{E1} exibido ao Mestre assim que todos responderem.");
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
    mostrarFeedback("feedbackDetetive", "erro", "Nenhum participante dispon\u{ED}vel para investigar.");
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
      mostrarFeedback("feedbackDetetive", "erro", `N\u{E3}o foi poss\u{ED}vel investigar: ${data.erro || "a\u{E7}\u{E3}o indispon\u{ED}vel."}`);
    } else {
      if (data.dados && data.dados.dossie) {
        dossieAtual = data.dados.dossie;
      }
      mostrarFeedback(
        "feedbackDetetive",
        "ok",
        `<strong>Investiga\u{E7}\u{E3}o conclu\u{ED}da em ${nomeAlvo} (Rodada ${data.dados?.rodada || ""})!</strong> Os dados desta rodada foram salvos em <em>Ver Investigados</em>.`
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
    mostrarFeedback("feedbackDetetive", "erro", "Nenhum participante dispon\u{ED}vel para prender.");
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
      mostrarFeedback("feedbackDetetive", "erro", `Erro na decis\u{E3}o: ${data.erro || "n\u{E3}o foi poss\u{ED}vel concluir."}`);
    } else {
      const msgAcao = opcao === "prender"
        ? `Voc\u{EA} prendeu <strong>${nomeAlvo}</strong> e avan\u{E7}ou a rodada!`
        : opcao === "libertar"
          ? "Voc\u{EA} libertou o participante preso e avan\u{E7}ou a rodada!"
          : "Fechamento conclu\u{ED}do sem alterar pris\u{F5}es. Avan\u{E7}ando rodada...";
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
      document.getElementById("textoBloqueio").innerText = data.erro || "Este participante j\u{E1} foi escolhido por outro jogador.";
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
      document.getElementById("metaRodada").innerText = "In\u{ED}cio: 19:00";
      document.getElementById("metaHorario").innerText = "\u{1F552} 19:00";
      document.getElementById("metaStatus").innerText = "aguardando in\u{ED}cio";
      document.getElementById("frasePapel").innerText = "O sorteio ser\u{E1} revelado assim que o Mestre iniciar a partida.";

      const listaLobby = (p.jogadores || []).map(pl =>
        `<div class="attr-row">
          <div class="attr-icon">${pl.status === "conectado" ? "\u{1F7E2}" : "\u{26AA}"}</div>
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
      preso: "Preso (Sob Cust\u{F3}dia)",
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
        ? "\u{1F3C6} Vit\u{F3}ria dos Sonhadores e do Detetive!"
        : "\u{1F319} Vit\u{F3}ria do Senhor dos Sonhos!";
      document.getElementById("textoVitoria").innerText = s.mensagem_fim || (
        ganhouSonhadores
          ? "Amanheceu (07:00) \u{2014} O Senhor dos Sonhos estava detido e todos despertaram!"
          : "O Senhor dos Sonhos permaneceu livre at\u{E9} o amanhecer e ningu\u{E9}m mais conseguiu acordar!"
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
      const genero = (j.genero === "feminino") ? "feminino" : "masculino";
      const imgMap = IMAGENS_PAPEL[papel] || IMAGENS_PAPEL.sonhador;
      imgEl.src = imgMap[genero] || imgMap.masculino;
    }

    const metaRodadaEl = document.getElementById("metaRodada");
    metaRodadaEl.dataset.rodada = String(rodadaExibida);
    metaRodadaEl.innerText = s.fase === "encerrada"
      ? "Fim da Noite"
      : `Rodada ${rodadaExibida}/${totalRodadas}`;
    document.getElementById("metaHorario").innerText = `\u{1F552} ${horarioExibido}`;
    document.getElementById("metaStatus").innerText = `Status: ${mapaStatusBonito[statusExibido] || statusExibido}`;

    const attrs = j.atributos || {};
    document.getElementById("atributosBox").innerHTML = Object.entries(attrs)
      .map(([k, v]) => {
        const cfg = ICONES_ATTR[k] || { icone: "\u{2022}", rotulo: k };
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
        avisoStatusEl.innerHTML = "\u{1F4A4} <strong>Voc\u{EA} foi colocado(a) para dormir!</strong> Acompanhe o desfecho da noite no hist\u{F3}rico abaixo.";
      } else if (statusExibido === "preso") {
        avisoStatusEl.innerHTML = "\u{1F512} <strong>Voc\u{EA} est\u{E1} detido(a) sob cust\u{F3}dia do Detetive!</strong> Aguarde at\u{E9} ser libertado(a) ou o amanhecer.";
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
      alertaSdEl.innerHTML = `\u{26A0}\u{FE0F} <strong>Aviso Privado:</strong> ${j.alerta_privado}`;
      alertaSdEl.style.display = "block";
    } else if (alertaSdEl) {
      alertaSdEl.style.display = "none";
    }

    const btnDossie = document.getElementById("btnAbrirDossie");
    if (isDet) {
      dossieAtual = j.dossie_investigados || [];
      btnDossie.style.display = "block";
      btnDossie.innerText = `\u{1F50E} Ver Investigados (${dossieAtual.length}/2)`;
      if (document.getElementById("modalDossie").style.display === "flex") {
        renderizarConteudoDossie();
      }
    } else {
      btnDossie.style.display = "none";
    }

    popularSelects(p.jogadores || []);
    atualizarOpcoesSabotagem();
    alternarSelectPrisao();

    // SD tem task em habilidades (após agir), em pergunta (enquanto aguarda respostas), e fechamento
    // Outros: em habilidades (quando não SD) e fechamento (quando não Detetive)
    const sdTemTaskHabilidades = isSD && s.fase === "habilidades" && data.task_atual;
    const sdTemTaskPergunta = isSD && s.fase === "pergunta" && data.task_atual;
    const outrosTemTaskHabilidades = !isSD && s.fase === "habilidades" && data.task_atual;
    const temTaskFechamento = s.fase === "fechamento" && data.task_atual && !isDet;

    if (data.task_atual && elegivel && (sdTemTaskHabilidades || sdTemTaskPergunta || outrosTemTaskHabilidades || temTaskFechamento)) {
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
    // SD também deve responder na fase pergunta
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

    // Fallback final: garante que os painéis corretos estejam visíveis
    garantirPainelVisivel(s, j, data, s.fase, j?.papel, j?.status);

  } catch (err) {
    console.error('[jogador.js] Erro em atualizar():', err);
    // Fallback defensivo: tenta exibir painéis básicos mesmo com erro
    try {
      const fase = s?.fase;
      const papel = j?.papel;
      const status = j?.status;
      const isSD = papel === 'senhor_dos_sonhos';
      const elegivel = status === 'ativo' && fase !== 'encerrada';
      if (fase === 'habilidades' && isSD && elegivel) {
        const el = document.getElementById('painelHabilidades');
        if (el) el.style.display = 'block';
      }
      const sdTemTaskHabilidades = isSD && fase === 'habilidades' && data?.task_atual;
      const sdTemTaskPergunta = isSD && fase === 'pergunta' && data?.task_atual;
      const outrosTemTaskHabilidades = !isSD && fase === 'habilidades' && data?.task_atual;
      const temTaskFechamento = fase === 'fechamento' && data?.task_atual && !isDet;
      if (elegivel && (sdTemTaskHabilidades || sdTemTaskPergunta || outrosTemTaskHabilidades || temTaskFechamento)) {
        const el = document.getElementById('painelTask');
        if (el) el.style.display = 'block';
      }
    } catch (_) {}
  }
}

// Garante que os painéis corretos estejam visíveis baseados no estado do jogo
function garantirPainelVisivel(s, j, data, fase, papel, status) {
  const isSD = papel === 'senhor_dos_sonhos';
  const isDet = papel === 'detetive';
  const elegivel = status === 'ativo' && fase !== 'encerrada';

  // Painel de Habilidades (Senhor dos Sonhos)
  const painelHab = document.getElementById('painelHabilidades');
  if (painelHab) {
    const deveMostrarHab = fase === 'habilidades' && isSD && elegivel;
    painelHab.style.display = deveMostrarHab ? 'block' : 'none';
  }

  // Painel de Minigame/Task
  // SD: em habilidades (após agir), em pergunta (enquanto aguarda respostas), e fechamento
  // Outros: em habilidades (quando não SD) e fechamento (quando não Detetive)
  const painelTask = document.getElementById('painelTask');
  if (painelTask) {
    const taskAtual = data?.task_atual;
    const sdTemTaskHabilidades = isSD && fase === 'habilidades' && taskAtual;
    const sdTemTaskPergunta = isSD && fase === 'pergunta' && taskAtual;
    const outrosTemTaskHabilidades = !isSD && fase === 'habilidades' && taskAtual;
    const temTaskFechamento = fase === 'fechamento' && taskAtual && !isDet;
    const deveMostrarTask = elegivel && (sdTemTaskHabilidades || sdTemTaskPergunta || outrosTemTaskHabilidades || temTaskFechamento);
    painelTask.style.display = deveMostrarTask ? 'block' : 'none';
  }

  // Painel Resposta
  const painelResp = document.getElementById('painelResposta');
  if (painelResp) {
    painelResp.style.display = (fase === 'pergunta' && elegivel) ? 'block' : 'none';
  }

  // Painel Votação
  const painelVot = document.getElementById('painelVotacao');
  if (painelVot) {
    painelVot.style.display = (fase === 'votacao' && elegivel) ? 'block' : 'none';
  }

  // Painel Fechamento (Detetive)
  const painelFech = document.getElementById('painelFechamento');
  if (painelFech) {
    painelFech.style.display = (fase === 'fechamento' && isDet && elegivel && fase !== 'encerrada') ? 'block' : 'none';
  }

  // Esconder painéis se jogador bloqueado
  const bloqueado = status === 'morto_sono_eterno' || status === 'preso';
  if (bloqueado) {
    const painels = ['painelHabilidades', 'painelTask', 'painelResposta', 'painelVotacao', 'painelFechamento'];
    painels.forEach(id => {
      const el = document.getElementById(id);
      if (el) el.style.display = 'none';
    });
  }
}

function abrirModalGenero() {
  const modal = document.getElementById("modalGenero");
  const btns = modal.querySelectorAll(".btn-genero");
  let generoSelecionado = "masculino";

  btns.forEach(btn => {
    btn.onclick = () => {
      generoSelecionado = btn.dataset.genero;
      btns.forEach(b => b.classList.remove("selecionado"));
      btn.classList.add("selecionado");
      document.getElementById("erroGenero").innerText = "";
    };
  });

  btns[0].classList.add("selecionado");
  modal.style.display = "flex";
}

async function confirmarGenero() {
  const generoSelecionado = document.querySelector(".btn-genero.selecionado")?.dataset.genero || "masculino";
  const token = sessionStorage.getItem(`sds_token_${salaId}_${jogadorId}`);
  if (!token) return;

  try {
    const res = await fetch(`/api/sala/${salaId}/entrar`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ jogador_id: jogadorId, genero: generoSelecionado, token }),
    });
    const data = await res.json();
    if (!data.ok) {
      document.getElementById("erroGenero").innerText = data.erro || "Erro ao confirmar gênero.";
      return;
    }
    document.getElementById("modalGenero").style.display = "none";
    atualizar(true);
    setInterval(() => atualizar(false), 2000);
  } catch (err) {
    console.error('[jogador.js] Erro ao confirmar gênero:', err);
    document.getElementById("erroGenero").innerText = "Erro de conexão. Tente novamente.";
  }
}

// Verifica se o jogador já confirmou o gênero (token válido no sessionStorage)
function jaConfirmouGenero() {
  const tokenKey = `sds_token_${salaId}_${jogadorId}`;
  const token = sessionStorage.getItem(tokenKey);
  return !!token;
}

// Inicialização segura com tratamento de erro global
console.log('[jogador.js] Script carregado, verificando sessão...');

function iniciarJogo() {
  const generoConfirmado = jaConfirmouGenero();
  if (!generoConfirmado) {
    console.log('[jogador.js] Gênero não confirmado, abrindo modal...');
    abrirModalGenero();
  } else {
    console.log('[jogador.js] Sessão válida, iniciando polling...');
    atualizar(true);
    setInterval(() => atualizar(false), 2000);
    console.log('[jogador.js] Inicialização completa, polling iniciado');
  }
}

try {
  iniciarJogo();
} catch (err) {
  console.error('[jogador.js] Erro na inicialização:', err);
}