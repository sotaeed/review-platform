from django.urls import path

from apps.moderation.views import (
    ComplaintListCreateView,
    ComplaintResolveView,
    UserBlockView,
)

urlpatterns = [
    path("complaints/", ComplaintListCreateView.as_view(), name="moderation-complaints"),
    path("complaints/<int:complaint_id>/resolve/", ComplaintResolveView.as_view(), name="moderation-complaint-resolve"),
    path("users/<int:user_id>/block/", UserBlockView.as_view(), name="moderation-user-block"),
]
