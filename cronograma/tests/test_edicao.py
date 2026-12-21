from cronograma.edicao import (
    adicionar_no_fim,
    adicionar_subtarefa,
    apagar_linha,
    avancar_nivel,
    inserir_abaixo,
    recuar_nivel,
)
from cronograma.linhas import Linha, ler_numero


def montar(*edts):
    return [Linha(i + 1, e) for i, e in enumerate(edts)]


def edts(linhas):
    return [l.edt for l in linhas]


def test_acrescenta_no_fim():
    r = adicionar_no_fim(montar("1", "1.1", "2"))
    assert (r[-1].id_exibicao, r[-1].edt) == (4, "3")
    assert (adicionar_no_fim([])[0].id_exibicao, adicionar_no_fim([])[0].edt) == (1, "1")


def test_insere_abaixo_depois_das_subtarefas_e_renumera():
    r = inserir_abaixo(montar("1", "1.1", "1.2", "1.2.1", "1.3", "2"), 2)
    assert edts(r) == ["1", "1.1", "1.2", "1.2.1", "1.3", "1.4", "2"]
    assert r[4].id_exibicao == 7


def test_subtarefa_como_ultimo_filho():
    assert edts(adicionar_subtarefa(montar("1", "1.1", "1.2", "2"), 0)) == ["1", "1.1", "1.2", "1.3", "2"]
    assert edts(adicionar_subtarefa(montar("1", "2"), 1)) == ["1", "2", "2.1"]


def test_apaga_com_subtarefas_renumera_e_limpa_predecessoras():
    base = montar("1", "1.1", "1.2", "1.2.1", "1.3", "2")
    base[4].predecessoras = "3;4II+1;2"
    r = apagar_linha(base, 2)
    assert edts(r) == ["1", "1.1", "1.2", "2"]
    assert r[2].predecessoras == "2"


def test_avanca_e_recua_de_nivel():
    assert edts(avancar_nivel(montar("1", "2", "2.1", "3"), 1)) == ["1", "1.1", "1.1.1", "2"]
    b = recuar_nivel(montar("1", "1.1", "1.2", "1.3", "2"), 2)
    assert edts(b) == ["1", "1.1", "1.2", "2", "3"]
    assert b[3].id_exibicao == 3
    assert len(avancar_nivel(montar("1"), 0)) == 1


def test_ler_numero():
    assert ler_numero("1.234,56") == 1234.56
    assert ler_numero("1234.5") == 1234.5
    assert ler_numero("") is None
    assert ler_numero("abc") == "invalido"
