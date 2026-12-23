from datetime import datetime, timezone
from uuid import uuid4
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.permissions import get_current_user
from app.core.tenancy import get_active_organization_membership
from app.db.session import get_db
from app.storage import upload_file

router = APIRouter(prefix='/operations', tags=['Business operations'])
KINDS = {'media', 'tasks', 'finance', 'services'}

def access(db, user, org, kind=None):
    _, member = get_active_organization_membership(db, user.id, org)
    manager = member.member_type.strip().lower() in {'owner','administrator','admin'}
    if not manager and kind != 'tasks':
        raise HTTPException(403, 'Manager access required.')
    return manager

def check(kind):
    if kind not in KINDS: raise HTTPException(404, 'Unknown system.')

class Record(BaseModel):
    title: str = Field(min_length=1, max_length=180)
    description: str = Field(default='', max_length=10000)
    status: str = Field(default='draft', max_length=30)
    amount: str = Field(default='', max_length=32)
    currency: str = Field(default='KES', pattern=r'^[A-Z]{3}$')
    direction: Literal['income','expense'] = 'expense'
    assignee: int | None = None
    due_date: str = Field(default='', max_length=10)
    url: str = Field(default='', max_length=1000)

STATUSES = {'media': {'active','archived'}, 'tasks': {'todo','in_progress','done','cancelled'},
            'finance': {'draft','recorded','void'}, 'services': {'draft','active','inactive'}}

def validate(db, org, kind, p):
    if p.status not in STATUSES[kind] or not p.title.strip(): raise HTTPException(422, 'Invalid title or status.')
    if p.due_date:
        try: datetime.strptime(p.due_date, '%Y-%m-%d')
        except ValueError: raise HTTPException(422, 'Invalid date.')
    if kind in {'finance','services'}:
        from decimal import Decimal, InvalidOperation
        try:
            a=Decimal(p.amount)
            if not a.is_finite() or a < 0 or a > Decimal('999999999999') or a.as_tuple().exponent < -2: raise ValueError()
        except (InvalidOperation, ValueError): raise HTTPException(422, 'Enter a non-negative amount with at most two decimal places.')
    if p.assignee is not None:
        if kind != 'tasks': raise HTTPException(422, 'Assignee only applies to tasks.')
        from app.modules.organizations.models import OrganizationMembership
        from sqlalchemy import select
        if not db.scalar(select(OrganizationMembership.id).where(OrganizationMembership.organization_id==org, OrganizationMembership.user_id==p.assignee, OrganizationMembership.status=='active')):
            raise HTTPException(422, 'Assignee must be an active organization member.')

def row(db, org, kind, rid):
    r=db.execute(text('SELECT * FROM ops_records WHERE organization_id=:o AND kind=:k AND id=:i'), {'o':org,'k':kind,'i':rid}).mappings().first()
    if not r: raise HTTPException(404, 'Record not found.')
    return dict(r)

@router.get('/{org}/{kind}')
def listing(org:int, kind:str, db:Session=Depends(get_db), user=Depends(get_current_user)):
    check(kind); manager=access(db,user,org,kind)
    sql='SELECT * FROM ops_records WHERE organization_id=:o AND kind=:k'
    args={'o':org,'k':kind}
    if not manager: sql+=' AND assignee=:u'; args['u']=user.id
    return [dict(r) for r in db.execute(text(sql+' ORDER BY id DESC'),args).mappings()]

@router.post('/{org}/{kind}', status_code=201)
def create(org:int, kind:str, p:Record, db:Session=Depends(get_db), user=Depends(get_current_user)):
    check(kind)
    if not access(db,user,org,kind): raise HTTPException(403,'Manager access required.')
    validate(db,org,kind,p)
    import json
    data=p.model_dump(); now=datetime.now(timezone.utc).isoformat()
    result=db.execute(text('INSERT INTO ops_records (organization_id,kind,title,description,status,amount,currency,direction,assignee,due_date,url,updated_at,actor_id) VALUES (:o,:k,:title,:description,:status,:amount,:currency,:direction,:assignee,:due_date,:url,:now,:actor)'),dict(data,o=org,k=kind,now=now,actor=user.id))
    db.commit(); return {'id':result.lastrowid}

@router.put('/{org}/{kind}/{rid}')
def update(org:int,kind:str,rid:int,p:Record,db:Session=Depends(get_db),user=Depends(get_current_user)):
    check(kind); manager=access(db,user,org,kind); old=row(db,org,kind,rid)
    if not manager:
        if old['assignee'] != user.id: raise HTTPException(403,'Not your task.')
        for key,val in p.model_dump().items():
            if key != 'status' and val != old[key]: raise HTTPException(403,'Only task status can be changed.')
    validate(db,org,kind,p)
    db.execute(text('UPDATE ops_records SET title=:title,description=:description,status=:status,amount=:amount,currency=:currency,direction=:direction,assignee=:assignee,due_date=:due_date,url=:url,updated_at=:now,actor_id=:actor WHERE organization_id=:o AND kind=:k AND id=:i'),dict(p.model_dump(),o=org,k=kind,i=rid,now=datetime.now(timezone.utc).isoformat(),actor=user.id))
    db.commit(); return {'updated':True}

@router.post('/{org}/media/upload')
async def upload(org:int,request:Request,db:Session=Depends(get_db),user=Depends(get_current_user)):
    if not access(db,user,org,'media'): raise HTTPException(403,'Manager access required.')
    mime=request.headers.get('content-type','').split(';')[0].lower()
    ext={'image/jpeg':'.jpg','image/png':'.png','image/webp':'.webp'}.get(mime)
    if not ext: raise HTTPException(400,'Use JPG, PNG or WebP.')
    data=bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data)>10*1024*1024: raise HTTPException(413,'Maximum 10 MB.')
    b=bytes(data)
    valid=(mime=='image/jpeg' and b.startswith(b'\xff\xd8\xff')) or (mime=='image/png' and b.startswith(b'\x89PNG\r\n\x1a\n')) or (mime=='image/webp' and b[:4]==b'RIFF' and b[8:12]==b'WEBP')
    if not valid: raise HTTPException(400,'Invalid image signature.')
    try: result=upload_file(b,'image'+ext,mime)
    except RuntimeError: raise HTTPException(503,'Configure R2 storage before uploading.')
    return result

@router.get('/organizations')
def organizations(db:Session=Depends(get_db),user=Depends(get_current_user)):
    from app.modules.organizations.models import Organization, OrganizationMembership
    from sqlalchemy import select
    rows=db.execute(select(Organization,OrganizationMembership).join(OrganizationMembership,Organization.id==OrganizationMembership.organization_id).where(OrganizationMembership.user_id==user.id,OrganizationMembership.status=='active',Organization.status=='active')).all()
    return [{'id':o.id,'name':o.name,'manager':m.member_type.strip().lower() in {'owner','administrator','admin'}} for o,m in rows]
