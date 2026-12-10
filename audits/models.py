from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver


class UserProfile(models.Model):
    ROLE_CHOICES = (
        ('admin', 'Admin'),
        ('auditor', 'Auditor'),
        ('user', 'Regular User'),
    )

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='user')
    department = models.CharField(max_length=100, blank=True, default='')

    def __str__(self):
        return f"{self.user.username} ({self.get_role_display()})"


@receiver(post_save, sender=User)
def create_or_update_user_profile(sender, instance, created, **kwargs):
    if created:
        role = 'admin' if instance.is_superuser else 'user'
        UserProfile.objects.create(user=instance, role=role)
    else:
        if hasattr(instance, 'profile'):
            instance.profile.save()
        else:
            role = 'admin' if instance.is_superuser else 'user'
            UserProfile.objects.create(user=instance, role=role)


class Audit(models.Model):
    TYPE_CHOICES = (
        ('Internal', 'Internal'),
        ('External', 'External'),
    )

    STATUS_CHOICES = (
        ('Scheduled', 'Scheduled'),
        ('In Progress', 'In Progress'),
        ('Completed', 'Completed'),
    )

    id = models.CharField(max_length=20, primary_key=True)  # e.g., AUD-2026-001
    title = models.CharField(max_length=255)
    type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    auditor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='audits')
    auditor_name = models.CharField(max_length=150, blank=True, default='')
    department = models.CharField(max_length=100)
    date = models.DateField()
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='Scheduled')
    description = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', 'id']

    def __str__(self):
        return f"{self.id} - {self.title}"

    @property
    def badge_class(self):
        if self.status == 'Scheduled':
            return 'bg-warning-subtle text-warning-emphasis border border-warning-subtle'
        elif self.status == 'In Progress':
            return 'bg-primary-subtle text-primary border border-primary-subtle'
        elif self.status == 'Completed':
            return 'bg-success-subtle text-success border border-success-subtle'
        return 'bg-secondary-subtle text-secondary'

    @property
    def type_badge_class(self):
        if self.type == 'Internal':
            return 'bg-info-subtle text-info border border-info-subtle'
        return 'bg-purple-subtle text-purple border border-purple-subtle'


class Finding(models.Model):
    SEVERITY_CHOICES = (
        ('Low', 'Low'),
        ('Medium', 'Medium'),
        ('High', 'High'),
    )

    STATUS_CHOICES = (
        ('Open', 'Open'),
        ('In Progress', 'In Progress'),
        ('Resolved', 'Resolved'),
    )

    id = models.CharField(max_length=20, primary_key=True)  # e.g., FND-001
    audit = models.ForeignKey(Audit, on_delete=models.CASCADE, related_name='findings')
    title = models.CharField(max_length=255)
    severity = models.CharField(max_length=20, choices=SEVERITY_CHOICES, default='Medium')
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='Open')
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    created_by_name = models.CharField(max_length=150, blank=True, default='')
    date = models.DateField()
    description = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f"{self.id} - {self.title}"

    @property
    def severity_badge(self):
        if self.severity == 'High':
            return 'bg-danger-subtle text-danger border border-danger-subtle'
        elif self.severity == 'Medium':
            return 'bg-warning-subtle text-warning-emphasis border border-warning-subtle'
        return 'bg-success-subtle text-success border border-success-subtle'

    @property
    def status_badge(self):
        if self.status == 'Open':
            return 'bg-warning-subtle text-warning-emphasis border border-warning-subtle'
        elif self.status == 'In Progress':
            return 'bg-info-subtle text-info border border-info-subtle'
        return 'bg-success-subtle text-success border border-success-subtle'


class ActionItem(models.Model):
    STATUS_CHOICES = (
        ('Pending', 'Pending'),
        ('In Progress', 'In Progress'),
        ('Done', 'Done'),
    )

    id = models.CharField(max_length=20, primary_key=True)  # e.g., ACT-001
    finding = models.ForeignKey(Finding, on_delete=models.SET_NULL, null=True, blank=True, related_name='action_items')
    audit = models.ForeignKey(Audit, on_delete=models.SET_NULL, null=True, blank=True, related_name='action_items')
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default='')
    assigned_to = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_action_items')
    assigned_to_name = models.CharField(max_length=150, blank=True, default='')
    deadline = models.DateField()
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='Pending')

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f"{self.id} - {self.title}"

    @property
    def status_badge(self):
        if self.status == 'Pending':
            return 'bg-warning-subtle text-warning-emphasis border border-warning-subtle'
        elif self.status == 'In Progress':
            return 'bg-info-subtle text-info border border-info-subtle'
        return 'bg-success-subtle text-success border border-success-subtle'


class ComplianceRule(models.Model):
    STATUS_CHOICES = (
        ('Compliant', 'Compliant'),
        ('Non-Compliant', 'Non-Compliant'),
        ('Under Review', 'Under Review'),
    )

    id = models.CharField(max_length=20, primary_key=True)  # e.g., CMP-101
    name = models.CharField(max_length=255)
    category = models.CharField(max_length=100)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='Compliant')
    last_checked = models.DateField()
    owner = models.CharField(max_length=150)
    description = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f"{self.id} - {self.name}"

    @property
    def status_badge(self):
        if self.status == 'Compliant':
            return 'bg-success-subtle text-success border border-success-subtle'
        elif self.status == 'Non-Compliant':
            return 'bg-danger-subtle text-danger border border-danger-subtle'
        return 'bg-warning-subtle text-warning-emphasis border border-warning-subtle'
