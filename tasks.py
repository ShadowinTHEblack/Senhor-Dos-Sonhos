import random

TASKS_POR_PROFISSAO = {
    "bibliotecario": [
        {
            "id": "bib_1",
            "titulo": "Organizar Estante",
            "instrucao": "Coloque os volumes na ordem correta do catalogo: A-10, B-20, C-30.",
            "opcoes": ["A-10 -> B-20 -> C-30", "C-30 -> A-10 -> B-20", "B-20 -> C-30 -> A-10"],
            "correta": 0,
        },
        {
            "id": "bib_2",
            "titulo": "Carimbar Devolucao",
            "instrucao": "Selecione o carimbo valido para registrar o livro devolvido hoje.",
            "opcoes": ["DEVOLVIDO - OK", "ATRASADO - MULTA", "EXTRAVIADO"],
            "correta": 0,
        },
    ],
    "professor": [
        {
            "id": "prof_1",
            "titulo": "Fechar Chamada",
            "instrucao": "Confirme a soma de alunos presentes na sala (12 + 15).",
            "opcoes": ["25", "27", "29"],
            "correta": 1,
        },
        {
            "id": "prof_2",
            "titulo": "Corrigir Questao",
            "instrucao": "Marque a alternativa correta da prova de logica: P -> P e sempre...",
            "opcoes": ["Contradicao", "Tautologia", "Contingencia"],
            "correta": 1,
        },
    ],
    "tecnico_laboratorio": [
        {
            "id": "lab_1",
            "titulo": "Calibrar Vidraria",
            "instrucao": "Escolha a temperatura segura de armazenamento dos reagentes.",
            "opcoes": ["4 C (Refrigerado)", "45 C (Aquecido)", "90 C (Ebulicao)"],
            "correta": 0,
        },
        {
            "id": "lab_2",
            "titulo": "Etiquetar Frasco",
            "instrucao": "Identifique o simbolo adequado para solucao neutra de teste.",
            "opcoes": ["pH 7.0 - Neutro", "Inflamavel Grau 4", "Radioativo"],
            "correta": 0,
        },
    ],
    "zelador": [
        {
            "id": "zel_1",
            "titulo": "Conferir Chaves",
            "instrucao": "Selecione a chave correspondente ao portao do patio.",
            "opcoes": ["Chave Dourada #03", "Chave Enferrujada #99", "Cartao Magnetico"],
            "correta": 0,
        },
        {
            "id": "zel_2",
            "titulo": "Sinalizar Piso",
            "instrucao": "Escolha a placa correta apos finalizar a limpeza do corredor.",
            "opcoes": ["Cuidado: Piso Molhado", "Area Interditada Permanente", "Saida de Emergencia Bloqueada"],
            "correta": 0,
        },
    ],
    "enfermeiro": [
        {
            "id": "enf_1",
            "titulo": "Checar Kit",
            "instrucao": "Selecione o item essencial para curativo rapido na enfermaria.",
            "opcoes": ["Gaze Esteril e Antisseptico", "Chave de Fenda", "Giz Branco"],
            "correta": 0,
        },
        {
            "id": "enf_2",
            "titulo": "Aferir Temperatura",
            "instrucao": "Qual leitura indica temperatura corporal normal do paciente?",
            "opcoes": ["36.5 C", "39.8 C", "34.0 C"],
            "correta": 0,
        },
    ],
}


def sortear_task(profissao: str) -> dict:
    lista = TASKS_POR_PROFISSAO.get(profissao, TASKS_POR_PROFISSAO["zelador"])
    return random.choice(lista)