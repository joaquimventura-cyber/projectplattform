import pytest

from cronograma.evm import curva_indices, periodos

from .test_evm import com_linha_base  # noqa: F401 - fixture
from .test_painel import medir
from .test_planeamento import projeto  # noqa: F401 - fixture

pytestmark = pytest.mark.django_db


def url(p):
    return f"/projetos/{p.id}/dashboard/"


def test_dashboard_sem_dados(cliente_admin):
    from projetos.tests.test_projetos import criar_projeto

    p = criar_projeto(cliente_admin, nome="Novo")
    r = cliente_admin.get(url(p)).content.decode()
    assert "Nenhum alerta crítico" in r and "Grave a <a" in r and "ainda não tem tarefas" in r
    assert "CPI" in r and "Variação no término" in r  # indicadores principais da metodologia preditiva


def test_dashboard_com_medicao(cliente_admin, com_linha_base):  # noqa: F811
    p = com_linha_base
    medir(cliente_admin, p, "1000", "50")
    r = cliente_admin.get(url(p)).content.decode()
    assert "alerta(s) crítico(s)" in r and "0,75" in r and "Custo acima e atraso" in r
    assert r.count('class="curva-s"') == 2 and "Tarefas concluídas" in r


def test_indicadores_principais_por_metodologia(cliente_admin, projeto):  # noqa: F811
    projeto.metodologia = "KANBAN"
    projeto.save()
    r = cliente_admin.get(url(projeto)).content.decode()
    assert "Throughput" in r and "Lead time" in r and "fase 2" in r


def test_lista_abre_o_dashboard(cliente_admin, projeto):  # noqa: F811
    assert f"/projetos/{projeto.id}/dashboard/" in cliente_admin.get("/projetos/").content.decode()


def test_curva_indices_ponto_decimal(cliente_admin, com_linha_base):  # noqa: F811
    p = com_linha_base
    medir(cliente_admin, p, "1000", "50")
    lb = p.linhas_base.get()
    from cronograma.evm import calcular

    lista, _ = calcular(p, lb, periodos(p, lb))
    g = curva_indices(lista)
    assert g["cpi"].count(",") == 1 and "." in g["cpi"] and g["grelha"][0]["rotulo"] == "0,50"
