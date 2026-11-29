from django.db import connection
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response


@api_view(["GET"])
@permission_classes([AllowAny])
def health_check(request):
    connection.ensure_connection()
    engine = connection.settings_dict.get("ENGINE", "")
    db_type = "postgresql" if "postgresql" in engine else "sqlite"
    return Response({"status": "ok", "database": db_type})
