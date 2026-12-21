"""Acesso a projectos com verificação de organização e de papel."""

from django.http import Http404
from django.shortcuts import get_object_or_404

from projetos.models import Projeto

from .permissoes import pode


class SemPermissao(Exception):
    mensagem = "Sem permissão para esta acção."


def projeto_com_permissao(utilizador, projeto_id, acao: str):
    """Devolve (projeto, papeis). 404 se o projecto não existe ou não é visível; SemPermissao se a acção não é permitida."""
    projeto = get_object_or_404(Projeto, id=projeto_id, organizacao_id=utilizador.organizacao_id)
    papeis = list(projeto.membros.filter(utilizador=utilizador).values_list("papel", flat=True))
    if not pode("ver_projeto", utilizador.papel_org, papeis):
        raise Http404
    if not pode(acao, utilizador.papel_org, papeis):
        raise SemPermissao
    return projeto, papeis
