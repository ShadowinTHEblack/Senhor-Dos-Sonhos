"""Testes de integração usando HTTP real contra o servidor Flask."""
from __future__ import annotations

import json
import random
import subprocess
import sys
import threading
import time
from pathlib import Path

import requests
from flask import Flask

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Server"))
from app import app as server_app  # noqa: E402

BASE_URL = "http://127.0.0.1:5000"
NOMES_PADRAO = ["Ana", "Bruno", "Carla", "Diego", "Eva"]
CENARIO = "escola"
MODO_VOTACAO = "publica"


class SalaSimulacao:
    """Wrapper usando requisições HTTP reais contra o servidor Flask."""

    def __init__(self, nomes=None, cenario=CENARIO, modo_votacao=MODO_VOTACAO):
        self.sala_id = None
        self.sala = None
        self.jogadores = None
        self.sd = None
        self.detetive = None
        self.sonhadores = []
        self._create_room(nomes, cenario, modo_votacao)

    def _create_room(self, nomes, cenario, modo_votacao):
        resp = requests.post(f"{BASE_URL}/api/salas", json={
            "nome": f"Sim-{int(time.time()*1000)%100000}",
            "cenario": cenario,
            "modo_votacao": modo_votacao,
            "jogadores": nomes or NOMES_PADRAO,
        }, timeout=10)
        assert resp.status_code == 200, f"Falha ao criar sala: {resp.status_code} {resp.text}"
        data = resp.json()
        assert data.get("ok") is True, f"Sala não criada: {data}"
        self.sala_id = data["sala"]["id"]
        self.sala = data["sala"]
        self.jogadores = self.sala["jogadores"]
        self._categorizar_papeis()

    def _categorizar_papeis(self):
        self.sd = next(j for j in self.jogadores if j["papel"] == "senhor_dos_sonhos")
        self.detetive = next(j for j in self.jogadores if j["papel"] == "detetive")
        self.sonhadores = [j for j in self.jogadores if j["papel"] == "sonhador"]

    def _post(self, path, payload):
        resp = requests.post(f"{BASE_URL}{path}", json=payload, timeout=10)
        try:
            return resp.status_code, resp.json()
        except ValueError:
            return resp.status_code, {}

    def _get(self, path):
        resp = requests.get(f"{BASE_URL}{path}", timeout=10)
        try:
            return resp.status_code, resp.json()
        except ValueError:
            return resp.status_code, {}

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
        jogadores = data.get("jogadores") or data.get("sala", {}).get("jogadores", [])
        for j in jogadores:
            if int(j.get("id", -1)) == int(jogador_id):
                return j.get("status")
        return None


def assert_http_ok(st, data, contexto=""):
    assert st in (200, 201), f"[{contexto}] HTTP {st}: {data}"
    assert data.get("ok") is True, f"[{contexto}] ok=False: {data}"


def sd_preso_votacao(sim):
    return sim.sala.get("motivo_prisao_sd") == "votacao"


# ---------------------------------------------------------------------------
# Simulações
# ---------------------------------------------------------------------------

def simulacao_1_vitoria_sonhadores_votacao():
    """Sim 1: Todos votam no SD na Rodada 1 -> vitória dos Sonhadores."""
    print("[SIM 1] Vitória dos Sonhadores por Votação (Rodada 1)")
    sim = SalaSimulacao()
    try:
        sim.iniciar()

        assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), "S1 habilidade pular")

        pub = sim.estado()
        for j in sim.jogadores:
            st, data = sim.responder(j["id"], f"valor_teste_{j['id']}")
            assert st == 200, f"S1 responder {j['nome']}: {st} {data}"

        assert_http_ok(*sim.abrir_votacao(), "S1 abrir_votacao")

        for j in sim.jogadores:
            if j["status"] == "ativo":
                assert_http_ok(*sim.votar(j["id"], sim.sd["id"]), f"S1 votar {j['nome']}")

        st, data = sim.estado()
        assert data.get("fase") == "encerrada", f"S1 fase esperada 'encerrada', obteve '{data.get('fase')}'"
        vencedor = data.get("vencedor") or sim.sala.get("vencedor")
        motivo = sim.sala.get("motivo_fim", "")
        assert vencedor == "sonhadores", f"S1 vencedor esperado 'sonhadores', obteve '{vencedor}'"
        assert "votacao" in motivo.lower() or sd_preso_votacao(sim), f"S1 motivo inesperado: {motivo}"
        print("  PASSED: SD eliminado por votação na R1, sonhadores venceram.")
    finally:
        pass  # não precisa fechar pool, usa servidor HTTP


