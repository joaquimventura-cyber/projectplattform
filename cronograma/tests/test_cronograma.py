import io
from datetime import date, datetime

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from openpyxl import Workbook

from cronograma.excel import ler_data, ler_folha, normalizar_predecessoras
from cronograma.models import Atividade, ColunaCronograma, Dependencia
from projetos.tests.test_projetos import criar_projeto

pytestmark = pytest.mark.django_db

CAB = ["Id", "Nível", "EDT", "Nome da tarefa", "Duração informada", "Início mínimo (opcional)",
       "Término informado (opcional)", "Predecessoras", "Nomes dos recursos", "Custo total automático", "Marco",
       "% concluída", "Validação das datas", "Predecessora 1: token", "Responsável", "Custo informado da atividade"]


def linha(*v):
    return [*v, *[None] * (len(CAB) - len(v))]


def folha_template():
    return [
        linha("02 • Cronograma do projeto"), linha("Instruções"), linha(None), CAB,
        linha(1, None, "1", "Planeamento", None, None, None, None, None, 999, None, None, "OK", "x"),
        linha(2, None, "1.1", "Levantamento", "5 dias", None, None, None, "Ana", 1200.5, "Não", 0.5, "OK", None, "Rita",
              1200.5),
        linha(3, None, "1,2", "Projecto", 8, datetime(2027, 1, 11), None, "2FC+2 dias", None, None, None, 0, None,
              None, None, 3000),
        linha(None, 1, None, "Execução"),
        linha(None, 2, None, "Obra", None, None, 46444, "3", None, None, None, None, None, None, "Carlos", 50000),
        linha(None, 2, None, "Entrega", 0, None, None, "5; 3 CC", None, None, "Sim", None, None, None, None, 0),
        linha(None, None, None, "", 5),
        linha(None, None, None, None, None, None, None, None, None, "#N/A"),
    ]


def xlsx(dados, nome_folha="02 Cronograma"):
    wb = Workbook()
    wb.active.title = "Capa"
    ws = wb.create_sheet(nome_folha)
    for r in dados:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ── Leitura do Excel ──

def test_le_a_folha_do_template():
    r = ler_folha("02 Cronograma", folha_template())
    assert r.ok, r.erro
    assert [(l.id_exibicao, l.edt, l.nome) for l in r.linhas] == [
        (1, "1", "Planeamento"), (2, "1.1", "Levantamento"), (3, "1.2", "Projecto"),
        (4, "2", "Execução"), (5, "2.1", "Obra"), (6, "2.2", "Entrega"),
    ]
    l2, l3, l5, l6 = r.linhas[1], r.linhas[2], r.linhas[4], r.linhas[5]
    assert (l2.duracao_dias, l2.pct_concluido, l2.custo, l2.recursos, l2.marco) == ("5", "50", "1200.5", "Ana", False)
    assert (l3.inicio_minimo, l3.predecessoras, l3.custo) == ("2027-01-11", "2FI+2", "3000")
    assert (l5.termino_informado, l5.custo) == ("2027-02-26", "50000")
    assert (l6.marco, l6.predecessoras, l6.custo) == (True, "5;3II", "0")
    assert r.linhas[0].custo == ""
    assert [(c.nome, c.tipo) for c in r.colunas] == [("Responsável", "TEXTO")]
    assert l2.extras == {"Responsável": "Rita"}
    assert r.avisos == ["Linha 11 ignorada: falta o nome da tarefa."]


def test_normaliza_predecessoras_e_datas():
    assert normalizar_predecessoras("4TI-1 dia") == "4FI-1"
    assert normalizar_predecessoras("7 FF") == "7FF"
    assert ler_data("15/03/2027") == date(2027, 3, 15)
    assert ler_data(46444) == date(2027, 2, 26)
    assert ler_data("31/02/2027") == "invalido"
    assert not ler_folha("X", [CAB]).ok


# ── Ecrã e gravação ──

def post(cliente, p, acao, linhas=(), **extra):
    dados = {"acao": acao, "n": str(len(linhas)), **extra}
    for i, l in enumerate(linhas):
        for k, v in l.items():
            dados[f"l-{i}-{k}"] = v
    return cliente.post(f"/projetos/{p.id}/cronograma/", dados, HTTP_HX_REQUEST="true")


