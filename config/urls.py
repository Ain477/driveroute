"""Root URL configuration. All app routes are delegated to the fuel app."""

from django.urls import include, path

urlpatterns = [
    path('', include('fuel.urls')),
]
