"""Projects admin configuration (Unfold).

This module intentionally centralizes:
- enterprise-grade list displays
- heavy filtering/search
- safe domain-method actions
- inline editing for aggregate-adjacent records

Assumptions:
- Models exist in `apps.projects.models`:
  - Project
  - ProjectMembership
  - ProjectCompanyAccess
- Domain methods may raise `ValueError` for invariant violations.

If your domain method signatures differ, adjust the `_invoke_domain()` fallbacks.
"""

from __future__ import annotations

from typing import Any, Callable

from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import HttpRequest
from django.db import models
from unfold.admin import ModelAdmin, TabularInline
from django.contrib.postgres.fields import ArrayField
from unfold.contrib.forms.widgets import ArrayWidget, WysiwygWidget

from .models import Project, ProjectCompanyAccess, ProjectMembership


# -----------------------------
# Base enterprise admin helpers
# -----------------------------

class BaseEnterpriseAdmin(ModelAdmin):
    """Base admin class to standardize behavior across the project.

    Extend this for all bounded-context admins.
    """

    # Unfold enhancement: when you start using input-based filters, this makes UX nicer.
    # Keep enabled by default; it doesn't hurt standard filters.
    list_filter_submit = True
    list_filter_sheet = True
    list_fullwidth = True
    warn_unsaved_form = True

    # Reasonable defaults for internal admin operations
    list_per_page = 50
    save_on_top = True

    # Common readonly fields for entities that embed BaseEntity timestamps.
    readonly_fields = ("id", "created_at", "updated_at")

    def _message_success(self, request: HttpRequest, msg: str) -> None:
        self.message_user(request, msg, level=messages.SUCCESS)

    def _message_warning(self, request: HttpRequest, msg: str) -> None:
        self.message_user(request, msg, level=messages.WARNING)

    def _message_error(self, request: HttpRequest, msg: str) -> None:
        self.message_user(request, msg, level=messages.ERROR)

    def _invoke_domain(self, obj: Any, method_name: str, *args: Any, **kwargs: Any) -> None:
        """Invoke a domain method with defensive fallbacks.

        Why this exists:
        - You are evolving domain method signatures (actor/reason/etc.).
        - Admin actions should remain robust.

        Strategy:
        1) Try calling exactly as requested.
        2) If signature mismatch, retry common fallbacks.

        IMPORTANT: Only catches TypeError (signature mismatch). Domain invariant failures
        should still raise ValueError/ValidationError and be handled by the caller.
        """
        fn: Callable[..., Any] = getattr(obj, method_name)

        try:
            fn(*args, **kwargs)
            return
        except TypeError:
            # Common fallbacks (evolving method signatures)
            # 1) Only `actor` keyword
            if "actor" in kwargs:
                try:
                    fn(kwargs["actor"])  # type: ignore[misc]
                    return
                except TypeError:
                    pass

            # 2) Only `reason` keyword
            if "reason" in kwargs:
                try:
                    fn(kwargs["reason"])  # type: ignore[misc]
                    return
                except TypeError:
                    pass

            # 3) `reason` + `actor`
            if "reason" in kwargs and "actor" in kwargs:
                try:
                    fn(kwargs["reason"], kwargs["actor"])  # type: ignore[misc]
                    return
                except TypeError:
                    pass

            # 4) No args
            fn()


# -----------------------------
# Inlines
# -----------------------------

class ProjectMembershipInline(TabularInline):
    model = ProjectMembership
    extra = 0
    show_change_link = True

    # Keep inline safe/readable
    autocomplete_fields = ("user",)
    fields = ("user", "role", "state", "joined_at")
    readonly_fields = ("joined_at",)


class ProjectCompanyAccessInline(TabularInline):
    model = ProjectCompanyAccess
    extra = 0
    show_change_link = True

    autocomplete_fields = ("company",)
    fields = ("company", "access_level", "state", "granted_at", "revoked_at")
    readonly_fields = ("granted_at", "revoked_at")


# -----------------------------
# Project Admin
# -----------------------------

