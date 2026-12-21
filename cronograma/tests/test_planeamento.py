import io
from datetime import date
from decimal import Decimal

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from openpyxl import Workbook

from contas.models import PapelOrg
from cronograma.excel_planeamento import ler_custos, ler_dicionario
from cronograma.models import Atividade, DicionarioEap, LinhaBase, LinhaCusto
from projetos.models import MembroProjeto, TaxaCambio
from projetos.tests.test_projetos import criar_projeto

from .test_cronograma import BASE, post, xlsx

pytestmark = pytest.mark.django_db


@pytest.fixture
def projeto(cliente_admin):
    p = criar_projeto(cliente_admin)
    assert "Cronograma guardado" in post(cliente_admin, p, "guardar", BASE).content.decode()
    return p


def atividade(p, edt):
    return Atividade.objects.get(projeto=p, edt=edt)


def livro(folhas: dict[str, list[list]]) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    for nome, linhas in folhas.items():
        ws = wb.create_sheet(nome)
        for r in linhas:
            ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ── EAP e dicionário ──

def test_eap_mostra_arvore_classificacao_e_resumo(cliente_admin, projeto):
    r = cliente_admin.get(f"/projetos/{projeto.id}/eap/").content.decode()
    assert "Entregáveis nível 1" in r and "Entregável (resumo)" in r and "Pacote de trabalho" in r and "Marco" in r
    # 2 entregáveis de nível 1, 3 pacotes (1.1, 1.2, 1.3), custo dos pacotes 1500,50, dicionário 0%.
    assert "<strong>2</strong>" in r and "<strong>3</strong>" in r and "1.500,50" in r and "<strong>0%</strong>" in r
    assert 'id="arvore-1.1"' in r


def test_editar_dicionario(cliente_admin, projeto):
    a = atividade(projeto, "1.1")
    url = f"/projetos/{projeto.id}/eap/{a.id}/"
    assert "Guardar dicionário" in cliente_admin.get(url).content.decode()
    r = cliente_admin.post(url, {"descricao": "Projecto de arquitectura", "criterio_aceitacao": "Aprovado pela câmara",
                                 "responsavel": "Rita", "estado": "Em curso"})
    assert r.status_code == 302 and r.url.endswith("#eap-1.1")
    d = DicionarioEap.objects.get(atividade=a)
    assert (d.descricao, d.responsavel, d.estado) == ("Projecto de arquitectura", "Rita", "Em curso")
    pagina = cliente_admin.get(f"/projetos/{projeto.id}/eap/").content.decode()
    assert "Projecto de arquitectura" in pagina and "<strong>20%</strong>" in pagina  # 1 de 5 elementos


def test_dicionario_so_leitura_para_patrocinador(cliente_admin, projeto, client, criar_utilizador, admin):
    s = criar_utilizador("sofia@a.test", PapelOrg.MEMBRO, organizacao=admin.organizacao)
    MembroProjeto.objects.create(projeto=projeto, utilizador=s, papel="PATROCINADOR")
    client.force_login(s)
    a = atividade(projeto, "1.1")
    r = client.get(f"/projetos/{projeto.id}/eap/{a.id}/").content.decode()
    assert "modo de leitura" in r and "Guardar dicionário" not in r
    assert client.post(f"/projetos/{projeto.id}/eap/{a.id}/", {"descricao": "x"}).status_code == 403
    assert client.post(f"/projetos/{projeto.id}/custos/", {"acao": "guardar", "n": "0"}).status_code == 403
    assert client.post(f"/projetos/{projeto.id}/linha-de-base/", {"acao": "gravar"}).status_code == 403


def test_dicionario_de_outro_projeto_da_404(cliente_admin, projeto):
    outro = criar_projeto(cliente_admin, nome="Outro")
    a = atividade(projeto, "1.1")
    assert cliente_admin.get(f"/projetos/{outro.id}/eap/{a.id}/").status_code == 404


