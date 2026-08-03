from pydantic import BaseModel, Field, EmailStr
from datetime import datetime, date
from typing import Optional, List
from app.models import AssetType, LiabilityType, GrowthType


# User/Auth Schemas
class UserBase(BaseModel):
    email: EmailStr
    username: str
    full_name: Optional[str] = None


class UserCreate(UserBase):
    password: str


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class User(UserBase):
    id: int
    is_active: bool
    created_at: datetime
    
    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str
    user: User


# Asset Schemas
class AssetBase(BaseModel):
    name: str
    asset_type: AssetType
    purchase_price: float
    purchase_date: datetime
    current_value: float
    address: Optional[str] = None
    zillow_zpid: Optional[str] = None
    vin: Optional[str] = None
    make: Optional[str] = None
    model: Optional[str] = None
    year: Optional[int] = None
    mileage: Optional[int] = None
    item_description: Optional[str] = None
    ebay_search_term: Optional[str] = None
    live_data_source: Optional[str] = None  # 'homeharvest', 'kbb', 'ebay', 'manual', 'none'
    auto_update_enabled: bool = False
    annual_depreciation_rate: float = 0.0


class AssetCreate(AssetBase):
    pass


class AssetUpdate(BaseModel):
    name: Optional[str] = None
    current_value: Optional[float] = None
    mileage: Optional[int] = None
    annual_depreciation_rate: Optional[float] = None
    live_data_source: Optional[str] = None
    auto_update_enabled: Optional[bool] = None


class Asset(AssetBase):
    id: int
    last_updated: datetime
    created_at: datetime
    updated_at: datetime
    live_data_source: Optional[str] = None
    auto_update_enabled: bool = False
    
    class Config:
        from_attributes = True


class AssetValueHistoryBase(BaseModel):
    value: float
    source: Optional[str] = None


class AssetValueHistory(AssetValueHistoryBase):
    id: int
    asset_id: int
    recorded_at: datetime
    
    class Config:
        from_attributes = True


# Liability Schemas
class LiabilityBase(BaseModel):
    name: str
    liability_type: LiabilityType
    principal_amount: Optional[float] = None  # Optional for credit cards
    current_balance: float
    interest_rate: float
    monthly_payment: Optional[float] = 0  # Optional for credit cards
    start_date: Optional[datetime] = None  # Optional for credit cards
    term_months: Optional[int] = None
    asset_id: Optional[int] = None
    next_payment_date: Optional[datetime] = None
    is_active: bool = True


class LiabilityCreate(LiabilityBase):
    pass


class LiabilityUpdate(BaseModel):
    name: Optional[str] = None
    current_balance: Optional[float] = None
    interest_rate: Optional[float] = None
    monthly_payment: Optional[float] = None
    next_payment_date: Optional[datetime] = None
    is_active: Optional[bool] = None
    asset_id: Optional[int] = None


class Liability(LiabilityBase):
    id: int
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class LiabilityPaymentHistoryBase(BaseModel):
    payment_amount: float
    principal_paid: float
    interest_paid: float


class LiabilityPaymentHistoryCreate(LiabilityPaymentHistoryBase):
    liability_id: int


class LiabilityPaymentHistory(LiabilityPaymentHistoryBase):
    id: int
    liability_id: int
    payment_date: datetime
    
    class Config:
        from_attributes = True


# Expense Schemas
class ExpenseBase(BaseModel):
    name: str
    category: Optional[str] = None
    amount: float
    frequency: str = "monthly"
    is_recurring: bool = True
    due_date: Optional[int] = None
    notes: Optional[str] = None
    is_active: bool = True


class ExpenseCreate(ExpenseBase):
    pass


class ExpenseUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    amount: Optional[float] = None
    frequency: Optional[str] = None
    is_recurring: Optional[bool] = None
    due_date: Optional[int] = None
    notes: Optional[str] = None
    is_active: Optional[bool] = None


class Expense(ExpenseBase):
    id: int
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


# Investment Schemas
class InvestmentBase(BaseModel):
    name: str
    investment_type: str
    ticker_symbol: Optional[str] = None
    quantity: float
    purchase_price: float
    purchase_date: datetime
    current_price: float
    current_value: float
    use_sp500_estimate: bool = False


