import pytest

from projetos.models import MembroProjeto, MetaIndicador, Projeto

pytestmark = pytest.mark.django_db


def criar_projeto(cliente, nome="Obra Sede", inicio="2027-01-04"):
    r = cliente.post("/projetos/novo/", {"nome": nome, "metodologia": "PREDITIVA", "moeda_projeto": "eur",
                                         "moeda_reporte": "USD", "inicio_referencia": inicio})
    assert r.status_code == 302, r.content.decode()
    return Projeto.objects.get(nome=nome)


def test_criar_projeto(cliente_admin, admin):
    p = criar_projeto(cliente_admin)
    assert p.moeda_projeto == "EUR"
    assert MembroProjeto.objects.get(projeto=p).papel == "GERENTE"
    assert MetaIndicador.objects.filter(projeto=p).count() == 17
    assert str(p.termo_abertura.inicio_referencia) == "2027-01-04"
    assert "Obra Sede" in cliente_admin.get("/projetos/").content.decode()


def test_guardar_tap(cliente_admin):
    p = criar_projeto(cliente_admin)
    r = cliente_admin.post(f"/projetos/{p.id}/", {"nome": "Obra Sede II", "gerente": "Ana", "horizonte_meses": "12"},
                           follow=True)
    assert "Termo de Abertura guardado." in r.content.decode()
    p.refresh_from_db()
    assert p.nome == "Obra Sede II" and p.termo_abertura.gerente == "Ana"


def test_permissoes_do_projeto(client, cliente_admin, admin, criar_utilizador):
    p = criar_projeto(cliente_admin)
    carla = criar_utilizador("carla@a.test", organizacao=admin.organizacao)
    client.force_login(carla)
    assert "Obra Sede" not in client.get("/projetos/").content.decode()
    assert client.get(f"/projetos/{p.id}/").status_code == 404
    MembroProjeto.objects.create(projeto=p, utilizador=carla, papel="PATROCINADOR")
    r = client.get(f"/projetos/{p.id}/")
    assert "modo de leitura" in r.content.decode()
    client.post(f"/projetos/{p.id}/", {"nome": "Intruso", "gerente": "Intruso"})
    p.refresh_from_db()
    assert p.nome == "Obra Sede"
    assert client.post(f"/projetos/{p.id}/cronograma/", {"acao": "guardar", "n": "0"}).status_code == 403


def test_outra_organizacao_recebe_404(client, cliente_admin, criar_utilizador):
    p = criar_projeto(cliente_admin)
    client.force_login(criar_utilizador("z@b.test", "ADMIN"))
    assert client.get(f"/projetos/{p.id}/").status_code == 404
    assert client.get(f"/projetos/{p.id}/cronograma/").status_code == 404


def test_membros_mantem_um_gerente(cliente_admin, admin, criar_utilizador):
    p = criar_projeto(cliente_admin)
    bruno = criar_utilizador("bruno@a.test", organizacao=admin.organizacao, nome="Bruno")
    r = cliente_admin.post(f"/projetos/{p.id}/membros/", {"utilizador": str(bruno.id), "papel": "EQUIPA"}, follow=True)
    assert "Bruno adicionado." in r.content.decode()
    gerente = MembroProjeto.objects.get(projeto=p, papel="GERENTE")
    r = cliente_admin.post(f"/projetos/{p.id}/membros/{gerente.id}/remover/", follow=True)
    assert "pelo menos um gerente" in r.content.decode()
