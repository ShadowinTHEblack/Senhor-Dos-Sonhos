:- module(cenario_observatorio, [
    tema_cenario/1,
    locais/1,
    profissoes/1,
    acoes/1,
    itens/1,
    evento_rodada/4,
    coerente/3
]).

tema_cenario(observatorio).

locais([
    cupula_principal,
    sala_dos_telescopios,
    arquivo_estelar,
    torre_de_radio,
    mirante_norte,
    gerador_subterraneo
]).

profissoes([
    astronomo,
    astrofisico,
    engenheiro_de_radio,
    cartografo,
    meteorologista,
    tecnico_de_optica
]).

acoes([
    calibrando_lentes,
    analisando_espectros,
    gravando_coordenadas,
    ajustando_antena,
    revisando_diario,
    verificando_gerador
]).

itens([
    lente_de_quartzo,
    mapa_celeste,
    radio_comunicador,
    cronometro_sideral,
    chave_da_cupula,
    diario_de_bordo
]).

% evento_rodada(Rodada, Horario, Local, Descricao)
% O Senhor dos Sonhos normalmente esta nesse local.
evento_rodada(1, '21:15', cupula_principal,
    'Durante o eclipse lunar, a luneta principal girou sozinha e um rastro de poeira dourada surgiu sobre os mapas estelares abertos.').

evento_rodada(2, '01:40', sala_dos_telescopios,
    'Os telescópios secundários realinharam em sincronia perfeita apontando para uma coordenada inexistente nos registros.').

evento_rodada(3, '05:20', torre_de_radio,
    'O rádio transmitiu uma sequência de números primos na frequência de reserva antes de cair em estática absoluta.').

evento_rodada(4, '06:15', mirante_norte,
    'A aurora boreal formou padrões geométricos no céu enquanto o vento parou completamente no mirante.').

% coerente(Profissao, Local, Item) - base de coerencia do cenario
coerente(astronomo, cupula_principal, lente_de_quartzo).
coerente(astrofisico, sala_dos_telescopios, mapa_celeste).
coerente(engenheiro_de_radio, torre_de_radio, radio_comunicador).
coerente(cartografo, arquivo_estelar, cronometro_sideral).
coerente(meteorologista, mirante_norte, diario_de_bordo).
coerente(tecnico_de_optica, gerador_subterraneo, chave_da_cupula).