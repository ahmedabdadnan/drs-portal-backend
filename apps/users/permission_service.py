from __future__ import annotations

from typing import Any
from django.db.models import Q

from apps.companies.models import CompanyMembership
from apps.projects.models import ProjectMembership
from apps.users.models import DirectPermissionGrant, RoleAssignment, RolePermission


class PermissionService:
    @staticmethod
    def has_perm(user, code: str, company_id=None, project_id=None, department_id=None) -> bool:
        if not user or not user.is_authenticated or not user.is_active:
            return False

        direct_deny = DirectPermissionGrant.objects.filter(
            user=user,
            permission__code=code,
            is_active=True,
            is_grant=False,
            company_id=company_id,
            project_id=project_id,
            department_id=department_id,
        ).exists()
        if direct_deny:
            return False

        role_allow = RolePermission.objects.filter(
            permission__code=code,
            permission__is_active=True,
            role__role_assignments__user=user,
            role__role_assignments__is_active=True,
        )
        if department_id:
            role_allow = role_allow.filter(
                Q(role__role_assignments__scope=RoleAssignment.Scope.SYSTEM)
                | Q(
                    role__role_assignments__scope=RoleAssignment.Scope.DEPARTMENT,
                    role__role_assignments__department_id=department_id,
                )
            )
        elif company_id:
            role_allow = role_allow.filter(
                Q(role__role_assignments__scope=RoleAssignment.Scope.SYSTEM)
                | Q(
                    role__role_assignments__scope=RoleAssignment.Scope.COMPANY,
                    role__role_assignments__company_id=company_id,
                )
            )
        elif project_id:
            role_allow = role_allow.filter(
                Q(role__role_assignments__scope=RoleAssignment.Scope.SYSTEM)
                | Q(
                    role__role_assignments__scope=RoleAssignment.Scope.PROJECT,
                    role__role_assignments__project_id=project_id,
                )
            )
        else:
            role_allow = role_allow.filter(role__role_assignments__scope=RoleAssignment.Scope.SYSTEM)

        if role_allow.exists():
            if department_id and str(getattr(user, "department_id", "") or "") != str(department_id):
                return False
            if company_id and not CompanyMembership.objects.filter(
                company_id=company_id, user=user, state=CompanyMembership.State.ACTIVE
            ).exists():
                return False
            if project_id and not ProjectMembership.objects.filter(
                project_id=project_id, user=user, state=ProjectMembership.State.ACTIVE
            ).exists():
                return False
            return True

        direct_allow = DirectPermissionGrant.objects.filter(
            user=user,
            permission__code=code,
            permission__is_active=True,
            is_active=True,
            is_grant=True,
            company_id=company_id,
            project_id=project_id,
            department_id=department_id,
        ).exists()
        return direct_allow


def extract_context_ids(obj: Any):
    company_id = getattr(obj, "company_id", None)
    project_id = getattr(obj, "project_id", None)
    department_id = getattr(obj, "department_id", None)
    if project_id and not company_id and hasattr(obj, "project"):
        company_id = getattr(getattr(obj, "project", None), "company_id", None)
    return company_id, project_id, department_id
