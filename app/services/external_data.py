import httpx
from bs4 import BeautifulSoup
import yfinance as yf
from typing import Optional, Dict
import logging
from datetime import datetime
from homeharvest import scrape_property
import asyncio
from functools import partial

logger = logging.getLogger(__name__)


class HomeHarvestService:
    """
    Real estate data service using HomeHarvest library
    Scrapes from Realtor.com - free, no API key needed
    """
    
    @staticmethod
    async def get_home_value(address: str, proxy: Optional[str] = None) -> Optional[Dict[str, any]]:
        """
        Fetch home value using HomeHarvest from Realtor.com
        
        Args:
            address: Full property address
            proxy: Optional proxy in format 'http://user:pass@host:port'
        
        Returns:
            Dict with price and property details, or None if not found
        """
        try:
            # Run the synchronous scrape_property in a thread pool
            loop = asyncio.get_event_loop()
            
            # Try different listing types
            for listing_type in ["for_sale", "sold"]:
                try:
                    logger.info(f"Searching {listing_type} listings for {address}")
                    
                    result = await loop.run_in_executor(
                        None,
                        partial(
                            scrape_property,
                            location=address,
                            listing_type=listing_type,
                            proxy=proxy,
                            radius=0.5,  # Search within 0.5 miles for better accuracy
                            limit=5  # Get top 5 to find best match
                        )
                    )
                    
                    if result is not None and not result.empty:
                        # Try to find the best matching property
                        best_match = None
                        address_lower = address.lower()
                        
                        for idx, property_data in result.iterrows():
                            # Check if this property matches the address
                            prop_street = str(property_data.get('street', '')).lower()
                            prop_city = str(property_data.get('city', '')).lower()
                            
                            # Simple matching - check if key parts of address are in the result
                            if prop_street and (prop_street in address_lower or address_lower.split(',')[0].lower() in prop_street):
                                best_match = property_data
                                logger.info(f"Found matching property: {prop_street}")
                                break
                        
                        # If no exact match, use first result
                        if best_match is None:
                            best_match = result.iloc[0]
                            logger.warning(f"Using first result (no exact match found)")
                        
                        # Get price from either list_price or sold_price
                        price = best_match.get('list_price') or best_match.get('sold_price')
                        
                        if price and price > 0:
                            # Convert numpy types to Python native types for JSON serialization
                            home_data = {
                                'price': float(price) if price is not None else None,
                                'address': str(best_match.get('street', address)) if best_match.get('street') else address,
                                'city': str(best_match.get('city')) if best_match.get('city') else None,
                                'state': str(best_match.get('state')) if best_match.get('state') else None,
                                'zip_code': str(best_match.get('zip_code')) if best_match.get('zip_code') else None,
                                'bedrooms': int(best_match.get('beds')) if best_match.get('beds') is not None else None,
                                'bathrooms': int(best_match.get('full_baths')) if best_match.get('full_baths') is not None else None,
                                'sqft': int(best_match.get('sqft')) if best_match.get('sqft') is not None else None,
                                'lot_sqft': int(best_match.get('lot_sqft')) if best_match.get('lot_sqft') is not None else None,
                                'year_built': int(best_match.get('year_built')) if best_match.get('year_built') is not None else None,
                                'property_type': str(best_match.get('style')) if best_match.get('style') else None,
                                'listing_type': listing_type,
                                'property_url': str(best_match.get('property_url')) if best_match.get('property_url') else None,
                                'source': 'homeharvest_realtor'
                            }
                            
                            logger.info(f"✅ Found: {home_data['address']} - ${price:,.0f}, {home_data['bedrooms']}bed/{home_data['bathrooms']}bath")
                            return home_data
                    
                    logger.debug(f"No {listing_type} results for {address}")
                    
                except Exception as e:
                    error_msg = str(e)
                    if "403" in error_msg or "Forbidden" in error_msg:
                        logger.warning(f"Realtor.com blocking {listing_type} requests - try again later")
                        # Return None so we can show a proper error message
                        return None
                    else:
                        logger.debug(f"Error with {listing_type}: {e}")
                    continue
            
            logger.warning(f"No property data found for {address}")
            return None
                        
        except Exception as e:
            logger.error(f"HomeHarvest error for {address}: {e}")
            return None


