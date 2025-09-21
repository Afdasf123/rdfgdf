import asyncio
import pprint
from modules.config_loader import load_config
from modules.payment_oracle import PaymentOracle
from modules.logger import get_logger

# This test script is designed to run ONLY the Payment Oracle module.
# It allows you to debug your IMAP connection and payment parsing regex
# without running the full bot.

async def main():
    """
    Initializes the Payment Oracle and attempts to parse a test email.
    """
    log = get_logger("OracleTest")
    try:
        config = load_config()
    except SystemExit:
        log.critical("Configuration failed to load. Aborting test.")
        return

    # --- IMPORTANT PRE-TEST SETUP ---
    log.warning("This test assumes you have a recent, UNREAD test email in your oracle inbox.")
    log.warning("The email should match the format of a real bank payment alert.")
    log.warning("Press Ctrl+C to abort if you have not set up the test email.")
    await asyncio.sleep(5)

    oracle = PaymentOracle(config, log)

    try:
        log.info("--- STEP 1: TESTING PAYMENT CHECK ---")
        confirmed_payments = await oracle.check_for_new_payments()

        if confirmed_payments:
            log.info("--- PARSE SUCCESSFUL ---")
            log.info(f"Successfully parsed {len(confirmed_payments)} payment(s). Data:")
            pprint.pprint(confirmed_payments)
            log.info("Check the data above. If it is incorrect, you MUST refine the 'payment_regex' in your config/config.yml.")
        else:
            log.error("--- PARSE FAILED ---")
            log.error("The oracle found no new payments or failed to parse them.")
            log.error("Troubleshooting steps:")
            log.error("1. Ensure your IMAP credentials in config.yml are correct.")
            log.error("2. Ensure you have an UNREAD email from your bank's sender address.")
            log.error("3. Ensure the 'sender_whitelist' in config.yml includes your bank's email.")
            log.error("4. Most likely: The 'payment_regex' in config.yml does NOT match your bank's email format.")

    except Exception as e:
        log.critical(f"An unexpected error occurred during the test: {e}", exc_info=True)

if __name__ == "__main__":
    asyncio.run(main())
