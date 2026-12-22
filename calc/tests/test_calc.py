from datetime import date

import pytest

from calc import (
    AtividadeEntrada as A,
)
from calc import (
    Calendario,
    DependenciaEntrada,
    EixoUteis,
    ItemDistribuicao,
    MedicaoEntrada,
    calcular_cronograma,
    calcular_evm,
    distribuir_por_mes,
    escrever_predecessoras,
    ler_predecessoras,
    proximo_edt,
    situacao,
    ultimo_valido,
)

SEG = date(2027, 1, 4)  # segunda-feira


def D(s: str) -> date:
    return date.fromisoformat(s)


def dep(p, tipo="TI", lag=0):
    return DependenciaEntrada(p, tipo, lag)


class TestCalendario:
    cal = Calendario(feriados=[D("2027-01-06")])

    def test_conta_dias_uteis_como_networkdays(self):
        assert self.cal.contar_uteis(D("2027-01-04"), D("2027-01-10")) == 4
        assert self.cal.contar_uteis(D("2027-01-10"), D("2027-01-04")) == 0

    def test_salta_fins_de_semana_e_feriados(self):
        assert self.cal.somar_uteis(D("2027-01-05"), 1) == D("2027-01-07")
        assert self.cal.somar_uteis(D("2027-01-08"), 1) == D("2027-01-11")
        assert self.cal.somar_uteis(D("2027-01-11"), -1) == D("2027-01-08")

    def test_converte_datas_em_indices(self):
        eixo = EixoUteis(self.cal, D("2027-01-02"))  # sábado → âncora segunda
        assert eixo.ancora == SEG
        assert eixo.indice(D("2027-01-07")) == 2
        assert eixo.data(2) == D("2027-01-07")
        assert eixo.indice(D("2027-01-09")) == 4  # sábado → segunda seguinte

    def test_precisa_de_um_dia_util(self):
        with pytest.raises(ValueError):
            Calendario(dias_uteis=[])


def por_id(r):
    return {a.id: a for a in r.atividades}


class TestCronograma:
    base = [
        A(1, "1", "Fase 1"),
        A(2, "1.1", "Levantamento", duracao_dias=5, custo=1000, pct_concluido=100),
        A(3, "1.2", "Desenho", duracao_dias=3, custo=600, predecessoras=[dep(2)]),
        A(4, "1.3", "Paralela", duracao_dias=2, custo=400),
        A(5, "2", "Aprovação", marco=True, predecessoras=[dep(3)]),
    ]

    def test_duracao_com_decimais(self):
        r = calcular_cronograma([
            A(1, "1", "Meio dia", duracao_dias=0.5),
            A(2, "2", "Dois dias e meio", duracao_dias=2.5, predecessoras=[dep(1)]),
            A(3, "3", "Depois", duracao_dias=1, predecessoras=[dep(2)]),
        ], SEG)
        assert r.erros == []
        a = por_id(r)
        assert (a[1].inicio, a[1].termino, a[1].duracao) == (D("2027-01-04"), D("2027-01-04"), 0.5)
        # 2,5 dias ocupam 3 dias úteis do calendário; a sucessora começa no dia útil seguinte.
        assert (a[2].inicio, a[2].termino, a[2].duracao) == (D("2027-01-05"), D("2027-01-07"), 2.5)
        assert a[3].inicio == D("2027-01-08")

    def test_datas_resumo_marco_custo_e_caminho_critico(self):
        r = calcular_cronograma(self.base, SEG)
        assert r.erros == []
        a = por_id(r)
        assert (a[2].inicio, a[2].termino, a[2].duracao, a[2].critica) == (D("2027-01-04"), D("2027-01-08"), 5, True)
        assert (a[3].inicio, a[3].termino, a[3].folga) == (D("2027-01-11"), D("2027-01-13"), 0)
        assert (a[4].inicio, a[4].termino, a[4].folga, a[4].critica) == (D("2027-01-04"), D("2027-01-05"), 6, False)
        assert (a[5].tipo, a[5].inicio, a[5].termino, a[5].duracao) == ("MARCO", D("2027-01-14"), D("2027-01-14"), 0)
        assert (a[1].tipo, a[1].inicio, a[1].termino, a[1].custo, a[1].nivel) == (
            "RESUMO", D("2027-01-04"), D("2027-01-13"), 2000, 1)
        assert a[1].pct_concluido == 50  # 5 de 10 dias ponderados
        assert r.custo_total == 2000
        assert r.prazo_dias_uteis == 9

    def test_defasagem_e_tipos_ii_tt_it(self):
        r = calcular_cronograma(
            [
                A(1, "1", "A", duracao_dias=5),
                A(2, "2", "B TI+2", duracao_dias=1, predecessoras=[dep(1, lag=2)]),
                A(3, "3", "C II+1", duracao_dias=2, predecessoras=[dep(1, "II", 1)]),
                A(4, "4", "D TT", duracao_dias=2, predecessoras=[dep(1, "TT")]),
                A(5, "5", "E IT", duracao_dias=1, predecessoras=[dep(1, "IT", 3)]),
            ],
            SEG,
        )
        a = por_id(r)
        assert a[2].inicio == D("2027-01-13")
        assert a[3].inicio == D("2027-01-05")
        assert (a[4].inicio, a[4].termino) == (D("2027-01-07"), D("2027-01-08"))
        assert (a[5].inicio, a[5].termino) == (D("2027-01-06"), D("2027-01-06"))

    def test_termino_informado_e_inicio_minimo_herdado(self):
        r = calcular_cronograma(
            [
                A(1, "1", "Fase", inicio_minimo=D("2027-01-06")),
                A(2, "1.1", "X", duracao_dias=10, termino_informado=D("2027-01-08")),
            ],
            SEG,
        )
        x = por_id(r)[2]
        assert (x.inicio, x.termino, x.duracao) == (D("2027-01-06"), D("2027-01-08"), 3)

    def test_erros_como_no_excel_e_ciclos(self):
        r = calcular_cronograma(
            [
                A(1, "1", "Resumo", custo=50),
                A(2, "1.1", "A", duracao_dias=1, predecessoras=[dep(3)]),
                A(3, "1.2", "B", duracao_dias=1, predecessoras=[dep(2)]),
                A(3, "1.2", "Dup", duracao_dias=1),
                A(4, "3.1", "Órfã", duracao_dias=1, predecessoras=[dep(99), dep(1)]),
            ],
            SEG,
        )
        msgs = [e.mensagem for e in r.erros]
        for m in ["Apague o custo do resumo", "ID da tarefa duplicado", "Código EDT duplicado", "EDT 3.1 sem pai 3",
                  "Predecessora 99 não existe", "Predecessora 1 é um resumo"]:
            assert m in msgs
        assert msgs.count("Dependência circular") == 2


