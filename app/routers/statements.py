from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, date
import csv
import io
import os
import logging
from app import models, schemas
from app.database import get_db
from app.auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/statements", tags=["statements"])

# Category keyword mapping for auto-categorization
CATEGORY_KEYWORDS = {
    "income": {
        "PAYROLL": "income",
        "SALARY": "income",
        "DIRECT DEPOSIT": "income",
        "WAGES": "income",
        "PAYCHECK": "income",
        "DEPOSIT": "income",
        "REFUND": "income",
        "INTEREST": "income",
        "DIVIDEND": "income",
        "CASHBACK": "income",
        "REBATE": "income",
    },
    "shopping": {
        "AMAZON": "shopping",
        "WALMART": "shopping",
        "TARGET": "shopping",
        "COSTCO": "shopping",
        "EBAY": "shopping",
        "ETSY": "shopping",
        "BEST BUY": "shopping",
        "HOME DEPOT": "shopping",
        "LOWES": "shopping",
    },
    "gas": {
        "CHEVRON": "gas",
        "SHELL": "gas",
        "EXXON": "gas",
        "MOBIL": "gas",
        "BP": "gas",
        "CIRCLE K": "gas",
        "VALERO": "gas",
        "SPEEDWAY": "gas",
        "RACETRAC": "gas",
        "QUIKTRIP": "gas",
        "QT ": "gas",
    },
    "groceries": {
        "KROGER": "groceries",
        "SAFEWAY": "groceries",
        "ALBERTSONS": "groceries",
        "TRADER JOE": "groceries",
        "WHOLE FOODS": "groceries",
        "SPROUTS": "groceries",
        "ALDI": "groceries",
        "PUBLIX": "groceries",
        "FOOD LION": "groceries",
        "GIANT": "groceries",
        "WINCO": "groceries",
    },
    "dining": {
        "MCDONALD": "dining",
        "BURGER KING": "dining",
        "WENDY": "dining",
        "SUBWAY": "dining",
        "STARBUCKS": "dining",
        "DUNKIN": "dining",
        "CHIPOTLE": "dining",
        "PANDA EXPRESS": "dining",
        "DOMINOS": "dining",
        "PIZZA HUT": "dining",
        "DOORDASH": "dining",
        "UBER EATS": "dining",
        "GRUBHUB": "dining",
        "RESTAURANT": "dining",
    },
    "utilities": {
        "ELECTRIC": "utilities",
        "GAS COMPANY": "utilities",
        "WATER": "utilities",
        "INTERNET": "utilities",
        "COMCAST": "utilities",
        "XFINITY": "utilities",
        "AT&T": "utilities",
        "VERIZON": "utilities",
        "T-MOBILE": "utilities",
        "SPRINT": "utilities",
        "UTILITY": "utilities",
    },
    "transportation": {
        "UBER": "transportation",
        "LYFT": "transportation",
        "TAXI": "transportation",
        "PARKING": "transportation",
        "TOLL": "transportation",
        "TRANSIT": "transportation",
        "METRO": "transportation",
    },
    "entertainment": {
        "NETFLIX": "entertainment",
        "SPOTIFY": "entertainment",
        "HULU": "entertainment",
        "DISNEY": "entertainment",
        "AMAZON PRIME": "entertainment",
        "HBO": "entertainment",
        "APPLE MUSIC": "entertainment",
        "YOUTUBE": "entertainment",
        "CINEMA": "entertainment",
        "AMC": "entertainment",
        "STEAM": "entertainment",
    },
    "healthcare": {
        "PHARMACY": "healthcare",
        "CVS": "healthcare",
        "WALGREENS": "healthcare",
        "DOCTOR": "healthcare",
        "DENTAL": "healthcare",
        "MEDICAL": "healthcare",
        "HOSPITAL": "healthcare",
        "OPTICAL": "healthcare",
        "CHIROPRAC": "healthcare",
    },
    "insurance": {
        "INSURANCE": "insurance",
        "GEICO": "insurance",
        "STATE FARM": "insurance",
        "ALLSTATE": "insurance",
        "PROGRESSIVE": "insurance",
        "FARMERS": "insurance",
        "USAA": "insurance",
    },
    "fitness": {
        "GYM": "fitness",
        "PLANET FITNESS": "fitness",
        "24 HOUR": "fitness",
        "CROSSFIT": "fitness",
        "LA FITNESS": "fitness",
        "LIFETIME FITNESS": "fitness",
    },
}

# Recurring transaction indicators
RECURRING_KEYWORDS = ["RECURRING", "SUBSCRIPTION", "MONTHLY", "AUTO PAY", "AUTOPAY", "AUTOMATIC", "REPEAT"]