@admin.register(Project)
class ProjectAdmin(BaseEnterpriseAdmin):
    """Admin for Project aggregate root."""

    list_display = (
        "company",
        "code",
        "name",
        "state",
        "updated_at",
        "created_at",
    )

    list_filter = (
        "company",
        "state",
        "created_at",
        "updated_at",
    )

    search_fields = (
        "name",
        "code",
        "company__name",
        "company__code",
    )

    ordering = ("-updated_at",)
    date_hierarchy = "updated_at"
    list_select_related = ("company", "created_by")

    # Aggregates: memberships + access are commonly managed from project context.
    inlines = (ProjectMembershipInline, ProjectCompanyAccessInline)

    # Enforce immutable code after creation (your rule)
    def get_readonly_fields(self, request: HttpRequest, obj: Project | None = None):
        ro = list(super().get_readonly_fields(request, obj))
        if obj is not None:
            ro.append("code")
        # State timestamps / audit
        for f in ("suspended_at", "archived_at"):
            if f not in ro:
                ro.append(f)
        return tuple(ro)

    fieldsets = (
        (
            "Identity",
            {
                "fields": (
                    "company",
                    "name",
                    "code",
                    "description",
                    "website_url",
                )
            },
        ),
        (
            "Lifecycle",
            {
                "fields": (
                    "state",
                    "state_reason",
                    "suspended_at",
                    "archived_at",
                )
            },
        ),
        (
            "Audit",
            {
                "fields": (
                    "created_by",
                    "id",
                    "created_at",
                    "updated_at",
                )
            },
        ),
    )

    actions = ("action_activate", "action_suspend", "action_archive")

    formfield_overrides = {
        models.TextField: {
            "widget": WysiwygWidget,
        },
        ArrayField: {
            "widget": ArrayWidget,
        }
    }

    @admin.action(description="Activate selected projects")
    def action_activate(self, request: HttpRequest, queryset):
        ok, failed = 0, 0
        for obj in queryset:
            try:
                with transaction.atomic():
                    self._invoke_domain(obj, "activate", actor=request.user)
                ok += 1
            except (ValueError, ValidationError) as e:
                failed += 1
                self._message_error(request, f"{obj}: activate failed — {e}")
        if ok:
            self._message_success(request, f"Activated {ok} project(s).")
        if failed and not ok:
            self._message_warning(request, f"No projects activated. Failures: {failed}.")

    @admin.action(description="Suspend selected projects")
    def action_suspend(self, request: HttpRequest, queryset):
        # NOTE: Bulk actions cannot collect a reason without a custom page.
        # For now we apply a standard reason. Later we will implement a custom Unfold page.
        reason = "Suspended via admin bulk action"

        ok, failed = 0, 0
        for obj in queryset:
            try:
                with transaction.atomic():
                    self._invoke_domain(obj, "suspend", reason=reason, actor=request.user)
                ok += 1
            except (ValueError, ValidationError) as e:
                failed += 1
                self._message_error(request, f"{obj}: suspend failed — {e}")
        if ok:
            self._message_success(request, f"Suspended {ok} project(s).")
        if failed and not ok:
            self._message_warning(request, f"No projects suspended. Failures: {failed}.")

    @admin.action(description="Archive selected projects")
    def action_archive(self, request: HttpRequest, queryset):
        reason = "Archived via admin bulk action"

        ok, failed = 0, 0
        for obj in queryset:
            try:
                with transaction.atomic():
                    self._invoke_domain(obj, "archive", reason=reason, actor=request.user)
                ok += 1
            except (ValueError, ValidationError) as e:
                failed += 1
                self._message_error(request, f"{obj}: archive failed — {e}")
        if ok:
            self._message_success(request, f"Archived {ok} project(s).")
        if failed and not ok:
            self._message_warning(request, f"No projects archived. Failures: {failed}.")


# -----------------------------
# Project Membership Admin
# -----------------------------

