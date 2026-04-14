import sys
import os
# Позволяет запускать файл из любой папки, добавляя корневую директорию в пути поиска модулей
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from fastapi import FastAPI, HTTPException, Depends
from typing import List, Optional

from app.schemas import (
    ClientCreate, ClientUpdate, Client,
    DealCreate, DealUpdate, Deal,
    TaskCreate, TaskUpdate, Task
)
from app.database import CRMDatabase

app = FastAPI(title="Mini-CRM Business Process Backend")

# Initialize DB connection singleton
db = CRMDatabase("crm_db.sqlite")

# Dependency to get db instance
def get_db():
    return db

# --- Clients ---
@app.post("/clients/", response_model=Client, tags=["Clients"])
def create_client(client: ClientCreate, db: CRMDatabase = Depends(get_db)):
    return db.create_client(client.model_dump())

@app.get("/clients/", response_model=List[Client], tags=["Clients"])
def search_clients(query: Optional[str] = None, status: Optional[str] = None, db: CRMDatabase = Depends(get_db)):
    return db.search_clients(query, status)

@app.get("/clients/{client_id}", response_model=Client, tags=["Clients"])
def get_client(client_id: int, db: CRMDatabase = Depends(get_db)):
    client = db.get_client(client_id)
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")
    return client

@app.put("/clients/{client_id}", response_model=Client, tags=["Clients"])
def update_client(client_id: int, client: ClientUpdate, db: CRMDatabase = Depends(get_db)):
    updated = db.update_client(client_id, client.model_dump(exclude_unset=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Client not found")
    return updated

@app.delete("/clients/{client_id}", tags=["Clients"])
def delete_client(client_id: int, db: CRMDatabase = Depends(get_db)):
    success = db.delete_client(client_id)  # soft-delete (archive)
    if not success:
        raise HTTPException(status_code=404, detail="Client not found")
    return {"message": "Client archived successfully"}

# --- Deals ---
@app.post("/deals/", response_model=Deal, tags=["Deals"])
def create_deal(deal: DealCreate, db: CRMDatabase = Depends(get_db)):
    return db.create_deal(deal.model_dump())

@app.get("/deals/", response_model=List[Deal], tags=["Deals"])
def get_deals(client_id: Optional[int] = None, query: Optional[str] = None, db: CRMDatabase = Depends(get_db)):
    return db.get_deals(client_id, query)

@app.get("/deals/{deal_id}", response_model=Deal, tags=["Deals"])
def get_deal(deal_id: int, db: CRMDatabase = Depends(get_db)):
    deal = db.get_deal(deal_id)
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")
    return deal

@app.put("/deals/{deal_id}", response_model=Deal, tags=["Deals"])
def update_deal(deal_id: int, deal: DealUpdate, db: CRMDatabase = Depends(get_db)):
    updated = db.update_deal(deal_id, deal.model_dump(exclude_unset=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Deal not found")
    return updated

@app.delete("/deals/{deal_id}", tags=["Deals"])
def delete_deal(deal_id: int, db: CRMDatabase = Depends(get_db)):
    success = db.delete_deal(deal_id)
    if not success:
        raise HTTPException(status_code=404, detail="Deal not found")
    return {"message": "Deal deleted successfully"}

# --- Tasks ---
@app.post("/tasks/", response_model=Task, tags=["Tasks"])
def create_task(task: TaskCreate, db: CRMDatabase = Depends(get_db)):
    return db.create_task(task.model_dump())

@app.get("/tasks/", response_model=List[Task], tags=["Tasks"])
def get_tasks(client_id: Optional[int] = None, deal_id: Optional[int] = None, db: CRMDatabase = Depends(get_db)):
    return db.get_tasks(client_id, deal_id)

@app.get("/tasks/{task_id}", response_model=Task, tags=["Tasks"])
def get_task(task_id: int, db: CRMDatabase = Depends(get_db)):
    task = db.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task

@app.put("/tasks/{task_id}", response_model=Task, tags=["Tasks"])
def update_task(task_id: int, task: TaskUpdate, db: CRMDatabase = Depends(get_db)):
    updated = db.update_task(task_id, task.model_dump(exclude_unset=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Task not found")
    return updated

@app.delete("/tasks/{task_id}", tags=["Tasks"])
def delete_task(task_id: int, db: CRMDatabase = Depends(get_db)):
    success = db.delete_task(task_id)
    if not success:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"message": "Task deleted successfully"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