CAB_DIC = ["Código EAP", "Pacote de trabalho", "Descrição / escopo", "Entregável", "Critério de aceitação",
           "Responsável", "Dependências", "Premissas / restrições", "Evidência", "Status"]


def test_importar_dicionario_do_excel(cliente_admin, projeto):
    dados = livro({"02d Dicionário EAP": [
        ["02d • DICIONÁRIO DA EAP"], ["Instruções"], [None], CAB_DIC,
        ["1.1", "Projecto", "Projecto completo", "Desenhos", "Aprovado", "Rita", None, None, None, "Em curso"],
        ["9.9", "Não existe", "x"],
        ["1.2", "Licença", None],  # sem dicionário: ignorada
    ]})
    r = cliente_admin.post(f"/projetos/{projeto.id}/eap/importar/",
                           {"ficheiro": SimpleUploadedFile("t.xlsx", dados)}, follow=True).content.decode()
    assert "1 pacotes actualizados" in r and "Códigos sem tarefa no cronograma: 9.9" in r
    d = atividade(projeto, "1.1").dicionario
    assert (d.descricao, d.entregavel, d.responsavel, d.estado) == ("Projecto completo", "Desenhos", "Rita", "Em curso")
    assert not DicionarioEap.objects.filter(atividade__edt="1.2").exists()


def test_ler_dicionario_sem_folha():
    r = ler_dicionario(io.BytesIO(livro({"Capa": [["nada"]]})))
    assert not r.ok and "02d dicionario eap" in r.erro


def test_reimportar_cronograma_mantem_dicionario(cliente_admin, projeto):
    a = atividade(projeto, "1.1")
    DicionarioEap.objects.create(atividade=a, descricao="Guardado")
    cab = ["Id", "EDT", "Nome da tarefa", "Duração informada"]
    ficheiro = xlsx([cab, [1, "1", "Fase A"], [2, "1.1", "Projecto revisto", 6], [3, "1.2", "Licença", 3]])
    r = cliente_admin.post(f"/projetos/{projeto.id}/cronograma/importar/",
                           {"ficheiro": SimpleUploadedFile("c.xlsx", ficheiro)}, HTTP_HX_REQUEST="true").content.decode()
    assert f'name="l-1-id" value="{a.id}"' in r
    linhas = [{"id_exibicao": "1", "edt": "1", "nome": "Fase A"},
              {"id_exibicao": "2", "edt": "1.1", "nome": "Projecto revisto", "duracao_dias": "6", "id": str(a.id)},
              {"id_exibicao": "3", "edt": "1.2", "nome": "Licença", "duracao_dias": "3"}]
    assert "Cronograma guardado" in post(cliente_admin, projeto, "guardar", linhas).content.decode()
    assert atividade(projeto, "1.1").dicionario.descricao == "Guardado"


# ── Orçamento ──

def custos_post(cliente, p, acao, linhas=(), **extra):
    dados = {"acao": acao, "n": str(len(linhas)), **extra}
    for i, l in enumerate(linhas):
        for campo in ("edt", "categoria", "tecnica", "custo_base", "reserva_pct", "premissa", "risco"):
            dados[f"o-{i}-{campo}"] = l.get(campo, "")
    return cliente.post(f"/projetos/{p.id}/custos/", dados, HTTP_HX_REQUEST="true").content.decode()


