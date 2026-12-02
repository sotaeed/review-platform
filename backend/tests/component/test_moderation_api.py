import pytest
from django.urls import reverse

from apps.accounts.models import User
from apps.moderation.models import Complaint, ComplaintStatus
from apps.reviews.entities import ReviewStatus
from apps.reviews.models import Review


pytestmark = [pytest.mark.component, pytest.mark.django_db]


def test_create_and_list_complaints_permissions_json_and_validation(
    api_client, auth_client, regular_user, other_user, blocked_user, moderator_user, sample_object
):
    review = Review.objects.create(
        author=other_user,
        catalog_object=sample_object,
        rating=1,
        text="Рекламний спам",
    )
    complaints_url = reverse("moderation-complaints")

    # Анонімний -> 401
    assert (
        api_client.post(complaints_url, {"review_id": review.id, "reason": "Спам"}, format="json").status_code
        == 401
    )
    assert api_client.get(complaints_url).status_code == 401

    # Заблокований користувач не може скаржитися -> 403
    assert (
        auth_client(blocked_user)
        .post(complaints_url, {"review_id": review.id, "reason": "Спам"}, format="json")
        .status_code
        == 403
    )

    user_client = auth_client(regular_user)
    # Звичайний користувач не має доступу до черги скарг -> 403
    assert user_client.get(complaints_url).status_code == 403

    # Неіснуючий відгук -> 404
    assert (
        user_client.post(complaints_url, {"review_id": 99999, "reason": "Спам"}, format="json").status_code
        == 404
    )

    # Занадто коротка причина -> 400
    assert (
        user_client.post(complaints_url, {"review_id": review.id, "reason": "ab"}, format="json").status_code
        == 400
    )

    # Успішне подання скарги -> 201 та збереження в БД
    created = user_client.post(
        complaints_url,
        {"review_id": review.id, "reason": "Підозра на спам та рекламу"},
        format="json",
    )
    assert created.status_code == 201
    expected_keys = {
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
    }
    assert set(created.data.keys()) == expected_keys
    assert created.data["status"] == ComplaintStatus.PENDING
    assert created.data["resolved_by_username"] is None
    assert created.data["resolved_at"] is None

    db_complaint = Complaint.objects.get(id=created.data["id"])
    assert db_complaint.status == ComplaintStatus.PENDING
    assert f"Complaint #{db_complaint.id}" in str(db_complaint)

    # Повторна активна скарга від того ж автора -> 400
    dup = user_client.post(
        complaints_url,
        {"review_id": review.id, "reason": "Повторна скарга"},
        format="json",
    )
    assert dup.status_code == 400

    # Модератор переглядає чергу скарг з фільтром status -> 200
    mod_client = auth_client(moderator_user)
    all_resp = mod_client.get(complaints_url)
    assert all_resp.status_code == 200
    assert len(all_resp.data) == 1

    pending_resp = mod_client.get(complaints_url, {"status": "PENDING"})
    assert pending_resp.status_code == 200
    assert len(pending_resp.data) == 1

    resolved_resp = mod_client.get(complaints_url, {"status": "RESOLVED"})
    assert resolved_resp.status_code == 200
    assert len(resolved_resp.data) == 0


