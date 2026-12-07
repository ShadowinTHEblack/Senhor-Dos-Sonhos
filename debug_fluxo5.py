"""Script de debug para entender o fluxo de fases quando SD pula."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "Server"))

from app import app as server_app, SALAS

client = server_app.test_client()

# Criar sala
resp = client.post("/api/salas", json={
    "nome": "Debug",
    "cenario": "escola",
    "modo_votacao": "publica",
    "jogadores": ["Ana", "Bruno", "Carla", "Diego", "Eva"],
})
data = resp.get_json()
sala_id = data["sala"]["id"]

# Iniciar
resp = client.post(f"/api/sala/{sala_id}/iniciar", json={})
data = resp.get_json()
sala = data.get("sala", {})
print("Fase apos iniciar:", sala.get("fase"))

# Estado
resp = client.get(f"/api/sala/{sala_id}/estado")
data = resp.get_json()
pub = data.get("sala", {})

# Jogador 1 pula (assumindo que eh o SD)
resp = client.post(f"/api/sala/{sala_id}/habilidade", json={"acao_tipo": "pular", "sd_id": 1})
print("Pular jogador 1:", resp.status_code, resp.get_json())

# Inspecionar estado interno da sala
with __import__('app', fromlist=['SALAS']).SALAS_LOCK:
    s = SALAS[sala_id]
    print("\nEstado interno da sala apos pular:")
    print("  fase:", s.get("fase"))
    print("  respostas_enviadas:", s.get("respostas_enviadas"))
    print("  mentira_usada:", s.get("mentira_usada"))

# Jogadores 2-5 respondem
for jid in range(2, 6):
    resp = client.post(f"/api/sala/{sala_id}/responder", json={"jogador_id": jid, "valor": f"teste_{jid}"})
    rj = resp.get_json()
    print(f"  Responder jogador {jid}: fase={rj.get('fase')}")

# Inspecionar novamente
with __import__('app', fromlist=['SALAS']).SALAS_LOCK:
    s = SALAS[sala_id]
    print("\nEstado interno apos todas respostas:")
    print("  fase:", s.get("fase"))
    print("  respostas_enviadas:", s.get("respostas_enviadas"))
    print("  revelacao_atual:", s.get("revelacao_atual"))

# Estado via API
resp = client.get(f"/api/sala/{sala_id}/estado")
data = resp.get_json()
print("\nEstado API fase:", data.get("sala", {}).get("fase"))
