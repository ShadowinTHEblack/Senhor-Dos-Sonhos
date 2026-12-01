const params = new URLSearchParams(window.location.search);
const salaId = params.get("sala") || "";

let seqMestre = 0;
let seqMestreAplicada = 0;

async function iniciarPartida() {
  await fetch(`/api/sala/${salaId}/iniciar`, { method: "POST" });
  atualizar(true);
}

async function abrirVotacao() {
  await fetch(`/api/sala/${salaId}/abrir_votacao`, { method: "POST" });
  atualizar(true);
}

async function atualizar(forcar = false) {
  if (!salaId) return;
  if (!forcar && document.hidden) return;

  const minhaSeq = ++seqMestre;
  try {
    const res = await fetch(`/api/sala/${salaId}/estado`);
    const data = await res.json();

    if (minhaSeq < seqMestreAplicada) return;
    seqMestreAplicada = minhaSeq;

    if (!data.ok) return;

    const s = data.sala;
    const p = data.publico;

    document.getElementById("tituloSala").innerText = `${s.nome} (${s.id}) — Cenário: ${s.cenario}`;
    document.getElementById("rodadaBadge").innerText = `Rodada: ${p.rodada}`;
    document.getElementById("horarioBadge").innerText = `Horário: ${p.horario}`;
    document.getElementById("faseBadge").innerText = `Fase: ${s.fase}`;
    document.getElementById("vencedorBadge").innerText = `Vencedor: ${p.vencedor}`;

    document.getElementById("btnIniciar").style.display = s.iniciada ? "none" : "inline-block";
    document.getElementById("btnVotacao").style.display = s.fase === "revelacao" ? "inline-block" : "none";

    if (s.fase === "pergunta") {
      document.getElementById("categoriaBox").innerText =
        `O Mestre ordena que mostrem: ${s.categoria_sorteada.toUpperCase()} (${s.respostas_count || 0}/${s.ativos_count || 5} responderam)`;
    } else if (s.fase === "revelacao") {
      document.getElementById("categoriaBox").innerText =
        `Respostas reveladas para: ${s.categoria_sorteada.toUpperCase()}`;
    } else if (s.fase === "votacao") {
      document.getElementById("categoriaBox").innerText =
        `Votação em andamento (${s.votos_count || 0}/${s.ativos_count || 5} votaram)`;
    } else {
      document.getElementById("categoriaBox").innerText = `Fase atual: ${s.fase}`;
    }

    const respBox = document.getElementById("respostasBox");
    if (s.revelacao_atual && s.revelacao_atual.length) {
      respBox.innerHTML = s.revelacao_atual.map(r =>
        `<div class="resp-item"><b>${r.nome}:</b> ${r.valor}</div>`
      ).join("");
    } else if (s.fase === "pergunta") {
      respBox.innerHTML = `<p>Aguardando todos os jogadores elegíveis responderem (${s.respostas_count || 0}/${s.ativos_count || 5})...</p>`;
    } else {
      respBox.innerHTML = "<p>Nenhuma resposta para exibir nesta fase.</p>";
    }

    document.getElementById("historicoBox").innerHTML = (p.historico_publico || [])
      .map(h => `<div class="evento"><b>[R${h.rodada}]</b> ${h.mensagem}</div>`)
      .join("");

    const metaMap = {};
    (s.jogadores_meta || []).forEach(m => metaMap[m.id] = m.papel);

    document.getElementById("jogadoresBox").innerHTML = (p.jogadores || [])
      .map(j => {
        const papelTxt = metaMap[j.id] && metaMap[j.id] !== "oculto" ? ` | Papel: <b>${metaMap[j.id]}</b>` : "";
        return `<div class="resp-item"><b>${j.nome}</b> — Status: <b>${j.status}</b>${papelTxt}</div>`;
      })
      .join("");
  } catch (_) {
    // Ignora falhas transitórias de rede
  }
}

atualizar(true);
setInterval(() => atualizar(false), 1500);