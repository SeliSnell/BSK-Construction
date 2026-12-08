from django.contrib import admin
from django.urls import include, path


urlpatterns = [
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
]
