import random
from config.scenarios import obter_cenario

CATALOGO_MINIGAMES = {
    "calibrar": {
        "modo": "calibrar",
        "titulo": "Estabilizador de Precisão",
        "instrucao": "Clique ou toque na tela exatamente quando o marcador cruzar a zona verde!",
    },
    "pulso": {
        "modo": "pulso",
        "titulo": "Sincronia de Pulso Vital",
        "instrucao": "Acompanhe o ritmo e clique quando o indicador atingir a faixa azul!",
    },
    "runas": {
        "modo": "runas",
        "titulo": "Selo dos Símbolos",
        "instrucao": "Selecione o símbolo correspondente antes que a barra de energia se esgote!",
    },
    "poeira": {
        "modo": "poeira",
        "titulo": "Coleta de Essência Dourada",
        "instrucao": "Toque nas esferas douradas flutuantes e desvie das esferas vermelhas!",
    },
    "memoria": {
        "modo": "memoria",
        "titulo": "Pares Oníricos",
        "instrucao": "Encontre os pares de cartas iguais no tabuleiro para estabilizar o sonho!",
    },
    "sequencia": {
        "modo": "sequencia",
        "titulo": "Eco de Luzes",
        "instrucao": "Observe a sequência luminosa e repita os cristais na mesma ordem!",
    },
    "cifra": {
        "modo": "cifra",
        "titulo": "Decodificador de Trava",
        "instrucao": "Clique nos números em ordem crescente (1 até 6) o mais rápido possível!",
    },
    "reflexo": {
        "modo": "reflexo",
        "titulo": "Sentinela do Despertar",
        "instrucao": "Toque nos alvos brilhantes assim que surgirem antes que desapareçam!",
    },
}

MODOS_DISPONIVEIS = list(CATALOGO_MINIGAMES.keys())


def criar_task_para_jogador(cenario_id: str, localizacao: str, stats_anteriores: dict | None = None) -> dict:
    cenario = obter_cenario(cenario_id)
    mapa_locais = cenario.get("minigames_por_local", {})
    modo = mapa_locais.get(localizacao) or random.choice(MODOS_DISPONIVEIS)
    cfg = CATALOGO_MINIGAMES.get(modo, CATALOGO_MINIGAMES["poeira"])
    prev = stats_anteriores or {}

    return {
        "modo": cfg["modo"],
        "localizacao": localizacao,
        "titulo": cfg["titulo"],
        "instrucao": cfg["instrucao"],
        "pontos": int(prev.get("pontos", 0)),
        "melhor_combo": int(prev.get("melhor_combo", 0)),
    }


def atribuir_tasks_fase(sala: dict, ator_papel: str, status_map: dict[int, str]):
    tasks_map = {}
    cenario_id = sala.get("cenario", "escola")
    for j in sala["jogadores"]:
        if j["papel"] != ator_papel and status_map.get(j["id"], "ativo") == "ativo":
            prev_stats = sala["tasks_concluidas"].get(str(j["id"]), {})
            tasks_map[str(j["id"])] = criar_task_para_jogador(
                cenario_id=cenario_id,
                localizacao=j["localizacao"],
                stats_anteriores=prev_stats,
            )
    sala["tasks_ativas"] = tasks_map