def categorize_transaction(description: str, amount: float) -> tuple:
    """Auto-categorize a transaction based on description keywords and amount.
    Returns (transaction_type, category, is_recurring)
    """
    desc_upper = description.upper()
    
    # Determine transaction type
    # Positive amounts are typically income (deposits), negative are expenses
    if amount > 0:
        transaction_type = "income"
    else:
        transaction_type = "expense"
    
    # Categorize based on keywords
    category = None
    for cat_type, keywords in CATEGORY_KEYWORDS.items():
        for keyword, cat in keywords.items():
            if keyword in desc_upper:
                category = cat
                if cat == "income":
                    transaction_type = "income"
                break
        if category:
            break
    
    if not category:
        if transaction_type == "income":
            category = "other_income"
        else:
            category = "other"
    
    # Check if recurring
    is_recurring = any(kw in desc_upper for kw in RECURRING_KEYWORDS)
    
    return transaction_type, category, is_recurring


def parse_csv_transactions(file_content: bytes, filename: str) -> List[dict]:
    """Parse CSV bank statement. Supports common bank formats."""
    text = file_content.decode('utf-8', errors='replace')
    csv_reader = csv.reader(io.StringIO(text))
    rows = list(csv_reader)
    
    if len(rows) < 2:
        raise ValueError("CSV file appears to be empty or has no data rows")
    
    # Try to identify the header and column mapping
    header = [h.strip().upper() for h in rows[0]]
    
    # Common column name patterns
    date_cols = ["DATE", "TRANSACTION DATE", "POSTING DATE", "POST DATE", "TRANS DATE"]
    desc_cols = ["DESCRIPTION", "TRANSACTION DESCRIPTION", "DETAILS", "MEMO", "TRANSACTION TYPE", "NAME"]
    amount_cols = ["AMOUNT", "TRANSACTION AMOUNT", "VALUE", "DEBIT", "CREDIT"]
    
    # Some banks have separate debit/credit columns
    debit_cols = ["DEBIT", "WITHDRAWAL", "PAYMENT", "AMOUNT DEBITED"]
    credit_cols = ["CREDIT", "DEPOSIT", "AMOUNT CREDITED"]
    
    date_idx = None
    desc_idx = None
    amount_idx = None
    debit_idx = None
    credit_idx = None
    
    for i, h in enumerate(header):
        if h in date_cols and date_idx is None:
            date_idx = i
        if h in desc_cols and desc_idx is None:
            desc_idx = i
        if h in amount_cols and amount_idx is None:
            amount_idx = i
        if h in debit_cols:
            debit_idx = i
        if h in credit_cols:
            credit_idx = i
    
    # If no direct amount column, try debit/credit columns
    if amount_idx is None and (debit_idx is not None or credit_idx is not None):
        amount_idx = debit_idx if debit_idx is not None else credit_idx
    
    if date_idx is None or desc_idx is None:
        # Try fallback: use first 3 columns as date, description, amount
        if len(header) >= 3:
            date_idx = 0
            desc_idx = 1
            amount_idx = 2
        else:
            raise ValueError(f"Could not identify required columns in CSV header: {header}")
    
    if amount_idx is None:
        # Last resort: assume 3rd column
        amount_idx = min(2, len(header) - 1)
    
    transactions = []
    for row in rows[1:]:
        if len(row) <= max(date_idx, desc_idx, amount_idx):
            continue
        
        try:
            # Parse date (try multiple formats)
            date_str = row[date_idx].strip()
            tx_date = None
            for fmt in ["%m/%d/%Y", "%Y-%m-%d", "%m/%d/%y", "%d/%m/%Y", "%m-%d-%Y", "%b %d, %Y"]:
                try:
                    tx_date = datetime.strptime(date_str, fmt).date()
                    break
                except ValueError:
                    continue
            
            if tx_date is None:
                continue
            
            description = row[desc_idx].strip()
            if not description:
                continue
            
            # Parse amount
            if debit_idx is not None and credit_idx is not None:
                # Separate debit/credit columns
                debit_val = row[debit_idx].strip() if debit_idx < len(row) else ""
                credit_val = row[credit_idx].strip() if credit_idx < len(row) else ""
                amount = 0.0
                if debit_val:
                    amount = -abs(float(debit_val.replace(",", "").replace("$", "")))
                elif credit_val:
                    amount = abs(float(credit_val.replace(",", "").replace("$", "")))
            else:
                amount_str = row[amount_idx].strip().replace(",", "").replace("$", "").replace("(", "-").replace(")", "")
                try:
                    amount = float(amount_str)
                except ValueError:
                    continue
                # Convention: expenses are negative, but some banks show positive for both
                # We'll keep the sign as-is from the statement
            
            transactions.append({
                "date": tx_date,
                "description": description,
                "amount": amount
            })
        except (ValueError, IndexError) as e:
            logger.warning(f"Skipping row in {filename}: {e}")
            continue
    
    return transactions


