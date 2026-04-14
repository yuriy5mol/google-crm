from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime

class ClientBase(BaseModel):
    name: str
    phone: Optional[str] = None
    email: Optional[str] = None
    status: str = "active"

class ClientCreate(ClientBase):
    pass

class ClientUpdate(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    status: Optional[str] = None

class Client(ClientBase):
    id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

class DealBase(BaseModel):
    title: str
    amount: float
    status: str = "new"

class DealCreate(DealBase):
    client_id: Optional[int] = None

class DealUpdate(BaseModel):
    title: Optional[str] = None
    amount: Optional[float] = None
    status: Optional[str] = None
    client_id: Optional[int] = None

class Deal(DealBase):
    id: int
    client_id: Optional[int] = None
    created_at: datetime

    class Config:
        from_attributes = True

class TaskBase(BaseModel):
    title: str
    description: Optional[str] = None
    is_done: int = 0  # 0 for false, 1 for true
    client_id: Optional[int] = None
    deal_id: Optional[int] = None

class TaskCreate(TaskBase):
    pass

class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    is_done: Optional[int] = None
    client_id: Optional[int] = None
    deal_id: Optional[int] = None

class Task(TaskBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True
