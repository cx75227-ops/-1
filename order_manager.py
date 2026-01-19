# 订单管理模块
import uuid
import time
from enum import Enum
from datetime import datetime

class OrderStatus(Enum):
    """订单状态枚举"""
    PENDING = "pending"  # 挂单中
    FILLED = "filled"  # 完全成交
    PARTIALLY_FILLED = "partially_filled"  # 部分成交
    CANCELLED = "cancelled"  # 已取消
    EXPIRED = "expired"  # 已过期
    REJECTED = "rejected"  # 已拒绝


class OrderType(Enum):
    """订单类型枚举"""
    LIMIT = "limit"  # 限价单
    MARKET = "market"  # 市价单
    STOP_LIMIT = "stop_limit"  # 止损限价单
    STOP_MARKET = "stop_market"  # 止损市价单


class OrderSide(Enum):
    """订单方向枚举"""
    BUY = "buy"  # 买单
    SELL = "sell"  # 卖单


class Order:
    """订单类"""
    
    def __init__(self, symbol, side, order_type, quantity, price=None, 
                 time_in_force="GTC", client_order_id=None):
        """
        初始化订单
        
        参数:
            symbol: 交易对
            side: 订单方向 (BUY/SELL)
            order_type: 订单类型 (LIMIT/MARKET/STOP_LIMIT/STOP_MARKET)
            quantity: 订单数量
            price: 订单价格（市价单不需要）
            time_in_force: 订单有效期 (GTC/IOC/FOK)
            client_order_id: 客户端订单ID
        """
        self.order_id = str(uuid.uuid4())  # 系统生成的唯一订单ID
        self.client_order_id = client_order_id or str(uuid.uuid4())
        self.symbol = symbol
        self.side = side
        self.type = order_type
        self.quantity = quantity
        self.price = price
        self.time_in_force = time_in_force
        self.status = OrderStatus.PENDING
        self.filled_quantity = 0.0
        self.remaining_quantity = quantity
        self.cumulative_quote_quantity = 0.0  # 累计成交金额
        self.average_price = 0.0  # 平均成交价格
        self.created_at = datetime.now()
        self.updated_at = datetime.now()
        self.expired_at = None
        self.fee = 0.0  # 交易手续费
    
    def __str__(self):
        """订单字符串表示"""
        return f"Order({self.order_id}, {self.symbol}, {self.side.value}, {self.type.value}, " \
               f"Qty: {self.quantity:.8f}, Price: {self.price:.2f}, " \
               f"Status: {self.status.value}, Filled: {self.filled_quantity:.8f})"
    
    def fill(self, quantity, price):
        """
        成交订单（部分或全部）
        
        参数:
            quantity: 成交数量
            price: 成交价格
            
        返回:
            实际成交数量
        """
        # 计算实际成交数量（不超过剩余数量）
        fill_quantity = min(quantity, self.remaining_quantity)
        
        if fill_quantity <= 0:
            return 0.0
        
        # 更新订单状态
        self.filled_quantity += fill_quantity
        self.remaining_quantity -= fill_quantity
        self.cumulative_quote_quantity += fill_quantity * price
        
        # 计算平均成交价格
        self.average_price = self.cumulative_quote_quantity / self.filled_quantity
        
        # 更新订单状态
        if self.remaining_quantity <= 0:
            self.status = OrderStatus.FILLED
        else:
            self.status = OrderStatus.PARTIALLY_FILLED
        
        self.updated_at = datetime.now()
        
        return fill_quantity
    
    def cancel(self):
        """取消订单"""
        if self.status in [OrderStatus.PENDING, OrderStatus.PARTIALLY_FILLED]:
            self.status = OrderStatus.CANCELLED
            self.updated_at = datetime.now()
            return True
        return False
    
    def expire(self):
        """订单过期"""
        if self.status in [OrderStatus.PENDING, OrderStatus.PARTIALLY_FILLED]:
            self.status = OrderStatus.EXPIRED
            self.updated_at = datetime.now()
            return True
        return False
    
    def is_active(self):
        """检查订单是否处于活跃状态"""
        return self.status in [OrderStatus.PENDING, OrderStatus.PARTIALLY_FILLED]


