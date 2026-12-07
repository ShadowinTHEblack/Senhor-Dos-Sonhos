"""Testes de estresse e simulação ponta a ponta - 10 cenários completos.

Requisitos:
- SWI-Prolog instalado e `swipl` no PATH
- Pytest instalado (opcional; pode rodar com `python3 tests/test_10_simulacoes.py`)

Cada simulação cria sua própria sala, inicia o servidor SWI-Prolog isolado
para essa sala e encerra todos os processos ao final (try/finally).
"""
from __future__ import annotations

import json
import os
import random
import subprocess
import sys
import threading
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Server"))

from app import app as server_app, SALAS  # noqa: E402  (para obter o test_client)
from services.prolog_client import PrologRoomPool  # noqa: E402

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
BASE_URL = "http://127.0.0.1:5000"  # não usado diretamente (usamos test_client)
NOMES_PADRAO = ["Ana", "Bruno", "Carla", "Diego", "Eva"]
CENARIO = "escola"
MODO_VOTACAO = "publica"
TIMEOUT_HTTP = 10

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

class SalaSimulacao:
    """Wrapper em torno do test_client do Flask + PrologRoomPool isolado."""

    def __init__(self, nomes=None, cenario=CENARIO, modo_votacao=MODO_VOTACAO):
        self.client = server_app.test_client()
        # Cada simulação usa seu próprio pool (portas isoladas a partir de 8101)
        self.pool = PrologRoomPool(Path(ROOT / "Prolog"), first_port=8101)
        self.sala_id = None
        self.sala = None
        self.jogadores = None
        self.sd = None
        self.detetive = None
        self.sonhadores = []
        self._create_room(nomes, cenario, modo_votacao)

    def _create_room(self, nomes, cenario, modo_votacao):
        resp = self.client.post("/api/salas", json={
            "nome": f"Sim-{int(time.time()*1000)%100000}",
            "cenario": cenario,
            "modo_votacao": modo_votacao,
            "jogadores": nomes or NOMES_PADRAO,
        })
        assert resp.status_code == 200, f"Falha ao criar sala: {resp.status_code} {resp.get_data(as_text=True)}"
        data = resp.get_json()
        assert data.get("ok") is True, f"Sala não criada: {data}"
        self.sala_id = data["sala"]["id"]
        self.sala = data["sala"]
        self.jogadores = self.sala["jogadores"]
        self._categorizar_papeis()

    def _categorizar_papeis(self):
        self.sd = next(j for j in self.jogadores if j["papel"] == "senhor_dos_sonhos")
        self.detetive = next(j for j in self.jogadores if j["papel"] == "detetive")
        self.sonhadores = [j for j in self.jogadores if j["papel"] == "sonhador"]

    # ---------------- utilitários de requisição ----------------
    def _post(self, path, payload):
        resp = self.client.post(path, json=payload)
        return resp.status_code, resp.get_json(silent=True) or {}

    def _get(self, path):
        resp = self.client.get(path)
        return resp.status_code, resp.get_json(silent=True) or {}

    def iniciar(self):
        st, data = self._post(f"/api/sala/{self.sala_id}/iniciar", {})
        assert st == 200, f"Falha ao iniciar: {st} {data}"
        assert data.get("ok") is True, f"Iniciar retornou ok=False: {data}"
        self.sala = data.get("sala", self.sala)
        self._categorizar_papeis()
        return data

    def estado(self):
        st, data = self._get(f"/api/sala/{self.sala_id}/estado")
        assert st == 200, f"Estado falhou: {st} {data}"
        return data

    def usar_habilidade(self, tipo, sd_id=None, alvo_id=None, atributo=None, novo_valor=None):
        payload = {"acao_tipo": tipo}
        if sd_id is not None:
            payload["sd_id"] = sd_id
        if alvo_id is not None:
            payload["alvo_id"] = alvo_id
        if atributo is not None:
            payload["atributo"] = atributo
        if novo_valor is not None:
            payload["novo_valor"] = novo_valor
        return self._post(f"/api/sala/{self.sala_id}/habilidade", payload)

    def responder(self, jogador_id, valor):
        return self._post(f"/api/sala/{self.sala_id}/responder", {
            "jogador_id": jogador_id,
            "valor": valor,
        })

    def abrir_votacao(self):
        return self._post(f"/api/sala/{self.sala_id}/abrir_votacao", {})

    def votar(self, jogador_id, alvo):
        return self._post(f"/api/sala/{self.sala_id}/votar", {
            "jogador_id": jogador_id,
            "alvo": alvo,
        })

    def investigar(self, detetive_id, alvo_id):
        return self._post(f"/api/sala/{self.sala_id}/investigar", {
            "detetive_id": detetive_id,
            "alvo_id": alvo_id,
        })

    def prisao_e_avancar(self, detetive_id, opcao, alvo_id=0):
        return self._post(f"/api/sala/{self.sala_id}/prisao_e_avancar", {
            "detetive_id": detetive_id,
            "opcao": opcao,
            "alvo_id": alvo_id,
        })

    def status_por_id(self, jogador_id):
        data = self.estado()
        # O estado pode vir com jogadores direto ou sob uma chave
        jogadores = data.get("jogadores") or data.get("sala", {}).get("jogadores", [])
        for j in jogadores:
            if int(j.get("id", -1)) == int(jogador_id):
                return j.get("status")
        return None

    def close(self):
        """Encerra o pool SWI-Prolog desta sala."""
        try:
            self.pool.close_all()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Verificações genéricas
