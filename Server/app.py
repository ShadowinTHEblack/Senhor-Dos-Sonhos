import os
from pathlib import Path
import random
import re
import threading
import time
import uuid
import requests
from flask import Flask, jsonify, request, send_from_directory
from services.prolog_client import PrologRoomPool
from services.tasks import atribuir_tasks_fase, CATALOGO_MINIGAMES
from config.settings import (
    ROOT_DIR,
    PROLOG_DIR as PROLOG_PATH,
    WEB_DIR as WEB_PATH,
    TTL_OCUPACAO,
    MAX_INVESTIGACOES_PARTIDA,
    TOTAL_RODADAS_JOGAVEIS,
    CATEGORIAS,
    JANELAS_RODADAS,
)
from config.scenarios import obter_cenario

BASE_DIR = str(ROOT_DIR)
PROLOG_DIR = str(PROLOG_PATH)
WEB_DIR = str(WEB_PATH)
IMG_DIR = os.path.join(WEB_DIR, "img")

from flask.json.provider import DefaultJSONProvider


class SetJSONProvider(DefaultJSONProvider):
    def default(self, o):
        if isinstance(o, set):
            return list(o)
        return super().default(o)


app = Flask(__name__, static_folder=WEB_DIR)
app.json = SetJSONProvider(app)
HTTP_SESSION = requests.Session()

SALAS = {}
SALAS_LOCK = threading.RLock()

PROLOG_POOL = PrologRoomPool(Path(PROLOG_DIR))


def _sala_prolog_atual() -> str:
    sala_id = (request.view_args or {}).get("sala_id") if request else None
    if not sala_id:
        raise RuntimeError("Não foi possível identificar a sala da instância Prolog.")
    sala_id = sala_id.upper()
    sala = SALAS.get(sala_id)
    if not sala or not sala.get("prolog_port"):
        raise RuntimeError("A instância Prolog desta sala ainda não foi iniciada.")
    return sala_id


def prolog_acao(payload: dict, sala: dict | None = None) -> dict:
    res = PROLOG_POOL.post(_sala_prolog_atual(), "/api/acao", payload)
    if sala is not None and res.get("ok") and payload.get("tipo") != "iniciar_partida":
        sincronizar_status_prolog(sala)
    return res


def prolog_estado_publico() -> dict:
    return PROLOG_POOL.get(_sala_prolog_atual(), "/api/estado_publico")


def prolog_estado_jogador(jogador_id: int) -> dict:
    return PROLOG_POOL.post(_sala_prolog_atual(), "/api/estado_jogador", {"id": jogador_id})


def limpar_ocupacoes_expiradas(sala: dict) -> dict:
    agora = time.time()
    ocupados = sala.setdefault("jogadores_ocupados", {})
    expirados = [
        jid for jid, info in ocupados.items()
        if not isinstance(info, dict) or (agora - info.get("visto_em", 0)) > TTL_OCUPACAO
    ]
    for jid in expirados:
        del ocupados[jid]
    return ocupados


def obter_preso_atual(sala: dict, pub: dict) -> dict | None:
    for p in pub.get("jogadores", []):
        if p.get("status") == "preso":
            meta = next((j for j in sala["jogadores"] if j["id"] == int(p["id"])), None)
            return {
                "id": int(p["id"]),
                "nome": meta["nome"] if meta else p.get("nome", f"Jogador {p['id']}"),
            }
    return None




def sincronizar_status_prolog(sala: dict) -> None:
    """Sincroniza o status de cada jogador na sala com o estado real do Prolog."""
    try:
        pub = prolog_estado_publico()
    except Exception:
        return
    status_map = {}
    for p in pub.get("jogadores", []):
        try:
            status_map[int(p["id"])] = p.get("status", "ativo")
        except (ValueError, TypeError, KeyError):
            continue
    for j in sala.get("jogadores", []):
        jid = j.get("id")
        if jid in status_map:
            j["status"] = status_map[jid]
        elif "status" not in j:
            j["status"] = "ativo"

def garantir_registro_rodada(sala: dict, rodada: int) -> dict:
    regs = sala.setdefault("registros_rodadas", {})
    if rodada not in regs:
        regs[rodada] = {
            "rodada": rodada,
            "eventos": [],
            "categoria": "-",
            "respostas": [],
            "votos_individuais": [],
            "resultado_votacao": "",
        }
    return regs[rodada]


def registrar_evento_cronologico(sala: dict, rodada: int, mensagem: str):
    sala.setdefault("feed_mestre", []).insert(0, {
        "rodada": rodada,
        "mensagem": mensagem,
    })
    reg = garantir_registro_rodada(sala, rodada)
    if mensagem not in reg["eventos"]:
        reg["eventos"].insert(0, mensagem)


def salvar_snapshot_rodada(sala: dict, rodada: int):
    snaps = sala.setdefault("snapshots_rodadas", {})
    snaps[rodada] = {}
    for j in sala["jogadores"]:
        snaps[rodada][j["id"]] = {
            "localizacao": j["localizacao"],
            "acao": j["acao"],
            "horario": j["horario"],
            "profissao": j["profissao"],
            "item": j["item"],
        }


def montar_dossie_investigados(sala: dict, pub: dict) -> list[dict]:
    registros = sala.get("investigacoes_detetive", [])
    snaps = sala.get("snapshots_rodadas", {})
    status_map = {p["id"]: p.get("status", "ativo") for p in pub.get("jogadores", [])}
    dossie = []

    for reg in registros:
        alvo_id = reg["alvo_id"]
        rodada_inv = reg["rodada"]
        alvo_meta = next((j for j in sala["jogadores"] if j["id"] == alvo_id), None)
        if not alvo_meta:
            continue
        attrs_rodada = reg.get("atributos") or snaps.get(rodada_inv, {}).get(alvo_id, {})
        dossie.append({
            "alvo_id": alvo_id,
            "alvo_nome": alvo_meta["nome"],
            "status": status_map.get(alvo_id, "ativo"),
            "rodada_investigada": rodada_inv,
            "atributos": attrs_rodada,
        })
    return dossie


def opcoes_da_rodada(cenario_id: str, rodada: int) -> dict:
    cen = obter_cenario(cenario_id)
    r = rodada if rodada in JANELAS_RODADAS else 1
    itens_todos = list(dict.fromkeys(cen["itens_comuns"] + [cen["item_especial_sd"]]))
    return {
        "localizacao": cen["locais"],
        "acao": cen["acoes"],
        "horario": JANELAS_RODADAS[r]["horarios"],
        "profissao": cen["profissoes"],
        "item": itens_todos,
    }


def horario_mais_proximo(horario_alvo: str, rodada: int) -> str:
    janela = JANELAS_RODADAS.get(rodada, JANELAS_RODADAS[1])["horarios"]
    if horario_alvo in janela:
        idx = janela.index(horario_alvo)
        candidatos = [janela[idx]]
        if idx > 0:
            candidatos.append(janela[idx - 1])
        if idx + 1 < len(janela):
            candidatos.append(janela[idx + 1])
        return random.choice(candidatos)

    try:
        h_a, m_a = map(int, horario_alvo.split(":"))
        min_alvo = h_a * 60 + m_a
        ordenados = sorted(
            janela,
            key=lambda x: abs((int(x.split(":")[0]) * 60 + int(x.split(":")[1])) - min_alvo),
        )
        return random.choice(ordenados[:2])
    except Exception:
        return janela[0]


def local_mais_proximo(cenario_id: str, local_alvo: str) -> str:
    cen = obter_cenario(cenario_id)
    vizinhos = cen.get("locais_proximos", {}).get(local_alvo, [local_alvo])
    return random.choice(vizinhos)


