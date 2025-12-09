# 💰 Finance Live Tracker

A comprehensive real-time financial tracking web application that monitors your net worth, assets, liabilities, income, expenses, and investments. Built with Python, FastAPI, PostgreSQL, Redis, and Docker.

## 🌟 Features

### Asset Tracking
- **Real Estate**: Track home values using Zillow/Redfin integration
- **Vehicles**: Monitor car values with KBB integration
- **Other Assets**: Track valuables like pianos, watches, etc. using eBay market data
- **Value History**: Automatic tracking of asset value changes over time
- **Depreciation Analysis**: Calculate daily and annual depreciation costs

### Liability Management
- **Debt Tracking**: Manage mortgages, auto loans, personal loans, and credit cards
- **Interest Calculations**: Real-time daily and annual interest cost tracking
- **Debt Prioritization**: Avalanche method prioritization (highest interest first)
- **Equity Tracking**: Link debts to assets to monitor positive/negative equity
- **Payoff Calculator**: Estimate debt-free dates based on payment commitments
- **Payment History**: Record and track all debt payments

### Income & Expenses
- **Income Sources**: Track multiple income streams with various frequencies
- **Expense Management**: Categorize and track recurring and one-time expenses
- **Cash Flow Analysis**: Real-time monthly cash flow calculations
- **Budget Planning**: See leftover money after expenses and debt payments

### Investments
- **Stock Tracking**: Real-time stock prices via Yahoo Finance
- **S&P 500 Estimation**: Use S&P 500 returns for portfolio estimation
- **Performance Tracking**: Monitor gains/losses and percentage returns
- **Value History**: Track investment performance over time

### Dashboard & Analytics
- **Net Worth Summary**: Real-time net worth calculation
- **Debt Analysis**: Daily interest costs and prioritization
- **Depreciation Reports**: Track asset value losses
- **Debt-Free Date**: Projected timeline to become debt-free
- **Cash Flow Visualization**: Income vs. expenses breakdown

## 🚀 Quick Start

### Prerequisites
- Docker and Docker Compose
- Git

### Installation

1. **Clone the repository**
```bash
git clone <repository-url>
cd finance-live-tracker
```

2. **Create environment file**
```bash
cp .env.example .env
# Edit .env with your configuration (optional API keys)
```

3. **Start the application**
```bash
docker-compose up -d
```

4. **Access the application**
- Web UI: http://localhost:8000
- API Documentation: http://localhost:8000/docs
- Alternative API Docs: http://localhost:8000/redoc

### Stopping the Application
```bash
docker-compose down
```

### View Logs
```bash
docker-compose logs -f
```

## 📊 Usage

### Adding Data via API

The easiest way to add initial data is through the interactive API documentation at http://localhost:8000/docs

#### Example: Add a House
```bash
curl -X POST "http://localhost:8000/assets/" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "My House",
    "asset_type": "house",
    "purchase_price": 400000,
    "purchase_date": "2020-01-01T00:00:00",
    "current_value": 450000,
    "address": "123 Main St, City, State 12345",
    "annual_depreciation_rate": 0
  }'
```

#### Example: Add a Car
```bash
curl -X POST "http://localhost:8000/assets/" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "My Car",
    "asset_type": "car",
    "purchase_price": 35000,
    "purchase_date": "2021-06-01T00:00:00",
    "current_value": 28000,
    "make": "Toyota",
    "model": "Camry",
    "year": 2021,
    "mileage": 25000,
    "annual_depreciation_rate": 15
  }'
```

#### Example: Add a Mortgage
```bash
curl -X POST "http://localhost:8000/liabilities/" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Home Mortgage",
    "liability_type": "mortgage",
    "principal_amount": 320000,
    "current_balance": 300000,
    "interest_rate": 3.5,
    "monthly_payment": 1800,
    "start_date": "2020-01-01T00:00:00",
    "term_months": 360,
    "asset_id": 1
  }'
```

#### Example: Add Monthly Income
```bash
curl -X POST "http://localhost:8000/income/" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Salary",
    "amount": 8000,
    "frequency": "monthly",
    "is_recurring": true,
    "is_active": true
  }'
```

#### Example: Add Expense
```bash
curl -X POST "http://localhost:8000/expenses/" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Groceries",
    "category": "food",
    "amount": 600,
    "frequency": "monthly",
    "is_recurring": true,
    "is_active": true
  }'
```

#### Example: Add Investment
```bash
curl -X POST "http://localhost:8000/investments/" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Apple Stock",
    "investment_type": "stock",
    "ticker_symbol": "AAPL",
    "quantity": 100,
    "purchase_price": 150.00,
    "purchase_date": "2023-01-01T00:00:00",
    "current_price": 180.00,
    "current_value": 18000,
    "use_sp500_estimate": false
  }'
```

### Automatic Updates

The application includes Celery workers that automatically update values:

- **Asset Values**: Updated daily at 8 AM
- **Investment Values**: Updated every hour during market hours
- **Interest Calculations**: Calculated daily at midnight

### Manual Refresh

You can manually refresh values using the refresh buttons in the UI or via API:

```bash
# Refresh asset value
curl -X POST "http://localhost:8000/assets/1/refresh"

# Refresh investment value
curl -X POST "http://localhost:8000/investments/1/refresh"
```

## 🏗️ Architecture

### Technology Stack
- **Backend**: Python 3.11, FastAPI
- **Database**: PostgreSQL 15
- **Cache/Queue**: Redis 7
- **Task Queue**: Celery
- **Frontend**: Vanilla JavaScript, HTML5, CSS3
- **Containerization**: Docker, Docker Compose

