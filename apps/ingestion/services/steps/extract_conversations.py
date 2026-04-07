def run_extract_conversations(job, config):
    return {"strategy": "conversation-normalizer", "source_type": job.source_type}
