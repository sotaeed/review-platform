from rest_framework import serializers


class ReviewSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    author_id = serializers.IntegerField(read_only=True)
    author_username = serializers.CharField(read_only=True)
    object_id = serializers.IntegerField(read_only=True)
    rating = serializers.IntegerField(min_value=1, max_value=5)
    text = serializers.CharField(min_length=1, max_length=2000)
    status = serializers.SerializerMethodField()
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)

    def get_status(self, obj) -> str:
        return obj.status.value if hasattr(obj.status, "value") else str(obj.status)


class ReviewCreateUpdateSerializer(serializers.Serializer):
    rating = serializers.IntegerField(min_value=1, max_value=5)
    text = serializers.CharField(min_length=1, max_length=2000)
