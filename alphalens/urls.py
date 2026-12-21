from django.urls import path
from . import views

urlpatterns = [
    path("", views.dashboard),
    path("api/research/", views.analyze),
    path("api/market-data/", views.fetch_dataset),
    path("api/suggestions/", views.suggestions),
]
