from celery import shared_task
from .engine import generate_timetable

@shared_task
def generate_version_schedule(version_id):
    return generate_timetable(version_id)
