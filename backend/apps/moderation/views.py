from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsModeratorOrAdmin, IsNotBlocked
from apps.accounts.serializers import UserSerializer
from apps.moderation.repositories import DjangoComplaintRepository, DjangoUserBlocker
from apps.moderation.serializers import (
    ComplaintCreateSerializer,
    ComplaintResolveSerializer,
    ComplaintSerializer,
    UserBlockSerializer,
)
from apps.moderation.services import (
    ModerationError,
    ModerationNotFoundError,
    ModerationService,
)
from apps.reviews.repositories import DjangoReviewRepository
from apps.reviews.views import get_review_service


def _get_moderation_service() -> ModerationService:
    return ModerationService(
        complaints=DjangoComplaintRepository(),
        user_blocker=DjangoUserBlocker(),
        review_service=get_review_service(),
    )


class ComplaintListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [IsAuthenticated(), IsModeratorOrAdmin()]
        return [IsAuthenticated(), IsNotBlocked()]

    def get(self, request):
        status_filter = request.query_params.get("status")
        complaints = _get_moderation_service().list_complaints(status_filter=status_filter)
        return Response(ComplaintSerializer(complaints, many=True).data)

    def post(self, request):
        serializer = ComplaintCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        review_id = serializer.validated_data["review_id"]
        if DjangoReviewRepository().get_by_id(review_id) is None:
            return Response({"detail": "Відгук не знайдено."}, status=status.HTTP_404_NOT_FOUND)

        try:
            complaint = _get_moderation_service().create_complaint(
                review_id=review_id,
                reporter_id=request.user.id,
                reason=serializer.validated_data["reason"],
            )
        except ModerationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(ComplaintSerializer(complaint).data, status=status.HTTP_201_CREATED)


class ComplaintResolveView(APIView):
    permission_classes = [IsAuthenticated, IsModeratorOrAdmin]

    def post(self, request, complaint_id: int):
        serializer = ComplaintResolveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            complaint = _get_moderation_service().resolve_complaint(
                complaint_id=complaint_id,
                moderator_id=request.user.id,
                action=serializer.validated_data["action"],
            )
        except ModerationNotFoundError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_404_NOT_FOUND)
        except ModerationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(ComplaintSerializer(complaint).data)


class UserBlockView(APIView):
    permission_classes = [IsAuthenticated, IsModeratorOrAdmin]

    def post(self, request, user_id: int):
        serializer = UserBlockSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            user = _get_moderation_service().set_user_blocked(
                target_user_id=user_id,
                moderator_id=request.user.id,
                is_blocked=serializer.validated_data["is_blocked"],
            )
        except ModerationNotFoundError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_404_NOT_FOUND)
        except ModerationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(UserSerializer(user).data)