class InvestmentCreate(InvestmentBase):
    pass


class InvestmentUpdate(BaseModel):
    name: Optional[str] = None
    quantity: Optional[float] = None
    current_price: Optional[float] = None
    current_value: Optional[float] = None


class Investment(InvestmentBase):
    id: int
    last_updated: datetime
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class InvestmentValueHistory(BaseModel):
    id: int
    investment_id: int
    price: float
    value: float
    recorded_at: datetime
    
    class Config:
        from_attributes = True


# Income Schemas
class IncomeBase(BaseModel):
    name: str
    amount: float
    frequency: str = "monthly"
    is_recurring: bool = True
    annual_raise_percentage: float = 3.0
    expected_end_date: Optional[date] = None
    growth_type: GrowthType = GrowthType.FIXED
    notes: Optional[str] = None
    is_active: bool = True


class IncomeCreate(IncomeBase):
    pass


class IncomeUpdate(BaseModel):
    name: Optional[str] = None
    amount: Optional[float] = None
    frequency: Optional[str] = None
    is_recurring: Optional[bool] = None
    annual_raise_percentage: Optional[float] = None
    expected_end_date: Optional[date] = None
    growth_type: Optional[GrowthType] = None
    notes: Optional[str] = None
    is_active: Optional[bool] = None


class Income(IncomeBase):
    id: int
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


# Bank Statement Schemas
class BankStatementBase(BaseModel):
    filename: str
    file_type: Optional[str] = None


class BankStatementCreate(BankStatementBase):
    pass


class BankStatement(BankStatementBase):
    id: int
    user_id: int
    upload_date: datetime
    status: str
    transaction_count: int
    created_at: datetime
    
    class Config:
        from_attributes = True


class TransactionBase(BaseModel):
    date: date
    description: str
    amount: float
    transaction_type: Optional[str] = None
    category: Optional[str] = None
    is_recurring: bool = False


class TransactionCreate(TransactionBase):
    statement_id: int


class TransactionUpdate(BaseModel):
    transaction_type: Optional[str] = None
    category: Optional[str] = None
    is_recurring: Optional[bool] = None


class Transaction(TransactionBase):
    id: int
    statement_id: int
    is_categorized: bool
    
    class Config:
        from_attributes = True


class CategorizeRequest(BaseModel):
    create_income_expenses: bool = False


class IncomeProjectionPoint(BaseModel):
    month: int
    date: date
    total_income: float
    income_sources: List[dict] = []


class PayoffScenario(BaseModel):
    debt_free_date: Optional[str] = None
    months_to_debt_free: Optional[int] = None
    total_interest_avalanche: float = 0.0
    total_interest_snowball: float = 0.0
    monthly_schedule: List[dict] = []
    debt_free_with_extra: Optional[dict] = None


# Dashboard/Summary Schemas
class NetWorthSummary(BaseModel):
    total_assets: float
    total_liabilities: float
    net_worth: float
    total_equity: float
    total_investments: float


class DebtSummary(BaseModel):
    liability_id: int
    name: str
    liability_type: LiabilityType
    current_balance: float
    interest_rate: float
    daily_interest: float
    monthly_payment: float
    months_to_payoff: Optional[float] = None
    total_interest_remaining: Optional[float] = None
    linked_asset_name: Optional[str] = None
    equity: Optional[float] = None


class CashFlowSummary(BaseModel):
    total_monthly_income: float
    total_monthly_expenses: float
    total_monthly_debt_payments: float
    monthly_cash_flow: float
    annual_cash_flow: float


class ValueChangeSummary(BaseModel):
    asset_id: int
    asset_name: str
    purchase_price: float
    current_value: float
    total_change: float  # Can be positive (appreciation) or negative (depreciation)
    change_percentage: float
    annual_change_amount: float
    daily_change: float


class DashboardSummary(BaseModel):
    net_worth: NetWorthSummary
    cash_flow: CashFlowSummary
    debts: List[DebtSummary]
    value_changes: List[ValueChangeSummary]
    debt_free_date: Optional[datetime] = None

