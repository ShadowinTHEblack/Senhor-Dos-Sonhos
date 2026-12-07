#!/usr/bin/env python3


import re
from pathlib import Path

path = Path("Server/app.py")
conteudo = path.read_text(encoding="utf-8")

# ============================================================
# 1. Adicionar funcao sincronizar_status_prolog apos obter_preso_atual
# ============================================================
nova_funcao = '''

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

'''

anchor = '''def garantir_registro_rodada(sala: dict, rodada: int) -> dict:'''
if anchor not in conteudo:
    raise SystemExit("Anchor 'garantir_registro_rodada' nao encontrado para inserir funcao")
conteudo = conteudo.replace(anchor, nova_funcao + anchor, 1)

# ============================================================
# 2. Modificar prolog_acao para aceitar sala e sincronizar
# ============================================================
antigo_prolog_acao = '''def prolog_acao(payload: dict) -> dict:
    return PROLOG_POOL.post(_sala_prolog_atual(), "/api/acao", payload)'''

novo_prolog_acao = '''def prolog_acao(payload: dict, sala: dict | None = None) -> dict:
    res = PROLOG_POOL.post(_sala_prolog_atual(), "/api/acao", payload)
    if sala is not None and res.get("ok") and payload.get("tipo") != "iniciar_partida":
        sincronizar_status_prolog(sala)
    return res'''

if antigo_prolog_acao not in conteudo:
    raise SystemExit("prolog_acao original nao encontrado")
conteudo = conteudo.replace(antigo_prolog_acao, novo_prolog_acao, 1)

# ============================================================
# 3. Atualizar todas as chamadas prolog_acao({...}) para passar sala
#    (apenas aquelas dentro de rotas que tem a variavel sala)
# ============================================================

# Padrão: prolog_acao({ ... }) -> prolog_acao({ ... }, sala)
# Mas precisamos pular aquelas que já têm segundo argumento ou estão fora de rota.
# Fazemos substituições direcionadas por contexto.

# 3a. iniciar_sala: res = prolog_acao({ ... })  -> , sala
# Contexto unico: "modo_votacao": sala["modo_votacao"],
antigo = '''        res = prolog_acao({
            "tipo": "iniciar_partida",
            "modo_votacao": sala["modo_votacao"],
            "jogadores": sala["jogadores"],
        })'''
novo = '''        res = prolog_acao({
            "tipo": "iniciar_partida",
            "modo_votacao": sala["modo_votacao"],
            "jogadores": sala["jogadores"],
        }, sala)'''
if antigo in conteudo:
    conteudo = conteudo.replace(antigo, novo, 1)
else:
    print("AVISO: chamada iniciar_partida nao encontrada (pode estar ok - eh excecao)")

# 3b. sabotagem: res_sab = prolog_acao({ "tipo": "sabotagem", ... })
antigo = '''            res_sab = prolog_acao({
                "tipo": "sabotagem",
                "sd_id": sd_id,
                "alvo_id": alvo_id,
                "atributo": atributo,
                "novo_valor": novo_valor,
            })'''
novo = '''            res_sab = prolog_acao({
                "tipo": "sabotagem",
                "sd_id": sd_id,
                "alvo_id": alvo_id,
                "atributo": atributo,
                "novo_valor": novo_valor,
            }, sala)'''
if antigo in conteudo:
    conteudo = conteudo.replace(antigo, novo, 1)

# 3c. mentira (responder_pergunta): res = prolog_acao({ "tipo": "mentira", ... })
antigo = '''            res = prolog_acao({
                "tipo": "mentira",
                "sd_id": jid,
                "valor": valor,
            })'''
novo = '''            res = prolog_acao({
                "tipo": "mentira",
                "sd_id": jid,
                "valor": valor,
            }, sala)'''
if antigo in conteudo:
    conteudo = conteudo.replace(antigo, novo, 1)

# 3d. responder (fallback mentira e resposta normal): dois blocos iguais
# Fallback dentro do if eh_mentira:
antigo = '''                prolog_acao({
                    "tipo": "responder",
                    "rodada": rodada_prolog,
                    "jogador_id": jid,
                    "valor": valor_real,
                })'''
novo = '''                prolog_acao({
                    "tipo": "responder",
                    "rodada": rodada_prolog,
                    "jogador_id": jid,
                    "valor": valor_real,
                }, sala)'''
conteudo = conteudo.replace(antigo, novo)

# Fallback dentro do else (resposta normal):
antigo = '''                bruto_prolog = est_jog.get("atributos") if isinstance(est_jog.get("atributos"), dict) else est_jog
                val_orig = str(bruto_prolog.get(cat, valor_real))
                prolog_acao({
                    "tipo": "responder",
                    "rodada": rodada_prolog,
                    "jogador_id": jid,
                    "valor": val_orig,
                })'''
novo = '''                bruto_prolog = est_jog.get("atributos") if isinstance(est_jog.get("atributos"), dict) else est_jog
                val_orig = str(bruto_prolog.get(cat, valor_real))
                prolog_acao({
                    "tipo": "responder",
                    "rodada": rodada_prolog,
                    "jogador_id": jid,
                    "valor": val_orig,
                }, sala)'''