def test_distribuir_por_mes():
    celulas, meses = distribuir_por_mes(
        [
            # 2027-01-28 (qui) a 2027-02-03 (qua): 2 dias em jan, 3 em fev
            ItemDistribuicao(1, D("2027-01-28"), D("2027-02-03"), 5, 1000),
            ItemDistribuicao(2, D("2027-04-01"), D("2027-04-01"), 0, 200),
        ],
        Calendario(),
    )
    assert [m.mes for m in meses] == [D("2027-01-01"), D("2027-02-01"), D("2027-03-01"), D("2027-04-01")]
    assert (meses[0].financeiro, meses[0].fisico_pct) == (400, 40)
    assert (meses[1].financeiro, meses[1].fisico_pct, meses[1].financeiro_acum, meses[1].fisico_acum_pct) == (
        600, 60, 1000, 100)
    assert meses[2].financeiro == 0
    assert meses[3].financeiro_acum == 1200


class TestEvm:
    pv = [1000, 3000, 6000, 10000]

    def test_indicadores_pelo_avanco_validado(self):
        [m] = calcular_evm(10000, self.pv, [MedicaoEntrada(2, "AVANCO", 3000, avanco_validado_pct=25)])
        assert (m.pv, m.ev, m.ac, m.cv, m.sv, m.valido) == (3000, 2500, 3000, -500, -500, True)
        assert m.cpi == pytest.approx(0.8333, abs=1e-4)
        assert m.spi == pytest.approx(0.8333, abs=1e-4)
        assert m.eac == pytest.approx(12000)
        assert m.vac == pytest.approx(-2000)
        assert m.leitura == "Custo acima e atraso" and m.situacao == "critico"
        assert m.acao_sugerida == "Priorizar tarefas críticas e rever os custos."

    def test_valida_acumulados_e_ultimo_valido(self):
        r = calcular_evm(10000, self.pv, [
            MedicaoEntrada(1, "EV_INFORMADO", 900, ev_informado=1000),
            MedicaoEntrada(2, "EV_INFORMADO", 800, ev_informado=2000),
            MedicaoEntrada(3, "EV_INFORMADO", None, ev_informado=None),
        ])
        assert r[0].leitura == "Desempenho favorável"  # EV = PV e AC abaixo do EV
        assert (r[1].valido, r[1].validacao) == (False, "AC acumulado diminuiu")
        assert r[1].acao_sugerida == "Corrigir os campos assinalados no período."
        assert (r[2].leitura, r[2].acao_sugerida, r[2].situacao) == ("Sem registro", "", "")
        assert ultimo_valido(r).periodo == 1

    def test_validacoes_do_template(self):
        def v(**k):
            base = {"periodo": 1, "metodo": "AVANCO", "ac_acumulado": 100}
            return calcular_evm(10000, self.pv, [MedicaoEntrada(**{**base, **k})])[0].validacao
        assert v(avanco_validado_pct=None) == "Preencher avanço validado"
        assert v(avanco_validado_pct=120) == "Avanço entre 0% e 100%"
        assert v(metodo="EV_INFORMADO", ev_informado=None) == "Preencher EV"
        assert v(metodo="EV_INFORMADO", ev_informado=-1) == "EV não pode ser negativo"
        assert v(metodo="EV_INFORMADO", ev_informado=10001) == "EV superior ao BAC"
        assert v(avanco_validado_pct=5, ac_acumulado=None) == "Preencher AC"
        assert v(avanco_validado_pct=5, ac_acumulado=-1) == "AC não pode ser negativo"
        assert v(periodo=9, avanco_validado_pct=5) == "Período fora do cronograma"
        assert v(avanco_validado_pct=10, acao_manual="x") == "OK"

    def test_leituras(self):
        def leitura(pv, ev, ac):
            r = calcular_evm(10000, [pv], [MedicaoEntrada(1, "EV_INFORMADO", ac, ev_informado=ev)])[0]
            return r.leitura
        assert leitura(1000, 1000, 1000) == "No custo e no prazo"
        assert leitura(1000, 0, 0) == "Execução não iniciada"
        assert leitura(0, 0, 0) == "Sem execução prevista"
        assert leitura(1000, 0, 500) == "Custo sem valor agregado"
        assert leitura(1000, 500, 0) == "AC zero: confirmar custo"
        assert leitura(1000, 900, 800) == "Custo em linha; atraso"
        assert leitura(1000, 1000, 1200) == "Custo acima; prazo em linha"
        assert leitura(1000, 1000, 999) == "Pequeno desvio; acompanhar"
        manual = calcular_evm(10000, [1000], [MedicaoEntrada(1, "AVANCO", 900, avanco_validado_pct=8,
                                                             acao_manual="Renegociar fornecedor")])[0]
        assert manual.acao_sugerida == "Renegociar fornecedor"

    def test_na_quando_ac_ou_pv_zero(self):
        [m] = calcular_evm(10000, [0], [MedicaoEntrada(1, "AVANCO", 0, avanco_validado_pct=0)])
        assert (m.cpi, m.spi, m.eac, m.vac, m.valido) == (None, None, None, None, True)
        assert m.leitura == "Sem execução prevista"


