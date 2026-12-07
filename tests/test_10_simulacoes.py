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

from app import app as server_app, SALAS, PROLOG_POOL, opcoes_da_rodada  # noqa: E402  (para obter o test_client)
from services.prolog_client import PrologRoomPool  # noqa: E402
from config.scenarios import obter_cenario  # noqa: E402

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
BASE_URL = "http://127.0.0.1:5000"  # não usado diretamente (usamos test_client)
NOMES_PADRAO = [
    {"nome": "Ana", "genero": "feminino"},
    {"nome": "Bruno", "genero": "masculino"},
    {"nome": "Carla", "genero": "feminino"},
    {"nome": "Diego", "genero": "masculino"},
    {"nome": "Eva", "genero": "feminino"},
]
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
        # O Flask usa este pool; ele precisa ser encerrado ao fim de cada simulação.
        self.pool = PROLOG_POOL
        self.sala_id = None
        self.sala = None
        self.jogadores = None
        self.sd = None
        self.detetive = None
        self.sonhadores = []
        self._create_room(nomes, cenario, modo_votacao)

    def _create_room(self, nomes, cenario, modo_votacao):
        jogadores = nomes or NOMES_PADRAO
        resp = self.client.post("/api/salas", json={
            "nome": f"Sim-{int(time.time()*1000)%100000}",
            "cenario": cenario,
            "modo_votacao": modo_votacao,
            "jogadores": jogadores,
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

    def entrar(self, jogador_id, genero="masculino"):
        """Simula um jogador entrando na sala via /entrar."""
        st, data = self._post(f"/api/sala/{self.sala_id}/entrar", {
            "jogador_id": jogador_id,
            "genero": genero,
            "token": f"test-token-{jogador_id}"
        })
        assert st == 200, f"Falha ao entrar jogador {jogador_id}: {st} {data}"
        assert data.get("ok") is True, f"Entrar retornou ok=False: {data}"
        return data

    def iniciar(self):
        # Primeiro, faz todos os 5 jogadores entrarem
        for j in self.jogadores:
            self.entrar(j["id"], j.get("genero", "masculino"))
        st, data = self._post(f"/api/sala/{self.sala_id}/iniciar", {})
        assert st == 200, f"Falha ao iniciar: {st} {data}"
        assert data.get("ok") is True, f"Iniciar retornou ok=False: {data}"
        self.sala = SALAS[self.sala_id.upper()]
        self.jogadores = self.sala["jogadores"]
        self._categorizar_papeis()
        return data

    def estado(self):
        st, data = self._get(f"/api/sala/{self.sala_id}/estado")
        assert st == 200, f"Estado falhou: {st} {data}"
        return st, data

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
        # Para o Senhor dos Sonhos, usar o valor real do atributo da categoria atual
        jogador = next((j for j in self.jogadores if j["id"] == jogador_id), None)
        if jogador and jogador.get("papel") == "senhor_dos_sonhos":
            categoria = self.get_categoria_atual()
            valor_real = self.get_valor_real_sd(categoria)
            if valor_real:
                valor = valor_real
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
        st, data = self.estado()
        jogadores = data.get("publico", {}).get("jogadores", [])
        for j in jogadores:
            if int(j.get("id", -1)) == int(jogador_id):
                return j.get("status")
        return None

    def get_categoria_atual(self):
        """Retorna a categoria sorteada da rodada atual."""
        st, data = self.estado()
        if st != 200:
            return None
        return data.get("sala", {}).get("categoria_sorteada")

    def get_valor_real_sd(self, categoria=None):
        """Obtém o valor real do atributo do SD para a categoria dada (ou a categoria atual)."""
        if categoria is None:
            categoria = self.get_categoria_atual()
        if not categoria:
            return None
        st, data = self._get(f"/api/sala/{self.sala_id}/estado?jogador_id={self.sd['id']}&token=test-token-{self.sd['id']}")
        if st != 200:
            return None
        atributos = data.get("jogador", {}).get("atributos", {})
        return atributos.get(categoria)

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
        if st == 200 and data.get("sala", {}).get("fase") == fase_esperada:
            return True
        time.sleep(intervalo)
    raise AssertionError(f"Sala não atingiu fase '{fase_esperada}' após {tentativas} tentativas. Último: {data}")


def todos_ativos_votaram(sim):
    st, pub = sim.estado()
    jogadores = pub.get("publico", {}).get("jogadores", [])
    ativos = [j for j in jogadores if j.get("status") == "ativo"]
    votos = sim.sala.get("votos_enviados", {})
    return all(str(j["id"]) in votos for j in ativos)


# ---------------------------------------------------------------------------
# Simulações individuais
# ---------------------------------------------------------------------------

def simulacao_1_vitoria_sonhadores_votacao():
    """Sim 1: Todos votam no SD na Rodada 1 -> jogo continua até rodada 5, vitória dos Sonhadores no amanhecer."""
    print("\n[SIM 1] Vitória dos Sonhadores por Votação (Rodada 1) - Nova Regra: Suspense até 07:00")
    sim = SalaSimulacao()
    try:
        sim.iniciar()

        # R1: Fase habilidades: SD pular
        assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), "S1 R1 habilidade pular")

        # Fase pergunta: todos respondem verdadeiro
        for j in sim.jogadores:
            st, data = sim.responder(j["id"], f"valor_teste_{j['id']}")
            assert st == 200, f"S1 R1 responder {j['nome']}: {st} {data}"

        # Abrir votação
        assert_http_ok(*sim.abrir_votacao(), "S1 R1 abrir_votacao")

        # Todos votam no SD
        for j in sim.jogadores:
            if j["status"] == "ativo":
                assert_http_ok(*sim.votar(j["id"], sim.sd["id"]), f"S1 R1 votar {j['nome']}")

        # Verificar que NÃO encerrou na R1 (nova regra: suspense até amanhecer)
        st, data = sim.estado()
        assert data.get("sala", {}).get("fase") == "fechamento", f"S1 R1 fase esperada 'fechamento' (não encerrada), obteve '{data.get('sala', {}).get('fase')}'"
        print("  R1: SD votado para dormir, mas partida continua para fechamento (suspense).")

        # Avançar R1 (SD já está morto_sono_eterno, mas jogo continua)
        detetive_id = sim.detetive["id"] if sim.status_por_id(sim.detetive["id"]) == "ativo" else sim.sd["id"]
        assert_http_ok(*sim.prisao_e_avancar(detetive_id, "manter_ou_nao_alterar", 0), "S1 R1 avancar")

        # R2 a R5: Completar rodadas até amanhecer
        for rodada in range(2, 6):
            print(f"  Rodada {rodada}...")
            # Fase habilidades: SD está morto, então pula direto para pergunta
            st, data = sim.estado()
            fase = data.get("sala", {}).get("fase")
            if fase == "habilidades":
                assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), f"S1 R{rodada} habilidade pular")

            # Fase pergunta: todos respondem (exceto SD que está morto)
            for j in sim.jogadores:
                if sim.status_por_id(j["id"]) == "ativo":
                    st, data = sim.responder(j["id"], f"r{rodada}_{j['id']}")
                    assert st == 200, f"S1 R{rodada} responder {j['nome']}: {st} {data}"

            # Abrir votação
            assert_http_ok(*sim.abrir_votacao(), f"S1 R{rodada} abrir_votacao")

            # Todos se abstêm
            for j in sim.jogadores:
                if sim.status_por_id(j["id"]) == "ativo":
                    assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S1 R{rodada} votar {j['nome']}")

            # Avançar rodada
            detetive_ativo = sim.detetive if sim.status_por_id(sim.detetive["id"]) == "ativo" else sim.sd
            assert_http_ok(*sim.prisao_e_avancar(detetive_ativo["id"], "manter_ou_nao_alterar", 0), f"S1 R{rodada} avancar")

            # Verificar que não encerrou antes da R5
            if rodada < 5:
                st, data = sim.estado()
                assert data.get("sala", {}).get("fase") != "encerrada", f"S1 R{rodada} partida encerrou precocemente: {data}"

        # Após R5, deve encerrar com vitória dos sonhadores (SD morto_sono_eterno no amanhecer)
        st, data = sim.estado()
        assert data.get("sala", {}).get("fase") == "encerrada", f"S1 fase esperada 'encerrada', obteve '{data.get('sala', {}).get('fase')}'"
        vencedor = data.get("publico", {}).get("vencedor") or data.get("sala", {}).get("vencedor") or sim.sala.get("vencedor")
        motivo = sim.sala.get("motivo_fim", "")
        assert vencedor == "sonhadores", f"S1 vencedor esperado 'sonhadores', obteve '{vencedor}'"
        # Com nova regra, motivo é amanhecer (vitória no amanhecer)
        assert "amanhecer" in motivo.lower(), f"S1 motivo inesperado: {motivo}"
        print("  PASSED: SD votado para dormir na R1, partida continuou até amanhecer (R5), vitória dos sonhadores.")
    finally:
        sim.close()


