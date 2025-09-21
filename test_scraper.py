import asyncio
import pprint
from modules.config_loader import load_config
from modules.scraper import P2PScraper
from modules.logger import get_logger

# This test script is designed to run ONLY the scraper module for calibration.
# It allows you to debug login and data extraction without running the full bot.

async def main():
    """
    Initializes and runs the scraper in a visible browser for debugging.
    """
    log = get_logger("ScraperTest")
    try:
        config = load_config()
    except SystemExit:
        log.critical("Configuration failed to load. Aborting test.")
        return

    scraper = P2PScraper(config, log)

    try:
        # We run with headless=False to SEE the browser and debug selectors.
        await scraper.launch(headless=False)

        log.info("--- STEP 1: TESTING LOGIN ---")
        success = await scraper.login_binance()

        if not success:
            log.error("Login failed. Please check credentials and complete 2FA/CAPTCHA manually.")
            log.error("The script will now shut down. Fix login selectors in scraper.py if needed.")
            return

        log.info("Login successful. Pausing for 5 seconds before scraping...")
        await asyncio.sleep(5)

        log.info("--- STEP 2: TESTING MARKET SCRAPE ---")
        # We will test scraping the BUY ads for USDT with RSD
        market_data = await scraper.scrape_market_data(crypto="USDT", fiat="RSD", trade_type="BUY")

        if market_data:
            log.info("--- SCRAPE SUCCESSFUL ---")
            log.info(f"Successfully scraped {len(market_data)} ads. Data:")
            pprint.pprint(market_data)
        else:
            log.error("--- SCRAPE FAILED ---")
            log.error("Scraping returned no data. This is likely due to incorrect Playwright selectors for the ad rows or data elements inside them.")
            log.error("Please inspect the Binance P2P page in the visible browser and update the selectors in modules/scraper.py.")

    except Exception as e:
        log.critical(f"An unexpected error occurred during the test: {e}", exc_info=True)
    finally:
        log.info("--- TEST COMPLETE ---")
        await scraper.shutdown()

if __name__ == "__main__":
    asyncio.run(main())
