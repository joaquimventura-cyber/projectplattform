from django.urls import path

from . import views

app_name = "assistente"
urlpatterns = [
    path("", views.pagina, name="nova"),
    path("perguntar/", views.perguntar, name="perguntar"),
    path("<uuid:conversa_id>/", views.pagina, name="conversa"),
    path("<uuid:conversa_id>/apagar/", views.apagar, name="apagar"),
]
