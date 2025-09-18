import asyncio
import signal
import sys
import re
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from modules.config_loader import load_config
from modules.logger import get_logger
from modules.scraper import P2PScraper
from modules.decision_engine import DecisionEngine
from modules.payment_oracle import PaymentOracle
# from modules.execution_bot import ExecutionBot # Placeholder
# from modules.sentinel import Sentinel # Placeholder

# --- Global State ---
keep_running = True
log = None

def signal_handler(signum, frame):
    global keep_running
    if log:
        log.info(f"Signal {signum} received. Initiating graceful shutdown...")
    keep_running = False

async def main_loop(config: dict, scraper: P2PScraper, decision_engine: DecisionEngine, payment_oracle: PaymentOracle):
    global keep_running
    
    liquidity = {'RSD': 200000.0, 'USDT': 1000.0}
    open_trades = {} # In-memory store for open trades

    while keep_running:
        try:
            log.info("--- Starting main loop iteration ---")

            # 1. Scrape Market Data
            buy_ads = await scraper.scrape_p2p_market(crypto='USDT', fiat='RSD', trade_type='SELL')
            sell_ads = await scraper.scrape_p2p_market(crypto='USDT', fiat='RSD', trade_type='BUY')
            market_data = {'buy_ads': buy_ads, 'sell_ads': sell_ads}

            # 2. Make Decision
            action_plan = decision_engine.make_decision(market_data, liquidity)
            log.info(f"Decision Engine action plan: {action_plan}")

            # 3. Execute Action (ExecutionBot placeholder)
            if action_plan['action'] == 'POST_AD':
                log.info(f"EXECUTION_BOT: Would post ad: {action_plan}")
                # trade_id = await execution_bot.post_ad(action_plan)
                # open_trades[trade_id] = {'status': 'awaiting_payment', **action_plan}

            # 4. Check for Payments
            new_payments = await payment_oracle.check_for_new_payments()
            if new_payments:
                for payment in new_payments:
                    log.info(f"Processing confirmed payment: {payment}")
                    # TODO: Implement robust logic to match payment to an open trade
                    liquidity['RSD'] += payment['amount']
                    log.info(f"RSD liquidity updated to: {liquidity['RSD']:.2f}")

            # 5. Manage Open Trades (ExecutionBot placeholder)
            # await execution_bot.manage_open_trades(open_trades, new_payments)

            log.info("--- Main loop iteration finished ---")
            await asyncio.sleep(config['system']['scrape_interval_seconds'])

        except asyncio.CancelledError:
            log.info("Main loop cancelled.")
            break
        except Exception:
            log.exception("An unhandled error occurred in the main loop.")
            await asyncio.sleep(config['system']['scrape_interval_seconds'])

async def main():
    global log
    scraper = None
    try:
        config = load_config()
        log = get_logger("autotrader", config['system']['log_level'])
        log.info("Autotrader application starting...")
        
        scraper = P2PScraper(config)
        decision_engine = DecisionEngine(config)
        payment_oracle = PaymentOracle(config)

        await scraper.initialize(headless=True)
        if not await scraper.login():
            log.critical("Binance login failed. Please check credentials and 2FA. Shutting down.")
            raise SystemExit(1)
        
        await main_loop(config, scraper, decision_engine, payment_oracle)

    except SystemExit as e:
        if log: log.critical(f"SystemExit called with code {e.code}.")
        else: print(f"SystemExit called with code {e.code}.")
    except Exception:
        if log: log.critical("Application failed to start or crashed.", exc_info=True)
        else: print("FATAL: Application failed to start or crashed.")
    finally:
        if scraper:
            await scraper.shutdown()
        if log:
            log.info("Autotrader shutdown complete.")

if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    asyncio.run(main())
