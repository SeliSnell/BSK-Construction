from apps.projects.models import Project


DEMO_ORGANIZATION_CODE = "bsk-city-demo"
SYNTHETIC_DEMO_NOTICE = (
    "Synthetic demo data: fictional visualization records, not verified BSK City operating data."
)


def demo_data_label(project_ids):
    contains_demo_records = Project.objects.filter(
        pk__in=project_ids,
        organization__code=DEMO_ORGANIZATION_CODE,
    ).exists()
    return {
        "contains_synthetic_demo_data": contains_demo_records,
        "data_notice": SYNTHETIC_DEMO_NOTICE if contains_demo_records else None,
    }
