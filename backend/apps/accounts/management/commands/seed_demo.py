from datetime import date, time, timedelta
from decimal import Decimal
from struct import pack
from zlib import compress, crc32

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Role, RoleAssignment
from apps.contractors.models import Contract, ContractorProgressSubmission
from apps.documents.models import Document, DocumentCategory
from apps.documents.services import create_document_version
from apps.finance.approval_workflow import active_request_for, create_approval_request
from apps.finance.models import (
    ApprovalDefinition,
    BudgetCategory,
    Expense,
    PaymentRequest,
    ProjectBudget,
)
from apps.investor_relations.models import (
    InvestorAudienceGroup,
    InvestorRelationship,
    InvestorRelationshipGrant,
    InvestorUpdate,
    InvestorUpdateApproverAssignment,
)
from apps.inventory.models import Material, MaterialAllocation, StockBalance, StockLocation
from apps.inventory.services import consume_material_allocation, create_material_allocation
from apps.issues.models import Issue, Risk
from apps.organizations.models import Department, Organization
from apps.procurement.models import (
    Delivery,
    GoodsReceivedLine,
    MaterialRequest,
    MaterialRequestLine,
    PurchaseOrder,
    PurchaseOrderLine,
    PurchaseRequest,
    PurchaseRequestLine,
    Supplier,
)
from apps.projects.models import (
    Contractor,
    Development,
    DevelopmentPhase,
    Milestone,
    Project,
    ProjectCategory,
    ProjectContractor,
    ProjectTeamMember,
    Site,
    Task,
    TaskDependency,
    WorkPackage,
)
from apps.quality.models import CorrectiveAction, QualityInspection
from apps.site_operations.models import (
    AttendanceRecord,
    EquipmentCustody,
    EquipmentUsage,
    MaterialConsumption,
    SiteObservation,
    SiteReport,
    SiteReportActivity,
    SiteReportAttachment,
    WorkforceDeployment,
)
from apps.workforce.models import Worker
from config.file_storage import store_uploaded_file


DEMO_PASSWORD = "BSK-Live-Test-2026"


def synthetic_demo_png():
    def chunk(name, data):
        body = name + data
        return pack(">I", len(data)) + body + pack(">I", crc32(body) & 0xFFFFFFFF)

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", compress(b"\x00\x46\x78\xA0"))
        + chunk(b"IEND", b"")
    )


def ensure_site_report_attachment(
    report,
    uploader,
    file_name="north-yard-day1-cleared.png",
    description="North Yard — 50m vegetation cleared, day 1",
):
    attachment = SiteReportAttachment.objects.filter(
        report=report,
        file_name=file_name,
    ).first()
    if attachment is not None and default_storage.exists(attachment.storage_name):
        return attachment

    upload = ContentFile(synthetic_demo_png(), name=file_name)
    storage_name = store_uploaded_file(upload)
    previous_storage_name = attachment.storage_name if attachment else None
    values = {
        "kind": SiteReportAttachment.Kind.PHOTO,
        "file_name": file_name,
        "file_extension": ".png",
        "file_size": upload.size,
        "storage_name": storage_name,
        "description": description,
        "uploaded_by": uploader,
    }
    try:
        if attachment is None:
            attachment = SiteReportAttachment.objects.create(
                report=report,
                **values,
            )
        else:
            for field, value in values.items():
                setattr(attachment, field, value)
            attachment.save(update_fields=tuple(values))
    except Exception:
        default_storage.delete(storage_name)
        raise

    if previous_storage_name and previous_storage_name != storage_name:
        transaction.on_commit(lambda: default_storage.delete(previous_storage_name))
    return attachment