def criar_historia_introducao(cenario_id: str, jogadores: list[dict]) -> str:
    cen = obter_cenario(cenario_id)
    nome_npc, desc_npc = random.choice(cen["personagens_intro"])
    local_intro = random.choice(cen["locais"])
    horario_intro = random.choice(JANELAS_RODADAS[1]["horarios"][:4])
    item_sd = cen["item_especial_sd"]

    for j in jogadores:
        if j["papel"] == "senhor_dos_sonhos":
            j["localizacao"] = local_mais_proximo(cenario_id, local_intro)
            j["horario"] = horario_mais_proximo(horario_intro, 1)
            j["item"] = item_sd
            break

    local_bonito = local_intro.replace("_", " ")
    local_cenario = cen["artigo_local"]
    return (
        f"Prólogo da Noite ({horario_intro} — {local_bonito}): {nome_npc}, {desc_npc}, "
        f"foi encontrado(a) em um sono profundo do qual ninguém conseguiu acordar, "
        f"cercado(a) por um rastro de poeira dourada. {local_cenario.capitalize()} foi trancada e a investigação começou."
    )


def sincronizar_sd_com_evento_prolog(sala: dict, pub: dict, rodada: int):
    cenario_id = sala.get("cenario", "escola")
    cen = obter_cenario(cenario_id)
    hist = pub.get("historico_publico") or []
    local_ev = None
    hora_ev = None

    for item in reversed(hist):
        msg = str(item.get("mensagem", ""))
        m = re.search(r"\((\d{2}:\d{2})\s*-\s*([a-zA-Z_]+)\)", msg)
        if m:
            hora_ev = m.group(1)
            local_ev = m.group(2)
            break

    for j in sala["jogadores"]:
        if j["papel"] == "senhor_dos_sonhos":
            if local_ev and local_ev in cen["locais"]:
                j["localizacao"] = local_mais_proximo(cenario_id, local_ev)
            if hora_ev:
                j["horario"] = horario_mais_proximo(hora_ev, rodada)
            break


def montar_jogadores_iniciais(cenario_id: str, jogadores_input: list) -> list[dict]:
    cen = obter_cenario(cenario_id)
    
    # Normalizar entrada: pode ser lista de strings ou lista de dicts com nome/genero
    jogadores_normalizados = []
    for j in jogadores_input:
        if isinstance(j, str):
            jogadores_normalizados.append({"nome": j.strip(), "genero": "masculino"})
        elif isinstance(j, dict):
            nome = j.get("nome", "").strip()
            genero = j.get("genero", "masculino")
            if genero not in ("masculino", "feminino"):
                genero = "masculino"
            if nome:
                jogadores_normalizados.append({"nome": nome, "genero": genero})
    
    while len(jogadores_normalizados) < 5:
        jogadores_normalizados.append({"nome": f"Jogador {len(jogadores_normalizados) + 1}", "genero": "masculino"})
    jogadores_normalizados = jogadores_normalizados[:5]

    papeis = ["senhor_dos_sonhos", "detetive", "sonhador", "sonhador", "sonhador"]
    random.shuffle(papeis)

    perfis = cen["perfis"].copy()
    random.shuffle(perfis)

    horarios_r1 = random.sample(JANELAS_RODADAS[1]["horarios"], k=5)

    jogadores = []
    for idx in range(5):
        prof, loc, acao, item = perfis[idx]
        papel = papeis[idx]
        item_real = cen["item_especial_sd"] if papel == "senhor_dos_sonhos" else item
        jdata = jogadores_normalizados[idx]
        jogadores.append({
            "id": idx + 1,
            "nome": jdata["nome"],
            "genero": jdata["genero"],
            "papel": papel,
            "localizacao": loc,
            "acao": acao,
            "horario": horarios_r1[idx],
            "profissao": prof,
            "item": item_real,
        })
    return jogadores


def normalizar_atributos(est_jog: dict, meta_j: dict) -> dict:
    bruto = est_jog.get("atributos") if isinstance(est_jog.get("atributos"), dict) else est_jog
    chaves = ("localizacao", "acao", "horario", "profissao", "item")
    resultado = {}
    for k in chaves:
        if meta_j and meta_j.get(k):
            resultado[k] = meta_j[k]
        else:
            resultado[k] = bruto.get(k, "-")
    return resultado


def gerar_mensagem_encerramento(sala: dict, vencedor: str, motivo: str) -> str:
    cen = obter_cenario(sala.get("cenario", "escola"))
    sd_meta = next((j for j in sala["jogadores"] if j["papel"] == "senhor_dos_sonhos"), None)
    sd_nome = sd_meta["nome"] if sd_meta else "o Senhor dos Sonhos"
    local_str = cen["artigo_local"]

    if vencedor == "sonhadores":
        # Vitória dos sonhadores só acontece no amanhecer (após rodada 5)
        if motivo in ("votacao", "detetive", "amanhecer"):
            return (
                f"Amanheceu (07:00) — O Senhor dos Sonhos foi neutralizado! {sd_nome} (Senhor dos Sonhos) "
                f"estava impedido e todos em {local_str} conseguiram acordar!"
            )
        return (
            f"O feitiço se desfez! {sd_nome} (Senhor dos Sonhos) foi neutralizado(a) "
            f"e todos em {local_str} conseguiram acordar!"
        )

    if motivo == "amanhecer":
        return (
            f"O relógio marcou 07:00 e o sol nasceu sobre {local_str}... mas {sd_nome} "
            f"(Senhor dos Sonhos) permaneceu livre até o amanhecer e ninguém mais conseguiu acordar!"
        )

    return (
        f"A escuridão venceu! Sem mais sonhadores ativos para resistir, "
        f"{sd_nome} (Senhor dos Sonhos) dominou {local_str} e ninguém mais acordará!"
    )


def avaliar_vitoria_partida(sala: dict, pub: dict, rodada_atual: int) -> tuple[str, str]:
    jogadores_pub = pub.get("jogadores") or []
    status_por_id = {int(p["id"]): p.get("status", "ativo") for p in jogadores_pub}
    sd_meta = next((j for j in sala["jogadores"] if j["papel"] == "senhor_dos_sonhos"), None)
    st_sd = status_por_id.get(sd_meta["id"], "ativo") if sd_meta else "ativo"

    # Se nao resta nenhum jogador do bem ativo (todos dormindo ou presos)
    bons_ativos = [
        j for j in sala["jogadores"]
        if j["papel"] != "senhor_dos_sonhos" and status_por_id.get(j["id"], "ativo") == "ativo"
    ]
    if len(bons_ativos) == 0:
        if st_sd == "ativo":
            return "senhor_dos_sonhos", "dominacao"
        return "sonhadores", sala.get("motivo_prisao_sd") or "detetive"

    # Ao concluir as 5 rodadas jogaveis (07:00), avalia se o SD esta preso ou livre
    if rodada_atual > TOTAL_RODADAS_JOGAVEIS:
        if st_sd in ("preso", "morto_sono_eterno"):
            return "sonhadores", "amanhecer"
        return "senhor_dos_sonhos", "amanhecer"

    # Antes da rodada 5, o jogo nunca termina, mesmo se SD estiver preso ou dormindo
    return "em_andamento", ""


# --- ROTAS DE PAGINAS E IMAGENS ---
@app.route("/")
def pagina_index():
    return send_from_directory(WEB_DIR, "index.html")


@app.route("/mestre")
def pagina_mestre():
    return send_from_directory(WEB_DIR, "mestre.html")


@app.route("/jogador")
def pagina_jogador():
    return send_from_directory(WEB_DIR, "jogador.html")


