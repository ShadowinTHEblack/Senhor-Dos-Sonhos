"""Testes básicos das páginas e da criação de sala (não inicia SWI-Prolog)."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Server"))
import app as server


def test_pages_and_assets():
    client = server.app.test_client()
    assert client.get("/").status_code == 200
    assert client.get("/mestre").status_code == 200
    assert client.get("/jogador").status_code == 200
    assert client.get("/assets/css/jogador.css").status_code == 200
    assert client.get("/assets/js/jogador.js").status_code == 200


def test_create_room():
    client = server.app.test_client()
    response = client.post("/api/salas", json={
        "nome": "Sala de Teste", "cenario": "escola", "modo_votacao": "publica",
        "jogadores": ["A", "B", "C", "D", "E"]
    })
    assert response.status_code == 200
    assert response.get_json()["ok"] is True
