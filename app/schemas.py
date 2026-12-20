from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal
class FieldSpec(BaseModel):
 model_config=ConfigDict(extra="forbid")
 name:str=Field(pattern=r"^[a-z][a-z0-9_]{0,39}$"); label:str=Field(min_length=1,max_length=80); type:Literal["text","email","tel","textarea"]="text"; required:bool=True; max_length:int=Field(default=300,ge=1,le=2000)
class WidgetCreate(BaseModel):
 model_config=ConfigDict(extra="forbid")
 name:str=Field(min_length=1,max_length=120); fields:list[FieldSpec]=Field(min_length=1,max_length=10); allowed_origins:list[str]=Field(default_factory=lambda:["*"]); notification_target:str=Field(default="console",max_length=200)
class WidgetUpdate(BaseModel):
 model_config=ConfigDict(extra="forbid")
 name:str|None=Field(default=None,min_length=1,max_length=120); fields:list[FieldSpec]|None=Field(default=None,min_length=1,max_length=10); allowed_origins:list[str]|None=None; notification_target:str|None=Field(default=None,max_length=200); active:bool|None=None
class WidgetOut(BaseModel):
 id:str; name:str; fields:list[dict]; allowed_origins:list[str]; notification_target:str; config_version:int; active:bool; created_at:datetime
class SubmissionOut(BaseModel):
 id:str; widget_id:str; values:dict[str,str]; source_origin:str|None; country:str|None; region:str|None; city:str|None; created_at:datetime
