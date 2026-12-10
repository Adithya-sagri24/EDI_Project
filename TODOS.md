# Backend Integration Status

This checklist reflects the current backend implementation and the remaining integration work.

## Complete

### Authentication and Roles
- [x] `UserProfile` stores `admin`, `auditor`, and `user` roles through a OneToOne relationship with Django `User`.
- [x] Protected views use the database-backed profile role.
- [x] URL query parameters cannot override a user's role.
- [x] Users without a profile or configured role are redirected to the role configuration error page.
- [x] Session authentication is enabled through Django's authentication middleware.

### Database and Models
- [x] `Audit`, `Finding`, `ActionItem`, and `ComplianceRule` models are defined in `audits/models.py`.
- [x] PostgreSQL is configured through `.env` using `python-decouple`.
- [x] PostgreSQL database creation and Django migrations have been completed.
- [x] Migration `audits.0001_initial` is applied.

### ORM Views and Persistence
- [x] Dashboard, audit list/detail, action-item list, compliance list, and reports query the ORM.
- [x] `audit_create` persists new `Audit` records.
- [x] `finding_create` persists new `Finding` records linked to an `Audit`.
- [x] Action-item status changes call the backend endpoint and persist through the ORM.
- [x] Regular users see only action items assigned through `assigned_to`.
- [x] `compliance_form` creates and updates `ComplianceRule` records.
- [x] PDF report department data is derived from `Audit`, `Finding`, and `ComplianceRule` records.

### Reports
- [x] ReportLab PDF generation is available at `/reports/pdf/`.
- [x] PDF generation returns a valid PDF response from the authenticated endpoint.

## Still Pending

- [ ] Add formal Django `ModelForm` classes and server-side validation for audit, finding, and compliance forms.
- [ ] Add an action-item create/edit form; only status updates are currently supported.
- [ ] Add authorization checks to detail, create, update, and export views where role-specific access is required.
- [ ] Replace hardcoded department summary values still present in the HTML `reports` view context with fully database-derived values.
- [ ] Connect the compliance export button and rule history action to real backend endpoints, or remove the placeholder controls.
- [ ] Add automated tests for role access, CRUD persistence, action-item status updates, and PDF content.
- [ ] Add a dependency lock or requirements file for Django, ReportLab, `python-decouple`, and `psycopg2-binary`.
- [ ] Decide whether existing SQLite data must be migrated into PostgreSQL; the schema migration does not copy old SQLite records.

## Key Files

| File | Current responsibility |
| :--- | :--- |
| `audits/models.py` | Database models, relationships, and profile creation signal |
| `audits/views.py` | ORM-backed views, CRUD handlers, role resolution, and PDF generation |
| `audits/context_processors.py` | Database-backed template role context |
| `audits/middleware.py` | Redirects authenticated users without a configured profile role |
| `audits/urls.py` | Page, CRUD, AJAX, and PDF routes |
| `audit_system/settings.py` | PostgreSQL and environment-based project configuration |
