from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Enum, Boolean, Text, Date
from sqlalchemy.orm import relationship
from datetime import datetime, date
import enum
from app.database import Base


class AssetType(str, enum.Enum):
    HOUSE = "house"
    CAR = "car"
    OTHER = "other"


class LiabilityType(str, enum.Enum):
    MORTGAGE = "mortgage"
    AUTO_LOAN = "auto_loan"
    PERSONAL_LOAN = "personal_loan"
    CREDIT_CARD = "credit_card"
    OTHER = "other"


class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    username = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    full_name = Column(String, nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    assets = relationship("Asset", back_populates="user", cascade="all, delete-orphan")
    liabilities = relationship("Liability", back_populates="user", cascade="all, delete-orphan")
    expenses = relationship("Expense", back_populates="user", cascade="all, delete-orphan")
    investments = relationship("Investment", back_populates="user", cascade="all, delete-orphan")
    income = relationship("Income", back_populates="user", cascade="all, delete-orphan")
    bank_statements = relationship("BankStatement", back_populates="user", cascade="all, delete-orphan")


class Asset(Base):
    __tablename__ = "assets"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String, nullable=False)
    asset_type = Column(Enum(AssetType), nullable=False)
    purchase_price = Column(Float, nullable=False)
    purchase_date = Column(DateTime, nullable=False)
    current_value = Column(Float, nullable=False)
    last_updated = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Asset-specific fields
    address = Column(String, nullable=True)  # For houses
    zillow_zpid = Column(String, nullable=True)  # Zillow Property ID
    vin = Column(String, nullable=True)  # For cars
    make = Column(String, nullable=True)  # For cars
    model = Column(String, nullable=True)  # For cars
    year = Column(Integer, nullable=True)  # For cars
    mileage = Column(Integer, nullable=True)  # For cars
    
    # For other items (eBay tracking)
    item_description = Column(Text, nullable=True)
    ebay_search_term = Column(String, nullable=True)
    
    # Live data tracking
    live_data_source = Column(String, nullable=True)  # 'homeharvest', 'kbb', 'ebay', 'manual', 'none'
    auto_update_enabled = Column(Boolean, default=False)  # Enable automatic value updates
    
    # Depreciation tracking
    annual_depreciation_rate = Column(Float, default=0.0)  # Percentage
    
    # Relationships
    user = relationship("User", back_populates="assets")
    liabilities = relationship("Liability", back_populates="asset")
    value_history = relationship("AssetValueHistory", back_populates="asset", cascade="all, delete-orphan")
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class AssetValueHistory(Base):
    __tablename__ = "asset_value_history"
    
    id = Column(Integer, primary_key=True, index=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=False)
    value = Column(Float, nullable=False)
    source = Column(String, nullable=True)  # zillow, kbb, ebay, manual
    recorded_at = Column(DateTime, default=datetime.utcnow)
    
    asset = relationship("Asset", back_populates="value_history")


class Liability(Base):
    __tablename__ = "liabilities"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String, nullable=False)
    liability_type = Column(Enum(LiabilityType), nullable=False)
    
    # Loan details
    principal_amount = Column(Float, nullable=True)  # Optional for credit cards
    current_balance = Column(Float, nullable=False)
    interest_rate = Column(Float, nullable=False)  # Annual percentage rate
    monthly_payment = Column(Float, nullable=True, default=0)  # Optional for credit cards
    start_date = Column(DateTime, nullable=True)  # Optional for credit cards
    term_months = Column(Integer, nullable=True)  # Loan term in months
    
    # Link to asset (optional)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=True)
    asset = relationship("Asset", back_populates="liabilities")
    
    # Payment tracking
    next_payment_date = Column(DateTime, nullable=True)
    is_active = Column(Boolean, default=True)
    
    # Relationships
    user = relationship("User", back_populates="liabilities")
    payment_history = relationship("LiabilityPaymentHistory", back_populates="liability", cascade="all, delete-orphan")
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class LiabilityPaymentHistory(Base):
    __tablename__ = "liability_payment_history"
    
    id = Column(Integer, primary_key=True, index=True)
    liability_id = Column(Integer, ForeignKey("liabilities.id"), nullable=False)
    payment_amount = Column(Float, nullable=False)
    principal_paid = Column(Float, nullable=False)
    interest_paid = Column(Float, nullable=False)
    payment_date = Column(DateTime, default=datetime.utcnow)
    
    liability = relationship("Liability", back_populates="payment_history")


