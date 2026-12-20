from dataclasses import dataclass
import os
from pathlib import Path
try:
 from dotenv import load_dotenv
 load_dotenv()
except ImportError: pass
@dataclass(frozen=True)
class Settings:
 database_url:str="sqlite:///./data/capstone.db"
 ip_hash_secret:str="local-demo-ip-hash-secret-change-this"
 base_url:str="http://127.0.0.1:8000"
 demo_owner_key:str="local-demo-alpha-replace-me"
 demo_owner_key_beta:str="local-demo-beta-replace-me"
 geo_provider_a:str="https://ip-api.com/json"
 geo_provider_b:str="https://ipapi.co"
 geo_timeout_seconds:float=2
 rate_limit_per_minute:int=5
 notification_max_attempts:int=3
 max_body_bytes:int=16384
 auto_create_schema:bool=True
 @classmethod
 def from_env(cls):
  d=cls(); return cls(os.getenv("DATABASE_URL",d.database_url),os.getenv("IP_HASH_SECRET",d.ip_hash_secret),os.getenv("BASE_URL",d.base_url),os.getenv("DEMO_OWNER_KEY",d.demo_owner_key),os.getenv("DEMO_OWNER_KEY_BETA",d.demo_owner_key_beta),os.getenv("GEO_PROVIDER_A",d.geo_provider_a),os.getenv("GEO_PROVIDER_B",d.geo_provider_b),float(os.getenv("GEO_TIMEOUT_SECONDS",str(d.geo_timeout_seconds))),int(os.getenv("RATE_LIMIT_PER_MINUTE",str(d.rate_limit_per_minute))),int(os.getenv("NOTIFICATION_MAX_ATTEMPTS",str(d.notification_max_attempts))),int(os.getenv("MAX_BODY_BYTES",str(d.max_body_bytes))),os.getenv("AUTO_CREATE_SCHEMA","true").lower()=="true")
def ensure_sqlite_parent(url):
 if url.startswith("sqlite:///") and not url.endswith(":memory:"): Path(url.removeprefix("sqlite:///")).parent.mkdir(parents=True,exist_ok=True)
