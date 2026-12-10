from django.shortcuts import redirect
from django.urls import reverse


class RequireUserProfileMiddleware:
    """Redirect authenticated users without a database-backed role."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        role_error_url = reverse('role_error')
        if (
            request.user.is_authenticated
            and request.path != role_error_url
            and (
                not hasattr(request.user, 'profile')
                or not request.user.profile.role
            )
        ):
            return redirect('role_error')
        return self.get_response(request)