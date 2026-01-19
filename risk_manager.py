# 风险管理模块
import time
import threading
import logging
from collections import deque

logger = logging.getLogger(__name__)

class RiskManager:
    """风险管理类"""
    
    def __init__(self, config):
        """
        初始化风险管理模块
        
        参数:
            config: 风险配置字典
        """
        self.config = config
        
        # 风险指标配置
        self.position_limit = config.get('position_limit', 0.05)  # 单品种仓位限制
        self.total_position_limit = config.get('total_position_limit', 0.1)  # 总仓位限制
        self.order_size_limit = config.get('order_size_limit', 0.01)  # 单笔订单大小限制
        self.price_change_limit = config.get('price_change_limit', 0.05)  # 价格波动限制（百分比）
        self.order_rate_limit = config.get('order_rate_limit', 10)  # 订单频率限制（每秒）
        self.cancel_rate_limit = config.get('cancel_rate_limit', 5)  # 撤单频率限制（每秒）
        
        # 风险指标计数器
        self.order_timestamps = deque(maxlen=100)  # 最近订单时间戳
        self.cancel_timestamps = deque(maxlen=100)  # 最近撤单时间戳
        
        # 价格历史
        self.price_history = {}
        self.price_history_window = config.get('price_history_window', 100)  # 价格历史窗口大小
        
        # 风控事件
        self.risk_events = deque(maxlen=100)  # 最近风控事件
        
        # 策略实例引用
        self.strategies = {}
        
        # 全局风控状态
        self.global_stop = False
        self.last_risk_check = 0
        self.risk_check_interval = config.get('risk_check_interval', 1)  # 风控检查间隔（秒）
    
    def register_strategy(self, symbol, strategy):
        """
        注册策略实例
        
        参数:
            symbol: 交易对
            strategy: 策略实例
        """
        self.strategies[symbol] = strategy
        # 初始化价格历史
        self.price_history[symbol] = deque(maxlen=self.price_history_window)
    
    def update_price(self, symbol, price):
        """
        更新价格历史
        
        参数:
            symbol: 交易对
            price: 最新价格
        """
        if symbol not in self.price_history:
            self.price_history[symbol] = deque(maxlen=self.price_history_window)
        self.price_history[symbol].append((time.time(), price))
    
    def check_order_risk(self, order):
        """
        检查订单风险
        
        参数:
            order: 订单对象
            
        返回:
            (is_allowed, reason): (是否允许下单, 拒绝原因)
        """
        if self.global_stop:
            return False, "全局风控停止"
        
        # 检查单笔订单大小
        if order.quantity > self.order_size_limit:
            return False, f"订单大小超过限制: {order.quantity} > {self.order_size_limit}"
        
        # 检查订单频率
        current_time = time.time()
        self.order_timestamps.append(current_time)
        # 统计最近1秒的订单数
        recent_orders = sum(1 for ts in self.order_timestamps if current_time - ts < 1)
        if recent_orders > self.order_rate_limit:
            return False, f"订单频率超过限制: {recent_orders} > {self.order_rate_limit} 单/秒"
        
        # 检查仓位风险
        if order.symbol in self.strategies:
            strategy = self.strategies[order.symbol]
            # 计算下单后的预估仓位
            if order.side == 'BUY':
                estimated_position = strategy.position + order.quantity
            else:  # SELL
                estimated_position = strategy.position - order.quantity
            
            # 检查单品种仓位限制
            if abs(estimated_position) > self.position_limit:
                return False, f"预估仓位超过限制: {abs(estimated_position)} > {self.position_limit}"
            
            # 检查总仓位限制
            total_position = self._calculate_total_position(estimated_position, order.symbol)
            if abs(total_position) > self.total_position_limit:
                return False, f"预估总仓位超过限制: {abs(total_position)} > {self.total_position_limit}"
        
        # 检查价格风险
        price_risk_ok, reason = self._check_price_risk(order.symbol, order.price)
        if not price_risk_ok:
            return False, reason
        
        return True, "允许下单"
    
    def check_cancel_risk(self, symbol):
        """
        检查撤单风险
        
        参数:
            symbol: 交易对
            
        返回:
            (is_allowed, reason): (是否允许撤单, 拒绝原因)
        """
        if self.global_stop:
            return False, "全局风控停止"
        
        # 检查撤单频率
        current_time = time.time()
        self.cancel_timestamps.append(current_time)
        # 统计最近1秒的撤单数
        recent_cancels = sum(1 for ts in self.cancel_timestamps if current_time - ts < 1)
        if recent_cancels > self.cancel_rate_limit:
            return False, f"撤单频率超过限制: {recent_cancels} > {self.cancel_rate_limit} 单/秒"
        
        return True, "允许撤单"
    
    def _check_price_risk(self, symbol, order_price):
        """
        检查价格风险
        
        参数:
            symbol: 交易对
            order_price: 订单价格
            
        返回:
            (is_allowed, reason): (是否允许, 原因)
        """
        if symbol not in self.price_history or len(self.price_history[symbol]) < 2:
            return True, "价格历史不足，跳过检查"
        
        # 获取最近价格
        recent_prices = [price for _, price in self.price_history[symbol]]
        current_price = recent_prices[-1]
        
        # 计算价格偏差
        price_deviation = abs(order_price - current_price) / current_price
        if price_deviation > self.price_change_limit:
            return False, f"订单价格偏离市场价格过大: {price_deviation:.2%} > {self.price_change_limit:.2%}"
        
        # 检查价格波动
        if len(recent_prices) >= 10:
            price_change = abs(recent_prices[-1] - recent_prices[0]) / recent_prices[0]
            if price_change > self.price_change_limit * 2:
                return False, f"市场价格波动过大: {price_change:.2%} > {self.price_change_limit * 2:.2%}"
        
        return True, "价格风险检查通过"
    
    def _calculate_total_position(self, estimated_position, symbol):
        """
        计算总仓位
        
        参数:
            estimated_position: 预估仓位（针对指定交易对）
            symbol: 交易对
            
        返回:
            总仓位
        """
        total_position = estimated_position
        for sym, strategy in self.strategies.items():
            if sym != symbol:
                total_position += strategy.position
        return total_position
    
    def update_risk_status(self):
        """
        更新风控状态，执行定期风控检查
        """
        current_time = time.time()
        if current_time - self.last_risk_check < self.risk_check_interval:
            return
        
        self.last_risk_check = current_time
        
        # 检查总仓位
        total_position = sum(strategy.position for strategy in self.strategies.values())
        if abs(total_position) > self.total_position_limit:
            self._trigger_risk_event("total_position_exceeded", f"总仓位超过限制: {abs(total_position)} > {self.total_position_limit}")
            # 执行风控措施
            self._execute_risk_control("total_position_exceeded", total_position=total_position)
        
        # 检查单个策略仓位
        for symbol, strategy in self.strategies.items():
            position = strategy.position
            if abs(position) > self.position_limit:
                self._trigger_risk_event("position_exceeded", 
                                        f"{symbol}仓位超过限制: {abs(position)} > {self.position_limit}", 
                                        symbol=symbol)
                # 执行风控措施
                self._execute_risk_control("position_exceeded", symbol=symbol, position=position)
        
        # 检查价格波动
        for symbol, price_deque in self.price_history.items():
            if len(price_deque) < 10:
                continue
            
            recent_prices = [price for _, price in price_deque]
            price_change = abs(recent_prices[-1] - recent_prices[0]) / recent_prices[0]
            if price_change > self.price_change_limit * 2:
                self._trigger_risk_event("price_volatility_exceeded", 
                                        f"{symbol}价格波动过大: {price_change:.2%} > {self.price_change_limit * 2:.2%}", 
                                        symbol=symbol, 
                                        price_change=price_change)
                # 执行风控措施
                self._execute_risk_control("price_volatility_exceeded", symbol=symbol, price_change=price_change)
    
    def _trigger_risk_event(self, event_type, message, **kwargs):
        """
        触发风控事件
        
        参数:
            event_type: 事件类型
            message: 事件消息
            kwargs: 额外参数
        """
        event = {
            'timestamp': time.time(),
            'event_type': event_type,
            'message': message,
            'details': kwargs
        }
        self.risk_events.append(event)
        logger.warning(f"风控事件: {event_type} - {message}")
    
    def _execute_risk_control(self, event_type, **kwargs):
        """
        执行风险控制措施
        
        参数:
            event_type: 事件类型
            kwargs: 额外参数
        """
        if event_type == "total_position_exceeded":
            # 总仓位超过限制 - 停止所有策略
            self.stop_all_strategies()
            self.global_stop = True
        elif event_type == "position_exceeded":
            # 单个策略仓位超过限制 - 停止该策略并平仓
            symbol = kwargs.get('symbol')
            if symbol and symbol in self.strategies:
                strategy = self.strategies[symbol]
                # 停止策略
                strategy.stop()
                # 记录事件
                self._trigger_risk_event("strategy_stopped", f"{symbol}策略因仓位超限被停止", symbol=symbol)
        elif event_type == "price_volatility_exceeded":
            # 价格波动过大 - 调整策略参数或暂停策略
            symbol = kwargs.get('symbol')
            if symbol and symbol in self.strategies:
                strategy = self.strategies[symbol]
                # 增加策略价差，降低风险
                original_spread = strategy.spread
                new_spread = original_spread * 1.5  # 增加50%的价差
                strategy.spread = new_spread
                # 记录事件
                self._trigger_risk_event("strategy_adjusted", 
                                        f"{symbol}策略因价格波动过大调整价差: {original_spread:.6f} -> {new_spread:.6f}", 
                                        symbol=symbol)
    
    def stop_all_strategies(self):
        """
        停止所有策略
        """
        for symbol, strategy in self.strategies.items():
            strategy.stop()
            self._trigger_risk_event("strategy_stopped", f"{symbol}策略因全局风控被停止", symbol=symbol)
    
    def resume_all_strategies(self):
        """
        恢复所有策略
        """
        self.global_stop = False
        for symbol, strategy in self.strategies.items():
            strategy.start()
            self._trigger_risk_event("strategy_resumed", f"{symbol}策略因全局风控恢复", symbol=symbol)
    
    def add_risk_event(self, event_type, message, **kwargs):
        """
        添加风控事件
        
        参数:
            event_type: 事件类型
            message: 事件消息
            kwargs: 额外参数
        """
        self._trigger_risk_event(event_type, message, **kwargs)
    
    def get_risk_status(self):
        """
        获取风控状态
        
        返回:
            风控状态字典
        """
        # 计算订单频率
        current_time = time.time()
        order_rate = sum(1 for ts in self.order_timestamps if current_time - ts < 1)
        cancel_rate = sum(1 for ts in self.cancel_timestamps if current_time - ts < 1)
        
        # 计算总仓位
        total_position = sum(strategy.position for strategy in self.strategies.values())
        
        return {
            'global_stop': self.global_stop,
            'total_position': total_position,
            'order_rate': order_rate,
            'cancel_rate': cancel_rate,
            'position_limit': self.position_limit,
            'total_position_limit': self.total_position_limit,
            'order_rate_limit': self.order_rate_limit,
            'cancel_rate_limit': self.cancel_rate_limit,
            'risk_events': list(self.risk_events),
            'last_risk_check': self.last_risk_check
        }
    
    def reset(self):
        """
        重置风控状态
        """
        self.global_stop = False
        self.order_timestamps.clear()
        self.cancel_timestamps.clear()
        self.risk_events.clear()
        for symbol in self.price_history:
            self.price_history[symbol].clear()