conteudo = conteudo.replace(antigo, novo)

# 3e. revelar_respostas: rev = prolog_acao({"tipo": "revelar_respostas"})
antigo = '''            rev = prolog_acao({"tipo": "revelar_respostas"})'''
novo = '''            rev = prolog_acao({"tipo": "revelar_respostas"}, sala)'''
if antigo in conteudo:
    conteudo = conteudo.replace(antigo, novo, 1)

# 3f. votar: prolog_acao({"tipo": "votar", "votos": lista_votos})
antigo = '''            # Envia ao Prolog para aplicar a regra de maioria absoluta e atualizar status
            prolog_acao({"tipo": "votar", "votos": lista_votos})'''
novo = '''            # Envia ao Prolog para aplicar a regra de maioria absoluta e atualizar status
            prolog_acao({"tipo": "votar", "votos": lista_votos}, sala)'''
if antigo in conteudo:
    conteudo = conteudo.replace(antigo, novo, 1)

# 3g. investigar: res = prolog_acao({ "tipo": "investigar", ... })
antigo = '''        res = prolog_acao({
            "tipo": "investigar",
            "detetive_id": detetive_id,
            "alvo_id": alvo_id,
        })'''
novo = '''        res = prolog_acao({
            "tipo": "investigar",
            "detetive_id": detetive_id,
            "alvo_id": alvo_id,
        }, sala)'''
if antigo in conteudo:
    conteudo = conteudo.replace(antigo, novo, 1)

# 3h. prisao_e_avancar - libertar preso anterior:
antigo = '''        if opcao == "prender" and preso_antes and preso_antes["id"] != alvo_id:
            prolog_acao({
                "tipo": "prender",
                "detetive_id": detetive_id,
                "opcao": "libertar",
                "alvo_id": preso_antes["id"],
            })'''
novo = '''        if opcao == "prender" and preso_antes is not None and preso_antes["id"] != alvo_id:
            prolog_acao({
                "tipo": "prender",
                "detetive_id": detetive_id,
                "opcao": "libertar",
                "alvo_id": preso_antes["id"],
            }, sala)'''
if antigo in conteudo:
    conteudo = conteudo.replace(antigo, novo, 1)

# 3h2. prisao_e_avancar - res_prisao:
antigo = '''        res_prisao = prolog_acao({
            "tipo": "prender",
            "detetive_id": detetive_id,
            "opcao": opcao,
            "alvo_id": alvo_id,
        })'''
novo = '''        res_prisao = prolog_acao({
            "tipo": "prender",
            "detetive_id": detetive_id,
            "opcao": opcao,
            "alvo_id": alvo_id,
        }, sala)'''
if antigo in conteudo:
    conteudo = conteudo.replace(antigo, novo, 1)

# 3i. avancar_rodada:
antigo = '''            prolog_acao({
                "tipo": "avancar_rodada",
                "novo_horario": novo_horario,
            })'''
novo = '''            prolog_acao({
                "tipo": "avancar_rodada",
                "novo_horario": novo_horario,
            }, sala)'''
if antigo in conteudo:
    conteudo = conteudo.replace(antigo, novo, 1)

# 3j. sono_permanente (dentro de processamento sono_pend):
antigo = '''                res_sono = prolog_acao({
                    "tipo": "sono_permanente",
                    "sd_id": sono_pend["sd_id"],
                    "alvo_id": sono_pend["alvo_id"],
                })'''
novo = '''                res_sono = prolog_acao({
                    "tipo": "sono_permanente",
                    "sd_id": sono_pend["sd_id"],
                    "alvo_id": sono_pend["alvo_id"],
                }, sala)'''
if antigo in conteudo:
    conteudo = conteudo.replace(antigo, novo, 1)

# 3k. atualizar_atributos (loop final):
antigo = '''            for jogador_meta in sala["jogadores"]:
                prolog_acao({
                    "tipo": "atualizar_atributos",
                    "jogador_id": jogador_meta["id"],
                    "localizacao": jogador_meta["localizacao"],
                    "acao": jogador_meta["acao"],'''
novo = '''            for jogador_meta in sala["jogadores"]:
                prolog_acao({
                    "tipo": "atualizar_atributos",
                    "jogador_id": jogador_meta["id"],
                    "localizacao": jogador_meta["localizacao"],
                    "acao": jogador_meta["acao"],
                }, sala)'''
if antigo in conteudo:
    conteudo = conteudo.replace(antigo, novo, 1)

# ============================================================
# 4. Prevenir NoneType na prisao do Detetive - checagem explicit
#    ja feita acima em 3h (preso_antes is not None).
#    Verificar outras acessos a preso_antes["id"]:
# ============================================================
# Linha: if preso_antes and preso_antes["id"] == alvo_id:  -> ja esta protegido pelo 'and'
# Linha: if opcao == "prender" and preso_antes and preso_antes["id"] != alvo_id:  -> ja alterado acima

path.write_text(conteudo, encoding="utf-8")
print("Edicoes aplicadas em Server/app.py")
