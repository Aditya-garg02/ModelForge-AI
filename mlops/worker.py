from celery import Celery

from backend.app.config import settings
from backend.app.services import run_job

app = Celery("modelforge", broker=settings().broker_url)
app.conf.update(
    task_default_queue="modelforge-training",
    task_ignore_result=True,
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
    broker_transport_options={"socket_connect_timeout": 3, "socket_timeout": 4, "retry_on_timeout": False},
)


@app.task(name="modelforge.train")
def execute(job_id):
    run_job(job_id)