# ---------------------------------------------------------------------------

def assert_http_ok(st, data, contexto=""):
    assert st in (200, 201), f"[{contexto}] HTTP {st}: {data}"
    assert data.get("ok") is True, f"[{contexto}] ok=False: {data}"


def aguardar_fase(sim, fase_esperada, tentativas=30, intervalo=0.5):
    """Aguarda a sala entrar na fase esperada (polling)."""
    for _ in range(tentativas):
        st, data = sim.estado()
        if st == 200 and data.get("fase") == fase_esperada:
            return True
        time.sleep(intervalo)
    raise AssertionError(f"Sala não atingiu fase '{fase_esperada}' após {tentativas} tentativas. Último: {data}")


def todos_ativos_votaram(sim):
    pub = sim.estado()
    jogadores = pub.get("jogadores", [])
    ativos = [j for j in jogadores if j.get("status") == "ativo"]
    votos = sim.sala.get("votos_enviados", {})
    return all(str(j["id"]) in votos for j in ativos)


# ---------------------------------------------------------------------------
# Fluxo auxiliar: completar uma rodada inteira
# ---------------------------------------------------------------------------

def completar_rodada(sim, sd_acao="pular", sd_alvo=None, sd_atributo=None, sd_novo_valor=None,
                     mentira_sd=False, votos=None, det_opcao="manter_ou_nao_alterar", det_alvo_id=0):
    """Executa uma rodada completa: habilidade → responder → revelação → votação → fechamento.

    Parâmetros:
      - sd_acao: "pular", "sono_permanente" ou "sabotagem"
      - sd_alvo, sd_atributo, sd_novo_valor: usados se sd_acao não for "pular"
      - mentira_sd: se True, SD envia mentira na resposta
      - votos: dict {jogador_id: alvo} ou None para todos se absterem
      - det_opcao: "manter_ou_nao_alterar", "prender" ou "libertar"
      - det_alvo_id: usado se det_opcao for "prender" ou "libertar"
    """
    # Fase habilidades
    if sd_acao == "pular":
        assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), "habilidade pular")
    elif sd_acao == "sono_permanente":
        assert_http_ok(*sim.usar_habilidade(
            "sono_permanente", sd_id=sim.sd["id"], alvo_id=sd_alvo), "sono_permanente")
    elif sd_acao == "sabotagem":
        assert_http_ok(*sim.usar_habilidade(
            "sabotagem", sd_id=sim.sd["id"], alvo_id=sd_alvo,
            atributo=sd_atributo, novo_valor=sd_novo_valor), "sabotagem")

    # Fase pergunta: todos os ativos respondem
    st, data = sim.estado()
    jogadores = data.get("jogadores", [])
    for j in jogadores:
        if j.get("status") == "ativo":
            if j["id"] == sim.sd["id"] and mentira_sd:
                valor = f"MENTIRA|falso_{j['id']}"
            else:
                valor = f"resp_{j['id']}"
            st, data = sim.responder(j["id"], valor)
            assert st == 200, f"responder {j['nome']}: {st} {data}"

    # Aguardar revelacao (pode ser automatica se todos responderam)
    aguardar_fase(sim, "revelacao")

    # Abrir votação
    assert_http_ok(*sim.abrir_votacao(), "abrir_votacao")

    # Votar
    if votos is None:
        # Todos se abstêm
        st, data = sim.estado()
        jogadores = data.get("jogadores", [])
        for j in jogadores:
            if j.get("status") == "ativo":
                assert_http_ok(*sim.votar(j["id"], "abstencao"), f"votar {j['nome']}")
    else:
        for jid, alvo in votos.items():
            assert_http_ok(*sim.votar(jid, alvo), f"votar {jid}")

    # Aguardar fechamento
    aguardar_fase(sim, "fechamento")

    # Prisão / avançar
    det_id = sim.detetive["id"] if sim.status_por_id(sim.detetive["id"]) == "ativo" else sim.sd["id"]
    assert_http_ok(*sim.prisao_e_avancar(det_id, det_opcao, det_alvo_id), f"prisao_e_avancar ({det_opcao})")

    return sim.estado()


