from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken

from apps.departments.models import Department
from apps.users.models import (
    DirectPermissionGrant,
    Permission,
    Role,
    RoleAssignment,
    RolePermission,
    User,
    UserProjectRole,
)


class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = "__all__"


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        exclude = ("password",)


class RoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Role
        fields = "__all__"


class UserProjectRoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserProjectRole
        fields = "__all__"


class PermissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Permission
        fields = "__all__"


class RolePermissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = RolePermission
        fields = "__all__"


class RoleAssignmentSerializer(serializers.ModelSerializer):
    def validate(self, attrs):
        data = {}
        if self.instance:
            for field in ("user", "role", "scope", "company", "project", "department", "is_active"):
                data[field] = getattr(self.instance, field)
        data.update(attrs)
        instance = RoleAssignment(**data)
        instance.full_clean(exclude=["user", "role"])
        return attrs

    class Meta:
        model = RoleAssignment
        fields = "__all__"


class DirectPermissionGrantSerializer(serializers.ModelSerializer):
    def validate(self, attrs):
        data = {}
        if self.instance:
            for field in ("user", "permission", "scope", "company", "project", "department", "is_active", "is_grant", "reason"):
                data[field] = getattr(self.instance, field)
        data.update(attrs)
        instance = DirectPermissionGrant(**data)
        instance.full_clean(exclude=["user", "permission"])
        return attrs

    class Meta:
        model = DirectPermissionGrant
        fields = "__all__"


class PortalTokenObtainPairSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        try:
            user = User.objects.get(email=attrs["email"], is_active=True)
        except User.DoesNotExist as exc:
            raise serializers.ValidationError("Invalid credentials.") from exc

        if not user.check_password(attrs["password"]):
            raise serializers.ValidationError("Invalid credentials.")

        refresh = RefreshToken.for_user(user)
        refresh["token_version"] = user.token_version
        role_assignments = list(
            user.role_assignments.filter(is_active=True).values(
                "role__name", "scope", "company_id", "project_id", "department_id"
            )
        )
        department_id = str(user.department_id) if user.department_id else None
        department_name = user.department.name if user.department_id else None
        refresh["roles"] = role_assignments
        refresh["department_id"] = department_id
        refresh["department_name"] = department_name
        access = refresh.access_token
        access["token_version"] = user.token_version
        access["roles"] = role_assignments
        access["department_id"] = department_id
        access["department_name"] = department_name
        return {
            "refresh": str(refresh),
            "access": str(access),
            "token_version": user.token_version,
            "roles": role_assignments,
            "department_id": department_id,
            "department_name": department_name,
        }