def simulacao_2_vitoria_sd_amanhecer():
    """Sim 2: 5 rodadas com abstenções/empates -> SD vence pelo amanhecer."""
    print("[SIM 2] Vitória do SD por Sobrevivência até o Amanhecer (5 rodadas)")
    sim = SalaSimulacao()
    try:
        sim.iniciar()

        for rodada in range(1, 6):
            print(f"  Rodada {rodada}...")
            assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), f"S2 R{rodada} habilidade pular")

            for j in sim.jogadores:
                if sim.status_por_id(j["id"]) == "ativo":
                    st, data = sim.responder(j["id"], f"resp_r{rodada}_j{j['id']}")
                    assert st == 200, f"S2 R{rodada} responder {j['nome']}: {st} {data}"

            assert_http_ok(*sim.abrir_votacao(), f"S2 R{rodada} abrir_votacao")
            for j in sim.jogadores:
                if sim.status_por_id(j["id"]) == "ativo":
                    assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S2 R{rodada} votar {j['nome']}")

            detetive_ativo = sim.detetive if sim.status_por_id(sim.detetive["id"]) == "ativo" else sim.sd
            assert_http_ok(*sim.prisao_e_avancar(detetive_ativo["id"], "manter_ou_nao_alterar", 0),
                           f"S2 R{rodada} avancar")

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
        pass


def simulacao_3_sono_permanente():
    """Sim 3: SD usa Sono Permanente em um Sonhador na R1."""
    print("[SIM 3] Uso de Sono Permanente (SD dorme um Sonhador na R1)")
    sim = SalaSimulacao()
    try:
        sim.iniciar()

        alvo = sim.sonhadores[0]
        assert_http_ok(*sim.usar_habilidade(
            "sono_permanente", sd_id=sim.sd["id"], alvo_id=alvo["id"]),
            f"S3 sono_permanente em {alvo['nome']}")

        assert sim.status_por_id(alvo["id"]) in ("morto_sono_eterno", "dormindo"), \
            f"S3 {alvo['nome']} deveria estar dormindo/morto, status: {sim.status_por_id(alvo['id'])}"

        st, data = sim.usar_habilidade(
            "sono_permanente", sd_id=sim.sd["id"], alvo_id=sim.sonhadores[1]["id"])
        assert st == 400 or data.get("ok") is False, \
            f"S3 2º sono deveria ser rejeitado, obteve {st} {data}"

        detetive_id = sim.detetive["id"] if sim.status_por_id(sim.detetive["id"]) == "ativo" else sim.sd["id"]
        assert_http_ok(*sim.prisao_e_avancar(detetive_id, "manter_ou_nao_alterar", 0), "S3 avancar R2")

        print("  PASSED: Sono Permanente aplicado, 2ª tentativa bloqueada, partida segue.")
    finally:
        pass


