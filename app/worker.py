import logging, time
from datetime import datetime, timezone
from urllib.parse import urlsplit
import httpx
from sqlalchemy.orm import Session
from .models import NotificationJob, Submission, Widget
log=logging.getLogger("notification-worker")
class SafeNotificationAdapter:
 def __init__(self,allowed_hosts=()): self.allowed_hosts={h.strip().lower() for h in allowed_hosts if h.strip()}
 def send(self,submission,widget):
  target=widget.notification_target
  payload={"event":"lead.created","widget_id":widget.id,"submission_id":submission.id,"values":submission.values,"created_at":submission.created_at.isoformat()}
  if target=="console": log.info("[notification] %s",payload); return
  parsed=urlsplit(target)
  if parsed.scheme!="https" or not parsed.hostname or parsed.hostname.lower() not in self.allowed_hosts:
   raise ValueError("Webhook must use HTTPS and a host in WEBHOOK_ALLOWED_HOSTS")
  if parsed.username or parsed.password: raise ValueError("Credentials in webhook URLs are not accepted")
  response=httpx.post(target,json=payload,timeout=5.0,follow_redirects=False)
  response.raise_for_status()
class NotificationWorker:
 def __init__(self,notifier=None,max_attempts=3,webhook_allowed_hosts=()): self.notifier=notifier or SafeNotificationAdapter(webhook_allowed_hosts); self.max_attempts=max_attempts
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