@app.route("/assets/<path:filename>")
def pagina_assets(filename):
    return send_from_directory(os.path.join(WEB_DIR, "assets"), filename)


@app.route("/img/<path:filename>")
def pagina_img(filename):
    return send_from_directory(IMG_DIR, filename)


# --- ROTAS DE SALAS E ESTADO ---
@app.route("/api/salas", methods=["GET", "POST"])
def api_salas():
    if request.method == "GET":
        with SALAS_LOCK:
            lista = [
                {
                    "id": s["id"],
                    "nome": s["nome"],
                    "cenario": s["cenario"],
                    "modo_votacao": s["modo_votacao"],
                    "iniciada": s["iniciada"],
                    "jogadores": [{"id": j["id"], "nome": j["nome"], "genero": j.get("genero", "masculino")} for j in s["jogadores"]],
                    "ocupados": list(limpar_ocupacoes_expiradas(s).keys()),
                }
                for s in SALAS.values()
            ]
        return jsonify({"salas": lista})

    dados = request.get_json(force=True)
    sala_id = str(uuid.uuid4())[:6].upper()
    nome_sala = dados.get("nome", f"Sala {sala_id}").strip() or f"Sala {sala_id}"
    cenario = str(dados.get("cenario", "escola")).lower()
    modo_votacao = dados.get("modo_votacao", "publica")
    jogadores_input = dados.get("jogadores", ["Ana", "Bruno", "Carla", "Diego", "Eva"])

    jogadores = montar_jogadores_iniciais(cenario, jogadores_input)
    sala = {
        "id": sala_id,
        "prolog_port": None,
        "nome": nome_sala,
        "cenario": cenario,
        "modo_votacao": modo_votacao,
        "jogadores": jogadores,
        "jogadores_ocupados": {},
        "iniciada": False,
        "fase": "aguardando",
        "rodada_atual": 0,
        "categoria_sorteada": "localizacao",
        "respostas_enviadas": {},
        "votos_enviados": {},
        "revelacao_atual": [],
        "tasks_ativas": {},
        "tasks_concluidas": {},
        "mentira_usada": False,
        "mentira_pendente_rodada": False,
        "sono_usado": False,
        "sono_pendente": None,
        "alerta_privado_sd": None,
        "sabotagem_pendente": None,
        "sabotagem_usada": False,
        "feed_mestre": [],
        "registros_rodadas": {},
        "snapshots_rodadas": {},
        "investigacoes_detetive": [],
        "investigados_na_rodada": set(),
        "motivo_prisao_sd": "",
        "motivo_fim": "",
        "mensagem_fim": "",
    }
    with SALAS_LOCK:
        SALAS[sala_id] = sala
    return jsonify({"ok": True, "sala": sala})


@app.route("/api/sala/<sala_id>/sair", methods=["POST"])
def sair_jogador(sala_id):
    with SALAS_LOCK:
        sala = SALAS.get(sala_id.upper())
        if not sala:
            return jsonify({"ok": False}), 404
        dados = request.get_json(force=True, silent=True) or {}
        jid_str = str(dados.get("jogador_id", ""))
        token_req = dados.get("token", "")
        ocupados = sala.setdefault("jogadores_ocupados", {})
        atual = ocupados.get(jid_str)
        if isinstance(atual, dict) and atual.get("token") == token_req:
            del ocupados[jid_str]
    return jsonify({"ok": True})


@app.route("/api/sala/<sala_id>/entrar", methods=["POST"])
def entrar_jogador(sala_id):
    with SALAS_LOCK:
        sala = SALAS.get(sala_id.upper())
        if not sala:
            return jsonify({"ok": False, "erro": "Sala nao encontrada."}), 404
        if sala.get("iniciada"):
            return jsonify({"ok": False, "erro": "Partida ja iniciada."}), 400
        dados = request.get_json(force=True) or {}
        jid = int(dados.get("jogador_id", 0))
        genero = dados.get("genero", "masculino")
        token_req = dados.get("token", "")
        if genero not in ("masculino", "feminino"):
            genero = "masculino"
        jogador = next((j for j in sala["jogadores"] if j["id"] == jid), None)
        if not jogador:
            return jsonify({"ok": False, "erro": "Jogador invalido."}), 400
        ocupados = sala.setdefault("jogadores_ocupados", {})
        if str(jid) in ocupados:
            atual = ocupados[str(jid)]
            if isinstance(atual, dict) and atual.get("token") != token_req:
                return jsonify({"ok": False, "ocupado": True, "erro": "Este participante ja foi escolhido por outro jogador."}), 409
        ocupados[str(jid)] = {"token": token_req, "visto_em": time.time(), "genero": genero}
        jogador["genero"] = genero
    return jsonify({"ok": True})


@app.route("/api/sala/<sala_id>/iniciar", methods=["POST"])
def iniciar_sala(sala_id):
    with SALAS_LOCK:
        sala = SALAS.get(sala_id.upper())
        if not sala:
            return jsonify({"ok": False, "erro": "Sala nao encontrada."}), 404

        # Verificar se todos os 5 jogadores entraram
        ocupados = sala.get("jogadores_ocupados", {})
        if len(ocupados) < 5:
            return jsonify({"ok": False, "erro": f"Todos os 5 jogadores devem entrar antes de iniciar. Atualmente {len(ocupados)}/5 jogadores conectados."}), 400

        try:
            sala["prolog_port"] = PROLOG_POOL.start_room(sala["id"])
        except Exception as exc:
            return jsonify({"ok": False, "erro": str(exc)}), 503

        cenario_id = sala.get("cenario", "escola")
        jogadores_atuais = [{"nome": j["nome"], "genero": j.get("genero", "masculino")} for j in sala["jogadores"]]
        jogadores_sorteados = montar_jogadores_iniciais(cenario_id, jogadores_atuais)
        historia_intro = criar_historia_introducao(cenario_id, jogadores_sorteados)
        sala["jogadores"] = jogadores_sorteados

        res = prolog_acao({
            "tipo": "iniciar_partida",
            "modo_votacao": sala["modo_votacao"],
            "jogadores": sala["jogadores"],
        }, sala)
        if not res.get("ok"):
            return jsonify(res), 400

        sala["iniciada"] = True
        sala["fase"] = "habilidades"
        sala["rodada_atual"] = 1
        sala["categoria_sorteada"] = random.choice(CATEGORIAS)
        sala["respostas_enviadas"] = {}
        sala["votos_enviados"] = {}
        sala["revelacao_atual"] = []
        sala["tasks_concluidas"] = {}
        sala["mentira_usada"] = False
        sala["mentira_pendente_rodada"] = False
        sala["sono_usado"] = False
        sala["sono_pendente"] = None
        sala["alerta_privado_sd"] = None
        sala["sabotagem_pendente"] = None
        sala["sabotagem_usada"] = False
        sala["feed_mestre"] = []
        sala["registros_rodadas"] = {}
        sala["snapshots_rodadas"] = {}
        sala["investigacoes_detetive"] = []
        sala["investigados_na_rodada"] = set()
        sala["motivo_prisao_sd"] = ""
        sala["motivo_fim"] = ""
        sala["mensagem_fim"] = ""

        registrar_evento_cronologico(sala, 1, historia_intro)
        salvar_snapshot_rodada(sala, 1)
        status_map = {j["id"]: "ativo" for j in sala["jogadores"]}
        atribuir_tasks_fase(sala, ator_papel="senhor_dos_sonhos", status_map=status_map, fase_atual="habilidades")
        return jsonify({"ok": True, "sala_id": sala["id"]})


