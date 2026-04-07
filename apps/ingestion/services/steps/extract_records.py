def run_extract_records(job, config):
    return {"strategy": "record-flattener", "source_type": job.source_type}
