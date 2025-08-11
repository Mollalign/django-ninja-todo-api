from ninja import Schema
from typing import Optional
from datetime import datetime

class TodoIn(Schema):
    title: str
    description: Optional[str] = ""
    completed: Optional[bool] = False

class TodoOut(Schema):
    id: int
    title: str
    description: str
    completed: bool
    attachment: Optional[str] = None
    created_at: datetime       
    updated_at: datetime    

class PaginatedTodos(Schema):
    items: list[TodoOut]
    meta: dict