@app.route("/api/sala/<sala_id>/concluir_task", methods=["POST"])
def concluir_task(sala_id):
    with SALAS_LOCK:
        sala = SALAS.get(sala_id.upper())
        if not sala:
            return jsonify({"ok": False, "erro": "Sala nao encontrada."}), 404

        dados = request.get_json(force=True)
        jid = int(dados.get("jogador_id"))
        pontos = int(dados.get("pontos", 0))
        combo = int(dados.get("combo", 0))

        jogador = next((j for j in sala["jogadores"] if j["id"] == jid), None)
        if not jogador:
            return jsonify({"ok": False, "erro": "Jogador invalido."}), 400
        if str(jid) not in sala.get("tasks_ativas", {}):
            return jsonify({"ok": False, "erro": "Não há minigame ativo para este participante nesta fase."}), 403
        if sala.get("fase") not in ("habilidades", "fechamento"):
            return jsonify({"ok": False, "erro": "O minigame não está disponível nesta fase."}), 403

        prev = sala["tasks_concluidas"].get(str(jid), {"pontos": 0, "melhor_combo": 0})
        novo_pontos = max(int(prev.get("pontos", 0)), pontos)
        novo_combo = max(int(prev.get("melhor_combo", 0)), combo)

        modo_atual = sala["tasks_ativas"][str(jid)].get("modo", "poeira")
        titulo_task = CATALOGO_MINIGAMES.get(modo_atual, {}).get("titulo", "Minigame")

        resultado = {
            "pontos": novo_pontos,
            "melhor_combo": novo_combo,
            "titulo": titulo_task,
        }
        sala["tasks_concluidas"][str(jid)] = resultado
        sala["tasks_ativas"][str(jid)]["pontos"] = novo_pontos
        sala["tasks_ativas"][str(jid)]["melhor_combo"] = novo_combo

        return jsonify({"ok": True, "resultado": resultado})


@app.route("/api/sala/<sala_id>/habilidade", methods=["POST"])
def agir_habilidade(sala_id):
    with SALAS_LOCK:
        sala = SALAS.get(sala_id.upper())
        if not sala:
            return jsonify({"ok": False, "erro": "Sala nao encontrada."}), 404
        if sala.get("fase") != "habilidades":
            return jsonify({"ok": False, "erro": "A fase de habilidades já foi encerrada."}), 400

        dados = request.get_json(force=True)
        tipo = dados.get("acao_tipo")
        sd_id = int(dados.get("sd_id"))
        rodada_atual = int(sala.get("rodada_atual", 1))
        cenario_id = sala.get("cenario", "escola")

        if tipo == "sono_permanente":
            alvo_id = int(dados.get("alvo_id") or 0)
            if sala.get("sono_usado"):
                return jsonify({"ok": False, "erro": "Sono Permanente já foi utilizado."}), 400
            if not alvo_id or alvo_id == sd_id:
                return jsonify({"ok": False, "erro": "Selecione outro participante válido."}), 400

            alvo_meta = next((j for j in sala["jogadores"] if j["id"] == alvo_id), None)
            if not alvo_meta:
                return jsonify({"ok": False, "erro": "Alvo inválido."}), 400

            pub_validacao = prolog_estado_publico()
            status_alvo = next((p.get("status") for p in pub_validacao.get("jogadores", []) if int(p["id"]) == alvo_id), None)
            if status_alvo != "ativo":
                return jsonify({"ok": False, "erro": "O Sono Permanente só pode mirar em um participante ativo."}), 400

            sala["sono_usado"] = True
            sala["sono_pendente"] = {
                "sd_id": sd_id,
                "alvo_id": alvo_id,
                "rodada_origem": rodada_atual,
            }

        elif tipo == "sabotagem":
            alvo_id = int(dados.get("alvo_id") or 0)
            atributo = str(dados.get("atributo", "")).strip()
            novo_valor = str(dados.get("novo_valor", "")).strip()

            if sala.get("sabotagem_usada"):
                return jsonify({"ok": False, "erro": "Sabotagem já foi utilizada nesta partida."}), 400
            if atributo == "profissao" or atributo not in ("localizacao", "acao", "horario", "item"):
                return jsonify({"ok": False, "erro": "Atributo inválido para sabotagem."}), 400
            if not novo_valor:
                return jsonify({"ok": False, "erro": "Selecione um valor válido para sabotar."}), 400

            alvo_meta = next((j for j in sala["jogadores"] if j["id"] == alvo_id), None)
            if not alvo_meta or alvo_id == sd_id:
                return jsonify({"ok": False, "erro": "Selecione outro participante válido."}), 400

            pub_validacao = prolog_estado_publico()
            status_alvo = next((p.get("status") for p in pub_validacao.get("jogadores", []) if int(p["id"]) == alvo_id), None)
            if status_alvo != "ativo":
                return jsonify({"ok": False, "erro": "A sabotagem só pode atingir um participante ativo."}), 400

            opcoes_validas = opcoes_da_rodada(cenario_id, rodada_atual).get(atributo, [])
            if novo_valor not in opcoes_validas:
                return jsonify({"ok": False, "erro": "Valor de sabotagem inválido para esta rodada."}), 400

            valor_original = str(alvo_meta.get(atributo, ""))
            if novo_valor == valor_original:
                return jsonify({"ok": False, "erro": f"{alvo_meta['nome']} já possui esse mesmo valor em {atributo}."}), 400

            res_sab = prolog_acao({
                "tipo": "sabotagem",
                "sd_id": sd_id,
                "alvo_id": alvo_id,
                "atributo": atributo,
                "novo_valor": novo_valor,
            }, sala)
            if not res_sab.get("ok"):
                return jsonify({"ok": False, "erro": res_sab.get("erro", "Falha ao aplicar sabotagem.")}), 400

            sala["sabotagem_usada"] = True
            sala["sabotagem_pendente"] = {
                "alvo_id": alvo_id,
                "atributo": atributo,
                "valor_original": valor_original,
            }
            alvo_meta[atributo] = novo_valor
            salvar_snapshot_rodada(sala, rodada_atual)
            sala["categoria_sorteada"] = atributo

        elif tipo == "pular":
            pass
        else:
            return jsonify({"ok": False, "erro": "Tipo de ação inválido."}), 400

        sala["fase"] = "pergunta"
        if tipo != "sabotagem":
            sala["categoria_sorteada"] = random.choice(CATEGORIAS)
        reg = garantir_registro_rodada(sala, rodada_atual)
        reg["categoria"] = sala["categoria_sorteada"]
        sala["respostas_enviadas"] = {}
        sala["mentira_pendente_rodada"] = False

        # Após SD agir, atribuir tasks para todos os ativos (incluindo SD) enquanto aguardam fase pergunta
        pub_check = prolog_estado_publico()
        status_map = {int(p["id"]): p.get("status", "ativo") for p in pub_check.get("jogadores", [])}
        atribuir_tasks_fase(sala, ator_papel="senhor_dos_sonhos", status_map=status_map, fase_atual="habilidades")

        return jsonify({"ok": True, "fase": sala["fase"], "categoria": sala["categoria_sorteada"]})