class OrderManager:
    """订单管理器"""
    
    def __init__(self, fee_rate=0.0001):
        """
        初始化订单管理器
        
        参数:
            fee_rate: 交易手续费率
        """
        self.orders = {}  # 订单字典，key为order_id
        self.active_orders = {}  # 活跃订单字典，按交易对分组
        self.fee_rate = fee_rate
        self.order_book = {}
        self.callbacks = []  # 回调函数列表，用于通知订单状态变化
    
    def register_callback(self, callback):
        """
        注册回调函数
        
        参数:
            callback: 回调函数
        """
        if callback not in self.callbacks:
            self.callbacks.append(callback)
    
    def unregister_callback(self, callback):
        """
        注销回调函数
        
        参数:
            callback: 回调函数
        """
        if callback in self.callbacks:
            self.callbacks.remove(callback)
    
    def _notify_callbacks(self, order):
        """
        通知所有注册的回调函数
        
        参数:
            order: 订单对象
        """
        for callback in self.callbacks:
            try:
                callback(order)
            except Exception as e:
                print(f"回调函数执行失败: {e}")
        
    def create_order(self, symbol, side, order_type, quantity, price=None, 
                     time_in_force="GTC", client_order_id=None):
        """
        创建新订单
        
        参数:
            symbol: 交易对
            side: 订单方向
            order_type: 订单类型
            quantity: 订单数量
            price: 订单价格
            time_in_force: 订单有效期
            client_order_id: 客户端订单ID
            
        返回:
            创建的订单对象
        """
        # 创建订单对象
        order = Order(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            time_in_force=time_in_force,
            client_order_id=client_order_id
        )
        
        # 保存订单
        self.orders[order.order_id] = order
        
        # 更新活跃订单
        if symbol not in self.active_orders:
            self.active_orders[symbol] = []
        self.active_orders[symbol].append(order)
        
        # 添加到订单簿
        self._add_to_order_book(order)
        
        return order
    
    def get_order(self, order_id):
        """
        根据订单ID获取订单
        
        参数:
            order_id: 订单ID
            
        返回:
            订单对象或None
        """
        return self.orders.get(order_id)
    
    def get_orders_by_symbol(self, symbol):
        """
        根据交易对获取所有订单
        
        参数:
            symbol: 交易对
            
        返回:
            订单列表
        """
        return [order for order in self.orders.values() if order.symbol == symbol]
    
    def get_active_orders(self, symbol=None):
        """
        获取活跃订单
        
        参数:
            symbol: 交易对（可选，默认获取所有交易对的活跃订单）
            
        返回:
            活跃订单列表
        """
        if symbol:
            return [order for order in self.active_orders.get(symbol, []) if order.is_active()]
        else:
            return [order for orders in self.active_orders.values() for order in orders if order.is_active()]
    
    def cancel_order(self, order_id):
        """
        取消订单
        
        参数:
            order_id: 订单ID
            
        返回:
            是否成功取消
        """
        order = self.get_order(order_id)
        if not order:
            return False
        
        # 从订单簿中移除
        self._remove_from_order_book(order)
        
        # 从活跃订单中移除
        if order.symbol in self.active_orders:
            self.active_orders[order.symbol] = [o for o in self.active_orders[order.symbol] \
                                               if o.order_id != order_id]
        
        return order.cancel()
    
    def cancel_all_orders(self, symbol=None):
        """
        取消所有订单
        
        参数:
            symbol: 交易对（可选，默认取消所有交易对的订单）
            
        返回:
            取消的订单数量
        """
        if symbol:
            orders_to_cancel = [order for order in self.orders.values() \
                               if order.symbol == symbol and order.is_active()]
        else:
            orders_to_cancel = [order for order in self.orders.values() if order.is_active()]
        
        cancelled_count = 0
        for order in orders_to_cancel:
            if self.cancel_order(order.order_id):
                cancelled_count += 1
        
        return cancelled_count
    
    def process_order_book_update(self, symbol, bids, asks):
        """
        处理订单簿更新
        
        参数:
            symbol: 交易对
            bids: 买单列表 [(price, quantity), ...]
            asks: 卖单列表 [(price, quantity), ...]
        """
        # 更新内部订单簿
        self.order_book[symbol] = {
            "bids": sorted(bids, key=lambda x: x[0], reverse=True),
            "asks": sorted(asks, key=lambda x: x[0])
        }
    
    def get_order_book(self, symbol, depth=10):
        """
        获取订单簿
        
        参数:
            symbol: 交易对
            depth: 深度（获取前N个订单）
            
        返回:
            订单簿数据 {"bids": [...], "asks": [...]} 或 None
        """
        order_book = self.order_book.get(symbol)
        if not order_book:
            return None
        
        return {
            "bids": order_book["bids"][:depth],
            "asks": order_book["asks"][:depth]
        }
    
    def _add_to_order_book(self, order):
        """
        将订单添加到订单簿
        
        参数:
            order: 订单对象
        """
        if order.type != OrderType.LIMIT or not order.price:
            return
        
        symbol = order.symbol
        if symbol not in self.order_book:
            self.order_book[symbol] = {"bids": [], "asks": []}
        
        order_book = self.order_book[symbol]
        order_entry = (order.price, order.quantity, order.order_id)
        
        if order.side == OrderSide.BUY:
            order_book["bids"].append(order_entry)
            order_book["bids"].sort(key=lambda x: x[0], reverse=True)  # 买单按价格降序
        else:
            order_book["asks"].append(order_entry)
            order_book["asks"].sort(key=lambda x: x[0])  # 卖单按价格升序
    
    def _remove_from_order_book(self, order):
        """
        从订单簿中移除订单
        
        参数:
            order: 订单对象
        """
        if order.type != OrderType.LIMIT or not order.price:
            return
        
        symbol = order.symbol
        if symbol not in self.order_book:
            return
        
        order_book = self.order_book[symbol]
        
        if order.side == OrderSide.BUY:
            order_book["bids"] = [entry for entry in order_book["bids"] \
                                 if entry[2] != order.order_id]
        else:
            order_book["asks"] = [entry for entry in order_book["asks"] \
                                 if entry[2] != order.order_id]
    
    def simulate_order_fill(self, order, market_price):
        """
        模拟订单成交（用于回测或模拟环境）
        
        参数:
            order: 订单对象
            market_price: 当前市场价格
            
        返回:
            是否成交
        """
        if not order.is_active():
            return False
        
        # 判断是否成交
        if order.side == OrderSide.BUY:
            if order.type == OrderType.MARKET or order.price >= market_price:
                filled = order.fill(order.remaining_quantity, market_price)
                if filled > 0:
                    self._notify_callbacks(order)  # 订单成交后通知回调函数
                return filled > 0
        else:  # SELL
            if order.type == OrderType.MARKET or order.price <= market_price:
                filled = order.fill(order.remaining_quantity, market_price)
                if filled > 0:
                    self._notify_callbacks(order)  # 订单成交后通知回调函数
                return filled > 0
        
        return False
    
    def update_expired_orders(self):
        """
        更新过期订单
        
        返回:
            过期的订单数量
        """
        expired_count = 0
        now = datetime.now()
        
        for order in self.orders.values():
            if order.is_active() and order.expired_at and order.expired_at <= now:
                self._remove_from_order_book(order)
                if order.symbol in self.active_orders:
                    self.active_orders[order.symbol] = [o for o in self.active_orders[order.symbol] \
                                                       if o.order_id != order.order_id]
                order.expire()
                expired_count += 1
        
        return expired_count