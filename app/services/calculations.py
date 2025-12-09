from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Tuple
import logging
from app import models, schemas

logger = logging.getLogger(__name__)


class CalculationService:
    """Service for financial calculations"""
    
    @staticmethod
    def calculate_net_worth(db: Session, user_id: int) -> schemas.NetWorthSummary:
        """Calculate total net worth"""
        # Sum all assets
        assets = db.query(models.Asset).filter(models.Asset.user_id == user_id).all()
        total_assets = sum(asset.current_value for asset in assets)
        
        # Sum all liabilities
        liabilities = db.query(models.Liability).filter(
            models.Liability.user_id == user_id,
            models.Liability.is_active == True
        ).all()
        total_liabilities = sum(liability.current_balance for liability in liabilities)
        
        # Sum all investments
        investments = db.query(models.Investment).filter(models.Investment.user_id == user_id).all()
        total_investments = sum(inv.current_value for inv in investments)
        
        # Calculate equity (assets - linked liabilities)
        total_equity = 0.0
        for asset in assets:
            asset_value = asset.current_value
            linked_debt = sum(
                liability.current_balance 
                for liability in asset.liabilities 
                if liability.is_active
            )
            total_equity += (asset_value - linked_debt)
        
        net_worth = total_assets + total_investments - total_liabilities
        
        return schemas.NetWorthSummary(
            total_assets=total_assets,
            total_liabilities=total_liabilities,
            net_worth=net_worth,
            total_equity=total_equity,
            total_investments=total_investments
        )
    
    @staticmethod
    def calculate_daily_interest(
        balance: float,
        annual_rate: float
    ) -> float:
        """Calculate daily interest on a loan"""
        daily_rate = annual_rate / 365 / 100
        return balance * daily_rate
    
    @staticmethod
    def calculate_debt_summary(db: Session, user_id: int) -> List[schemas.DebtSummary]:
        """Calculate detailed debt information including daily interest"""
        liabilities = db.query(models.Liability).filter(
            models.Liability.user_id == user_id,
            models.Liability.is_active == True
        ).all()
        
        debt_summaries = []
        
        for liability in liabilities:
            daily_interest = CalculationService.calculate_daily_interest(
                liability.current_balance,
                liability.interest_rate
            )
            
            # Calculate months to payoff
            months_to_payoff = None
            total_interest_remaining = None
            
            if liability.monthly_payment > 0:
                months_to_payoff, total_interest = CalculationService.calculate_payoff_time(
                    liability.current_balance,
                    liability.interest_rate,
                    liability.monthly_payment
                )
                total_interest_remaining = total_interest
            
            # Get linked asset info
            linked_asset_name = None
            equity = None
            if liability.asset_id:
                asset = db.query(models.Asset).filter(
                    models.Asset.id == liability.asset_id
                ).first()
                if asset:
                    linked_asset_name = asset.name
                    equity = asset.current_value - liability.current_balance
            
            debt_summaries.append(schemas.DebtSummary(
                liability_id=liability.id,
                name=liability.name,
                liability_type=liability.liability_type,
                current_balance=liability.current_balance,
                interest_rate=liability.interest_rate,
                daily_interest=daily_interest,
                monthly_payment=liability.monthly_payment,
                months_to_payoff=months_to_payoff,
                total_interest_remaining=total_interest_remaining,
                linked_asset_name=linked_asset_name,
                equity=equity
            ))
        
        # Sort by interest rate (highest first) for prioritization
        debt_summaries.sort(key=lambda x: x.interest_rate, reverse=True)
        
        return debt_summaries
    
    @staticmethod
    def calculate_payoff_time(
        balance: float,
        annual_rate: float,
        monthly_payment: float
    ) -> Tuple[Optional[float], Optional[float]]:
        """
        Calculate months to pay off a loan with DAILY compounding interest
        Uses simulation method for accuracy with daily compounding
        Returns (months, total_interest)
        """
        if monthly_payment <= 0:
            return None, None
        
        if annual_rate == 0:
            # No interest case
            months = balance / monthly_payment
            return months, 0.0
        
        # Daily interest rate
        daily_rate = annual_rate / 365 / 100
        
        # Check if payment covers monthly interest accumulation
        # Approximate monthly interest with daily compounding: (1 + daily_rate)^30 - 1
        monthly_interest_factor = (1 + daily_rate) ** 30 - 1
        monthly_interest = balance * monthly_interest_factor
        
        if monthly_payment <= monthly_interest:
            return None, None  # Will never pay off
        
        # Simulate the loan payoff with daily compounding
        current_balance = balance
        total_interest_paid = 0
        months = 0
        max_months = 600  # Safety limit (50 years)
        
        while current_balance > 0.01 and months < max_months:
            # Accumulate interest for 30 days (approximate month)
            for day in range(30):
                daily_interest = current_balance * daily_rate
                current_balance += daily_interest
                total_interest_paid += daily_interest
            
            # Make monthly payment
            payment = min(monthly_payment, current_balance)
            current_balance -= payment
            months += 1
        
        if months >= max_months:
            return None, None
        
        return float(months), total_interest_paid
    
    @staticmethod
    def calculate_debt_free_date(db: Session, user_id: int) -> Optional[datetime]:
        """Calculate when all debts will be paid off"""
        debt_summaries = CalculationService.calculate_debt_summary(db, user_id)
        
        if not debt_summaries:
            return datetime.now()
        
        # Find the longest payoff time
        max_months = 0
        for debt in debt_summaries:
            if debt.months_to_payoff:
                max_months = max(max_months, debt.months_to_payoff)
        
        if max_months == 0:
            return None
        
        debt_free_date = datetime.now() + timedelta(days=max_months * 30)
        return debt_free_date
    
    @staticmethod
    def calculate_cash_flow(db: Session, user_id: int) -> schemas.CashFlowSummary:
        """Calculate monthly cash flow"""
        # Sum all active income
        incomes = db.query(models.Income).filter(
            models.Income.user_id == user_id,
            models.Income.is_active == True
        ).all()
        
        total_monthly_income = 0.0
        for income in incomes:
            if income.frequency == "weekly":
                total_monthly_income += income.amount * 4.33
            elif income.frequency == "bi-weekly":
                total_monthly_income += income.amount * 2.17
            elif income.frequency == "monthly":
                total_monthly_income += income.amount
            elif income.frequency == "yearly":
                total_monthly_income += income.amount / 12
        
        # Sum all active expenses
        expenses = db.query(models.Expense).filter(
            models.Expense.user_id == user_id,
            models.Expense.is_active == True
        ).all()
        
        total_monthly_expenses = 0.0
        for expense in expenses:
            if expense.frequency == "daily":
                total_monthly_expenses += expense.amount * 30
            elif expense.frequency == "weekly":
                total_monthly_expenses += expense.amount * 4.33
            elif expense.frequency == "monthly":
                total_monthly_expenses += expense.amount
            elif expense.frequency == "yearly":
                total_monthly_expenses += expense.amount / 12
        
        # Sum all debt payments
        liabilities = db.query(models.Liability).filter(
            models.Liability.user_id == user_id,
            models.Liability.is_active == True
        ).all()
        total_monthly_debt_payments = sum(l.monthly_payment for l in liabilities if l.monthly_payment)
        
        monthly_cash_flow = total_monthly_income - total_monthly_expenses - total_monthly_debt_payments
        annual_cash_flow = monthly_cash_flow * 12
        
        return schemas.CashFlowSummary(
            total_monthly_income=total_monthly_income,
            total_monthly_expenses=total_monthly_expenses,
            total_monthly_debt_payments=total_monthly_debt_payments,
            monthly_cash_flow=monthly_cash_flow,
            annual_cash_flow=annual_cash_flow
        )
    
    @staticmethod
    def calculate_value_changes(db: Session, user_id: int) -> List[schemas.ValueChangeSummary]:
        """Calculate value changes (appreciation and depreciation) for all assets"""
        assets = db.query(models.Asset).filter(models.Asset.user_id == user_id).all()
        value_change_summaries = []
        
        for asset in assets:
            # Calculate total change (positive = appreciation, negative = depreciation)
            total_change = asset.current_value - asset.purchase_price
            
            # Calculate change percentage
            if asset.purchase_price > 0:
                change_percentage = (total_change / asset.purchase_price) * 100
            else:
                change_percentage = 0
            
            # Calculate annual change amount
            days_owned = (datetime.now() - asset.purchase_date).days
            if days_owned > 0:
                years_owned = days_owned / 365.25
                annual_change_amount = total_change / max(years_owned, 1)
            else:
                annual_change_amount = 0
            
            # Calculate daily change
            daily_change = annual_change_amount / 365
            
            value_change_summaries.append(schemas.ValueChangeSummary(
                asset_id=asset.id,
                asset_name=asset.name,
                purchase_price=asset.purchase_price,
                current_value=asset.current_value,
                total_change=total_change,
                change_percentage=change_percentage,
                annual_change_amount=annual_change_amount,
                daily_change=daily_change
            ))
        
        return value_change_summaries
    
    @staticmethod
    def calculate_dashboard_summary(db: Session, user_id: int) -> schemas.DashboardSummary:
        """Calculate complete dashboard summary"""
        net_worth = CalculationService.calculate_net_worth(db, user_id)
        cash_flow = CalculationService.calculate_cash_flow(db, user_id)
        debts = CalculationService.calculate_debt_summary(db, user_id)
        value_changes = CalculationService.calculate_value_changes(db, user_id)
        debt_free_date = CalculationService.calculate_debt_free_date(db, user_id)
        
        return schemas.DashboardSummary(
            net_worth=net_worth,
            cash_flow=cash_flow,
            debts=debts,
            value_changes=value_changes,
            debt_free_date=debt_free_date
        )
    
    @staticmethod
    def prioritize_debts(debts: List[schemas.DebtSummary]) -> List[Dict]:
        """
        Prioritize debts using avalanche method (highest interest first)
        Returns list with recommended payment strategy
        """
        prioritized = []
        
        for idx, debt in enumerate(debts, 1):
            priority_score = debt.interest_rate * debt.current_balance
            
            recommendation = "Pay minimum"
            if idx == 1:
                recommendation = "Focus extra payments here (highest interest)"
            
            prioritized.append({
                "priority": idx,
                "debt": debt,
                "priority_score": priority_score,
                "recommendation": recommendation,
                "annual_interest_cost": debt.daily_interest * 365
            })
        
        return prioritized