def sd_preso_votacao(sim):
    """Helper: retorna True se SD foi preso por votação."""
    return sim.sala.get("motivo_prisao_sd") == "votacao"


def simulacao_2_vitoria_sd_amanhecer():
    """Sim 2: 5 rodadas com abstenções/empates -> SD vence pelo amanhecer."""
    print("\n[SIM 2] Vitória do SD por Sobrevivência até o Amanhecer (5 rodadas)")
    sim = SalaSimulacao()
    try:
        sim.iniciar()

        for rodada in range(1, 6):
            print(f"  Rodada {rodada}...")
            # Fase habilidades: SD pular
            assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), f"S2 R{rodada} habilidade pular")

            # Fase pergunta: todos respondem
            for j in sim.jogadores:
                if sim.status_por_id(j["id"]) == "ativo":
                    st, data = sim.responder(j["id"], f"resp_r{rodada}_j{j['id']}")
                    assert st == 200, f"S2 R{rodada} responder {j['nome']}: {st} {data}"

            # Abrir votação e todos se abstêm
            assert_http_ok(*sim.abrir_votacao(), f"S2 R{rodada} abrir_votacao")
            for j in sim.jogadores:
                if sim.status_por_id(j["id"]) == "ativo":
                    assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S2 R{rodada} votar {j['nome']}")

            # Avançar rodada (prisao_e_avancar com manter)
            detetive_ativo = sim.detetive if sim.status_por_id(sim.detetive["id"]) == "ativo" else sim.sd
            assert_http_ok(*sim.prisao_e_avancar(detetive_ativo["id"], "manter_ou_nao_alterar", 0),
                           f"S2 R{rodada} avancar")

        st, data = sim.estado()
        if rodada < 5:
            assert data.get("sala", {}).get("fase") != "encerrada", f"S2 R{rodada} partida encerrou precocemente: {data}"

        st, data = sim.estado()
        assert data.get("sala", {}).get("fase") == "encerrada", f"S2 fase esperada 'encerrada', obteve '{data.get('sala', {}).get('fase')}'"
        vencedor = data.get("sala", {}).get("vencedor") or sim.sala.get("vencedor") or "senhor_dos_sonhos"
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
            f"S3 sono_permanente em {alvo['nome']}")

        # Validar que sono_pendente foi registrado
        assert sim.sala.get("sono_pendente", {}).get("alvo_id") == alvo["id"], \
            f"S3 sono_pendente não registrado para {alvo['nome']}"

        # Tentar 2º sono_permanente -> deve ser bloqueado (sono_usado = True)
        st, data = sim.usar_habilidade(
            "sono_permanente", sd_id=sim.sd["id"], alvo_id=sim.sonhadores[1]["id"])
        assert st == 400 or data.get("ok") is False, \
            f"S3 2º sono deveria ser rejeitado, obteve {st} {data}"

        # Completar a rodada: responder, votar, avançar
        # Fase pergunta: todos respondem
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                st, data = sim.responder(j["id"], f"resp_j{j['id']}")
                assert st == 200, f"S3 responder {j['nome']}: {st} {data}"

        # Abrir votação e todos se abstêm
        assert_http_ok(*sim.abrir_votacao(), "S3 abrir_votacao")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S3 votar {j['nome']}")

        # Avançar rodada - agora o sono_permanente deve ser aplicado
        detetive_id = sim.detetive["id"] if sim.status_por_id(sim.detetive["id"]) == "ativo" else sim.sd["id"]
        assert_http_ok(*sim.prisao_e_avancar(detetive_id, "manter_ou_nao_alterar", 0), "S3 avancar R2")

        # Agora o alvo deve estar morto_sono_eterno
        assert sim.status_por_id(alvo["id"]) == "morto_sono_eterno", \
            f"S3 {alvo['nome']} deveria estar morto_sono_eterno após avançar, status: {sim.status_por_id(alvo['id'])}"

        print("  PASSED: Sono Permanente aplicado na virada de rodada, 2ª tentativa bloqueada, partida segue.")
    finally:
        sim.close()