def test_situacao():
    assert situacao(1.02, 1, 0.9, "MAIOR_MELHOR") == "OK"
    assert situacao(0.95, 1, 0.9, "MAIOR_MELHOR") == "Atenção"
    assert situacao(0.9, 1, 0.9, "MAIOR_MELHOR") == "Crítico"
    assert situacao(0, 0, 2, "MENOR_MELHOR") == "OK"
    assert situacao(1, 0, 2, "MENOR_MELHOR") == "Atenção"
    assert situacao(3, 0, 2, "MENOR_MELHOR") == "Crítico"
    assert situacao(None, 1, 0.9, "MAIOR_MELHOR") == "Sem dados"
    assert situacao(1, 1, 0.9, "MAIOR_MELHOR", False) == "n.a."


class TestPredecessoras:
    def test_formatos_excel_e_ms_project(self):
        r = ler_predecessoras("2; 3II+1, 4tt-2;5FS+3d")
        assert r.ok
        assert r.valor == [dep(2), dep(3, "II", 1), dep(4, "TT", -2), dep(5, "TI", 3)]
        assert ler_predecessoras("").valor == []

    def test_recusa_invalidos(self):
        for t in ["abc", "2XX", "2;2II"]:
            assert not ler_predecessoras(t).ok

    def test_sinonimos_do_template(self):
        assert ler_predecessoras("2FC+2;3CC").valor == [dep(2, "TI", 2), dep(3, "II")]

    def test_escreve_no_mesmo_formato(self):
        texto = "2;3II+1;4TT-2"
        assert escrever_predecessoras(ler_predecessoras(texto).valor) == texto

    def test_proximo_edt(self):
        assert proximo_edt("1") == "2"
        assert proximo_edt("1.2.9") == "1.2.10"