### Project Structure
```
finance-live-tracker/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI application
│   ├── config.py            # Configuration settings
│   ├── database.py          # Database connection
│   ├── models.py            # SQLAlchemy models
│   ├── schemas.py           # Pydantic schemas
│   ├── celery_worker.py     # Background tasks
│   ├── routers/             # API endpoints
│   │   ├── assets.py
│   │   ├── liabilities.py
│   │   ├── expenses.py
│   │   ├── investments.py
│   │   ├── income.py
│   │   └── dashboard.py
│   └── services/            # Business logic
│       ├── external_data.py # External API integrations
│       └── calculations.py  # Financial calculations
├── static/                  # Frontend files
│   ├── index.html
│   ├── styles.css
│   └── app.js
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
└── README.md
```

## 📈 API Endpoints

### Assets
- `GET /assets/` - List all assets
- `POST /assets/` - Create new asset
- `GET /assets/{id}` - Get specific asset
- `PUT /assets/{id}` - Update asset
- `DELETE /assets/{id}` - Delete asset
- `POST /assets/{id}/refresh` - Refresh asset value from external source
- `GET /assets/{id}/history` - Get value history

### Liabilities
- `GET /liabilities/` - List all liabilities
- `POST /liabilities/` - Create new liability
- `GET /liabilities/{id}` - Get specific liability
- `PUT /liabilities/{id}` - Update liability
- `DELETE /liabilities/{id}` - Delete liability
- `POST /liabilities/{id}/payments` - Record payment
- `GET /liabilities/{id}/payments` - Get payment history

### Expenses
- `GET /expenses/` - List all expenses
- `POST /expenses/` - Create new expense
- `GET /expenses/{id}` - Get specific expense
- `PUT /expenses/{id}` - Update expense
- `DELETE /expenses/{id}` - Delete expense

### Investments
- `GET /investments/` - List all investments
- `POST /investments/` - Create new investment
- `GET /investments/{id}` - Get specific investment
- `PUT /investments/{id}` - Update investment
- `DELETE /investments/{id}` - Delete investment
- `POST /investments/{id}/refresh` - Refresh investment value
- `GET /investments/{id}/history` - Get value history

### Income
- `GET /income/` - List all income sources
- `POST /income/` - Create new income
- `GET /income/{id}` - Get specific income
- `PUT /income/{id}` - Update income
- `DELETE /income/{id}` - Delete income

### Dashboard
- `GET /dashboard/summary` - Complete dashboard summary
- `GET /dashboard/net-worth` - Net worth calculation
- `GET /dashboard/cash-flow` - Cash flow analysis
- `GET /dashboard/debts` - Debt summary with interest
- `GET /dashboard/debts/prioritized` - Prioritized debt list
- `GET /dashboard/depreciation` - Depreciation analysis
- `GET /dashboard/debt-free-date` - Debt-free date projection
- `POST /dashboard/calculate-payoff` - Custom payoff calculator

## 🔧 Configuration

### Environment Variables

Create a `.env` file with the following variables:

```env
# Database
DATABASE_URL=postgresql://financeuser:financepass@db:5432/financedb

# Redis
REDIS_URL=redis://redis:6379

# API Keys (Optional - for enhanced features)
ZILLOW_API_KEY=your_zillow_api_key
REDFIN_API_KEY=your_redfin_api_key
EBAY_API_KEY=your_ebay_api_key

# Application
DEBUG=True
SECRET_KEY=your-secret-key-change-in-production
```

### External API Integration

The application includes integrations for real-time data:

1. **Zillow/Redfin**: Home value tracking (requires API key for production)
2. **KBB**: Car value estimation (uses depreciation model by default)
3. **eBay**: Market value for other items (web scraping)
4. **Yahoo Finance**: Stock prices and S&P 500 data (free, no API key needed)

## 🎯 Key Features Explained

### Debt Prioritization (Avalanche Method)

The app automatically prioritizes your debts by interest rate, helping you save the most money:
1. Highest interest rate debts are marked as Priority 1
2. Shows daily and annual interest costs for each debt
3. Calculates total interest you'll pay
4. Estimates payoff timeline based on current payments

### Net Worth Calculation

```
Net Worth = (Total Assets + Total Investments) - Total Liabilities
```

The dashboard updates in real-time as asset values change and debts are paid down.

### Equity Tracking

Link debts to assets to track equity:
- **Positive Equity**: Asset value > Debt balance
- **Negative Equity**: Asset value < Debt balance (underwater)

### Cash Flow Analysis

```
Monthly Cash Flow = Total Income - Total Expenses - Total Debt Payments
```

Helps you understand how much money you have left each month.

## 🛠️ Development

### Running Locally Without Docker

1. **Install dependencies**
```bash
pip install -r requirements.txt
```

2. **Set up PostgreSQL and Redis**
```bash
# Install and start PostgreSQL
# Install and start Redis
```

3. **Update .env with local database URLs**

4. **Run migrations**
```bash
alembic upgrade head
```

5. **Start the application**
```bash
uvicorn app.main:app --reload
```

6. **Start Celery worker**
```bash
celery -A app.celery_worker worker --loglevel=info
```

7. **Start Celery beat**
```bash
celery -A app.celery_worker beat --loglevel=info
```

## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## 📝 License

This project is open source and available under the MIT License.

## 🔒 Security Notes

- Change default passwords in production
- Use strong SECRET_KEY
- Enable HTTPS in production
- Restrict CORS origins in production
- Keep API keys secure and never commit them to version control

## 📞 Support

For issues, questions, or suggestions, please open an issue on GitHub.

## 🎉 Acknowledgments

- FastAPI for the excellent web framework
- SQLAlchemy for database ORM
- Celery for background task processing
- Yahoo Finance for stock data
- Chart.js for data visualization

---

Built with ❤️ for better financial awareness and planning.

