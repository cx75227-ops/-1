# 市场数据处理模块
import time
import threading
import random
from abc import ABC, abstractmethod
from datetime import datetime

class DataHandler(ABC):
    """市场数据处理器抽象基类"""
    
    def __init__(self, trading_pairs, update_interval=0.1):
        """
        初始化数据处理器
        
        参数:
            trading_pairs: 交易对列表
            update_interval: 数据更新间隔（秒）
        """
        self.trading_pairs = trading_pairs
        self.update_interval = update_interval
        self.data = {pair: self._initialize_data(pair) for pair in trading_pairs}
        self.callbacks = []
        self.running = False
        self.thread = None
    
    def _initialize_data(self, pair):
        """初始化交易对数据结构"""
        return {
            'timestamp': datetime.now(),
            'bid': 0.0,
            'ask': 0.0,
            'last': 0.0,
            'high': 0.0,
            'low': 0.0,
            'volume': 0.0,
            'open': 0.0,
            'close': 0.0
        }
    
    @abstractmethod
    def _fetch_data(self):
        """获取最新市场数据（抽象方法）"""
        pass
    
    def start(self):
        """启动数据更新线程"""
        if not self.running:
            self.running = True
            self.thread = threading.Thread(target=self._run)
            self.thread.daemon = True
            self.thread.start()
    
    def _run(self):
        """数据更新线程主循环"""
        while self.running:
            self._fetch_data()
            self._notify_callbacks()
            time.sleep(self.update_interval)
    
    def stop(self):
        """停止数据更新线程"""
        self.running = False
        if self.thread:
            self.thread.join()
    
    def register_callback(self, callback):
        """注册数据更新回调函数"""
        if callback not in self.callbacks:
            self.callbacks.append(callback)
    
    def unregister_callback(self, callback):
        """注销数据更新回调函数"""
        if callback in self.callbacks:
            self.callbacks.remove(callback)
    
    def _notify_callbacks(self):
        """通知所有注册的回调函数"""
        for callback in self.callbacks:
            try:
                callback(self.data)
            except Exception as e:
                print(f"回调函数执行错误: {e}")
    
    def get_data(self, pair=None):
        """
        获取市场数据
        
        参数:
            pair: 交易对（可选，默认为None表示获取所有交易对数据）
        
        返回:
            市场数据字典
        """
        if pair:
            return self.data.get(pair, {})
        return self.data


class SimulatedDataHandler(DataHandler):
    """模拟市场数据处理器"""
    
    def __init__(self, trading_pairs, update_interval=0.1, base_prices=None):
        """
        初始化模拟数据处理器
        
        参数:
            trading_pairs: 交易对列表
            update_interval: 数据更新间隔（秒）
            base_prices: 基础价格字典（可选）
        """
        super().__init__(trading_pairs, update_interval)
        
        # 设置基础价格（如果未提供则使用默认值）
        self.base_prices = base_prices or {
            "BTC/USDT": 40000.0,
            "ETH/USDT": 2000.0,
            "BNB/USDT": 300.0,
            "SOL/USDT": 100.0
        }
        
        # 初始化价格数据
        for pair in trading_pairs:
            base_price = self.base_prices.get(pair, 1000.0)
            self.data[pair]['bid'] = base_price * 0.999
            self.data[pair]['ask'] = base_price * 1.001
            self.data[pair]['last'] = base_price
            self.data[pair]['high'] = base_price * 1.002
            self.data[pair]['low'] = base_price * 0.998
            self.data[pair]['volume'] = random.uniform(100, 1000)
            self.data[pair]['open'] = base_price
            self.data[pair]['close'] = base_price
    
    def _fetch_data(self):
        """生成模拟市场数据"""
        for pair in self.trading_pairs:
            current_data = self.data[pair]
            base_price = current_data['last']
            
            # 模拟价格波动（随机游走）
            price_change = base_price * random.uniform(-0.0001, 0.0001)
            new_price = base_price + price_change
            
            # 更新数据
            spread = new_price * 0.001  # 固定0.1%的价差
            current_data['bid'] = new_price - spread / 2
            current_data['ask'] = new_price + spread / 2
            current_data['last'] = new_price
            current_data['high'] = max(current_data['high'], new_price)
            current_data['low'] = min(current_data['low'], new_price)
            current_data['volume'] += random.uniform(0.1, 1.0)
            current_data['close'] = new_price
            current_data['timestamp'] = datetime.now()


class BinanceDataHandler(DataHandler):
    """Binance交易所数据处理器"""
    
    def __init__(self, trading_pairs, update_interval=0.1, api_key=None, api_secret=None):
        """
        初始化Binance数据处理器
        
        参数:
            trading_pairs: 交易对列表
            update_interval: 数据更新间隔（秒）
            api_key: Binance API密钥
            api_secret: Binance API密钥密码
        """
        super().__init__(trading_pairs, update_interval)
        self.api_key = api_key
        self.api_secret = api_secret
        # 这里可以添加Binance API客户端初始化代码
        # 例如使用python-binance库
    
    def _fetch_data(self):
        """从Binance获取最新市场数据"""
        # 这里可以添加从Binance API获取数据的代码
        # 例如使用python-binance库的get_order_book方法
        # 目前仅作为示例，实际使用时需要实现
        print("Binance数据获取功能待实现")


# 创建数据处理器工厂函数
def create_data_handler(data_source, trading_pairs, update_interval=0.1, **kwargs):
    """
    创建数据处理器实例
    
    参数:
        data_source: 数据源类型（simulated, binance, coinbase）
        trading_pairs: 交易对列表
        update_interval: 数据更新间隔（秒）
        **kwargs: 其他参数
    
    返回:
        DataHandler实例
    """
    if data_source == "simulated":
        return SimulatedDataHandler(trading_pairs, update_interval, **kwargs)
    elif data_source == "binance":
        return BinanceDataHandler(trading_pairs, update_interval, **kwargs)
    elif data_source == "coinbase":
        # 可以在这里添加Coinbase数据处理器的实现
        raise NotImplementedError("Coinbase数据处理器尚未实现")
    else:
        raise ValueError(f"不支持的数据源类型: {data_source}")