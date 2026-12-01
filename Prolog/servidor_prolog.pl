:- use_module(library(http/thread_httpd)).
:- use_module(library(http/http_dispatch)).
:- use_module(library(http/http_json)).
:- use_module('regras').

:- http_handler(root(api/health), handle_health, []).
:- http_handler(root(api/estado_publico), handle_estado_publico, []).
:- http_handler(root(api/estado_jogador), handle_estado_jogador, []).
:- http_handler(root(api/acao), handle_acao, []).

handle_health(_Request) :-
    reply_json_dict(_{ok: true, service: 'senhor-dos-sonhos-prolog'}).

iniciar_servidor_prolog(Porta) :-
    http_server(http_dispatch, [port(Porta)]).

handle_estado_publico(_Request) :-
    estado_publico(Estado),
    reply_json_dict(Estado).

handle_estado_jogador(Request) :-
    http_read_json_dict(Request, Req),
    Id = Req.id,
    estado_jogador(Id, Estado),
    reply_json_dict(Estado).

handle_acao(Request) :-
    http_read_json_dict(Request, Req),
    atom_string(Tipo, Req.tipo),
    (   executar_acao(Tipo, Req, Resposta)
    ->  reply_json_dict(_{ok: true, dados: Resposta})
    ;   reply_json_dict(_{ok: false, erro: 'Acao invalida ou nao permitida neste estado.'})
    ).

executar_acao(iniciar_partida, Req, _{status: iniciado}) :-
    atom_string(ModoVoto, Req.modo_votacao),
    maplist(dict_para_jogador, Req.jogadores, ListaJogadores),
    iniciar_partida(ModoVoto, ListaJogadores).

executar_acao(sono_permanente, Req, _{status: executado}) :-
    usar_sono_permanente(Req.sd_id, Req.alvo_id).

executar_acao(sabotagem, Req, _{status: executado}) :-
    atom_string(Atributo, Req.atributo),
    atom_string(NovoValor, Req.novo_valor),
    usar_sabotagem(Req.sd_id, Req.alvo_id, Atributo, NovoValor).

executar_acao(mentira, Req, _{status: executado}) :-
    atom_string(Valor, Req.valor),
    usar_mentira(Req.sd_id, Valor).

executar_acao(responder, Req, _{status: registrado}) :-
    atom_string(Valor, Req.valor),
    responder_pergunta(Req.rodada, Req.jogador_id, Valor).

executar_acao(revelar_respostas, _, _{respostas: ListaDicts}) :-
    revelar_respostas(ListaDicts).

executar_acao(votar, Req, _{resultado: Msg}) :-
    maplist(dict_para_voto, Req.votos, Votos),
    processar_votacao(Votos, Res),
    (Res = ok(Msg) -> true ; term_to_atom(Res, Msg)).

executar_acao(investigar, Req, Dados) :-
    habilidade_detetive_investigar(Req.detetive_id, Req.alvo_id, Dados).

executar_acao(prender, Req, _{status: atualizado}) :-
    atom_string(Opcao, Req.opcao),
    AlvoId = Req.get(alvo_id, 0),
    habilidade_detetive_prender(Req.detetive_id, Opcao, AlvoId).

executar_acao(avancar_rodada, Req, _{vencedor: Venc}) :-
    atom_string(NovoHorario, Req.novo_horario),
    avancar_rodada(NovoHorario),
    verificar_vitoria(Venc).

executar_acao(atualizar_atributos, Req, _{status: atualizado}) :-
    Id = Req.jogador_id,
    atom_string(Local, Req.localizacao),
    atom_string(Acao, Req.acao),
    atom_string(Horario, Req.horario),
    atom_string(Profissao, Req.profissao),
    atom_string(Item, Req.item),
    atualizar_atributos_jogador(Id, Local, Acao, Horario, Profissao, Item).

dict_para_jogador(D, jogador_init(D.id, D.nome, Papel, Local, Acao, Horario, Prof, Item)) :-
    atom_string(Papel, D.papel),
    atom_string(Local, D.localizacao),
    atom_string(Acao, D.acao),
    atom_string(Horario, D.horario),
    atom_string(Prof, D.profissao),
    atom_string(Item, D.item).

dict_para_voto(D, v(D.eleitor, Alvo)) :-
    (   (D.alvo == "abstencao" ; D.alvo == abstencao)
    ->  Alvo = abstencao
    ;   Alvo = D.alvo
    ).