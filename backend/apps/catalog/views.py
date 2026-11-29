from django.db import IntegrityError
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsModeratorOrAdmin, IsNotBlocked
from apps.catalog.repositories import DjangoCatalogObjectRepository, DjangoCategoryRepository
from apps.catalog.serializers import (
    CatalogObjectCreateSerializer,
    CatalogObjectSerializer,
    CatalogObjectUpdateSerializer,
    CategoryCreateSerializer,
    CategorySerializer,
)
from apps.catalog.services import CatalogError, CatalogNotFoundError, CatalogService


def _get_catalog_service() -> CatalogService:
    return CatalogService(
        categories=DjangoCategoryRepository(),
        objects=DjangoCatalogObjectRepository(),
    )


class CategoryListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated(), IsModeratorOrAdmin()]
        return [AllowAny()]

    def get(self, request):
        categories = _get_catalog_service().list_categories()
        return Response(CategorySerializer(categories, many=True).data)

    def post(self, request):
        serializer = CategoryCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            category = _get_catalog_service().create_category(
                name=serializer.validated_data["name"],
                slug=serializer.validated_data.get("slug") or None,
            )
        except (CatalogError, IntegrityError) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(CategorySerializer(category).data, status=status.HTTP_201_CREATED)


class CatalogObjectListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated(), IsNotBlocked()]
        return [AllowAny()]

    def get(self, request):
        items = _get_catalog_service().list_objects(
            query=request.query_params.get("search"),
            category=request.query_params.get("category"),
            ordering=request.query_params.get("ordering"),
        )
        return Response(CatalogObjectSerializer(items, many=True).data)

    def post(self, request):
        serializer = CatalogObjectCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            item = _get_catalog_service().create_object(
                created_by_id=request.user.id,
                **serializer.validated_data,
            )
        except CatalogNotFoundError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_404_NOT_FOUND)
        except CatalogError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(CatalogObjectSerializer(item).data, status=status.HTTP_201_CREATED)


class CatalogObjectDetailView(APIView):
    def get_permissions(self):
        if self.request.method in ("PATCH", "DELETE"):
            return [IsAuthenticated(), IsModeratorOrAdmin()]
        return [AllowAny()]

    def get(self, request, object_id: int):
        try:
            item = _get_catalog_service().get_object(object_id)
        except CatalogNotFoundError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_404_NOT_FOUND)
        return Response(CatalogObjectSerializer(item).data)

    def patch(self, request, object_id: int):
        serializer = CatalogObjectUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            item = _get_catalog_service().update_object(object_id, **serializer.validated_data)
        except CatalogNotFoundError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_404_NOT_FOUND)
        return Response(CatalogObjectSerializer(item).data)

    def delete(self, request, object_id: int):
        try:
            _get_catalog_service().delete_object(object_id)
        except CatalogNotFoundError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_404_NOT_FOUND)
        return Response(status=status.HTTP_204_NO_CONTENT)
