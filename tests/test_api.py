from pathlib import Path
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, func
from app.database import Base, make_engine, make_session_factory
from app.main import create_app
from app.models import Tenant, OwnerKey, Widget, Submission, NotificationJob
from app.security import hash_owner_key
from app.settings import Settings
from app.worker import SafeNotificationAdapter
from types import SimpleNamespace

@pytest.fixture
def tmp_path():
    path=Path.cwd()/".test-data"/uuid4().hex
    path.mkdir(parents=True,exist_ok=True)
    return path

class Geo:
    async def lookup(self, ip): return {"country":"Testland","region":"Test Region","city":"Test City"}
class DownGeo:
    async def lookup(self, ip): return None
class Flaky:
    def __init__(self): self.calls=0
    def send(self, submission, widget):
        self.calls+=1
        if self.calls<2: raise RuntimeError("temporary")

def client(tmp_path, rate=5, geo=None, notifier=None, attempts=3):
    url=f"sqlite:///{(tmp_path/'test.db').as_posix()}"
    cfg=Settings(database_url=url,ip_hash_secret="test-secret",demo_owner_key="alpha-key",demo_owner_key_beta="beta-key",rate_limit_per_minute=rate,notification_max_attempts=attempts)
    app=create_app(cfg,geo=geo or Geo(),notifier=notifier)
    Base.metadata.create_all(app.state.engine)
    S=app.state.sessions
    with S() as db:
        db.add_all([Tenant(id="a",slug="a",name="Alpha"),Tenant(id="b",slug="b",name="Beta")]); db.flush()
        db.add_all([OwnerKey(tenant_id="a",key_hash=hash_owner_key("alpha-key")),OwnerKey(tenant_id="b",key_hash=hash_owner_key("beta-key"))])
        for tid,wid in (("a","widget-a"),("b","widget-b")):
            db.add(Widget(id=wid,tenant_id=tid,name=wid,fields=[{"name":"email","label":"Email","type":"email","required":True,"max_length":100}],allowed_origins=["*"],notification_target="console",config_version=1,active=True))
        db.commit()
    return TestClient(app), S

def post(c, wid="widget-a", key="idem-1", value="a@example.com", **kwargs):
    return c.post(f"/public/widgets/{wid}/submissions",headers={"Idempotency-Key":key,"Origin":"http://localhost:5174"},json={"values":{"email":value},**kwargs})

def test_auth_crud_and_tenant_isolation(tmp_path):
    c,_=client(tmp_path)
    assert c.get("/owner/widgets").status_code==401
    a={"X-Owner-Key":"alpha-key"}; b={"X-Owner-Key":"beta-key"}
    assert [x["id"] for x in c.get("/owner/widgets",headers=a).json()]==["widget-a"]
    assert c.get("/owner/widgets/widget-b",headers=a).status_code==404
    created=c.post("/owner/widgets",headers=a,json={"name":"Waitlist","fields":[{"name":"email","label":"Email","type":"email"}]})
    assert created.status_code==201
    assert c.patch("/owner/widgets/widget-b",headers=a,json={"name":"stolen"}).status_code==404
    assert c.get("/owner/widgets/widget-a",headers=b).status_code==404

def test_embed_cache_cors_validation_and_size(tmp_path):
    c,_=client(tmp_path)
    assert c.get("/owner/widgets/widget-a/embed",headers={"X-Owner-Key":"alpha-key"}).json()["snippet"].startswith("<script")
    js=c.get("/assets/widget.v1.js"); assert "immutable" in js.headers["cache-control"]
    cfg=c.get("/public/widgets/widget-a/config"); assert cfg.status_code==200 and "max-age=60" in cfg.headers["cache-control"]
    pre=c.options("/public/widgets/widget-a/submissions",headers={"Origin":"https://customer.example","Access-Control-Request-Method":"POST"}); assert pre.status_code==204 and pre.headers["access-control-allow-origin"]=="*"
    assert post(c,value="not-email").status_code==422
    big=c.post("/public/widgets/widget-a/submissions",headers={"Idempotency-Key":"large"},content=b"x"*20000)
    assert big.status_code==413

def test_honeypot_idempotency_geo_and_owner_dashboard(tmp_path):
    c,S=client(tmp_path)
    assert post(c,key="bot",website="spam").status_code==202
    with S() as db: assert db.scalar(select(func.count()).select_from(Submission))==0
    one=post(c,key="same"); two=post(c,key="same")
    assert one.status_code==202 and two.json()["duplicate"] is True
    with S() as db:
        row=db.scalar(select(Submission)); assert row.city=="Test City"
        assert db.scalar(select(func.count()).select_from(NotificationJob))==1
    dash=c.get("/owner/dashboard",headers={"X-Owner-Key":"alpha-key"}).json()
    assert dash["total_submissions"]==1
    assert c.get("/owner/submissions",headers={"X-Owner-Key":"beta-key"}).json()==[]

def test_rate_limit_and_geo_all_down_still_stores(tmp_path):
    c,S=client(tmp_path,rate=1,geo=DownGeo())
    assert post(c,key="one").status_code==202
    assert post(c,key="two").status_code==429
    with S() as db:
        row=db.scalar(select(Submission)); assert row is not None and row.city is None

def test_worker_retries_and_terminal_failure_visible(tmp_path):
    flaky=Flaky(); c,S=client(tmp_path,notifier=flaky)
    assert post(c,key="retry").status_code==202
    with S() as db:
        job=db.scalar(select(NotificationJob)); assert job.status=="sent" and job.attempts==2
    class Broken:
        def send(self,*args): raise RuntimeError("provider gone")
    failed,S2=client(tmp_path / "broken",notifier=Broken(),attempts=2)
    assert post(failed,key="failed").status_code==202
    with S2() as db:
        jobs=list(db.scalars(select(NotificationJob).where(NotificationJob.status=="failed")))
        assert jobs and jobs[0].attempts==2
    assert failed.get("/owner/notifications/failed",headers={"X-Owner-Key":"alpha-key"}).json()

def test_webhook_requires_https_and_allowlisted_host(monkeypatch):
    calls=[]
    class Response:
        def raise_for_status(self): pass
    monkeypatch.setattr("app.worker.httpx.post",lambda *a,**kw:(calls.append((a,kw)) or Response()))
    adapter=SafeNotificationAdapter(["hooks.example"])
    sub=SimpleNamespace(id="sub-1",values={"email":"a@example.com"},created_at=__import__("datetime").datetime.now())
    good=SimpleNamespace(id="widget-1",notification_target="https://hooks.example/lead")
    adapter.send(sub,good)
    assert calls and calls[0][1]["follow_redirects"] is False
    for target in ("http://hooks.example/lead","https://other.example/lead","https://user:pass@hooks.example/lead"):
        with pytest.raises(ValueError): adapter.send(sub,SimpleNamespace(id="widget-1",notification_target=target))
