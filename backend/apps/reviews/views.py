from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsNotBlocked
from apps.catalog.repositories import DjangoCatalogObjectRepository, DjangoRatingUpdater
from apps.reviews.repositories import DjangoReviewRepository
from apps.reviews.serializers import ReviewCreateUpdateSerializer, ReviewSerializer
from apps.reviews.services import (
    DuplicateReviewError,
    ReviewError,
    ReviewNotFoundError,
    ReviewPermissionError,
    ReviewService,
)


def get_review_service() -> ReviewService:
    return ReviewService(
        reviews=DjangoReviewRepository(),
        updater=DjangoRatingUpdater(),
    )


class ObjectReviewListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated(), IsNotBlocked()]
        return [AllowAny()]

    def get(self, request, object_id: int):
        if DjangoCatalogObjectRepository().get_by_id(object_id) is None:
            return Response({"detail": "Об'єкт не знайдено."}, status=status.HTTP_404_NOT_FOUND)
        reviews = get_review_service().list_for_object(object_id)
        return Response(ReviewSerializer(reviews, many=True).data)

    def post(self, request, object_id: int):
        if DjangoCatalogObjectRepository().get_by_id(object_id) is None:
            return Response({"detail": "Об'єкт не знайдено."}, status=status.HTTP_404_NOT_FOUND)

        serializer = ReviewCreateUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            review = get_review_service().create(
                author_id=request.user.id,
                object_id=object_id,
                rating=serializer.validated_data["rating"],
                text=serializer.validated_data["text"],
            )
        except DuplicateReviewError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_409_CONFLICT)
        except ReviewError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(ReviewSerializer(review).data, status=status.HTTP_201_CREATED)


class ReviewDetailView(APIView):
    permission_classes = [IsAuthenticated, IsNotBlocked]

    def patch(self, request, review_id: int):
        serializer = ReviewCreateUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            review = get_review_service().update(
                user_id=request.user.id,
                review_id=review_id,
                rating=serializer.validated_data["rating"],
                text=serializer.validated_data["text"],
            )
        except ReviewNotFoundError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_404_NOT_FOUND)
        except ReviewPermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except ReviewError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(ReviewSerializer(review).data)

    def delete(self, request, review_id: int):
        try:
            get_review_service().delete(
                user_id=request.user.id,
                review_id=review_id,
                is_moderator=request.user.is_moderator_or_admin,
            )
        except ReviewNotFoundError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_404_NOT_FOUND)
        except ReviewPermissionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)

        return Response(status=status.HTTP_204_NO_CONTENT)
