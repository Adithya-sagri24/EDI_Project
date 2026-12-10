from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.exceptions import PermissionDenied
from django.contrib.auth.models import User
from django.db.models import Q, Count
from django.http import JsonResponse
from django.urls import reverse
from .models import UserProfile, Audit, Finding, ActionItem, ComplianceRule
from .forms import ActionItemForm, AUDITOR_OPTIONS, AuditForm, ComplianceRuleForm, FindingForm


def get_user_role(user):
    """
    Resolve the authenticated user's role from the database-backed profile.
    """
    if user.is_authenticated and hasattr(user, 'profile'):
        return user.profile.role or None
    return None


class RoleBasedLoginView(LoginView):
    """Send each authenticated role to its own landing page."""

    template_name = 'audits/login.html'

    def get_success_url(self):
        landing_pages = {
            'admin': 'admin_dashboard',
            'auditor': 'audit_list',
            'user': 'action_item_list',
        }
        role = get_user_role(self.request.user)
        return reverse(landing_pages.get(role, 'role_error'))


def admin_required(view_func):
    """
    Decorator to restrict view access to Admin role users only.
    """
    @login_required
    def _wrapped_view(request, *args, **kwargs):
        role = get_user_role(request.user)
        if role == 'admin' or request.user.is_superuser:
            return view_func(request, *args, **kwargs)
        return redirect('access_denied')
    return _wrapped_view


def home(request):
    """
    Landing / Welcome page view for Audit & Compliance Management System.
    """
    return render(request, 'audits/home.html')


def role_error(request):
    """Display the account configuration error for users without a role."""
    return render(request, 'audits/role_error.html', status=403)


def access_denied(request):
    """Display the authorization error page for blocked requests."""
    return render(request, 'audits/access_denied.html', status=403)


@admin_required
def admin_dashboard(request):
    """
    Admin Dashboard View - Master Access Screen.
    Displays summary KPI cards, filter bar, and complete master table of all audits from DB.
    """
    audit_type_filter = request.GET.get('audit_type', 'all')
    status_filter = request.GET.get('status', 'all')
    start_date = request.GET.get('start_date', '')
    end_date = request.GET.get('end_date', '')

    audits_qs = Audit.objects.all()

    if audit_type_filter != 'all':
        audits_qs = audits_qs.filter(type__iexact=audit_type_filter)
    if status_filter != 'all':
        formatted_status = status_filter.replace('_', ' ')
        audits_qs = audits_qs.filter(status__iexact=formatted_status)
    if start_date:
        audits_qs = audits_qs.filter(date__gte=start_date)
    if end_date:
        audits_qs = audits_qs.filter(date__lte=end_date)

    total_audits = Audit.objects.count()
    internal_audits = Audit.objects.filter(type='Internal').count()
    external_audits = Audit.objects.filter(type='External').count()
    pending_action_items = ActionItem.objects.exclude(status='Done').count()

    context = {
        'audits': audits_qs,
        'total_audits': total_audits,
        'internal_audits': internal_audits,
        'external_audits': external_audits,
        'pending_action_items': pending_action_items,
        'selected_audit_type': audit_type_filter,
        'selected_status': status_filter,
        'start_date': start_date,
        'end_date': end_date,
    }
    return render(request, 'audits/admin_dashboard.html', context)


@login_required
def audit_list(request):
    """
    General Audit List View.
    Displays audits filtered from DB based on role:
    - Admin sees: All audits (Internal & External).
    - Auditor sees: Audits assigned to them or Internal audits.
    - Regular User sees: Departmental / read-only audits.
    """
    user_role = get_user_role(request.user)

    audit_type_filter = request.GET.get('audit_type', 'all')
    status_filter = request.GET.get('status', 'all')
    search_query = request.GET.get('q', '')

    audits_qs = Audit.objects.all()

    if user_role == 'auditor':
        audits_qs = audits_qs.filter(auditor=request.user)
    elif user_role == 'user':
        if hasattr(request.user, 'profile') and request.user.profile.department:
            audits_qs = audits_qs.filter(department__icontains=request.user.profile.department)

    if audit_type_filter != 'all':
        audits_qs = audits_qs.filter(type__iexact=audit_type_filter)
    if status_filter != 'all':
        formatted_status = status_filter.replace('_', ' ')
        audits_qs = audits_qs.filter(status__iexact=formatted_status)
    if search_query:
        audits_qs = audits_qs.filter(Q(title__icontains=search_query) | Q(id__icontains=search_query) | Q(department__icontains=search_query))

    context = {
        'audits': audits_qs,
        'total_count': audits_qs.count(),
        'selected_audit_type': audit_type_filter,
        'selected_status': status_filter,
        'search_query': search_query,
        'user_role': user_role,
    }
    return render(request, 'audits/audit_list.html', context)


