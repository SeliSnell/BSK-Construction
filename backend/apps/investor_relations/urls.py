from rest_framework.routers import DefaultRouter

from django.urls import path

from .views import (
    InvestorAccessView,
    InvestorAccountManagementView,
    InvestorDevelopmentListView,
    InvestorDocumentDisclosureViewSet,
    InvestorMilestoneDisclosureViewSet,
    InvestorPublishedAnnouncementListView,
    InvestorProjectDetailView,
    InvestorProjectListView,
    InvestorProjectMilestoneExportView,
    InvestorAudienceGroupViewSet,
    InvestorPublishedUpdateListView,
    InvestorRelationshipGrantViewSet,
    InvestorRelationshipViewSet,
    InvestorUpdateApproverAssignmentViewSet,
    InvestorUpdateNotificationListView,
    InvestorUpdateNotificationReadView,
    InvestorUpdateViewSet,
)


router = DefaultRouter()
router.register("relationships", InvestorRelationshipViewSet, basename="investor-relationship")
router.register("grants", InvestorRelationshipGrantViewSet, basename="investor-relationship-grant")
router.register(
    "management/audience-groups",
    InvestorAudienceGroupViewSet,
    basename="investor-audience-group",
)
router.register(
    "management/approver-assignments",
    InvestorUpdateApproverAssignmentViewSet,
    basename="investor-update-approver-assignment",
)
router.register(
    "management/updates",
    InvestorUpdateViewSet,
    basename="investor-update",
)
router.register(
    "management/milestone-disclosures",
    InvestorMilestoneDisclosureViewSet,
    basename="investor-milestone-disclosure",
)
router.register(
    "management/document-disclosures",
    InvestorDocumentDisclosureViewSet,
    basename="investor-document-disclosure",
)

urlpatterns = [
    path("access/", InvestorAccessView.as_view(), name="investor-access"),
    path(
        "management/accounts/",
        InvestorAccountManagementView.as_view(),
        name="investor-accounts",
    ),
    path("updates/", InvestorPublishedUpdateListView.as_view(), name="investor-updates"),
    path(
        "announcements/",
        InvestorPublishedAnnouncementListView.as_view(),
        name="investor-announcements",
    ),
    path(
        "announcements/<uuid:update_id>/",
        InvestorPublishedAnnouncementListView.as_view(),
        name="investor-announcement-detail",
    ),
    path(
        "updates/<uuid:update_id>/",
        InvestorPublishedUpdateListView.as_view(),
        name="investor-update-detail",
    ),
    path(
        "notifications/",
        InvestorUpdateNotificationListView.as_view(),
        name="investor-update-notifications",
    ),
    path(
        "notifications/<uuid:notification_id>/read/",
        InvestorUpdateNotificationReadView.as_view(),
        name="investor-update-notification-read",
    ),
    path("developments/", InvestorDevelopmentListView.as_view(), name="investor-developments"),
    path("projects/", InvestorProjectListView.as_view(), name="investor-projects"),
    path(
        "projects/<uuid:project_id>/",
        InvestorProjectDetailView.as_view(),
        name="investor-project-detail",
    ),
    path(
        "projects/<uuid:project_id>/milestones/export/",
        InvestorProjectMilestoneExportView.as_view(),
        name="investor-project-milestone-export",
    ),
] + router.urls
