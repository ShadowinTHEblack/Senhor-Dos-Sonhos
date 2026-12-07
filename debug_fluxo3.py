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

# Iniciar
resp = client.post(f"/api/sala/{sala_id}/iniciar", json={})
data = resp.get_json()
print("\nIniciar:", data.get("ok"), "fase:", data.get("sala", {}).get("fase"))

# Estado
resp = client.get(f"/api/sala/{sala_id}/estado")
data = resp.get_json()
print("\nEstado fase:", data.get("sala", {}).get("fase"))
pub_jogs = data.get("sala", {}).get("jogadores_meta", [])
print("Jogadores meta:", pub_jogs)

# Achar SD pelo id dos jogadores_meta
sd_meta = next(j for j in pub_jogs if j.get("papel") == "senhor_dos_sonhos")
sd_id = sd_meta["id"]
print(f"\nSD: {sd_meta['nome']} id={sd_id}")

# SD pular
resp = client.post(f"/api/sala/{sala_id}/habilidade", json={"acao_tipo": "pular", "sd_id": sd_id})
print("Pular:", resp.status_code, resp.get_json())

# Estado depois do pular
resp = client.get(f"/api/sala/{sala_id}/estado")
data = resp.get_json()
fase = data.get("sala", {}).get("fase")
print("\nFase apos pular:", fase)
print("Sala keys:", list(data.get("sala", {}).keys()))

# Todos respondem (exceto SD que pulou)
for j in pub_jogs:
    if j["id"] != sd_id:
        resp = client.post(f"/api/sala/{sala_id}/responder", json={"jogador_id": j["id"], "valor": f"teste_{j['id']}"})
        rj = resp.get_json()
        print(f"  Responder {j['nome']}: {resp.status_code} fase={rj.get('fase')}")

# Estado depois de todas respostas
resp = client.get(f"/api/sala/{sala_id}/estado")
data = resp.get_json()
fase = data.get("sala", {}).get("fase")
print("\nFase apos todas respostas:", fase)
print("Revelacao atual:", data.get("sala", {}).get("revelacao_atual"))

# Abrir votacao
resp = client.post(f"/api/sala/{sala_id}/abrir_votacao", json={})
print("\nAbrir votacao:", resp.status_code, resp.get_json())
