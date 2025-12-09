"""
Sample data script to populate the database with example financial data.
Run this after starting the application to see how it works.

Usage:
    python sample_data.py
"""

import requests
from datetime import datetime, timedelta

API_BASE = "http://localhost:8000"


def add_sample_data():
    print("🏠 Adding sample house...")
    house = {
        "name": "Primary Residence",
        "asset_type": "house",
        "purchase_price": 400000,
        "purchase_date": "2020-01-01T00:00:00",
        "current_value": 450000,
        "address": "123 Main St, Anytown, CA 12345",
        "annual_depreciation_rate": 0
    }
    response = requests.post(f"{API_BASE}/assets/", json=house)
    house_id = response.json()["id"]
    print(f"✅ House added (ID: {house_id})")

    print("\n🚗 Adding sample car...")
    car = {
        "name": "2021 Toyota Camry",
        "asset_type": "car",
        "purchase_price": 28000,
        "purchase_date": "2021-06-01T00:00:00",
        "current_value": 22000,
        "make": "Toyota",
        "model": "Camry",
        "year": 2021,
        "mileage": 25000,
        "annual_depreciation_rate": 15
    }
    response = requests.post(f"{API_BASE}/assets/", json=car)
    car_id = response.json()["id"]
    print(f"✅ Car added (ID: {car_id})")

    print("\n🎹 Adding sample other asset...")
    piano = {
        "name": "Yamaha Grand Piano",
        "asset_type": "other",
        "purchase_price": 15000,
        "purchase_date": "2019-03-15T00:00:00",
        "current_value": 12000,
        "item_description": "Yamaha C3 Grand Piano",
        "ebay_search_term": "Yamaha C3 Grand Piano",
        "annual_depreciation_rate": 5
    }
    response = requests.post(f"{API_BASE}/assets/", json=piano)
    print(f"✅ Piano added (ID: {response.json()['id']})")

    print("\n🏦 Adding sample mortgage...")
    mortgage = {
        "name": "Home Mortgage",
        "liability_type": "mortgage",
        "principal_amount": 320000,
        "current_balance": 295000,
        "interest_rate": 3.5,
        "monthly_payment": 1800,
        "start_date": "2020-01-01T00:00:00",
        "term_months": 360,
        "asset_id": house_id,
        "is_active": True
    }
    response = requests.post(f"{API_BASE}/liabilities/", json=mortgage)
    print(f"✅ Mortgage added (ID: {response.json()['id']})")

    print("\n🚙 Adding sample auto loan...")
    auto_loan = {
        "name": "Car Loan",
        "liability_type": "auto_loan",
        "principal_amount": 25000,
        "current_balance": 18000,
        "interest_rate": 4.5,
        "monthly_payment": 550,
        "start_date": "2021-06-01T00:00:00",
        "term_months": 60,
        "asset_id": car_id,
        "is_active": True
    }
    response = requests.post(f"{API_BASE}/liabilities/", json=auto_loan)
    print(f"✅ Auto loan added (ID: {response.json()['id']})")

    print("\n💳 Adding sample credit card debt...")
    credit_card = {
        "name": "Credit Card",
        "liability_type": "credit_card",
        "principal_amount": 8000,
        "current_balance": 5500,
        "interest_rate": 18.99,
        "monthly_payment": 300,
        "start_date": "2022-01-01T00:00:00",
        "is_active": True
    }
    response = requests.post(f"{API_BASE}/liabilities/", json=credit_card)
    print(f"✅ Credit card added (ID: {response.json()['id']})")

    print("\n💰 Adding sample income...")
    salary = {
        "name": "Software Engineer Salary",
        "amount": 8500,
        "frequency": "monthly",
        "is_recurring": True,
        "is_active": True
    }
    response = requests.post(f"{API_BASE}/income/", json=salary)
    print(f"✅ Salary added (ID: {response.json()['id']})")

    side_income = {
        "name": "Freelance Work",
        "amount": 1200,
        "frequency": "monthly",
        "is_recurring": True,
        "notes": "Average monthly freelance income",
        "is_active": True
    }
    response = requests.post(f"{API_BASE}/income/", json=side_income)
    print(f"✅ Side income added (ID: {response.json()['id']})")

    print("\n💸 Adding sample expenses...")
    expenses = [
        {"name": "Groceries", "category": "food", "amount": 600, "frequency": "monthly"},
        {"name": "Gas", "category": "transportation", "amount": 200, "frequency": "monthly"},
        {"name": "Utilities", "category": "utilities", "amount": 250, "frequency": "monthly"},
        {"name": "Internet", "category": "utilities", "amount": 80, "frequency": "monthly"},
        {"name": "Phone", "category": "utilities", "amount": 100, "frequency": "monthly"},
        {"name": "Insurance", "category": "insurance", "amount": 350, "frequency": "monthly"},
        {"name": "Entertainment", "category": "entertainment", "amount": 200, "frequency": "monthly"},
        {"name": "Dining Out", "category": "food", "amount": 400, "frequency": "monthly"},
    ]
    
    for expense in expenses:
        expense["is_recurring"] = True
        expense["is_active"] = True
        response = requests.post(f"{API_BASE}/expenses/", json=expense)
        print(f"✅ {expense['name']} added")

    print("\n📈 Adding sample investments...")
    sp500_fund = {
        "name": "S&P 500 Index Fund",
        "investment_type": "etf",
        "ticker_symbol": "SPY",
        "quantity": 50,
        "purchase_price": 400.00,
        "purchase_date": "2022-01-01T00:00:00",
        "current_price": 450.00,
        "current_value": 22500,
        "use_sp500_estimate": True
    }
    response = requests.post(f"{API_BASE}/investments/", json=sp500_fund)
    print(f"✅ S&P 500 fund added (ID: {response.json()['id']})")

    apple_stock = {
        "name": "Apple Inc.",
        "investment_type": "stock",
        "ticker_symbol": "AAPL",
        "quantity": 100,
        "purchase_price": 150.00,
        "purchase_date": "2023-01-01T00:00:00",
        "current_price": 180.00,
        "current_value": 18000,
        "use_sp500_estimate": False
    }
    response = requests.post(f"{API_BASE}/investments/", json=apple_stock)
    print(f"✅ Apple stock added (ID: {response.json()['id']})")

    print("\n" + "="*50)
    print("✅ Sample data added successfully!")
    print("="*50)
    print("\n📊 View your dashboard at: http://localhost:8000")
    print("📚 API documentation at: http://localhost:8000/docs")
    
    # Get and display summary
    print("\n📈 Current Financial Summary:")
    response = requests.get(f"{API_BASE}/dashboard/summary")
    summary = response.json()
    
    print(f"\n💰 Net Worth: ${summary['net_worth']['net_worth']:,.2f}")
    print(f"   Assets: ${summary['net_worth']['total_assets']:,.2f}")
    print(f"   Investments: ${summary['net_worth']['total_investments']:,.2f}")
    print(f"   Liabilities: ${summary['net_worth']['total_liabilities']:,.2f}")
    
    print(f"\n💵 Monthly Cash Flow: ${summary['cash_flow']['monthly_cash_flow']:,.2f}")
    print(f"   Income: ${summary['cash_flow']['total_monthly_income']:,.2f}")
    print(f"   Expenses: ${summary['cash_flow']['total_monthly_expenses']:,.2f}")
    print(f"   Debt Payments: ${summary['cash_flow']['total_monthly_debt_payments']:,.2f}")
    
    if summary['debt_free_date']:
        debt_free = datetime.fromisoformat(summary['debt_free_date'].replace('Z', '+00:00'))
        print(f"\n🎯 Projected Debt-Free Date: {debt_free.strftime('%B %d, %Y')}")
    
    total_daily_interest = sum(debt['daily_interest'] for debt in summary['debts'])
    print(f"\n💳 Total Daily Interest Cost: ${total_daily_interest:.2f}/day (${total_daily_interest * 365:.2f}/year)")
    
    print("\n🎉 Your finance tracker is ready to use!")


if __name__ == "__main__":
    try:
        print("🚀 Finance Live Tracker - Sample Data Setup")
        print("="*50)
        print("\nThis script will add sample financial data to your tracker.")
        print("Make sure the application is running (http://localhost:8000)")
        print()
        
        # Check if API is accessible
        try:
            response = requests.get(f"{API_BASE}/health")
            if response.status_code != 200:
                print("❌ Error: API is not responding. Make sure the application is running.")
                print("   Run: docker-compose up -d")
                exit(1)
        except requests.exceptions.ConnectionError:
            print("❌ Error: Cannot connect to API at http://localhost:8000")
            print("   Make sure the application is running:")
            print("   Run: docker-compose up -d")
            exit(1)
        
        input("Press Enter to continue or Ctrl+C to cancel...")
        print()
        
        add_sample_data()
        
    except KeyboardInterrupt:
        print("\n\n❌ Cancelled by user")
    except Exception as e:
        print(f"\n\n❌ Error: {e}")
        print("\nMake sure the application is running:")
        print("   docker-compose up -d")

