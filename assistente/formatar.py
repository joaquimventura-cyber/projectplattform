"""Markdown das respostas → HTML seguro: sem HTML embutido, sem imagens e só com ligações normais."""

from django.utils.safestring import SafeString, mark_safe
from markdown_it import MarkdownIt

_md = MarkdownIt("commonmark", {"html": False}).enable("table").disable("image")


def _abrir_ligacao(self, tokens, i, opcoes, ambiente):
    tokens[i].attrSet("target", "_blank")
    tokens[i].attrSet("rel", "noopener noreferrer")
    return self.renderToken(tokens, i, opcoes, ambiente)


_md.add_render_rule("link_open", _abrir_ligacao)


def para_html(texto: str) -> SafeString:
    return mark_safe(_md.render(texto))  # noqa: S308 (html=False: o texto é sempre escapado)