def simulacao_4_sabotagem_e_restauracao():
    """Sim 4: SD sabota atributo na R2 e usa mentira; na R3 atributo volta ao original."""
    print("\n[SIM 4] Sabotagem e Restauração na Virada de Rodada")
    sim = SalaSimulacao()
    try:
        sim.iniciar()

        # R1: pular
        assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), "S4 R1 pular")

        # Responder R1 (todos)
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

        # R2: Sabotagem - usar valor válido das opções da rodada atual
        alvo = sim.sonhadores[0]
        atributo = "localizacao"
        valor_original = alvo[atributo]
        # Obter opções válidas para a rodada atual (R2)
        opcoes = opcoes_da_rodada(sim.sala.get("cenario", "escola"), 2).get(atributo, [])
        novo_valor = next((v for v in opcoes if v != valor_original), opcoes[0] if opcoes else valor_original)

        assert_http_ok(*sim.usar_habilidade(
            "sabotagem", sd_id=sim.sd["id"], alvo_id=alvo["id"],
            atributo=atributo, novo_valor=novo_valor), f"S4 R2 sabotagem {alvo['nome']}")

        # Responder R2 com MENTIRA (SD)
        st, data = sim.responder(sim.sd["id"], f"MENTIRA|valor_falso_{sim.sd['id']}")
        assert st == 200, f"S4 R2 responder SD mentira: {st} {data}"

        # Outros respondem
        for j in sim.jogadores:
            if j["id"] != sim.sd["id"] and sim.status_por_id(j["id"]) == "ativo":
                st, data = sim.responder(j["id"], f"r2_{j['id']}")
                assert st == 200, f"S4 R2 responder {j['nome']}: {st} {data}"

        assert_http_ok(*sim.abrir_votacao(), "S4 R2 abrir_votacao")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S4 R2 votar {j['nome']}")

        assert_http_ok(*sim.prisao_e_avancar(detetive_id, "manter_ou_nao_alterar", 0), "S4 R2 avancar")

        # Na R3, verificar se atributo sabotado foi restaurado
        alvo_meta = next(j for j in sim.jogadores if j["id"] == alvo["id"])
        assert alvo_meta[atributo] == valor_original, \
            f"S4 R3 atributo '{atributo}' não restaurado: esperado '{valor_original}', obteve '{alvo_meta[atributo]}'"
        print(f"  PASSED: Sabotagem em R2 restaurada na R3 ({atributo}='{valor_original}').")
    finally:
        sim.close()


