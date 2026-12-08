from django.urls import path
from .management_reports import ManagementReportView, ReportFilterOptionsView
from .views import ExecutiveSummaryView

urlpatterns = [
    path("executive-summary/", ExecutiveSummaryView.as_view(), name="executive-summary"),
    path("filter-options/", ReportFilterOptionsView.as_view(), name="report-filter-options"),
    path("<str:report_type>/", ManagementReportView.as_view(), name="management-report"),
]
