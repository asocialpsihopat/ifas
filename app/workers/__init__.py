# Import all submodules to make them accessible via app.workers.submodule
# Note: celery must be imported before tasks to avoid circular import issues
from app.workers import celery as _celery
from app.workers import tasks as _tasks

# Re-export for convenience
process_csv_upload = _tasks.process_csv_upload
process_feedback_chunking = _tasks.process_feedback_chunking
process_feedbacks_batch = _tasks.process_feedbacks_batch
generate_embeddings_batch = _tasks.generate_embeddings_batch
celery_app = _tasks.celery_app