@app.route("/api/sala/<sala_id>/responder", methods=["POST"])
def responder_pergunta(sala_id):
    with SALAS_LOCK:
        sala = SALAS.get(sala_id.upper())
        if not sala:
            return jsonify({"ok": False, "erro": "Sala nao encontrada."}), 404
        dados = request.get_json(force=True)
        jid = int(dados.get("jogador_id"))
        if str(jid) in sala["respostas_enviadas"]:
            return jsonify({"ok": True, "fase": sala["fase"]})

        if sala.get("fase") != "pergunta":
            return jsonify({"ok": False, "erro": "Esta rodada não está mais na fase de respostas."}), 400

        raw_valor = str(dados.get("valor", "")).strip()
        pub = prolog_estado_publico()
        rodada = int(sala.get("rodada_atual", 1))
        rodada_prolog = int(pub.get("rodada", 1))

        forcou_mentira = False
        if raw_valor.startswith("MENTIRA|"):
            forcou_mentira = True
            valor = raw_valor.split("|", 1)[1]
        else:
            valor = raw_valor

        meta_j = next((j for j in sala["jogadores"] if j["id"] == jid), None)
        if not meta_j:
            return jsonify({"ok": False, "erro": "Jogador inválido."}), 400
        # Jogador preso ou morto não pode responder
        pub_check = prolog_estado_publico()
        status_jogador = next((p.get("status") for p in pub_check.get("jogadores", []) if int(p["id"]) == jid), "ativo")
        if status_jogador != "ativo":
            return jsonify({"ok": False, "erro": "Jogador preso ou eliminado não pode responder."}), 400
        est_jog = prolog_estado_jogador(jid)
        attrs_atuais = normalizar_atributos(est_jog, meta_j)
        cat = sala["categoria_sorteada"]
        valor_real = str(attrs_atuais.get(cat, ""))

        is_sd = bool(meta_j and meta_j["papel"] == "senhor_dos_sonhos")
        eh_mentira = is_sd and (forcou_mentira or valor != valor_real)

        if eh_mentira:
            if sala.get("mentira_usada"):
                return jsonify({"ok": False, "erro": "Você já utilizou sua mentira nesta partida."}), 400

            res = prolog_acao({
                "tipo": "mentira",
                "sd_id": jid,
                "valor": valor,
            }, sala)
            if not res.get("ok"):
                prolog_acao({
                    "tipo": "responder",
                    "rodada": rodada_prolog,
                    "jogador_id": jid,
                    "valor": valor_real,
                }, sala)

            sala["mentira_usada"] = True
            sala["mentira_pendente_rodada"] = True
        else:
            res = prolog_acao({
                "tipo": "responder",
                "rodada": rodada_prolog,
                "jogador_id": jid,
                "valor": valor_real,
            })
            if not res.get("ok"):
                bruto_prolog = est_jog.get("atributos") if isinstance(est_jog.get("atributos"), dict) else est_jog
                val_orig = str(bruto_prolog.get(cat, valor_real))
                prolog_acao({
                    "tipo": "responder",
                    "rodada": rodada_prolog,
                    "jogador_id": jid,
                    "valor": val_orig,
                }, sala)

        sala["respostas_enviadas"][str(jid)] = valor

        ativos_ids = [str(j["id"]) for j in pub.get("jogadores", []) if j["status"] == "ativo"]
        if ativos_ids and all(aid in sala["respostas_enviadas"] for aid in ativos_ids):
            if sala.get("mentira_pendente_rodada"):
                registrar_evento_cronologico(sala, rodada, "Aviso do Mestre: alguém mentiu nesta rodada!")
                sala["mentira_pendente_rodada"] = False

            rev = prolog_acao({"tipo": "revelar_respostas"}, sala)
            lista_rev = rev.get("dados", {}).get("respostas", [])
            respostas_rodada = []
            for item in lista_rev:
                eid = str(item.get("jogador_id") or item.get("id") or "")
                if eid in sala["respostas_enviadas"]:
                    item["valor"] = sala["respostas_enviadas"][eid]
                meta_r = next((j for j in sala["jogadores"] if str(j["id"]) == eid), None)
                respostas_rodada.append({
                    "jogador_id": int(eid) if eid.isdigit() else 0,
                    "nome": meta_r["nome"] if meta_r else (item.get("nome") or f"Jogador {eid}"),
                    "valor": item.get("valor", "-"),
                })
            reg = garantir_registro_rodada(sala, rodada)
            reg["categoria"] = cat
            reg["respostas"] = respostas_rodada
            sala["revelacao_atual"] = lista_rev
            sala["fase"] = "revelacao"

        return jsonify({"ok": True, "fase": sala["fase"]})


@app.route("/api/sala/<sala_id>/abrir_votacao", methods=["POST"])
def abrir_votacao(sala_id):
    with SALAS_LOCK:
        sala = SALAS.get(sala_id.upper())
        if not sala:
            return jsonify({"ok": False, "erro": "Sala nao encontrada."}), 404
        if sala.get("fase") != "revelacao":
            return jsonify({"ok": False, "erro": "A votação só pode ser aberta após a revelação."}), 400
        sala["fase"] = "votacao"
        sala["votos_enviados"] = {}
        return jsonify({"ok": True, "fase": "votacao"})


@app.route("/api/sala/<sala_id>/votar", methods=["POST"])
def votar_jogador(sala_id):
    with SALAS_LOCK:
        sala = SALAS.get(sala_id.upper())
        if not sala:
            return jsonify({"ok": False, "erro": "Sala nao encontrada."}), 404
        if sala.get("fase") != "votacao":
            return jsonify({"ok": False, "erro": "A votação já foi encerrada."}), 400

        dados = request.get_json(force=True)
        jid = int(dados.get("jogador_id"))
        if str(jid) in sala["votos_enviados"]:
            return jsonify({"ok": True, "fase": sala["fase"]})

        alvo_raw = str(dados.get("alvo", "abstencao")).strip()
        alvo_formatado = int(alvo_raw) if alvo_raw.isdigit() else "abstencao"
        sala["votos_enviados"][str(jid)] = alvo_formatado

        pub = prolog_estado_publico()
        rodada_atual = int(sala.get("rodada_atual", 1))
        ativos_ids = [str(j["id"]) for j in pub.get("jogadores", []) if j["status"] == "ativo"]

        if ativos_ids and all(aid in sala["votos_enviados"] for aid in ativos_ids):
            preso_antes = obter_preso_atual(sala, pub)
            reg = garantir_registro_rodada(sala, rodada_atual)
            votos_detalhe = []
            for eid_str, alvo_v in sala["votos_enviados"].items():
                eleitor_m = next((j for j in sala["jogadores"] if str(j["id"]) == eid_str), None)
                if alvo_v == "abstencao":
                    alvo_nome = "Abstenção"
                else:
                    alvo_m = next((j for j in sala["jogadores"] if j["id"] == alvo_v), None)
                    alvo_nome = alvo_m["nome"] if alvo_m else f"Jogador {alvo_v}"
                votos_detalhe.append({
                    "eleitor": eleitor_m["nome"] if eleitor_m else f"Jogador {eid_str}",
                    "alvo": alvo_nome,
                })

            if sala["modo_votacao"] == "publica":
                reg["votos_individuais"] = votos_detalhe

            sufixo_custodia = (
                f" ({preso_antes['nome']} continua detido(a).)"
                if preso_antes else ""
            )

            lista_votos = [
                {"eleitor": int(eid), "alvo": v}
                for eid, v in sala["votos_enviados"].items()
            ]
            # Envia ao Prolog para aplicar a regra de maioria absoluta e atualizar status
            prolog_acao({"tipo": "votar", "votos": lista_votos}, sala)

            total_eleitores = len(sala["votos_enviados"])
            contagem = {}
            for v in sala["votos_enviados"].values():
                if v != "abstencao":
                    contagem[v] = contagem.get(v, 0) + 1

            ordenados = sorted(contagem.items(), key=lambda x: x[1], reverse=True)
            mais_votado_id = ordenados[0][0] if ordenados else None
            votos_max = ordenados[0][1] if ordenados else 0
            segundo_max = ordenados[1][1] if len(ordenados) > 1 else 0

            # Regra estrita: precisa de maioria absoluta (> metade de todos os votos, vencendo abstencoes e empates)
            tem_maioria = bool(mais_votado_id and (votos_max * 2 > total_eleitores) and (votos_max > segundo_max))

            if not tem_maioria:
                if not contagem:
                    msg_voto = f"Votação encerrada: todos se abstiveram e ninguém foi colocado para dormir.{sufixo_custodia}"
                else:
                    msg_voto = (
                        f"Votação encerrada sem maioria absoluta (empate ou excesso de abstenções); "
                        f"ninguém foi colocado para dormir.{sufixo_custodia}"
                    )
                reg["resultado_votacao"] = msg_voto
                registrar_evento_cronologico(sala, rodada_atual, msg_voto)
                sala["fase"] = "fechamento"
                status_map = {int(p["id"]): p.get("status", "ativo") for p in pub.get("jogadores", [])}
                atribuir_tasks_fase(sala, ator_papel="detetive", status_map=status_map, fase_atual="fechamento")
                return jsonify({"ok": True, "fase": sala["fase"]})

            mais_votado_m = next((j for j in sala["jogadores"] if j["id"] == mais_votado_id), None)
            if mais_votado_m:
                if mais_votado_m["papel"] == "senhor_dos_sonhos":
                    sala["motivo_prisao_sd"] = "votacao"
                msg_voto = (
                    f"Votação encerrada: {mais_votado_m['nome']} recebeu a maioria absoluta dos votos "
                    f"({votos_max}/{total_eleitores}) e foi colocado(a) para dormir!{sufixo_custodia}"
                )
            else:
                msg_voto = f"Votação apurada.{sufixo_custodia}"

            reg["resultado_votacao"] = msg_voto
            registrar_evento_cronologico(sala, rodada_atual, msg_voto)

            # Nova regra: jogo NÃO encerra antecipadamente quando SD é votado para dormir
            # A partida continua até o amanhecer (após rodada 5)
            sala["fase"] = "fechamento"
            status_map = {int(p["id"]): p.get("status", "ativo") for p in pub.get("jogadores", [])}
            atribuir_tasks_fase(sala, ator_papel="detetive", status_map=status_map, fase_atual="fechamento")

        return jsonify({"ok": True, "fase": sala["fase"]})


