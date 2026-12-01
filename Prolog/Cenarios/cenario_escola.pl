:- module(cenario_escola, [
    tema_cenario/1,
    locais/1,
    profissoes/1,
    acoes/1,
    itens/1,
    evento_rodada/4,
    coerente/3
]).

tema_cenario(escola).

locais([
    biblioteca,
    sala_de_aula,
    laboratorio,
    patio,
    enfermaria
]).

profissoes([
    bibliotecario,
    professor,
    tecnico_laboratorio,
    zelador,
    enfermeiro
]).

acoes([
    organizando_livros,
    corrigindo_provas,
    testando_reagentes,
    limpando_piso,
    cuidando_de_paciente
]).

itens([
    pega_sonhos,
    chave_mestra,
    caderno_de_chamada,
    frasco_de_vidro,
    kit_de_primeiros_socorros
]).

% evento_rodada(Rodada, Horario, Local, Descricao)
% O Senhor dos Sonhos normalmente esta nesse local.
evento_rodada(1, '21:15', biblioteca,
    'Um livro antigo caiu da estante mais alta e paginas iluminadas ficaram espalhadas perto de um rastro de poeira dourada.').

evento_rodada(2, '01:40', laboratorio,
    'As luzes do laboratorio piscaram sozinhas enquanto um frasco de vidro vibrava sobre a bancada central.').

evento_rodada(3, '05:20', patio,
    'O patio ficou coberto por uma nevoa fria e o sino tocou sem ninguem por perto proximo ao banco central.').

evento_rodada(4, '06:15', enfermaria,
    'As luzes da enfermaria se acenderam sozinhas pouco antes do amanhecer.').

% coerente(Profissao, Local, Item) - base de coerencia do cenario
coerente(bibliotecario, biblioteca, chave_mestra).
coerente(professor, sala_de_aula, caderno_de_chamada).
coerente(tecnico_laboratorio, laboratorio, frasco_de_vidro).
coerente(zelador, patio, chave_mestra).
coerente(enfermeiro, enfermaria, kit_de_primeiros_socorros).