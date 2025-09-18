from .logger import get_logger

log = get_logger(__name__)

class DecisionEngine:
    def __init__(self, config: dict):
        self.strategy = config['trading_strategy']
        self.min_trade_count = self.strategy['min_trade_count']
        self.min_completion_rate = self.strategy['min_completion_rate']
        self.usdt_sell_threshold = self.strategy['usdt_liquidity_threshold_sell']
        self.rsd_buy_threshold = self.strategy['rsd_liquidity_threshold_buy']
        self.profit_margin = self.strategy['target_profit_margin']

    def _filter_by_reputation(self, ads: list) -> list:
        """Filters ads based on advertiser's reputation."""
        return [
            ad for ad in ads
            if ad.get('trade_count', 0) >= self.min_trade_count
            and ad.get('completion_rate', 0.0) >= self.min_completion_rate
        ]

    def make_decision(self, market_data: dict, liquidity: dict) -> dict:
        log.info(f"Making decision with liquidity: {liquidity}")

        # Ads where OTHERS are selling USDT (we can buy)
        buy_opportunities = self._filter_by_reputation(market_data.get('buy_ads', []))
        # Ads where OTHERS are buying USDT (we can sell)
        sell_opportunities = self._filter_by_reputation(market_data.get('sell_ads', []))

        best_price_to_buy_at = min(ad['price'] for ad in buy_opportunities) if buy_opportunities else float('inf')
        best_price_to_sell_at = max(ad['price'] for ad in sell_opportunities) if sell_opportunities else 0

        log.info(f"Market view: Best buy price = {best_price_to_buy_at}, Best sell price = {best_price_to_sell_at}")

        # Opportunity to SELL our USDT
        if liquidity.get('USDT', 0) >= self.usdt_sell_threshold and best_price_to_sell_at > 0:
            # We want to post an ad to sell our USDT. Our price should be competitive.
            # A good price is slightly below the lowest price someone else is selling at.
            our_sell_price = best_price_to_buy_at * (1 - self.profit_margin)
            if our_sell_price > best_price_to_sell_at: # Ensure our price is profitable vs what others buy at
                log.info(f"Profitable opportunity to SELL USDT. Target price: {our_sell_price:.2f}")
                return {
                    'action': 'POST_AD', 'type': 'SELL', 'crypto': 'USDT', 'fiat': 'RSD',
                    'price': round(our_sell_price, 2),
                    'amount': liquidity['USDT'] * 0.5, # Sell 50% of available USDT
                }

        # Opportunity to BUY more USDT
        if liquidity.get('RSD', 0) >= self.rsd_buy_threshold and best_price_to_buy_at != float('inf'):
            # We want to post an ad to buy USDT. Our price should be competitive.
            # A good price is slightly above the highest price someone else is buying at.
            our_buy_price = best_price_to_sell_at * (1 + self.profit_margin)
            if our_buy_price < best_price_to_buy_at: # Ensure our price is profitable vs what others sell at
                log.info(f"Profitable opportunity to BUY USDT. Target price: {our_buy_price:.2f}")
                return {
                    'action': 'POST_AD', 'type': 'BUY', 'crypto': 'USDT', 'fiat': 'RSD',
                    'price': round(our_buy_price, 2),
                    'amount': (liquidity['RSD'] * 0.5) / our_buy_price, # Use 50% of RSD
                }

        log.info("Decision: WAIT. No immediate profitable opportunities or insufficient liquidity.")
        return {'action': 'WAIT'}