def test_resolve_complaint_hide_review_and_reject_with_rating_recalculation(
    api_client, auth_client, regular_user, other_user, moderator_user, sample_object
):
    # Створюємо 2 відгуки через API, щоб рейтинг був консистентним (5 і 1 -> 3.0)
    r_good = auth_client(regular_user).post(
        reverse("object-reviews", kwargs={"object_id": sample_object.id}),
        {"rating": 5, "text": "Відмінний сервіс"},
        format="json",
    )
    r_spam = auth_client(other_user).post(
        reverse("object-reviews", kwargs={"object_id": sample_object.id}),
        {"rating": 1, "text": "Спам-повідомлення"},
        format="json",
    )
    sample_object.refresh_from_db()
    assert sample_object.average_rating == 3.0
    assert sample_object.reviews_count == 2

    c1 = auth_client(regular_user).post(
        reverse("moderation-complaints"),
        {"review_id": r_spam.data["id"], "reason": "Спам"},
        format="json",
    )
    c2 = auth_client(other_user).post(
        reverse("moderation-complaints"),
        {"review_id": r_good.data["id"], "reason": "Безпідставна скарга"},
        format="json",
    )

    resolve_c1_url = reverse("moderation-complaint-resolve", kwargs={"complaint_id": c1.data["id"]})
    resolve_c2_url = reverse("moderation-complaint-resolve", kwargs={"complaint_id": c2.data["id"]})
    missing_url = reverse("moderation-complaint-resolve", kwargs={"complaint_id": 99999})

    # Доступ: анонім (401), звичайний користувач (403)
    assert api_client.post(resolve_c1_url, {"action": "HIDE_REVIEW"}, format="json").status_code == 401
    assert (
        auth_client(regular_user).post(resolve_c1_url, {"action": "HIDE_REVIEW"}, format="json").status_code
        == 403
    )

    mod_client = auth_client(moderator_user)

    # Невалідна дія -> 400, неіснуюча скарга -> 404
    assert mod_client.post(resolve_c1_url, {"action": "INVALID"}, format="json").status_code == 400
    assert mod_client.post(missing_url, {"action": "REJECT"}, format="json").status_code == 404

    # HIDE_REVIEW -> 200, відгук стає HIDDEN, рейтинг перераховується у 5.0 / 1, аудит збережено
    hide_resp = mod_client.post(resolve_c1_url, {"action": "HIDE_REVIEW"}, format="json")
    assert hide_resp.status_code == 200
    assert hide_resp.data["status"] == ComplaintStatus.RESOLVED
    assert hide_resp.data["review_status"] == ReviewStatus.HIDDEN.value
    assert hide_resp.data["resolved_by_username"] == moderator_user.username
    assert hide_resp.data["resolved_at"] is not None

    sample_object.refresh_from_db()
    assert sample_object.average_rating == 5.0
    assert sample_object.reviews_count == 1
    assert Review.objects.get(id=r_spam.data["id"]).status == ReviewStatus.HIDDEN.value

    # Повторний розгляд вже закритої скарги -> 400
    assert mod_client.post(resolve_c1_url, {"action": "REJECT"}, format="json").status_code == 400

    # REJECT -> 200, відгук лишається VISIBLE, рейтинг не змінюється
    reject_resp = mod_client.post(resolve_c2_url, {"action": "REJECT"}, format="json")
    assert reject_resp.status_code == 200
    assert reject_resp.data["status"] == ComplaintStatus.REJECTED
    assert reject_resp.data["review_status"] == ReviewStatus.VISIBLE.value
    sample_object.refresh_from_db()
    assert sample_object.average_rating == 5.0
    assert sample_object.reviews_count == 1


def test_user_block_and_unblock_workflow_and_errors(
    api_client, auth_client, regular_user, moderator_user, admin_user, sample_object
):
    block_url = reverse("moderation-user-block", kwargs={"user_id": regular_user.id})
    self_block_url = reverse("moderation-user-block", kwargs={"user_id": moderator_user.id})
    missing_url = reverse("moderation-user-block", kwargs={"user_id": 99999})

    # Анонім (401) і звичайний користувач (403)
    assert api_client.post(block_url, {"is_blocked": True}, format="json").status_code == 401
    assert auth_client(regular_user).post(block_url, {"is_blocked": True}, format="json").status_code == 403

    mod_client = auth_client(moderator_user)

    # Самоблокування -> 400, неіснуючий користувач -> 404
    assert mod_client.post(self_block_url, {"is_blocked": True}, format="json").status_code == 400
    assert mod_client.post(missing_url, {"is_blocked": True}, format="json").status_code == 404

    # Блокування користувача -> 200, збереження в БД, заборона на створення відгуку (403)
    blk = mod_client.post(block_url, {"is_blocked": True}, format="json")
    assert blk.status_code == 200
    assert blk.data["is_blocked"] is True
    assert User.objects.get(id=regular_user.id).is_blocked is True

    user_client = auth_client(regular_user)
    denied = user_client.post(
        reverse("object-reviews", kwargs={"object_id": sample_object.id}),
        {"rating": 5, "text": "Спроба після блокування"},
        format="json",
    )
    assert denied.status_code == 403

    # Розблокування адміністратором -> 200, доступ відновлено
    unblk = auth_client(admin_user).post(block_url, {"is_blocked": False}, format="json")
    assert unblk.status_code == 200
    assert unblk.data["is_blocked"] is False
    assert User.objects.get(id=regular_user.id).is_blocked is False

    allowed = user_client.post(
        reverse("object-reviews", kwargs={"object_id": sample_object.id}),
        {"rating": 5, "text": "Після розблокування все працює"},
        format="json",
    )
    assert allowed.status_code == 201