@app.route("/api/sala/<sala_id>/investigar", methods=["POST"])
def investigar_acao(sala_id):
    with SALAS_LOCK:
        sala = SALAS.get(sala_id.upper())
        if not sala:
            return jsonify({"ok": False, "erro": "Sala nao encontrada."}), 404
        dados = request.get_json(force=True)
        detetive_id = int(dados["detetive_id"])
        alvo_id = int(dados["alvo_id"])

        if alvo_id == detetive_id:
            return jsonify({"ok": False, "erro": "O Detetive não pode investigar a si mesmo."}), 400

        investigacoes = sala.setdefault("investigacoes_detetive", [])
        if len(investigacoes) >= MAX_INVESTIGACOES_PARTIDA:
            return jsonify({"ok": False, "erro": f"Limite máximo de {MAX_INVESTIGACOES_PARTIDA} investigações na partida já atingido."}), 400

        if len(sala.get("investigados_na_rodada", set())) >= 1:
            return jsonify({"ok": False, "erro": "Você já realizou sua investigação nesta rodada."}), 400

        if any(r["alvo_id"] == alvo_id for r in investigacoes):
            return jsonify({"ok": False, "erro": "Este participante já foi investigado anteriormente."}), 400

        res = prolog_acao({
            "tipo": "investigar",
            "detetive_id": detetive_id,
            "alvo_id": alvo_id,
        }, sala)
        if not res.get("ok"):
            return jsonify({"ok": False, "erro": res.get("erro", "Não foi possível investigar este participante.")}), 400

        rodada_atual = int(sala.get("rodada_atual", 1))
        attrs_rodada = dict(sala.get("snapshots_rodadas", {}).get(rodada_atual, {}).get(alvo_id, {}))

        investigacoes.append({
            "alvo_id": alvo_id,
            "rodada": rodada_atual,
            "atributos": attrs_rodada,
        })
        sala.setdefault("investigados_na_rodada", set()).add(alvo_id)

        pub = prolog_estado_publico()
        dossie = montar_dossie_investigados(sala, pub)
        alvo_meta = next((j for j in sala["jogadores"] if j["id"] == alvo_id), None)

        return jsonify({
            "ok": True,
            "dados": {
                "alvo_id": alvo_id,
                "alvo_nome": alvo_meta["nome"] if alvo_meta else f"Jogador #{alvo_id}",
                "rodada": rodada_atual,
                "atributos": attrs_rodada,
                "dossie": dossie,
            },
        })


