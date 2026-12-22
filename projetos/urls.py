from django.urls import include, path

from cronograma import views_planeamento as plan

from . import views

app_name = "projetos"
urlpatterns = [
    path("", views.lista, name="lista"),
    path("novo/", views.novo, name="novo"),
    path("<uuid:projeto_id>/", views.detalhe, name="detalhe"),
    path("<uuid:projeto_id>/membros/", views.adicionar_membro, name="adicionar_membro"),
    path("<uuid:projeto_id>/membros/<uuid:membro_id>/remover/", views.remover_membro, name="remover_membro"),
    path("<uuid:projeto_id>/cronograma/", include("cronograma.urls")),
    path("<uuid:projeto_id>/eap/", plan.eap, name="eap"),
    path("<uuid:projeto_id>/eap/importar/", plan.importar_dicionario, name="importar_dicionario"),
    path("<uuid:projeto_id>/eap/<uuid:atividade_id>/", plan.dicionario, name="dicionario"),
    path("<uuid:projeto_id>/custos/", plan.custos, name="custos"),
    path("<uuid:projeto_id>/custos/importar/", plan.importar_custos, name="importar_custos"),
    path("<uuid:projeto_id>/linha-de-base/", plan.linha_base, name="linha_base"),
    path("<uuid:projeto_id>/evm/", plan.evm, name="evm"),
    path("<uuid:projeto_id>/painel/", plan.painel, name="painel"),
    path("<uuid:projeto_id>/dashboard/", plan.dashboard, name="dashboard"),
    path("<uuid:projeto_id>/exportar.xlsx", plan.exportar_excel, name="exportar_excel"),
]