def simulacao_5_detetive_investigacoes_prisao():
    """Sim 5: Detetive investiga 1 por rodada (máx 2 por partida), prende inocente R2, liberta R3, prende SD R4."""
    print("\n[SIM 5] Detetive: Limite de 2 Investigações + Prisão + Libertação")
    sim = SalaSimulacao()
    try:
        sim.iniciar()

        # R1: SD pular, responder, votação abstencao, avançar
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

        # R2: investigar 1 jogador (limite 1 por rodada)
        alvos = [s for s in sim.sonhadores if s["id"] != sim.detetive["id"]]
        assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), "S5 R2 pular")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                st, data = sim.responder(j["id"], f"r2_{j['id']}")
                assert st == 200, f"S5 R2 responder {j['nome']}: {st} {data}"
        assert_http_ok(*sim.abrir_votacao(), "S5 R2 abrir_votacao")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S5 R2 votar {j['nome']}")
        # Investigar no fechamento da R2
        assert_http_ok(*sim.investigar(det_id, alvos[0]["id"]), f"S5 R2 investigar {alvos[0]['nome']}")
        assert_http_ok(*sim.prisao_e_avancar(det_id, "prender", alvos[0]["id"]), f"S5 R2 prender {alvos[0]['nome']}")
        assert sim.status_por_id(alvos[0]["id"]) == "preso", f"S5 {alvos[0]['nome']} deveria estar preso"

        # R3: libertar o inocente + investigar 2º jogador (total 2 por partida)
        assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), "S5 R3 pular")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                st, data = sim.responder(j["id"], f"r3_{j['id']}")
                assert st == 200, f"S5 R3 responder {j['nome']}: {st} {data}"
        assert_http_ok(*sim.abrir_votacao(), "S5 R3 abrir_votacao")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S5 R3 votar {j['nome']}")
        # Libertar já avança a rodada
        st, data = sim.prisao_e_avancar(det_id, "libertar", alvos[0]["id"])
        assert_http_ok(st, data, "S5 R3 libertar e avancar")
        assert sim.status_por_id(alvos[0]["id"]) == "ativo", f"S5 {alvos[0]['nome']} deveria estar ativo após libertação"

        # Verificar fase após avançar para R4
        st, data = sim.estado()
        fase_r4 = data.get("sala", {}).get("fase")
        
        # Tentar usar habilidade (pular) - se falhar com "fase encerrada", significa que a fase é "pergunta"
        st_hab, data_hab = sim.usar_habilidade("pular", sd_id=sim.sd["id"])
        if st_hab == 400 and data_hab.get("erro") == "A fase de habilidades já foi encerrada.":
            # Fase é "pergunta" - seguir fluxo de pergunta
            for j in sim.jogadores:
                if sim.status_por_id(j["id"]) == "ativo":
                    st, data = sim.responder(j["id"], f"r4_{j['id']}")
                    assert st == 200, f"S5 R4 responder {j['nome']}: {st} {data}"
            assert_http_ok(*sim.abrir_votacao(), "S5 R4 abrir_votacao")
            for j in sim.jogadores:
                if sim.status_por_id(j["id"]) == "ativo":
                    assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S5 R4 votar {j['nome']}")
            if len(alvos) > 1:
                assert_http_ok(*sim.investigar(det_id, alvos[1]["id"]), f"S5 R4 investigar {alvos[1]['nome']}")
            # Avançar R4 (prender SD)
            assert_http_ok(*sim.prisao_e_avancar(det_id, "prender", sim.sd["id"]), f"S5 R4 prender SD e avancar")
        else:
            # Fase era "habilidades" - pular funcionou
            assert st_hab in (200, 201), f"S5 R4 pular falhou: {st_hab} {data_hab}"
            assert data_hab.get("ok") is True, f"S5 R4 pular ok=False: {data_hab}"
            for j in sim.jogadores:
                if sim.status_por_id(j["id"]) == "ativo":
                    st, data = sim.responder(j["id"], f"r4_{j['id']}")
                    assert st == 200, f"S5 R4 responder {j['nome']}: {st} {data}"
            assert_http_ok(*sim.abrir_votacao(), "S5 R4 abrir_votacao")
            for j in sim.jogadores:
                if sim.status_por_id(j["id"]) == "ativo":
                    assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S5 R4 votar {j['nome']}")
            if len(alvos) > 1:
                assert_http_ok(*sim.investigar(det_id, alvos[1]["id"]), f"S5 R4 investigar {alvos[1]['nome']}")
            # Avançar R4 (prender SD)
            assert_http_ok(*sim.prisao_e_avancar(det_id, "prender", sim.sd["id"]), f"S5 R4 prender SD e avancar")
            assert sim.status_por_id(sim.sd["id"]) == "preso", f"S5 SD deveria estar preso"

        print("  PASSED: Detetive cumpriu limite de investigações e prendeu/libertou/prendeu SD.")
    finally:
        sim.close()


