from pydantic import BaseModel
from typing import List, Optional

class CommandRequest(BaseModel):
    command: str
    args: Optional[List[str]] = []
    url: Optional[str] = None
    user: Optional[str] = None
    secret: Optional[str] = None

class SmokeTestRequest(BaseModel):
    url: Optional[str] = None
    user: Optional[str] = None
    secret: Optional[str] = None
    max_retries: int = 3
