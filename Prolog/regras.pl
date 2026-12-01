:- module(regras, [
    iniciar_partida/2,
    usar_sono_permanente/2,
    usar_sabotagem/4,
    usar_mentira/2,
    responder_pergunta/3,
    revelar_respostas/1,
    processar_votacao/2,
    habilidade_detetive_investigar/3,
    habilidade_detetive_prender/3,
    avancar_rodada/1,
    verificar_vitoria/1,
    estado_publico/1,
    estado_jogador/2,
    atualizar_atributos_jogador/6
]).

:- use_module(library(lists)).

:- dynamic jogador/6.
:- dynamic rodada_atual/1.
:- dynamic horario_atual/1.
:- dynamic modo_votacao/1.
:- dynamic resposta_rodada/3.
:- dynamic mentira_ativada_rodada/1.
:- dynamic sono_usado/1.
:- dynamic sabotagem_ativa/3.
:- dynamic investigacoes_detetive/1.
:- dynamic historico_publico/2.
:- dynamic evento_rodada/4.

limpar_estado :-
    retractall(jogador(_, _, _, _, _, _)),
    retractall(rodada_atual(_)),
    retractall(horario_atual(_)),
    retractall(modo_votacao(_)),
    retractall(resposta_rodada(_, _, _)),
    retractall(mentira_ativada_rodada(_)),
    retractall(sono_usado(_)),
    retractall(sabotagem_ativa(_, _, _)),
    retractall(investigacoes_detetive(_)),
    retractall(historico_publico(_, _)),
    retractall(evento_rodada(_, _, _, _)).

iniciar_partida(ModoVotacao, ListaJogadores) :-
    limpar_estado,
    assertz(rodada_atual(1)),
    assertz(horario_atual('19:00')),
    assertz(modo_votacao(ModoVotacao)),
    assertz(mentira_ativada_rodada(false)),
    assertz(sono_usado(false)),
    assertz(investigacoes_detetive([])),
    assertz(historico_publico(1, '19:00 - A noite comecou. Todos os participantes entraram no sonho.')),
    cadastrar_jogadores(ListaJogadores),
    gerar_eventos_da_noite.

cadastrar_jogadores([]).
cadastrar_jogadores([J | Resto]) :-
    J = jogador_init(Id, Nome, Papel, Loc, Acao, Hora, Prof, Item),
    Attrs = attrs(Loc, Acao, Hora, Prof, Item),
    assertz(jogador(Id, Nome, Papel, ativo, Attrs, [])),
    cadastrar_jogadores(Resto).

gerar_eventos_da_noite :-
    assertz(evento_rodada(2, '21:24', biblioteca, 'Um livro antigo caiu aberto no chao com marcas de poeira dourada.')),
    assertz(evento_rodada(3, '23:48', laboratorio, 'Um frasco de vidro quebrou sozinho na bancada durante a madrugada.')),
    assertz(evento_rodada(4, '02:12', patio, 'Passos apressados ecoaram perto do portao principal.')),
    assertz(evento_rodada(5, '04:36', enfermaria, 'Uma lanterna foi encontrada acesa sobre a maca vazia.')).

atualizar_atributos_jogador(Id, Loc, Acao, Hora, Prof, Item) :-
    retract(jogador(Id, Nome, Papel, Status, _, Hist)),
    assertz(jogador(Id, Nome, Papel, Status, attrs(Loc, Acao, Hora, Prof, Item), Hist)).

% --- HABILIDADES DO SENHOR DOS SONHOS ---
usar_sono_permanente(IdSD, IdAlvo) :-
    jogador(IdSD, _, senhor_dos_sonhos, ativo, _, _),
    sono_usado(false),
    IdSD \== IdAlvo,
    retract(jogador(IdAlvo, NomeAlvo, PapelAlvo, ativo, AttrsAlvo, HistAlvo)),
    assertz(jogador(IdAlvo, NomeAlvo, PapelAlvo, morto_sono_eterno, AttrsAlvo, HistAlvo)),
    retractall(sono_usado(_)),
    assertz(sono_usado(true)),
    rodada_atual(R),
    format(atom(Msg), '~w nao acordou e entrou em Sono Permanente!', [NomeAlvo]),
    assertz(historico_publico(R, Msg)).

usar_sabotagem(IdSD, IdAlvo, Atributo, NovoValor) :-
    jogador(IdSD, _, senhor_dos_sonhos, ativo, _, _),
    jogador(IdAlvo, NomeAlvo, PapelAlvo, ativo, Attrs, Hist),
    Atributo \== profissao,
    substituir_atributo(Attrs, Atributo, NovoValor, ValorOriginal, NovosAttrs),
    NovoValor \== ValorOriginal,
    retract(jogador(IdAlvo, NomeAlvo, PapelAlvo, ativo, Attrs, Hist)),
    assertz(jogador(IdAlvo, NomeAlvo, PapelAlvo, ativo, NovosAttrs, Hist)),
    retractall(sabotagem_ativa(_, _, _)),
    assertz(sabotagem_ativa(IdAlvo, Atributo, ValorOriginal)).

