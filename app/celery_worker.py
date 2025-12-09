from celery import Celery
from celery.schedules import crontab
from app.config import get_settings
from app.database import SessionLocal
from app import models
from app.services.external_data import HomeHarvestService, KBBService, EbayService, StockService
import logging
from datetime import datetime

settings = get_settings()

celery_app = Celery(
    "finance_tracker",
    broker=settings.redis_url,
    backend=settings.redis_url
)

celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
)

logger = logging.getLogger(__name__)


@celery_app.task
def update_asset_values():
    """Update all asset values from external sources"""
    db = SessionLocal()
    try:
        # Only update assets with auto_update_enabled
        assets = db.query(models.Asset).filter(models.Asset.auto_update_enabled == True).all()
        
        for asset in assets:
            try:
                new_value = None
                source = "manual"
                data_source = asset.live_data_source or "none"
                
                if data_source == "homeharvest" and asset.address:
                    # Update house value from HomeHarvest
                    import asyncio
                    home_data = asyncio.run(
                        HomeHarvestService.get_home_value(asset.address)
                    )
                    if home_data and home_data.get('price'):
                        new_value = home_data['price']
                        source = "homeharvest"
                
                elif data_source == "kbb" and asset.year and asset.make and asset.model:
                    # Update car value from KBB
                    import asyncio
                    car_data = asyncio.run(
                        KBBService.get_car_value(
                            asset.year,
                            asset.make,
                            asset.model,
                            asset.mileage or 0
                        )
                    )
                    if car_data and car_data.get('value'):
                        new_value = car_data['value']
                        source = car_data.get('source', 'kbb')
                
                elif data_source == "ebay" and asset.ebay_search_term:
                    # Update other items from eBay
                    import asyncio
                    new_value = asyncio.run(
                        EbayService.get_item_value(asset.ebay_search_term)
                    )
                    source = "ebay"
                
                if new_value and new_value > 0:
                    # Update asset value
                    asset.current_value = new_value
                    asset.last_updated = datetime.utcnow()
                    
                    # Record in history
                    history = models.AssetValueHistory(
                        asset_id=asset.id,
                        value=new_value,
                        source=source,
                        recorded_at=datetime.utcnow()
                    )
                    db.add(history)
                    
                    logger.info(f"Updated {asset.name} value to ${new_value:,.2f} from {source}")
            
            except Exception as e:
                logger.error(f"Error updating asset {asset.name}: {e}")
                continue
        
        db.commit()
        
    except Exception as e:
        logger.error(f"Error in update_asset_values: {e}")
        db.rollback()
    finally:
        db.close()


@celery_app.task
def update_investment_values():
    """Update all investment values from stock market data"""
    db = SessionLocal()
    try:
        investments = db.query(models.Investment).all()
        
        for investment in investments:
            try:
                import asyncio
                
                if investment.ticker_symbol:
                    # Get stock price
                    stock_data = asyncio.run(
                        StockService.get_stock_price(investment.ticker_symbol)
                    )
                    
                    if stock_data:
                        new_price = stock_data['price']
                        new_value = new_price * investment.quantity
                        
                        investment.current_price = new_price
                        investment.current_value = new_value
                        investment.last_updated = datetime.utcnow()
                        
                        # Record in history
                        history = models.InvestmentValueHistory(
                            investment_id=investment.id,
                            price=new_price,
                            value=new_value,
                            recorded_at=datetime.utcnow()
                        )
                        db.add(history)
                        
                        logger.info(f"Updated {investment.name} to ${new_price:.2f}")
                
                elif investment.use_sp500_estimate:
                    # Apply S&P 500 daily return
                    sp500_return = asyncio.run(StockService.get_sp500_return())
                    
                    if sp500_return is not None:
                        # Apply the return to current value
                        multiplier = 1 + (sp500_return / 100)
                        new_value = investment.current_value * multiplier
                        new_price = new_value / investment.quantity
                        
                        investment.current_price = new_price
                        investment.current_value = new_value
                        investment.last_updated = datetime.utcnow()
                        
                        # Record in history
                        history = models.InvestmentValueHistory(
                            investment_id=investment.id,
                            price=new_price,
                            value=new_value,
                            recorded_at=datetime.utcnow()
                        )
                        db.add(history)
                        
                        logger.info(f"Updated {investment.name} with S&P 500 return: {sp500_return:.2f}%")
            
            except Exception as e:
                logger.error(f"Error updating investment {investment.name}: {e}")
                continue
        
        db.commit()
        
    except Exception as e:
        logger.error(f"Error in update_investment_values: {e}")
        db.rollback()
    finally:
        db.close()


@celery_app.task
def calculate_daily_interest():
    """Calculate and log daily interest accrual on all debts"""
    db = SessionLocal()
    try:
        liabilities = db.query(models.Liability).filter(
            models.Liability.is_active == True
        ).all()
        
        total_daily_interest = 0.0
        
        for liability in liabilities:
            daily_rate = liability.interest_rate / 365 / 100
            daily_interest = liability.current_balance * daily_rate
            total_daily_interest += daily_interest
            
            logger.info(
                f"{liability.name}: ${daily_interest:.2f} daily interest "
                f"(${daily_interest * 365:.2f} annually)"
            )
        
        logger.info(f"Total daily interest across all debts: ${total_daily_interest:.2f}")
        
    except Exception as e:
        logger.error(f"Error calculating daily interest: {e}")
    finally:
        db.close()


# Schedule tasks
celery_app.conf.beat_schedule = {
    'update-asset-values-daily': {
        'task': 'app.celery_worker.update_asset_values',
        'schedule': crontab(hour=8, minute=0),  # Run daily at 8 AM
    },
    'update-investment-values-hourly': {
        'task': 'app.celery_worker.update_investment_values',
        'schedule': crontab(minute=0),  # Run every hour
    },
    'calculate-daily-interest': {
        'task': 'app.celery_worker.calculate_daily_interest',
        'schedule': crontab(hour=0, minute=0),  # Run daily at midnight
    },
}