@login_required
def audit_create(request):
    """
    Create Audit View.
    Handles form submission to schedule/create a new Audit instance in the database.
    """
    if get_user_role(request.user) == 'user':
        return redirect('access_denied')

    form = AuditForm(request.POST or None, initial={'audit_type': 'Internal'})
    if request.method == 'POST' and form.is_valid():
        count = Audit.objects.count() + 1
        audit_id = f"AUD-2026-{count:03d}"
        audit = form.save(commit=False)
        audit.id = audit_id
        assigned_auditor = form.cleaned_data['assigned_auditor']
        audit.auditor = request.user if request.user.username in assigned_auditor else None
        audit.save()
        return redirect('audit_detail', audit_id=audit.id)

    return render(request, 'audits/audit_create.html', {
        'form': form,
        'is_edit': False,
        'auditor_options': AUDITOR_OPTIONS,
    })


@login_required
def audit_edit(request, audit_id):
    """Edit an audit when the user is an admin or its assigned auditor."""
    audit = get_object_or_404(Audit, id=audit_id)
    role = get_user_role(request.user)
    if role == 'user' or (role == 'auditor' and audit.auditor_id != request.user.id):
        return redirect('access_denied')

    form = AuditForm(request.POST or None, instance=audit)
    if request.method == 'POST' and form.is_valid():
        updated_audit = form.save(commit=False)
        assigned_auditor = form.cleaned_data['assigned_auditor']
        if assigned_auditor == audit.auditor_name:
            updated_audit.auditor = audit.auditor
        else:
            updated_audit.auditor = User.objects.filter(username__iexact=assigned_auditor).first()
        updated_audit.save()
        return redirect('audit_detail', audit_id=updated_audit.id)

    return render(request, 'audits/audit_edit.html', {
        'form': form,
        'is_edit': True,
        'audit': audit,
        'auditor_options': AUDITOR_OPTIONS,
    })


@login_required
def audit_detail(request, audit_id):
    """
    Audit Detail View.
    Fetches specific Audit record from DB along with its findings list.
    """
    audit = get_object_or_404(Audit, id=audit_id)
    if get_user_role(request.user) == 'auditor' and audit.auditor_id != request.user.id:
        return redirect('access_denied')
    findings = audit.findings.all()
    finding_count = findings.count()
    if audit.status == 'Scheduled' and audit.date <= date.today():
        status_hint = {
            'style': 'warning',
            'message': "This audit's scheduled date has passed. Consider updating the status to 'In Progress'.",
            'action_label': 'Mark as In Progress',
            'action_status': 'In Progress',
        }
    elif audit.status == 'In Progress' and finding_count > 0 and not findings.exclude(status='Resolved').exists():
        status_hint = {
            'style': 'success',
            'message': "All findings for this audit are resolved. Consider marking this audit as 'Completed'.",
            'action_label': 'Mark as Completed',
            'action_status': 'Completed',
        }
    elif audit.status in ['In Progress', 'Completed'] and finding_count == 0:
        status_hint = {
            'style': 'info',
            'message': 'No findings have been recorded for this audit yet.',
        }
    else:
        status_hint = None

    context = {
        'audit': audit,
        'findings': findings,
        'status_hint': status_hint,
    }
    return render(request, 'audits/audit_detail.html', context)


