import pytest

from contas.models import Calendario, Organizacao, PapelOrg, Utilizador

SENHA = "senha-muito-segura"


@pytest.fixture
def criar_utilizador(db):
    def criar(email, papel_org=PapelOrg.MEMBRO, organizacao=None, nome=None):
        if organizacao is None:
            organizacao = Organizacao.objects.create(nome=f"Org de {email}")
            cal = Calendario.objects.create(organizacao=organizacao, nome="Segunda a sexta")
            organizacao.calendario_padrao = cal
            organizacao.save()
        return Utilizador.objects.create_user(email, SENHA, organizacao=organizacao, nome=nome or email.split("@")[0],
                                              papel_org=papel_org)

    return criar


@pytest.fixture
def admin(criar_utilizador):
    return criar_utilizador("ana@a.test", PapelOrg.ADMIN, nome="Ana")


@pytest.fixture
def cliente_admin(client, admin):
    client.force_login(admin)
    return client
