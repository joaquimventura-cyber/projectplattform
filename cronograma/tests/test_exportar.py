import io
from decimal import Decimal

import pytest
from openpyxl import load_workbook

from contas.models import PapelOrg
from cronograma.excel import ler_ficheiro
from cronograma.excel_planeamento import ler_custos, ler_dicionario
from cronograma.models import Atividade, DicionarioEap, LinhaCusto

from .test_evm import com_linha_base  # noqa: F401 - fixture
from .test_painel import medir
from .test_planeamento import projeto  # noqa: F401 - fixture

pytestmark = pytest.mark.django_db


def url(p):
    return f"/projetos/{p.id}/exportar.xlsx"


def descarregar(cliente, p) -> bytes:
    r = cliente.get(url(p))
    assert r.status_code == 200
    assert r["Content-Type"].startswith("application/vnd.openxmlformats")
    assert r["Content-Disposition"].startswith('attachment; filename="') and r["Content-Disposition"].endswith('.xlsx"')
    return r.content


@pytest.fixture
def completo(cliente_admin, com_linha_base):  # noqa: F811
    p = com_linha_base
    a = Atividade.objects.get(projeto=p, edt="1.1")
    DicionarioEap.objects.create(atividade=a, descricao="Projecto de execução", entregavel="Desenhos",
                                 responsavel="Rui", estado="Em curso")
    LinhaCusto.objects.create(projeto=p, ordem=1, edt="1.1", atividade=a, categoria="Mão de obra",
                              tecnica="Bottom-up", custo_base=Decimal("1000"), reserva_pct=Decimal("10"))
    medir(cliente_admin, p, "1000", "50")
    return p


def test_folhas_do_template(cliente_admin, completo):
    wb = load_workbook(io.BytesIO(descarregar(cliente_admin, completo)))
    assert wb.sheetnames == ["01 Termo de Abertura", "Painel de Controle", "02 Cronograma", "02b EAP",
                             "02d Dicionário EAP", "Linha de base", "02c Físico-Financeiro", "03 Custos",
                             "07 Controle EVM"]
    tap = {r[0]: r[1] for r in wb["01 Termo de Abertura"].iter_rows(min_row=5, values_only=True)}
    assert tap["Nome do projecto"] == completo.nome
    cron = wb["02 Cronograma"]
    cab = [c.value for c in cron[4]]
    assert cab[:4] == ["Id", "Nível", "EDT", "Nome da tarefa"] and "Término calculado" in cab
    linha = {r[2]: r for r in cron.iter_rows(min_row=5, values_only=True)}
    assert linha["1.3"][7] == "2;3" and linha["2"][10] == "Sim"
    evm = list(wb["07 Controle EVM"].iter_rows(min_row=5, values_only=True))
    assert evm[0][4] == 1000 and evm[0][7] == pytest.approx(0.75, abs=0.01) and evm[0][14] == 0.5
    painel = [r[1] for r in wb["Painel de Controle"].iter_rows(min_row=5, values_only=True)]
    assert any("CPI" in (n or "") for n in painel)


def test_volta_a_importar(cliente_admin, completo):
    dados = descarregar(cliente_admin, completo)
    cron = ler_ficheiro(io.BytesIO(dados))
    assert cron.ok and cron.folha == "02 Cronograma" and not cron.colunas  # calculadas não viram colunas novas
    por_edt = {l.edt: l for l in cron.linhas}
    assert [l.edt for l in cron.linhas] == ["1", "1.1", "1.2", "1.3", "2"]
    assert por_edt["1.3"].predecessoras == "2;3" and por_edt["1.1"].duracao_dias == "5"
    dic = ler_dicionario(io.BytesIO(dados))
    assert dic.ok and dic.linhas[0]["edt"] == "1.1" and dic.linhas[0]["descricao"] == "Projecto de execução"
    custos = ler_custos(io.BytesIO(dados))
    assert custos.ok and len(custos.linhas) == 1 and custos.linhas[0]["reserva_pct"] == "10"


def test_projecto_sem_linha_base(cliente_admin, projeto):  # noqa: F811
    wb = load_workbook(io.BytesIO(descarregar(cliente_admin, projeto)))
    assert "02 Cronograma" in wb.sheetnames and "07 Controle EVM" not in wb.sheetnames


def test_colunas_personalizadas(cliente_admin, projeto):  # noqa: F811
    from cronograma.models import ColunaCronograma

    col = ColunaCronograma.objects.create(projeto=projeto, nome="Fornecedor")
    a = Atividade.objects.get(projeto=projeto, edt="1.2")
    a.extras = {str(col.id): "Câmara"}
    a.save()
    dados = descarregar(cliente_admin, projeto)
    cron = ler_ficheiro(io.BytesIO(dados))
    assert [c.nome for c in cron.colunas] == ["Fornecedor"]
    assert next(l for l in cron.linhas if l.edt == "1.2").extras["Fornecedor"] == "Câmara"


def test_sem_acesso(client, projeto, criar_utilizador):  # noqa: F811
    client.force_login(criar_utilizador("intruso@b.test", PapelOrg.MEMBRO))
    assert client.get(url(projeto)).status_code == 404


def test_botao_nas_abas(cliente_admin, projeto):  # noqa: F811
    assert url(projeto) in cliente_admin.get(f"/projetos/{projeto.id}/dashboard/").content.decode()
