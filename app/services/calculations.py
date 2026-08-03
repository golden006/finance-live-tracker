from sqlalchemy.orm import Session
from datetime import datetime, timedelta, date
from typing import List, Optional, Dict, Tuple
import logging
from app import models, schemas
import calendar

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

    @staticmethod
    def calculate_projected_income(db: Session, user_id: int, months: int = 60) -> List[Dict]:
        """
        Project monthly income for N months into the future, accounting for:
        - Annual raises (fixed, linear, compound growth)
        - Ending income sources (expected_end_date)
        - Different frequencies (weekly, bi-weekly, monthly, yearly)
        """
        incomes = db.query(models.Income).filter(
            models.Income.user_id == user_id,
            models.Income.is_active == True
        ).all()
        
        today = date.today()
        projections = []
        
        for month_idx in range(months):
            # Calculate the date for this projection point
            proj_year = today.year + (today.month - 1 + month_idx) // 12
            proj_month = (today.month - 1 + month_idx) % 12 + 1
            proj_date = date(proj_year, proj_month, 1)
            
            total_income = 0.0
            income_sources = []
            
            for inc in incomes:
                # Check if income has ended
                if inc.expected_end_date and proj_date > inc.expected_end_date:
                    continue
                
                # Calculate years elapsed since income start (use created_at as proxy)
                years_elapsed = month_idx / 12.0
                
                # Calculate base monthly amount
                base_monthly = 0.0
                if inc.frequency == "weekly":
                    base_monthly = inc.amount * 4.33
                elif inc.frequency == "bi-weekly":
                    base_monthly = inc.amount * 2.17
                elif inc.frequency == "monthly":
                    base_monthly = inc.amount
                elif inc.frequency == "yearly":
                    base_monthly = inc.amount / 12
                
                # Apply growth based on growth_type
                projected_amount = base_monthly
                if inc.growth_type == models.GrowthType.FIXED:
                    # No growth, stays the same
                    pass
                elif inc.growth_type == models.GrowthType.LINEAR:
                    # Linear growth: increase by raise% of original each year
                    annual_increase = base_monthly * (inc.annual_raise_percentage / 100)
                    projected_amount = base_monthly + (annual_increase * years_elapsed)
                elif inc.growth_type == models.GrowthType.COMPOUND:
                    # Compound growth: increase by raise% each year, compounding
                    yearly_factor = (1 + inc.annual_raise_percentage / 100) ** years_elapsed
                    projected_amount = base_monthly * yearly_factor
                
                total_income += projected_amount
                income_sources.append({
                    "name": inc.name,
                    "amount": round(projected_amount, 2),
                    "growth_type": inc.growth_type.value if inc.growth_type else "fixed"
                })
            
            projections.append({
                "month": month_idx + 1,
                "date": proj_date.isoformat(),
                "total_income": round(total_income, 2),
                "income_sources": income_sources
            })
        
        return projections

    @staticmethod
    def calculate_enhanced_debt_free_date(db: Session, user_id: int, extra_monthly: float = 0) -> Dict:
        """
        Enhanced debt-free date calculation using:
        - Current cash flow (income minus expenses)
        - Bank statement transaction data if available
        - Avalanche method with surplus allocation
        """
        # Get current cash flow
        cash_flow = CalculationService.calculate_cash_flow(db, user_id)
        surplus = cash_flow.monthly_cash_flow + extra_monthly
        
        # Get all active liabilities
        liabilities = db.query(models.Liability).filter(
            models.Liability.user_id == user_id,
            models.Liability.is_active == True
        ).all()
        
        if not liabilities:
            return {
                "debt_free_date": datetime.now().isoformat(),
                "months_to_debt_free": 0,
                "total_interest_paid": 0,
                "surplus_used": surplus
            }
        
        # Build debt list for avalanche
        debt_list = []
        for lib in liabilities:
            min_payment = lib.monthly_payment or 0
            if min_payment == 0:
                # Estimate minimum payment
                daily_rate = lib.interest_rate / 365 / 100
                temp_balance = lib.current_balance
                for _ in range(30):
                    temp_balance += temp_balance * daily_rate
                monthly_interest = temp_balance - lib.current_balance
                min_payment = max(monthly_interest + (lib.current_balance * 0.02), 25)
            
            debt_list.append({
                "id": lib.id,
                "name": lib.name,
                "balance": lib.current_balance,
                "rate": lib.interest_rate,
                "min_payment": min_payment,
                "type": lib.liability_type.value if lib.liability_type else "other"
            })
        
        # Sort by interest rate (highest first) - avalanche method
        debt_list.sort(key=lambda x: x["rate"], reverse=True)
        
        # Simulate month-by-month payoff
        months = 0
        total_interest_paid = 0.0
        max_months = 600
        schedule = []
        available_surplus = max(surplus, 0)
        
        while any(d["balance"] > 0.01 for d in debt_list) and months < max_months:
            months += 1
            month_info = {"month": months, "debts": [], "focus_debt": None}
            month_interest = 0.0
            
            # Accrue interest (30 days of daily compounding)
            for debt in debt_list:
                if debt["balance"] > 0.01:
                    daily_rate = debt["rate"] / 365 / 100
                    balance_before = debt["balance"]
                    for _ in range(30):
                        debt["balance"] += debt["balance"] * daily_rate
                    interest = debt["balance"] - balance_before
                    month_interest += interest
                    total_interest_paid += interest
            
            # Pay minimums on all debts
            for debt in debt_list:
                if debt["balance"] > 0.01:
                    payment = min(debt["min_payment"], debt["balance"])
                    debt["balance"] -= payment
            
            # Apply surplus to highest-interest debt
            remaining_surplus = available_surplus
            for debt in debt_list:
                if debt["balance"] > 0.01 and remaining_surplus > 0:
                    month_info["focus_debt"] = debt["name"]
                    extra = min(remaining_surplus, debt["balance"])
                    debt["balance"] -= extra
                    remaining_surplus -= extra
                    
                    # Cascade minimum payment when debt is paid off
                    if debt["balance"] <= 0.01:
                        available_surplus += debt["min_payment"]
                    break
            
            # Record snapshot every 3 months
            if months % 3 == 0 or months == 1 or all(d["balance"] <= 0.01 for d in debt_list):
                month_info["debts"] = [{"name": d["name"], "balance": round(max(0, d["balance"]), 2)} for d in debt_list]
                month_info["month_interest"] = round(month_interest, 2)
                schedule.append(month_info)
        
        debt_free_date = None
        if months < max_months:
            debt_free_date = (datetime.now() + timedelta(days=months * 30)).isoformat()
        
        return {
            "debt_free_date": debt_free_date,
            "months_to_debt_free": months if months < max_months else None,
            "total_interest_paid": round(total_interest_paid, 2),
            "surplus_used": round(surplus, 2),
            "schedule": schedule
        }

    @staticmethod
    def calculate_payoff_scenario(db: Session, user_id: int, extra_per_month: float = 0) -> Dict:
        """
        Complete payoff scenario with avalanche vs snowball comparison.
        """
        # Avalanche (highest interest first)
        avalanche_result = CalculationService.calculate_enhanced_debt_free_date(db, user_id, extra_per_month)
        
        # Snowball (lowest balance first)
        liabilities = db.query(models.Liability).filter(
            models.Liability.user_id == user_id,
            models.Liability.is_active == True
        ).all()
        
        cash_flow = CalculationService.calculate_cash_flow(db, user_id)
        surplus = cash_flow.monthly_cash_flow + extra_per_month
        
        # Build debt list sorted by balance (lowest first) for snowball
        debt_list_snowball = []
        for lib in liabilities:
            min_payment = lib.monthly_payment or 0
            if min_payment == 0:
                daily_rate = lib.interest_rate / 365 / 100
                temp_balance = lib.current_balance
                for _ in range(30):
                    temp_balance += temp_balance * daily_rate
                monthly_interest = temp_balance - lib.current_balance
                min_payment = max(monthly_interest + (lib.current_balance * 0.02), 25)
            
            debt_list_snowball.append({
                "id": lib.id,
                "name": lib.name,
                "balance": lib.current_balance,
                "rate": lib.interest_rate,
                "min_payment": min_payment
            })
        debt_list_snowball.sort(key=lambda x: x["balance"])  # Lowest balance first
        
        # Simulate snowball
        months = 0
        total_interest_snowball = 0.0
        max_months = 600
        available_surplus = max(surplus, 0)
        
        while any(d["balance"] > 0.01 for d in debt_list_snowball) and months < max_months:
            months += 1
            for debt in debt_list_snowball:
                if debt["balance"] > 0.01:
                    daily_rate = debt["rate"] / 365 / 100
                    balance_before = debt["balance"]
                    for _ in range(30):
                        debt["balance"] += debt["balance"] * daily_rate
                    total_interest_snowball += debt["balance"] - balance_before
            
            for debt in debt_list_snowball:
                if debt["balance"] > 0.01:
                    payment = min(debt["min_payment"], debt["balance"])
                    debt["balance"] -= payment
            
            remaining_surplus = available_surplus
            for debt in debt_list_snowball:
                if debt["balance"] > 0.01 and remaining_surplus > 0:
                    extra = min(remaining_surplus, debt["balance"])
                    debt["balance"] -= extra
                    remaining_surplus -= extra
                    if debt["balance"] <= 0.01:
                        available_surplus += debt["min_payment"]
                    break
        
        # Calculate with additional $X extra
        extra_scenario = None
        if extra_per_month == 0:
            extra_scenario = CalculationService.calculate_enhanced_debt_free_date(db, user_id, 500)
        
        return {
            "debt_free_date": avalanche_result.get("debt_free_date"),
            "months_to_debt_free": avalanche_result.get("months_to_debt_free"),
            "total_interest_avalanche": avalanche_result.get("total_interest_paid", 0),
            "total_interest_snowball": round(total_interest_snowball, 2),
            "monthly_schedule": avalanche_result.get("schedule", []),
            "surplus_used": avalanche_result.get("surplus_used", 0),
            "debt_free_with_extra": {
                "debt_free_date": extra_scenario.get("debt_free_date") if extra_scenario else None,
                "months_to_debt_free": extra_scenario.get("months_to_debt_free") if extra_scenario else None,
                "extra_amount": 500,
                "total_interest": extra_scenario.get("total_interest_paid", 0) if extra_scenario else 0
            } if extra_scenario else None
        }

