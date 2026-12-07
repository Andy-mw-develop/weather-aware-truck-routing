from django.urls import path

from .views import HealthView, RoutesView

urlpatterns = [
    path("health/", HealthView.as_view()),
    path("routes/", RoutesView.as_view()),
]