substituir_atributo(attrs(L, A, H, P, I), localizacao, Novo, L, attrs(Novo, A, H, P, I)).
substituir_atributo(attrs(L, A, H, P, I), acao, Novo, A, attrs(L, Novo, H, P, I)).
substituir_atributo(attrs(L, A, H, P, I), horario, Novo, H, attrs(L, A, Novo, P, I)).
substituir_atributo(attrs(L, A, H, P, I), item, Novo, I, attrs(L, A, H, P, Novo)).

restaurar_sabotagem :-
    (   retract(sabotagem_ativa(IdAlvo, Atributo, ValorOriginal))
    ->  (   retract(jogador(IdAlvo, Nome, Papel, Status, Attrs, Hist))
        ->  substituir_atributo(Attrs, Atributo, ValorOriginal, _, AttrsRestaurados),
            assertz(jogador(IdAlvo, Nome, Papel, Status, AttrsRestaurados, Hist))
        ;   true
        )
    ;   true
    ).

% --- PERGUNTAS, MENTIRA E REVELACAO ---
usar_mentira(IdSD, ValorMentira) :-
    jogador(IdSD, _, senhor_dos_sonhos, ativo, _, _),
    rodada_atual(R),
    retractall(resposta_rodada(R, IdSD, _)),
    assertz(resposta_rodada(R, IdSD, ValorMentira)),
    retractall(mentira_ativada_rodada(_)),
    assertz(mentira_ativada_rodada(true)).

responder_pergunta(Rodada, IdJogador, Valor) :-
    rodada_atual(Rodada),
    jogador(IdJogador, _, _, ativo, _, _),
    retractall(resposta_rodada(Rodada, IdJogador, _)),
    assertz(resposta_rodada(Rodada, IdJogador, Valor)).

revelar_respostas(ListaRespostas) :-
    rodada_atual(R),
    findall(
        json([jogador_id=Id, nome=Nome, valor=Val]),
        (
            jogador(Id, Nome, _, ativo, _, _),
            (resposta_rodada(R, Id, Val) -> true ; Val = '-')
        ),
        ListaRespostas
    ).

% --- VOTACAO E ELEICAO ---
processar_votacao(Votos, Resposta) :-
    forall(member(v(Eleitor, Alvo), Votos), (
        jogador(Eleitor, _, _, ativo, _, _),
        (Alvo == abstencao ; jogador(Alvo, _, _, ativo, _, _))
    )),
    length(Votos, TotalEleitores),
    TotalEleitores > 0,
    contar_votos_validos(Votos, Contagem),
    (   Contagem == []
    ->  Msg = 'Votacao encerrada: todos se abstiveram e ninguem foi colocado para dormir.',
        rodada_atual(R), assertz(historico_publico(R, Msg)),
        Resposta = ok(Msg)
    ;   sort(2, @>=, Contagem, Ordenado),
        Ordenado = [MaisVotado-VotosMax | Resto],
        (   Resto = [_-SegundoMax | _]
        ->  true
        ;   SegundoMax = 0
        ),
        % Exige maioria absoluta (> metade dos votos totais, vencendo abstencoes e empates)
        (   VotosMax * 2 > TotalEleitores,
            VotosMax > SegundoMax
        ->  aplicar_sono_por_voto(MaisVotado, Msg),
            rodada_atual(R), assertz(historico_publico(R, Msg)),
            Resposta = ok(Msg)
        ;   Msg = 'Votacao encerrada sem maioria absoluta (empate ou excesso de abstencoes). Ninguem foi colocado para dormir.',
            rodada_atual(R), assertz(historico_publico(R, Msg)),
            Resposta = ok(Msg)
        )
    ).

contar_votos_validos(Votos, Contagem) :-
    findall(Alvo, (member(v(_, Alvo), Votos), Alvo \== abstencao), ListaAlvos),
    sort(ListaAlvos, Unicos),
    findall(Alvo-Qtd, (
        member(Alvo, Unicos),
        include(==(Alvo), ListaAlvos, Sub),
        length(Sub, Qtd)
    ), Contagem).

% Quem recebe a maioria absoluta na votacao eh colocado em Sono Permanente
aplicar_sono_por_voto(Alvo, Msg) :-
    retract(jogador(Alvo, Nome, Papel, ativo, Attrs, Hist)),
    assertz(jogador(Alvo, Nome, Papel, morto_sono_eterno, Attrs, Hist)),
    format(atom(Msg), '~w recebeu a maioria dos votos e foi colocado(a) para dormir!', [Nome]).

