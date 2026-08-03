from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from app.database import engine, Base
from app.routers import assets, liabilities, expenses, investments, income, dashboard, auth, statements
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="The Debt Killer 🗡️",
    description="Real-time financial tracking and net worth calculator",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify actual origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth.router)  # Auth router first (no authentication required)
app.include_router(assets.router)
app.include_router(liabilities.router)
app.include_router(expenses.router)
app.include_router(investments.router)
app.include_router(income.router)
app.include_router(dashboard.router)
app.include_router(statements.router)

# Serve static files
try:
    app.mount("/static", StaticFiles(directory="static"), name="static")
except RuntimeError:
    logger.warning("Static directory not found, skipping static file mounting")


@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve the login page"""
    try:
        with open("static/login.html", "r") as f:
            return f.read()
    except FileNotFoundError:
        return """
        <html>
            <head>
                <title>The Debt Killer 🗡️ - Login</title>
            </head>
            <body>
                <h1>The Debt Killer 🗡️</h1>
                <p>Please create static/login.html for the login page</p>
                <p>Visit <a href="/docs">/docs</a> for API documentation.</p>
            </body>
        </html>
        """


@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard_page():
    """Serve the main dashboard page"""
    try:
        with open("static/index.html", "r") as f:
            return f.read()
    except FileNotFoundError:
        return """
        <html>
            <head>
                <title>The Debt Killer 🗡️</title>
            </head>
            <body>
                <h1>The Debt Killer 🗡️ API</h1>
                <p>API is running. Visit <a href="/docs">/docs</a> for API documentation.</p>
                <p>Frontend UI is being served from /static/index.html</p>
            </body>
        </html>
        """


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "finance-live-tracker"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

