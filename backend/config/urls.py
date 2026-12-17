from django.contrib import admin
from django.urls import include, path

from config.health import readiness


urlpatterns = [
    path("health/", readiness, name="readiness"),
    path("admin/", admin.site.urls),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/projects/", include("apps.projects.urls")),
    path("api/site/", include("apps.site_operations.urls")),
    path("api/workforce/", include("apps.workforce.urls")),
    path("api/contractors/", include("apps.contractors.urls")),
    path("api/procurement/", include("apps.procurement.urls")),
    path("api/inventory/", include("apps.inventory.urls")),
    path("api/finance/", include("apps.finance.urls")),
    path("api/issues/", include("apps.issues.urls")),
    path("api/quality/", include("apps.quality.urls")),
    path("api/documents/", include("apps.documents.urls")),
    path("api/reports/", include("apps.reporting.urls")),
    path("api/investor-relations/", include("apps.investor_relations.urls")),
]