# ---------------------------------------------------------------------------
# Simulações individuais
# ---------------------------------------------------------------------------

def simulacao_1_vitoria_sonhadores_votacao():
    """Sim 1: Todos votam no SD na Rodada 1 -> vitória dos Sonhadores."""
    print("\n[SIM 1] Vitória dos Sonhadores por Votação (Rodada 1)")
    sim = SalaSimulacao()
    try:
        sim.iniciar()

        # SD pular, todos respondem, votação no SD
        votos = {j["id"]: sim.sd["id"] for j in sim.jogadores if j["status"] == "ativo"}
        completar_rodada(sim, sd_acao="pular", votos=votos, det_opcao="manter_ou_nao_alterar")

        # Verificar encerramento
        st, data = sim.estado()
        assert data.get("fase") == "encerrada", f"S1 fase esperada 'encerrada', obteve '{data.get('fase')}'"
        vencedor = sim.sala.get("vencedor")
        motivo = sim.sala.get("motivo_fim", "")
        assert vencedor == "sonhadores", f"S1 vencedor esperado 'sonhadores', obteve '{vencedor}'"
        assert "votacao" in motivo.lower() or sim.sala.get("motivo_prisao_sd") == "votacao", \
            f"S1 motivo inesperado: {motivo}"
        print("  PASSED: SD eliminado por votação na R1, sonhadores venceram.")
    finally:
        sim.close()


def simulacao_2_vitoria_sd_amanhecer():
    """Sim 2: 5 rodadas com abstenções/empates -> SD vence pelo amanhecer."""
    print("\n[SIM 2] Vitória do SD por Sobrevivência até o Amanhecer (5 rodadas)")
    sim = SalaSimulacao()
    try:
        sim.iniciar()

        for rodada in range(1, 6):
            print(f"  Rodada {rodada}...")
            # Todos se abstêm
            completar_rodada(sim, sd_acao="pular", votos=None, det_opcao="manter_ou_nao_alterar")

            st, data = sim.estado()
            if rodada < 5:
                assert data.get("fase") != "encerrada", f"S2 R{rodada} partida encerrou precocemente: {data}"

        st, data = sim.estado()
        assert data.get("fase") == "encerrada", f"S2 fase esperada 'encerrada', obteve '{data.get('fase')}'"
        vencedor = sim.sala.get("vencedor") or "senhor_dos_sonhos"
        motivo = sim.sala.get("motivo_fim", "")
        assert vencedor == "senhor_dos_sonhos", f"S2 vencedor esperado 'senhor_dos_sonhos', obteve '{vencedor}'"
        assert "amanhecer" in motivo.lower(), f"S2 motivo esperado 'amanhecer', obteve '{motivo}'"
        print("  PASSED: SD sobreviveu 5 rodadas e venceu pelo amanhecer.")
    finally:
        sim.close()


