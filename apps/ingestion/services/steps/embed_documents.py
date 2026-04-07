from apps.ingestion.services.strategies import EmbeddingStrategyRegistry


def run_embed_documents(job, config):
    handler = EmbeddingStrategyRegistry.resolve(job.source_type)
    return handler(job, config) if handler else {"embedded": 0}
