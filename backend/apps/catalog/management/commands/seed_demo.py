from django.core.management.base import BaseCommand

from apps.accounts.models import User, UserRole
from apps.catalog.models import CatalogObject, Category


class Command(BaseCommand):
    help = "Заповнює БД базовими категоріями, тестовими об'єктами каталогу та демо-модератором."

    def handle(self, *args, **options):
        categories_data = [
            ("Заклади", "places"),
            ("Товари", "products"),
            ("Послуги", "services"),
            ("Навчальні курси", "courses"),
        ]
        categories = {}
        for name, slug in categories_data:
            cat, _ = Category.objects.get_or_create(slug=slug, defaults={"name": name})
            categories[slug] = cat

        moderator, created = User.objects.get_or_create(
            username="moderator",
            defaults={
                "email": "moderator@review-platform.local",
                "role": UserRole.MODERATOR,
                "is_staff": True,
            },
        )
        if created:
            moderator.set_password("mod123456")
            moderator.save()

        objects_data = [
            (
                "Кав'ярня «Політехніка»",
                "Затишна кав'ярня біля кампусу КПІ зі спешелті-кавою, швидким Wi-Fi та місцями для роботи.",
                "places",
                "м. Київ, пр-т Берестейський, 37",
            ),
            (
                "Курс «Архітектура програмних систем»",
                "Практичний навчальний курс із проєктування модульних веб-додатків, SOLID та REST API.",
                "courses",
                "https://kpi.ua",
            ),
            (
                "Механічна клавіатура KeyPro 75",
                "Компактна бездротова механічна клавіатура з тихими перемикачами та підсвіткою.",
                "products",
                "Україна, інтернет-магазини",
            ),
            (
                "Сервіс ремонту ноутбуків «FixLab»",
                "Діагностика, чистка систем охолодження та заміна комплектуючих протягом 1–2 днів.",
                "services",
                "м. Київ, вул. Політехнічна, 14",
            ),
        ]

        for name, description, cat_slug, location_or_url in objects_data:
            CatalogObject.objects.get_or_create(
                name=name,
                defaults={
                    "description": description,
                    "category": categories[cat_slug],
                    "location_or_url": location_or_url,
                    "created_by": moderator,
                },
            )

        self.stdout.write(
            self.style.SUCCESS(
                "Демо-дані готові! Категорії, 4 об'єкти та модератор (moderator / mod123456) створені."
            )
        )