@app.route("/api/sala/<sala_id>/prisao_e_avancar", methods=["POST"])
def prisao_e_avancar(sala_id):
    with SALAS_LOCK:
        sala = SALAS.get(sala_id.upper())
        if not sala:
            return jsonify({"ok": False, "erro": "Sala nao encontrada."}), 404
        if sala.get("fase") != "fechamento":
            return jsonify({"ok": False, "erro": "Esta rodada já foi avançada."}), 400

        dados = request.get_json(force=True)
        detetive_id = int(dados["detetive_id"])
        opcao = dados.get("opcao", "manter_ou_nao_alterar")
        alvo_id = int(dados.get("alvo_id", 0) or 0)
        cenario_id = sala.get("cenario", "escola")
        cen = obter_cenario(cenario_id)

        if opcao == "prender" and alvo_id == detetive_id:
            return jsonify({"ok": False, "erro": "O Detetive não pode prender a si mesmo."}), 400

        rodada_atual = int(sala.get("rodada_atual", 1))
        pub_antes = prolog_estado_publico()
        preso_antes = obter_preso_atual(sala, pub_antes)

        if opcao == "prender":
            if not alvo_id:
                return jsonify({"ok": False, "erro": "Selecione um participante ativo para prender."}), 400
            if preso_antes and preso_antes["id"] == alvo_id:
                return jsonify({"ok": False, "erro": f"{preso_antes['nome']} já está detido(a) e não pode ser preso(a) novamente."}), 400

        if opcao == "prender" and preso_antes is not None and preso_antes["id"] != alvo_id:
            prolog_acao({
                "tipo": "prender",
                "detetive_id": detetive_id,
                "opcao": "libertar",
                "alvo_id": preso_antes["id"],
            }, sala)

        res_prisao = prolog_acao({
            "tipo": "prender",
            "detetive_id": detetive_id,
            "opcao": opcao,
            "alvo_id": alvo_id,
        }, sala)
        if not res_prisao.get("ok"):
            return jsonify(res_prisao), 400

        alvo_meta = next((j for j in sala["jogadores"] if j["id"] == alvo_id), None)
        if opcao == "prender" and alvo_meta:
            if alvo_meta["papel"] == "senhor_dos_sonhos":
                sala["motivo_prisao_sd"] = "detetive"
            if preso_antes and preso_antes["id"] != alvo_meta["id"]:
                registrar_evento_cronologico(
                    sala,
                    rodada_atual,
                    f"Decisão do Detetive: {preso_antes['nome']} foi solto(a) e {alvo_meta['nome']} foi detido(a) no lugar.",
                )
            else:
                registrar_evento_cronologico(
                    sala,
                    rodada_atual,
                    f"Decisão do Detetive: {alvo_meta['nome']} foi detido(a) sob custódia.",
                )
        elif opcao == "libertar":
            if preso_antes:
                registrar_evento_cronologico(
                    sala,
                    rodada_atual,
                    f"Decisão do Detetive: {preso_antes['nome']} foi solto(a) e não há mais ninguém detido.",
                )
            else:
                registrar_evento_cronologico(
                    sala,
                    rodada_atual,
                    "Decisão do Detetive: ninguém estava detido; situação mantida.",
                )
        else:
            if preso_antes:
                registrar_evento_cronologico(
                    sala,
                    rodada_atual,
                    f"Decisão do Detetive: {preso_antes['nome']} continua detido(a).",
                )
            else:
                registrar_evento_cronologico(
                    sala,
                    rodada_atual,
                    "Decisão do Detetive: ninguém foi preso nesta rodada.",
                )

        nova_rodada = rodada_atual + 1
        sala["rodada_atual"] = nova_rodada
        novo_horario = JANELAS_RODADAS.get(rodada_atual, JANELAS_RODADAS[TOTAL_RODADAS_JOGAVEIS])["fim"]

        if rodada_atual <= TOTAL_RODADAS_JOGAVEIS:
            prolog_acao({
                "tipo": "avancar_rodada",
                "novo_horario": novo_horario,
            }, sala)

        pub_depois = prolog_estado_publico()

        hist_prolog = pub_depois.get("historico_publico") or []
        for item in hist_prolog:
            msg = str(item.get("mensagem", ""))
            if msg.startswith(f"Evento da Rodada {nova_rodada}"):
                registrar_evento_cronologico(sala, nova_rodada, msg)
                break

        sabotagem_pend = sala.get("sabotagem_pendente")
        if sabotagem_pend:
            alvo_sab = next((j for j in sala["jogadores"] if j["id"] == sabotagem_pend["alvo_id"]), None)
            if alvo_sab:
                alvo_sab[sabotagem_pend["atributo"]] = sabotagem_pend["valor_original"]
            sala["sabotagem_pendente"] = None

        sono_pend = sala.get("sono_pendente")
        sd_colocou_dormir_agora = False
        sala["alerta_privado_sd"] = None

        if sono_pend:
            vitima = next((j for j in sala["jogadores"] if j["id"] == sono_pend["alvo_id"]), None)
            status_depois_map = {int(p["id"]): p.get("status", "ativo") for p in pub_depois.get("jogadores", [])}
            status_vitima = status_depois_map.get(sono_pend["alvo_id"], "ativo")

            if vitima and status_vitima != "ativo":
                motivo_falha = "colocado(a) para dormir na votação" if status_vitima == "morto_sono_eterno" else "preso(a)"
                registrar_evento_cronologico(
                    sala,
                    nova_rodada,
                    f"O Senhor dos Sonhos tentou colocar {vitima['nome']} para dormir, "
                    f"mas não conseguiu porque o participante já havia sido {motivo_falha}!",
                )
                sala["alerta_privado_sd"] = {
                    "rodada": nova_rodada,
                    "mensagem": (
                        f"Você falhou em colocar {vitima['nome']} para dormir! "
                        f"O participante foi {motivo_falha} antes que o Sono Permanente se completasse."
                    ),
                }
            else:
                res_sono = prolog_acao({
                    "tipo": "sono_permanente",
                    "sd_id": sono_pend["sd_id"],
                    "alvo_id": sono_pend["alvo_id"],
                }, sala)
                if res_sono.get("ok") and vitima:
                    sd_colocou_dormir_agora = True
                    sd_meta = next((j for j in sala["jogadores"] if j["id"] == sono_pend["sd_id"]), None)
                    if sd_meta:
                        sd_meta["localizacao"] = vitima["localizacao"]
                        sd_meta["horario"] = vitima["horario"]
                        sd_meta["item"] = cen["item_especial_sd"]
                    registrar_evento_cronologico(
                        sala,
                        nova_rodada,
                        f"Ao iniciar a Rodada {nova_rodada}, {vitima['nome']} não acordou e entrou em Sono Permanente "
                        f"em {vitima['localizacao'].replace('_', ' ')}!",
                    )
            sala["sono_pendente"] = None
            pub_depois = prolog_estado_publico()

        vencedor, motivo = avaliar_vitoria_partida(sala, pub_depois, nova_rodada)

        if vencedor != "em_andamento" or nova_rodada > TOTAL_RODADAS_JOGAVEIS:
            sala["fase"] = "encerrada"
            sala["tasks_ativas"] = {}
            sala["motivo_fim"] = motivo or "amanhecer"
            msg_fim = gerar_mensagem_encerramento(sala, vencedor or "senhor_dos_sonhos", sala["motivo_fim"])
            sala["mensagem_fim"] = msg_fim
            registrar_evento_cronologico(sala, nova_rodada, msg_fim)
        else:
            janela = JANELAS_RODADAS.get(nova_rodada, JANELAS_RODADAS[TOTAL_RODADAS_JOGAVEIS])["horarios"]
            sorteados = random.sample(janela, k=min(len(sala["jogadores"]), len(janela)))
            for idx, j in enumerate(sala["jogadores"]):
                j["horario"] = sorteados[idx % len(sorteados)]
                if j["papel"] == "senhor_dos_sonhos":
                    j["item"] = cen["item_especial_sd"] if sd_colocou_dormir_agora else random.choice(cen["itens_comuns"])

            if not sd_colocou_dormir_agora:
                sincronizar_sd_com_evento_prolog(sala, pub_depois, rodada=nova_rodada)

            for jogador_meta in sala["jogadores"]:
                prolog_acao({
                    "tipo": "atualizar_atributos",
                    "jogador_id": jogador_meta["id"],
                    "localizacao": jogador_meta["localizacao"],
                    "acao": jogador_meta["acao"],
                    "horario": jogador_meta["horario"],
                    "profissao": jogador_meta["profissao"],
                    "item": jogador_meta["item"],
                }, sala)
            salvar_snapshot_rodada(sala, nova_rodada)

            sala["categoria_sorteada"] = random.choice(CATEGORIAS)
            sala["respostas_enviadas"] = {}
            sala["mentira_pendente_rodada"] = False
            sala["votos_enviados"] = {}
            sala["revelacao_atual"] = []
            sala["investigados_na_rodada"] = set()

            sincronizar_status_prolog(sala)
            status_map = {j["id"]: j.get("status", "ativo") for j in sala["jogadores"]}
            sd_meta = next((j for j in sala["jogadores"] if j["papel"] == "senhor_dos_sonhos"), None)
            sd_ativo = bool(sd_meta and status_map.get(sd_meta["id"], "ativo") == "ativo")

            if sd_ativo:
                sala["fase"] = "habilidades"
                atribuir_tasks_fase(sala, ator_papel="senhor_dos_sonhos", status_map=status_map, fase_atual="habilidades")
            else:
                sala["fase"] = "pergunta"
                sala["tasks_ativas"] = {}
                reg = garantir_registro_rodada(sala, nova_rodada)
                reg["categoria"] = sala["categoria_sorteada"]

        return jsonify({"ok": True, "fase": sala["fase"]})


