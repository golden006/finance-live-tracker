from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from app import models, schemas
from app.database import get_db
from app.auth import get_current_user

router = APIRouter(prefix="/liabilities", tags=["liabilities"])


@router.post("/", response_model=schemas.Liability)
def create_liability(
    liability: schemas.LiabilityCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Create a new liability/debt"""
    liability_data = liability.model_dump()
    liability_data["user_id"] = current_user.id
    db_liability = models.Liability(**liability_data)
    db.add(db_liability)
    db.commit()
    db.refresh(db_liability)
    return db_liability


@router.get("/", response_model=List[schemas.Liability])
def list_liabilities(
    skip: int = 0,
    limit: int = 100,
    active_only: bool = True,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """List all liabilities"""
    query = db.query(models.Liability).filter(models.Liability.user_id == current_user.id)
    if active_only:
        query = query.filter(models.Liability.is_active == True)
    
    liabilities = query.offset(skip).limit(limit).all()
    return liabilities


@router.get("/{liability_id}", response_model=schemas.Liability)
def get_liability(
    liability_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Get a specific liability"""
    liability = db.query(models.Liability).filter(
        models.Liability.id == liability_id,
        models.Liability.user_id == current_user.id
    ).first()
    if not liability:
        raise HTTPException(status_code=404, detail="Liability not found")
    return liability


@router.put("/{liability_id}", response_model=schemas.Liability)
def update_liability(
    liability_id: int,
    liability_update: schemas.LiabilityUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Update a liability"""
    db_liability = db.query(models.Liability).filter(
        models.Liability.id == liability_id,
        models.Liability.user_id == current_user.id
    ).first()
    if not db_liability:
        raise HTTPException(status_code=404, detail="Liability not found")
    
    update_data = liability_update.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_liability, key, value)
    
    db.commit()
    db.refresh(db_liability)
    return db_liability


@router.delete("/{liability_id}")
def delete_liability(
    liability_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Delete a liability"""
    db_liability = db.query(models.Liability).filter(
        models.Liability.id == liability_id,
        models.Liability.user_id == current_user.id
    ).first()
    if not db_liability:
        raise HTTPException(status_code=404, detail="Liability not found")
    
    db.delete(db_liability)
    db.commit()
    return {"message": "Liability deleted successfully"}


@router.post("/{liability_id}/payments", response_model=schemas.LiabilityPaymentHistory)
def record_payment(
    liability_id: int,
    payment: schemas.LiabilityPaymentHistoryBase,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Record a payment on a liability"""
    liability = db.query(models.Liability).filter(
        models.Liability.id == liability_id,
        models.Liability.user_id == current_user.id
    ).first()
    if not liability:
        raise HTTPException(status_code=404, detail="Liability not found")
    
    # Update current balance
    liability.current_balance -= payment.principal_paid
    
    # Record payment history
    payment_record = models.LiabilityPaymentHistory(
        liability_id=liability_id,
        **payment.model_dump()
    )
    db.add(payment_record)
    db.commit()
    db.refresh(payment_record)
    
    return payment_record


@router.get("/{liability_id}/payments", response_model=List[schemas.LiabilityPaymentHistory])
def get_payment_history(
    liability_id: int,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Get payment history for a liability"""
    liability = db.query(models.Liability).filter(
        models.Liability.id == liability_id,
        models.Liability.user_id == current_user.id
    ).first()
    if not liability:
        raise HTTPException(status_code=404, detail="Liability not found")
    
    payments = db.query(models.LiabilityPaymentHistory).filter(
        models.LiabilityPaymentHistory.liability_id == liability_id
    ).order_by(models.LiabilityPaymentHistory.payment_date.desc()).limit(limit).all()
    
    return payments

