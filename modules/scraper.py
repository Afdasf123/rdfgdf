import asyncio
import re
from playwright.async_api import async_playwright, Page, Browser, TimeoutError
from .logger import get_logger

log = get_logger(__name__)

class P2PScraper:
    def __init__(self, config: dict):
        self.binance_username = config['binance']['username']
        self.binance_password = config['binance']['password']
        self.browser: Browser = None
        self.page: Page = None

    async def initialize(self, headless: bool = True):
        log.info("Initializing Playwright browser...")
        try:
            p = await async_playwright().start()
            self.browser = await p.chromium.launch(headless=headless)
            self.page = await self.browser.new_page()
            log.info("Browser initialized successfully.")
        except Exception:
            log.critical("Failed to initialize browser.", exc_info=True)
            raise

    async def shutdown(self):
        if self.browser:
            log.info("Shutting down Playwright browser...")
            await self.browser.close()
            log.info("Browser shut down.")

    async def login(self) -> bool:
        log.info("Attempting to log into Binance...")
        try:
            await self.page.goto("https://www.binance.com/en/login")
            await self.page.fill('input[name="email"]', self.binance_username)
            await self.page.fill('input[name="password"]', self.binance_password)
            await self.page.click('button[type="submit"]')

            log.warning("Waiting for manual 2FA/CAPTCHA completion (60 seconds)...")
            await self.page.wait_for_url("https://www.binance.com/en/my/dashboard", timeout=60000)
            log.info("Successfully logged into Binance.")
            return True
        except TimeoutError:
            log.error("Binance login timed out. Manual intervention (2FA/CAPTCHA) likely required or failed.")
            return False
        except Exception:
            log.error("An unexpected error occurred during Binance login.", exc_info=True)
            return False

    async def scrape_p2p_market(self, crypto: str, fiat: str, trade_type: str, payment_methods: list = None) -> list:
        """
        Scrapes the P2P market for a specific crypto/fiat pair.
        
        Args:
            crypto: Cryptocurrency symbol (e.g., 'USDT')
            fiat: Fiat currency code (e.g., 'RSD')
            trade_type: 'BUY' or 'SELL' from the perspective of Binance users
            payment_methods: Optional list of payment methods to filter by
        
        Returns:
            List of ad dictionaries with price, user_name, etc.
        """
        log.info(f"Scraping P2P market: {trade_type} {crypto} with {fiat}")
        ads_data = []
        try:
            # Note: trade_type for URL is counter-intuitive.
            # To see ads where OTHERS are selling (so you can buy), you use 'buy'.
            # To see ads where OTHERS are buying (so you can sell), you use 'sell'.
            url = f"https://p2p.binance.com/en/trade/{trade_type.lower()}/{crypto}?fiat={fiat}"
            
            # Add payment method filters if specified
            if payment_methods:
                for method in payment_methods:
                    url += f"&paymentMethod={method}"
                    
            await self.page.goto(url, wait_until="domcontentloaded")
            await self.page.wait_for_selector("div.css-1m1f8hn", timeout=20000)

            ad_rows = await self.page.query_selector_all("div.css-1m1f8hn")

            for row in ad_rows[:5]:  # Scrape top 5 for speed
                try:
                    user_name = await row.query_selector("a[data-bn-type='link']")
                    user_name = await user_name.inner_text() if user_name else "Unknown"
                    
                    price_element = await row.query_selector("div.css-1m1f8hn > div:nth-child(2)")
                    price_str = await price_element.inner_text() if price_element else "0"
                    
                    stats = await row.query_selector_all("div.css-4cffwv > div")
                    trade_count_str = await stats[0].inner_text() if len(stats) > 0 else "0 trades"
                    completion_rate_str = await stats[1].inner_text() if len(stats) > 1 else "0%"

                    limits_element = await row.query_selector("div.css-1m1f8hn > div:nth-child(3)")
                    available_str = await limits_element.inner_text() if limits_element else "0"
                    limit_str = await limits_element.inner_text() if limits_element else "0-0"

                    # Extract numeric values using regex
                    price = float(re.search(r'[\d,.]+', price_str).group().replace(',', ''))
                    trade_count = int(re.search(r'\d+', trade_count_str).group())
                    completion_rate = float(re.search(r'[\d.]+', completion_rate_str).group())
                    
                    # Extract available amount and limits
                    available_match = re.search(r'([\d,.]+)\s+\w+', available_str)
                    available_amount = float(available_match.group(1).replace(',', '')) if available_match else 0
                    
                    limit_match = re.search(r'([\d,.]+)-([\d,.]+)', limit_str)
                    min_limit = float(limit_match.group(1).replace(',', '')) if limit_match else 0
                    max_limit = float(limit_match.group(2).replace(',', '')) if limit_match else 0

                    ads_data.append({
                        'price': price, 
                        'user_name': user_name, 
                        'trade_count': trade_count,
                        'completion_rate': completion_rate, 
                        'available_amount': available_amount,
                        'min_limit': min_limit, 
                        'max_limit': max_limit,
                        'payment_methods': await self._extract_payment_methods(row)
                    })
                except Exception as e:
                    log.warning(f"Could not parse an ad row: {e}")
            
            log.info(f"Successfully scraped {len(ads_data)} ads.")
            return ads_data
        except TimeoutError:
            log.error(f"Timed out waiting for P2P market page to load for {crypto}/{fiat}.")
            return []
        except Exception as e:
            log.error(f"Failed to scrape P2P market for {crypto}/{fiat}: {e}", exc_info=True)
            return []
            
    async def _extract_payment_methods(self, row) -> list:
        """Extract payment methods from an ad row"""
        try:
            payment_method_elements = await row.query_selector_all("div.css-1m1f8hn span.css-1kj0ifu")
            payment_methods = []
            for element in payment_method_elements:
                method = await element.inner_text()
                payment_methods.append(method)
            return payment_methods
        except Exception:
            return ["Unknown"]
