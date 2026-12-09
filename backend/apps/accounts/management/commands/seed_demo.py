from datetime import date, time, timedelta
from decimal import Decimal
from struct import pack
from zlib import compress, crc32

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Role, RoleAssignment
from apps.contractors.models import Contract, ContractorProgressSubmission
from apps.documents.models import Document, DocumentCategory
from apps.documents.services import create_document_version
from apps.finance.models import (
    ApprovalDefinition,
    BudgetCategory,
    Expense,
    PaymentRequest,
    ProjectBudget,
)
from apps.finance.approval_workflow import active_request_for, create_approval_request
from apps.issues.models import Issue, Risk
from apps.inventory.models import Material, MaterialAllocation, StockBalance, StockLocation
from apps.inventory.services import consume_material_allocation, create_material_allocation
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
from apps.quality.models import CorrectiveAction, QualityInspection
from apps.projects.models import (
    Contractor,
    Development,
    DevelopmentPhase,
    Milestone,
    Project,
    ProjectCategory,
    ProjectContractor,
    ProjectTeamMember,
    Task,
    TaskDependency,
    WorkPackage,
)
from apps.site_operations.models import (
    AttendanceRecord,
    MaterialConsumption,
    SiteReport,
    SiteReportAttachment,
    SiteReportActivity,
    WorkforceDeployment,
)
from apps.workforce.models import Worker
from config.file_storage import store_uploaded_file


DEMO_PASSWORD = "Demo-Access-2026"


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