@admin.register(ProjectMembership)
class ProjectMembershipAdmin(BaseEnterpriseAdmin):
    list_display = (
        "project",
        "user",
        "role",
        "state",
        "joined_at",
        "updated_at",
    )

    list_filter = (
        "state",
        "role",
        "project__company",
        "project",
        "joined_at",
    )

    search_fields = (
        "user__email",
        "project__name",
        "project__code",
        "project__company__name",
        "project__company__code",
    )

    ordering = ("-updated_at",)
    date_hierarchy = "joined_at"
    list_select_related = ("project", "user", "project__company")

    autocomplete_fields = ("project", "user")

    readonly_fields = BaseEnterpriseAdmin.readonly_fields + (
        "joined_at",
        "suspended_at",
        "revoked_at",
    ) # type: ignore

    fieldsets = (
        (
            "Identity",
            {
                "fields": (
                    "project",
                    "user",
                    "role",
                )
            },
        ),
        (
            "State",
            {
                "fields": (
                    "state",
                    "suspend_reason",
                    "suspended_at",
                    "revoked_reason",
                    "revoked_at",
                )
            },
        ),
        (
            "Audit",
            {
                "fields": (
                    "id",
                    "created_at",
                    "updated_at",
                    "joined_at",
                )
            },
        ),
    )

    actions = ("action_activate", "action_suspend", "action_revoke")

    @admin.action(description="Activate selected memberships")
    def action_activate(self, request: HttpRequest, queryset):
        ok, failed = 0, 0
        for obj in queryset:
            try:
                with transaction.atomic():
                    self._invoke_domain(obj, "activate", actor=request.user)
                ok += 1
            except (ValueError, ValidationError) as e:
                failed += 1
                self._message_error(request, f"{obj}: activate failed — {e}")
        if ok:
            self._message_success(request, f"Activated {ok} membership(s).")
        if failed and not ok:
            self._message_warning(request, f"No memberships activated. Failures: {failed}.")

    @admin.action(description="Suspend selected memberships")
    def action_suspend(self, request: HttpRequest, queryset):
        reason = "Suspended via admin bulk action"

        ok, failed = 0, 0
        for obj in queryset:
            try:
                with transaction.atomic():
                    self._invoke_domain(obj, "suspend", reason=reason, actor=request.user)
                ok += 1
            except (ValueError, ValidationError) as e:
                failed += 1
                self._message_error(request, f"{obj}: suspend failed — {e}")
        if ok:
            self._message_success(request, f"Suspended {ok} membership(s).")
        if failed and not ok:
            self._message_warning(request, f"No memberships suspended. Failures: {failed}.")

    @admin.action(description="Revoke selected memberships")
    def action_revoke(self, request: HttpRequest, queryset):
        reason = "Revoked via admin bulk action"

        ok, failed = 0, 0
        for obj in queryset:
            try:
                with transaction.atomic():
                    self._invoke_domain(obj, "revoke", reason=reason, actor=request.user)
                ok += 1
            except (ValueError, ValidationError) as e:
                failed += 1
                self._message_error(request, f"{obj}: revoke failed — {e}")
        if ok:
            self._message_success(request, f"Revoked {ok} membership(s).")
        if failed and not ok:
            self._message_warning(request, f"No memberships revoked. Failures: {failed}.")


# -----------------------------
# Project Company Access Admin
# -----------------------------

@admin.register(ProjectCompanyAccess)
class ProjectCompanyAccessAdmin(BaseEnterpriseAdmin):
    list_display = (
        "project",
        "company",
        "access_level",
        "state",
        "granted_at",
        "revoked_at",
        "updated_at",
    )

    list_filter = (
        "state",
        "access_level",
        "project__company",
        "company",
        "project",
        "granted_at",
        "revoked_at",
    )

    search_fields = (
        "project__name",
        "project__code",
        "project__company__name",
        "project__company__code",
        "company__name",
        "company__code",
    )

    ordering = ("-updated_at",)
    date_hierarchy = "granted_at"
    list_select_related = (
        "project",
        "company",
        "project__company",
        "granted_by",
        "revoked_by",
    )

    autocomplete_fields = ("project", "company", "granted_by", "revoked_by")

    readonly_fields = BaseEnterpriseAdmin.readonly_fields + (
        "granted_at",
        "revoked_at",
        "granted_by",
        "revoked_by",
    ) # type: ignore

    fieldsets = (
        (
            "Identity",
            {
                "fields": (
                    "project",
                    "company",
                )
            },
        ),
        (
            "Access",
            {
                "fields": (
                    "access_level",
                    "state",
                )
            },
        ),
        (
            "Grant / Revoke",
            {
                "fields": (
                    "granted_by",
                    "granted_at",
                    "revoked_by",
                    "revoked_at",
                    "revoke_reason",
                )
            },
        ),
        (
            "Audit",
            {
                "fields": (
                    "id",
                    "created_at",
                    "updated_at",
                )
            },
        ),
    )

    actions = ("action_grant", "action_revoke")

    @admin.action(description="Grant access for selected records")
    def action_grant(self, request: HttpRequest, queryset):
        ok, failed = 0, 0
        for obj in queryset:
            try:
                with transaction.atomic():
                    self._invoke_domain(obj, "grant", actor=request.user)
                ok += 1
            except (ValueError, ValidationError) as e:
                failed += 1
                self._message_error(request, f"{obj}: grant failed — {e}")
        if ok:
            self._message_success(request, f"Granted {ok} access record(s).")
        if failed and not ok:
            self._message_warning(request, f"No access granted. Failures: {failed}.")

    @admin.action(description="Revoke access for selected records")
    def action_revoke(self, request: HttpRequest, queryset):
        reason = "Revoked via admin bulk action"

        ok, failed = 0, 0
        for obj in queryset:
            try:
                with transaction.atomic():
                    self._invoke_domain(obj, "revoke", reason=reason, actor=request.user)
                ok += 1
            except (ValueError, ValidationError) as e:
                failed += 1
                self._message_error(request, f"{obj}: revoke failed — {e}")
        if ok:
            self._message_success(request, f"Revoked {ok} access record(s).")
        if failed and not ok:
            self._message_warning(request, f"No access revoked. Failures: {failed}.")
