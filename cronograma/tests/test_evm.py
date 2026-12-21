import pytest

from contas.models import PapelOrg
from cronograma.evm import curva_s, periodos
from projetos.models import MedicaoEvm, MembroProjeto

from .test_planeamento import projeto  # noqa: F401 - fixture

pytestmark = pytest.mark.django_db


@pytest.fixture
def com_linha_base(cliente_admin, projeto):  # noqa: F811
    cliente_admin.post(f"/projetos/{projeto.id}/linha-de-base/", {"acao": "gravar", "aprovado_por": "Comité"})
    return projeto


def url(p):
    return f"/projetos/{p.id}/evm/"


def test_sem_linha_base_pede_para_gravar(cliente_admin, projeto):  # noqa: F811
    assert "Grave primeiro a linha de base" in cliente_admin.get(url(projeto)).content.decode()


def test_periodos_vem_da_linha_base(com_linha_base):
    lista = periodos(com_linha_base, com_linha_base.linhas_base.get())
    assert [p.mes.month for p in lista] == [1]  # cronograma de exemplo cabe em Janeiro de 2027
    assert lista[0].pv == pytest.approx(1500.5)
    assert str(lista[0].fim) == "2027-01-31"


def test_registar_medicao_por_avanco(cliente_admin, com_linha_base):
    p = com_linha_base
    r = cliente_admin.post(url(p), {"acao": "guardar", "metodo_ev": "AVANCO", "p-1-ac": "1.000", "p-1-avanco": "50"},
                           HTTP_HX_REQUEST="true").content.decode()
    assert "Medições guardadas" in r
    m = MedicaoEvm.objects.get(projeto=p, periodo=1)
    assert (float(m.ac_acumulado), float(m.avanco_validado_pct), str(m.data_medicao)) == (1000, 50, "2027-01-31")
    # EV = 1500,50 × 50% = 750,25; CPI 0,75; SPI 0,50 → custo acima e atraso.
    assert "750,25" in r and "0,75" in r and "0,50" in r and "Custo acima e atraso" in r
    assert "2.000,00" in r  # EAC = BAC / CPI = 1500,50 / 0,75025
    assert 'class="curva-s"' in r


def test_metodo_ev_informado_e_validacao(cliente_admin, com_linha_base):
    p = com_linha_base
    r = cliente_admin.post(url(p), {"acao": "calcular", "metodo_ev": "EV_INFORMADO", "p-1-ev": "2000", "p-1-ac": "10"},
                           HTTP_HX_REQUEST="true").content.decode()
    p.refresh_from_db()
    assert p.metodo_ev == "EV_INFORMADO" and "EV superior ao BAC" in r and "Períodos com dados" in r
    assert not MedicaoEvm.objects.exists()  # calcular não grava
    r = cliente_admin.post(url(p), {"acao": "guardar", "metodo_ev": "EV_INFORMADO", "p-1-ev": "abc"},
                           HTTP_HX_REQUEST="true").content.decode()
    assert "Corrija os números" in r and "EV: número inválido" in r and not MedicaoEvm.objects.exists()


def test_patrocinador_ve_mas_nao_regista(cliente_admin, com_linha_base, client, criar_utilizador, admin):
    s = criar_utilizador("sofia@a.test", PapelOrg.MEMBRO, organizacao=admin.organizacao)
    MembroProjeto.objects.create(projeto=com_linha_base, utilizador=s, papel="PATROCINADOR")
    client.force_login(s)
    r = client.get(url(com_linha_base)).content.decode()
    assert "Controlo EVM" in r and "Guardar medições" not in r
    assert client.post(url(com_linha_base), {"acao": "guardar"}).status_code == 403


def test_curva_s_usa_ponto_decimal(com_linha_base):
    lb = com_linha_base.linhas_base.get()
    g = curva_s(periodos(com_linha_base, lb), float(lb.custo_total))
    assert "," not in g["pv"].replace(",", "", g["pv"].count(",")) and "." in g["pv"]
    assert all("," not in v for v in (g["bac_y"], g["base"]))