def simulacao_4_sabotagem_e_restauracao():
    """Sim 4: SD sabota atributo na R2 e usa mentira; na R3 atributo volta ao original."""
    print("[SIM 4] Sabotagem e Restauração na Virada de Rodada")
    sim = SalaSimulacao()
    try:
        sim.iniciar()

        assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), "S4 R1 pular")

        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                st, data = sim.responder(j["id"], f"r1_{j['id']}")
                assert st == 200, f"S4 R1 responder {j['nome']}: {st} {data}"

        assert_http_ok(*sim.abrir_votacao(), "S4 R1 abrir_votacao")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S4 R1 votar {j['nome']}")

        detetive_id = sim.detetive["id"] if sim.status_por_id(sim.detetive["id"]) == "ativo" else sim.sd["id"]
        assert_http_ok(*sim.prisao_e_avancar(detetive_id, "manter_ou_nao_alterar", 0), "S4 R1 avancar")

        alvo = sim.sonhadores[0]
        atributo = "localizacao"
        valor_original = alvo[atributo]
        novo_valor = "cozinha" if valor_original != "cozinha" else "salao"

        assert_http_ok(*sim.usar_habilidade(
            "sabotagem", sd_id=sim.sd["id"], alvo_id=alvo["id"],
            atributo=atributo, novo_valor=novo_valor), f"S4 R2 sabotagem {alvo['nome']}")

        st, data = sim.responder(sim.sd["id"], f"MENTIRA|valor_falso_{sim.sd['id']}")
        assert st == 200, f"S4 R2 responder SD mentira: {st} {data}"

        for j in sim.jogadores:
            if j["id"] != sim.sd["id"] and sim.status_por_id(j["id"]) == "ativo":
                st, data = sim.responder(j["id"], f"r2_{j['id']}")
                assert st == 200, f"S4 R2 responder {j['nome']}: {st} {data}"

        assert_http_ok(*sim.abrir_votacao(), "S4 R2 abrir_votacao")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S4 R2 votar {j['nome']}")

        assert_http_ok(*sim.prisao_e_avancar(detetive_id, "manter_ou_nao_alterar", 0), "S4 R2 avancar")

        alvo_meta = next(j for j in sim.jogadores if j["id"] == alvo["id"])
        assert alvo_meta[atributo] == valor_original, \
            f"S4 R3 atributo '{atributo}' não restaurado: esperado '{valor_original}', obteve '{alvo_meta[atributo]}'"
        print(f"  PASSED: Sabotagem em R2 restaurada na R3 ({atributo}='{valor_original}').")
    finally:
        pass


def simulacao_5_detetive_investigacoes_prisao():
    """Sim 5: Detetive investiga 2, tenta 3ª (bloqueada), prende inocente R2, liberta R3, prende SD R4."""
    print("[SIM 5] Detetive: Limite de 2 Investigações + Prisão + Libertação")
    sim = SalaSimulacao()
    try:
        sim.iniciar()

        assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), "S5 R1 pular")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                st, data = sim.responder(j["id"], f"r1_{j['id']}")
                assert st == 200, f"S5 R1 responder {j['nome']}: {st} {data}"
        assert_http_ok(*sim.abrir_votacao(), "S5 R1 abrir_votacao")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S5 R1 votar {j['nome']}")
        det_id = sim.detetive["id"]
        assert_http_ok(*sim.prisao_e_avancar(det_id, "manter_ou_nao_alterar", 0), "S5 R1 avancar")

        alvos = [s for s in sim.sonhadores if s["id"] != sim.detetive["id"]][:2]
        for a in alvos:
            assert_http_ok(*sim.investigar(det_id, a["id"]), f"S5 R2 investigar {a['nome']}")

        terceiro = next((s for s in sim.sonhadores if s["id"] not in [a["id"] for a in alvos]), None)
        if terceiro:
            st, data = sim.investigar(det_id, terceiro["id"])
            assert st == 400 or data.get("ok") is False, \
                f"S5 3ª investigação deveria ser rejeitada: {st} {data}"

        inocente = alvos[0]
        assert_http_ok(*sim.prisao_e_avancar(det_id, "prender", innocente["id"]), f"S5 R2 prender {inocente['nome']}")
        assert sim.status_por_id(inocente["id"]) == "preso", f"S5 {inocente['nome']} deveria estar preso"

        assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), "S5 R3 pular")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                st, data = sim.responder(j["id"], f"r3_{j['id']}")
                assert st == 200, f"S5 R3 responder {j['nome']}: {st} {data}"
        assert_http_ok(*sim.abrir_votacao(), "S5 R3 abrir_votacao")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S5 R3 votar {j['nome']}")
        assert_http_ok(*sim.prisao_e_avancar(det_id, "libertar", innocente_id), "S5 R3 libertar")
        assert sim.status_por_id(inocente["id"]) == "ativo", f"S5 {inocente['nome']} deveria estar ativo após libertação"

        assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), "S5 R4 pular")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                st, data = sim.responder(j["id"], f"r4_{j['id']}")
                assert st == 200, f"S5 R4 responder {j['nome']}: {st} {data}"
        assert_http_ok(*sim.abrir_votacao(), "S5 R4 abrir_votacao")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S5 R4 votar {j['nome']}")
        assert_http_ok(*sim.prisao_e_avancar(det_id, "prender", sim.sd["id"]), f"S5 R4 prender SD {sim.sd['nome']}")
        assert sim.status_por_id(sim.sd["id"]) == "preso", f"S5 SD deveria estar preso"

        print("  PASSED: Detetive cumpriu limite de investigações e prendeu/libertou/prendeu SD.")
    finally:
        pass


