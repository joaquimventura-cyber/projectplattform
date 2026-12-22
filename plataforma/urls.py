from django.shortcuts import redirect
from django.urls import include, path

urlpatterns = [
    path("", lambda request: redirect("projetos:lista")),
    path("", include("contas.urls")),
    path("projetos/", include("projetos.urls")),
    path("assistente/", include("assistente.urls")),
]
