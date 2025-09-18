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
        
        # Payment method preferences for the Contra Loop
        self.preferred_buy_methods = self.strategy.get('preferred_payment_methods', {}).get('buy', [])
        self.preferred_sell_methods = self.strategy.get('preferred_payment_methods', {}).get('sell', [])

    def _filter_by_reputation(self, ads: list) -> list:
        """Filters ads based on advertiser's reputation."""
        return [
            ad for ad in ads
            if ad.get('trade_count', 0) >= self.min_trade_count
            and ad.get('completion_rate', 0.0) >= self.min_completion_rate
        ]
        
    def _filter_by_payment_method(self, ads: list, preferred_methods: list) -> list:
        """Filters ads by preferred payment methods."""
        if not preferred_methods:
            return ads
            
        filtered_ads = []
        for ad in ads:
            ad_methods = ad.get('payment_methods', [])
            # Check if any of the ad's payment methods match our preferred methods
            if any(method in preferred_methods for method in ad_methods):
                filtered_ads.append(ad)
                
        return filtered_ads
        
    def _select_best_contra_loop_opportunity(self, buy_ads: list, sell_ads: list) -> dict:
        """
        Identifies the best Contra Loop opportunity.
        This is the core of our arbitrage strategy.
        """
        if not buy_ads or not sell_ads:
            return None
            
        best_opportunity = None
        best_profit = 0
        
        for buy_ad in buy_ads:
            buy_price = buy_ad['price']  # Price in RSD per USDT
            
            for sell_ad in sell_ads:
                sell_price = sell_ad['price']  # Price in RSD per USDT
                
                # Calculate potential profit (buying low, selling high)
                if buy_price < sell_price:
                    # How much USDT we can buy with the buy_ad
                    potential_profit = sell_price - buy_price
                    
                    if potential_profit > best_profit:
                        best_profit = potential_profit
                        best_opportunity = {
                            'buy_ad': buy_ad,
                            'sell_ad': sell_ad,
                            'profit_per_usdt': potential_profit,
                            'profit_percentage': (potential_profit / buy_price) * 100
                        }
        
        return best_opportunity

    def make_decision(self, market_data: dict, liquidity: dict) -> dict:
        """
        Makes a trading decision based on market data and current liquidity.
        
        For the Contra Loop strategy:
        1. Buy USDT with RSD at a low price (using bank transfers)
        2. Sell USDT for a higher price to someone with Payoneer
        """
        log.info(f"Making decision with liquidity: {liquidity}")

        # Filter by reputation first
        buy_opportunities = self._filter_by_reputation(market_data.get('buy_ads', []))
        sell_opportunities = self._filter_by_reputation(market_data.get('sell_ads', []))
        
        # Then filter by preferred payment methods
        buy_opportunities = self._filter_by_payment_method(buy_opportunities, self.preferred_buy_methods)
        sell_opportunities = self._filter_by_payment_method(sell_opportunities, self.preferred_sell_methods)
        
        log.info(f"After filtering: {len(buy_opportunities)} buy opportunities, {len(sell_opportunities)} sell opportunities")
        
        # Check for Contra Loop opportunities
        contra_opportunity = self._select_best_contra_loop_opportunity(buy_opportunities, sell_opportunities)
        
        if contra_opportunity and contra_opportunity['profit_percentage'] >= self.profit_margin * 100:
            log.info(f"Found Contra Loop opportunity with {contra_opportunity['profit_percentage']:.2f}% profit")
            
            # Determine which side to act on based on liquidity
            if liquidity.get('RSD', 0) >= self.rsd_buy_threshold:
                # We have enough RSD to buy USDT
                buy_ad = contra_opportunity['buy_ad']
                log.info(f"Decision: BUY USDT at {buy_ad['price']} RSD from {buy_ad['user_name']}")
                return {
                    'action': 'POST_AD',
                    'type': 'BUY',  # We are buying USDT
                    'crypto': 'USDT',
                    'fiat': 'RSD',
                    'price': round(buy_ad['price'] * (1 + self.profit_margin), 2),  # Slightly better than the competitor
                    'amount': min(liquidity['RSD'] * 0.5 / buy_ad['price'], buy_ad['available_amount']),  # 50% of our RSD or what's available
                    'payment_methods': self.preferred_buy_methods
                }
            
            if liquidity.get('USDT', 0) >= self.usdt_sell_threshold:
                # We have enough USDT to sell
                sell_ad = contra_opportunity['sell_ad']
                log.info(f"Decision: SELL USDT at {sell_ad['price']} RSD to {sell_ad['user_name']}")
                return {
                    'action': 'POST_AD',
                    'type': 'SELL',  # We are selling USDT
                    'crypto': 'USDT',
                    'fiat': 'RSD',
                    'price': round(sell_ad['price'] * (1 - self.profit_margin), 2),  # Slightly better than the competitor
                    'amount': min(liquidity['USDT'] * 0.5, sell_ad['available_amount']),  # 50% of our USDT or what's available
                    'payment_methods': self.preferred_sell_methods
                }
        
        # Default behavior if no Contra Loop opportunity
        best_price_to_buy_at = min([ad['price'] for ad in buy_opportunities]) if buy_opportunities else float('inf')
        best_price_to_sell_at = max([ad['price'] for ad in sell_opportunities]) if sell_opportunities else 0

        log.info(f"Market view: Best buy price = {best_price_to_buy_at}, Best sell price = {best_price_to_sell_at}")

        # Opportunity to SELL our USDT
        if liquidity.get('USDT', 0) >= self.usdt_sell_threshold and best_price_to_sell_at > 0:
            # We want to post an ad to sell our USDT. Our price should be competitive.
            # A good price is slightly below the lowest price someone else is selling at.
            our_sell_price = best_price_to_buy_at * (1 - self.profit_margin)
            if our_sell_price > best_price_to_sell_at:  # Ensure our price is profitable vs what others buy at
                log.info(f"Profitable opportunity to SELL USDT. Target price: {our_sell_price:.2f}")
                return {
                    'action': 'POST_AD', 
                    'type': 'SELL', 
                    'crypto': 'USDT', 
                    'fiat': 'RSD',
                    'price': round(our_sell_price, 2),
                    'amount': liquidity['USDT'] * 0.5,  # Sell 50% of available USDT
                    'payment_methods': self.preferred_sell_methods
                }

        # Opportunity to BUY more USDT
        if liquidity.get('RSD', 0) >= self.rsd_buy_threshold and best_price_to_buy_at != float('inf'):
            # We want to post an ad to buy USDT. Our price should be competitive.
            # A good price is slightly above the highest price someone else is buying at.
            our_buy_price = best_price_to_sell_at * (1 + self.profit_margin)
            if our_buy_price < best_price_to_buy_at:  # Ensure our price is profitable vs what others sell at
                log.info(f"Profitable opportunity to BUY USDT. Target price: {our_buy_price:.2f}")
                return {
                    'action': 'POST_AD', 
                    'type': 'BUY', 
                    'crypto': 'USDT', 
                    'fiat': 'RSD',
                    'price': round(our_buy_price, 2),
                    'amount': (liquidity['RSD'] * 0.5) / our_buy_price,  # Use 50% of RSD
                    'payment_methods': self.preferred_buy_methods
                }

        log.info("Decision: WAIT. No immediate profitable opportunities or insufficient liquidity.")
        return {'action': 'WAIT'}
