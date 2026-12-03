from rest_framework.permissions import BasePermission, SAFE_METHODS

class ScopedAcademicPermission(BasePermission):
    def has_permission(self, request, view): return bool(request.user and request.user.is_authenticated)
    def has_object_permission(self, request, view, obj):
        profile = getattr(request.user, "profile", None)
        if request.user.is_staff or getattr(profile, "role", None) == "admin": return True
        department_id = getattr(profile, "department_id", None)
        if getattr(profile, "role", None) != "hod": return request.method in SAFE_METHODS
        for attr in ("department_id", "original_department_id"):
            if hasattr(obj, attr): return getattr(obj, attr) == department_id
        for attr in ("course", "offering"):
            related = getattr(obj, attr, None)
            if related is not None and hasattr(related, "course"): return related.course.department_id == department_id
        return request.method in SAFE_METHODS

class AdminOnly(ScopedAcademicPermission):
    def has_permission(self, request, view):
        return super().has_permission(request, view) and (request.user.is_staff or getattr(getattr(request.user, "profile", None), "role", None) == "admin")
