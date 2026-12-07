"""Script de debug para entender o fluxo de fases."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "Server"))

from app import app as server_app

client = server_app.test_client()

# Criar sala
resp = client.post("/api/salas", json={
    "nome": "Debug",
    "cenario": "escola",
    "modo_votacao": "publica",
    "jogadores": ["Ana", "Bruno", "Carla", "Diego", "Eva"],
})
data = resp.get_json()
print("Criar sala:", data.get("ok"))
sala_id = data["sala"]["id"]
sala = data["sala"]
print("Jogadores:", [(j["id"], j.get("nome"), j.get("papel"), j.get("status")) for j in sala["jogadores"]])

# Iniciar
resp = client.post(f"/api/sala/{sala_id}/iniciar", json={})
data = resp.get_json()
print("\nIniciar:", data.get("ok"), "fase:", data.get("sala", {}).get("fase"))
sala = data.get("sala", {})
print("Jogadores apos iniciar:", [(j.get("id"), j.get("nome"), j.get("papel"), j.get("status")) for j in sala.get("jogadores", [])])

# Estado
resp = client.get(f"/api/sala/{sala_id}/estado")
data = resp.get_json()
print("\nEstado fase:", data.get("sala", {}).get("fase") or data.get("fase"))
print("Estado chaves:", list(data.keys()) if isinstance(data, dict) else "N/A")
if "sala" in data:
    print("Sala chaves:", list(data["sala"].keys()))

# SD pular
sd = next(j for j in sala["jogadores"] if j["papel"] == "senhor_dos_sonhos")
print(f"\nSD: {sd['nome']} id={sd['id']}")
resp = client.post(f"/api/sala/{sala_id}/habilidade", json={"acao_tipo": "pular", "sd_id": sd["id"]})
print("Pular:", resp.status_code, resp.get_json())

# Estado depois do pular
resp = client.get(f"/api/sala/{sala_id}/estado")
data = resp.get_json()
fase = data.get("sala", {}).get("fase") or data.get("fase")
print("Fase apos pular:", fase)

# Todos respondem
for j in sala["jogadores"]:
    resp = client.post(f"/api/sala/{sala_id}/responder", json={"jogador_id": j["id"], "valor": f"teste_{j['id']}"})
    print(f"  Responder {j['nome']}: {resp.status_code} {resp.get_json().get('fase')}")

# Estado depois de todas respostas
resp = client.get(f"/api/sala/{sala_id}/estado")
data = resp.get_json()
fase = data.get("sala", {}).get("fase") or data.get("fase")
print("\nFase apos todas respostas:", fase)

# Abrir votacao
resp = client.post(f"/api/sala/{sala_id}/abrir_votacao", json={})
print("Abrir votacao:", resp.status_code, resp.get_json())
