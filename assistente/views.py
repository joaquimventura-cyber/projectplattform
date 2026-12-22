import json
import logging
import uuid

from django.conf import settings
from django.contrib import messages
from django.db import transaction
from django.http import Http404, JsonResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.views.decorators.http import require_POST

from . import agente
from .formatar import para_html
from .models import Conversa, Mensagem, PapelMensagem

registo = logging.getLogger(__name__)

MAX_PERGUNTA = 4000
SUGESTOES = [
    ("Novidades do PMI Angola", "Quais são as novidades mais recentes do PMI Angola: eventos, cursos e notícias?"),
    ("Novidades do PMI", "O que publicou o PMI de mais importante nos últimos meses? Resume em português."),
    ("Certificação PMP", "Quais são os requisitos actuais para a certificação PMP e como me preparo?"),
    ("Recuperar um atraso", "O meu projecto tem SPI de 0,85 e CPI de 0,95. O que significa e o que devo fazer?"),
]


def _para_mostrar(mensagem):
    da_pessoa = mensagem.papel == PapelMensagem.PESSOA
    return {"da_pessoa": da_pessoa, "texto": mensagem.texto, "fontes": mensagem.fontes,
            "html": "" if da_pessoa else para_html(mensagem.texto)}


def pagina(request, conversa_id=None):
    conversa = get_object_or_404(Conversa, id=conversa_id, utilizador=request.user) if conversa_id else None
    return render(request, "assistente/pagina.html", {
        "conversa": conversa,
        "mensagens": [_para_mostrar(m) for m in conversa.mensagens.all()] if conversa else [],
        "conversas": request.user.conversas.all()[:30],
        "sugestoes": SUGESTOES, "max_pergunta": MAX_PERGUNTA, "ligado": bool(settings.IA_CHAVE),
    })


@require_POST
def perguntar(request):
    """Responde em linhas JSON à medida que o texto chega. Só grava a pergunta quando há resposta."""
    pergunta = request.POST.get("pergunta", "").strip()
    if not pergunta or len(pergunta) > MAX_PERGUNTA:
        return JsonResponse({"erro": f"Escreva uma pergunta com até {MAX_PERGUNTA} caracteres."}, status=400)
    conversa = None
    if request.POST.get("conversa"):
        try:
            conversa_id = uuid.UUID(request.POST["conversa"])
        except ValueError as e:
            raise Http404 from e
        conversa = get_object_or_404(Conversa, id=conversa_id, utilizador=request.user)
    historico = [{"role": m.papel, "content": m.texto} for m in conversa.mensagens.all()] if conversa else []
    historico.append({"role": "user", "content": pergunta})

    resposta = StreamingHttpResponse(_linhas(request.user, conversa, pergunta, historico),
                                     content_type="application/x-ndjson")
    resposta["Cache-Control"] = "no-store"
    resposta["X-Accel-Buffering"] = "no"
    return resposta


def _linhas(utilizador, conversa, pergunta, historico):
    def linha(**dados):
        return json.dumps(dados, ensure_ascii=False) + "\n"

    try:
        for tipo, valor in agente.responder(historico):
            if tipo != "fim":
                yield linha(**{tipo: valor})
                continue
            conversa = _gravar(utilizador, conversa, pergunta, valor)
            yield linha(
                html=render_to_string("assistente/_resposta.html",
                                      {"html": para_html(valor.texto), "fontes": valor.fontes}),
                conversa=str(conversa.id), endereco=reverse("assistente:conversa", args=[conversa.id]),
            )
    except agente.ErroAssistente as e:
        yield linha(erro=str(e))
    except Exception:
        registo.exception("Falha no assistente")
        yield linha(erro="Algo correu mal. O detalhe está na janela preta da plataforma.")


@transaction.atomic
def _gravar(utilizador, conversa, pergunta, resposta):
    if conversa is None:
        titulo = " ".join(pergunta.split())
        conversa = Conversa(utilizador=utilizador, titulo=titulo if len(titulo) <= 80 else titulo[:79] + "…")
    conversa.save()
    Mensagem.objects.create(conversa=conversa, papel=PapelMensagem.PESSOA, texto=pergunta)
    Mensagem.objects.create(conversa=conversa, papel=PapelMensagem.ASSISTENTE, texto=resposta.texto,
                            fontes=resposta.fontes)
    return conversa


@require_POST
def apagar(request, conversa_id):
    get_object_or_404(Conversa, id=conversa_id, utilizador=request.user).delete()
    messages.success(request, "Conversa apagada.")
    return redirect("assistente:nova")
