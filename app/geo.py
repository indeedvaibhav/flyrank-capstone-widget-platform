import ipaddress, logging
import httpx
log=logging.getLogger(__name__)
class GeoLookup:
 def __init__(self,provider_a,provider_b,timeout): self.a,self.b,self.timeout=provider_a.rstrip("/"),provider_b.rstrip("/"),timeout
 async def lookup(self,ip):
  try:
   if not ipaddress.ip_address(ip).is_global: return None
  except ValueError: return None
  for name,url in (("a",f"{self.a}/{ip}?fields=status,country,regionName,city"),("b",f"{self.b}/{ip}/json/")):
   try:
    async with httpx.AsyncClient(timeout=self.timeout) as client: r=await client.get(url); r.raise_for_status(); data=r.json()
    if name=="a" and data.get("status")!="success": continue
    if name=="b" and data.get("error"): continue
    return {"country":data.get("country") or data.get("country_name"),"region":data.get("regionName") or data.get("region"),"city":data.get("city")}
   except Exception as exc: log.warning("Geo provider %s unavailable: %s",name,type(exc).__name__)
  log.warning("Both geo providers unavailable; submission will be saved without location"); return None
