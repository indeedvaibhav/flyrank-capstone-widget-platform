from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone
from typing import Annotated
from uuid import uuid4

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from .database import Base, make_engine, make_session_factory
from .geo import GeoLookup
from .models import Tenant, OwnerKey, Widget, Submission, RateLimitEvent, NotificationJob
from .schemas import WidgetCreate, WidgetUpdate, WidgetOut, SubmissionOut
from .security import hash_owner_key, hash_client_ip
from .settings import Settings
from .worker import NotificationWorker

log = logging.getLogger("capstone")


def create_app(settings: Settings | None = None, geo=None, notifier=None) -> FastAPI:
    cfg = settings or Settings.from_env()
    engine = make_engine(cfg.database_url)
    if cfg.auto_create_schema:
        Base.metadata.create_all(engine)
    Sessions = make_session_factory(engine)
    geo_service = geo or GeoLookup(cfg.geo_provider_a, cfg.geo_provider_b, cfg.geo_timeout_seconds)
    worker = NotificationWorker(notifier=notifier, max_attempts=cfg.notification_max_attempts,
                                webhook_allowed_hosts=cfg.webhook_allowed_hosts.split(","))
    app = FastAPI(title="Widget & Lead Capture API", version="1.0.0")
    app.state.engine, app.state.sessions, app.state.settings = engine, Sessions, cfg

    def db_dep():
        with Sessions() as db:
            yield db

    def owner_dep(x_owner_key: Annotated[str | None, Header()] = None, db: Session = Depends(db_dep)):
        if not x_owner_key:
            raise HTTPException(401, "X-Owner-Key header required")
        row = db.scalar(select(OwnerKey).where(OwnerKey.key_hash == hash_owner_key(x_owner_key), OwnerKey.active.is_(True)))
        if not row:
            raise HTTPException(401, "Invalid owner key")
        return row.tenant_id

    def owned(db, tenant_id, widget_id):
        item = db.scalar(select(Widget).where(Widget.id == widget_id, Widget.tenant_id == tenant_id))
        if not item:
            raise HTTPException(404, "Widget not found")
        return item

    def run_job(job_id: str):
        with Sessions() as db:
            job = db.get(NotificationJob, job_id)
            if job:
                worker.run(db, job)

    @app.middleware("http")
    async def body_limit(request: Request, call_next):
        if request.url.path.startswith("/public/"):
            try:
                if int(request.headers.get("content-length", "0")) > cfg.max_body_bytes:
                    return JSONResponse({"detail": "Request body too large"}, status_code=413)
            except ValueError:
                return JSONResponse({"detail": "Invalid Content-Length"}, status_code=400)
        response = await call_next(request)
        if request.url.path.startswith(("/public/", "/assets/")):
            origin = request.headers.get("origin")
            if origin:
                response.headers["Access-Control-Allow-Origin"] = "*"
                response.headers["Vary"] = "Origin"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, Idempotency-Key"
        return response

    @app.options("/public/{path:path}")
    def public_options(path: str):
        return Response(status_code=204)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/owner/widgets", response_model=WidgetOut, status_code=201)
    def create_widget(payload: WidgetCreate, tenant_id=Depends(owner_dep), db: Session = Depends(db_dep)):
        widget = Widget(id=str(uuid4()), tenant_id=tenant_id, name=payload.name, fields=[x.model_dump() for x in payload.fields],
                        allowed_origins=payload.allowed_origins, notification_target=payload.notification_target,
                        config_version=1, active=True, created_at=datetime.now(timezone.utc))
        db.add(widget); db.commit(); db.refresh(widget)
        return widget

    @app.get("/owner/widgets", response_model=list[WidgetOut])
    def list_widgets(tenant_id=Depends(owner_dep), db: Session = Depends(db_dep)):
        return list(db.scalars(select(Widget).where(Widget.tenant_id == tenant_id).order_by(Widget.created_at.desc())))

    @app.get("/owner/widgets/{widget_id}", response_model=WidgetOut)
    def get_widget(widget_id: str, tenant_id=Depends(owner_dep), db: Session = Depends(db_dep)):
        return owned(db, tenant_id, widget_id)

    @app.patch("/owner/widgets/{widget_id}", response_model=WidgetOut)
    def update_widget(widget_id: str, payload: WidgetUpdate, tenant_id=Depends(owner_dep), db: Session = Depends(db_dep)):
        item = owned(db, tenant_id, widget_id)
        for key, value in payload.model_dump(exclude_unset=True).items():
            if key == "fields" and value is not None: value = [x.model_dump() for x in value]
            setattr(item, key, value)
        item.config_version += 1; db.commit(); db.refresh(item); return item

    @app.delete("/owner/widgets/{widget_id}", status_code=204)
    def delete_widget(widget_id: str, tenant_id=Depends(owner_dep), db: Session = Depends(db_dep)):
        item = owned(db, tenant_id, widget_id); item.active = False; item.config_version += 1; db.commit(); return Response(status_code=204)

    @app.get("/owner/widgets/{widget_id}/embed")
    def embed(widget_id: str, request: Request, tenant_id=Depends(owner_dep), db: Session = Depends(db_dep)):
        item = owned(db, tenant_id, widget_id)
        base = cfg.base_url or str(request.base_url).rstrip("/")
        return {"widget_id": item.id, "snippet": f'<script src="{base}/assets/widget.v1.js" data-widget-id="{item.id}"></script>'}

    @app.get("/public/widgets/{widget_id}/config")
    def public_config(widget_id: str, db: Session = Depends(db_dep)):
        item = db.get(Widget, widget_id)
        if not item or not item.active: raise HTTPException(404, "Widget not found")
        return JSONResponse({"id": item.id, "name": item.name, "fields": item.fields, "version": item.config_version}, headers={"Cache-Control": "public, max-age=60"})

    @app.post("/public/widgets/{widget_id}/submissions", status_code=202)
    async def submit(widget_id: str, request: Request, background: BackgroundTasks,
                     idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
                     db: Session = Depends(db_dep)):
        item = db.get(Widget, widget_id)
        if not item or not item.active: raise HTTPException(404, "Widget not found")
        if not idempotency_key or len(idempotency_key) > 128: raise HTTPException(400, "Valid Idempotency-Key required")
        raw = await request.body()
        if len(raw) > cfg.max_body_bytes: raise HTTPException(413, "Request body too large")
        try: data = json.loads(raw or b"{}")
        except json.JSONDecodeError: raise HTTPException(400, "Body must be valid JSON")
        if not isinstance(data, dict): raise HTTPException(422, "Body must be a JSON object")
        if str(data.get("website", "")).strip(): return JSONResponse({"accepted": True}, status_code=202)
        values = data.get("values", {})
        if not isinstance(values, dict): raise HTTPException(422, "values must be an object")
        definitions = {f["name"]: f for f in item.fields}
        errors = {}
        for name, field in definitions.items():
            value = values.get(name, "")
            if field.get("required") and not str(value).strip(): errors[name] = "required"
            if len(str(value)) > int(field.get("max_length", 500)): errors[name] = "too long"
            if field.get("type") == "email" and value and ("@" not in str(value) or "." not in str(value).split("@")[-1]): errors[name] = "invalid email"
        if set(values) - set(definitions): errors["values"] = "unknown fields"
        if errors: raise HTTPException(422, detail={"errors": errors})
        old = db.scalar(select(Submission).where(Submission.widget_id == widget_id, Submission.idempotency_key == idempotency_key))
        if old: return {"id": old.id, "accepted": True, "duplicate": True}
        now = int(time.time()); ip = hash_client_ip(request.client.host if request.client else "unknown", cfg.ip_hash_secret)
        db.query(RateLimitEvent).filter(RateLimitEvent.created_epoch < now - 60).delete(synchronize_session=False)
        recent = db.scalar(select(func.count()).select_from(RateLimitEvent).where(RateLimitEvent.widget_id == widget_id, RateLimitEvent.ip_hash == ip, RateLimitEvent.created_epoch >= now - 60)) or 0
        if recent >= cfg.rate_limit_per_minute: raise HTTPException(429, "Rate limit exceeded")
        event = RateLimitEvent(widget_id=widget_id, ip_hash=ip, created_epoch=now); db.add(event)
        try:
            place = await geo_service.lookup(request.client.host if request.client else "")
        except Exception as exc:
            log.warning("Geo lookup unavailable; retaining lead without location: %s", exc); place = None
        submission = Submission(id=str(uuid4()), widget_id=widget_id, idempotency_key=idempotency_key,
            values=values, source_origin=request.headers.get("origin"), country=(place or {}).get("country"),
            region=(place or {}).get("region"), city=(place or {}).get("city"), created_at=datetime.now(timezone.utc))
        job = NotificationJob(id=str(uuid4()), submission_id=submission.id, status="pending", attempts=0, created_at=datetime.now(timezone.utc))
        db.add_all([submission, job]); db.commit()
        background.add_task(run_job, job.id)
        return {"id": submission.id, "accepted": True, "duplicate": False}

    @app.get("/owner/submissions", response_model=list[SubmissionOut])
    def submissions(tenant_id=Depends(owner_dep), db: Session = Depends(db_dep)):
        return list(db.scalars(select(Submission).join(Widget).where(Widget.tenant_id == tenant_id).order_by(Submission.created_at.desc())))

    @app.get("/owner/dashboard")
    def dashboard(tenant_id=Depends(owner_dep), db: Session = Depends(db_dep)):
        count = db.scalar(select(func.count()).select_from(Submission).join(Widget).where(Widget.tenant_id == tenant_id)) or 0
        by_widget = db.execute(select(Widget.name, func.count(Submission.id)).outerjoin(Submission).where(Widget.tenant_id == tenant_id).group_by(Widget.id)).all()
        failed = db.scalar(select(func.count()).select_from(NotificationJob).join(Submission).join(Widget).where(Widget.tenant_id == tenant_id, NotificationJob.status == "failed")) or 0
        return {"total_submissions": count, "by_widget": [{"widget": n, "count": c} for n,c in by_widget], "failed_notifications": failed}

    @app.get("/owner/notifications/failed")
    def failed_notifications(tenant_id=Depends(owner_dep), db: Session = Depends(db_dep)):
        rows = db.scalars(select(NotificationJob).join(Submission).join(Widget).where(Widget.tenant_id == tenant_id, NotificationJob.status == "failed"))
        return [{"id": j.id, "submission_id": j.submission_id, "attempts": j.attempts, "last_error": j.last_error} for j in rows]

    @app.get("/assets/widget.v1.js", include_in_schema=False)
    def widget_js():
        js = '''(()=>{const s=document.currentScript,id=s?.dataset.widgetId;if(!id)return;const origin=new URL(s.src).origin;fetch(`${origin}/public/widgets/${id}/config`).then(r=>r.json()).then(c=>{const host=document.createElement('div');(s.parentNode||document.body).insertBefore(host,s.nextSibling);const root=host.attachShadow({mode:'open'});const box=document.createElement('section');box.innerHTML=`<style>:host{font:14px system-ui;color:#26364a}.card{border:1px solid #ccd5df;border-radius:12px;padding:16px;max-width:320px;background:white;box-shadow:0 8px 24px #26364a22}label{display:block;margin:10px 0}input,textarea{box-sizing:border-box;width:100%;padding:9px;border:1px solid #9aa8b8;border-radius:6px}button{background:#3b82f6;color:white;border:0;border-radius:6px;padding:10px 14px;cursor:pointer}.trap{position:absolute;left:-10000px}</style><div class="card"><strong></strong><form><span class="trap"><label>Website<input name="website" tabindex="-1" autocomplete="off"></label></span><div class="fields"></div><button>Send</button><output></output></form></div>`;box.querySelector('strong').textContent=c.name;const fields=box.querySelector('.fields');for(const f of c.fields){const l=document.createElement('label');l.textContent=f.label;const input=document.createElement(f.type==='textarea'?'textarea':'input');if(input.tagName==='INPUT')input.type=f.type==='email'?'email':f.type==='tel'?'tel':'text';input.name=f.name;input.required=!!f.required;input.maxLength=f.max_length||500;l.append(input);fields.append(l)}box.querySelector('form').addEventListener('submit',async e=>{e.preventDefault();const fd=new FormData(e.currentTarget),values={};for(const f of c.fields)values[f.name]=fd.get(f.name)||'';const out=box.querySelector('output');try{const r=await fetch(`${origin}/public/widgets/${id}/submissions`,{method:'POST',headers:{'Content-Type':'application/json','Idempotency-Key':crypto.randomUUID()},body:JSON.stringify({values,website:fd.get('website')})});out.textContent=r.ok?'Thanks — your message was sent.':'Please check the form and try again.'}catch(_){out.textContent='Unable to send right now.'}});root.append(box)}).catch(()=>console.warn('Lead widget config unavailable'))})();'''
        return Response(js, media_type="application/javascript", headers={"Cache-Control": "public, max-age=31536000, immutable"})

    return app


app = create_app()