@login_required
def update_audit_status(request, audit_id):
    """Apply an explicitly requested audit status change from the detail hint."""
    audit = get_object_or_404(Audit, id=audit_id)
    role = get_user_role(request.user)
    if role == 'user' or (role == 'auditor' and audit.auditor_id != request.user.id):
        return redirect('access_denied')
    if request.method == 'POST' and request.POST.get('status') in ['In Progress', 'Completed']:
        audit.status = request.POST['status']
        audit.save(update_fields=['status'])
    return redirect('audit_detail', audit_id=audit.id)


@login_required
def finding_create(request):
    """
    Create Finding View.
    Handles form submission to record a new non-compliance finding or observation for an audit in DB.
    """
    if get_user_role(request.user) == 'user':
        return redirect('access_denied')

    selected_audit_id = request.POST.get('audit_id') if request.method == 'POST' else request.GET.get('audit_id', '')
    audits = Audit.objects.all()
    if get_user_role(request.user) == 'auditor':
        audits = audits.filter(auditor=request.user)
        if selected_audit_id and not audits.filter(id=selected_audit_id).exists():
            return redirect('access_denied')

    form = FindingForm(
        request.POST or None,
        initial={'audit_id': selected_audit_id} if selected_audit_id else None,
    )
    form.fields['audit_id'].queryset = audits
    if request.method == 'POST' and form.is_valid():
        count = Finding.objects.count() + 1
        finding_id = f"FND-{count:03d}"
        finding = form.save(commit=False)
        finding.id = finding_id
        finding.created_by = request.user
        finding.created_by_name = request.user.username
        finding.save()
        return redirect('audit_detail', audit_id=finding.audit_id)

    return render(request, 'audits/finding_create.html', {
        'form': form,
        'audits': audits,
        'selected_audit_id': selected_audit_id,
    })


@login_required
def action_item_list(request):
    """
    Action Items Directory & Task Dashboard View.
    Displays action items from DB with status dropdown for inline UI updates.
    For 'user' role, visually displays as 'My Action Items' and filters to show only their assigned items.
    """
    user_role = get_user_role(request.user)

    status_filter = request.GET.get('status', 'all')
    search_query = request.GET.get('q', '')

    items_qs = ActionItem.objects.all()

    if user_role == 'user':
        items_qs = items_qs.filter(assigned_to=request.user)

    if status_filter != 'all':
        formatted_status = status_filter.replace('_', ' ').title()
        items_qs = items_qs.filter(status__iexact=formatted_status)
    if search_query:
        items_qs = items_qs.filter(Q(title__icontains=search_query) | Q(id__icontains=search_query) | Q(finding__title__icontains=search_query))

    context = {
        'action_items': items_qs,
        'total_count': items_qs.count(),
        'user_role': user_role,
        'selected_status': status_filter,
        'search_query': search_query,
    }
    return render(request, 'audits/action_item_list.html', context)


@login_required
def action_item_form(request, item_id=None):
    """Create or update an action item in the database."""
    if get_user_role(request.user) == 'user':
        return redirect('access_denied')

    item = get_object_or_404(ActionItem, id=item_id) if item_id else None
    form = ActionItemForm(request.POST or None, instance=item)

    if request.method == 'POST' and form.is_valid():
        if item:
            form.save()
        else:
            count = ActionItem.objects.count() + 1
            item = form.save(commit=False)
            item.id = f'ACT-2026-{count:03d}'
            item.save()
        return redirect('action_item_list')

    return render(request, 'audits/action_item_form.html', {
        'form': form,
        'item': item,
        'is_edit': item is not None,
    })


@login_required
def update_action_item_status(request, item_id):
    """
    AJAX endpoint for updating action item status live from dropdown.
    """
    if request.method == 'POST':
        item = get_object_or_404(ActionItem, id=item_id)
        new_status = request.POST.get('status')
        if new_status in ['Pending', 'In Progress', 'Done']:
            item.status = new_status
            item.save()
            return JsonResponse({'status': 'success', 'item_id': item.id, 'new_status': item.status})
    return JsonResponse({'status': 'error', 'message': 'Invalid request'}, status=400)


