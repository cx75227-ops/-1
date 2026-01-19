# 做市商策略模块
import time
import threading
from datetime import datetime

from ..order import OrderManager, OrderType, OrderSide
from ..data import DataHandler

class MarketMakerStrategy:
    """做市商策略类"""
    
    def __init__(self, data_handler, order_manager, symbol, config):
        """
        初始化做市商策略
        
        参数:
            data_handler: 数据处理器实例
            order_manager: 订单管理器实例
            symbol: 交易对
            config: 策略配置字典
        """
        self.data_handler = data_handler
        self.order_manager = order_manager
        self.symbol = symbol
        self.config = config
        
        # 策略状态
        self.running = False
        self.thread = None
        self.last_update_time = 0
        
        # 仓位管理
        self.position = 0.0  # 当前仓位
        self.average_price = 0.0  # 平均持仓价格
        
        # 策略参数
        self.spread = config.get('spread', 0.001)  # 买卖价差
        self.order_size = config.get('order_size', 0.001)  # 单笔订单大小
        self.min_order_size = config.get('min_order_size', 0.0001)  # 最小订单大小
        self.position_limit = config.get('position_limit', 0.05)  # 持仓限制
        self.max_position = config.get('max_position', 0.1)  # 最大持仓限额
        self.order_lifetime = config.get('order_lifetime', 60)  # 订单生命周期（秒）
        self.refresh_interval = config.get('refresh_interval', 1)  # 策略刷新间隔（秒）
        
        # 订单追踪
        self.active_buy_order = None
        self.active_sell_order = None
        
        # 注册数据更新回调
        self.data_handler.register_callback(self.on_data_update)
    
    def on_data_update(self, data):
        """数据更新回调函数"""
        if self.symbol in data:
            current_time = time.time()
            # 控制策略刷新频率
            if current_time - self.last_update_time >= self.refresh_interval:
                self.last_update_time = current_time
                self.update_strategy()
    
    def update_strategy(self):
        """更新策略状态，重新计算报价并调整订单"""
        if not self.running:
            return
        
        # 获取最新市场数据
        market_data = self.data_handler.get_data(self.symbol)
        if not market_data:
            return
        
        # 计算中间价
        mid_price = (market_data['bid'] + market_data['ask']) / 2
        
        # 计算买卖报价
        buy_price, sell_price = self._calculate_quotes(mid_price)
        
        # 调整订单大小（基于当前仓位）
        adjusted_buy_size, adjusted_sell_size = self._adjust_order_size()
        
        # 更新订单
        self._update_orders(buy_price, adjusted_buy_size, sell_price, adjusted_sell_size)
    
    def _calculate_quotes(self, mid_price):
        """
        计算买卖报价
        
        参数:
            mid_price: 中间价
            
        返回:
            (buy_price, sell_price): 买单和卖单价格
        """
        # 基于中间价和价差计算买卖价格
        half_spread = mid_price * self.spread / 2
        
        # 根据当前仓位调整价差（仓位越大，价差越大，控制风险）
        position_bias = abs(self.position) / self.max_position
        adjusted_half_spread = half_spread * (1 + position_bias)
        
        buy_price = mid_price - adjusted_half_spread
        sell_price = mid_price + adjusted_half_spread
        
        return buy_price, sell_price
    
    def _adjust_order_size(self):
        """
        基于当前仓位调整订单大小
        
        返回:
            (buy_size, sell_size): 调整后的买单和卖单大小
        """
        # 基本订单大小
        base_size = self.order_size
        
        # 根据仓位调整订单大小（限制单边过大仓位）
        if self.position > self.position_limit:
            # 多仓过大，减少买单大小，增加卖单大小
            buy_size = base_size * (1 - (self.position - self.position_limit) / (self.max_position - self.position_limit))
            sell_size = base_size * (1 + (self.position - self.position_limit) / (self.max_position - self.position_limit))
        elif self.position < -self.position_limit:
            # 空仓过大，增加买单大小，减少卖单大小
            buy_size = base_size * (1 + (self.position_limit + self.position) / (self.max_position - self.position_limit))
            sell_size = base_size * (1 - (self.position_limit + self.position) / (self.max_position - self.position_limit))
        else:
            # 仓位在合理范围内，使用基本订单大小
            buy_size = base_size
            sell_size = base_size
        
        # 确保订单大小不小于最小订单大小
        buy_size = max(buy_size, self.min_order_size)
        sell_size = max(sell_size, self.min_order_size)
        
        # 限制最大订单大小
        buy_size = min(buy_size, self.order_size * 2)
        sell_size = min(sell_size, self.order_size * 2)
        
        return buy_size, sell_size
    
    def _update_orders(self, buy_price, buy_size, sell_price, sell_size):
        """
        更新订单（创建、修改或取消）
        
        参数:
            buy_price: 买单价格
            buy_size: 买单大小
            sell_price: 卖单价格
            sell_size: 卖单大小
        """
        # 处理买单
        if buy_size >= self.min_order_size:
            if self.active_buy_order and self.active_buy_order.is_active():
                # 取消旧买单
                self.order_manager.cancel_order(self.active_buy_order.order_id)
            
            # 创建新买单
            self.active_buy_order = self.order_manager.create_order(
                symbol=self.symbol,
                side=OrderSide.BUY,
                order_type=OrderType.LIMIT,
                quantity=buy_size,
                price=buy_price
            )
        elif self.active_buy_order and self.active_buy_order.is_active():
            # 取消旧买单
            self.order_manager.cancel_order(self.active_buy_order.order_id)
            self.active_buy_order = None
        
        # 处理卖单
        if sell_size >= self.min_order_size:
            if self.active_sell_order and self.active_sell_order.is_active():
                # 取消旧卖单
                self.order_manager.cancel_order(self.active_sell_order.order_id)
            
            # 创建新卖单
            self.active_sell_order = self.order_manager.create_order(
                symbol=self.symbol,
                side=OrderSide.SELL,
                order_type=OrderType.LIMIT,
                quantity=sell_size,
                price=sell_price
            )
        elif self.active_sell_order and self.active_sell_order.is_active():
            # 取消旧卖单
            self.order_manager.cancel_order(self.active_sell_order.order_id)
            self.active_sell_order = None
    
    def update_position(self, order):
        """
        更新仓位信息（订单成交时调用）
        
        参数:
            order: 成交的订单对象
        """
        if order.symbol != self.symbol:
            return
        
        if order.side == OrderSide.BUY:
            # 买单成交，增加仓位
            new_position = self.position + order.filled_quantity
            if self.position == 0:
                # 新开仓
                self.average_price = order.average_price
            else:
                # 加仓，计算新的平均持仓价格
                total_value = self.position * self.average_price + order.filled_quantity * order.average_price
                self.average_price = total_value / new_position
            self.position = new_position
        else:  # SELL
            # 卖单成交，减少仓位
            new_position = self.position - order.filled_quantity
            if new_position == 0:
                # 平仓
                self.average_price = 0.0
            elif abs(new_position) < abs(self.position):
                # 部分平仓，平均持仓价格不变
                pass
            else:
                # 反向开仓
                self.average_price = order.average_price
            self.position = new_position
    
    def start(self):
        """启动策略"""
        if not self.running:
            self.running = True
            # 启动数据处理器（如果尚未启动）
            if not hasattr(self.data_handler, 'running') or not self.data_handler.running:
                self.data_handler.start()
            # 立即更新一次策略
            self.update_strategy()
    
    def stop(self):
        """停止策略"""
        if self.running:
            self.running = False
            # 取消所有活跃订单
            self.order_manager.cancel_all_orders(self.symbol)
            self.active_buy_order = None
            self.active_sell_order = None
    
    def reset(self):
        """重置策略状态"""
        # 停止策略
        self.stop()
        
        # 重置仓位
        self.position = 0.0
        self.average_price = 0.0
        
        # 重置订单追踪
        self.active_buy_order = None
        self.active_sell_order = None
    
    def get_status(self):
        """
        获取策略状态
        
        返回:
            策略状态字典
        """
        return {
            'symbol': self.symbol,
            'running': self.running,
            'position': self.position,
            'average_price': self.average_price,
            'active_buy_order': self.active_buy_order.order_id if self.active_buy_order else None,
            'active_sell_order': self.active_sell_order.order_id if self.active_sell_order else None,
            'last_update_time': datetime.fromtimestamp(self.last_update_time).strftime('%Y-%m-%d %H:%M:%S')
        }


