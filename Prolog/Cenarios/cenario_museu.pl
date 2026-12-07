:- module(cenario_museu, [
    tema_cenario/1,
    locais/1,
    profissoes/1,
    acoes/1,
    itens/1,
    evento_rodada/4,
    coerente/3
]).

tema_cenario(museu).

locais([
    galeria_egipcia,
    sala_de_restauracao,
    cofre_subterraneo,
    salao_das_estatuas,
    arquivo_historico,
    guarita_de_seguranca
]).

profissoes([
    curador,
    restaurador,
    arqueologo,
    historiador,
    vigia_noturno,
    arquivista
]).

acoes([
    catalogando_pecas,
    restaurando_pintura,
    conferindo_cameras,
    selando_vitrine,
    traduzindo_papiro,
    patrulhando_ala
]).

itens([
    lupa_de_joalheiro,
    chave_mestra,
    lanterna_tatica,
    luvas_de_conservacao,
    registro_de_acervo,
    selo_de_cera
]).

% evento_rodada(Rodada, Horario, Local, Descricao)
% O Senhor dos Sonhos normalmente esta nesse local.
evento_rodada(1, '21:15', galeria_egipcia,
    'Os hieroglifos do sarcófago central brilharam por um instante e um rastro de poeira dourada atravessou a galeria.').

evento_rodada(2, '01:40', sala_de_restauracao,
    'As pinceladas de uma tela renascentista se moveram sozinhas restaurando detalhes perdidos há séculos.').

evento_rodada(3, '05:20', cofre_subterraneo,
    'A porta do cofre girou sobre os gonzos sem chave e moedas antigas rolaram formando um padrão circular no chão.').

evento_rodada(4, '06:15', salao_das_estatuas,
    'As estátuas gregas mudaram levemente de pose virando-se para o centro do salão pouco antes do amanhecer.').

% coerente(Profissao, Local, Item) - base de coerencia do cenario
coerente(curador, galeria_egipcia, lupa_de_joalheiro).
coerente(restaurador, sala_de_restauracao, luvas_de_conservacao).
coerente(arqueologo, cofre_subterraneo, chave_mestra).
coerente(historiador, arquivo_historico, registro_de_acervo).
coerente(vigia_noturno, guarita_de_seguranca, lanterna_tatica).
coerente(arquivista, salao_das_estatuas, selo_de_cera).