@login_required
def compliance_list(request):
    """
    Compliance Monitoring View.
    Queries ComplianceRule models from DB, calculates status percentages and metrics for progress bar.
    """
    category_filter = request.GET.get('category', 'all')
    status_filter = request.GET.get('status', 'all')
    search_query = request.GET.get('q', '')

    rules_qs = ComplianceRule.objects.all()

    total_rules = ComplianceRule.objects.count()
    compliant_count = ComplianceRule.objects.filter(status='Compliant').count()
    non_compliant_count = ComplianceRule.objects.filter(status='Non-Compliant').count()
    under_review_count = ComplianceRule.objects.filter(status='Under Review').count()

    compliance_rate = round((compliant_count / total_rules) * 100) if total_rules > 0 else 0
    under_review_rate = round((under_review_count / total_rules) * 100) if total_rules > 0 else 0
    non_compliant_rate = round((non_compliant_count / total_rules) * 100) if total_rules > 0 else 0

    if category_filter != 'all':
        rules_qs = rules_qs.filter(category__iexact=category_filter)
    if status_filter != 'all':
        formatted_status = {
            'non_compliant': 'Non-Compliant',
            'under_review': 'Under Review',
        }.get(status_filter, status_filter.title())
        rules_qs = rules_qs.filter(status__iexact=formatted_status)
    if search_query:
        rules_qs = rules_qs.filter(Q(name__icontains=search_query) | Q(id__icontains=search_query) | Q(category__icontains=search_query))

    categories = list(ComplianceRule.objects.values_list('category', flat=True).distinct())

    context = {
        'rules': rules_qs,
        'total_rules': total_rules,
        'compliant_count': compliant_count,
        'non_compliant_count': non_compliant_count,
        'under_review_count': under_review_count,
        'compliance_rate': compliance_rate,
        'under_review_rate': under_review_rate,
        'non_compliant_rate': non_compliant_rate,
        'categories': sorted(categories),
        'selected_category': category_filter,
        'selected_status': status_filter,
        'search_query': search_query,
    }
    return render(request, 'audits/compliance_list.html', context)


@login_required
def compliance_export(request):
    """Export the filtered compliance-rule directory as a CSV file."""
    category_filter = request.GET.get('category', 'all')
    status_filter = request.GET.get('status', 'all')
    search_query = request.GET.get('q', '')

    rules_qs = ComplianceRule.objects.all()
    if category_filter != 'all':
        rules_qs = rules_qs.filter(category__iexact=category_filter)
    if status_filter != 'all':
        formatted_status = {
            'non_compliant': 'Non-Compliant',
            'under_review': 'Under Review',
        }.get(status_filter, status_filter.title())
        rules_qs = rules_qs.filter(status__iexact=formatted_status)
    if search_query:
        rules_qs = rules_qs.filter(
            Q(name__icontains=search_query)
            | Q(id__icontains=search_query)
            | Q(category__icontains=search_query)
        )

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="compliance_rules.csv"'
    writer = csv.writer(response)
    writer.writerow(['Rule ID', 'Name', 'Category', 'Status', 'Owner', 'Last Checked', 'Description'])
    writer.writerows(
        rules_qs.values_list('id', 'name', 'category', 'status', 'owner', 'last_checked', 'description')
    )
    return response


@login_required
def compliance_form(request, rule_id=None):
    """
    Create or update a compliance rule in the database.
    """
    if get_user_role(request.user) == 'user':
        return redirect('access_denied')

    rule = get_object_or_404(ComplianceRule, id=rule_id) if rule_id else None
    form = ComplianceRuleForm(request.POST or None, instance=rule)
    if request.method == 'POST' and form.is_valid():
        if rule:
            form.save()
        else:
            count = ComplianceRule.objects.count() + 101
            rule = form.save(commit=False)
            rule.id = f'CMP-{count:03d}'
            rule.save()
        return redirect('compliance_list')

    return render(request, 'audits/compliance_form.html', {
        'form': form,
        'rule': rule,
        'is_edit': rule is not None,
        'status_choices': ComplianceRule.STATUS_CHOICES,
    })