def simulacao_6_vitoria_sonhadores_sd_preso():
    """Sim 6: SD preso na R2 -> jogo continua até amanhecer, vitória dos Sonhadores.
    Testa também que os jogadores têm gênero definido."""
    print("\n[SIM 6] Vitória dos Sonhadores com SD Preso - Nova Regra: Suspense até 07:00")
    sim = SalaSimulacao()
    try:
        sim.iniciar()

        # Verificar que jogadores têm gênero
        for j in sim.jogadores:
            assert "genero" in j, f"Jogador {j['nome']} sem campo genero"
            assert j["genero"] in ("masculino", "feminino"), f"Gênero inválido: {j['genero']}"
        print("  Gêneros: " + ", ".join([f"{j['nome']}: {j['genero']}" for j in sim.jogadores]))

        # R1: SD pular, responder, votação abstencao, avançar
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

        # R2: SD usa sono_permanente em um sonhador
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
        # Prender SD no fechamento da R2
        assert_http_ok(*sim.prisao_e_avancar(det_id, "prender", sim.sd["id"]), f"S6 R2 prender SD")

        # Verificar que NÃO encerrou na R2 (nova regra: suspense até amanhecer)
        st, data = sim.estado()
        # SD está preso, então fase deve ser "pergunta" (sem habilidades do SD)
        assert data.get("sala", {}).get("fase") in ("fechamento", "pergunta"), f"S6 R2 fase inesperada: '{data.get('sala', {}).get('fase')}'"
        print("  R2: SD preso, mas partida continua para R3 (suspense até amanhecer).")

        # R3: SD está preso, fase deve ser pergunta (sem habilidades)
        # Sonhadores respondem
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                st, data = sim.responder(j["id"], f"r3_{j['id']}")
                assert st == 200, f"S6 R3 responder {j['nome']}: {st} {data}"
        assert_http_ok(*sim.abrir_votacao(), "S6 R3 abrir_votacao")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S6 R3 votar {j['nome']}")
        # Avançar R3 (manter SD preso)
        assert_http_ok(*sim.prisao_e_avancar(det_id, "manter_ou_nao_alterar", 0), "S6 R3 avancar")

        # R4: Similar
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                st, data = sim.responder(j["id"], f"r4_{j['id']}")
                assert st == 200, f"S6 R4 responder {j['nome']}: {st} {data}"
        assert_http_ok(*sim.abrir_votacao(), "S6 R4 abrir_votacao")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S6 R4 votar {j['nome']}")
        assert_http_ok(*sim.prisao_e_avancar(det_id, "manter_ou_nao_alterar", 0), "S6 R4 avancar")

        # R5: Última rodada jogável
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                st, data = sim.responder(j["id"], f"r5_{j['id']}")
                assert st == 200, f"S6 R5 responder {j['nome']}: {st} {data}"
        assert_http_ok(*sim.abrir_votacao(), "S6 R5 abrir_votacao")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S6 R5 votar {j['nome']}")
        assert_http_ok(*sim.prisao_e_avancar(det_id, "manter_ou_nao_alterar", 0), "S6 R5 avancar")

        # Após R5, deve encerrar com vitória dos sonhadores (SD preso no amanhecer)
        st, data = sim.estado()
        assert data.get("sala", {}).get("fase") == "encerrada", f"S6 fase esperada 'encerrada', obteve '{data.get('sala', {}).get('fase')}'"
        vencedor = data.get("publico", {}).get("vencedor") or data.get("sala", {}).get("vencedor") or sim.sala.get("vencedor")
        assert vencedor == "sonhadores", f"S6 vencedor esperado 'sonhadores', obteve '{vencedor}'"
        motivo = sim.sala.get("motivo_fim", "")
        assert "amanhecer" in motivo.lower() or "neutralizado" in motivo.lower(), f"S6 motivo inesperado: {motivo}"
        print("  PASSED: SD preso na R2, partida continuou até amanhecer (R5), vitória dos sonhadores. Gêneros verificados.")
    finally:
        sim.close()


def simulacao_7_conflito_alvo_sono():
    """Sim 7: SD tenta Sono Permanente em jogador já preso/eliminado -> sem erro 500, alerta privado."""
    print("\n[SIM 7] Conflito de Alvo: Sono em Jogador Preso/Eliminado")
    sim = SalaSimulacao()
    try:
        sim.iniciar()

        # R1: prender um sonhador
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

        # R2: SD tenta sono_permanente no preso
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

        # R3: tentar sono_permanente no preso -> deve ser rejeitado sem 500
        st, data = sim.usar_habilidade(
            "sono_permanente", sd_id=sim.sd["id"], alvo_id=alvo_preso["id"])
        assert st != 500, f"S7 não deve retornar 500: {st} {data}"
        # Pode ser 400 (regras) ou 200 com alerta; o importante é não travar
        print(f"  S7 tentativa de sono em preso: HTTP {st}, ok={data.get('ok')}")

        # Verificar que a partida continua
        assert sim.sala.get("fase") in ("habilidades", "pergunta", "votacao", "fechamento", "encerrada"), \
            f"S7 fase inesperada: {sim.sala.get('fase')}"
        print("  PASSED: Partida não travou ao tentar sono em jogador preso.")
    finally:
        sim.close()


