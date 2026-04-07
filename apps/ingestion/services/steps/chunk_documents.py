from apps.ingestion.services.strategies import ChunkStrategyRegistry


def run_chunk_documents(job, config):
    handler = ChunkStrategyRegistry.resolve(job.source_type)
    return handler(job, config) if handler else {"chunk_count": 0}