@login_required
def reports(request):
    """
    Audit & Compliance Reports Generation View.
    Filters database records by date range and audit type to compute live performance metrics.
    """
    start_date = request.GET.get('start_date', '2026-01-01')
    end_date = request.GET.get('end_date', '2026-12-31')
    audit_type = request.GET.get('audit_type', 'all')
    department = request.GET.get('department', 'all')

    report_generated = True

    audits_qs = Audit.objects.filter(date__gte=start_date, date__lte=end_date)
    if audit_type != 'all':
        audits_qs = audits_qs.filter(type__iexact=audit_type)
    if department != 'all':
        audits_qs = audits_qs.filter(department__iexact=department)

    total_audits = audits_qs.count()
    completed_audits = audits_qs.filter(status='Completed').count()
    in_progress_audits = audits_qs.filter(status='In Progress').count()
    scheduled_audits = audits_qs.filter(status='Scheduled').count()

    total_findings = Finding.objects.filter(audit__in=audits_qs).count()
    high_risk_findings = Finding.objects.filter(audit__in=audits_qs, severity='High').count()
    medium_risk_findings = Finding.objects.filter(audit__in=audits_qs, severity='Medium').count()
    low_risk_findings = Finding.objects.filter(audit__in=audits_qs, severity='Low').count()

    open_action_items = ActionItem.objects.exclude(status='Done').count()
    completed_action_items = ActionItem.objects.filter(status='Done').count()

    total_rules = ComplianceRule.objects.count()
    compliant_rules = ComplianceRule.objects.filter(status='Compliant').count()
    compliance_rate = round((compliant_rules / total_rules) * 100) if total_rules > 0 else 0

    # Build each summary row from the filtered audit departments and related data.
    departments = audits_qs.values_list('department', flat=True).distinct().order_by('department')
    department_summary = []
    for department_name in departments:
        department_audits = audits_qs.filter(department=department_name)
        department_findings = Finding.objects.filter(
            audit__in=department_audits,
            status__in=['Open', 'In Progress'],
        )
        department_actions = ActionItem.objects.filter(
            audit__in=department_audits,
        ).exclude(status='Done')
        department_rules = ComplianceRule.objects.filter(category__icontains=department_name)
        rule_count = department_rules.count()
        compliant_rule_count = department_rules.filter(status='Compliant').count()
        if rule_count:
            department_score = round((compliant_rule_count / rule_count) * 100)
        else:
            department_score = compliance_rate
        open_finding_count = department_findings.count()
        department_status = 'Needs Attention' if open_finding_count or (
            rule_count and compliant_rule_count < rule_count
        ) else 'Compliant'
        latest_audit = department_audits.order_by('-date').first()
        department_summary.append({
            'department': department_name,
            'audits_count': department_audits.count(),
            'compliance_score': f'{department_score}%',
            'score_badge': 'bg-success-subtle text-success border border-success-subtle' if department_status == 'Compliant' else 'bg-warning-subtle text-warning-emphasis border border-warning-subtle',
            'open_findings': open_finding_count,
            'open_action_items': department_actions.count(),
            'last_audit': latest_audit.date if latest_audit else None,
            'status': department_status,
        })

    context = {
        'start_date': start_date,
        'end_date': end_date,
        'selected_audit_type': audit_type,
        'selected_department': department,
        'report_generated': report_generated,
        'total_audits': total_audits,
        'completed_audits': completed_audits,
        'in_progress_audits': in_progress_audits,
        'scheduled_audits': scheduled_audits,
        'total_findings': total_findings,
        'high_risk_findings': high_risk_findings,
        'medium_risk_findings': medium_risk_findings,
        'low_risk_findings': low_risk_findings,
        'open_action_items': open_action_items,
        'completed_action_items': completed_action_items,
        'compliance_rate': compliance_rate,
        'department_summary': department_summary,
        'report_date': date.today(),
    }
    return render(request, 'audits/reports.html', context)


import csv
import io
from datetime import date
from django.http import HttpResponse
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle


