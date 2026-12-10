def user_role(request):
    """
    Context processor to inject `user_role` into all templates.
    """
    role = None
    if request.user.is_authenticated and hasattr(request.user, 'profile'):
        role = request.user.profile.role or None

    return {
        'user_role': role
    }
