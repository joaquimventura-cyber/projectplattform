from django.urls import include, path

from . import views

app_name = "projetos"
urlpatterns = [
    path("", views.lista, name="lista"),
    path("novo/", views.novo, name="novo"),
    path("<uuid:projeto_id>/", views.detalhe, name="detalhe"),
    path("<uuid:projeto_id>/membros/", views.adicionar_membro, name="adicionar_membro"),
    path("<uuid:projeto_id>/membros/<uuid:membro_id>/remover/", views.remover_membro, name="remover_membro"),
    path("<uuid:projeto_id>/cronograma/", include("cronograma.urls")),
]