class Expense(Base):
    __tablename__ = "expenses"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String, nullable=False)
    category = Column(String, nullable=True)  # groceries, gas, insurance, utilities, etc.
    amount = Column(Float, nullable=False)
    frequency = Column(String, default="monthly")  # daily, weekly, monthly, yearly
    is_recurring = Column(Boolean, default=True)
    due_date = Column(Integer, nullable=True)  # Day of month for monthly expenses
    
    notes = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True)
    
    # Relationships
    user = relationship("User", back_populates="expenses")
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Investment(Base):
    __tablename__ = "investments"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String, nullable=False)
    investment_type = Column(String, nullable=False)  # stock, bond, mutual_fund, etf, crypto, etc.
    
    # Stock/Investment details
    ticker_symbol = Column(String, nullable=True)
    quantity = Column(Float, nullable=False)
    purchase_price = Column(Float, nullable=False)
    purchase_date = Column(DateTime, nullable=False)
    current_price = Column(Float, nullable=False)
    current_value = Column(Float, nullable=False)
    
    # For S&P 500 tracking
    use_sp500_estimate = Column(Boolean, default=False)
    
    last_updated = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="investments")
    value_history = relationship("InvestmentValueHistory", back_populates="investment", cascade="all, delete-orphan")
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class InvestmentValueHistory(Base):
    __tablename__ = "investment_value_history"
    
    id = Column(Integer, primary_key=True, index=True)
    investment_id = Column(Integer, ForeignKey("investments.id"), nullable=False)
    price = Column(Float, nullable=False)
    value = Column(Float, nullable=False)
    recorded_at = Column(DateTime, default=datetime.utcnow)
    
    investment = relationship("Investment", back_populates="value_history")


class GrowthType(str, enum.Enum):
    FIXED = "fixed"
    LINEAR = "linear"
    COMPOUND = "compound"


class Income(Base):
    __tablename__ = "income"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String, nullable=False)
    amount = Column(Float, nullable=False)
    frequency = Column(String, default="monthly")  # weekly, bi-weekly, monthly, yearly
    is_recurring = Column(Boolean, default=True)
    
    # Projection fields
    annual_raise_percentage = Column(Float, default=3.0)  # Default 3% annual raise
    expected_end_date = Column(Date, nullable=True)  # For temporary income sources
    growth_type = Column(Enum(GrowthType), default=GrowthType.FIXED)
    
    notes = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True)
    
    # Relationships
    user = relationship("User", back_populates="income")
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class BankStatement(Base):
    __tablename__ = "bank_statements"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    filename = Column(String, nullable=False)
    upload_date = Column(DateTime, default=datetime.utcnow)
    status = Column(String, default="pending")  # pending, parsed, categorized, error
    transaction_count = Column(Integer, default=0)
    file_type = Column(String, nullable=True)  # csv, pdf
    file_path = Column(String, nullable=True)  # stored file path
    
    # Relationships
    user = relationship("User", back_populates="bank_statements")
    transactions = relationship("Transaction", back_populates="statement", cascade="all, delete-orphan")
    
    created_at = Column(DateTime, default=datetime.utcnow)


class Transaction(Base):
    __tablename__ = "transactions"
    
    id = Column(Integer, primary_key=True, index=True)
    statement_id = Column(Integer, ForeignKey("bank_statements.id"), nullable=False, index=True)
    date = Column(Date, nullable=False)
    description = Column(String, nullable=False)
    amount = Column(Float, nullable=False)
    transaction_type = Column(String, nullable=True)  # income, expense
    category = Column(String, nullable=True)  # shopping, gas, groceries, etc.
    is_recurring = Column(Boolean, default=False)
    is_categorized = Column(Boolean, default=False)
    
    # Relationships
    statement = relationship("BankStatement", back_populates="transactions")

