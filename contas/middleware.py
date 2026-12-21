from django.http import HttpResponse
from django.shortcuts import redirect
from django.urls import reverse

ABERTAS = ("/entrar/", "/registar/", "/convite/", "/static/")


class ExigirSessao:
    """Todas as páginas pedem sessão, excepto entrar, registar, aceitar convite e ficheiros estáticos."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not request.user.is_authenticated and not request.path.startswith(ABERTAS):
            destino = reverse("entrar")
            if request.method == "GET" and request.path != "/":
                destino += f"?seguinte={request.path}"
            if request.headers.get("HX-Request"):
                resposta = HttpResponse(status=204)
                resposta["HX-Redirect"] = destino
                return resposta
            return redirect(destino)
        return self.get_response(request)
