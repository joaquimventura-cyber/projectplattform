"""Matriz de permissões por projecto (documento de requisitos, secção "Requisitos não funcionais e permissões")."""

from collections.abc import Iterable

MATRIZ: dict[str, set[str]] = {
    "criar_projeto": {"ADMIN_ORG", "PMO", "GERENTE"},
    "editar_projeto": {"ADMIN_ORG", "PMO", "GERENTE"},
    "aprovar": {"PMO", "PATROCINADOR"},
    "registar_evm": {"PMO", "GERENTE"},
    "atualizar_progresso": {"PMO", "GERENTE", "EQUIPA"},
    "configurar_alertas": {"ADMIN_ORG", "PMO", "GERENTE"},
    "ver_projeto": {"ADMIN_ORG", "PMO", "GERENTE", "PATROCINADOR", "EQUIPA"},
    "ver_portfolio": {"ADMIN_ORG", "PMO"},
}


def papeis_efetivos(papel_org: str, papeis_projeto: Iterable[str]) -> set[str]:
    """Converte os papéis guardados nos papéis da matriz."""
    s: set[str] = set()
    if papel_org == "ADMIN":
        s.add("ADMIN_ORG")
    if papel_org == "PMO":
        s.add("PMO")
    for p in papeis_projeto:
        if p in ("GERENTE", "PMO"):
            s.add(p)
        elif p in ("PATROCINADOR", "COMITE"):
            s.add("PATROCINADOR")
        else:  # EQUIPA e PRODUCT_OWNER
            s.add("EQUIPA")
    return s


def pode(acao: str, papel_org: str, papeis_projeto: Iterable[str] = ()) -> bool:
    """Para "criar_projeto" qualquer membro pode (passa a gerente); em "ver_portfolio" os papéis de projecto não contam."""
    if acao == "criar_projeto":
        return True
    papeis = papeis_efetivos(papel_org, () if acao == "ver_portfolio" else papeis_projeto)
    return bool(MATRIZ[acao] & papeis)


def ve_todos_os_projetos(papel_org: str) -> bool:
    return papel_org in ("ADMIN", "PMO")


def pode_gerir_organizacao(papel_org: str) -> bool:
    return papel_org == "ADMIN"
