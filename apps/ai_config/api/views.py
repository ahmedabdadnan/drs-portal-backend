from django.contrib.auth import get_user_model
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.ai_config.api.authentication import InternalServiceTokenAuthentication
from apps.ai_config.api.throttling import InternalAiConfigThrottle
from apps.ai_config.api.serializers import OrchestratorBundleSerializer, OrchestratorRequestLogSerializer
from apps.ai_config.models import AgentDefinition, ModelProvider, ModelRegistration, OrchestratorConfig
from apps.ai_config.services.telemetry import TelemetryReceiver
from apps.companies.models import Company

User = get_user_model()


class OrchestratorBundleView(APIView):
    authentication_classes = [InternalServiceTokenAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [InternalAiConfigThrottle]

    def get(self, request, company_id):
        company = get_object_or_404(Company, pk=company_id)
        providers = ModelProvider.objects.filter(company=company, is_available=True)
        models = ModelRegistration.objects.filter(company=company, is_available=True)
        config = get_object_or_404(OrchestratorConfig, company=company)
        agents = AgentDefinition.objects.filter(state="active").filter(
            Q(company=company)
            | Q(availability="all_companies")
            | Q(availability="selected_companies", available_companies=company)
        ).distinct()
        payload = OrchestratorBundleSerializer(
            {
                "company": company,
                "providers": providers,
                "models": models,
                "orchestrator_config": config,
                "agents": agents,
            }
        ).data
        return Response(payload)


class TelemetryView(APIView):
    authentication_classes = [InternalServiceTokenAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [InternalAiConfigThrottle]

    def post(self, request):
        serializer = OrchestratorRequestLogSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        TelemetryReceiver.ingest(serializer.validated_data)
        return Response(status=status.HTTP_201_CREATED)


class TelemetryBatchView(APIView):
    authentication_classes = [InternalServiceTokenAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [InternalAiConfigThrottle]

    def post(self, request):
        if not isinstance(request.data, list):
            return Response({"detail": "Payload must be a list."}, status=status.HTTP_400_BAD_REQUEST)
        serializer = OrchestratorRequestLogSerializer(data=request.data, many=True)
        serializer.is_valid(raise_exception=True)
        TelemetryReceiver.ingest_batch(serializer.validated_data)
        return Response({"count": len(serializer.validated_data)}, status=status.HTTP_201_CREATED)


class TokenVersionView(APIView):
    authentication_classes = [InternalServiceTokenAuthentication]
    permission_classes = [AllowAny]
    throttle_classes = [InternalAiConfigThrottle]

    def get(self, request, user_id):
        user = get_object_or_404(User, pk=user_id)
        return Response({"user_id": str(user.id), "token_version": int(user.token_version)})