def test_orcamento_calcula_e_grava(cliente_admin, projeto):
    TaxaCambio.objects.create(moeda_id="EUR", unidades_por_usd=Decimal("0.8"), data_ref=date(2026, 12, 20))
    linhas = [
        {"edt": "1.1", "categoria": "Serviços de terceiros", "custo_base": "1.000,50", "reserva_pct": "10"},
        {"edt": "1.2", "custo_base": "450"},
        {"edt": "1", "custo_base": "100"},
        {"edt": "7.7", "custo_base": "50"},
    ]
    r = custos_post(cliente_admin, projeto, "guardar", linhas)
    assert "Orçamento guardado" in r
    assert "1.100,55" in r  # total 1.1 = 1000,50 + 10%
    assert "−50,00" in r or "-50,00" in r  # 1.2: 450 − 500 do cronograma
    assert "⚠ EDT não encontrado" in r and "Tarefa-resumo" in r
    assert "1.375,69" in r  # 1100,55 EUR × 1,25 USD/EUR
    assert LinhaCusto.objects.filter(projeto=projeto).count() == 4
    c = LinhaCusto.objects.get(projeto=projeto, edt="1.1")
    assert (c.custo_base, c.reserva_pct, c.atividade.nome) == (Decimal("1000.5"), Decimal("10"), "Projecto")
    pagina = cliente_admin.get(f"/projetos/{projeto.id}/custos/").content.decode()
    assert 'value="1000.5"' in pagina and "Sem taxa de câmbio" not in pagina


def test_orcamento_com_erro_nao_grava(cliente_admin, projeto):
    r = custos_post(cliente_admin, projeto, "guardar", [{"edt": "1.1", "custo_base": "abc"}, {"edt": "1.2", "custo_base": "1",
                                                                                              "reserva_pct": "150"}])
    assert "Corrija os erros" in r and "Custo base deve ser um número" in r and "Reserva % deve estar entre 0 e 100" in r
    assert not LinhaCusto.objects.exists()


def test_orcamento_adicionar_e_apagar_linhas(cliente_admin, projeto):
    r = custos_post(cliente_admin, projeto, "adicionar", [{"edt": "1.1", "custo_base": "10"}])
    assert 'name="o-1-edt"' in r and "Alterações por guardar" in r
    r = custos_post(cliente_admin, projeto, "apagar:0", [{"edt": "1.1", "custo_base": "10"}, {"edt": "1.2"}])
    assert 'name="o-0-edt" value="1.2"' in r and 'name="o-1-edt"' not in r


CAB_CUSTOS = ["ID Atividade (EDT)", "Categoria", "Técnica", "Custo base", "Reserva %", "Reserva BRL", "Total",
              "Premissa", "Risco associado", "Atividade (cronograma)", "Custo no cronograma"]


def test_importar_custos_do_excel_so_grava_ao_confirmar(cliente_admin, projeto):
    dados = livro({"03 Custos": [
        ["03 • Orçamento"], ["Registe"], [None], CAB_CUSTOS,
        ["1.1", "Mão de obra", "Bottom-up", 1000, 0.1, 100, 1100, "Equipa interna", None, "Projecto", 1000.5],
        ["1.2", "Serviços", None, 500, None],
        *[[None, None, None, None, None, "", ""] for _ in range(3)],
        [None, None, None, "TOTAL BASE", None, "TOTAL RESERVA"],
        [None, None, None, 1500, None, 100],
        ["Nota: compare com o cronograma"],
    ]})
    r = cliente_admin.post(f"/projetos/{projeto.id}/custos/importar/", {"ficheiro": SimpleUploadedFile("o.xlsx", dados)},
                           HTTP_HX_REQUEST="true").content.decode()
    assert "2 linhas lidas da folha &quot;03 Custos&quot;" in r and "Importação por guardar" in r
    assert 'name="o-0-reserva_pct" value="10"' in r and 'name="o-2-edt"' not in r
    assert not LinhaCusto.objects.exists()


def test_ler_custos_rejeita_ficheiro_invalido():
    assert not ler_custos(io.BytesIO(b"isto nao e excel")).ok


# ── Linha de base ──

