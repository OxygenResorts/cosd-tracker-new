
import os
from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr
from typing import Optional, List, Dict
from datetime import date, datetime
import sqlalchemy as sa
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.exc import IntegrityError
import io, csv, secrets

# Database: use DATABASE_URL for Postgres; fallback to local SQLite (only for local testing)
DATABASE_URL = os.getenv('DATABASE_URL') or f"sqlite:///./cosd.db"

engine = sa.create_engine(DATABASE_URL, connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {})
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

# Simple in-memory token store (demo). Production: use JWT or sessions.
TOKENS: Dict[str, str] = {}
ADMIN_USER = os.getenv('ADMIN_USER', 'admin')
ADMIN_PASS = os.getenv('ADMIN_PASS', 'oxygen@123')

class Coupon(Base):
    __tablename__ = 'coupons'
    id = sa.Column(sa.Integer, primary_key=True, index=True)
    serial_number = sa.Column(sa.String, index=True)
    guest_name = sa.Column(sa.String, nullable=False)
    coupon_number = sa.Column(sa.String, unique=True, nullable=False, index=True)
    email = sa.Column(sa.String, nullable=True)
    contact_number = sa.Column(sa.String, nullable=True)
    date_purchase = sa.Column(sa.Date, nullable=True)
    date_payment_received = sa.Column(sa.Date, nullable=True)
    payment_mode = sa.Column(sa.String, nullable=True)
    amount_received = sa.Column(sa.Numeric(10,2), nullable=True)
    commission_amount = sa.Column(sa.Numeric(10,2), nullable=True)
    amount_deposited_bank = sa.Column(sa.Numeric(10,2), default=0)
    booking_received = sa.Column(sa.Boolean, default=False)
    resort_name = sa.Column(sa.String, nullable=True)
    checkin_date = sa.Column(sa.Date, nullable=True)
    checkout_date = sa.Column(sa.Date, nullable=True)
    booking_status = sa.Column(sa.String, default='Pending')
    confirmation_sent = sa.Column(sa.Boolean, default=False)
    created_at = sa.Column(sa.DateTime, default=datetime.utcnow)

Base.metadata.create_all(bind=engine)

app = FastAPI(title='COSD Coupon Tracker - Ready (Postgres-ready)')
app.add_middleware(CORSMiddleware, allow_origins=['*'], allow_credentials=True, allow_methods=['*'], allow_headers=['*'])

app.mount('/static', StaticFiles(directory=os.path.join(os.path.dirname(__file__), 'static')), name='static')

class LoginIn(BaseModel):
    username: str
    password: str

class CouponIn(BaseModel):
    serial_number: Optional[str] = None
    guest_name: str
    coupon_number: str
    email: Optional[EmailStr] = None
    contact_number: Optional[str] = None
    date_purchase: Optional[date] = None
    date_payment_received: Optional[date] = None
    payment_mode: Optional[str] = None
    amount_received: Optional[float] = None
    commission_amount: Optional[float] = None
    amount_deposited_bank: Optional[float] = 0.0
    booking_received: Optional[bool] = False
    resort_name: Optional[str] = None
    checkin_date: Optional[date] = None
    checkout_date: Optional[date] = None
    booking_status: Optional[str] = 'Pending'
    confirmation_sent: Optional[bool] = False

class CouponOut(CouponIn):
    id: int
    created_at: Optional[datetime]
    class Config:
        orm_mode = True

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def require_token(request: Request):
    auth = request.headers.get('authorization') or ''
    if not auth.startswith('Bearer '):
        raise HTTPException(status_code=401, detail='missing token')
    token = auth.split(' ',1)[1]
    if token not in TOKENS:
        raise HTTPException(status_code=401, detail='invalid token')
    return TOKENS[token]

@app.post('/api/login')
def login(payload: LoginIn):
    if payload.username == ADMIN_USER and payload.password == ADMIN_PASS:
        token = secrets.token_urlsafe(32)
        TOKENS[token] = payload.username
        return {'token': token, 'username': payload.username}
    raise HTTPException(status_code=401, detail='invalid credentials')

@app.get('/', response_class=HTMLResponse)
def index():
    return FileResponse(os.path.join(os.path.dirname(__file__), 'static', 'index.html'))

@app.post('/api/coupons', response_model=CouponOut)
def create_coupon(payload: CouponIn, db=Depends(get_db), user=Depends(require_token)):
    obj = Coupon(**payload.dict())
    if not obj.serial_number:
        today = datetime.utcnow().strftime('%Y%m%d')
        obj.serial_number = f'SN{today}{(obj.coupon_number[-4:] if obj.coupon_number else "0000")}'
    db.add(obj)
    try:
        db.commit()
    except IntegrityError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail='coupon_number already exists')
    db.refresh(obj)
    return obj