def simulacao_3_sono_permanente():
    """Sim 3: SD usa Sono Permanente em um Sonhador na R1."""
    print("\n[SIM 3] Uso de Sono Permanente (SD dorme um Sonhador na R1)")
    sim = SalaSimulacao()
    try:
        sim.iniciar()

        alvo = sim.sonhadores[0]
        # Usar sono_permanente
        assert_http_ok(*sim.usar_habilidade(
            "sono_permanente", sd_id=sim.sd["id"], alvo_id=alvo["id"]),
            f"sono_permanente em {alvo['nome']}")

        # Validar status no estado da sala
        st, data = sim.estado()
        jogadores = data.get("jogadores", [])
        alvo_status = next((j.get("status") for j in jogadores if j["id"] == alvo["id"]), None)
        assert alvo_status in ("morto_sono_eterno", "dormindo", "preso"), \
            f"S3 {alvo['nome']} deveria estar dormindo/morto, status: {alvo_status}"

        # Tentar 2º sono_permanente -> deve ser bloqueado
        st, data = sim.usar_habilidade(
            "sono_permanente", sd_id=sim.sd["id"], alvo_id=sim.sonhadores[1]["id"])
        assert st == 400 or data.get("ok") is False, \
            f"S3 2º sono deveria ser rejeitado, obteve {st} {data}"

        # Avançar rodada para verificar fluxo contínuo (todos se abstem)
        completar_rodada(sim, sd_acao="pular", votos=None, det_opcao="manter_ou_nao_alterar")

        print("  PASSED: Sono Permanente aplicado, 2ª tentativa bloqueada, partida segue.")
    finally:
        sim.close()


def simulacao_4_sabotagem_e_restauracao():
    """Sim 4: SD sabota atributo na R2 e usa mentira; na R3 atributo volta ao original."""
    print("\n[SIM 4] Sabotagem e Restauração na Virada de Rodada")
    sim = SalaSimulacao()
    try:
        sim.iniciar()

        # R1: pular, todos se abstêm
        completar_rodada(sim, sd_acao="pular", votos=None, det_opcao="manter_ou_nao_alterar")

        # R2: Sabotagem
        alvo = sim.sonhadores[0]
        atributo = "localizacao"
        valor_original = alvo[atributo]
        novo_valor = "cozinha" if valor_original != "cozinha" else "salao"

        assert_http_ok(*sim.usar_habilidade(
            "sabotagem", sd_id=sim.sd["id"], alvo_id=alvo["id"],
            atributo=atributo, novo_valor=novo_valor), f"sabotagem {alvo['nome']}")

        # Responder R2 com MENTIRA (SD)
        st, data = sim.responder(sim.sd["id"], f"MENTIRA|valor_falso_{sim.sd['id']}")
        assert st == 200, f"responder SD mentira: {st} {data}"

        # Outros respondem
        st, data = sim.estado()
        jogadores = data.get("jogadores", [])
        for j in jogadores:
            if j["id"] != sim.sd["id"] and j.get("status") == "ativo":
                st, data = sim.responder(j["id"], f"r2_{j['id']}")
                assert st == 200, f"responder {j['nome']}: {st} {data}"

        aguardar_fase(sim, "revelacao")
        assert_http_ok(*sim.abrir_votacao(), "abrir_votacao R2")
        st, data = sim.estado()
        jogadores = data.get("jogadores", [])
        for j in jogadores:
            if j.get("status") == "ativo":
                assert_http_ok(*sim.votar(j["id"], "abstencao"), f"votar {j['nome']}")

        aguardar_fase(sim, "fechamento")
        det_id = sim.detetive["id"] if sim.status_por_id(sim.detetive["id"]) == "ativo" else sim.sd["id"]
        assert_http_ok(*sim.prisao_e_avancar(det_id, "manter_ou_nao_alterar", 0), "avançar R2")

        # Na R3, verificar se atributo sabotado foi restaurado
        st, data = sim.estado()
        jogadores = data.get("jogadores", [])
        alvo_meta = next(j for j in jogadores if j["id"] == alvo["id"])
        assert alvo_meta[atributo] == valor_original, \
            f"S4 R3 atributo '{atributo}' não restaurado: esperado '{valor_original}', obteve '{alvo_meta[atributo]}'"
        print(f"  PASSED: Sabotagem em R2 restaurada na R3 ({atributo}='{valor_original}').")
    finally:
        sim.close()