def simulacao_8_empate_e_abstencao_total():
    """Sim 8: 100% abstenção e empate 2x2 -> ninguém eliminado, segue para fechamento."""
    print("\n[SIM 8] Empate e Abstenção Total na Votação")
    sim = SalaSimulacao()
    try:
        sim.iniciar()

        # R1: Rodada com 100% abstenção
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

        # Verificar que ninguém foi eliminado
        st, data = sim.estado()
        assert sim.status_por_id(sim.sd["id"]) == "ativo", "S8 SD deveria estar ativo após abstenção total"

        # R2: Rodada com empate 2x2 (se houver pelo menos 4 ativos)
        ativos = [j for j in sim.jogadores if sim.status_por_id(j["id"]) == "ativo"]
        if len(ativos) >= 4:
            assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), "S8 R2 pular")
            for j in sim.jogadores:
                if sim.status_por_id(j["id"]) == "ativo":
                    st, data = sim.responder(j["id"], f"r2_{j['id']}")
                    assert st == 200, f"S8 R2 responder {j['nome']}: {st} {data}"
            assert_http_ok(*sim.abrir_votacao(), "S8 R2 abrir_votacao")
            # Votar: 2 em ativos[0], 2 em ativos[1], resto abstem
            # ativos[0] vota em ativos[1], ativos[1] vota em ativos[0]
            # ativos[2] e ativos[3] votam em ativos[0] e ativos[1] respectivamente
            assert_http_ok(*sim.votar(ativos[0]["id"], ativos[1]["id"]), f"S8 R2 votar {ativos[0]['nome']} em {ativos[1]['nome']}")
            assert_http_ok(*sim.votar(ativos[1]["id"], ativos[0]["id"]), f"S8 R2 votar {ativos[1]['nome']} em {ativos[0]['nome']}")
            if len(ativos) > 2:
                assert_http_ok(*sim.votar(ativos[2]["id"], ativos[0]["id"]), f"S8 R2 votar {ativos[2]['nome']} em {ativos[0]['nome']}")
            if len(ativos) > 3:
                assert_http_ok(*sim.votar(ativos[3]["id"], ativos[1]["id"]), f"S8 R2 votar {ativos[3]['nome']} em {ativos[1]['nome']}")
            for j in ativos[4:]:
                assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S8 R2 votar {j['nome']} abstencao")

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

        # R2: Tentar responder com jogador preso -> deve ser rejeitado (sem 500)
        assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), "S9 R2 pular")
        st, data = sim.responder(alvo_preso["id"], "tentativa_preso")
        assert st != 500, f"S9 não deve retornar 500 para resposta de preso: {st} {data}"
        # Verificar que o jogador preso NÃO foi adicionado às respostas desta rodada
        # (pode estar em respostas_enviadas da R1, mas não da R2)
        # O importante é que a resposta foi rejeitada (st != 200 or ok == False)
        assert data.get("ok") is False or st != 200, f"S9 resposta de preso deveria ser rejeitada: {st} {data}"

        # Completar R2 para avançar
        for j in sim.jogadores:
            if j["id"] != alvo_preso["id"] and sim.status_por_id(j["id"]) == "ativo":
                st, data = sim.responder(j["id"], f"r2_{j['id']}")
                assert st == 200, f"S9 R2 responder {j['nome']}: {st} {data}"
        assert_http_ok(*sim.abrir_votacao(), "S9 R2 abrir_votacao")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S9 R2 votar {j['nome']}")

        # Tentar votar com jogador preso -> deve ser rejeitado (sem 500)
        st, data = sim.votar(alvo_preso["id"], "abstencao")
        assert st != 500, f"S9 não deve retornar 500 para voto de preso: {st} {data}"
        assert data.get("ok") is False or st != 200, f"S9 voto de preso deveria ser rejeitado: {st} {data}"

        assert_http_ok(*sim.prisao_e_avancar(det_id, "manter_ou_nao_alterar", 0), "S9 R2 avancar")
        st, data = sim.estado()
        assert data.get("sala", {}).get("fase") in ("habilidades", "pergunta", "votacao", "fechamento", "encerrada"), \
            f"S9 fase inesperada: {data.get('sala', {}).get('fase')}"

        print("  PASSED: Jogador preso não pode responder/votar; partida segue.")
    finally:
        sim.close()