@login_required
def export_report_pdf(request):
    """
    Generate downloadable PDF stream of Audit & Risk Assessment Report.
    """
    start_date = request.GET.get('start_date', '2026-01-01')
    end_date = request.GET.get('end_date', '2026-12-31')
    audit_type = request.GET.get('audit_type', 'all')

    audits_qs = Audit.objects.filter(date__gte=start_date, date__lte=end_date)
    if audit_type != 'all':
        audits_qs = audits_qs.filter(type__iexact=audit_type)

    total_audits = audits_qs.count()
    completed_audits = audits_qs.filter(status='Completed').count()
    in_progress_audits = audits_qs.filter(status='In Progress').count()
    total_findings = Finding.objects.filter(audit__in=audits_qs).count()
    open_action_items = ActionItem.objects.exclude(status='Done').count()

    total_rules = ComplianceRule.objects.count()
    compliant_rules = ComplianceRule.objects.filter(status='Compliant').count()
    compliance_rate = round((compliant_rules / total_rules) * 100) if total_rules > 0 else 85

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    story = []
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontSize=18,
        leading=22,
        textColor=colors.HexColor('#0f172a'),
        fontName='Helvetica-Bold'
    )
    subtitle_style = ParagraphStyle(
        'DocSubTitle',
        parent=styles['Normal'],
        fontSize=9,
        leading=13,
        textColor=colors.HexColor('#475569')
    )
    section_heading = ParagraphStyle(
        'SectionHeading',
        parent=styles['Heading2'],
        fontSize=12,
        leading=15,
        textColor=colors.HexColor('#1e293b'),
        fontName='Helvetica-Bold',
        spaceBefore=12,
        spaceAfter=6
    )

    story.append(Paragraph("System-Wide Audit & Risk Assessment Report", title_style))
    story.append(Spacer(1, 4))
    story.append(Paragraph(f"Reporting Period: <b>{start_date}</b> to <b>{end_date}</b> &bull; Scope: <b>{audit_type.title()} Audits</b>", subtitle_style))
    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#2563eb'), spaceAfter=12))

    # KPI Table
    kpi_data = [
        ['Total Audits', 'Compliance Index', 'Total Findings', 'Open Action Items'],
        [str(total_audits), f"{compliance_rate}%", str(total_findings), str(open_action_items)]
    ]
    t_kpi = Table(kpi_data, colWidths=[130, 130, 130, 130])
    t_kpi.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f1f5f9')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor('#475569')),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 1), (-1, 1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 1), (-1, 1), 15),
        ('TEXTCOLOR', (0, 1), (-1, 1), colors.HexColor('#0f172a')),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
    ]))
    story.append(t_kpi)
    story.append(Spacer(1, 12))

    # Department Breakdown Table
    story.append(Paragraph("Departmental Audit & Compliance Breakdown", section_heading))
    departments = audits_qs.values_list('department', flat=True).distinct().order_by('department')
    table_data = [['Department', 'Audits', 'Rules', 'Open Findings', 'Status']]
    for department in departments:
        department_audits = audits_qs.filter(department=department)
        department_findings = Finding.objects.filter(
            audit__in=department_audits,
            status__in=['Open', 'In Progress'],
        ).count()
        department_rules = ComplianceRule.objects.filter(category__iexact=department)
        department_compliant_rules = department_rules.filter(status='Compliant').count()
        department_rule_count = department_rules.count()
        department_status = 'Needs Attention' if department_findings or (
            department_rule_count and department_compliant_rules < department_rule_count
        ) else 'Compliant'
        table_data.append([
            department,
            str(department_audits.count()),
            str(department_rule_count),
            str(department_findings),
            department_status,
        ])

    if len(table_data) == 1:
        table_data.append(['No audit data', '0', '0', '0', 'No Data'])

    t_dept = Table(table_data, colWidths=[160, 80, 80, 100, 100])
    t_dept.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1e293b')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ]))
    story.append(t_dept)
    story.append(Spacer(1, 15))
    story.append(Paragraph("Generated by Audit & Compliance Management System &bull; Confidential Internal Report", subtitle_style))

    doc.build(story)
    pdf_value = buffer.getvalue()
    buffer.close()

    response = HttpResponse(pdf_value, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="Audit_Compliance_Report_{start_date}_to_{end_date}.pdf"'
    return response

