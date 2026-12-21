from django.urls import path

from . import views

urlpatterns = [
    path("", views.pagina, name="cronograma"),
    path("importar/", views.importar, name="importar_cronograma"),
]