def ensure_demo_site_report_attachment(report, uploader):
    file_name = "demo-site-evidence.png"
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
        "description": "Synthetic site photo for upload and evidence demonstration.",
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
    help = "Creates or refreshes clearly labeled synthetic demo data for local visualization."

    def add_arguments(self, parser):
        parser.add_argument(
            "--password",
            default=DEMO_PASSWORD,
            help="Password for demo accounts.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        password = options["password"]
        today = timezone.localdate()

        organization, _ = Organization.objects.update_or_create(
            code="bsk-city-demo",
            defaults={
                "name": "BSK City Demo Workspace",
                "description": "Synthetic visualization data. Not a verified BSK City operating record.",
                "is_active": True,
            },
        )
        demo_departments = {}
        for code, name in (
            ("demo-projects", "Demo Projects Department"),
            ("demo-building", "Demo Building Works Department"),
            ("demo-utilities", "Demo Utilities Department"),
            ("demo-commercial", "Demo Commercial Works Department"),
        ):
            demo_departments[code], _ = Department.objects.update_or_create(
                organization=organization,
                code=code,
                defaults={"name": name, "is_active": True},
            )
        document_categories = {}
        for code, name in (
            ("drawings", "Drawings"),
            ("technical-specifications", "Technical Specifications"),
            ("inspection-reports", "Inspection Reports"),
            ("site-photographs", "Site Photographs"),
            ("procurement-documents", "Procurement Documents"),
            ("financial-documents", "Financial Documents"),
            ("handover-documents", "Handover Documents"),
        ):
            category, _ = DocumentCategory.objects.update_or_create(
                organization=organization,
                code=code,
                defaults={
                    "name": name,
                    "description": "Synthetic document category for local demonstrations.",
                    "is_active": True,
                },
            )
            document_categories[code] = category

        users = {}
        for username, role_code, first_name, last_name in (
            ("demo.executive", "executive-management", "Executive", "Demo"),
            ("demo.manager", "project-manager", "Project", "Manager"),
            ("demo.engineer", "site-engineer-supervisor", "Site", "Engineer"),
            ("demo.procurement", "procurement-officer", "Procurement", "Officer"),
            ("demo.finance", "finance-officer", "Finance", "Officer"),
        ):
            user_model = get_user_model()
            user, created = user_model.objects.update_or_create(
                username=username,
                defaults={
                    "email": f"{username}@demo.bsk.local",
                    "first_name": first_name,
                    "last_name": last_name,
                    "is_active": True,
                },
            )
            if created:
                user.set_password(password)
            else:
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

        development_specs = (
            ("demo-phase-one", "Demo Phase 1 - Infrastructure", "Kpeve demo district"),
            ("demo-phase-two", "Demo Phase 2 - Buildings", "Kpeve demo district"),
        )
        developments = {}
        for code, name, location in development_specs:
            developments[code], _ = Development.objects.update_or_create(
                organization=organization,
                code=code,
                defaults={
                    "name": name,
                    "description": "Synthetic development record for UI visualization.",
                    "location": location,
                    "is_active": True,
                },
            )

        phase_specs = (
            (developments["demo-phase-one"], "demo-preconstruction", "Demo Pre-Construction", 1, "completed"),
            (developments["demo-phase-one"], "demo-phase-one-active", "Demo Active Infrastructure", 2, "active"),
            (developments["demo-phase-two"], "demo-building-works", "Demo Building Works", 1, "active"),
        )
        phases = {}
        for development, code, name, sequence, status in phase_specs:
            phases[code], _ = DevelopmentPhase.objects.update_or_create(
                development=development,
                code=code,
                defaults={
                    "name": name,
                    "description": "Synthetic phase record.",
                    "sequence": sequence,
                    "start_date": today - timedelta(days=120),
                    "end_date": today + timedelta(days=180),
                    "status": status,
                    "is_active": True,
                },
            )

        category_specs = (
            ("demo-road", "road-construction", "Demo Road Construction"),
            ("demo-residential", "residential-construction", "Demo Residential Construction"),
            ("demo-commercial", "commercial-construction", "Demo Commercial Construction"),
            ("demo-utilities", "utilities", "Demo Utilities"),
        )
        categories = {}
        for code, fallback_code, name in category_specs:
            category = ProjectCategory.objects.filter(
                organization=organization,
                code=fallback_code,
            ).first()
            if category is None:
                category, _ = ProjectCategory.objects.update_or_create(
                    organization=organization,
                    code=code,
                    defaults={"name": name, "is_active": True},
                )
            categories[code] = category

        project_specs = (
            ("DEMO-RD-001", "Demo Internal Road Network", "demo-road", "demo-phase-one-active", "in_progress", "high", Decimal("480000.00"), 62),
            ("DEMO-BLD-001", "Demo Residential Block A", "demo-residential", "demo-building-works", "in_progress", "critical", Decimal("920000.00"), 48),
            ("DEMO-UTL-001", "Demo Water and Drainage Upgrade", "demo-utilities", "demo-phase-one-active", "at_risk", "high", Decimal("315000.00"), 35),
            ("DEMO-COM-001", "Demo Community Commercial Hub", "demo-commercial", "demo-building-works", "planning", "medium", Decimal("650000.00"), 12),
        )
        projects = {}
        for code, name, category_code, phase_code, status, priority, budget, progress in project_specs:
            project, _ = Project.objects.update_or_create(
                organization=organization,
                code=code,
                defaults={
                    "development_phase": phases[phase_code],
                    "category": categories[category_code],
                    "name": name,
                    "description": "Synthetic project record used only to demonstrate BSK construction workflows.",
                    "objectives": "Visualize planning, site reporting, procurement, finance, and delivery.",
                    "location": "Kpeve Demo Site",
                    "project_manager": users["project-manager"],
                    "start_date": today - timedelta(days=90),
                    "planned_completion_date": today - timedelta(days=14) if code == "DEMO-UTL-001" else today + timedelta(days=180),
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
                defaults={"role_title": "Demo Project Manager", "status": "active", "start_date": today - timedelta(days=90)},
            )

        Issue.objects.update_or_create(
            project=projects["DEMO-RD-001"],
            title="Demo supplier delivery coordination",
            defaults={
                "description": "A synthetic issue used to demonstrate the project governance register.",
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
            project=projects["DEMO-UTL-001"],
            title="Demo utility relocation schedule risk",
            defaults={
                "description": "Synthetic risk data for visualizing project risk exposure.",
                "category": Risk.Category.SCHEDULE,
                "likelihood": 4,
                "impact": 4,
                "status": Risk.Status.MONITORING,
                "mitigation_plan": "Coordinate the utility relocation sequence with the local provider.",
                "assigned_to": users["project-manager"],
                "due_date": today + timedelta(days=14),
                "reported_by": users["project-manager"],
            },
        )
        QualityInspection.objects.update_or_create(
            project=projects["DEMO-RD-001"],
            title="Demo concrete surface quality inspection",
            defaults={
                "inspection_type": QualityInspection.InspectionType.QUALITY,
                "inspection_date": today - timedelta(days=2),
                "location": "Demo road section A",
                "scope": "Synthetic inspection of a completed concrete surface.",
                "findings": "Surface is level with no visible voids.",
                "outcome": QualityInspection.Outcome.PASS,
                "inspected_by": users["project-manager"],
            },
        )
        demo_document, _ = Document.objects.update_or_create(
            project=projects["DEMO-RD-001"],
            title="Demo site progress photograph",
            defaults={
                "category": document_categories["site-photographs"],
                "description": "Synthetic project photograph for document versioning demonstration.",
                "created_by": users["project-manager"],
            },
        )
        if demo_document.latest_version == 0:
            create_document_version(
                demo_document,
                ContentFile(
                    synthetic_demo_png(),
                    name="demo-site-progress.png",
                ),
                users["project-manager"],
                "Initial synthetic demonstration version.",
            )
        safety_inspection, _ = QualityInspection.objects.update_or_create(
            project=projects["DEMO-UTL-001"],
            title="Demo site access safety inspection",
            defaults={
                "inspection_type": QualityInspection.InspectionType.SAFETY,
                "inspection_date": today - timedelta(days=1),
                "location": "Demo utility work area",
                "scope": "Synthetic inspection of access and temporary barriers.",
                "findings": "Temporary edge protection needs a follow-up check.",
                "outcome": QualityInspection.Outcome.FOLLOW_UP,
                "inspected_by": users["project-manager"],
            },
        )
        CorrectiveAction.objects.update_or_create(
            project=projects["DEMO-UTL-001"],
            title="Demo temporary edge protection follow-up",
            defaults={
                "quality_inspection": safety_inspection,
                "description": "Recheck the temporary edge protection after the site access work.",
                "assigned_to": users["project-manager"],
                "due_date": today + timedelta(days=5),
                "status": CorrectiveAction.Status.OPEN,
                "reported_by": users["project-manager"],
            },
        )

        for project_code, project in projects.items():
            package_specs = (
                ("WP-01", "Demo Site Preparation", 1, "completed"),
                ("WP-02", "Demo Core Construction", 2, "in_progress"),
                ("WP-03", "Demo Finishing and Handover", 3, "planned"),
            )
            for package_code_suffix, package_name, sequence, package_status in package_specs:
                package, _ = WorkPackage.objects.update_or_create(
                    project=project,
                    code=f"{project_code}-{package_code_suffix}",
                    defaults={
                        "name": package_name,
                        "description": "Synthetic work package for UI demonstration.",
                        "sequence": sequence,
                        "status": package_status,
                        "start_date": today - timedelta(days=75 - (sequence * 15)),
                        "planned_completion_date": today + timedelta(days=30 * sequence),
                        "approved_budget": project.approved_budget / 3,
                        "is_active": True,
                    },
                )
                task, _ = Task.objects.update_or_create(
                    project=project,
                    work_package=package,
                    code=f"{project_code}-{package_code_suffix}-TASK",
                    defaults={
                        "name": f"{package_name} Activity",
                        "description": "Synthetic activity record.",
                        "sequence": 1,
                        "assigned_to": users["site-engineer-supervisor"],
                        "status": "completed" if package_status == "completed" else "in_progress" if package_status == "in_progress" else "not_started",
                        "priority": "high" if package_status == "in_progress" else "medium",
                        "start_date": today - timedelta(days=30),
                        "planned_completion_date": today - timedelta(days=3) if project_code == "DEMO-UTL-001" and package_code_suffix == "WP-02" else today + timedelta(days=30),
                        "progress_percent": 100 if package_status == "completed" else 55 if package_status == "in_progress" else 0,
                        "is_active": True,
                    },
                )
            package_tasks = list(project.tasks.filter(is_active=True).order_by("work_package__sequence", "sequence"))
            if len(package_tasks) >= 2:
                TaskDependency.objects.update_or_create(
                    predecessor=package_tasks[0],
                    successor=package_tasks[1],
                    defaults={
                        "dependency_type": "finish_to_start",
                        "lag_days": 0,
                    },
                )
            if len(package_tasks) >= 3:
                TaskDependency.objects.update_or_create(
                    predecessor=package_tasks[1],
                    successor=package_tasks[2],
                    defaults={
                        "dependency_type": "finish_to_start",
                        "lag_days": 2,
                    },
                )

            Milestone.objects.update_or_create(
                project=project,
                code=f"{project_code}-MILESTONE",
                defaults={
                    "work_package": project.work_packages.filter(sequence=2).first(),
                    "name": f"{project.name} - Demo Control Milestone",
                    "description": "Synthetic milestone for visualization.",
                    "target_date": today + timedelta(days=14) if project_code == "DEMO-RD-001" else today + timedelta(days=45),
                    "achieved_date": None,
                    "status": "at_risk" if project.status == "at_risk" else "planned",
                    "is_active": True,
                },
            )

        for index, project in enumerate(projects.values()):
            report_statuses = ("approved", "submitted", "draft")
            report_status = report_statuses[index % len(report_statuses)]
            report, _ = SiteReport.objects.update_or_create(
                project=project,
                report_type="daily",
                report_date=today - timedelta(days=index),
                defaults={
                    "weather": "Clear, 30 degrees C",
                    "work_summary": "Synthetic daily work summary for interface demonstration.",
                    "work_in_progress": "Surveying, structural activity, and site coordination.",
                    "challenges": "Monitor material movement and site access.",
                    "delays": "No confirmed operational delay." if index != 2 else "Awaiting inspection confirmation.",
                    "safety_observations": "PPE check and site housekeeping observed.",
                    "quality_observations": "Quality inspection records pending formal review.",
                    "supervisor_comment": "Synthetic demonstration report.",
                    "status": report_status,
                    "submitted_by": users["site-engineer-supervisor"],
                    "submitted_at": timezone.now() if report_status != "draft" else None,
                    "reviewed_by": users["project-manager"] if report_status == "approved" else None,
                    "reviewed_at": timezone.now() if report_status == "approved" else None,
                },
            )
            SiteReportActivity.objects.update_or_create(
                report=report,
                sequence=1,
                defaults={
                    "work_package": project.work_packages.first(),
                    "description": "Demo field activity",
                    "work_completed": "Preparatory and in-progress work completed.",
                    "work_in_progress": "Ongoing construction activity.",
                    "quantity": Decimal("1.00"),
                    "unit": "lot",
                },
            )
            if report_status == "draft":
                ensure_demo_site_report_attachment(
                    report,
                    users["site-engineer-supervisor"],
                )

        ApprovalDefinition.objects.filter(
            organization=organization,
            name__startswith="Demo ",
        ).update(is_active=False)
        budget_categories = {}
        for index, project in enumerate(projects.values(), start=1):
            budget_category, _ = BudgetCategory.objects.update_or_create(
                organization=organization,
                code=f"demo-{index}",
                defaults={"name": f"Demo Category {index}", "description": "Synthetic budget category.", "is_active": True},
            )
            budget_categories[project.code] = budget_category
            budget, _ = ProjectBudget.objects.update_or_create(
                project=project,
                defaults={
                    "original_amount": project.approved_budget,
                    "current_amount": project.approved_budget,
                    "currency": "GHS",
                    "status": "approved",
                    "notes": "Synthetic approved budget.",
                    "created_by": users["finance-officer"],
                },
            )
            Expense.objects.update_or_create(
                project=project,
                reference=f"DEMO-EXP-{index:03}",
                defaults={
                    "category": budget_category,
                    "description": "Synthetic project expense",
                    "amount": (project.approved_budget * Decimal("0.08")).quantize(Decimal("0.01")),
                    "incurred_on": today - timedelta(days=10 * index),
                    "status": "approved",
                    "created_by": users["finance-officer"],
                    "reviewed_by": users["project-manager"],
                },
            )
            for record_type, permission_code in (
                ("budget", "budgets-approve"),
                ("budget_revision", "budgets-approve"),
                ("expense", "payments-approve"),
                ("payment_request", "payments-approve"),
            ):
                ApprovalDefinition.objects.update_or_create(
                    organization=organization,
                    record_type=record_type,
                    name=f"Demo {record_type.replace('_', ' ')} approval",
                    defaults={
                        "minimum_amount": Decimal("0"),
                        "maximum_amount": None,
                        "approver_permission": permission_code,
                        "approval_level": 1,
                        "is_active": True,
                        "created_by": users["finance-officer"],
                    },
                )

        road_project = projects["DEMO-RD-001"]
        road_budget_category = budget_categories[road_project.code]
        month_index = today.year * 12 + today.month - 1 - 5
        for offset in range(6):
            current_month = month_index + offset
            year = current_month // 12
            month = current_month % 12 + 1
            incurred_on = date(year, month, min(today.day, 28))
            Expense.objects.update_or_create(
                project=road_project,
                reference=f"DEMO-EXP-TREND-{year:04d}{month:02d}",
                defaults={
                    "category": road_budget_category,
                    "description": "Synthetic monthly road works expenditure for dashboard trend.",
                    "amount": Decimal("12500.00") + Decimal(offset * 1750),
                    "incurred_on": incurred_on,
                    "status": Expense.Status.APPROVED,
                    "created_by": users["finance-officer"],
                    "reviewed_by": users["project-manager"],
                },
            )

        pending_payment, _ = PaymentRequest.objects.update_or_create(
            project=road_project,
            invoice_reference="DEMO-PAY-001",
            defaults={
                "category": road_budget_category,
                "contract": None,
                "payee_name": "Demo Road Works Supplier",
                "description": "Synthetic outstanding payment request for dashboard demonstration.",
                "amount": Decimal("18500.00"),
                "requested_on": today - timedelta(days=3),
                "due_date": today + timedelta(days=12),
                "status": PaymentRequest.Status.SUBMITTED,
                "requested_by": users["finance-officer"],
                "reviewed_by": None,
                "decision_note": "",
            },
        )
        if not active_request_for(pending_payment):
            create_approval_request(pending_payment, users["finance-officer"])

        supplier, _ = Supplier.objects.update_or_create(
            organization=organization,
            code="DEMO-SUP-001",
            defaults={
                "name": "Demo Construction Supplies Ltd",
                "contact_person": "Demo Supplier",
                "email": "supplies@demo.bsk.local",
                "phone": "+233 000 000 000",
                "status": "active",
            },
        )
        warehouse, _ = StockLocation.objects.update_or_create(
            organization=organization,
            code="DEMO-WH-001",
            defaults={"name": "Demo Central Warehouse", "location_type": "warehouse", "address": "Synthetic warehouse location", "is_active": True},
        )
        materials_by_code = {}
        for code, name, unit, category, quantity, cost in (
            ("DEMO-CEM", "Demo Cement", "bag", "Concrete", 420, Decimal("95.00")),
            ("DEMO-RBS", "Demo Reinforcement Bar", "length", "Steel", 260, Decimal("180.00")),
            ("DEMO-BLK", "Demo Blocks", "piece", "Masonry", 9000, Decimal("4.50")),
        ):
            material, _ = Material.objects.update_or_create(
                organization=organization,
                code=code,
                defaults={
                    "supplier": supplier,
                    "name": name,
                    "category": category,
                    "description": "Synthetic catalogue material.",
                    "unit_of_measure": unit,
                    "unit_cost": cost,
                    "reorder_threshold": Decimal("50"),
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
            project_locations[project_code], _ = StockLocation.objects.update_or_create(
                organization=organization,
                code=f"{project_code}-SITE",
                defaults={
                    "project": project,
                    "name": f"{project.name} Site Store",
                    "location_type": StockLocation.LocationType.SITE,
                    "address": "Synthetic project stock location.",
                    "is_active": True,
                },
            )

        road_project = projects["DEMO-RD-001"]
        cement = materials_by_code["DEMO-CEM"]
        reinforcement = materials_by_code["DEMO-RBS"]
        engineer = users["site-engineer-supervisor"]
        procurement_user = users["procurement-officer"]
        executive = users["executive-management"]
        workflow_time = timezone.now()

        def ensure_material_request(purpose, material, quantity, status):
            reviewed = status == MaterialRequest.Status.APPROVED
            material_request, _ = MaterialRequest.objects.get_or_create(
                project=road_project,
                requested_by=engineer,
                purpose=purpose,
                defaults={
                    "need_by": today + timedelta(days=7),
                    "priority": MaterialRequest.Priority.HIGH,
                    "status": status,
                    "submitted_at": workflow_time,
                    "reviewed_by": procurement_user if reviewed else None,
                    "reviewed_at": workflow_time if reviewed else None,
                    "reviewer_comment": "Approved for synthetic workflow demonstration." if reviewed else "",
                },
            )
            request_line, _ = MaterialRequestLine.objects.get_or_create(
                request=material_request,
                material=material,
                defaults={
                    "material_name": material.name,
                    "unit_of_measure": material.unit_of_measure,
                    "quantity": quantity,
                    "notes": "Synthetic site material requirement.",
                },
            )
            return material_request, request_line

        ensure_material_request(
            "Synthetic road materials request awaiting procurement review.",
            cement,
            Decimal("45.000"),
            MaterialRequest.Status.SUBMITTED,
        )
        purchase_review_request, purchase_review_line = ensure_material_request(
            "Synthetic reinforcement request awaiting purchase approval.",
            reinforcement,
            Decimal("24.000"),
            MaterialRequest.Status.APPROVED,
        )
        order_request, order_request_line = ensure_material_request(
            "Synthetic cement request for order and stock traceability.",
            cement,
            Decimal("40.000"),
            MaterialRequest.Status.APPROVED,
        )

        purchase_review, _ = PurchaseRequest.objects.get_or_create(
            material_request=purchase_review_request,
            defaults={
                "created_by": engineer,
                "status": PurchaseRequest.Status.SUBMITTED,
                "notes": "Synthetic purchase request awaiting executive review.",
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
                "created_by": engineer,
                "status": PurchaseRequest.Status.APPROVED,
                "notes": "Synthetic approved purchase request.",
                "submitted_at": workflow_time,
                "reviewed_by": executive,
                "reviewed_at": workflow_time,
                "reviewer_comment": "Approved for synthetic stock traceability.",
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
            order_number="DEMO-PO-001",
            defaults={
                "purchase_request": approved_purchase,
                "order_date": today - timedelta(days=2),
                "expected_delivery_date": today,
                "status": PurchaseOrder.Status.ISSUED,
                "notes": "Synthetic issued purchase order.",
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
            delivery_note_number="DEMO-DN-001",
            defaults={
                "delivery_date": today,
                "status": Delivery.Status.DRAFT,
                "notes": "Synthetic delivery awaiting goods receipt.",
                "created_by": procurement_user,
            },
        )
        GoodsReceivedLine.objects.get_or_create(
            delivery=delivery,
            purchase_order_line=order_line,
            defaults={
                "material": cement,
                "material_name": cement.name,
                "unit_of_measure": cement.unit_of_measure,
                "accepted_quantity": Decimal("28.000"),
                "rejected_quantity": Decimal("2.000"),
                "notes": "Synthetic receipt quantities.",
            },
        )

        allocation_notes = "Synthetic roadworks allocation for visualization."
        allocation = MaterialAllocation.objects.filter(
            project=road_project,
            material=cement,
            notes=allocation_notes,
        ).first()
        if allocation is None:
            allocation = create_material_allocation(
                project=road_project,
                material=cement,
                source_location=warehouse,
                destination_location=project_locations["DEMO-RD-001"],
                purchase_request_line=approved_purchase_line,
                quantity=Decimal("20.000"),
                actor=procurement_user,
                notes=allocation_notes,
            )

        consumption_date = today - timedelta(days=1)
        consumption_notes = "Synthetic cement consumption for road foundation work."
        consumption, created = MaterialConsumption.objects.get_or_create(
            allocation=allocation,
            consumption_date=consumption_date,
            notes=consumption_notes,
            defaults={
                "project": road_project,
                "material_name": cement.name,
                "material_identifier": cement.code,
                "quantity": Decimal("5.000"),
                "unit": cement.unit_of_measure,
                "recorded_by": engineer,
            },
        )
        if created:
            consumption.stock_movement = consume_material_allocation(
                allocation=allocation,
                quantity=consumption.quantity,
                actor=engineer,
                reference=f"consumption:{consumption.pk}",
                notes=consumption.notes,
            )
            consumption.save(update_fields=("stock_movement", "updated_at"))

        for index, project in enumerate(projects.values(), start=1):
            worker, _ = Worker.objects.update_or_create(
                organization=organization,
                employee_id=f"DEMO-WKR-{index:03}",
                defaults={
                    "department": demo_departments[(
                        "demo-projects", "demo-building", "demo-utilities", "demo-commercial"
                    )[index - 1]],
                    "first_name": f"Worker",
                    "last_name": f"{index}",
                    "job_title": "Demo Construction Worker",
                    "employment_type": "contract",
                    "status": "active",
                    "is_active": True,
                    "notes": "Synthetic visualization worker.",
                },
            )
            deployment_date = today - timedelta(days=1)
            deployment, _ = WorkforceDeployment.objects.update_or_create(
                project=project,
                worker=worker,
                deployment_date=deployment_date,
                defaults={
                    "user": None,
                    "report": None,
                    "role_title": worker.job_title,
                    "shift": "Day",
                    "notes": "Synthetic crew deployment for visualization.",
                },
            )
            AttendanceRecord.objects.update_or_create(
                deployment=deployment,
                report=None,
                attendance_date=deployment_date,
                defaults={
                    "status": AttendanceRecord.Status.PRESENT,
                    "check_in": time(7, 30),
                    "check_out": time(16, 0),
                    "hours_worked": Decimal("8.50"),
                    "notes": "Synthetic attendance record for visualization.",
                    "recorded_by": users["project-manager"],
                },
            )
            contractor, _ = Contractor.objects.update_or_create(
                organization=organization,
                code=f"DEMO-CON-{index:03}",
                defaults={
                    "name": f"Demo Contractor {index}",
                    "description": "Synthetic contractor organization.",
                    "contact_name": "Demo Representative",
                    "is_active": True,
                },
            )
            assignment, _ = ProjectContractor.objects.update_or_create(
                project=project,
                contractor=contractor,
                defaults={
                    "role_title": "Demo Works Contractor",
                    "scope_of_work": "Synthetic assigned construction work.",
                    "start_date": today - timedelta(days=60),
                    "end_date": today + timedelta(days=120),
                    "status": "active",
                },
            )
            contract, _ = Contract.objects.update_or_create(
                assignment=assignment,
                contract_number=f"DEMO-CTR-{index:03}",
                defaults={
                    "contract_type": "lump_sum",
                    "description": "Synthetic contract for interface demonstration.",
                    "value": (project.approved_budget * Decimal("0.35")).quantize(Decimal("0.01")),
                    "start_date": today - timedelta(days=60),
                    "end_date": today + timedelta(days=120),
                    "status": "active",
                },
            )
            progress_status = {
                1: ContractorProgressSubmission.Status.APPROVED,
                2: ContractorProgressSubmission.Status.SUBMITTED,
                3: ContractorProgressSubmission.Status.RETURNED,
            }.get(index, ContractorProgressSubmission.Status.DRAFT)
            ContractorProgressSubmission.objects.update_or_create(
                contract=contract,
                period_start=today - timedelta(days=14),
                period_end=today - timedelta(days=7),
                defaults={
                    "completion_percent": Decimal(str(index * 10)),
                    "description": "Synthetic contractor progress claim for visualization.",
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
                        "Synthetic reviewer feedback for the returned claim."
                        if progress_status == ContractorProgressSubmission.Status.RETURNED
                        else ""
                    ),
                },
            )

        contractor_user, _ = get_user_model().objects.update_or_create(
            username="demo.contractor",
            defaults={
                "email": "demo.contractor@demo.bsk.local",
                "first_name": "Demo",
                "last_name": "Contractor",
                "is_active": True,
            },
        )
        contractor_user.set_password(password)
        contractor_user.save()
        RoleAssignment.objects.update_or_create(
            user=contractor_user,
            role=Role.objects.get(code="contractor-subcontractor"),
            organization=organization,
            project_id=projects["DEMO-RD-001"].pk,
        )
        road_contract = Contract.objects.get(
            assignment__project=projects["DEMO-RD-001"],
        )
        ContractorProgressSubmission.objects.update_or_create(
            contract=road_contract,
            period_start=today - timedelta(days=6),
            period_end=today - timedelta(days=1),
            defaults={
                "completion_percent": Decimal("25.00"),
                "description": "Synthetic roadworks progress claim ready for contractor submission.",
                "created_by": contractor_user,
                "status": ContractorProgressSubmission.Status.DRAFT,
                "submitted_by": None,
                "submitted_at": None,
                "reviewed_by": None,
                "reviewed_at": None,
                "reviewer_comment": "",
            },
        )

        self.stdout.write(self.style.SUCCESS(
            "Demo data ready. Sign in with one of these synthetic accounts:"
        ))
        self.stdout.write("Organization: BSK City Demo Workspace")
        self.stdout.write(f"Password for all demo accounts: {password}")
        for username in (
            "demo.executive",
            "demo.manager",
            "demo.engineer",
            "demo.procurement",
            "demo.finance",
            "demo.contractor",
        ):
            self.stdout.write(f"- {username}")