BASE = [
    {"id_exibicao": "1", "edt": "1", "nome": "Fase A"},
    {"id_exibicao": "2", "edt": "1.1", "nome": "Projecto", "duracao_dias": "5", "custo": "1.000,50"},
    {"id_exibicao": "3", "edt": "1.2", "nome": "Licença", "duracao_dias": "3", "custo": "500"},
    {"id_exibicao": "4", "edt": "1.3", "nome": "Obra", "duracao_dias": "10", "predecessoras": "2;3"},
    {"id_exibicao": "5", "edt": "2", "nome": "Entrega", "predecessoras": "4", "marco": "on"},
]


def test_guardar_calcula_e_grava(cliente_admin):
    p = criar_projeto(cliente_admin)
    r = post(cliente_admin, p, "guardar", BASE)
    assert "Cronograma guardado." in r.content.decode()
    a = {x.id_exibicao: x for x in Atividade.objects.filter(projeto=p)}
    assert a[1].calc_tipo == "RESUMO" and float(a[1].calc_custo) == 1500.5
    assert (a[4].calc_inicio, a[4].calc_termino, a[4].calc_folga) == (date(2027, 1, 11), date(2027, 1, 22), 0)
    assert (a[5].calc_tipo, a[5].calc_inicio) == ("MARCO", date(2027, 1, 25))
    assert a[2].pai_id == a[1].id
    assert Dependencia.objects.filter(sucessora__projeto=p).count() == 3
    assert 'aria-label="Gráfico de Gantt"' in r.content.decode()


def test_erro_bloqueante_nao_grava(cliente_admin):
    p = criar_projeto(cliente_admin)
    linhas = [dict(l) for l in BASE]
    linhas[4]["predecessoras"] = "4XX"
    r = post(cliente_admin, p, "guardar", linhas)
    assert "Corrija os erros" in r.content.decode() and "ID 5: Tipo de ligação desconhecido" in r.content.decode()
    assert not Atividade.objects.filter(projeto=p).exists()


def test_operacoes_de_linha_no_ecra(cliente_admin):
    p = criar_projeto(cliente_admin)
    post(cliente_admin, p, "guardar", BASE)
    r = post(cliente_admin, p, "adicionar", BASE).content.decode()
    assert 'name="l-5-edt" value="3"' in r and "Alterações por guardar" in r
    r = post(cliente_admin, p, "inserir:1", BASE).content.decode()
    assert 'name="l-2-edt" value="1.2"' in r and 'name="l-3-edt" value="1.3"' in r  # Licença passou a 1.3
    r = post(cliente_admin, p, "apagar:2", BASE).content.decode()
    assert 'value="Licença"' not in r and 'name="l-2-predecessoras" value="2"' in r


def test_apagar_linha_e_reguardar(cliente_admin):
    p = criar_projeto(cliente_admin)
    post(cliente_admin, p, "guardar", BASE)
    ids = {a.id_exibicao: str(a.id) for a in Atividade.objects.filter(projeto=p)}
    linhas = [dict(l, id=ids[int(l["id_exibicao"])]) for l in BASE if l["id_exibicao"] != "3"]
    linhas[2] = dict(linhas[2], edt="1.2", predecessoras="2")
    linhas[3] = dict(linhas[3])
    r = post(cliente_admin, p, "guardar", linhas)
    assert "Cronograma guardado." in r.content.decode()
    assert Atividade.objects.filter(projeto=p).count() == 4
    assert str(Atividade.objects.get(projeto=p, id_exibicao=4).id) == ids[4]  # a linha mantém-se