class KBBService:
    """Service to fetch car values from KBB via web scraping"""
    
    @staticmethod
    async def get_car_value(
        year: int,
        make: str,
        model: str,
        mileage: int,
        condition: str = "good"
    ) -> Optional[Dict[str, any]]:
        """
        Fetch car value from KBB using web scraping
        Falls back to depreciation estimate if scraping fails
        """
        try:
            # Try to scrape KBB
            make_clean = make.lower().replace(' ', '-')
            model_clean = model.lower().replace(' ', '-')
            
            # KBB URL format (this may need adjustment based on actual KBB structure)
            url = f"https://www.kbb.com/{make_clean}/{model_clean}/{year}/"
            
            async with httpx.AsyncClient(follow_redirects=True) as client:
                headers = {
                    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
                }
                
                try:
                    response = await client.get(url, headers=headers, timeout=15.0)
                    
                    if response.status_code == 200:
                        soup = BeautifulSoup(response.text, 'html.parser')
                        
                        # Try to find price elements (KBB structure varies)
                        # Look for typical private party value
                        price_elements = soup.find_all(['span', 'div'], class_=lambda x: x and ('price' in x.lower() or 'value' in x.lower()))
                        
                        for elem in price_elements:
                            text = elem.get_text()
                            if '$' in text:
                                try:
                                    price_text = text.replace('$', '').replace(',', '').strip()
                                    # Extract just the number
                                    import re
                                    numbers = re.findall(r'\d+', price_text)
                                    if numbers:
                                        price = float(numbers[0])
                                        if 5000 < price < 200000:  # Reasonable car price range
                                            logger.info(f"Found KBB value for {year} {make} {model}: ${price:,.0f}")
                                            return {
                                                'value': price,
                                                'source': 'kbb_scraped',
                                                'mileage': mileage
                                            }
                                except:
                                    continue
                except Exception as scrape_error:
                    logger.warning(f"KBB scraping failed: {scrape_error}, using depreciation estimate")
            
            # Fallback to depreciation estimate
            logger.info(f"Using depreciation estimate for {year} {make} {model}")
            return await KBBService._estimate_car_value(year, make, model, mileage)
            
        except Exception as e:
            logger.error(f"Error in KBB service: {e}")
            return await KBBService._estimate_car_value(year, make, model, mileage)
    
    @staticmethod
    async def _estimate_car_value(year: int, make: str, model: str, mileage: int) -> Dict[str, any]:
        """Fallback depreciation-based estimate"""
        try:
            current_year = datetime.now().year
            age = current_year - year
            
            # Base MSRP estimates by make (rough averages)
            base_prices = {
                'toyota': 28000, 'honda': 27000, 'ford': 30000, 'chevrolet': 29000,
                'nissan': 26000, 'hyundai': 24000, 'kia': 23000, 'mazda': 27000,
                'subaru': 28000, 'volkswagen': 27000, 'bmw': 45000, 'mercedes': 50000,
                'audi': 42000, 'lexus': 42000, 'tesla': 50000, 'jeep': 35000,
                'ram': 38000, 'gmc': 40000, 'dodge': 32000, 'chrysler': 33000
            }
            
            base_price = base_prices.get(make.lower(), 30000)
            
            # Depreciation schedule
            if age == 0:
                depreciation = 0.10  # New car driven off lot
            elif age == 1:
                depreciation = 0.20
            elif age == 2:
                depreciation = 0.30
            elif age == 3:
                depreciation = 0.40
            elif age == 4:
                depreciation = 0.50
            elif age == 5:
                depreciation = 0.60
            else:
                depreciation = 0.60 + min((age - 5) * 0.05, 0.25)  # Additional 5% per year, max 85%
            
            depreciation = min(depreciation, 0.85)
            estimated_value = base_price * (1 - depreciation)
            
            # Mileage adjustment
            avg_miles_per_year = 12000
            expected_mileage = age * avg_miles_per_year
            mileage_diff = mileage - expected_mileage
            
            if mileage_diff > 20000:
                estimated_value *= 0.85
            elif mileage_diff > 10000:
                estimated_value *= 0.90
            elif mileage_diff > 5000:
                estimated_value *= 0.95
            elif mileage_diff < -10000:
                estimated_value *= 1.10
            elif mileage_diff < -5000:
                estimated_value *= 1.05
            
            logger.info(f"Estimated value for {year} {make} {model}: ${estimated_value:,.0f}")
            
            return {
                'value': round(estimated_value, 2),
                'source': 'depreciation_estimate',
                'mileage': mileage,
                'age_years': age
            }
            
        except Exception as e:
            logger.error(f"Error in depreciation estimate: {e}")
            return {'value': 15000, 'source': 'default_fallback', 'mileage': mileage}