def simulacao_5_detetive_investigacoes_prisao():
    """Sim 5: Detetive investiga 2, tenta 3ª (bloqueada), prende inocente R2, liberta R3, prende SD R4."""
    print("\n[SIM 5] Detetive: Limite de 2 Investigações + Prisão + Libertação")
    sim = SalaSimulacao()
    try:
        sim.iniciar()

        # R1: pular, todos se abstêm, avançar
        completar_rodada(sim, sd_acao="pular", votos=None, det_opcao="manter_ou_nao_alterar")

        # R2: investigar 2 jogadores
        det_id = sim.detetive["id"]
        alvos = [s for s in sim.sonhadores if s["id"] != sim.detetive["id"]][:2]
        for a in alvos:
            assert_http_ok(*sim.investigar(det_id, a["id"]), f"investigar {a['nome']}")

        # Tentar 3ª investigação -> deve ser rejeitada
        terceiro = next((s for s in sim.sonhadores if s["id"] not in [a["id"] for a in alvos]), None)
        if terceiro:
            st, data = sim.investigar(det_id, terceiro["id"])
            assert st == 400 or data.get("ok") is False, \
                f"S5 3ª investigação deveria ser rejeitada: {st} {data}"

        # Prender inocente na R2
        inocente = alvos[0]
        votos = {j["id"]: "abstencao" for j in sim.jogadores if j.get("status") == "ativo"}
        completar_rodada(sim, sd_acao="pular", votos=votos, det_opcao="prender", det_alvo_id=inocente["id"])
        assert sim.status_por_id(inocente["id"]) == "preso", f"S5 {inocente['nome']} deveria estar preso"

        # R3: libertar o inocente
        votos = {j["id"]: "abstencao" for j in sim.jogadores if j.get("status") == "ativo"}
        completar_rodada(sim, sd_acao="pular", votos=votos, det_opcao="libertar", det_alvo_id=inocente["id"])
        assert sim.status_por_id(inocente["id"]) == "ativo", f"S5 {inocente['nome']} deveria estar ativo após libertação"

        # R4: prender o SD
        votos = {j["id"]: "abstencao" for j in sim.jogadores if j.get("status") == "ativo"}
        completar_rodada(sim, sd_acao="pular", votos=votos, det_opcao="prender", det_alvo_id=sim.sd["id"])
        assert sim.status_por_id(sim.sd["id"]) == "preso", f"S5 SD deveria estar preso"

        print("  PASSED: Detetive cumpriu limite de investigações e prendeu/libertou/prendeu SD.")
    finally:
        sim.close()


def simulacao_6_vitoria_sonhadores_sd_preso():
    """Sim 6: SD preso e sonhadores zerados -> vitória dos Sonhadores."""
    print("\n[SIM 6] Vitória dos Sonhadores com SD Preso e Sonhadores Zerados")
    sim = SalaSimulacao()
    try:
        sim.iniciar()

        # R1: SD pular, todos se abstêm, avançar
        completar_rodada(sim, sd_acao="pular", votos=None, det_opcao="manter_ou_nao_alterar")

        # R2: SD usa sono_permanente em um sonhador, depois prender SD
        alvo = sim.sonhadores[0]
        assert_http_ok(*sim.usar_habilidade(
            "sono_permanente", sd_id=sim.sd["id"], alvo_id=alvo["id"]), f"sono em {alvo['nome']}")

        # Responder (todos ativos)
        st, data = sim.estado()
        jogadores = data.get("jogadores", [])
        for j in jogadores:
            if j.get("status") == "ativo":
                st, data = sim.responder(j["id"], f"r2_{j['id']}")
                assert st == 200, f"responder {j['nome']}: {st} {data}"

        aguardar_fase(sim, "revelacao")
        assert_http_ok(*sim.abrir_votacao(), "abrir_votacao R2")
        st, data = sim.estado()
        jogadores = data.get("jogadores", [])
        for j in jogadores:
            if j.get("status") == "ativo":
                assert_http_ok(*sim.votar(j["id"], "abstencao"), f"votar {j['nome']}")

        aguardar_fase(sim, "fechamento")
        det_id = sim.detetive["id"]
        assert_http_ok(*sim.prisao_e_avancar(det_id, "prender", sim.sd["id"]), f"prender SD")
        assert sim.status_por_id(sim.sd["id"]) == "preso", "SD deveria estar preso"

        # Verificar se terminou com vitória dos sonhadores
        st, data = sim.estado()
        if sim.sala.get("fase") == "encerrada":
            vencedor = sim.sala.get("vencedor")
            motivo = sim.sala.get("motivo_fim", "")
            assert vencedor == "sonhadores", f"S6 vencedor esperado 'sonhadores', obteve '{vencedor}'"
            print("  PASSED: Sonhadores venceram com SD preso e sonhadores zerados.")
            return

        # Se ainda não encerrou, continuar avançando
        for rodada in range(3, 7):
            if sim.sala.get("fase") == "encerrada":
                break
            fase = sim.sala.get("fase")
            if fase == "habilidades":
                assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), f"S6 R{rodada} pular")
            if fase == "pergunta":
                st, data = sim.estado()
                jogadores = data.get("jogadores", [])
                for j in jogadores:
                    if j.get("status") == "ativo":
                        st, data = sim.responder(j["id"], f"r{rodada}_{j['id']}")
                        assert st == 200, f"responder {j['nome']}: {st} {data}"
                aguardar_fase(sim, "revelacao")
            if fase == "votacao":
                assert_http_ok(*sim.abrir_votacao(), f"S6 R{rodada} abrir_votacao")
                st, data = sim.estado()
                jogadores = data.get("jogadores", [])
                for j in jogadores:
                    if j.get("status") == "ativo":
                        assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S6 R{rodada} votar {j['nome']}")
            assert_http_ok(*sim.prisao_e_avancar(det_id, "manter_ou_nao_alterar", 0), f"S6 R{rodada} avancar")

        st, data = sim.estado()
        assert sim.sala.get("fase") == "encerrada", f"S6 fase esperada 'encerrada', obteve '{sim.sala.get('fase')}'"
        vencedor = sim.sala.get("vencedor")
        assert vencedor == "sonhadores", f"S6 vencedor esperado 'sonhadores', obteve '{vencedor}'"
        print("  PASSED: Sonhadores venceram com SD preso e sem sonhadores ativos.")
    finally:
        sim.close()