def parse_pdf_transactions(file_content: bytes, filename: str) -> List[dict]:
    """Parse PDF bank statement using pdfplumber."""
    try:
        import pdfplumber
    except ImportError:
        raise ValueError("pdfplumber is not installed. Add it to requirements.txt")
    
    import io as io_module
    transactions = []
    
    with pdfplumber.open(io_module.BytesIO(file_content)) as pdf:
        for page in pdf.pages:
            # Try to extract tables
            tables = page.extract_tables()
            if tables:
                for table in tables:
                    if len(table) < 2:
                        continue
                    # Identify header row
                    header = [str(h).upper().strip() if h else "" for h in table[0]]
                    
                    date_idx = None
                    desc_idx = None
                    amount_idx = None
                    
                    for i, h in enumerate(header):
                        if any(dc in h for dc in ["DATE", "POSTING"]):
                            date_idx = i
                        if any(dc in h for dc in ["DESCRIPTION", "DETAILS", "MEMO", "TRANSACTION"]):
                            desc_idx = i
                        if any(dc in h for dc in ["AMOUNT", "DEBIT", "CREDIT", "VALUE", "BALANCE"]):
                            amount_idx = i
                    
                    # Fallback to first 3 columns
                    if date_idx is None:
                        date_idx = 0
                    if desc_idx is None:
                        desc_idx = 1
                    if amount_idx is None:
                        amount_idx = min(2, len(header) - 1) if len(header) > 2 else None
                    
                    if amount_idx is None:
                        continue
                    
                    for row in table[1:]:
                        try:
                            if not row or len(row) <= max(date_idx, desc_idx, amount_idx):
                                continue
                            
                            date_str = str(row[date_idx]).strip() if row[date_idx] else ""
                            desc = str(row[desc_idx]).strip() if row[desc_idx] else ""
                            amount_str = str(row[amount_idx]).strip() if row[amount_idx] else ""
                            
                            if not date_str or not desc:
                                continue
                            
                            # Parse date
                            tx_date = None
                            for fmt in ["%m/%d/%Y", "%Y-%m-%d", "%m/%d/%y", "%b %d, %Y", "%d %b %Y"]:
                                try:
                                    tx_date = datetime.strptime(date_str, fmt).date()
                                    break
                                except ValueError:
                                    continue
                            
                            if tx_date is None:
                                continue
                            
                            # Parse amount
                            amount_str = amount_str.replace(",", "").replace("$", "").replace("(", "-").replace(")", "")
                            amount = float(amount_str)
                            
                            transactions.append({
                                "date": tx_date,
                                "description": desc,
                                "amount": amount
                            })
                        except (ValueError, IndexError):
                            continue
    
    return transactions


