from django.apps import AppConfig


class AuditsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'audits'

    def ready(self):
        try:
            import audits.admin
        except Exception:
            pass
