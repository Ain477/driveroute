"""URL routes for the fuel app: index, map, API endpoints and docs."""

from django.urls import path

from fuel import views

urlpatterns = [
    path('', views.index_page, name='index'),
    path('api/route/', views.route_view, name='route'),
    path('map/', views.map_page, name='map'),
    path('api/openapi.json', views.openapi_json, name='openapi'),
    path('api/docs/', views.docs_page, name='docs'),
    path('api/places/', views.places_view, name='places'),
]
