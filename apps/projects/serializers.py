from rest_framework import serializers

from apps.projects.models import Project, ProjectCompanyAccess, ProjectMembership


class ProjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = "__all__"


class ProjectMembershipSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProjectMembership
        fields = "__all__"


class ProjectCompanyAccessSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProjectCompanyAccess
        fields = "__all__"
