from rest_framework import serializers

from apps.moderation.models import Complaint


class ComplaintSerializer(serializers.ModelSerializer):
    reporter_username = serializers.CharField(source="reporter.username", read_only=True)
    review_text = serializers.CharField(source="review.text", read_only=True)
    review_rating = serializers.IntegerField(source="review.rating", read_only=True)
    review_status = serializers.CharField(source="review.status", read_only=True)
    review_author_id = serializers.IntegerField(source="review.author_id", read_only=True)
    review_author_username = serializers.CharField(source="review.author.username", read_only=True)
    review_author_is_blocked = serializers.BooleanField(source="review.author.is_blocked", read_only=True)
    object_id = serializers.IntegerField(source="review.catalog_object_id", read_only=True)
    object_name = serializers.CharField(source="review.catalog_object.name", read_only=True)
    resolved_by_username = serializers.CharField(source="resolved_by.username", read_only=True, default=None)

    class Meta:
        model = Complaint
        fields = (
            "id",
            "review_id",
            "review_text",
            "review_rating",
            "review_status",
            "review_author_id",
            "review_author_username",
            "review_author_is_blocked",
            "object_id",
            "object_name",
            "reporter_id",
            "reporter_username",
            "reason",
            "status",
            "resolved_by_username",
            "created_at",
            "resolved_at",
        )


class ComplaintCreateSerializer(serializers.Serializer):
    review_id = serializers.IntegerField()
    reason = serializers.CharField(min_length=3, max_length=1000)


class ComplaintResolveSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=["HIDE_REVIEW", "REJECT"])


class UserBlockSerializer(serializers.Serializer):
    is_blocked = serializers.BooleanField(default=True)