def test_colunas_personalizadas(cliente_admin):
    p = criar_projeto(cliente_admin)
    post(cliente_admin, p, "guardar", BASE)
    r = post(cliente_admin, p, "coluna-criar", BASE, **{"nc-nome": "Estado", "nc-tipo": "LISTA", "nc-opcoes": ""})
    assert "Indique as opções da lista" in r.content.decode()
    post(cliente_admin, p, "coluna-criar", BASE, **{"nc-nome": "Estado", "nc-tipo": "LISTA",
                                                   "nc-opcoes": "Por iniciar; Em curso"})
    post(cliente_admin, p, "coluna-criar", BASE, **{"nc-nome": "Dono", "nc-tipo": "TEXTO"})
    estado, dono = ColunaCronograma.objects.filter(projeto=p).order_by("ordem")
    linhas = [dict(l) for l in BASE]
    linhas[1][f"x-{estado.id}"] = "Em curso"
    linhas[1][f"x-{dono.id}"] = "Rita"
    r = post(cliente_admin, p, "coluna-editar:" + str(dono.id), linhas,
             **{f"c-{dono.id}-nome": "Responsável", f"c-{dono.id}-tipo": "TEXTO"}).content.decode()
    assert ">Responsável</th>" in r and 'value="Rita"' in r  # renomear não perde edições por guardar
    post(cliente_admin, p, "guardar", linhas)
    a2 = Atividade.objects.get(projeto=p, id_exibicao=2)
    assert a2.extras == {str(estado.id): "Em curso", str(dono.id): "Rita"}
    post(cliente_admin, p, f"coluna-mover:{dono.id}:-1", linhas)
    assert list(ColunaCronograma.objects.filter(projeto=p).order_by("ordem")) == [dono, estado]
    r = post(cliente_admin, p, f"coluna-apagar-pedir:{dono.id}", linhas).content.decode()
    assert "Confirmar: apagar coluna e valores" in r
    post(cliente_admin, p, f"coluna-apagar:{dono.id}", linhas)
    a2.refresh_from_db()
    assert a2.extras == {str(estado.id): "Em curso"}
    linhas[1][f"x-{estado.id}"] = "Inventada"
    assert "Estado: opção inválida" in post(cliente_admin, p, "guardar", linhas).content.decode()


def test_importar_excel(cliente_admin):
    p = criar_projeto(cliente_admin)
    url = f"/projetos/{p.id}/cronograma/importar/"
    r = cliente_admin.post(url, {"ficheiro": SimpleUploadedFile("notas.txt", b"x")}, HTTP_HX_REQUEST="true")
    assert "Use um ficheiro .xlsx" in r.content.decode()
    vazio = xlsx([linha("02 • Cronograma"), CAB])
    r = cliente_admin.post(url, {"ficheiro": SimpleUploadedFile("t.xlsx", vazio)}, HTTP_HX_REQUEST="true")
    assert "não tem tarefas preenchidas" in r.content.decode()
    ficheiro = SimpleUploadedFile("cronograma.xlsx", xlsx(folha_template()))
    r = cliente_admin.post(url, {"ficheiro": ficheiro}, HTTP_HX_REQUEST="true").content.decode()
    assert '6 tarefas lidas da folha &quot;02 Cronograma&quot;' in r and "Colunas criadas: Responsável." in r
    assert 'value="2FI+2"' in r and "Importação por guardar" in r
    assert not Atividade.objects.filter(projeto=p).exists()  # só grava ao confirmar
    col = ColunaCronograma.objects.get(projeto=p, nome="Responsável")
    assert f'name="l-1-x-{col.id}" value="Rita"' in r


def test_gantt_usa_ponto_decimal(cliente_admin):
    """O SVG não pode usar a vírgula da língua portuguesa nos atributos numéricos."""
    import re

    p = criar_projeto(cliente_admin)
    r = post(cliente_admin, p, "guardar", BASE).content.decode()
    svg = r[r.index("<svg"):r.index("</svg>")]
    assert not re.search(r'(x|y|width|height|x1|x2)="[^"]*,', svg)


def test_duracao_aceita_decimais(cliente_admin):
    from decimal import Decimal

    p = criar_projeto(cliente_admin)
    linhas = [{"id_exibicao": "1", "edt": "1", "nome": "Meio dia", "duracao_dias": "2,5"}]
    r = post(cliente_admin, p, "guardar", linhas).content.decode()
    assert "Cronograma guardado." in r
    a = p.atividades.get()
    assert (a.duracao_dias, a.calc_duracao) == (Decimal("2.5"), Decimal("2.5"))
    assert (a.calc_termino - a.calc_inicio).days == 2  # 2,5 dias ocupam 3 dias úteis
    pagina = cliente_admin.get(f"/projetos/{p.id}/cronograma/").content.decode()
    assert 'value="2.5"' in pagina and '<td class="calc">2,50</td>' in pagina
    r = post(cliente_admin, p, "guardar", [{**linhas[0], "duracao_dias": "1,234"}]).content.decode()
    assert "no máximo 2 casas decimais" in r
