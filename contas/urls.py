from django.urls import path

from . import views

urlpatterns = [
    path("entrar/", views.entrar, name="entrar"),
    path("registar/", views.registar, name="registar"),
    path("sair/", views.sair, name="sair"),
    path("convite/<str:token>/", views.aceitar_convite, name="aceitar_convite"),
    path("organizacao/", views.organizacao, name="organizacao"),
    path("organizacao/convites/<uuid:convite_id>/revogar/", views.revogar_convite, name="revogar_convite"),
    path("organizacao/pessoas/<uuid:utilizador_id>/papel/", views.mudar_papel, name="mudar_papel"),
    path("organizacao/pessoas/<uuid:utilizador_id>/ativo/", views.alternar_ativo, name="alternar_ativo"),
]