@app.get('/api/coupons', response_model=List[CouponOut])
def list_coupons(skip: int = 0, limit: int = 500, db=Depends(get_db), user=Depends(require_token)):
    rows = db.query(Coupon).order_by(Coupon.created_at.desc()).offset(skip).limit(limit).all()
    return rows

@app.get('/api/coupons/{coupon_id}', response_model=CouponOut)
def get_coupon(coupon_id: int, db=Depends(get_db), user=Depends(require_token)):
    row = db.query(Coupon).filter(Coupon.id == coupon_id).first()
    if not row:
        raise HTTPException(status_code=404, detail='not found')
    return row

@app.put('/api/coupons/{coupon_id}', response_model=CouponOut)
def update_coupon(coupon_id: int, payload: CouponIn, db=Depends(get_db), user=Depends(require_token)):
    row = db.query(Coupon).filter(Coupon.id == coupon_id).first()
    if not row:
        raise HTTPException(status_code=404, detail='not found')
    for k, v in payload.dict(exclude_unset=True).items():
        setattr(row, k, v)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row

@app.delete('/api/coupons/{coupon_id}')
def delete_coupon(coupon_id: int, db=Depends(get_db), user=Depends(require_token)):
    row = db.query(Coupon).filter(Coupon.id == coupon_id).first()
    if not row:
        raise HTTPException(status_code=404, detail='not found')
    db.delete(row)
    db.commit()
    return {'ok': True}

# Reports
@app.get('/api/reports/sales-summary')
def sales_summary(start_date: Optional[str] = None, end_date: Optional[str] = None, db=Depends(get_db), user=Depends(require_token)):
    q = db.query(Coupon.date_purchase,
                 sa.func.count(Coupon.id).label('coupons_sold'),
                 sa.func.sum(Coupon.amount_received).label('total_received'),
                 sa.func.sum(Coupon.commission_amount).label('total_commission'))
    if start_date:
        q = q.filter(Coupon.date_purchase >= start_date)
    if end_date:
        q = q.filter(Coupon.date_purchase <= end_date)
    q = q.group_by(Coupon.date_purchase).order_by(Coupon.date_purchase)
    res = []
    for r in q.all():
        res.append({
            'date_purchase': r[0].isoformat() if r[0] else None,
            'coupons_sold': int(r[1] or 0),
            'total_received': float(r[2] or 0),
            'total_commission': float(r[3] or 0)
        })
    return JSONResponse(res)

@app.get('/api/reports/undeposited')
def undeposited(db=Depends(get_db), user=Depends(require_token)):
    q = db.query(Coupon).filter(Coupon.amount_received > sa.func.coalesce(Coupon.amount_deposited_bank, 0))
    out = []
    for c in q.all():
        out.append({
            'coupon_number': c.coupon_number,
            'guest_name': c.guest_name,
            'amount_received': float(c.amount_received or 0),
            'amount_deposited_bank': float(c.amount_deposited_bank or 0),
            'due_to_deposit': float((c.amount_received or 0) - (c.amount_deposited_bank or 0))
        })
    return JSONResponse(out)

@app.get('/api/export/coupons.csv')
def export_csv(db=Depends(get_db), user=Depends(require_token)):
    q = db.query(Coupon).order_by(Coupon.created_at.desc()).all()
    output = io.StringIO()
    writer = csv.writer(output)
    header = ['id','serial_number','guest_name','coupon_number','email','contact_number','date_purchase','date_payment_received','payment_mode','amount_received','commission_amount','amount_deposited_bank','booking_received','resort_name','checkin_date','checkout_date','booking_status','confirmation_sent','created_at']
    writer.writerow(header)
    for c in q:
        writer.writerow([
            c.id, c.serial_number, c.guest_name, c.coupon_number, c.email, c.contact_number,
            c.date_purchase.isoformat() if c.date_purchase else '',
            c.date_payment_received.isoformat() if c.date_payment_received else '',
            c.payment_mode or '', float(c.amount_received or 0), float(c.commission_amount or 0), float(c.amount_deposited_bank or 0),
            'Y' if c.booking_received else 'N', c.resort_name or '', c.checkin_date.isoformat() if c.checkin_date else '', c.checkout_date.isoformat() if c.checkout_date else '',
            c.booking_status or '', 'Y' if c.confirmation_sent else 'N', c.created_at.isoformat() if c.created_at else ''
        ])
    output.seek(0)
    return StreamingResponse(io.BytesIO(output.getvalue().encode('utf-8')), media_type='text/csv', headers={'Content-Disposition':'attachment; filename="coupons_export.csv"'})

