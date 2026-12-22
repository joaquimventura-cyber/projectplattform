import re

import pytest

from conftest import SENHA
from contas.models import Convite, PapelOrg, Utilizador
from contas.permissoes import pode, ve_todos_os_projetos

pytestmark = pytest.mark.django_db


def test_matriz_de_permissoes():
    assert pode("editar_projeto", "MEMBRO", ["GERENTE"])
    assert not pode("editar_projeto", "MEMBRO", ["PATROCINADOR"])
    assert pode("ver_projeto", "MEMBRO", ["COMITE"])
    assert pode("aprovar", "MEMBRO", ["COMITE"])
    assert pode("atualizar_progresso", "MEMBRO", ["PRODUCT_OWNER"])
    assert not pode("ver_projeto", "MEMBRO", [])
    assert pode("ver_projeto", "ADMIN", [])
    assert not pode("ver_portfolio", "MEMBRO", ["GERENTE"])
    assert pode("criar_projeto", "MEMBRO")
    assert ve_todos_os_projetos("PMO") and not ve_todos_os_projetos("MEMBRO")


def test_pagina_pede_sessao(client):
    r = client.get("/projetos/")
    assert r.status_code == 302 and r.url.startswith("/entrar/")


def test_registar_cria_organizacao_e_admin(client):
    r = client.post("/registar/", {"organizacao": "Org A", "nome": "Ana", "email": "Ana@A.test", "senha": "curta"})
    assert "Use pelo menos 10 caracteres" in r.content.decode()
    assert 'value="Org A"' in r.content.decode()  # o formulário mantém o que foi escrito
    r = client.post("/registar/", {"organizacao": "Org A", "nome": "Ana", "email": "Ana@A.test", "senha": SENHA})
    assert r.status_code == 302
    u = Utilizador.objects.get(email="ana@a.test")
    assert u.papel_org == PapelOrg.ADMIN and u.organizacao.calendario_padrao is not None
    assert "Ana · Org A" in client.get("/projetos/").content.decode()


def test_entrar_e_sair(client, admin):
    r = client.post("/entrar/", {"email": "ana@a.test", "senha": "errada-errada"})
    assert "E-mail ou palavra-passe incorrectos." in r.content.decode()
    r = client.post("/entrar/?seguinte=/organizacao/", {"email": "ANA@a.test", "senha": SENHA, "seguinte": "/organizacao/"})
    assert r.url == "/organizacao/"
    client.post("/sair/")
    assert client.get("/projetos/").status_code == 302


def test_conta_desactivada_nao_entra(client, admin):
    admin.is_active = False
    admin.save()
    r = client.post("/entrar/", {"email": "ana@a.test", "senha": SENHA})
    assert "E-mail ou palavra-passe incorrectos." in r.content.decode()


def test_convite_do_inicio_ao_fim(client, cliente_admin, admin):
    r = cliente_admin.post("/organizacao/", {"email": "bruno@a.test", "papel_org": "PMO"})
    link = re.search(r"http://testserver(/convite/[^<\s]+/)", r.content.decode())[1]
    cliente_admin.post("/sair/")
    r = client.post(link, {"nome": "Bruno", "senha": SENHA})
    assert r.status_code == 302
    b = Utilizador.objects.get(email="bruno@a.test")
    assert b.organizacao_id == admin.organizacao_id and b.papel_org == "PMO"
    client.post("/sair/")
    assert "Convite inválido" in client.get(link).content.decode()  # só se usa uma vez


def test_convite_revogado_e_novo_substitui(cliente_admin, admin):
    cliente_admin.post("/organizacao/", {"email": "c@a.test", "papel_org": "MEMBRO"})
    cliente_admin.post("/organizacao/", {"email": "c@a.test", "papel_org": "MEMBRO"})
    assert Convite.objects.filter(email="c@a.test", revogado_em=None).count() == 1
    c = Convite.objects.get(email="c@a.test", revogado_em=None)
    cliente_admin.post(f"/organizacao/convites/{c.id}/revogar/")
    c.refresh_from_db()
    assert c.revogado_em is not None


def test_organizacao_mantem_um_admin(cliente_admin, admin, criar_utilizador):
    r = cliente_admin.post(f"/organizacao/pessoas/{admin.id}/papel/", {"papel_org": "MEMBRO"}, follow=True)
    assert "pelo menos um administrador" in r.content.decode()
    outro = criar_utilizador("o@a.test", organizacao=admin.organizacao)
    cliente_admin.post(f"/organizacao/pessoas/{outro.id}/ativo/")
    outro.refresh_from_db()
    assert not outro.is_active


def test_membro_nao_gere_organizacao(client, admin, criar_utilizador):
    m = criar_utilizador("m@a.test", organizacao=admin.organizacao)
    client.force_login(m)
    assert client.post("/organizacao/", {"email": "x@a.test", "papel_org": "ADMIN"}).status_code == 403
    assert client.post(f"/organizacao/pessoas/{m.id}/papel/", {"papel_org": "ADMIN"}).status_code == 403


def test_outra_organizacao_nao_mexe(client, admin, criar_utilizador):
    outro_admin = criar_utilizador("z@b.test", PapelOrg.ADMIN)
    client.force_login(outro_admin)
    assert client.post(f"/organizacao/pessoas/{admin.id}/ativo/").status_code == 404


def test_modo_nocturno_disponivel_com_e_sem_sessao(client, admin):
    for pagina in ("/entrar/", "/projetos/"):
        if pagina == "/projetos/":
            client.force_login(admin)
        html = client.get(pagina).content.decode()
        assert "data-alternar-tema" in html
        # O script tem de vir antes do CSS e sem defer, senão a página pisca ao abrir.
        assert re.search(r'<script src="[^"]*js/tema\.js"></script>.*css/app\.css', html, re.S)
