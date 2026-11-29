from django.urls import path

from apps.catalog.views import (
    CatalogObjectDetailView,
    CatalogObjectListCreateView,
    CategoryListCreateView,
)

urlpatterns = [
    path("categories/", CategoryListCreateView.as_view(), name="catalog-categories"),
    path("objects/", CatalogObjectListCreateView.as_view(), name="catalog-objects"),
    path("objects/<int:object_id>/", CatalogObjectDetailView.as_view(), name="catalog-object-detail"),
]
