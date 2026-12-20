from sqlalchemy import select
from .database import Base, make_engine, make_session_factory
from .settings import Settings
from .models import Tenant, OwnerKey, Widget
from .security import hash_owner_key
from datetime import datetime, timezone

def seed():
    cfg=Settings.from_env(); engine=make_engine(cfg.database_url); Base.metadata.create_all(engine); S=make_session_factory(engine)
    with S() as db:
        for slug, key, name in [("demo-alpha",cfg.demo_owner_key,"Demo Alpha"),("demo-beta",cfg.demo_owner_key_beta,"Demo Beta")]:
            tenant=db.scalar(select(Tenant).where(Tenant.slug==slug))
            if not tenant:
                tenant=Tenant(id=slug, name=name,slug=slug); db.add(tenant); db.flush()
            if not db.scalar(select(OwnerKey).where(OwnerKey.key_hash==hash_owner_key(key))): db.add(OwnerKey(tenant_id=tenant.id,key_hash=hash_owner_key(key),active=True))
            if not db.scalar(select(Widget).where(Widget.tenant_id==tenant.id)):
                db.add(Widget(id=f"{slug}-contact",tenant_id=tenant.id,name=f"{name} contact",fields=[{"name":"name","label":"Your name","type":"text","required":True,"max_length":100},{"name":"email","label":"Email","type":"email","required":True,"max_length":254},{"name":"message","label":"Message","type":"textarea","required":True,"max_length":1000}],allowed_origins=["*"],notification_target="console",config_version=1,active=True,created_at=datetime.now(timezone.utc)))
        db.commit()
    print("Seeded demo tenants and widgets. Demo keys are in your local .env; do not use these defaults in production.")

if __name__ == "__main__": seed()