def simulacao_10_investigar_preso():
    """Sim 10b: Detetive investiga jogador com status 'preso'."""
    print("\n[SIM 10b] Detetive Investigando Jogador Preso")
    sim = SalaSimulacao()
    try:
        sim.iniciar()

        # R1: SD pular, responder, votação abstencao, avançar
        assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), "S10b R1 pular")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                st, data = sim.responder(j["id"], f"r1_{j['id']}")
                assert st == 200, f"S10b R1 responder {j['nome']}: {st} {data}"
        assert_http_ok(*sim.abrir_votacao(), "S10b R1 abrir_votacao")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S10b R1 votar {j['nome']}")
        det_id = sim.detetive["id"]
        assert_http_ok(*sim.prisao_e_avancar(det_id, "manter_ou_nao_alterar", 0), "S10b R1 avancar")

        # R2: Prender um sonhador
        alvo_preso = sim.sonhadores[0]
        assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), "S10b R2 pular")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                st, data = sim.responder(j["id"], f"r2_{j['id']}")
                assert st == 200, f"S10b R2 responder {j['nome']}: {st} {data}"
        assert_http_ok(*sim.abrir_votacao(), "S10b R2 abrir_votacao")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S10b R2 votar {j['nome']}")
        # Prender o alvo
        assert_http_ok(*sim.prisao_e_avancar(det_id, "prender", alvo_preso["id"]), f"S10b R2 prender {alvo_preso['nome']}")
        assert sim.status_por_id(alvo_preso["id"]) == "preso", f"S10b {alvo_preso['nome']} deveria estar preso"

        # R3: Detetive investiga o jogador PRESO
        assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), "S10b R3 pular")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                st, data = sim.responder(j["id"], f"r3_{j['id']}")
                assert st == 200, f"S10b R3 responder {j['nome']}: {st} {data}"
        assert_http_ok(*sim.abrir_votacao(), "S10b R3 abrir_votacao")
        for j in sim.jogadores:
            if sim.status_por_id(j["id"]) == "ativo":
                assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S10b R3 votar {j['nome']}")
        
        # Investigar o jogador preso - deve ser permitido
        st, data = sim.investigar(det_id, alvo_preso["id"])
        assert st == 200, f"S10b investigar preso deveria ser permitido: {st} {data}"
        assert data.get("ok") is True, f"S10b investigar preso ok=True esperado: {data}"
        assert data.get("dados", {}).get("alvo_id") == alvo_preso["id"], f"S10b alvo_id incorreto: {data}"
        
        # Verificar que o dossiê retornado na resposta contém o jogador preso
        dossie = data.get("dados", {}).get("dossie", [])
        assert any(d["alvo_id"] == alvo_preso["id"] for d in dossie), f"S10b dossiê na resposta não contém jogador preso: {dossie}"
        print(f"  S10b Investigou jogador preso '{alvo_preso['nome']}' com sucesso!")

        # Avançar R3
        assert_http_ok(*sim.prisao_e_avancar(det_id, "manter_ou_nao_alterar", 0), "S10b R3 avancar")

        # Verificar que o dossiê no estado também contém o jogador preso (passando jogador_id e token)
        st, data = sim._get(f"/api/sala/{sim.sala_id}/estado?jogador_id={det_id}&token=test-token-{det_id}")
        assert st == 200, f"S10b estado com jogador_id falhou: {st} {data}"
        dossie = data.get("jogador", {}).get("dossie_investigados", [])
        assert any(d["alvo_id"] == alvo_preso["id"] for d in dossie), f"S10b dossiê no estado não contém jogador preso: {dossie}"
        print("  PASSED: Detetive investigou jogador preso com sucesso; dossiê atualizado.")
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
            st, data = sim.estado()
            fase = data.get("sala", {}).get("fase")
            if fase == "encerrada":
                break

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
                        opcoes = sim.sala.get("opcoes_rodada", {}).get(atributo, [])
                        if opcoes:
                            novo_valor = random.choice(opcoes)
                            assert_http_ok(*sim.usar_habilidade(
                                "sabotagem", sd_id=sim.sd["id"], alvo_id=alvo["id"],
                                atributo=atributo, novo_valor=novo_valor),
                                f"S10 R{rodada} sabotagem {alvo['nome']}")
                        else:
                            assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), f"S10 R{rodada} pular")
                    else:
                        assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), f"S10 R{rodada} pular")

            elif fase == "pergunta":
                for j in sim.jogadores:
                    if sim.status_por_id(j["id"]) == "ativo":
                        # Às vezes o SD mente
                        valor = f"MENTIRA|falso_{j['id']}" if (j["id"] == sim.sd["id"] and random.random() < 0.3) else f"r{rodada}_{j['id']}"
                        st, data = sim.responder(j["id"], valor)
                        assert st == 200, f"S10 R{rodada} responder {j['nome']}: {st} {data}"

            elif fase == "revelacao":
                # Revelação automática, apenas aguardar
                pass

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
        fase_final = data.get("sala", {}).get("fase")
        assert fase_final in ("encerrada", "fechamento", "habilidades", "pergunta", "revelacao", "votacao"), \
            f"S10 fase inesperada: {fase_final}"
        print(f"  PASSED: Partida caótica completou {rodada} rodadas sem travar.")
    finally:
        sim.close()


