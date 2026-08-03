from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app import schemas, models
from app.database import get_db
from app.services.calculations import CalculationService
from app.auth import get_current_user
from typing import List, Dict

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=schemas.DashboardSummary)
def get_dashboard_summary(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Get complete dashboard summary with all calculations"""
    return CalculationService.calculate_dashboard_summary(db, current_user.id)


@router.get("/net-worth", response_model=schemas.NetWorthSummary)
def get_net_worth(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Get net worth summary"""
    return CalculationService.calculate_net_worth(db, current_user.id)


@router.get("/cash-flow", response_model=schemas.CashFlowSummary)
def get_cash_flow(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Get cash flow analysis"""
    return CalculationService.calculate_cash_flow(db, current_user.id)


@router.get("/debts", response_model=List[schemas.DebtSummary])
def get_debt_summary(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Get detailed debt analysis with interest calculations"""
    return CalculationService.calculate_debt_summary(db, current_user.id)


@router.get("/debts/prioritized")
def get_prioritized_debts(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
) -> List[Dict]:
    """Get debts prioritized by interest rate (avalanche method)"""
    debts = CalculationService.calculate_debt_summary(db, current_user.id)
    return CalculationService.prioritize_debts(debts)


@router.get("/value-changes", response_model=List[schemas.ValueChangeSummary])
def get_value_changes_summary(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Get value change analysis for all assets (appreciation and depreciation)"""
    return CalculationService.calculate_value_changes(db, current_user.id)


@router.get("/debt-free-date")
def get_debt_free_date(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Calculate projected debt-free date"""
    debt_free_date = CalculationService.calculate_debt_free_date(db, current_user.id)
    
    if debt_free_date:
        from datetime import datetime
        return {
            "debt_free_date": debt_free_date,
            "days_until_debt_free": (debt_free_date - datetime.utcnow()).days
        }
    else:
        return {
            "debt_free_date": None,
            "message": "Unable to calculate debt-free date. Check payment amounts."
        }


@router.post("/calculate-payoff")
def calculate_custom_payoff(
    balance: float,
    annual_rate: float,
    monthly_payment: float
):
    """Calculate payoff time for custom loan parameters"""
    months, total_interest = CalculationService.calculate_payoff_time(
        balance, annual_rate, monthly_payment
    )
    
    if months is None:
        return {
            "error": "Payment does not cover interest or invalid parameters",
            "monthly_interest": balance * (annual_rate / 12 / 100)
        }
    
    return {
        "months_to_payoff": months,
        "years_to_payoff": months / 12,
        "total_interest": total_interest,
        "total_paid": balance + total_interest,
        "daily_interest": CalculationService.calculate_daily_interest(balance, annual_rate)
    }


@router.get("/income-projection")
def get_income_projection(
    months: int = 60,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Get projected monthly income for N months into the future"""
    projection = CalculationService.calculate_projected_income(db, current_user.id, months)
    return {"projection": projection, "months": months}


@router.get("/payoff-scenario")
def get_payoff_scenario(
    extra_per_month: float = 0,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Get detailed payoff scenario with avalanche vs snowball comparison"""
    scenario = CalculationService.calculate_payoff_scenario(db, current_user.id, extra_per_month)
    return scenario