@app.route("/api/sala/<sala_id>/estado", methods=["GET"])
def estado_da_sala(sala_id):
    with SALAS_LOCK:
        sala = SALAS.get(sala_id.upper())
        if not sala:
            return jsonify({"ok": False, "erro": "Sala nao encontrada."}), 404

        cenario_id = sala.get("cenario", "escola")
        jid_raw = request.args.get("jogador_id")
        token_req = request.args.get("token", "")
        ocupados = limpar_ocupacoes_expiradas(sala)

        if jid_raw:
            jid_str = str(int(jid_raw))
            dono_atual = ocupados.get(jid_str)
            if dono_atual and dono_atual.get("token") != token_req:
                return jsonify({
                    "ok": False,
                    "ocupado": True,
                    "erro": "Este participante ja foi escolhido por outro jogador.",
                }), 409
            if token_req:
                ocupados[jid_str] = {"token": token_req, "visto_em": time.time()}

        if not sala["iniciada"]:
            pub_lobby = {
                "rodada": 0,
                "horario": "19:00",
                "vencedor": "aguardando",
                "modo_votacao": sala["modo_votacao"],
                "historico_publico": [
                    {"rodada": 0, "mensagem": f"19:00 — Aguardando jogadores entrarem ({len(ocupados)}/5)..."}
                ],
                "jogadores": [
                    {
                        "id": j["id"],
                        "nome": j["nome"],
                        "status": "conectado" if str(j["id"]) in ocupados else "aguardando",
                    }
                    for j in sala["jogadores"]
                ],
            }
            ocupados_lobby = limpar_ocupacoes_expiradas(sala)
            conectados_lobby = len(ocupados_lobby)
            total_jogadores = len(sala["jogadores"])
            resposta_lobby = {
                "ok": True,
                "sala": {
                    "id": sala["id"],
                    "nome": sala["nome"],
                    "cenario": cenario_id,
                    "modo_votacao": sala["modo_votacao"],
                    "total_rodadas": TOTAL_RODADAS_JOGAVEIS,
                    "iniciada": False,
                    "fase": "aguardando",
                    "categoria_sorteada": "-",
                    "revelacao_atual": [],
                    "respostas_count": 0,
                    "votos_count": 0,
                    "ativos_count": 5,
                    "conectados_count": conectados_lobby,
                    "total_jogadores": total_jogadores,
                    "jogadores_meta": [
                        {"id": j["id"], "nome": j["nome"], "papel": "oculto"}
                        for j in sala["jogadores"]
                    ],
                    "tasks_concluidas": {},
                    "opcoes_rodada": opcoes_da_rodada(cenario_id, 1),
                    "historico_rodadas": [],
                    "motivo_fim": "",
                    "mensagem_fim": "",
                    "jogadores_ocupados": ocupados_lobby,
                },
                "publico": pub_lobby,
            }
            if jid_raw:
                jid = int(jid_raw)
                meta_j = next((j for j in sala["jogadores"] if j["id"] == jid), None)
                resposta_lobby["jogador"] = {
                    "id": jid,
                    "nome": meta_j["nome"] if meta_j else f"Jogador {jid}",
                    "papel": "oculto",
                    "genero": meta_j.get("genero", "masculino") if meta_j else "masculino",
                    "status": "aguardando",
                    "atributos": {},
                    "historico_privado": [],
                }
            return jsonify(resposta_lobby)

        pub = prolog_estado_publico()
        rodada_atual = int(sala.get("rodada_atual", 1))
        vencedor_atual, motivo_atual = avaliar_vitoria_partida(sala, pub, rodada_atual)
        if vencedor_atual != "em_andamento":
            sala["fase"] = "encerrada"
            if not sala.get("mensagem_fim"):
                sala["motivo_fim"] = motivo_atual
                sala["mensagem_fim"] = gerar_mensagem_encerramento(sala, vencedor_atual, motivo_atual)

        revelar_papeis = (sala["fase"] == "encerrada" or rodada_atual > TOTAL_RODADAS_JOGAVEIS)

        pub["rodada"] = rodada_atual
        pub["vencedor"] = vencedor_atual
        if sala["fase"] == "encerrada":
            pub["horario"] = "07:00"
        else:
            janela_atual = JANELAS_RODADAS.get(rodada_atual, JANELAS_RODADAS[TOTAL_RODADAS_JOGAVEIS])
            pub["horario"] = janela_atual["inicio"] if sala["fase"] in ("habilidades", "pergunta") else janela_atual["fim"]

        pub["historico_publico"] = list(sala.get("feed_mestre", []))

        jogadores_meta = [
            {
                "id": j["id"],
                "nome": j["nome"],
                "papel": j["papel"] if revelar_papeis else "oculto",
            }
            for j in sala["jogadores"]
        ]

        regs = sala.get("registros_rodadas", {})
        historico_rodadas = [
            regs[r] for r in sorted(regs.keys(), reverse=True)
        ]

        ativos_count = sum(1 for p in pub.get("jogadores", []) if p.get("status") == "ativo")
        revelacao_segura = sala["revelacao_atual"] if sala["fase"] in ("revelacao", "votacao", "fechamento", "encerrada") else []

        ocupados_limpos = limpar_ocupacoes_expiradas(sala)
        conectados_count = len(ocupados_limpos)
        total_jogadores = len(sala["jogadores"])
        resposta = {
            "ok": True,
            "sala": {
                "id": sala["id"],
                "nome": sala["nome"],
                "cenario": cenario_id,
                "modo_votacao": sala["modo_votacao"],
                "total_rodadas": TOTAL_RODADAS_JOGAVEIS,
                "iniciada": True,
                "fase": sala["fase"],
                "categoria_sorteada": sala["categoria_sorteada"],
                "revelacao_atual": revelacao_segura,
                "respostas_count": len(sala.get("respostas_enviadas", {})),
                "votos_count": len(sala.get("votos_enviados", {})),
                "ativos_count": ativos_count,
                "conectados_count": conectados_count,
                "total_jogadores": total_jogadores,
                "jogadores_meta": jogadores_meta,
                "tasks_concluidas": sala["tasks_concluidas"],
                "opcoes_rodada": opcoes_da_rodada(cenario_id, rodada_atual),
                "mentira_usada": sala.get("mentira_usada", False),
                "sono_usado": sala.get("sono_usado", False),
                "sabotagem_usada": sala.get("sabotagem_usada", False),
                "historico_rodadas": historico_rodadas,
                "motivo_fim": sala.get("motivo_fim", ""),
                "mensagem_fim": sala.get("mensagem_fim", ""),
                "jogadores_ocupados": ocupados_limpos,
            },
            "publico": pub,
        }

        if jid_raw:
            jid = int(jid_raw)
            jid_str = str(jid)
            est_jog = prolog_estado_jogador(jid)
            meta_j = next((j for j in sala["jogadores"] if j["id"] == jid), None)
            if meta_j:
                est_jog["papel"] = meta_j["papel"]
                est_jog.setdefault("nome", meta_j["nome"])
                est_jog["genero"] = meta_j.get("genero", "masculino")
            est_jog["atributos"] = normalizar_atributos(est_jog, meta_j)

            if isinstance(est_jog.get("historico_privado"), list):
                est_jog["historico_privado"] = list(reversed(est_jog["historico_privado"]))

            if meta_j and meta_j["papel"] == "senhor_dos_sonhos":
                alerta_sd = sala.get("alerta_privado_sd")
                if alerta_sd and alerta_sd.get("rodada") == rodada_atual:
                    est_jog["alerta_privado"] = alerta_sd["mensagem"]

            if meta_j and meta_j["papel"] == "detetive":
                dossie = montar_dossie_investigados(sala, pub)
                est_jog["dossie_investigados"] = dossie
                est_jog["investigacoes_restantes"] = max(0, MAX_INVESTIGACOES_PARTIDA - len(dossie))
                est_jog["ja_investigou_rodada"] = len(sala.get("investigados_na_rodada", set())) >= 1

            resposta["jogador"] = est_jog
            resposta["task_atual"] = sala["tasks_ativas"].get(jid_str)
            resposta["task_concluida_info"] = sala["tasks_concluidas"].get(jid_str)
            resposta["ja_respondeu"] = jid_str in sala["respostas_enviadas"]
            resposta["ja_votou"] = jid_str in sala["votos_enviados"]

        return jsonify(resposta)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)