from rest_framework.routers import DefaultRouter

from .views import (
    ContractorViewSet,
    DevelopmentPhaseViewSet,
    DevelopmentViewSet,
    MilestoneViewSet,
    ProjectCategoryViewSet,
    ProjectContractorViewSet,
    ProjectViewSet,
    ProjectTeamMemberViewSet,
    SiteViewSet,
    TaskDependencyViewSet,
    TaskViewSet,
    WorkPackageViewSet,
)


router = DefaultRouter()
router.register("developments", DevelopmentViewSet, basename="development")
router.register("phases", DevelopmentPhaseViewSet, basename="development-phase")
router.register("categories", ProjectCategoryViewSet, basename="project-category")
router.register("sites", SiteViewSet, basename="site")
router.register("work-packages", WorkPackageViewSet, basename="work-package")
router.register("tasks", TaskViewSet, basename="task")
router.register("task-dependencies", TaskDependencyViewSet, basename="task-dependency")
router.register("milestones", MilestoneViewSet, basename="milestone")
router.register("team-members", ProjectTeamMemberViewSet, basename="project-team-member")
router.register("contractors", ContractorViewSet, basename="contractor")
router.register("contractor-assignments", ProjectContractorViewSet, basename="project-contractor")
router.register("", ProjectViewSet, basename="project")

urlpatterns = router.urls