class EbayService:
    """Service to fetch item values from eBay"""
    
    @staticmethod
    async def get_item_value(search_term: str, condition: str = "used") -> Optional[float]:
        """
        Fetch average sold prices from eBay
        Note: eBay has a Finding API that requires authentication
        This is a simplified web scraping approach
        """
        try:
            # eBay Finding API would be better for production
            # For now, we'll scrape completed listings
            url = f"https://www.ebay.com/sch/i.html?_nkw={search_term}&LH_Sold=1&LH_Complete=1"
            
            async with httpx.AsyncClient() as client:
                headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                }
                response = await client.get(url, headers=headers, timeout=10.0)
                
                if response.status_code == 200:
                    soup = BeautifulSoup(response.text, 'html.parser')
                    
                    # Find sold prices
                    prices = []
                    price_elements = soup.find_all('span', {'class': 's-item__price'})
                    
                    for elem in price_elements[:10]:  # Take first 10 results
                        try:
                            price_text = elem.text.strip().replace('$', '').replace(',', '')
                            # Handle price ranges
                            if 'to' in price_text:
                                price_text = price_text.split('to')[0].strip()
                            prices.append(float(price_text))
                        except:
                            continue
                    
                    if prices:
                        # Return median price
                        prices.sort()
                        median_idx = len(prices) // 2
                        return prices[median_idx]
                        
        except Exception as e:
            logger.error(f"Error fetching eBay data: {e}")
        
        return None


class StockService:
    """Service to fetch stock prices and S&P 500 data"""
    
    @staticmethod
    async def get_stock_price(ticker: str) -> Optional[Dict[str, float]]:
        """Fetch current stock price using yfinance"""
        try:
            stock = yf.Ticker(ticker)
            info = stock.info
            history = stock.history(period="1d")
            
            if not history.empty:
                current_price = history['Close'].iloc[-1]
                return {
                    'price': float(current_price),
                    'previous_close': float(info.get('previousClose', current_price)),
                    'change_percent': float(info.get('regularMarketChangePercent', 0))
                }
        except Exception as e:
            logger.error(f"Error fetching stock price for {ticker}: {e}")
        
        return None
    
    @staticmethod
    async def get_sp500_return() -> Optional[float]:
        """Get S&P 500 daily return percentage"""
        try:
            sp500 = yf.Ticker("^GSPC")
            history = sp500.history(period="2d")
            
            if len(history) >= 2:
                current = history['Close'].iloc[-1]
                previous = history['Close'].iloc[-2]
                daily_return = ((current - previous) / previous) * 100
                return float(daily_return)
        except Exception as e:
            logger.error(f"Error fetching S&P 500 return: {e}")
        
        return None
    
    @staticmethod
    async def get_sp500_ytd_return() -> Optional[float]:
        """Get S&P 500 year-to-date return percentage"""
        try:
            sp500 = yf.Ticker("^GSPC")
            history = sp500.history(period="ytd")
            
            if not history.empty:
                start_price = history['Close'].iloc[0]
                current_price = history['Close'].iloc[-1]
                ytd_return = ((current_price - start_price) / start_price) * 100
                return float(ytd_return)
        except Exception as e:
            logger.error(f"Error fetching S&P 500 YTD return: {e}")
        
        return None

