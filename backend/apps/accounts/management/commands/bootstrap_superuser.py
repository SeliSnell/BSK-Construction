import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Create the initial Django superuser from deployment environment variables."

    def handle(self, *args, **options):
        values = {
            "username": os.environ.get("DJANGO_SUPERUSER_USERNAME", "").strip(),
            "email": os.environ.get("DJANGO_SUPERUSER_EMAIL", "").strip(),
            "password": os.environ.get("DJANGO_SUPERUSER_PASSWORD", ""),
        }
        provided = {key for key, value in values.items() if value}
        if not provided:
            self.stdout.write("Superuser bootstrap skipped; no bootstrap credentials were supplied.")
            return
        if provided != set(values):
            missing = ", ".join(sorted(set(values) - provided))
            raise CommandError(f"Set all bootstrap credentials; missing: {missing}.")

        user_model = get_user_model()
        identity_field = user_model.USERNAME_FIELD
        existing = user_model._default_manager.filter(**{identity_field: values["username"]}).first()
        if existing:
            if not existing.is_superuser:
                raise CommandError(
                    f"A non-superuser already uses the bootstrap {identity_field}; "
                    "choose a different bootstrap username."
                )
            self.stdout.write("Bootstrap superuser already exists; leaving its password unchanged.")
            return

        create_values = {identity_field: values["username"], "password": values["password"]}
        if any(field.name == "email" for field in user_model._meta.fields):
            create_values["email"] = values["email"]
        user_model._default_manager.db_manager().create_superuser(**create_values)
        self.stdout.write(self.style.SUCCESS("Bootstrap superuser created."))
