from django.urls import path

from . import views

app_name = "localizacao"

urlpatterns = [
    path("", views.PermanenciasView.as_view(), name="permanencias"),
    path("gastos/", views.GastosView.as_view(), name="gastos"),
]
