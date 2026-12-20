import logging, time
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from .models import NotificationJob, Submission, Widget
log=logging.getLogger("notification-worker")
class ConsoleNotifier:
 def send(self,submission,widget): log.info("Notification for widget=%s submission=%s target=%s",widget.id,submission.id,widget.notification_target)
class NotificationWorker:
 def __init__(self,notifier=None,max_attempts=3): self.notifier=notifier or ConsoleNotifier(); self.max_attempts=max_attempts
 def run(self,db:Session,job:NotificationJob):
  sub=db.get(Submission,job.submission_id); widget=db.get(Widget,sub.widget_id) if sub else None
  if not sub or not widget: job.status="failed"; job.last_error="submission or widget missing"; db.commit(); log.error("ALERT: notification source missing"); return
  for attempt in range(1,self.max_attempts+1):
   job.status="running"; job.attempts=attempt; db.commit()
   try: self.notifier.send(sub,widget)
   except Exception as exc:
    job.last_error=str(exc)[:500]
    if attempt==self.max_attempts: job.status="failed"; db.commit(); log.error("ALERT: notification job %s failed after %s attempts",job.id,attempt); return
    job.status="pending"; db.commit(); time.sleep(.01*2**(attempt-1))
   else: job.status="sent"; job.last_error=None; job.completed_at=datetime.now(timezone.utc); db.commit(); return
