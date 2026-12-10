from django import forms
from django.contrib.auth import get_user_model

from .models import ActionItem, Audit, ComplianceRule, Finding


AUDITOR_OPTIONS = (
    'Alex Morgan (Internal Compliance)',
    'Sarah Jenkins (Lead External Auditor)',
    'David Vance (EHS Lead)',
    'Bureau Veritas (External Certification)',
    'Deloitte Risk Advisory',
    'Elena Rostova (Procurement Auditor)',
)


class AuditForm(forms.ModelForm):
    audit_type = forms.ChoiceField(
        choices=Audit.TYPE_CHOICES,
        widget=forms.RadioSelect,
        label='Audit Type',
    )
    scheduled_date = forms.DateField(
        input_formats=['%Y-%m-%d'],
        widget=forms.DateInput(attrs={'type': 'date'}),
        label='Scheduled Date',
    )
    assigned_auditor = forms.ChoiceField(
        choices=[('', '-- Select Lead Auditor / Firm --')] + [(option, option) for option in AUDITOR_OPTIONS],
        label='Assigned Auditor / External Entity',
    )

    class Meta:
        model = Audit
        fields = ['title', 'department', 'description']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            assigned_auditor = self.instance.auditor_name
            if assigned_auditor and assigned_auditor not in dict(self.fields['assigned_auditor'].choices):
                self.fields['assigned_auditor'].choices = [
                    ('', '-- Select Lead Auditor / Firm --'),
                    (assigned_auditor, assigned_auditor),
                ] + list(self.fields['assigned_auditor'].choices)[1:]
            self.initial.update({
                'audit_type': self.instance.type,
                'scheduled_date': self.instance.date,
                'assigned_auditor': assigned_auditor,
            })

    def clean_department(self):
        department = self.cleaned_data['department'].strip()
        if not department:
            raise forms.ValidationError('Enter a target department or scope.')
        return department

    def save(self, commit=True):
        audit = super().save(commit=False)
        audit.type = self.cleaned_data['audit_type']
        audit.date = self.cleaned_data['scheduled_date']
        audit.auditor_name = self.cleaned_data['assigned_auditor']
        if not audit.status:
            audit.status = 'Scheduled'
        if commit:
            audit.save()
        return audit


class FindingForm(forms.ModelForm):
    audit_id = forms.ModelChoiceField(
        queryset=Audit.objects.all(),
        label='Linked Audit',
        empty_label='-- Select Parent Audit Record --',
    )
    severity = forms.ChoiceField(choices=Finding.SEVERITY_CHOICES, label='Severity Rating')
    date_found = forms.DateField(
        input_formats=['%Y-%m-%d'],
        widget=forms.DateInput(attrs={'type': 'date'}),
        label='Date Discovered / Logged',
    )

    class Meta:
        model = Finding
        fields = ['title', 'description']

    def save(self, commit=True):
        finding = super().save(commit=False)
        finding.audit = self.cleaned_data['audit_id']
        finding.severity = self.cleaned_data['severity']
        finding.date = self.cleaned_data['date_found']
        finding.status = 'Open'
        if commit:
            finding.save()
        return finding


class ActionItemForm(forms.ModelForm):
    assigned_to = forms.ModelChoiceField(
        queryset=get_user_model().objects.all(),
        label='Assigned To',
        empty_label='-- Select assignee --',
    )

    class Meta:
        model = ActionItem
        fields = ['title', 'description', 'assigned_to', 'deadline', 'status']
        widgets = {
            'deadline': forms.DateInput(attrs={'type': 'date'}),
        }

    def save(self, commit=True):
        action_item = super().save(commit=False)
        action_item.assigned_to_name = action_item.assigned_to.username if action_item.assigned_to else ''
        if commit:
            action_item.save()
        return action_item


class ComplianceRuleForm(forms.ModelForm):
    class Meta:
        model = ComplianceRule
        fields = ['name', 'category', 'status', 'last_checked', 'owner', 'description']
        widgets = {
            'last_checked': forms.DateInput(attrs={'type': 'date'}),
        }

    def clean_category(self):
        category = self.cleaned_data['category'].strip()
        if not category:
            raise forms.ValidationError('Enter a compliance category.')
        return category