@router.post("/upload", response_model=schemas.BankStatement)
async def upload_statement(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Upload a bank statement (PDF or CSV) and parse transactions"""
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")
    
    # Determine file type
    filename = file.filename
    ext = os.path.splitext(filename)[1].lower()
    
    if ext == ".csv":
        file_type = "csv"
    elif ext == ".pdf":
        file_type = "pdf"
    else:
        raise HTTPException(status_code=400, detail="Only CSV and PDF files are supported")
    
    # Read file content
    file_content = await file.read()
    if len(file_content) == 0:
        raise HTTPException(status_code=400, detail="File is empty")
    
    # Create bank statement record
    db_statement = models.BankStatement(
        user_id=current_user.id,
        filename=filename,
        status="pending",
        file_type=file_type
    )
    db.add(db_statement)
    db.commit()
    db.refresh(db_statement)
    
    # Parse transactions
    try:
        if file_type == "csv":
            transactions = parse_csv_transactions(file_content, filename)
        else:
            transactions = parse_pdf_transactions(file_content, filename)
        
        if not transactions:
            db_statement.status = "error"
            db.commit()
            raise HTTPException(status_code=422, detail="No transactions could be parsed from the file")
        
        # Save transactions to database
        for tx in transactions:
            db_tx = models.Transaction(
                statement_id=db_statement.id,
                date=tx["date"],
                description=tx["description"],
                amount=tx["amount"]
            )
            db.add(db_tx)
        
        db_statement.transaction_count = len(transactions)
        db_statement.status = "parsed"
        db.commit()
        db.refresh(db_statement)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error parsing statement: {e}")
        db_statement.status = "error"
        db.commit()
        raise HTTPException(status_code=422, detail=f"Error parsing statement: {str(e)}")
    
    return db_statement


@router.get("/", response_model=List[schemas.BankStatement])
def list_statements(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """List all uploaded bank statements"""
    statements = db.query(models.BankStatement).filter(
        models.BankStatement.user_id == current_user.id
    ).order_by(models.BankStatement.upload_date.desc()).all()
    return statements


@router.get("/{statement_id}/transactions", response_model=List[schemas.Transaction])
def get_statement_transactions(
    statement_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Get all transactions from a specific bank statement"""
    statement = db.query(models.BankStatement).filter(
        models.BankStatement.id == statement_id,
        models.BankStatement.user_id == current_user.id
    ).first()
    
    if not statement:
        raise HTTPException(status_code=404, detail="Statement not found")
    
    transactions = db.query(models.Transaction).filter(
        models.Transaction.statement_id == statement_id
    ).order_by(models.Transaction.date.desc()).all()
    
    return transactions


@router.post("/{statement_id}/categorize")
def categorize_transactions(
    statement_id: int,
    request: schemas.CategorizeRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Auto-categorize all uncategorized transactions in a statement.
    Optionally create Income and Expense records from categorized transactions."""
    statement = db.query(models.BankStatement).filter(
        models.BankStatement.id == statement_id,
        models.BankStatement.user_id == current_user.id
    ).first()
    
    if not statement:
        raise HTTPException(status_code=404, detail="Statement not found")
    
    transactions = db.query(models.Transaction).filter(
        models.Transaction.statement_id == statement_id,
        models.Transaction.is_categorized == False
    ).all()
    
    categorized_count = 0
    income_created = 0
    expenses_created = 0
    
    for tx in transactions:
        tx_type, category, is_recurring = categorize_transaction(tx.description, tx.amount)
        tx.transaction_type = tx_type
        tx.category = category
        tx.is_recurring = is_recurring
        tx.is_categorized = True
        categorized_count += 1
        
        # Optionally create Income/Expense records
        if request.create_income_expenses:
            if tx_type == "income":
                # Check if income source already exists with same name
                existing = db.query(models.Income).filter(
                    models.Income.user_id == current_user.id,
                    models.Income.name == tx.description[:100]
                ).first()
                
                if not existing and abs(tx.amount) > 0:
                    new_income = models.Income(
                        user_id=current_user.id,
                        name=tx.description[:100],
                        amount=abs(tx.amount),
                        frequency="monthly",
                        is_recurring=is_recurring,
                        is_active=True
                    )
                    db.add(new_income)
                    income_created += 1
            elif tx_type == "expense":
                # Check if expense already exists
                existing = db.query(models.Expense).filter(
                    models.Expense.user_id == current_user.id,
                    models.Expense.name == tx.description[:100]
                ).first()
                
                if not existing and abs(tx.amount) > 0:
                    new_expense = models.Expense(
                        user_id=current_user.id,
                        name=tx.description[:100],
                        category=category,
                        amount=abs(tx.amount),
                        frequency="monthly",
                        is_recurring=is_recurring,
                        is_active=True
                    )
                    db.add(new_expense)
                    expenses_created += 1
    
    statement.status = "categorized"
    db.commit()
    
    return {
        "categorized": categorized_count,
        "income_created": income_created,
        "expenses_created": expenses_created,
        "statement_id": statement_id
    }


@router.put("/{statement_id}/transactions/{transaction_id}")
def update_transaction_category(
    statement_id: int,
    transaction_id: int,
    update: schemas.TransactionUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Manually update a transaction's category or type (override auto-categorization)"""
    statement = db.query(models.BankStatement).filter(
        models.BankStatement.id == statement_id,
        models.BankStatement.user_id == current_user.id
    ).first()
    
    if not statement:
        raise HTTPException(status_code=404, detail="Statement not found")
    
    tx = db.query(models.Transaction).filter(
        models.Transaction.id == transaction_id,
        models.Transaction.statement_id == statement_id
    ).first()
    
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")
    
    update_data = update.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(tx, key, value)
    
    tx.is_categorized = True
    db.commit()
    db.refresh(tx)
    
    return tx


@router.delete("/{statement_id}")
def delete_statement(
    statement_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Delete a bank statement and all its transactions"""
    statement = db.query(models.BankStatement).filter(
        models.BankStatement.id == statement_id,
        models.BankStatement.user_id == current_user.id
    ).first()
    
    if not statement:
        raise HTTPException(status_code=404, detail="Statement not found")
    
    db.delete(statement)
    db.commit()
    return {"message": "Statement deleted successfully"}