% --- HABILIDADES DO DETETIVE ---
habilidade_detetive_investigar(IdDet, IdAlvo, DadosAlvo) :-
    jogador(IdDet, _, detetive, StatusDet, AttrsDet, HistDet),
    StatusDet \== morto_sono_eterno,
    IdDet \== IdAlvo,
    investigacoes_detetive(ListaInv),
    length(ListaInv, Qtd),
    Qtd < 2,
    \+ member(IdAlvo, ListaInv),
    jogador(IdAlvo, NomeAlvo, _, _, AttrsAlvo, _),
    AttrsAlvo = attrs(Loc, Acao, Hora, Prof, Item),
    retractall(investigacoes_detetive(_)),
    assertz(investigacoes_detetive([IdAlvo | ListaInv])),
    rodada_atual(R),
    format(atom(Nota), 'R~w - Investigou ~w: ~w, ~w, ~w, ~w, ~w', [R, NomeAlvo, Loc, Acao, Hora, Prof, Item]),
    retract(jogador(IdDet, NomeDet, detetive, StatusDet, AttrsDet, HistDet)),
    assertz(jogador(IdDet, NomeDet, detetive, StatusDet, AttrsDet, [Nota | HistDet])),
    DadosAlvo = json([
        id=IdAlvo,
        nome=NomeAlvo,
        localizacao=Loc,
        acao=Acao,
        horario=Hora,
        profissao=Prof,
        item=Item
    ]).

habilidade_detetive_prender(IdDet, Opcao, IdAlvo) :-
    jogador(IdDet, _, detetive, StatusDet, _, _),
    StatusDet \== morto_sono_eterno,
    (   Opcao == prender
    ->  IdDet \== IdAlvo,
        retract(jogador(IdAlvo, Nome, Papel, ativo, Attrs, Hist)),
        assertz(jogador(IdAlvo, Nome, Papel, preso, Attrs, Hist)),
        rodada_atual(R),
        format(atom(Msg), 'O Detetive prendeu ~w.', [Nome]),
        assertz(historico_publico(R, Msg))
    ;   Opcao == libertar
    ->  retract(jogador(IdAlvo, Nome, Papel, preso, Attrs, Hist)),
        assertz(jogador(IdAlvo, Nome, Papel, ativo, Attrs, Hist)),
        rodada_atual(R),
        format(atom(Msg), 'O Detetive libertou ~w.', [Nome]),
        assertz(historico_publico(R, Msg))
    ;   Opcao == manter_ou_nao_alterar
    ).

% --- TRANSICAO E CONDICOES DE VITORIA ---
avancar_rodada(NovoHorario) :-
    restaurar_sabotagem,
    retractall(mentira_ativada_rodada(_)),
    assertz(mentira_ativada_rodada(false)),
    rodada_atual(R),
    (   R < 5
    ->  R1 is R + 1,
        retractall(rodada_atual(_)), assertz(rodada_atual(R1)),
        retractall(horario_atual(_)), assertz(horario_atual(NovoHorario)),
        (   evento_rodada(R1, HEv, LocEv, DescEv)
        ->  format(atom(MsgEv), 'Evento da Rodada ~w (~w - ~w): ~w', [R1, HEv, LocEv, DescEv]),
            assertz(historico_publico(R1, MsgEv))
        ;   true
        )
    ;   retractall(rodada_atual(_)), assertz(rodada_atual(6)),
        retractall(horario_atual(_)), assertz(horario_atual('07:00'))
    ).

verificar_vitoria(Vencedor) :-
    jogador(_, _, senhor_dos_sonhos, StatusSD, _, _),
    findall(Id, (jogador(Id, _, Papel, ativo, _, _), Papel \== senhor_dos_sonhos), BonsAtivos),
    rodada_atual(R),
    (   StatusSD == morto_sono_eterno
    ->  Vencedor = sonhadores
    ;   BonsAtivos == []
    ->  (StatusSD == preso -> Vencedor = sonhadores ; Vencedor = senhor_dos_sonhos)
    ;   R > 5
    ->  (StatusSD \== ativo -> Vencedor = sonhadores ; Vencedor = senhor_dos_sonhos)
    ;   Vencedor = em_andamento
    ).

% --- CONSULTAS DE ESTADO ---
estado_publico(JsonEstado) :-
    rodada_atual(R),
    horario_atual(H),
    modo_votacao(MV),
    verificar_vitoria(Venc),
    findall(
        json([id=Id, nome=Nome, status=Status]),
        jogador(Id, Nome, _, Status, _, _),
        JogadoresPub
    ),
    findall(
        json([rodada=REv, mensagem=MsgEv]),
        historico_publico(REv, MsgEv),
        HistPub
    ),
    JsonEstado = json([
        rodada=R,
        horario=H,
        modo_votacao=MV,
        vencedor=Venc,
        jogadores=JogadoresPub,
        historico_publico=HistPub
    ]).

estado_jogador(Id, JsonJogador) :-
    jogador(Id, Nome, Papel, Status, attrs(Loc, Acao, Hora, Prof, Item), Hist),
    JsonJogador = json([
        id=Id,
        nome=Nome,
        papel=Papel,
        status=Status,
        atributos=json([
            localizacao=Loc,
            acao=Acao,
            horario=Hora,
            profissao=Prof,
            item=Item
        ]),
        historico_privado=Hist
    ]).