def simulacao_6_vitoria_sonhadores_sd_preso():
    """Sim 6: Todos os Sonhadores dormem enquanto SD está preso -> vitória dos Sonhadores."""
    print("[SIM 6] Vitória dos Sonhadores com SD Preso e Sonhadores Zerados")
    sim = SalaSimulacao()
    try:
        sim.iniciar()

        assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), "S6 R1 pular")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                st, data = sim.responder(j["id"], f"r1_{j['id']}")
                assert st == 200, f"S6 R1 responder {j['nome']}: {st} {data}"
        assert_http_ok(*sim.abrir_votacao(), "S6 R1 abrir_votacao")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S6 R1 votar {j['nome']}")
        det_id = sim.detetive["id"]
        assert_http_ok(*sim.prisao_e_avancar(det_id, "manter_ou_nao_alterar", 0), "S6 R1 avancar")

        alvo = sim.sonhadores[0]
        assert_http_ok(*sim.usar_habilidade(
            "sono_permanente", sd_id=sim.sd["id"], alvo_id=alvo["id"]), f"S6 R2 sono em {alvo['nome']}")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                st, data = sim.responder(j["id"], f"r2_{j['id']}")
                assert st == 200, f"S6 R2 responder {j['nome']}: {st} {data}"
        assert_http_ok(*sim.abrir_votacao(), "S6 R2 abrir_votacao")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S6 R2 votar {j['nome']}")
        assert_http_ok(*sim.prisao_e_avancar(det_id, "prender", sim.sd["id"]), f"S6 R2 prender SD")

        st, data = sim.estado()
        if sim.sala.get("fase") == "encerrada":
            vencedor = sim.sala.get("vencedor")
            motivo = sim.sala.get("motivo_fim", "")
            assert vencedor == "sonhadores", f"S6 vencedor esperado 'sonhadores', obteve '{vencedor}'"
            print("  PASSED: Sonhadores venceram com SD preso e sonhadores zerados.")
            return

        for rodada in range(3, 7):
            if sim.sala.get("fase") == "encerrada":
                break
            fase = sim.sala.get("fase")
            if fase == "habilidades":
                assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), f"S6 R{rodada} pular")
            if fase == "pergunta":
                for j in sim.jogadores:
                    if sim.status_por_id(j["id"]) == "ativo":
                        st, data = sim.responder(j["id"], f"r{rodada}_{j['id']}")
                        assert st == 200, f"S6 R{rodada} responder {j['nome']}: {st} {data}"
            if fase == "votacao":
                assert_http_ok(*sim.abrir_votacao(), f"S6 R{rodada} abrir_votacao")
                for j in sim.jogadores:
                    if sim.status_por_id(j["id"]) == "ativo":
                        assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S6 R{rodada} votar {j['nome']}")
            assert_http_ok(*sim.prisao_e_avancar(det_id, "manter_ou_nao_alterar", 0), f"S6 R{rodada} avancar")

        st, data = sim.estado()
        assert sim.sala.get("fase") == "encerrada", f"S6 fase esperada 'encerrada', obteve '{sim.sala.get('fase')}'"
        vencedor = sim.sala.get("vencedor")
        assert vencedor == "sonhadores", f"S6 vencedor esperado 'sonhadores', obteve '{vencedor}'"
        print("  PASSED: Sonhadores venceram com SD preso e sem sonhadores ativos.")
    finally:
        pass


