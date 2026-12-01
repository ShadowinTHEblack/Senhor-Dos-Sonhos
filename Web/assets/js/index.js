
        async function criarSala() {
            const payload = {
                nome: document.getElementById("nomeSala").value,
                cenario: document.getElementById("cenarioSala").value,
                modo_votacao: document.getElementById("modoVoto").value,
                jogadores: [
                    document.getElementById("j1").value,
                    document.getElementById("j2").value,
                    document.getElementById("j3").value,
                    document.getElementById("j4").value,
                    document.getElementById("j5").value,
                ],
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
                  <button class="secundario" ${jaOcupado ? "disabled" : ""} onclick="window.location='/jogador?sala=${s.id}&id=${j.id}'">
                    ${jaOcupado ? `${j.nome} (Já escolhido)` : `Entrar: ${j.nome}`}
                  </button>
                `;
                }).join("")}
            </div>
          </div>
        `;
            }).join("");
        }

        carregarSalas();
        setInterval(carregarSalas, 3000);
    
