import asyncio
import time
from modules.config_loader import load_config
from modules.logger import get_logger
from modules.scraper import P2PScraper
from modules.decision_engine import DecisionEngine
from modules.execution_bot import ExecutionBot
from modules.payment_oracle import PaymentOracle
from modules.state_manager import load_state, save_state

async def main_loop(config, log):
    """The main operational loop of the bot."""
    log.info("Initializing bot components...")
    
    # Load state at startup instead of creating an empty dict
    state = load_state()
    open_trades = state.get('open_trades', {})
    log.info(f"Loaded {len(open_trades)} open trades from state.")

    scraper = P2PScraper(config, log)
    decision_engine = DecisionEngine(config)
    execution_bot = ExecutionBot(config, open_trades, log)
    payment_oracle = PaymentOracle(config, log)

    await scraper.launch(headless=config.get('headless_browser', True))
    await scraper.login_binance()

    try:
        while True:
            log.info("--- Starting new cycle ---")

            # 1. Scrape Market Data
            market_data = await scraper.scrape_market_data(
                crypto=config['trading_strategy']['crypto_asset'],
                fiat=config['trading_strategy']['fiat_currency'],
                trade_type="BUY" # Scrape what prices others are selling at
            )
            market_data['sell_ads'] = await scraper.scrape_market_data(
                crypto=config['trading_strategy']['crypto_asset'],
                fiat=config['trading_strategy']['fiat_currency'],
                trade_type="SELL" # Scrape what prices others are buying at
            )

            # 2. Get Current Liquidity (placeholder)
            liquidity = await execution_bot.get_liquidity()

            # 3. Make a Decision
            decision = decision_engine.make_decision(market_data, liquidity)
            log.info(f"Decision Engine output: {decision}")

            # 4. Execute Action
            if decision['action'] == 'POST_AD':
                new_trade = await execution_bot.post_ad(decision)
                if new_trade:
                    trade_id = new_trade['id']
                    open_trades[trade_id] = new_trade
                    log.info(f"New ad posted. Trade ID {trade_id} added to open trades.")
                    save_state({'open_trades': open_trades}) # Save state after adding a trade

            # 5. Check for Payments
            confirmed_payments = await payment_oracle.check_for_new_payments()
            if confirmed_payments:
                log.info(f"Oracle found {len(confirmed_payments)} confirmed payments.")
                for payment in confirmed_payments:
                    # This logic assumes the payment reference matches a trade ID
                    trade_id = payment.get('reference')
                    if trade_id in open_trades:
                        open_trades[trade_id]['status'] = 'payment_confirmed'
                        log.info(f"Trade {trade_id} status updated to 'payment_confirmed'.")
                        save_state({'open_trades': open_trades}) # Save state after updating status

            # 6. Manage Open Trades
            completed_trade_id = await execution_bot.check_and_complete_trades()
            if completed_trade_id:
                if completed_trade_id in open_trades:
                    del open_trades[completed_trade_id]
                    log.info(f"Trade {completed_trade_id} completed and removed from open trades.")
                    save_state({'open_trades': open_trades}) # Save state after removing a trade

            log.info(f"Cycle complete. Waiting for {config['main_loop_delay_seconds']} seconds.")
            await asyncio.sleep(config['main_loop_delay_seconds'])

    except KeyboardInterrupt:
        log.info("Shutdown signal received.")
    except Exception as e:
        log.critical(f"An unhandled error occurred in the main loop: {e}", exc_info=True)
    finally:
        log.info("Shutting down bot...")
        save_state({'open_trades': open_trades}) # Final save on exit
        await scraper.shutdown()
        log.info("Bot has been shut down.")

def main():
    log = get_logger("Main")
    try:
        config = load_config()
        asyncio.run(main_loop(config, log))
    except SystemExit as e:
        log.error(f"Configuration error: {e}")
    except Exception as e:
        log.critical(f"A critical error occurred in main: {e}", exc_info=True)

if __name__ == "__main__":
    main()