class Command(BaseCommand):
    help = (
        "Seeds realistic BSK City client-demo data aligned with "
        "EVO-UAT-LiveInput.md characters, structure, and workflows."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--password",
            default=DEMO_PASSWORD,
            help="Password for seeded accounts.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        password = options["password"]
        today = timezone.localdate()
        user_model = get_user_model()

        # Ensure system roles/permissions exist even if the database was
        # migrated with --fake or restored without seeded access data.
        call_command("seed_roles")

        organization, _ = Organization.objects.update_or_create(
            code="bsk-city",
            defaults={
                "name": "BSK City",
                "description": (
                    "BSK City construction and development operations — Kpeve, Volta Region"
                ),
                "is_active": True,
            },
        )

        departments = {}
        for code, name in (
            ("projects", "Projects & Engineering"),
            ("building-works", "Building Works"),
            ("utilities", "Utilities & Infrastructure"),
            ("commercial", "Commercial & Mixed-Use"),
        ):
            departments[code], _ = Department.objects.update_or_create(
                organization=organization,
                code=code,
                defaults={"name": name, "is_active": True},
            )

        document_categories = {}
        for code, name, description in (
            ("drawings", "Drawings", "Issued construction drawings and corridor plans."),
            (
                "technical-specifications",
                "Technical Specifications",
                "Engineering specifications and material standards.",
            ),
            (
                "inspection-reports",
                "Inspection Reports",
                "Field quality and safety inspection records.",
            ),
            (
                "site-photographs",
                "Site Photographs",
                "Dated progress photography from active project sites.",
            ),
            (
                "procurement-documents",
                "Procurement Documents",
                "Supplier quotations, purchase orders, and delivery notes.",
            ),
            (
                "financial-documents",
                "Financial Documents",
                "Approved budgets, invoices, and payment records.",
            ),
            (
                "handover-documents",
                "Handover Documents",
                "Completion certificates and project handover packs.",
            ),
        ):
            category, _ = DocumentCategory.objects.update_or_create(
                organization=organization,
                code=code,
                defaults={
                    "name": name,
                    "description": description,
                    "is_active": True,
                },
            )
            document_categories[code] = category

        # Super Administrator (CASE-LI-01) — separate from Executive Management
        platform_admin, _ = user_model.objects.update_or_create(
            username="platform.admin",
            defaults={
                "email": "admin@bskcity.test",
                "first_name": "Platform",
                "last_name": "Admin",
                "is_staff": True,
                "is_superuser": True,
                "is_active": True,
            },
        )
        platform_admin.set_password(password)
        platform_admin.save()

        # Staff characters from EVO-UAT-LiveInput.md (CASE-LI-04, CASE-LI-05)
        users = {}
        for username, email, role_code, first_name, last_name in (
            ("kofi.mensah", "kofi@bskcity.test", "executive-management", "Kofi", "Mensah"),
            ("ama.boateng", "ama@bskcity.test", "project-manager", "Ama", "Boateng"),
            ("kweku.asante", "kweku@bskcity.test", "site-engineer-supervisor", "Kweku", "Asante"),
            ("efua.quaye", "efua@bskcity.test", "procurement-officer", "Efua", "Quaye"),
            ("yaw.darko", "yaw@bskcity.test", "finance-officer", "Yaw", "Darko"),
        ):
            user, _ = user_model.objects.update_or_create(
                username=username,
                defaults={
                    "email": email,
                    "first_name": first_name,
                    "last_name": last_name,
                    "is_staff": False,
                    "is_superuser": False,
                    "is_active": True,
                },
            )
            user.set_password(password)
            user.save()
            role = Role.objects.get(code=role_code)
            RoleAssignment.objects.update_or_create(
                user=user,
                role=role,
                organization=organization,
                project_id=None,
            )
            users[role_code] = user

        # Development & Phases (CASE-LI-09)
        master_dev, _ = Development.objects.update_or_create(
            organization=organization,
            code="bsk-city-dev",
            defaults={
                "name": "BSK City Development",
                "description": (
                    "The BSK City master development — residential, commercial, and infrastructure"
                ),
                "location": "Kpeve, Volta Region, Ghana",
                "is_active": True,
            },
        )

        phase_specs = (
            (
                master_dev,
                "phase-1-infra",
                "Infrastructure Phase",
                "Primary internal road network, drainage, and utility corridors.",
                1,
                "active",
            ),
            (
                master_dev,
                "phase-2-buildings",
                "Building Works Phase",
                "Residential blocks and community commercial facilities.",
                2,
                "planned",
            ),
        )
        phases = {}
        for development, code, name, description, sequence, status in phase_specs:
            phases[code], _ = DevelopmentPhase.objects.update_or_create(
                development=development,
                code=code,
                defaults={
                    "name": name,
                    "description": description,
                    "sequence": sequence,
                    "start_date": today - timedelta(days=90),
                    "end_date": today + timedelta(days=180),
                    "status": status,
                    "is_active": True,
                },
            )

        category_specs = (
            ("road-construction", "Road Construction"),
            ("residential-construction", "Residential Construction"),
            ("commercial-construction", "Commercial Construction"),
            ("utilities", "Utilities & Drainage"),
        )
        categories = {}
        for code, name in category_specs:
            category, _ = ProjectCategory.objects.update_or_create(
                organization=organization,
                code=code,
                defaults={"name": name, "is_active": True},
            )
            categories[code] = category

        # Primary story project RD-001 (CASE-LI-10) plus portfolio context projects
        project_specs = (
            (
                "RD-001",
                "BSK Internal Road Network",
                "road-construction",
                "phase-1-infra",
                "in_progress",
                "high",
                Decimal("480000.00"),
                "Kpeve North Construction Zone",
                "Construction of the internal road network connecting all BSK City zones",
                "Deliver a durable, well-drained internal road network for BSK City",
            ),
            (
                "BLD-001",
                "BSK Residential Block A",
                "residential-construction",
                "phase-2-buildings",
                "in_progress",
                "critical",
                Decimal("920000.00"),
                "Kpeve Residential Precinct",
                "Multi-unit residential block construction in Phase 2",
                "Complete structural frame, MEP rough-ins, and finishes on schedule",
            ),
            (
                "UTL-001",
                "BSK Water and Drainage Upgrade",
                "utilities",
                "phase-1-infra",
                "at_risk",
                "high",
                Decimal("315000.00"),
                "Kpeve Utility Corridor",
                "Main storm drainage and potable water distribution lines",
                "Ensure reliable drainage capacity ahead of peak rainfall",
            ),
            (
                "COM-001",
                "BSK Community Commercial Hub",
                "commercial-construction",
                "phase-2-buildings",
                "planning",
                "medium",
                Decimal("650000.00"),
                "Kpeve Town Square",
                "Mixed-use retail and community services hub for BSK City",
                "Deliver commercial spaces supporting BSK City residents",
            ),
        )
        projects = {}
        for (
            code,
            name,
            category_code,
            phase_code,
            status,
            priority,
            budget,
            location,
            description,
            objectives,
        ) in project_specs:
            project, _ = Project.objects.update_or_create(
                organization=organization,
                code=code,
                defaults={
                    "development_phase": phases[phase_code],
                    "category": categories[category_code],
                    "name": name,
                    "description": description,
                    "objectives": objectives,
                    "location": location,
                    "project_manager": users["project-manager"],
                    "start_date": today - timedelta(days=30),
                    "planned_completion_date": (
                        today - timedelta(days=10)
                        if code == "UTL-001"
                        else today + timedelta(days=180)
                    ),
                    "status": status,
                    "priority": priority,
                    "approved_budget": budget,
                    "is_active": True,
                },
            )
            projects[code] = project
            ProjectTeamMember.objects.update_or_create(
                project=project,
                user=users["project-manager"],
                defaults={
                    "role_title": "Project Manager",
                    "status": "active",
                    "start_date": today - timedelta(days=30),
                },
            )

        # Sites (CASE-LI-11)
        sites_by_project = {}
        for project_code, project in projects.items():
            sites_by_project[project_code] = {}
            for site_key, site_code, site_name, location, description in (
                (
                    "north",
                    "north-yard",
                    "North Yard",
                    "Northern construction approach, Kpeve",
                    "Primary work area covering the northern alignment",
                ),
                (
                    "south",
                    "south-yard",
                    "South Yard",
                    "Southern construction approach, Kpeve",
                    "Secondary work area covering the southern alignment",
                ),
            ):
                site, _ = Site.objects.update_or_create(
                    project=project,
                    code=site_code,
                    defaults={
                        "name": site_name,
                        "description": description,
                        "location": location,
                        "status": Site.Status.ACTIVE,
                    },
                )
                sites_by_project[project_code][site_key] = site

        # Governance & Documents
        Issue.objects.update_or_create(
            project=projects["RD-001"],
            title="Culvert pipe delivery lead-time coordination",
            defaults={
                "description": (
                    "Confirm delivery schedule for 600mm precast culvert rings ahead of "
                    "drainage excavation."
                ),
                "category": Issue.Category.PROCUREMENT,
                "priority": Issue.Rating.HIGH,
                "severity": Issue.Rating.MEDIUM,
                "status": Issue.Status.IN_PROGRESS,
                "assigned_to": users["procurement-officer"],
                "due_date": today + timedelta(days=7),
                "reported_by": users["project-manager"],
            },
        )
        Risk.objects.update_or_create(
            project=projects["UTL-001"],
            title="Utility relocation schedule coordination risk",
            defaults={
                "description": (
                    "Existing overhead line relocation may affect trenching sequence along "
                    "the eastern utility corridor."
                ),
                "category": Risk.Category.SCHEDULE,
                "likelihood": 4,
                "impact": 4,
                "status": Risk.Status.MONITORING,
                "mitigation_plan": (
                    "Coordinate relocation window with the regional utility provider before "
                    "deep trenching."
                ),
                "assigned_to": users["project-manager"],
                "due_date": today + timedelta(days=14),
                "reported_by": users["project-manager"],
            },
        )
        QualityInspection.objects.update_or_create(
            project=projects["RD-001"],
            title="Northern corridor sub-grade compaction check",
            defaults={
                "inspection_type": QualityInspection.InspectionType.QUALITY,
                "inspection_date": today - timedelta(days=2),
                "location": "North Yard — Chainage 0+000 to 0+050",
                "scope": "Visual and level inspection of cleared corridor sub-grade.",
                "findings": "Cleared 50m corridor meets alignment and grade tolerances.",
                "outcome": QualityInspection.Outcome.PASS,
                "inspected_by": users["project-manager"],
            },
        )
        road_document, _ = Document.objects.update_or_create(
            project=projects["RD-001"],
            title="North Yard — Day 1 Site Progress Photograph",
            defaults={
                "category": document_categories["site-photographs"],
                "description": "Cleared 50m northern road corridor after day 1 site preparation.",
                "created_by": users["project-manager"],
            },
        )
        if road_document.latest_version == 0:
            create_document_version(
                road_document,
                ContentFile(
                    synthetic_demo_png(),
                    name="north-yard-progress.png",
                ),
                users["project-manager"],
                "Initial verified site progress photograph.",
            )
        safety_inspection, _ = QualityInspection.objects.update_or_create(
            project=projects["UTL-001"],
            title="Utility corridor trench safety inspection",
            defaults={
                "inspection_type": QualityInspection.InspectionType.SAFETY,
                "inspection_date": today - timedelta(days=1),
                "location": "UTL-001 North Yard trench zone",
                "scope": "Inspection of temporary barriers, signage, and PPE compliance.",
                "findings": "Temporary edge protection barriers require reinforcement.",
                "outcome": QualityInspection.Outcome.FOLLOW_UP,
                "inspected_by": users["project-manager"],
            },
        )
        CorrectiveAction.objects.update_or_create(
            project=projects["UTL-001"],
            title="Reinforce temporary trench edge barriers",
            defaults={
                "quality_inspection": safety_inspection,
                "description": "Install additional reflective barriers along open trench sections.",
                "assigned_to": users["project-manager"],
                "due_date": today + timedelta(days=5),
                "status": CorrectiveAction.Status.OPEN,
                "reported_by": users["project-manager"],
            },
        )

        # Work Breakdown Structure (CASE-LI-13, CASE-LI-14, CASE-LI-15, CASE-LI-31)
        road_project = projects["RD-001"]
        road_wp1, _ = WorkPackage.objects.update_or_create(
            project=road_project,
            code="RD-001-WP-01",
            defaults={
                "name": "Site Preparation",
                "description": "Site clearing, levelling, and access road preparation",
                "sequence": 1,
                "status": "in_progress",
                "start_date": today - timedelta(days=7),
                "planned_completion_date": today + timedelta(days=14),
                "approved_budget": Decimal("80000.00"),
                "is_active": True,
            },
        )
        road_wp2, _ = WorkPackage.objects.update_or_create(
            project=road_project,
            code="RD-001-WP-02",
            defaults={
                "name": "Drainage and Foundation Works",
                "description": "Installation of drainage channels and road foundation layer",
                "sequence": 2,
                "status": "planned",
                "start_date": today + timedelta(days=14),
                "planned_completion_date": today + timedelta(days=70),
                "approved_budget": Decimal("220000.00"),
                "is_active": True,
            },
        )
        road_wp3, _ = WorkPackage.objects.update_or_create(
            project=road_project,
            code="RD-001-WP-03",
            defaults={
                "name": "Road Surface and Finishing",
                "description": "Compaction, surfacing, kerbing, and final road finishing",
                "sequence": 3,
                "status": "planned",
                "start_date": today + timedelta(days=70),
                "planned_completion_date": today + timedelta(days=168),
                "approved_budget": Decimal("180000.00"),
                "is_active": True,
            },
        )

        road_t1, _ = Task.objects.update_or_create(
            project=road_project,
            work_package=road_wp1,
            code="RD-001-WP-01-T01",
            defaults={
                "name": "Vegetation clearing and site access",
                "description": "Clear vegetation and establish site access tracks",
                "sequence": 1,
                "assigned_to": users["site-engineer-supervisor"],
                "status": "in_progress",
                "priority": "high",
                "start_date": today - timedelta(days=7),
                "planned_completion_date": today + timedelta(days=4),
                "progress_percent": 40,
                "progress_note": "First section cleared per site report. Continuing tomorrow.",
                "is_active": True,
            },
        )
        road_t2, _ = Task.objects.update_or_create(
            project=road_project,
            work_package=road_wp1,
            code="RD-001-WP-01-T02",
            defaults={
                "name": "Levelling and earthworks",
                "description": "Level the road corridor and complete preliminary earthworks",
                "sequence": 2,
                "assigned_to": users["site-engineer-supervisor"],
                "status": "not_started",
                "priority": "high",
                "start_date": today + timedelta(days=4),
                "planned_completion_date": today + timedelta(days=14),
                "progress_percent": 0,
                "is_active": True,
            },
        )
        road_t3, _ = Task.objects.update_or_create(
            project=road_project,
            work_package=road_wp2,
            code="RD-001-WP-02-T01",
            defaults={
                "name": "Excavate roadside drainage channels",
                "description": "Excavate and grade concrete-lined storm drainage channels",
                "sequence": 1,
                "assigned_to": users["site-engineer-supervisor"],
                "status": "not_started",
                "priority": "medium",
                "start_date": today + timedelta(days=14),
                "planned_completion_date": today + timedelta(days=42),
                "progress_percent": 0,
                "is_active": True,
            },
        )
        road_t4, _ = Task.objects.update_or_create(
            project=road_project,
            work_package=road_wp3,
            code="RD-001-WP-03-T01",
            defaults={
                "name": "Sub-base compaction and asphalt surfacing",
                "description": "Compact crushed-stone base and lay wearing course",
                "sequence": 1,
                "assigned_to": users["site-engineer-supervisor"],
                "status": "not_started",
                "priority": "medium",
                "start_date": today + timedelta(days=70),
                "planned_completion_date": today + timedelta(days=140),
                "progress_percent": 0,
                "is_active": True,
            },
        )

        TaskDependency.objects.update_or_create(
            predecessor=road_t1,
            successor=road_t2,
            defaults={"dependency_type": "finish_to_start", "lag_days": 0},
        )
        TaskDependency.objects.update_or_create(
            predecessor=road_t2,
            successor=road_t3,
            defaults={"dependency_type": "finish_to_start", "lag_days": 2},
        )
        TaskDependency.objects.update_or_create(
            predecessor=road_t3,
            successor=road_t4,
            defaults={"dependency_type": "finish_to_start", "lag_days": 2},
        )

        # Milestones for RD-001 (CASE-LI-15 + achieved baseline milestone for investor disclosure)
        Milestone.objects.update_or_create(
            project=road_project,
            code="RD-001-MS-00",
            defaults={
                "work_package": road_wp1,
                "name": "Corridor Survey & Pegging Complete",
                "description": "Initial alignment survey and boundary pegging verified.",
                "target_date": today - timedelta(days=10),
                "achieved_date": today - timedelta(days=8),
                "status": "achieved",
                "is_active": True,
            },
        )
        Milestone.objects.update_or_create(
            project=road_project,
            code="RD-001-MS-01",
            defaults={
                "work_package": road_wp1,
                "name": "Site Preparation Complete",
                "description": (
                    "All site clearing, levelling, and access preparation completed and verified"
                ),
                "target_date": today + timedelta(days=21),
                "achieved_date": None,
                "status": "planned",
                "is_active": True,
            },
        )

        # Supporting WBS for BLD-001, UTL-001, COM-001
        for project_code in ("BLD-001", "UTL-001", "COM-001"):
            project = projects[project_code]
            package_specs = (
                ("WP-01", "Site Mobilization & Setting Out", 1, "completed"),
                ("WP-02", "Core Civil & Structural Works", 2, "in_progress"),
                ("WP-03", "Services, Finishing & Handover", 3, "planned"),
            )
            for package_code_suffix, package_name, sequence, package_status in package_specs:
                package, _ = WorkPackage.objects.update_or_create(
                    project=project,
                    code=f"{project_code}-{package_code_suffix}",
                    defaults={
                        "name": package_name,
                        "description": f"{package_name} for {project.name}.",
                        "sequence": sequence,
                        "status": package_status,
                        "start_date": today - timedelta(days=60 - (sequence * 15)),
                        "planned_completion_date": today + timedelta(days=30 * sequence),
                        "approved_budget": (project.approved_budget / 3).quantize(Decimal("0.01")),
                        "is_active": True,
                    },
                )
                Task.objects.update_or_create(
                    project=project,
                    work_package=package,
                    code=f"{project_code}-{package_code_suffix}-T01",
                    defaults={
                        "name": f"{package_name} — Primary Activity",
                        "description": f"Execution of {package_name.lower()}.",
                        "sequence": 1,
                        "assigned_to": users["site-engineer-supervisor"],
                        "status": (
                            "completed"
                            if package_status == "completed"
                            else "in_progress"
                            if package_status == "in_progress"
                            else "not_started"
                        ),
                        "priority": "high" if package_status == "in_progress" else "medium",
                        "start_date": today - timedelta(days=20),
                        "planned_completion_date": (
                            today - timedelta(days=3)
                            if project_code == "UTL-001" and package_code_suffix == "WP-02"
                            else today + timedelta(days=30)
                        ),
                        "progress_percent": (
                            100
                            if package_status == "completed"
                            else 55
                            if package_status == "in_progress"
                            else 0
                        ),
                        "is_active": True,
                    },
                )
            package_tasks = list(
                project.tasks.filter(is_active=True).order_by("work_package__sequence", "sequence")
            )
            if len(package_tasks) >= 2:
                TaskDependency.objects.update_or_create(
                    predecessor=package_tasks[0],
                    successor=package_tasks[1],
                    defaults={"dependency_type": "finish_to_start", "lag_days": 0},
                )
            if len(package_tasks) >= 3:
                TaskDependency.objects.update_or_create(
                    predecessor=package_tasks[1],
                    successor=package_tasks[2],
                    defaults={"dependency_type": "finish_to_start", "lag_days": 2},
                )
            Milestone.objects.update_or_create(
                project=project,
                code=f"{project_code}-MS-02",
                defaults={
                    "work_package": project.work_packages.filter(sequence=2).first(),
                    "name": f"{project.name} — Core Works Complete",
                    "description": f"Completion of core structural and civil works for {project.name}.",
                    "target_date": today + timedelta(days=45),
                    "achieved_date": None,
                    "status": "at_risk" if project.status == "at_risk" else "planned",
                    "is_active": True,
                },
            )
            wp01 = project.work_packages.filter(sequence=1).first()
            if wp01 is not None:
                Milestone.objects.update_or_create(
                    project=project,
                    code=f"{project_code}-MS-01",
                    defaults={
                        "work_package": wp01,
                        "name": f"{wp01.name} — Completed",
                        "description": f"Verified completion of {wp01.name.lower()}.",
                        "target_date": today - timedelta(days=25),
                        "achieved_date": today - timedelta(days=22),
                        "status": "achieved",
                        "is_active": True,
                    },
                )

        # Site Operations (CASE-LI-23 to CASE-LI-29)
        reports_by_project = {}
        for index, (project_code, project) in enumerate(projects.items()):
            report_statuses = ("approved", "submitted", "draft", "approved")
            report_status = report_statuses[index % len(report_statuses)]
            report_date = today if project_code == "RD-001" else today - timedelta(days=index)
            is_road = project_code == "RD-001"
            report, _ = SiteReport.objects.update_or_create(
                project=project,
                site=sites_by_project[project_code]["north"],
                report_type="daily",
                report_date=report_date,
                defaults={
                    "weather": "Clear skies, approximately 32°C" if is_road else "Partly cloudy, 29°C",
                    "work_summary": (
                        "First day of site preparation. Vegetation clearing commenced on the "
                        "northern section of the road corridor."
                        if is_road
                        else f"Daily site progress recorded at North Yard for {project.name}."
                    ),
                    "work_in_progress": (
                        "Vegetation clearing and access track establishment"
                        if is_road
                        else "Structural setting out and site coordination."
                    ),
                    "challenges": (
                        "None reported on day one"
                        if is_road
                        else "Monitoring material deliveries and site access."
                    ),
                    "delays": (
                        "Awaiting utility relocation confirmation."
                        if project_code == "UTL-001"
                        else "No operational delays."
                    ),
                    "safety_observations": (
                        "All crew members wearing PPE. Site access route marked and clear."
                        if is_road
                        else "PPE check and site housekeeping observed."
                    ),
                    "quality_observations": (
                        "Initial ground survey completed by supervisor."
                        if is_road
                        else "Sub-grade and reinforcement checks logged."
                    ),
                    "supervisor_comment": (
                        "North Yard clearing progressing on schedule."
                        if is_road
                        else "Daily site log submitted."
                    ),
                    "status": report_status,
                    "submitted_by": users["site-engineer-supervisor"],
                    "submitted_at": timezone.now() if report_status != "draft" else None,
                    "reviewed_by": users["project-manager"] if report_status == "approved" else None,
                    "reviewed_at": timezone.now() if report_status == "approved" else None,
                },
            )
            reports_by_project[project_code] = report
            work_package = project.work_packages.filter(sequence=1 if is_road else 2).first()
            task = work_package.tasks.filter(is_active=True).first() if work_package else None
            SiteReportActivity.objects.update_or_create(
                report=report,
                sequence=1,
                defaults={
                    "work_package": work_package,
                    "task": task,
                    "description": (
                        "Cleared vegetation on the northern 50 metres of the road corridor"
                        if is_road
                        else f"Active field works on {work_package.name if work_package else project.name}"
                    ),
                    "work_completed": (
                        "Vegetation cleared and removed from 50m section"
                        if is_road
                        else "Preparatory works completed for current section."
                    ),
                    "work_in_progress": (
                        "Access track establishment continuing"
                        if is_road
                        else "Ongoing construction activity."
                    ),
                    "quantity": Decimal("50.00") if is_road else Decimal("1.00"),
                    "unit": "metres" if is_road else "lot",
                },
            )
            SiteObservation.objects.update_or_create(
                report=report,
                title=(
                    "Potential drainage risk on northern approach"
                    if is_road
                    else "Work-area safety and barrier check"
                ),
                defaults={
                    "category": (
                        SiteObservation.Category.QUALITY
                        if is_road
                        else SiteObservation.Category.SAFETY
                    ),
                    "severity": SiteObservation.Severity.MEDIUM,
                    "status": SiteObservation.Status.OPEN,
                    "description": (
                        "Low-lying ground near the northern 50m section shows signs of water "
                        "pooling after rain. Drainage planning should account for this area."
                        if is_road
                        else "Perimeter safety cones and signage inspected at North Yard."
                    ),
                    "location": (
                        "North Yard — northern approach"
                        if is_road
                        else sites_by_project[project_code]["north"].name
                    ),
                    "reported_by": users["site-engineer-supervisor"],
                },
            )
            EquipmentUsage.objects.update_or_create(
                project=project,
                report=report,
                equipment_name="Caterpillar Backhoe Loader" if is_road else "Site Excavator",
                defaults={
                    "equipment_identifier": f"BSK-EXC-{index + 1:03}",
                    "usage_date": report.report_date,
                    "hours_used": Decimal("4.50") if is_road else Decimal("3.50"),
                    "operator": users["site-engineer-supervisor"],
                    "notes": "Corridor clearing and earthworks support.",
                    "recorded_by": users["site-engineer-supervisor"],
                },
            )
            if is_road:
                ensure_site_report_attachment(
                    report,
                    users["site-engineer-supervisor"],
                )
            elif report_status == "draft":
                ensure_site_report_attachment(
                    report,
                    users["site-engineer-supervisor"],
                    file_name="site-progress-evidence.png",
                    description="Site progress evidence photograph.",
                )

        # Same-day South Yard draft report on RD-001 for site comparison & draft editing
        road_north_report = reports_by_project["RD-001"]
        south_report, _ = SiteReport.objects.update_or_create(
            project=road_project,
            site=sites_by_project["RD-001"]["south"],
            report_type=SiteReport.ReportType.DAILY,
            report_date=road_north_report.report_date,
            defaults={
                "weather": "Clear skies, approximately 31°C",
                "work_summary": "South Yard corridor pegging and initial access clearing.",
                "work_in_progress": "Setting out alignment pegs along southern approach.",
                "challenges": "No confirmed operational challenge.",
                "delays": "",
                "safety_observations": "PPE checks completed for survey crew.",
                "quality_observations": "Alignment verification in progress.",
                "supervisor_comment": "",
                "status": SiteReport.Status.DRAFT,
                "submitted_by": users["site-engineer-supervisor"],
                "submitted_at": None,
                "reviewed_by": None,
                "reviewed_at": None,
            },
        )
        SiteReportActivity.objects.update_or_create(
            report=south_report,
            sequence=1,
            defaults={
                "work_package": road_wp1,
                "task": road_t1,
                "description": "Southern corridor alignment pegging",
                "work_completed": "Boundary and centreline pegs placed for South Yard.",
                "work_in_progress": "",
                "quantity": Decimal("35.00"),
                "unit": "metres",
            },
        )
        ensure_site_report_attachment(
            south_report,
            users["site-engineer-supervisor"],
            file_name="south-yard-pegging.png",
            description="South Yard — alignment pegging draft evidence.",
        )

        # One legacy project-level record without a Site assignment for continuity
        SiteReport.objects.update_or_create(
            project=projects["COM-001"],
            site=None,
            report_type=SiteReport.ReportType.DAILY,
            report_date=today - timedelta(days=30),
            defaults={
                "weather": "Clear, 30°C",
                "work_summary": "Initial perimeter survey prior to site zone subdivision.",
                "work_in_progress": "Historical project-level record.",
                "challenges": "",
                "delays": "",
                "safety_observations": "",
                "quality_observations": "",
                "supervisor_comment": "Pre-subdivision project-level baseline report.",
                "status": SiteReport.Status.APPROVED,
                "submitted_by": users["site-engineer-supervisor"],
                "submitted_at": timezone.now(),
                "reviewed_by": users["project-manager"],
                "reviewed_at": timezone.now(),
            },
        )

        # Finance, Budgets, Expenses & Approval Routes (ACT 7 & ACT 8)
        for record_type, permission_code in (
            ("budget", "budgets-approve"),
            ("budget_revision", "budgets-approve"),
            ("expense", "payments-approve"),
            ("payment_request", "payments-approve"),
        ):
            ApprovalDefinition.objects.update_or_create(
                organization=organization,
                record_type=record_type,
                name=f"BSK City {record_type.replace('_', ' ')} approval",
                defaults={
                    "minimum_amount": Decimal("0"),
                    "maximum_amount": None,
                    "approver_permission": permission_code,
                    "approval_level": 1,
                    "is_active": True,
                    "created_by": users["finance-officer"],
                },
            )

        budget_categories = {}
        category_names = (
            ("site-mobilization", "Site Mobilization"),
            ("materials-supply", "Materials & Supply"),
            ("civil-works", "Civil & Earthworks"),
            ("utilities-works", "Utilities & Drainage"),
        )
        for cat_code, cat_name in category_names:
            budget_categories[cat_code], _ = BudgetCategory.objects.update_or_create(
                organization=organization,
                code=cat_code,
                defaults={
                    "name": cat_name,
                    "description": f"{cat_name} expenditure category.",
                    "is_active": True,
                },
            )

        for index, project in enumerate(projects.values(), start=1):
            ProjectBudget.objects.update_or_create(
                project=project,
                defaults={
                    "original_amount": project.approved_budget,
                    "current_amount": project.approved_budget,
                    "currency": "GHS",
                    "status": "approved",
                    "notes": f"Approved project budget for {project.name} — Phase 1.",
                    "created_by": users["finance-officer"],
                },
            )
            if project.code == "RD-001":
                Expense.objects.update_or_create(
                    project=project,
                    reference="EXP-RD-001-001",
                    defaults={
                        "category": budget_categories["site-mobilization"],
                        "description": "Initial site mobilization and access preparation costs",
                        "amount": Decimal("12000.00"),
                        "incurred_on": today - timedelta(days=5),
                        "status": "approved",
                        "created_by": users["finance-officer"],
                        "reviewed_by": users["executive-management"],
                    },
                )
            else:
                Expense.objects.update_or_create(
                    project=project,
                    reference=f"EXP-{project.code}-001",
                    defaults={
                        "category": budget_categories["civil-works"],
                        "description": f"Initial mobilization and site works for {project.name}",
                        "amount": (project.approved_budget * Decimal("0.06")).quantize(
                            Decimal("0.01")
                        ),
                        "incurred_on": today - timedelta(days=8 * index),
                        "status": "approved",
                        "created_by": users["finance-officer"],
                        "reviewed_by": users["executive-management"],
                    },
                )

        # Monthly road works trend for executive dashboard
        month_index = today.year * 12 + today.month - 1 - 4
        for offset in range(5):
            current_month = month_index + offset
            year = current_month // 12
            month = current_month % 12 + 1
            incurred_on = date(year, month, min(today.day, 28))
            Expense.objects.update_or_create(
                project=road_project,
                reference=f"EXP-RD-TREND-{year:04d}{month:02d}",
                defaults={
                    "category": budget_categories["civil-works"],
                    "description": "Monthly survey, clearing, and corridor preparation expenditure.",
                    "amount": Decimal("8500.00") + Decimal(offset * 1250),
                    "incurred_on": incurred_on,
                    "status": Expense.Status.APPROVED,
                    "created_by": users["finance-officer"],
                    "reviewed_by": users["executive-management"],
                },
            )

        # Pending Payment Request (CASE-LI-34 / CASE-LI-35) ready for Kofi Mensah to approve
        pending_payment, _ = PaymentRequest.objects.update_or_create(
            project=road_project,
            invoice_reference="INV-VCS-001",
            defaults={
                "category": budget_categories["materials-supply"],
                "contract": None,
                "payee_name": "Volta Construction Supplies Ltd",
                "description": (
                    "First materials supply — cement and aggregate for road foundation works"
                ),
                "amount": Decimal("20000.00"),
                "requested_on": today,
                "due_date": today + timedelta(days=14),
                "status": PaymentRequest.Status.SUBMITTED,
                "requested_by": users["finance-officer"],
                "reviewed_by": None,
                "decision_note": "",
            },
        )
        if not active_request_for(pending_payment):
            create_approval_request(pending_payment, users["finance-officer"])

        # Procurement & Inventory (ACT 4 — CASE-LI-18 to CASE-LI-21)
        supplier, _ = Supplier.objects.update_or_create(
            organization=organization,
            code="SUP-001",
            defaults={
                "name": "Volta Construction Supplies Ltd",
                "contact_person": "Emmanuel Doe",
                "email": "sales@voltaconstruction.test",
                "phone": "+233 302 000 001",
                "status": "active",
            },
        )
        warehouse, _ = StockLocation.objects.update_or_create(
            organization=organization,
            code="WH-001",
            defaults={
                "name": "BSK Central Warehouse",
                "location_type": "warehouse",
                "address": "BSK City compound, Kpeve",
                "is_active": True,
            },
        )
        materials_by_code = {}
        for code, name, unit, category, quantity, cost, reorder in (
            ("MAT-CEM-001", "Portland Cement (50kg bag)", "bag", "Concrete", 200, Decimal("98.00"), Decimal("50")),
            ("MAT-AGG-001", "Coarse Aggregate (crushed stone)", "tonne", "Aggregates", 30, Decimal("320.00"), Decimal("10")),
            ("MAT-REB-001", "Reinforcement Bar (Y12)", "length", "Steel", 120, Decimal("185.00"), Decimal("20")),
        ):
            material, _ = Material.objects.update_or_create(
                organization=organization,
                code=code,
                defaults={
                    "supplier": supplier,
                    "name": name,
                    "category": category,
                    "description": f"Standard construction material — {name}.",
                    "unit_of_measure": unit,
                    "unit_cost": cost,
                    "reorder_threshold": reorder,
                    "status": "active",
                },
            )
            materials_by_code[code] = material
            StockBalance.objects.get_or_create(
                location=warehouse,
                material=material,
                defaults={"quantity_on_hand": Decimal(str(quantity))},
            )

        project_locations = {}
        for project_code, project in projects.items():
            loc_code = "WH-RD-001-N" if project_code == "RD-001" else f"{project_code}-SITE"
            loc_name = (
                "Road Project North Yard Store"
                if project_code == "RD-001"
                else f"{project.name} Site Store"
            )
            loc_addr = (
                "North Yard, BSK Internal Road, Kpeve"
                if project_code == "RD-001"
                else f"North Yard, {project.location}"
            )
            project_locations[project_code], _ = StockLocation.objects.update_or_create(
                organization=organization,
                code=loc_code,
                defaults={
                    "project": project,
                    "site": sites_by_project[project_code]["north"],
                    "name": loc_name,
                    "location_type": StockLocation.LocationType.SITE,
                    "address": loc_addr,
                    "is_active": True,
                },
            )

        cement = materials_by_code["MAT-CEM-001"]
        aggregate = materials_by_code["MAT-AGG-001"]
        reinforcement = materials_by_code["MAT-REB-001"]
        engineer = users["site-engineer-supervisor"]
        procurement_user = users["procurement-officer"]
        executive = users["executive-management"]
        workflow_time = timezone.now()

        def ensure_material_request(purpose, lines, status):
            reviewed = status == MaterialRequest.Status.APPROVED
            material_request, _ = MaterialRequest.objects.get_or_create(
                project=road_project,
                requested_by=engineer,
                purpose=purpose,
                defaults={
                    "site": sites_by_project["RD-001"]["north"],
                    "need_by": today + timedelta(days=7),
                    "priority": MaterialRequest.Priority.HIGH,
                    "status": status,
                    "submitted_at": workflow_time,
                    "reviewed_by": users["project-manager"] if reviewed else None,
                    "reviewed_at": workflow_time if reviewed else None,
                    "reviewer_comment": "Approved for North Yard works." if reviewed else "",
                },
            )
            if material_request.site_id != sites_by_project["RD-001"]["north"].pk:
                material_request.site = sites_by_project["RD-001"]["north"]
                material_request.save(update_fields=("site", "updated_at"))
            created_lines = []
            for material, quantity in lines:
                request_line, _ = MaterialRequestLine.objects.get_or_create(
                    request=material_request,
                    material=material,
                    defaults={
                        "material_name": material.name,
                        "unit_of_measure": material.unit_of_measure,
                        "quantity": quantity,
                        "notes": "North Yard site requirement.",
                    },
                )
                created_lines.append(request_line)
            return material_request, created_lines

        # CASE-LI-26: Kweku's submitted material request awaiting review
        ensure_material_request(
            "Foundation preparation materials for road corridor — first section",
            [(cement, Decimal("80.000")), (aggregate, Decimal("10.000"))],
            MaterialRequest.Status.SUBMITTED,
        )
        # Purchase request awaiting executive review
        purchase_review_request, pr_lines = ensure_material_request(
            "Reinforcement steel for North Yard culvert headwalls",
            [(reinforcement, Decimal("24.000"))],
            MaterialRequest.Status.APPROVED,
        )
        purchase_review_line = pr_lines[0]
        # Approved PO & Delivery traceability
        order_request, order_lines = ensure_material_request(
            "Initial North Yard cement allocation for drainage bed",
            [(cement, Decimal("40.000"))],
            MaterialRequest.Status.APPROVED,
        )
        order_request_line = order_lines[0]

        purchase_review, _ = PurchaseRequest.objects.get_or_create(
            material_request=purchase_review_request,
            defaults={
                "created_by": procurement_user,
                "status": PurchaseRequest.Status.SUBMITTED,
                "notes": "Purchase request awaiting executive approval.",
                "submitted_at": workflow_time,
            },
        )
        PurchaseRequestLine.objects.get_or_create(
            material_request_line=purchase_review_line,
            defaults={
                "purchase_request": purchase_review,
                "material": reinforcement,
                "material_name": purchase_review_line.material_name,
                "unit_of_measure": purchase_review_line.unit_of_measure,
                "quantity": purchase_review_line.quantity,
                "estimated_unit_cost": reinforcement.unit_cost,
            },
        )
        approved_purchase, _ = PurchaseRequest.objects.get_or_create(
            material_request=order_request,
            defaults={
                "created_by": procurement_user,
                "status": PurchaseRequest.Status.APPROVED,
                "notes": "Approved cement replenishment for North Yard.",
                "submitted_at": workflow_time,
                "reviewed_by": executive,
                "reviewed_at": workflow_time,
                "reviewer_comment": "Approved for immediate issuance.",
            },
        )
        approved_purchase_line, _ = PurchaseRequestLine.objects.get_or_create(
            material_request_line=order_request_line,
            defaults={
                "purchase_request": approved_purchase,
                "material": cement,
                "material_name": order_request_line.material_name,
                "unit_of_measure": order_request_line.unit_of_measure,
                "quantity": order_request_line.quantity,
                "estimated_unit_cost": cement.unit_cost,
            },
        )
        order, _ = PurchaseOrder.objects.get_or_create(
            supplier=supplier,
            order_number="PO-RD-001-01",
            defaults={
                "purchase_request": approved_purchase,
                "order_date": today - timedelta(days=2),
                "expected_delivery_date": today,
                "status": PurchaseOrder.Status.ISSUED,
                "notes": "Issued to Volta Construction Supplies Ltd.",
                "created_by": procurement_user,
                "issued_at": workflow_time,
            },
        )
        order_line, _ = PurchaseOrderLine.objects.get_or_create(
            purchase_order=order,
            purchase_request_line=approved_purchase_line,
            defaults={
                "material": cement,
                "material_name": cement.name,
                "unit_of_measure": cement.unit_of_measure,
                "quantity": Decimal("30.000"),
                "unit_price": cement.unit_cost,
            },
        )
        delivery, _ = Delivery.objects.get_or_create(
            purchase_order=order,
            delivery_note_number="DN-RD-001-01",
            defaults={
                "delivery_date": today,
                "status": Delivery.Status.RECEIVED,
                "notes": "Delivered to BSK Central Warehouse and inspected.",
                "created_by": procurement_user,
            },
        )
        if delivery.status != Delivery.Status.RECEIVED:
            delivery.status = Delivery.Status.RECEIVED
            delivery.save(update_fields=("status", "updated_at"))
        GoodsReceivedLine.objects.get_or_create(
            delivery=delivery,
            purchase_order_line=order_line,
            defaults={
                "material": cement,
                "material_name": cement.name,
                "unit_of_measure": cement.unit_of_measure,
                "accepted_quantity": Decimal("28.000"),
                "rejected_quantity": Decimal("2.000"),
                "notes": "28 bags accepted; 2 damaged bags rejected at gate.",
            },
        )

        allocation_notes = "North Yard cement allocation for drainage bed works."
        allocation = MaterialAllocation.objects.filter(
            project=road_project,
            material=cement,
            notes=allocation_notes,
        ).first()
        if allocation is None:
            allocation = create_material_allocation(
                project=road_project,
                site=sites_by_project["RD-001"]["north"],
                material=cement,
                source_location=warehouse,
                destination_location=project_locations["RD-001"],
                purchase_request_line=approved_purchase_line,
                quantity=Decimal("20.000"),
                actor=procurement_user,
                notes=allocation_notes,
            )

        site_consumption_notes = "North Yard cement consumption for culvert blinding."
        report_consumption = MaterialConsumption.objects.filter(
            allocation=allocation,
            notes=site_consumption_notes,
        ).first()
        if report_consumption is None:
            report_consumption = MaterialConsumption.objects.create(
                allocation=allocation,
                project=road_project,
                site=sites_by_project["RD-001"]["north"],
                report=road_north_report,
                consumption_date=road_north_report.report_date,
                material_name=cement.name,
                material_identifier=cement.code,
                quantity=Decimal("5.000"),
                unit=cement.unit_of_measure,
                notes=site_consumption_notes,
                recorded_by=engineer,
            )
            report_consumption.stock_movement = consume_material_allocation(
                allocation=allocation,
                quantity=report_consumption.quantity,
                actor=engineer,
                reference=f"consumption:{report_consumption.pk}",
                notes=site_consumption_notes,
            )
            report_consumption.save(update_fields=("stock_movement", "updated_at"))

        fresh_allocation_notes = "Reserve cement allocation for North Yard foundation works."
        if not MaterialAllocation.objects.filter(
            project=road_project,
            material=cement,
            notes=fresh_allocation_notes,
        ).exists():
            create_material_allocation(
                project=road_project,
                site=sites_by_project["RD-001"]["north"],
                material=cement,
                source_location=warehouse,
                destination_location=project_locations["RD-001"],
                purchase_request_line=approved_purchase_line,
                quantity=Decimal("50.000"),
                actor=procurement_user,
                notes=fresh_allocation_notes,
            )

        # Workforce, Equipment Custody, and Contractors (CASE-LI-16, LI-24, ACT 9)
        worker_specs = {
            "RD-001": ("WKR-001", "Abena", "Mensah", "General Labourer", "projects"),
            "BLD-001": ("WKR-002", "Kojo", "Appiah", "Mason", "building-works"),
            "UTL-001": ("WKR-003", "Akosua", "Frimpong", "Pipefitter", "utilities"),
            "COM-001": ("WKR-004", "Samuel", "Osei", "Steel Fixer", "commercial"),
        }
        for index, (project_code, project) in enumerate(projects.items(), start=1):
            emp_id, w_first, w_last, w_title, dept_code = worker_specs[project_code]
            worker, _ = Worker.objects.update_or_create(
                organization=organization,
                employee_id=emp_id,
                defaults={
                    "department": departments[dept_code],
                    "first_name": w_first,
                    "last_name": w_last,
                    "job_title": w_title,
                    "employment_type": "contract",
                    "status": "active",
                    "is_active": True,
                    "notes": f"Assigned to {project.name}.",
                },
            )
            report = reports_by_project[project_code]
            deployment_date = report.report_date
            deployment, _ = WorkforceDeployment.objects.update_or_create(
                project=project,
                worker=worker,
                deployment_date=deployment_date,
                defaults={
                    "user": None,
                    "site": sites_by_project[project_code]["north"],
                    "report": report,
                    "role_title": worker.job_title,
                    "shift": "Day",
                    "notes": f"Deployed at North Yard for {project.name}.",
                },
            )
            AttendanceRecord.objects.update_or_create(
                deployment=deployment,
                attendance_date=deployment_date,
                defaults={
                    "report": report,
                    "status": AttendanceRecord.Status.PRESENT,
                    "check_in": time(7, 0),
                    "check_out": time(16, 0),
                    "hours_worked": Decimal("8.50"),
                    "notes": "Full day shift completed.",
                    "recorded_by": users["site-engineer-supervisor"],
                },
            )
            if project_code == "RD-001" and not EquipmentCustody.objects.filter(
                project=project,
                equipment_identifier="BSK-GEN-001",
            ).exists():
                EquipmentCustody.objects.create(
                    project=project,
                    site=sites_by_project[project_code]["north"],
                    equipment_name="Portable Site Generator",
                    equipment_identifier="BSK-GEN-001",
                    issued_to_worker=worker,
                    issued_by=users["site-engineer-supervisor"],
                    condition_out="Issued in good working order with full fuel tank.",
                    issue_notes="Assigned to North Yard site preparation crew.",
                )

            if project_code == "RD-001":
                contractor, _ = Contractor.objects.update_or_create(
                    organization=organization,
                    code="ACW-001",
                    defaults={
                        "name": "Acheampong Civil Works",
                        "description": (
                            "Civil and earthworks contractor assigned to RD-001 site preparation"
                        ),
                        "contact_name": "Kofi Acheampong",
                        "is_active": True,
                    },
                )
                assignment, _ = ProjectContractor.objects.update_or_create(
                    project=project,
                    contractor=contractor,
                    defaults={
                        "role_title": "Civil Works Contractor",
                        "scope_of_work": (
                            "Site preparation, vegetation clearing, and earthworks for the "
                            "road corridor"
                        ),
                        "start_date": today - timedelta(days=7),
                        "end_date": today + timedelta(days=14),
                        "status": "active",
                    },
                )
                contract, _ = Contract.objects.update_or_create(
                    assignment=assignment,
                    contract_number="CTR-RD-001-01",
                    defaults={
                        "contract_type": "lump_sum",
                        "description": (
                            "Lump sum contract for site preparation works on the BSK Internal "
                            "Road Network"
                        ),
                        "value": Decimal("65000.00"),
                        "start_date": today - timedelta(days=7),
                        "end_date": today + timedelta(days=14),
                        "status": "active",
                    },
                )
            else:
                contractor, _ = Contractor.objects.update_or_create(
                    organization=organization,
                    code=f"CON-{project.code}",
                    defaults={
                        "name": f"Volta {project.name.replace('BSK ', '')} Partners",
                        "description": f"Specialist works contractor for {project.name}.",
                        "contact_name": "Site Representative",
                        "is_active": True,
                    },
                )
                assignment, _ = ProjectContractor.objects.update_or_create(
                    project=project,
                    contractor=contractor,
                    defaults={
                        "role_title": "Works Contractor",
                        "scope_of_work": f"Contracted construction works for {project.name}.",
                        "start_date": today - timedelta(days=30),
                        "end_date": today + timedelta(days=120),
                        "status": "active",
                    },
                )
                contract, _ = Contract.objects.update_or_create(
                    assignment=assignment,
                    contract_number=f"CTR-{project.code}-01",
                    defaults={
                        "contract_type": "lump_sum",
                        "description": f"Primary works contract for {project.name}.",
                        "value": (project.approved_budget * Decimal("0.35")).quantize(
                            Decimal("0.01")
                        ),
                        "start_date": today - timedelta(days=30),
                        "end_date": today + timedelta(days=120),
                        "status": "active",
                    },
                )
                progress_status = {
                    2: ContractorProgressSubmission.Status.APPROVED,
                    3: ContractorProgressSubmission.Status.RETURNED,
                }.get(index, ContractorProgressSubmission.Status.DRAFT)
                ContractorProgressSubmission.objects.filter(contract=contract).exclude(
                    period_start=today - timedelta(days=14),
                    period_end=today - timedelta(days=7),
                ).delete()
                ContractorProgressSubmission.objects.update_or_create(
                    contract=contract,
                    period_start=today - timedelta(days=14),
                    period_end=today - timedelta(days=7),
                    defaults={
                        "completion_percent": Decimal(str(index * 10)),
                        "description": f"Progress claim for {project.name}.",
                        "created_by": users["project-manager"],
                        "status": progress_status,
                        "submitted_by": (
                            None
                            if progress_status == ContractorProgressSubmission.Status.DRAFT
                            else users["project-manager"]
                        ),
                        "submitted_at": (
                            None
                            if progress_status == ContractorProgressSubmission.Status.DRAFT
                            else timezone.now()
                        ),
                        "reviewed_by": (
                            users["project-manager"]
                            if progress_status
                            in {
                                ContractorProgressSubmission.Status.APPROVED,
                                ContractorProgressSubmission.Status.RETURNED,
                            }
                            else None
                        ),
                        "reviewed_at": (
                            timezone.now()
                            if progress_status
                            in {
                                ContractorProgressSubmission.Status.APPROVED,
                                ContractorProgressSubmission.Status.RETURNED,
                            }
                            else None
                        ),
                        "reviewer_comment": (
                            "Please attach updated survey measurements before resubmission."
                            if progress_status == ContractorProgressSubmission.Status.RETURNED
                            else ""
                        ),
                    },
                )

        # Contractor user Kofi Acheampong (CASE-LI-06, ACT 9) — scoped to RD-001 only
        contractor_user, _ = user_model.objects.update_or_create(
            username="kofi.acheampong",
            defaults={
                "email": "kofi.a@bskcity.test",
                "first_name": "Kofi",
                "last_name": "Acheampong",
                "is_staff": False,
                "is_superuser": False,
                "is_active": True,
            },
        )
        contractor_user.set_password(password)
        contractor_user.save()
        RoleAssignment.objects.update_or_create(
            user=contractor_user,
            role=Role.objects.get(code="contractor-subcontractor"),
            organization=organization,
            project_id=road_project.pk,
        )
        road_contract = Contract.objects.get(contract_number="CTR-RD-001-01")
        ContractorProgressSubmission.objects.filter(
            contract=road_contract,
            created_by=contractor_user,
        ).exclude(
            period_start=today - timedelta(days=7),
            period_end=today,
        ).delete()
        ContractorProgressSubmission.objects.update_or_create(
            contract=road_contract,
            period_start=today - timedelta(days=7),
            period_end=today,
            defaults={
                "completion_percent": Decimal("30.00"),
                "description": (
                    "Vegetation clearing completed on the northern 100 metres of the road "
                    "corridor. Access track established. Site preparation approximately 30% "
                    "complete."
                ),
                "created_by": contractor_user,
                "status": ContractorProgressSubmission.Status.SUBMITTED,
                "submitted_by": contractor_user,
                "submitted_at": timezone.now(),
                "reviewed_by": None,
                "reviewed_at": None,
                "reviewer_comment": "",
            },
        )

        # ------------------------------------------------------------------ #
        # Investor Onboarding & Portal (ACT 10 & ACT 11)                     #
        # ------------------------------------------------------------------ #

        # Nana Adjei (CASE-LI-07, CASE-LI-39, CASE-LI-40) — project financier for RD-001
        investor_user, _ = user_model.objects.update_or_create(
            username="nana.adjei",
            defaults={
                "email": "nana@bskcity.test",
                "first_name": "Nana",
                "last_name": "Adjei",
                "is_staff": False,
                "is_superuser": False,
                "is_active": True,
            },
        )
        investor_user.set_password(password)
        investor_user.save()

        # Secondary development-level investor for scope isolation verification
        investor2_user, _ = user_model.objects.update_or_create(
            username="kwame.osei",
            defaults={
                "email": "kwame@bskcity.test",
                "first_name": "Kwame",
                "last_name": "Osei",
                "is_staff": False,
                "is_superuser": False,
                "is_active": True,
            },
        )
        investor2_user.set_password(password)
        investor2_user.save()

        investor_rel, _ = InvestorRelationship.objects.update_or_create(
            organization=organization,
            account_user=investor_user,
            name="Nana Adjei — Road Project Investment",
            defaults={
                "relationship_type": InvestorRelationship.RelationshipType.PROJECT_FINANCIER,
                "scope": InvestorRelationship.Scope.PROJECT,
                "project": road_project,
                "development": None,
                "property_reference": "",
                "status": InvestorRelationship.Status.ACTIVE,
                "notes": "Capital investor in the BSK Internal Road Network project",
                "created_by": users["executive-management"],
            },
        )
        for category in (
            InvestorRelationshipGrant.ContentCategory.APPROVED_UPDATES,
            InvestorRelationshipGrant.ContentCategory.MILESTONES,
            InvestorRelationshipGrant.ContentCategory.ANNOUNCEMENTS,
            InvestorRelationshipGrant.ContentCategory.DOCUMENTS,
        ):
            InvestorRelationshipGrant.objects.update_or_create(
                relationship=investor_rel,
                content_category=category,
                defaults={
                    "status": InvestorRelationshipGrant.Status.ACTIVE,
                    "granted_by": users["executive-management"],
                },
            )

        investor2_rel, _ = InvestorRelationship.objects.update_or_create(
            organization=organization,
            account_user=investor2_user,
            name="Kwame Osei — Phase 1 Development Interest",
            defaults={
                "relationship_type": InvestorRelationship.RelationshipType.DEVELOPMENT_LEVEL,
                "scope": InvestorRelationship.Scope.DEVELOPMENT,
                "development": master_dev,
                "project": None,
                "property_reference": "",
                "status": InvestorRelationship.Status.ACTIVE,
                "notes": "Development-level investor scoped to BSK City Development.",
                "created_by": users["executive-management"],
            },
        )
        InvestorRelationshipGrant.objects.update_or_create(
            relationship=investor2_rel,
            content_category=InvestorRelationshipGrant.ContentCategory.APPROVED_UPDATES,
            defaults={
                "status": InvestorRelationshipGrant.Status.ACTIVE,
                "granted_by": users["executive-management"],
            },
        )

        audience_group, _ = InvestorAudienceGroup.objects.update_or_create(
            organization=organization,
            name="BSK Road Project Partners",
            defaults={
                "description": "Investors participating in the BSK Internal Road Network.",
                "created_by": users["executive-management"],
            },
        )
        audience_group.relationships.set([investor_rel])

        InvestorUpdateApproverAssignment.objects.update_or_create(
            organization=organization,
            user=users["executive-management"],
            project=road_project,
            defaults={
                "development": None,
                "is_active": True,
                "assigned_by": users["executive-management"],
            },
        )

        # Published Investor Update (CASE-LI-41, CASE-LI-43)
        existing_update = InvestorUpdate.objects.filter(
            organization=organization,
            project=road_project,
            title="BSK Internal Road Network — First Week Progress",
            status=InvestorUpdate.Status.PUBLISHED,
        ).first()
        if existing_update is None:
            published_update = InvestorUpdate(
                organization=organization,
                project=road_project,
                content_type=InvestorUpdate.ContentType.UPDATE,
                title="BSK Internal Road Network — First Week Progress",
                body=(
                    "Construction on the BSK Internal Road Network has commenced. The site "
                    "preparation phase is underway, with vegetation clearing completed on the "
                    "northern section of the road corridor. The team is on schedule for the "
                    "first milestone. A further update will follow at the next milestone review."
                ),
                status=InvestorUpdate.Status.PUBLISHED,
                revision_number=1,
                author=users["project-manager"],
                submitted_at=timezone.now(),
                reviewed_by=users["executive-management"],
                reviewed_at=timezone.now(),
                published_by=users["executive-management"],
                published_at=timezone.now(),
            )
            published_update.save()
        else:
            published_update = existing_update
        published_update.audience_relationships.set([investor_rel])
        published_update.published_recipients.set([investor_rel])

        # Published Announcement
        existing_announcement = InvestorUpdate.objects.filter(
            organization=organization,
            project=road_project,
            title="BSK City — Phase 1 Infrastructure Mobilization",
            status=InvestorUpdate.Status.PUBLISHED,
        ).first()
        if existing_announcement is None:
            announcement = InvestorUpdate(
                organization=organization,
                project=road_project,
                content_type=InvestorUpdate.ContentType.ANNOUNCEMENT,
                title="BSK City — Phase 1 Infrastructure Mobilization",
                body=(
                    "Welcome to the BSK City Investor Portal. Phase 1 infrastructure works are "
                    "actively underway in Kpeve, Volta Region. Verified milestone progress, "
                    "approved updates, and disclosed project documents are published here by "
                    "BSK City Executive Management."
                ),
                status=InvestorUpdate.Status.PUBLISHED,
                revision_number=1,
                author=users["project-manager"],
                submitted_at=timezone.now(),
                reviewed_by=users["executive-management"],
                reviewed_at=timezone.now(),
                published_by=users["executive-management"],
                published_at=timezone.now(),
            )
            announcement.save()
        else:
            announcement = existing_announcement
        announcement.audience_relationships.set([investor_rel])
        announcement.published_recipients.set([investor_rel])

        self.stdout.write(self.style.SUCCESS(
            "BSK City demo data ready. Sign in with any EVO-UAT-LiveInput.md account:"
        ))
        self.stdout.write("Organization: BSK City (bsk-city)")
        self.stdout.write(f"Password for all seeded accounts: {password}")
        self.stdout.write("Sites: North Yard and South Yard in each project")
        for username in (
            "platform.admin   (Super Administrator)",
            "kofi.mensah      (Executive Management)",
            "ama.boateng      (Project Manager)",
            "kweku.asante     (Site Engineer / Supervisor)",
            "efua.quaye       (Procurement Officer)",
            "yaw.darko        (Finance Officer)",
            "kofi.acheampong  (Contractor — RD-001 only)",
            "nana.adjei       (Investor — RD-001)",
            "kwame.osei       (Investor — Phase 1 Development)",
        ):
            self.stdout.write(f"- {username}")
