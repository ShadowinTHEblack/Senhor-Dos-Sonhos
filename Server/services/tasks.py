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
    "relogio_onirico": {
        "modo": "relogio_onirico",
        "titulo": "Decifrar o Relógio Onírico",
        "instrucao": "Toque nos ponteiros na ordem correta dos horários antes que o tempo acabe!",
    },
    "alibl_fragmentado": {
        "modo": "alibl_fragmentado",
        "titulo": "Reconstruir Álibi Fragmentado",
        "instrucao": "Arraste as 3 pistas cronológicas para a ordem correta da noite na escola!",
    },
    "filtro_pesadelos": {
        "modo": "filtro_pesadelos",
        "titulo": "Filtro de Pesadelos (Reflexo Rápido)",
        "instrucao": "Toque apenas nos símbolos de sonho lúcido e evite os ícones de pesadelo!",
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


def atribuir_tasks_fase(sala: dict, ator_papel: str, status_map: dict[int, str], fase_atual: str = None):
    tasks_map = {}
    cenario_id = sala.get("cenario", "escola")
    sd_meta = next((j for j in sala["jogadores"] if j["papel"] == "senhor_dos_sonhos"), None)
    sd_id = sd_meta["id"] if sd_meta else None
    sd_ativo = sd_id and status_map.get(sd_id, "ativo") == "ativo"

    for j in sala["jogadores"]:
        jid = j["id"]
        papel = j["papel"]
        status = status_map.get(jid, "ativo")
        if status != "ativo":
            continue

        # Determinar se este jogador deve receber task
        deve_receber = False

        if papel == "senhor_dos_sonhos":
            # SD recebe task em casos específicos:
            if fase_atual == "habilidades" and ator_papel == "senhor_dos_sonhos":
                # Após SD usar habilidade/pular, enquanto outros fazem tasks
                deve_receber = True
            elif fase_atual == "fechamento" and ator_papel == "detetive":
                # Durante fechamento, enquanto Detetive decide
                deve_receber = True
            # Nunca em "pergunta" ou "votacao"
        elif papel == ator_papel:
            # O ator da fase não recebe task (ele está decidindo) - exceto SD tratado acima
            deve_receber = False
        else:
            # Sonhadores e Detetive (quando não são o ator) sempre recebem
            deve_receber = True

        if deve_receber:
            prev_stats = sala["tasks_concluidas"].get(str(jid), {})
            tasks_map[str(jid)] = criar_task_para_jogador(
                cenario_id=cenario_id,
                localizacao=j["localizacao"],
                stats_anteriores=prev_stats,
            )
    sala["tasks_ativas"] = tasks_map