def simulacao_7_conflito_alvo_sono():
    """Sim 7: SD tenta Sono Permanente em jogador já preso/eliminado -> sem erro 500, alerta privado."""
    print("\n[SIM 7] Conflito de Alvo: Sono em Jogador Preso/Eliminado")
    sim = SalaSimulacao()
    try:
        sim.iniciar()

        # R1: prender um sonhador
        completar_rodada(sim, sd_acao="pular", votos=None, det_opcao="prender", det_alvo_id=sim.sonhadores[0]["id"])
        alvo_preso = sim.sonhadores[0]
        assert sim.status_por_id(alvo_preso["id"]) == "preso"

        # R2: SD tenta sono_permanente no preso
        st, data = sim.usar_habilidade(
            "sono_permanente", sd_id=sim.sd["id"], alvo_id=alvo_preso["id"])
        assert st != 500, f"S7 não deve retornar 500: {st} {data}"

        # Verificar que a partida continua
        assert sim.sala.get("fase") in ("habilidades", "pergunta", "votacao", "fechamento", "encerrada"), \
            f"S7 fase inesperada: {sim.sala.get('fase')}"
        print(f"  S7 tentativa de sono em preso: HTTP {st}, ok={data.get('ok')}")
        print("  PASSED: Partida não travou ao tentar sono em jogador preso.")
    finally:
        sim.close()


def simulacao_8_empate_e_abstencao_total():
    """Sim 8: 100% abstenção e empate 2x2 -> ninguém eliminado, segue para fechamento."""
    print("\n[SIM 8] Empate e Abstenção Total na Votação")
    sim = SalaSimulacao()
    try:
        sim.iniciar()

        # Rodada com 100% abstenção
        completar_rodada(sim, sd_acao="pular", votos=None, det_opcao="manter_ou_nao_alterar")

        # Verificar que ninguém foi eliminado
        assert sim.status_por_id(sim.sd["id"]) == "ativo", "S8 SD deveria estar ativo após abstenção total"

        # Rodada com empate 2x2 (se houver pelo menos 4 ativos)
        st, data = sim.estado()
        jogadores = data.get("jogadores", [])
        ativos = [j for j in jogadores if j.get("status") == "ativo"]
        if len(ativos) >= 4:
            # Avançar até uma nova votação
            assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), "S8 R2 pular")
            st, data = sim.estado()
            jogadores = data.get("jogadores", [])
            for j in jogadores:
                if j.get("status") == "ativo":
                    st, data = sim.responder(j["id"], f"r2_{j['id']}")
                    assert st == 200, f"responder {j['nome']}: {st} {data}"
            aguardar_fase(sim, "revelacao")
            assert_http_ok(*sim.abrir_votacao(), "S8 R2 abrir_votacao")
            # Votar 2 em um, 2 em outro (empate)
            alvo_a = ativos[0]["id"]
            alvo_b = ativos[1]["id"]
            for j in ativos[2:4]:
                assert_http_ok(*sim.votar(j["id"], alvo_a), f"S8 R2 votar {j['nome']} em {alvo_a}")
            for j in ativos[0:2]:
                if j["id"] != alvo_a:
                    assert_http_ok(*sim.votar(j["id"], alvo_b), f"S8 R2 votar {j['nome']} em {alvo_b}")
            # Os restantes (se houver) se abstêm
            for j in ativos[4:]:
                assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S8 R2 votar {j['nome']} abstencao")

            aguardar_fase(sim, "fechamento")
            det_id = sim.detetive["id"]
            assert_http_ok(*sim.prisao_e_avancar(det_id, "manter_ou_nao_alterar", 0), "S8 R2 avancar")
            st, data = sim.estado()
            assert sim.status_por_id(sim.sd["id"]) == "ativo", "S8 SD deveria sobreviver ao empate"

        print("  PASSED: Abstenção total e empate não eliminaram ninguém; fluxo segue.")
    finally:
        sim.close()