class MultiSymbolMarketMaker:
    """多交易对做市商策略管理类"""
    
    def __init__(self, data_handler, order_manager, config):
        """
        初始化多交易对做市商
        
        参数:
            data_handler: 数据处理器实例
            order_manager: 订单管理器实例
            config: 配置字典
        """
        self.data_handler = data_handler
        self.order_manager = order_manager
        self.config = config
        
        # 策略字典，按交易对分组
        self.strategies = {}
        
        # 创建各个交易对的做市商策略
        for symbol in config.get('trading_pairs', []):
            strategy_config = config.get('strategy_params', {})
            self.strategies[symbol] = MarketMakerStrategy(
                data_handler=data_handler,
                order_manager=order_manager,
                symbol=symbol,
                config=strategy_config
            )
    
    def start(self):
        """启动所有交易对的做市商策略"""
        for strategy in self.strategies.values():
            strategy.start()
    
    def stop(self):
        """停止所有交易对的做市商策略"""
        for strategy in self.strategies.values():
            strategy.stop()
    
    def reset(self):
        """重置所有策略状态"""
        for strategy in self.strategies.values():
            strategy.reset()
    
    def update_position(self, order):
        """
        更新对应交易对的仓位信息
        
        参数:
            order: 成交的订单对象
        """
        if order.symbol in self.strategies:
            self.strategies[order.symbol].update_position(order)
    
    def get_status(self):
        """
        获取所有策略的状态
        
        返回:
            策略状态字典，按交易对分组
        """
        return {symbol: strategy.get_status() for symbol, strategy in self.strategies.items()}
    
    def get_strategy(self, symbol):
        """
        获取指定交易对的策略实例
        
        参数:
            symbol: 交易对
            
        返回:
            策略实例或None
        """
        return self.strategies.get(symbol)