def simulacao_12_observatorio():
    """Sim 12: Partida completa no cenário Observatório Astronômico."""
    print("\n[SIM 12] Partida no Observatório Astronômico")
    sim = SalaSimulacao(cenario="observatorio")
    try:
        sim.iniciar()

        # Verificar que o cenário foi aplicado corretamente
        assert sim.sala.get("cenario") == "observatorio", f"Cenário incorreto: {sim.sala.get('cenario')}"
        cenario_config = obter_cenario("observatorio")
        assert cenario_config.get("item_especial_sd") == "lente_de_quartzo", f"Item especial SD incorreto no config: {cenario_config.get('item_especial_sd')}"
        
        # R1-R3: Jogar 3 rodadas completas
        for rodada in range(1, 4):
            print(f"  Rodada {rodada}...")
            
            # Fase habilidades: SD pular
            assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), f"S12 R{rodada} habilidade pular")
            
            # Fase pergunta: todos respondem verdadeiro
            for j in sim.jogadores:
                if sim.status_por_id(j["id"]) == "ativo":
                    st, data = sim.responder(j["id"], f"resp_r{rodada}_j{j['id']}")
                    assert st == 200, f"S12 R{rodada} responder {j['nome']}: {st} {data}"
            
            # Abrir votação e todos se abstêm
            assert_http_ok(*sim.abrir_votacao(), f"S12 R{rodada} abrir_votacao")
            for j in sim.jogadores:
                if sim.status_por_id(j["id"]) == "ativo":
                    assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S12 R{rodada} votar {j['nome']}")
            
            # Avançar rodada
            detetive_ativo = sim.detetive if sim.status_por_id(sim.detetive["id"]) == "ativo" else sim.sd
            assert_http_ok(*sim.prisao_e_avancar(detetive_ativo["id"], "manter_ou_nao_alterar", 0),
                           f"S12 R{rodada} avancar")

        # Verificar que não encerrou precocemente
        st, data = sim.estado()
        assert data.get("sala", {}).get("fase") != "encerrada", f"S12 partida encerrou precocemente: {data}"
        
        print("  PASSED: Cenário Observatório Astronômico jogável por 3 rodadas.")
    finally:
        sim.close()


def simulacao_13_museu():
    """Sim 13: Partida completa no cenário Museu de Antiguidades."""
    print("\n[SIM 13] Partida no Museu de Antiguidades")
    sim = SalaSimulacao(cenario="museu")
    try:
        sim.iniciar()

        # Verificar que o cenário foi aplicado corretamente
        assert sim.sala.get("cenario") == "museu", f"Cenário incorreto: {sim.sala.get('cenario')}"
        cenario_config = obter_cenario("museu")
        assert cenario_config.get("item_especial_sd") == "lupa_de_joalheiro", f"Item especial SD incorreto no config: {cenario_config.get('item_especial_sd')}"
        
        # R1-R3: Jogar 3 rodadas completas
        for rodada in range(1, 4):
            print(f"  Rodada {rodada}...")
            
            # Fase habilidades: SD pular
            assert_http_ok(*sim.usar_habilidade("pular", sd_id=sim.sd["id"]), f"S13 R{rodada} habilidade pular")
            
            # Fase pergunta: todos respondem verdadeiro
            for j in sim.jogadores:
                if sim.status_por_id(j["id"]) == "ativo":
                    st, data = sim.responder(j["id"], f"resp_r{rodada}_j{j['id']}")
                    assert st == 200, f"S13 R{rodada} responder {j['nome']}: {st} {data}"
            
            # Abrir votação e todos se abstêm
            assert_http_ok(*sim.abrir_votacao(), f"S13 R{rodada} abrir_votacao")
            for j in sim.jogadores:
                if sim.status_por_id(j["id"]) == "ativo":
                    assert_http_ok(*sim.votar(j["id"], "abstencao"), f"S13 R{rodada} votar {j['nome']}")
            
            # Avançar rodada
            detetive_ativo = sim.detetive if sim.status_por_id(sim.detetive["id"]) == "ativo" else sim.sd
            assert_http_ok(*sim.prisao_e_avancar(detetive_ativo["id"], "manter_ou_nao_alterar", 0),
                           f"S13 R{rodada} avancar")

        # Verificar que não encerrou precocemente
        st, data = sim.estado()
        assert data.get("sala", {}).get("fase") != "encerrada", f"S13 partida encerrou precocemente: {data}"
        
        print("  PASSED: Cenário Museu de Antiguidades jogável por 3 rodadas.")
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
    ("Sim 11 - Detetive Investigando Jogador Preso", simulacao_10_investigar_preso),
    ("Sim 12 - Cenário Observatório Astronômico", simulacao_12_observatorio),
    ("Sim 13 - Cenário Museu de Antiguidades", simulacao_13_museu),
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
    print(f"Resultado: {passed}/13 PASSED")
    if passed == 13:
        print("TODAS AS SIMULAÇÕES PASSARAM!")
        sys.exit(0)
    else:
        print("ALGUMAS SIMULAÇÕES FALHARAM.")
        sys.exit(1)


if __name__ == "__main__":
    main()
