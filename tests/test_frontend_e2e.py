import os
import subprocess
import sys
import time
import urllib.request
from playwright.sync_api import sync_playwright

PORT = 5055
BASE_URL = f"http://127.0.0.1:{PORT}"


def aguardar_servidor(timeout=15):
    inicio = time.time()
    while time.time() - inicio < timeout:
        try:
            with urllib.request.urlopen(f"{BASE_URL}/api/salas", timeout=1) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.3)
    return False


def main():
    proc = subprocess.Popen(
        [
            sys.executable,
            "-c",
            f"import sys; sys.path.insert(0, 'Server'); import app; app.app.run(host='127.0.0.1', port={PORT}, debug=False, use_reloader=False)",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )

    try:
        assert aguardar_servidor(), "Servidor Flask nao subiu a tempo na porta 5055"
        erros_js = []

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            contextos = [browser.new_context() for _ in range(6)]
            paginas = [ctx.new_page() for ctx in contextos]

            for idx, pg in enumerate(paginas):
                pg.on("pageerror", lambda err, i=idx: erros_js.append(f"[Aba {i} pageerror] {err}"))
                pg.on("console", lambda msg, i=idx: erros_js.append(f"[Aba {i} console] {msg.text}") if msg.type == "error" else None)
                pg.on(
                    "response",
                    lambda res, i=idx: erros_js.append(f"[Aba {i} HTTP {res.status}] {res.url}")
                    if res.status >= 400
                    else None,
                )

            mestre_pg = paginas[0]
            jogadores_pg = paginas[1:]

            # 1. Criar sala e abrir Mestre
            mestre_pg.goto(BASE_URL)
            mestre_pg.wait_for_load_state("networkidle")
            sala = mestre_pg.evaluate(
                """async () => {
                const r = await fetch('/api/salas', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}' });
                return await r.json();
            }"""
            )
            sala_id = sala.get("id") or sala.get("sala", {}).get("id")
            assert sala_id, f"Falha ao criar sala: {sala}"
            print(f"Sala criada: {sala_id}")

            mestre_pg.goto(f"{BASE_URL}/mestre?sala={sala_id}")
            mestre_pg.wait_for_load_state("networkidle")

            # 2. Entrar os 5 jogadores (1, 2 e 3 feminino; 4 e 5 masculino)
            for j_id in range(1, 6):
                pg = jogadores_pg[j_id - 1]
                genero = "feminino" if j_id <= 3 else "masculino"
                pg.goto(BASE_URL)
                pg.wait_for_load_state("networkidle")
                res_entrar = pg.evaluate(
                    """async ({salaId, jogadorId, genero}) => {
                    const token = Date.now() + '_' + Math.random().toString(36).slice(2, 9);
                    const r = await fetch(`/api/sala/${salaId}/entrar`, {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({ jogador_id: jogadorId, genero, token })
                    });
                    const data = await r.json();
                    sessionStorage.setItem(`sds_token_${salaId}_${jogadorId}`, token);
                    localStorage.setItem(`sds_token_${salaId}_${jogadorId}`, token);
                    return { status: r.status, data };
                }""",
                    {"salaId": sala_id, "jogadorId": j_id, "genero": genero},
                )
                assert res_entrar["status"] == 200, f"Erro ao entrar jogador {j_id}: {res_entrar}"
                pg.goto(f"{BASE_URL}/jogador?sala={sala_id}&id={j_id}")
                pg.wait_for_load_state("networkidle")

            time.sleep(1.5)

            # 3. Mestre inicia a partida
            btn_iniciar = mestre_pg.locator("#btnIniciar, button:has-text('Iniciar')").first
            btn_iniciar.click()

            # Aguardar todas as abas dos jogadores receberem a atualização (polling 2s + margem)
            time.sleep(3.5)
            for pg in jogadores_pg:
                pg.wait_for_load_state("networkidle")

            # 4. Verificar estado inicial: SD deve ver painelHabilidades, outros devem ver painelTask
            sd_jogador_id = None
            for j_id in range(1, 6):
                pg = jogadores_pg[j_id - 1]
                info = pg.evaluate(
                    """() => {
                    const pHab = document.getElementById('painelHabilidades');
                    const pTask = document.getElementById('painelTask');
                    const pResp = document.getElementById('painelResposta');
                    const habStyle = pHab ? getComputedStyle(pHab) : null;
                    const taskStyle = pTask ? getComputedStyle(pTask) : null;
                    const respStyle = pResp ? getComputedStyle(pResp) : null;
                    return {
                        titulo: document.getElementById('nomeJogador')?.innerText || '',
                        papel: document.getElementById('pillPapel')?.innerText || '',
                        habVisivel: pHab ? habStyle.display !== 'none' : false,
                        taskVisivel: pTask ? taskStyle.display !== 'none' : false,
                        respVisivel: pResp ? respStyle.display !== 'none' : false,
                    };
                }"""
                )
                print(f"Jogador {j_id} (inicial): {info}")
                assert "Conectando" not in info["titulo"], f"Jogador {j_id} travado em Conectando!"
                is_sd = "senhor dos sonhos" in info["papel"].lower()
                if is_sd:
                    assert info["habVisivel"], f"SD deve ver painelHabilidades: {info}"
                    sd_jogador_id = j_id
                else:
                    assert info["taskVisivel"], f"Não-SD deve ver painelTask: {info}"
                assert not info["respVisivel"], f"Ninguém deve ver painelResposta na fase habilidades: {info}"
            assert sd_jogador_id is not None, "SD não encontrado nos jogadores"

            # 5. SD usa habilidade "pular" para avançar para fase pergunta
            sd_pg = jogadores_pg[sd_jogador_id - 1]

            # Clicar em "Seguir para a Pergunta"
            sd_pg.locator("#btnPularHab").click()
            time.sleep(2.0)
            for pg in jogadores_pg:
                pg.wait_for_load_state("networkidle")

            # 6. Verificar fase pergunta: TODOS (incluindo SD) devem ver painelResposta
            for j_id in range(1, 6):
                pg = jogadores_pg[j_id - 1]
                info = pg.evaluate(
                    """() => {
                    const pResp = document.getElementById('painelResposta');
                    const pTask = document.getElementById('painelTask');
                    const pHab = document.getElementById('painelHabilidades');
                    const respStyle = pResp ? getComputedStyle(pResp) : null;
                    const taskStyle = pTask ? getComputedStyle(pTask) : null;
                    const habStyle = pHab ? getComputedStyle(pHab) : null;
                    return {
                        titulo: document.getElementById('nomeJogador')?.innerText || '',
                        papel: document.getElementById('pillPapel')?.innerText || '',
                        respVisivel: pResp ? respStyle.display !== 'none' : false,
                        taskVisivel: pTask ? taskStyle.display !== 'none' : false,
                        habVisivel: pHab ? habStyle.display !== 'none' : false,
                    };
                }"""
                )
                print(f"Jogador {j_id} (pergunta): {info}")
                assert "Conectando" not in info["titulo"], f"Jogador {j_id} travado em Conectando!"
                assert info["respVisivel"], f"Todos devem ver painelResposta na fase pergunta: {info}"
                assert not info["habVisivel"], f"painelHabilidades deve estar oculto na fase pergunta: {info}"
                # SD deve ter task enquanto aguarda outros responderem
                is_sd = "senhor dos sonhos" in info["papel"].lower()
                if is_sd:
                    assert info["taskVisivel"], f"SD deve ver painelTask após agir na fase habilidades: {info}"

            # 6b. Todos os jogadores respondem na fase pergunta (usando seu atributo real)
            for j_id in range(1, 6):
                pg = jogadores_pg[j_id - 1]
                pg.evaluate(
                    """async ({salaId, jogadorId}) => {
                    const token = sessionStorage.getItem(`sds_token_${salaId}_${jogadorId}`);
                    // Obter o valor do select de resposta
                    const select = document.getElementById('respostaSelect');
                    const valor = select ? select.value : '';
                    if (!valor) return { ok: false, erro: 'sem valor' };
                    const r = await fetch(`/api/sala/${salaId}/responder`, {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({ jogador_id: jogadorId, valor, token })
                    });
                    return await r.json();
                }""",
                    {"salaId": sala_id, "jogadorId": j_id},
                )
            time.sleep(2.5)
            for pg in jogadores_pg:
                pg.wait_for_load_state("networkidle")

            # 7. Mestre abre votação e verifica fechamento
            mestre_pg.locator("#btnVotacao, button:has-text('Abrir')").first.click()
            time.sleep(1.5)

            # Simular todos votando "abstencao" via API para avançar
            for j_id in range(1, 6):
                pg = jogadores_pg[j_id - 1]
                pg.evaluate(
                    """async ({salaId, jogadorId}) => {
                    const token = sessionStorage.getItem(`sds_token_${salaId}_${jogadorId}`);
                    await fetch(`/api/sala/${salaId}/votar`, {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({ jogador_id: jogadorId, alvo: 'abstencao', token })
                    });
                }""",
                    {"salaId": sala_id, "jogadorId": j_id},
                )
            time.sleep(2.0)
            for pg in jogadores_pg:
                pg.wait_for_load_state("networkidle")

            # 8. Verificar fase fechamento: SD e Sonhadores devem ter task, Detetive vê painelFechamento
            for j_id in range(1, 6):
                pg = jogadores_pg[j_id - 1]
                info = pg.evaluate(
                    """() => {
                    const pTask = document.getElementById('painelTask');
                    const pFech = document.getElementById('painelFechamento');
                    const taskStyle = pTask ? getComputedStyle(pTask) : null;
                    const fechStyle = pFech ? getComputedStyle(pFech) : null;
                    return {
                        titulo: document.getElementById('nomeJogador')?.innerText || '',
                        papel: document.getElementById('pillPapel')?.innerText || '',
                        taskVisivel: pTask ? taskStyle.display !== 'none' : false,
                        fechVisivel: pFech ? fechStyle.display !== 'none' : false,
                    };
                }"""
                )
                print(f"Jogador {j_id} (fechamento): {info}")
                is_det = "detetive" in info["papel"].lower()
                is_sd = "senhor dos sonhos" in info["papel"].lower()
                if is_det:
                    assert info["fechVisivel"], f"Detetive deve ver painelFechamento: {info}"
                else:
                    assert info["taskVisivel"], f"SD/Sonhadores devem ver painelTask no fechamento: {info}"

            assert not erros_js, "Erros no navegador:\n" + "\n".join(erros_js)
            print("SUCESSO TOTAL E2E (6 ABAS REAIS)!")
            browser.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()


if __name__ == "__main__":
    main()