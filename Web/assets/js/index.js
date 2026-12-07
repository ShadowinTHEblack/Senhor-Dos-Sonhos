
        async function criarSala() {
            const jogadores = [];
            for (let i = 1; i <= 5; i++) {
                const nome = document.getElementById(`j${i}`).value;
                jogadores.push(nome);
            }
            const payload = {
                nome: document.getElementById("nomeSala").value,
                cenario: document.getElementById("cenarioSala").value,
                modo_votacao: document.getElementById("modoVoto").value,
                jogadores,
            };
            const res = await fetch("/api/salas", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload),
            });
            const data = await res.json();
            if (data.ok) {
                carregarSalas();
            }
        }

        async function carregarSalas() {
            const res = await fetch("/api/salas");
            const data = await res.json();
            const box = document.getElementById("listaSalas");
            if (!data.salas.length) {
                box.innerHTML = "<p>Nenhuma sala criada ainda.</p>";
                return;
            }
            box.innerHTML = data.salas.map(s => {
                const ocupados = (s.ocupados || []).map(String);
                return `
          <div class="sala-item">
            <strong>${s.nome}</strong> (${s.id}) — Cenário: <b>${s.cenario}</b> | Voto: <b>${s.modo_votacao}</b>
            <div class="row" style="margin-top: 10px;">
              <button class="espectar" onclick="window.location='/mestre?sala=${s.id}'">Espectar Sala / Tela do Mestre</button>
              ${s.jogadores.map(j => {
                    const jaOcupado = ocupados.includes(String(j.id));
                    return `
                  <button class="secundario" ${jaOcupado ? "disabled" : ""} onclick="abrirModalEntrar('${s.id}', ${j.id}, '${j.nome}')">
                    ${jaOcupado ? `${j.nome} (Já escolhido)` : `Entrar: ${j.nome}`}
                  </button>
                `;
                }).join("")}
            </div>
          </div>
        `;
            }).join("");
        }
let entrarSalaId = "";
let entrarJogadorId = 0;
let entrarGenero = "masculino";

function abrirModalEntrar(salaId, jogadorId, jogadorNome) {
  entrarSalaId = salaId;
  entrarJogadorId = jogadorId;
  document.getElementById("modalEntrarTitulo").innerText = `Entrar na Sala ${salaId}`;
  document.getElementById("modalEntrarNome").innerText = jogadorNome;
  document.querySelectorAll("#modalEntrar .btn-genero").forEach(btn => {
    btn.classList.remove("selecionado");
    if (btn.dataset.genero === entrarGenero) btn.classList.add("selecionado");
  });
  document.getElementById("erroEntrar").innerText = "";
  document.getElementById("modalEntrar").style.display = "flex";
}

function selecionarGeneroEntrar(genero) {
  entrarGenero = genero;
  document.querySelectorAll("#modalEntrar .btn-genero").forEach(btn => {
    btn.classList.toggle("selecionado", btn.dataset.genero === genero);
  });
}

async function confirmarEntrar() {
  const btn = document.getElementById("btnConfirmarEntrar");
  btn.disabled = true;
  btn.innerText = "Entrando...";
  try {
    // Use the same deterministic token as jogador.js: sds_token_${salaId}_${jogadorId}
    const tokenKey = `sds_token_${entrarSalaId}_${entrarJogadorId}`;
    let token = sessionStorage.getItem(tokenKey);
    if (!token) {
      token = `${Date.now()}_${Math.random().toString(36).slice(2, 9)}`;
      sessionStorage.setItem(tokenKey, token);
    }
    const res = await fetch(`/api/sala/${entrarSalaId}/entrar`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ jogador_id: entrarJogadorId, genero: entrarGenero, token }),
    });
    const data = await res.json();
    if (!data.ok) {
      document.getElementById("erroEntrar").innerText = data.erro || "Erro ao entrar na sala.";
      btn.disabled = false;
      btn.innerText = "Confirmar e Entrar";
      return;
    }
    document.getElementById("modalEntrar").style.display = "none";
    window.location.href = `/jogador?sala=${entrarSalaId}&id=${entrarJogadorId}`;
  } catch (err) {
    document.getElementById("erroEntrar").innerText = "Erro de conexão.";
    btn.disabled = false;
    btn.innerText = "Confirmar e Entrar";
  }
}

document.addEventListener("click", (e) => {
  if (e.target.closest("#modalEntrar .btn-genero")) {
    selecionarGeneroEntrar(e.target.closest(".btn-genero").dataset.genero);
  }
});

carregarSalas();
setInterval(carregarSalas, 3000);