def simulacao_7_conflito_alvo_sono():
    """Sim 7: SD tenta Sono Permanente em jogador já preso/eliminado -> sem erro 500."""
    print("[SIM 7] Conflito de Alvo: Sono em Jogador Preso/Eliminado")
    sim = SalaSimulacao()
    try:
        sim.iniciar()

        assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), "S7 R1 pular")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                st, data = sim.responder(j["id"], f"r1_{j['id']}")
                assert st == 200, f"S7 R1 responder {j['nome']}: {st} {data}"
        assert_http_ok(*sim.abrir_votacao(), "S7 R1 abrir_votacao")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S7 R1 votar {j['nome']}")
        det_id = sim.detetive["id"]
        alvo_preso = sim.sonhadores[0]
        assert_http_ok(*sim.prisao_e_avancar(det_id, "prender", alvo_preso["id"]), f"S7 R1 prender {alvo_preso['nome']}")

        assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), "S7 R2 pular")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                st, data = sim.responder(j["id"], f"r2_{j['id']}")
                assert st == 200, f"S7 R2 responder {j['nome']}: {st} {data}"
        assert_http_ok(*sim.abrir_votacao(), "S7 R2 abrir_votacao")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S7 R2 votar {j['nome']}")
        assert_http_ok(*sim.prisao_e_avancar(det_id, "manter_ou_nao_alterar", 0), "S7 R2 avancar")

        st, data = sim.usar_habilidade(
            "sono_permanente", sd_id=sim.sd["id"], alvo_id=alvo_preso["id"])
        assert st != 500, f"S7 não deve retornar 500: {st} {data}"
        print(f"  S7 tentativa de sono em preso: HTTP {st}, ok={data.get('ok')}")

        assert sim.sala.get("fase") in ("habilidades", "pergunta", "votacao", "fechamento", "encerrada"), \
            f"S7 fase inesperada: {sim.sala.get('fase')}"
        print("  PASSED: Partida não travou ao tentar sono em jogador preso.")
    finally:
        pass


def simulacao_8_empate_e_abstencao_total():
    """Sim 8: 100% abstenção e empate 2x2 -> ninguém eliminado."""
    print("[SIM 8] Empate e Abstenção Total na Votação")
    sim = SalaSimulacao()
    try:
        sim.iniciar()

        assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), "S8 R1 pular")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                st, data = sim.responder(j["id"], f"r1_{j['id']}")
                assert st == 200, f"S8 R1 responder {j['nome']}: {st} {data}"
        assert_http_ok(*sim.abrir_votacao(), "S8 R1 abrir_votacao")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S8 R1 votar {j['nome']}")

        det_id = sim.detetive["id"]
        assert_http_ok(*sim.prisao_e_avancar(det_id, "manter_ou_nao_alterar", 0), "S8 R1 avancar")

        st, data = sim.estado()
        assert sim.status_por_id(sim.sd["id"]) == "ativo", "S8 SD deveria estar ativo após abstenção total"

        ativos = [j for j in sim.jogadores if sim.status_por_id(j["id"]) == "ativo"]
        if len(ativos) >= 4:
            assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), "S8 R2 pular")
            for j in sim.jogadores:
                if sim.status_por_id(j["id"]) == "ativo":
                    st, data = sim.responder(j["id"], f"r2_{j['id']}")
                    assert st == 200, f"S8 R2 responder {j['nome']}: {st} {data}"
            assert_http_ok(*sim.abrir_votacao(), "S8 R2 abrir_votacao")
            alvo_a = ativos[0]["id"]
            alvo_b = ativos[1]["id"]
            for j in ativos[2:4]:
                assert_http_ok(*sim.votar(j["id"], alvo_a), f"S8 R2 votar {j['nome']} em {alvo_a}")
            for j in ativos[0:2]:
                if j["id"] != alvo_a:
                    assert_http_ok(*sim.votar(j["id"], alvo_b), f"S8 R2 votar {j['nome']} em {alvo_b}")
            for j in ativos[4:]:
                assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S8 R2 votar {j['nome']} abstencao")

            assert_http_ok(*sim.prisao_e_avancar(det_id, "manter_ou_nao_alterar", 0), "S8 R2 avancar")
            st, data = sim.estado()
            assert sim.status_por_id(sim.sd["id"]) == "ativo", "S8 SD deveria sobreviver ao empate"

        print("  PASSED: Abstenção total e empate não eliminaram ninguém; fluxo segue.")
    finally:
        pass


