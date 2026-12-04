from django.db import migrations


PROJECT_CATEGORIES = (
    ("infrastructure", "Infrastructure"),
    ("road-construction", "Road construction"),
    ("residential-construction", "Residential construction"),
    ("commercial-construction", "Commercial construction"),
    ("utilities", "Utilities"),
    ("landscaping", "Landscaping"),
    ("site-development", "Site development"),
    ("other-development-works", "Other development works"),
)


def seed_project_categories(apps, schema_editor):
    database = schema_editor.connection.alias
    Organization = apps.get_model("organizations", "Organization")
    ProjectCategory = apps.get_model("projects", "ProjectCategory")

    for organization in Organization.objects.using(database).filter(is_active=True):
        for code, name in PROJECT_CATEGORIES:
            ProjectCategory.objects.using(database).get_or_create(
                organization=organization,
                code=code,
                defaults={"name": name},
            )


class Migration(migrations.Migration):
    dependencies = [
        ("organizations", "0001_initial"),
        ("projects", "0002_projectcategory_project_and_more"),
    ]

    operations = [
        migrations.RunPython(seed_project_categories, migrations.RunPython.noop),
    ]
