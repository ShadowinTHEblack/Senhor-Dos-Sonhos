from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
PROLOG_DIR = ROOT_DIR / "Prolog"
WEB_DIR = ROOT_DIR / "Web"

TTL_OCUPACAO = 25
MAX_INVESTIGACOES_PARTIDA = 2
TOTAL_RODADAS_JOGAVEIS = 5

CATEGORIAS = ["localizacao", "acao", "horario", "profissao", "item"]

# 5 rodadas distribuídas uniformemente entre 19:00 e 07:00 (12 horas = 720 min -> 144 min por rodada)
JANELAS_RODADAS = {
    1: {
        "inicio": "19:00",
        "fim": "21:24",
        "horarios": ["19:15", "19:40", "20:05", "20:30", "20:55", "21:15"],
    },
    2: {
        "inicio": "21:24",
        "fim": "23:48",
        "horarios": ["21:35", "22:00", "22:25", "22:50", "23:15", "23:40"],
    },
    3: {
        "inicio": "23:48",
        "fim": "02:12",
        "horarios": ["00:00", "00:25", "00:50", "01:15", "01:40", "02:05"],
    },
    4: {
        "inicio": "02:12",
        "fim": "04:36",
        "horarios": ["02:20", "02:45", "03:10", "03:35", "04:00", "04:25"],
    },
    5: {
        "inicio": "04:36",
        "fim": "07:00",
        "horarios": ["04:45", "05:10", "05:35", "06:00", "06:25", "06:50"],
    },
}