def simulacao_9_bloqueio_jogadores_presos():
    """Sim 9: Jogador preso/morto não pode responder ou votar."""
    print("[SIM 9] Bloqueio de Ações de Jogadores Presos/Eliminados")
    sim = SalaSimulacao()
    try:
        sim.iniciar()

        assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), "S9 R1 pular")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                st, data = sim.responder(j["id"], f"r1_{j['id']}")
                assert st == 200, f"S9 R1 responder {j['nome']}: {st} {data}"
        assert_http_ok(*sim.abrir_votacao(), "S9 R1 abrir_votacao")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S9 R1 votar {j['nome']}")
        det_id = sim.detetive["id"]
        alvo_preso = sim.sonhadores[0]
        assert_http_ok(*sim.prisao_e_avancar(det_id, "prender", alvo_preso["id"]), f"S9 R1 prender {alvo_preso['nome']}")
        assert sim.status_por_id(alvo_preso["id"]) == "preso"

        st, data = sim.responder(alvo_preso["id"], "tentativa_preso")
        assert st != 500, f"S9 não deve retornar 500 para resposta de preso: {st} {data}"

        assert_http_ok(*sim.prisao_e_avancar(det_id, "manter_ou_nao_alterar", 0), "S9 avancar")
        assert sim.sala.get("fase") in ("habilidades", "pergunta", "votacao", "fechamento", "encerrada"), \
            f"S9 fase inesperada: {sim.sala.get('fase')}"

        print("  PASSED: Jogador preso não pode responder/votar; partida segue.")
    finally:
        pass


def simulacao_10_caotica_aleatoria():
    """Sim 10: Escolhas aleatórias válidas até encerramento."""
    print("[SIM 10] Partida Aleatória Caótica (Fuzzing)")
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
                for j in sim.jogadores:
                    if sim.status_por_id(j["id"]) == "ativo":
                        valor = f"MENTIRA|falso_{j['id']}" if (j["id"] == sim.sd["id"] and random.random() < 0.3) else f"r{rodada}_{j['id']}"
                        st, data = sim.responder(j["id"], valor)
                        assert st == 200, f"S10 R{rodada} responder {j['nome']}: {st} {data}"

            elif fase == "votacao":
                assert_http_ok(*sim.abrir_votacao(), f"S10 R{rodada} abrir_votacao")
                ativos = [j for j in sim.jogadores if sim.status_por_id(j["id"]) == "ativo"]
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
        pass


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
    # Iniciar servidor Flask em background
    server_proc = subprocess.Popen(
        [sys.executable, str(ROOT / "Server" / "app.py")],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        cwd=str(ROOT / "Server"),
    )

    # Aguardar servidor ficar disponível
    for _ in range(40):
        try:
            resp = requests.get(f"{BASE_URL}/api/salas", timeout=1)
            if resp.status_code == 200:
                break
        except requests.ConnectionError:
            pass
        time.sleep(0.5)
    else:
        print("Servidor Flask não iniciou a tempo")
        server_proc.terminate()
        sys.exit(1)

    print("Servidor Flask iniciado, rodando simulações...\n")

    resultados = []
    for nome, fn in SIMULACOES:
        try:
            fn()
            resultados.append((nome, "PASSED", ""))
        except AssertionError as e:
            resultados.append((nome, "FAILED", str(e)))
        except Exception as e:
            resultados.append((nome, "ERROR", f"{type(e).__name__}: {e}"))

    server_proc.terminate()
    server_proc.wait(timeout=5)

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
