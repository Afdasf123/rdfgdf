# GSWE Crypto Arbitrage Autotrader

This project implements an automated trading system for the "Contra Loop" crypto arbitrage strategy, enabling profitable business operations between Payoneer funds and local Serbian currency (RSD).

## Core Strategy

The "Contra Loop" strategy works by:

1. Buying USDT with RSD via Binance P2P at competitive rates
2. Selling that USDT to international freelancers in exchange for Payoneer funds
3. Operating this as a legitimate business with proper documentation

## Project Structure

- `config/` - Configuration files
  - `config.yml` - Main application configuration (Binance credentials, IMAP settings, etc.)
  - `bank_profiles.json` - Banking information for payment detection
- `modules/` - Core functionality
  - `config_loader.py` - Loads and validates configuration
  - `logger.py` - Logging setup
  - `scraper.py` - Handles browsing and scraping P2P marketplaces
  - `decision_engine.py` - Makes trading decisions based on market data
  - `payment_oracle.py` - Detects incoming payments via email
- `main.py` - Application entry point

## Setup Instructions

1. Clone this repository
2. Install dependencies: `pip install -r requirements.txt`
3. Copy `config.yml.example` to `config.yml` and fill in your credentials
4. Run the application: `python main.py`

## Business Context

This application is designed to support a legitimate business operation as a "preduzetnik" (Serbian entrepreneur). It facilitates:

- Finding the best P2P market rates
- Automating ad posting on Binance P2P
- Detecting incoming payments
- Managing trade liquidity

## Legal Considerations

When using this software, ensure:

1. Your business is properly registered
2. All transactions are documented with invoices
3. You maintain clear records for tax and banking authorities
4. You follow all applicable regulations in your jurisdiction

## License

This project is for educational purposes only. Use at your own risk.