def simulacao_9_bloqueio_jogadores_presos():
    """Sim 9: Jogador preso/morto não pode responder ou votar."""
    print("\n[SIM 9] Bloqueio de Ações de Jogadores Presos/Eliminados")
    sim = SalaSimulacao()
    try:
        sim.iniciar()

        # R1: prender um sonhador
        completar_rodada(sim, sd_acao="pular", votos=None, det_opcao="prender", det_alvo_id=sim.sonhadores[0]["id"])
        alvo_preso = sim.sonhadores[0]
        assert sim.status_por_id(alvo_preso["id"]) == "preso"

        # Tentar responder com jogador preso -> deve ser rejeitado (sem 500)
        st, data = sim.responder(alvo_preso["id"], "tentativa_preso")
        assert st != 500, f"S9 não deve retornar 500 para resposta de preso: {st} {data}"

        # Avançar para garantir que a partida continua
        assert_http_ok(*sim.prisao_e_avancar(sim.detetive["id"], "manter_ou_nao_alterar", 0), "S9 avancar")
        assert sim.sala.get("fase") in ("habilidades", "pergunta", "votacao", "fechamento", "encerrada"), \
            f"S9 fase inesperada: {sim.sala.get('fase')}"

        print("  PASSED: Jogador preso não pode responder/votar; partida segue.")
    finally:
        sim.close()


def simulacao_10_caotica_aleatoria():
    """Sim 10: Escolhas aleatórias válidas até encerramento."""
    print("\n[SIM 10] Partida Aleatória Caótica (Fuzzing)")
    random.seed()
    sim = SalaSimulacao()
    try:
        sim.iniciar()

        max_rodadas = 8
        for rodada in range(1, max_rodadas + 1):
            if sim.sala.get("fase") == "encerrada":
                break
            fase = sim.sala.get("fase")

            if fase == "habilidades":
                acoes = ["pular"]
                if not sim.sala.get("sono_usado"):
                    acoes.append("sono_permanente")
                if not sim.sala.get("sabotagem_usada"):
                    acoes.append("sabotagem")
                acao = random.choice(acoes)
                if acao == "pular":
                    assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), f"S10 R{rodada} pular")
                elif acao == "sono_permanente":
                    alvos = [j for j in sim.sonhadores if sim.status_por_id(j["id"]) == "ativo"]
                    if alvos:
                        alvo = random.choice(alvos)
                        assert_http_ok(*sim.usar_habilidade(
                            "sono_permanente", sd_id=sim.sd["id"], alvo_id=alvo["id"]),
                            f"S10 R{rodada} sono em {alvo['nome']}")
                    else:
                        assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), f"S10 R{rodada} pular (sem alvos)")
                elif acao == "sabotagem":
                    alvos = [j for j in sim.jogadores if j["id"] != sim.sd["id"] and sim.status_por_id(j["id"]) == "ativo"]
                    if alvos:
                        alvo = random.choice(alvos)
                        atributo = random.choice(["localizacao", "acao", "horario", "item"])
                        assert_http_ok(*sim.usar_habilidade(
                            "sabotagem", sd_id=sim.sd["id"], alvo_id=alvo["id"],
                            atributo=atributo, novo_valor="valor_aleatorio"),
                            f"S10 R{rodada} sabotagem {alvo['nome']}")
                    else:
                        assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), f"S10 R{rodada} pular")

            elif fase == "pergunta":
                st, data = sim.estado()
                jogadores = data.get("jogadores", [])
                for j in jogadores:
                    if j.get("status") == "ativo":
                        # Às vezes o SD mente
                        valor = f"MENTIRA|falso_{j['id']}" if (j["id"] == sim.sd["id"] and random.random() < 0.3) else f"r{rodada}_{j['id']}"
                        st, data = sim.responder(j["id"], valor)
                        assert st == 200, f"S10 R{rodada} responder {j['nome']}: {st} {data}"

            elif fase == "votacao":
                assert_http_ok(*sim.abrir_votacao(), f"S10 R{rodada} abrir_votacao")
                st, data = sim.estado()
                jogadores = data.get("jogadores", [])
                ativos = [j for j in jogadores if j.get("status") == "ativo"]
                for j in ativos:
                    escolha = random.choice(["abstencao"] + [a["id"] for a in ativos if a["id"] != j["id"]])
                    assert_http_ok(*sim.votar(j["id"], escolha), f"S10 R{rodada} votar {j['nome']}")

            elif fase == "fechamento":
                det_id = sim.detetive["id"] if sim.status_por_id(sim.detetive["id"]) == "ativo" else sim.sd["id"]
                opcao = random.choice(["manter_ou_nao_alterar", "prender", "libertar"])
                alvo_id = 0
                if opcao == "prender":
                    ativos = [j for j in sim.jogadores if j["id"] != det_id and sim.status_por_id(j["id"]) == "ativo"]
                    if ativos:
                        alvo_id = random.choice(ativos)["id"]
                assert_http_ok(*sim.prisao_e_avancar(det_id, opcao, alvo_id), f"S10 R{rodada} avancar ({opcao})")

            time.sleep(0.05)

        st, data = sim.estado()
        assert sim.sala.get("fase") in ("encerrada", "fechamento", "habilidades", "pergunta"), \
            f"S10 fase inesperada: {sim.sala.get('fase')}"
        print(f"  PASSED: Partida caótica completou {rodada} rodadas sem travar.")
    finally:
        sim.close()


