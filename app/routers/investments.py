from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from app import models, schemas
from app.database import get_db
from app.auth import get_current_user
from datetime import datetime

router = APIRouter(prefix="/investments", tags=["investments"])


@router.post("/", response_model=schemas.Investment)
def create_investment(
    investment: schemas.InvestmentCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Create a new investment"""
    db_investment = models.Investment(**investment.model_dump(), user_id=current_user.id)
    db.add(db_investment)
    db.commit()
    db.refresh(db_investment)
    
    # Create initial value history entry
    history = models.InvestmentValueHistory(
        investment_id=db_investment.id,
        price=db_investment.current_price,
        value=db_investment.current_value,
        recorded_at=datetime.utcnow()
    )
    db.add(history)
    db.commit()
    
    return db_investment


@router.get("/", response_model=List[schemas.Investment])
def list_investments(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """List all investments"""
    investments = db.query(models.Investment).filter(
        models.Investment.user_id == current_user.id
    ).offset(skip).limit(limit).all()
    return investments


@router.get("/{investment_id}", response_model=schemas.Investment)
def get_investment(
    investment_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Get a specific investment"""
    investment = db.query(models.Investment).filter(
        models.Investment.id == investment_id,
        models.Investment.user_id == current_user.id
    ).first()
    if not investment:
        raise HTTPException(status_code=404, detail="Investment not found")
    return investment


@router.put("/{investment_id}", response_model=schemas.Investment)
def update_investment(
    investment_id: int,
    investment_update: schemas.InvestmentUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Update an investment"""
    db_investment = db.query(models.Investment).filter(
        models.Investment.id == investment_id,
        models.Investment.user_id == current_user.id
    ).first()
    if not db_investment:
        raise HTTPException(status_code=404, detail="Investment not found")
    
    update_data = investment_update.model_dump(exclude_unset=True)
    
    # If price/value is being updated, record in history
    if "current_price" in update_data or "current_value" in update_data:
        price = update_data.get("current_price", db_investment.current_price)
        value = update_data.get("current_value", db_investment.current_value)
        
        history = models.InvestmentValueHistory(
            investment_id=db_investment.id,
            price=price,
            value=value,
            recorded_at=datetime.utcnow()
        )
        db.add(history)
    
    for key, value in update_data.items():
        setattr(db_investment, key, value)
    
    db.commit()
    db.refresh(db_investment)
    return db_investment


@router.delete("/{investment_id}")
def delete_investment(
    investment_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Delete an investment"""
    db_investment = db.query(models.Investment).filter(
        models.Investment.id == investment_id,
        models.Investment.user_id == current_user.id
    ).first()
    if not db_investment:
        raise HTTPException(status_code=404, detail="Investment not found")
    
    db.delete(db_investment)
    db.commit()
    return {"message": "Investment deleted successfully"}


@router.get("/{investment_id}/history", response_model=List[schemas.InvestmentValueHistory])
def get_investment_history(investment_id: int, limit: int = 100, db: Session = Depends(get_db)):
    """Get value history for an investment"""
    investment = db.query(models.Investment).filter(
        models.Investment.id == investment_id
    ).first()
    if not investment:
        raise HTTPException(status_code=404, detail="Investment not found")
    
    history = db.query(models.InvestmentValueHistory).filter(
        models.InvestmentValueHistory.investment_id == investment_id
    ).order_by(models.InvestmentValueHistory.recorded_at.desc()).limit(limit).all()
    
    return history


@router.post("/{investment_id}/refresh")
async def refresh_investment_value(investment_id: int, db: Session = Depends(get_db)):
    """Manually trigger value refresh from stock market"""
    from app.services.external_data import StockService
    
    investment = db.query(models.Investment).filter(
        models.Investment.id == investment_id
    ).first()
    if not investment:
        raise HTTPException(status_code=404, detail="Investment not found")
    
    try:
        if investment.ticker_symbol:
            stock_data = await StockService.get_stock_price(investment.ticker_symbol)
            
            if stock_data:
                new_price = stock_data['price']
                new_value = new_price * investment.quantity
                
                investment.current_price = new_price
                investment.current_value = new_value
                investment.last_updated = datetime.utcnow()
                
                history = models.InvestmentValueHistory(
                    investment_id=investment.id,
                    price=new_price,
                    value=new_value,
                    recorded_at=datetime.utcnow()
                )
                db.add(history)
                db.commit()
                db.refresh(investment)
                
                return {
                    "message": f"Investment updated to ${new_price:.2f}",
                    "investment": investment,
                    "change_percent": stock_data.get('change_percent', 0)
                }
        
        elif investment.use_sp500_estimate:
            sp500_return = await StockService.get_sp500_return()
            
            if sp500_return is not None:
                multiplier = 1 + (sp500_return / 100)
                new_value = investment.current_value * multiplier
                new_price = new_value / investment.quantity
                
                investment.current_price = new_price
                investment.current_value = new_value
                investment.last_updated = datetime.utcnow()
                
                history = models.InvestmentValueHistory(
                    investment_id=investment.id,
                    price=new_price,
                    value=new_value,
                    recorded_at=datetime.utcnow()
                )
                db.add(history)
                db.commit()
                db.refresh(investment)
                
                return {
                    "message": f"Investment updated with S&P 500 return: {sp500_return:.2f}%",
                    "investment": investment
                }
        
        raise HTTPException(status_code=400, detail="Could not fetch updated value")
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error refreshing investment: {str(e)}")

