from apps.ai_config.models import OrchestratorRequestLog


class TelemetryReceiver:
    @staticmethod
    def ingest(payload: dict):
        return OrchestratorRequestLog.objects.create(**payload)

    @staticmethod
    def ingest_batch(payloads: list[dict]):
        logs = [OrchestratorRequestLog(**payload) for payload in payloads]
        return OrchestratorRequestLog.objects.bulk_create(logs)
