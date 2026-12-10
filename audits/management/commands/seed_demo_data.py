from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from audits.models import ActionItem, Audit, ComplianceRule, Finding, UserProfile


class Command(BaseCommand):
    help = 'Create or replace realistic demo users and audit data.'

    password = 'Demo@1234'

    def handle(self, *args, **options):
        with transaction.atomic():
            self.clear_demo_data()
            users = self.create_demo_users()
            rules = self.create_compliance_rules()
            audits = self.create_audits(users)
            finding_count, action_count = self.create_findings_and_actions(audits, users)

        self.stdout.write(self.style.SUCCESS(
            f'Created 4 demo users, {len(rules)} compliance rules, '
            f'{len(audits)} audits, {finding_count} findings, and '
            f'{action_count} action items.'
        ))

    def clear_demo_data(self):
        ActionItem.objects.filter(id__startswith='ACT-DEMO-').delete()
        Finding.objects.filter(id__startswith='FND-DEMO-').delete()
        Audit.objects.filter(id__startswith='AUD-DEMO-').delete()
        ComplianceRule.objects.filter(id__startswith='CMP-DEMO-').delete()

    def create_demo_users(self):
        User = get_user_model()
        user_specs = {
            'admin_demo': ('admin', True),
            'auditor1': ('auditor', False),
            'auditor2': ('auditor', False),
            'user1': ('user', False),
        }
        users = {}

        for username, (role, is_superuser) in user_specs.items():
            user, _ = User.objects.get_or_create(username=username)
            user.set_password(self.password)
            user.is_staff = is_superuser
            user.is_superuser = is_superuser
            user.save()
            UserProfile.objects.update_or_create(
                user=user,
                defaults={'role': role},
            )
            users[username] = user

        return users

    def create_compliance_rules(self):
        rule_specs = [
            ('CMP-DEMO-01', 'ISO 27001 Information Security Compliance', 'Data Security', 'Compliant', 'Information Security'),
            ('CMP-DEMO-02', 'GDPR Data Privacy Requirement', 'Data Security', 'Under Review', 'Data Protection Officer'),
            ('CMP-DEMO-03', 'PCI DSS Payment Card Controls', 'Financial', 'Non-Compliant', 'Finance Security Team'),
            ('CMP-DEMO-04', 'Annual Financial Reporting Controls', 'Financial', 'Compliant', 'Finance Controller'),
            ('CMP-DEMO-05', 'Fire Safety Certification', 'Health & Safety', 'Compliant', 'Facilities Manager'),
            ('CMP-DEMO-06', 'Workplace Safety Training Standard', 'Health & Safety', 'Under Review', 'Human Resources'),
            ('CMP-DEMO-07', 'Employment Records Retention Requirement', 'Legal', 'Compliant', 'Legal Counsel'),
            ('CMP-DEMO-08', 'Third-Party Contract Review Policy', 'Legal', 'Non-Compliant', 'Procurement Legal'),
        ]
        rules = []
        for index, name, category, status, owner in rule_specs:
            rules.append(ComplianceRule.objects.create(
                id=index,
                name=name,
                category=category,
                status=status,
                last_checked=date.today() - timedelta(days=30 + len(rules) * 9),
                owner=owner,
                description=f'{name} is monitored as part of the {category.lower()} compliance program.',
            ))
        return rules

    def create_audits(self, users):
        audit_specs = [
            ('AUD-DEMO-01', 'ISO 27001 Information Security Audit', 'Internal', 'IT', 'Completed', 18, users['auditor1']),
            ('AUD-DEMO-02', 'GDPR Privacy Controls Review', 'External', 'IT', 'In Progress', 35, users['auditor2']),
            ('AUD-DEMO-03', 'Quarterly Financial Controls Audit', 'Internal', 'Finance', 'Completed', 52, users['auditor1']),
            ('AUD-DEMO-04', 'Annual External Financial Audit', 'External', 'Finance', 'Scheduled', -14, users['auditor2']),
            ('AUD-DEMO-05', 'Operational Resilience Assessment', 'Internal', 'Operations', 'In Progress', 68, users['auditor2']),
            ('AUD-DEMO-06', 'Warehouse Health and Safety Audit', 'Internal', 'Operations', 'Completed', 83, users['auditor1']),
            ('AUD-DEMO-07', 'Workforce Policy Compliance Review', 'Internal', 'HR', 'Completed', 101, users['auditor2']),
            ('AUD-DEMO-08', 'Third-Party Vendor Risk Assessment', 'External', 'IT', 'Scheduled', -32, users['auditor1']),
        ]
        audits = []
        for audit_id, title, audit_type, department, status, day_offset, auditor in audit_specs:
            audit_date = date.today() - timedelta(days=day_offset) if day_offset >= 0 else date.today() + timedelta(days=-day_offset)
            audits.append(Audit.objects.create(
                id=audit_id,
                title=title,
                type=audit_type,
                auditor=auditor,
                auditor_name=auditor.get_full_name() or auditor.username,
                department=department,
                date=audit_date,
                status=status,
                description=f'{audit_type} review of {department} controls, evidence, and remediation readiness.',
            ))
        return audits

    def create_findings_and_actions(self, audits, users):
        finding_templates = [
            ('Access review evidence is incomplete', 'High', 'Open', 'Quarterly access recertification evidence was missing for several privileged accounts.'),
            ('Vendor processing agreements need updates', 'Medium', 'In Progress', 'Several third-party data processing agreements do not reflect the current privacy requirements.'),
            ('Payment approval separation needs review', 'High', 'Open', 'Two sampled payment workflows did not clearly demonstrate independent approval.'),
            ('Backup restoration evidence is incomplete', 'Medium', 'Resolved', 'The latest recovery test was completed, but the evidence package was missing sign-off documentation.'),
            ('Safety inspection logs need consistent completion', 'Low', 'In Progress', 'Monthly inspection records were present but used inconsistent completion and review dates.'),
            ('Mandatory training records need reconciliation', 'Medium', 'Open', 'Training records for several recent hires were not synchronized with the HR roster.'),
        ]
        action_templates = [
            ('Complete privileged access recertification', 'Collect manager approvals and archive the completed access review evidence.'),
            ('Refresh vendor privacy agreements', 'Coordinate with Legal and Procurement to update agreements for affected suppliers.'),
            ('Document independent payment approvals', 'Add an approval control checklist and retain evidence with the monthly close package.'),
            ('Archive recovery test sign-off', 'Upload the recovery test results and obtain owner approval for the evidence record.'),
            ('Standardize safety inspection logs', 'Publish one inspection template and brief site coordinators on its required fields.'),
            ('Reconcile mandatory training records', 'Compare the HR roster with the learning system and assign overdue training.'),
        ]
        finding_count = 0
        action_count = 0
        template_index = 0

        for audit in audits:
            if audit.status not in ['Completed', 'In Progress']:
                continue
            finding_total = 1 + (audit.id[-1:] in ['1', '3', '5']) + (audit.id[-1:] in ['1', '5'])
            for _ in range(finding_total):
                finding_index = template_index % len(finding_templates)
                title, severity, status, description = finding_templates[finding_index]
                finding_id = f'FND-DEMO-{finding_count + 1:02d}'
                finding = Finding.objects.create(
                    id=finding_id,
                    audit=audit,
                    title=title,
                    severity=severity,
                    status=status,
                    created_by=audit.auditor,
                    created_by_name=audit.auditor_name,
                    date=audit.date,
                    description=description,
                )
                action_title, action_description = action_templates[finding_index]
                assigned_user = users['user1'] if finding_count % 2 == 0 else audit.auditor
                action_status = ['Pending', 'In Progress', 'Done'][finding_count % 3]
                ActionItem.objects.create(
                    id=f'ACT-DEMO-{action_count + 1:02d}',
                    finding=finding,
                    audit=audit,
                    title=action_title,
                    description=action_description,
                    assigned_to=assigned_user,
                    assigned_to_name=assigned_user.get_full_name() or assigned_user.username,
                    deadline=date.today() + timedelta(days=14 + finding_count * 3),
                    status=action_status,
                )
                finding_count += 1
                action_count += 1
                template_index += 1

        return finding_count, action_count
