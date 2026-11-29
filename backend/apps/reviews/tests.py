from django.urls import reverse
from rest_framework.test import APITestCase

from apps.accounts.models import User, UserRole
from apps.catalog.models import CatalogObject, Category


class PlatformIntegrationTests(APITestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Заклади", slug="places")
        self.catalog_object = CatalogObject.objects.create(
            name="Тестова кав'ярня",
            description="Опис кав'ярні",
            category=self.category,
        )
        self.moderator = User.objects.create_user(
            username="mod_test",
            email="mod@test.local",
            password="password123",
            role=UserRole.MODERATOR,
        )

    def _auth_headers(self, username: str, password: str) -> dict[str, str]:
        resp = self.client.post(
            reverse("accounts-login"),
            {"username": username, "password": password},
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        return {"HTTP_AUTHORIZATION": f"Bearer {resp.data['access']}"}

    def test_health_register_review_rating_and_moderation_flow(self):
        # 1. Health check
        health = self.client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.data["status"], "ok")

        # 2. Register regular user
        reg = self.client.post(
            reverse("accounts-register"),
            {"username": "student1", "email": "student1@kpi.ua", "password": "secret123"},
            format="json",
        )
        self.assertEqual(reg.status_code, 201)
        user_id = reg.data["user"]["id"]
        user_headers = {"HTTP_AUTHORIZATION": f"Bearer {reg.data['access']}"}

        # 3. Create review & check object rating recalculated
        rev = self.client.post(
            reverse("object-reviews", kwargs={"object_id": self.catalog_object.id}),
            {"rating": 5, "text": "Дуже смачна кава!"},
            format="json",
            **user_headers,
        )
        self.assertEqual(rev.status_code, 201)
        review_id = rev.data["id"]

        obj_resp = self.client.get(
            reverse("catalog-object-detail", kwargs={"object_id": self.catalog_object.id})
        )
        self.assertEqual(obj_resp.data["average_rating"], 5.0)
        self.assertEqual(obj_resp.data["reviews_count"], 1)

        # 4. File complaint on review
        comp = self.client.post(
            reverse("moderation-complaints"),
            {"review_id": review_id, "reason": "Підозра на спам"},
            format="json",
            **user_headers,
        )
        self.assertEqual(comp.status_code, 201)
        complaint_id = comp.data["id"]

        # 5. Moderator resolves complaint -> review hidden & rating reset to 0
        mod_headers = self._auth_headers("mod_test", "password123")
        resolved = self.client.post(
            reverse("moderation-complaint-resolve", kwargs={"complaint_id": complaint_id}),
            {"action": "HIDE_REVIEW"},
            format="json",
            **mod_headers,
        )
        self.assertEqual(resolved.status_code, 200)
        self.assertEqual(resolved.data["status"], "RESOLVED")

        obj_after = self.client.get(
            reverse("catalog-object-detail", kwargs={"object_id": self.catalog_object.id})
        )
        self.assertEqual(obj_after.data["average_rating"], 0.0)
        self.assertEqual(obj_after.data["reviews_count"], 0)

        # 6. Moderator blocks user -> blocked user cannot create reviews
        blk = self.client.post(
            reverse("moderation-user-block", kwargs={"user_id": user_id}),
            {"is_blocked": True},
            format="json",
            **mod_headers,
        )
        self.assertEqual(blk.status_code, 200)
        self.assertTrue(blk.data["is_blocked"])

        denied = self.client.post(
            reverse("object-reviews", kwargs={"object_id": self.catalog_object.id}),
            {"rating": 4, "text": "Спроба після блокування"},
            format="json",
            **user_headers,
        )
        self.assertEqual(denied.status_code, 403)
