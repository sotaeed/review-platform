from django.urls import path

from apps.reviews.views import ObjectReviewListCreateView, ReviewDetailView

urlpatterns = [
    path("object/<int:object_id>/", ObjectReviewListCreateView.as_view(), name="object-reviews"),
    path("<int:review_id>/", ReviewDetailView.as_view(), name="review-detail"),
]
