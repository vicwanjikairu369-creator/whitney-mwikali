from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import Task, User
from ..schemas import TaskIn, TaskUpdate, TaskOut
from ..deps import get_current_user

router = APIRouter(prefix="/api/tasks", tags=["tasks"])

@router.get("", response_model=list[TaskOut])
def list_tasks(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.query(Task).filter(Task.owner_id == user.id)\
        .order_by(Task.done.asc(), Task.due.asc(), Task.id.desc()).all()

@router.post("", response_model=TaskOut)
def add_task(payload: TaskIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    t = Task(owner_id=user.id, text=payload.text, due=payload.due)
    db.add(t); db.commit(); db.refresh(t)
    return t

@router.patch("/{tid}", response_model=TaskOut)
def update_task(tid: int, payload: TaskUpdate, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    t = db.get(Task, tid)
    if not t or t.owner_id != user.id: raise HTTPException(404, "Not found")
    if payload.text is not None: t.text = payload.text
    if payload.due is not None: t.due = payload.due
    if payload.done is not None: t.done = payload.done
    if payload.notified is not None: t.notified = payload.notified
    db.commit(); db.refresh(t)
    return t

@router.delete("/{tid}")
def del_task(tid: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    t = db.get(Task, tid)
    if not t or t.owner_id != user.id: raise HTTPException(404, "Not found")
    db.delete(t); db.commit()
    return {"ok": True}