def test_gravar_linha_base_e_comparar(cliente_admin, projeto):
    url = f"/projetos/{projeto.id}/linha-de-base/"
    assert "Ainda não há linha de base" in cliente_admin.get(url).content.decode()
    r = cliente_admin.post(url, {"acao": "gravar", "aprovado_por": ""}, follow=True).content.decode()
    assert "Indique quem aprovou" in r
    r = cliente_admin.post(url, {"acao": "gravar", "aprovado_por": "Comité", "motivo": "Plano inicial"},
                           follow=True).content.decode()
    assert "Linha de base v1 gravada e activa" in r
    lb = LinhaBase.objects.get(projeto=projeto)
    assert (lb.versao, lb.ativa, lb.data_inicio, lb.data_termino) == (1, True, date(2027, 1, 4), date(2027, 1, 25))
    assert lb.custo_total == Decimal("1500.5")
    assert lb.itens.count() == 5
    pesos = {i.edt: i.peso_fisico for i in lb.itens.all()}
    assert pesos["1"] is None and pesos["1.3"] == Decimal("0.555556")  # 10 de 18 dias úteis
    assert sum(lb.distribuicao.values_list("financeiro", flat=True)) == Decimal("1500.5")
    assert "01/2027" in r and "No prazo" in r

    # Atrasar a obra 2 dias, mudar o custo e acrescentar uma tarefa.
    linhas = [dict(l) for l in BASE]
    linhas[3]["duracao_dias"] = "12"
    linhas[1]["custo"] = "1200"
    linhas.append({"id_exibicao": "6", "edt": "3", "nome": "Extra", "duracao_dias": "1"})
    for l, a in zip(linhas, Atividade.objects.filter(projeto=projeto).order_by("id_exibicao"), strict=False):
        l["id"] = str(a.id)
    assert "Cronograma guardado" in post(cliente_admin, projeto, "guardar", linhas).content.decode()
    r = cliente_admin.get(url).content.decode()
    assert "Atrasada" in r and "+4 d" in r and "Nova (fora da linha de base)" in r
    assert "+199,50" in r  # custo 1.1: 1200 − 1000,50

    r = cliente_admin.post(url, {"acao": "gravar", "aprovado_por": "Comité", "motivo": "Re-planeamento"},
                           follow=True).content.decode()
    assert "v2 gravada" in r
    v1, v2 = LinhaBase.objects.get(versao=1), LinhaBase.objects.get(versao=2)
    assert not v1.ativa and v2.ativa
    cliente_admin.post(url, {"acao": f"activar:{v1.id}"})
    v1.refresh_from_db()
    assert v1.ativa and not LinhaBase.objects.get(versao=2).ativa
    assert "v1" in cliente_admin.get(url + "?versao=1").content.decode()


def test_linha_base_sem_cronograma(cliente_admin):
    p = criar_projeto(cliente_admin, nome="Vazio")
    r = cliente_admin.post(f"/projetos/{p.id}/linha-de-base/", {"acao": "gravar", "aprovado_por": "X"},
                           follow=True).content.decode()
    assert "Grave primeiro o cronograma" in r and not LinhaBase.objects.exists()


def test_apagar_tarefa_nao_apaga_linha_base(cliente_admin, projeto):
    cliente_admin.post(f"/projetos/{projeto.id}/linha-de-base/", {"acao": "gravar", "aprovado_por": "C"})
    linhas = [dict(l) for l in BASE[:2]]
    for l, a in zip(linhas, Atividade.objects.filter(projeto=projeto).order_by("id_exibicao"), strict=False):
        l["id"] = str(a.id)
    post(cliente_admin, projeto, "guardar", linhas)
    lb = LinhaBase.objects.get()
    assert lb.itens.count() == 5
    assert "Removida do cronograma" in cliente_admin.get(f"/projetos/{projeto.id}/linha-de-base/").content.decode()


def test_abas_em_todas_as_paginas(cliente_admin, projeto):
    for caminho in ("", "cronograma/", "eap/", "custos/", "linha-de-base/"):
        r = cliente_admin.get(f"/projetos/{projeto.id}/{caminho}").content.decode()
        assert 'aria-current="page"' in r and "02b · EAP e dicionário" in r, caminho
