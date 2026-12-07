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
print("Iniciar:", data.get("ok"), "fase:", data.get("sala", {}).get("fase"))

# Estado
resp = client.get(f"/api/sala/{sala_id}/estado")
data = resp.get_json()
print("\nEstado fase:", data.get("sala", {}).get("fase"))

# Todos pular (simular o SD pulando - se houver um SD, ele pular, se nao, qualquer um)
# Tentar pular com cada jogador
for jid in range(1, 6):
    resp = client.post(f"/api/sala/{sala_id}/habilidade", json={"acao_tipo": "pular", "sd_id": jid})
    rj = resp.get_json()
    print(f"Pular jogador {jid}: {resp.status_code} fase={rj.get('fase')}")

# Estado depois de pular
resp = client.get(f"/api/sala/{sala_id}/estado")
data = resp.get_json()
fase = data.get("sala", {}).get("fase")
print("\nFase apos pular:", fase)
print("Sala keys:", list(data.get("sala", {}).keys()))

# Todos respondem (exceto quem pulou)
# Como nao sabemos quem pulou, tentar responder com todos
for jid in range(1, 6):
    resp = client.post(f"/api/sala/{sala_id}/responder", json={"jogador_id": jid, "valor": f"teste_{jid}"})
    rj = resp.get_json()
    print(f"  Responder jogador {jid}: {resp.status_code} fase={rj.get('fase')}")

# Estado depois de todas respostas
resp = client.get(f"/api/sala/{sala_id}/estado")
data = resp.get_json()
fase = data.get("sala", {}).get("fase")
print("\nFase apos todas respostas:", fase)
print("Revelacao atual:", data.get("sala", {}).get("revelacao_atual"))
print("Respostas_count:", data.get("sala", {}).get("respostas_count"))

# Abrir votacao
resp = client.post(f"/api/sala/{sala_id}/abrir_votacao", json={})
print("\nAbrir votacao:", resp.status_code, resp.get_json())