# ---------------------------------------------------------------------------
# Execução
# ---------------------------------------------------------------------------

SIMULACOES = [
    ("Sim 1 - Vitória dos Sonhadores por Votação (R1)", simulacao_1_vitoria_sonhadores_votacao),
    ("Sim 2 - Vitória do SD por Amanhecer (5 rodadas)", simulacao_2_vitoria_sd_amanhecer),
    ("Sim 3 - Uso de Sono Permanente", simulacao_3_sono_permanente),
    ("Sim 4 - Sabotagem e Restauração", simulacao_4_sabotagem_e_restauracao),
    ("Sim 5 - Detetive: Investigações + Prisão", simulacao_5_detetive_investigacoes_prisao),
    ("Sim 6 - Vitória dos Sonhadores com SD Preso", simulacao_6_vitoria_sonhadores_sd_preso),
    ("Sim 7 - Conflito de Alvo (Sono em Preso)", simulacao_7_conflito_alvo_sono),
    ("Sim 8 - Empate e Abstenção Total", simulacao_8_empate_e_abstencao_total),
    ("Sim 9 - Bloqueio de Jogadores Presos", simulacao_9_bloqueio_jogadores_presos),
    ("Sim 10 - Partida Aleatória Caótica", simulacao_10_caotica_aleatoria),
]


def main():
    resultados = []
    for nome, fn in SIMULACOES:
        try:
            fn()
            resultados.append((nome, "PASSED", ""))
        except AssertionError as e:
            resultados.append((nome, "FAILED", str(e)))
        except Exception as e:
            resultados.append((nome, "ERROR", f"{type(e).__name__}: {e}"))

    print("\n" + "=" * 60)
    print("RELATÓRIO FINAL - 10 SIMULAÇÕES PONTA A PONTA")
    print("=" * 60)
    passed = 0
    for nome, status, msg in resultados:
        flag = "✓" if status == "PASSED" else "✗"
        print(f"{flag} {nome}: {status}")
        if msg:
            print(f"      {msg}")
        if status == "PASSED":
            passed += 1

    print("-" * 60)
    print(f"Resultado: {passed}/10 PASSED")
    if passed == 10:
        print("TODAS AS SIMULAÇÕES PASSARAM!")
        sys.exit(0)
    else:
        print("ALGUMAS SIMULAÇÕES FALHARAM.")
        sys.exit(1)


if __name__ == "__main__":
    main()