# 回测模块
import time
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from datetime import datetime
from collections import defaultdict

from ..data import DataHandler
from ..order import OrderManager, Order, OrderStatus, OrderType, OrderSide
from ..strategy import MarketMakerStrategy
from ..risk import RiskManager

class BacktestDataHandler(DataHandler):
    """回测数据处理器"""
    
    def __init__(self, data, config):
        """
        初始化回测数据处理器
        
        参数:
            data: 历史数据，包含时间、买价、卖价等
            config: 配置字典
        """
        symbol = config.get('symbol', 'BTCUSDT')
        super().__init__([symbol], update_interval=0)  # 回测不需要定时更新，所以update_interval设为0
        self.data = data
        self.config = config
        self.current_idx = 0
        self.running = False
        self.step_size = config.get('step_size', 1)  # 步长，每次推进多少根K线
    
    def _fetch_data(self):
        """获取最新市场数据（回测环境下不执行实际获取）"""
        pass
        
    def start(self):
        """启动回测数据处理器"""
        self.running = True
        self.current_idx = 0
    
    def stop(self):
        """停止回测数据处理器"""
        self.running = False
    
    def get_next_data(self):
        """
        获取下一批数据
        
        返回:
            下一批数据，如果没有更多数据则返回None
        """
        if not self.running or self.current_idx >= len(self.data):
            return None
        
        # 获取当前数据
        current_data = self.data.iloc[self.current_idx]
        
        # 更新当前索引
        self.current_idx += self.step_size
        
        # 构造数据格式
        symbol = self.config.get('symbol', 'BTCUSDT')
        data = {
            symbol: {
                'bid': current_data['bid'],
                'ask': current_data['ask'],
                'timestamp': current_data['timestamp'],
                'volume': current_data.get('volume', 0)
            }
        }
        
        # 调用回调函数
        for callback in self.callbacks:
            callback(data)
        
        return data
    
    def get_data(self, symbol):
        """
        获取指定交易对的当前数据
        
        参数:
            symbol: 交易对
            
        返回:
            当前数据
        """
        if self.current_idx == 0 or self.current_idx >= len(self.data):
            return None
        
        current_data = self.data.iloc[self.current_idx - 1]
        return {
            'bid': current_data['bid'],
            'ask': current_data['ask'],
            'timestamp': current_data['timestamp'],
            'volume': current_data.get('volume', 0)
        }

class BacktestOrderManager(OrderManager):
    """回测订单管理器"""
    
    def __init__(self, config):
        """
        初始化回测订单管理器
        
        参数:
            config: 配置字典
        """
        fee_rate = config.get('simulated_fee', 0.001)  # 使用配置中的模拟手续费作为费率
        super().__init__(fee_rate=fee_rate)
        self.order_book = defaultdict(list)  # 订单簿，键为交易对，值为订单列表
        self.executed_orders = []  # 已成交订单
        self.simulated_fee = fee_rate  # 模拟手续费
    
    def _submit_order(self, order):
        """
        提交订单（回测环境下模拟）
        
        参数:
            order: 订单对象
        """
        # 回测环境下直接添加到订单簿
        self.order_book[order.symbol].append(order)
        return order.order_id
    
    def match_orders(self, market_data):
        """
        匹配订单（模拟市场成交）
        
        参数:
            market_data: 市场数据
        """
        for symbol, data in market_data.items():
            if symbol not in self.order_book:
                continue
            
            # 获取当前订单簿的买单和卖单
            order_book = self.order_book[symbol]
            if not isinstance(order_book, dict) or "bids" not in order_book or "asks" not in order_book:
                continue
                
            # 处理买单
            for bid_entry in order_book["bids"].copy():
                # 从订单簿条目中获取订单
                if isinstance(bid_entry, tuple) and len(bid_entry) >= 3:
                    order_id = bid_entry[2]
                    order = self.get_order(order_id)
                    if order and order.status == OrderStatus.PENDING:
                        if order.side == OrderSide.BUY and order.price >= data['ask']:
                            # 买单成交
                            order.fill(order.remaining_quantity, data['ask'])
                            order.status = OrderStatus.FILLED
                            order.fill_time = time.time()
                            
                            # 计算手续费
                            order.fee = order.filled_quantity * order.average_price * self.simulated_fee
                            
                            # 添加到已成交订单列表
                            self.executed_orders.append(order)
                            
                            # 调用成交回调
                            self._notify_callbacks(order)
            
            # 处理卖单
            for ask_entry in order_book["asks"].copy():
                # 从订单簿条目中获取订单
                if isinstance(ask_entry, tuple) and len(ask_entry) >= 3:
                    order_id = ask_entry[2]
                    order = self.get_order(order_id)
                    if order and order.status == OrderStatus.PENDING:
                        if order.side == OrderSide.SELL and order.price <= data['bid']:
                            # 卖单成交
                            order.fill(order.remaining_quantity, data['bid'])
                            order.status = OrderStatus.FILLED
                            order.fill_time = time.time()
                            
                            # 计算手续费
                            order.fee = order.filled_quantity * order.average_price * self.simulated_fee
                            
                            # 添加到已成交订单列表
                            self.executed_orders.append(order)
                            
                            # 调用成交回调
                            self._notify_callbacks(order)

class BacktestEngine:
    """回测引擎"""
    
    def __init__(self, config):
        """
        初始化回测引擎
        
        参数:
            config: 回测配置字典
        """
        self.config = config
        self.data = None
        self.data_handler = None
        self.order_manager = None
        self.strategy = None
        self.risk_manager = None
        
        # 回测结果
        self.results = {
            'orders': [],
            'positions': [],
            'pnl': [],
            'market_data': [],
            'timestamps': []
        }
        
        # 性能指标
        self.performance = {}
    
    def load_data(self, file_path):
        """
        加载历史数据
        
        参数:
            file_path: 数据文件路径
        """
        # 支持CSV格式的数据文件
        self.data = pd.read_csv(file_path)
        
        # 确保数据包含必要的列
        required_columns = ['timestamp', 'bid', 'ask']
        for col in required_columns:
            if col not in self.data.columns:
                raise ValueError(f"数据文件缺少必要列: {col}")
        
        # 转换时间戳
        if not pd.api.types.is_datetime64_any_dtype(self.data['timestamp']):
            self.data['timestamp'] = pd.to_datetime(self.data['timestamp'])
        
        # 按时间排序
        self.data = self.data.sort_values('timestamp')
        
        print(f"数据加载完成，共 {len(self.data)} 条记录")
    
    def initialize(self):
        """初始化回测组件"""
        # 创建数据处理器
        self.data_handler = BacktestDataHandler(self.data, self.config)
        
        # 创建订单管理器
        self.order_manager = BacktestOrderManager(self.config)
        
        # 创建风险管理器
        self.risk_manager = RiskManager(self.config.get('risk_config', {}))
        
        # 创建策略
        self.strategy = MarketMakerStrategy(
            data_handler=self.data_handler,
            order_manager=self.order_manager,
            symbol=self.config.get('symbol', 'BTCUSDT'),
            config=self.config.get('strategy_config', {})
        )
        
        # 注册策略到风控管理器
        self.risk_manager.register_strategy(
            self.config.get('symbol', 'BTCUSDT'),
            self.strategy
        )
        
        # 注册订单成交回调
        self.order_manager.register_callback(self.strategy.update_position)
    
    def run(self):
        """
        运行回测
        """
        print("开始回测...")
        
        # 初始化组件
        self.initialize()
        
        # 启动组件
        self.data_handler.start()
        self.strategy.start()
        
        # 主回测循环
        while True:
            # 获取下一批数据
            data = self.data_handler.get_next_data()
            if not data:
                break
            
            # 匹配订单
            self.order_manager.match_orders(data)
            
            # 更新风控状态
            self.risk_manager.update_risk_status()
            
            # 记录回测结果
            self._record_result(data)
        
        # 结束回测
        self.strategy.stop()
        self.data_handler.stop()
        
        # 计算性能指标
        self._calculate_performance()
        
        print("回测完成")
    
    def _record_result(self, market_data):
        """
        记录回测结果
        
        参数:
            market_data: 市场数据
        """
        symbol = self.config.get('symbol', 'BTCUSDT')
        if symbol not in market_data:
            return
        
        timestamp = market_data[symbol]['timestamp']
        
        # 记录订单
        active_orders = []
        for order in self.order_manager.get_orders_by_symbol(symbol):
            if order.status == OrderStatus.PENDING:
                active_orders.append({
                    'order_id': order.order_id,
                    'side': order.side,
                    'price': order.price,
                    'quantity': order.quantity,
                    'timestamp': timestamp
                })
        
        # 记录仓位
        position = self.strategy.position
        average_price = self.strategy.average_price
        
        # 计算PNL
        current_price = (market_data[symbol]['bid'] + market_data[symbol]['ask']) / 2
        if position != 0:
            if position > 0:
                # 多仓PNL
                pnl = position * (current_price - average_price) * current_price
            else:
                # 空仓PNL
                pnl = abs(position) * (average_price - current_price) * current_price
        else:
            pnl = 0.0
        
        # 记录结果
        self.results['timestamps'].append(timestamp)
        self.results['positions'].append(position)
        self.results['pnl'].append(pnl)
        self.results['market_data'].append(market_data[symbol])
        self.results['orders'].append(active_orders)
    
    def _calculate_performance(self):
        """
        计算性能指标
        """
        # 总收益
        total_pnl = self.results['pnl'][-1] if self.results['pnl'] else 0.0
        
        # 最大回撤
        cumulative_pnl = np.cumsum(self.results['pnl'])
        max_drawdown = 0.0
        peak = 0.0
        for pnl in cumulative_pnl:
            if pnl > peak:
                peak = pnl
            drawdown = (peak - pnl) / peak if peak != 0 else 0
            if drawdown > max_drawdown:
                max_drawdown = drawdown
        
        # 胜率
        trades = self.order_manager.executed_orders
        if not trades:
            win_rate = 0.0
        else:
            winning_trades = sum(1 for trade in trades if trade.side == OrderSide.BUY and trade.price < trade.average_price or \
                                      trade.side == OrderSide.SELL and trade.price > trade.average_price)
            win_rate = winning_trades / len(trades)
        
        # 平均盈亏比
        if not trades:
            profit_factor = 0.0
        else:
            gross_profit = sum(max(0, trade.filled_quantity * (trade.average_price - trade.price) * trade.average_price) if trade.side == OrderSide.BUY else \
                               max(0, trade.filled_quantity * (trade.price - trade.average_price) * trade.average_price) for trade in trades)
            gross_loss = sum(max(0, trade.filled_quantity * (trade.price - trade.average_price) * trade.average_price) if trade.side == OrderSide.BUY else \
                             max(0, trade.filled_quantity * (trade.average_price - trade.price) * trade.average_price) for trade in trades)
            profit_factor = gross_profit / gross_loss if gross_loss != 0 else float('inf')
        
        # 交易次数
        total_trades = len(trades)
        
        # 保存性能指标
        self.performance = {
            'total_pnl': total_pnl,
            'max_drawdown': max_drawdown,
            'win_rate': win_rate,
            'profit_factor': profit_factor,
            'total_trades': total_trades,
            'start_time': self.results['timestamps'][0] if self.results['timestamps'] else None,
            'end_time': self.results['timestamps'][-1] if self.results['timestamps'] else None
        }
        
        print("\n回测性能指标:")
        print(f"总收益: {total_pnl:.2f}")
        print(f"最大回撤: {max_drawdown:.2%}")
        print(f"胜率: {win_rate:.2%}")
        print(f"盈亏比: {profit_factor:.2f}")
        print(f"总交易次数: {total_trades}")
        print(f"回测时间范围: {self.performance['start_time']} 到 {self.performance['end_time']}")
    
    def generate_report(self, output_path=None):
        """
        生成回测报告
        
        参数:
            output_path: 报告输出路径
        """
        # 创建报告数据
        report_data = {
            'performance': self.performance,
            'results': self.results,
            'config': self.config
        }
        
        # 如果指定了输出路径，保存报告
        if output_path:
            import pickle
            with open(output_path, 'wb') as f:
                pickle.dump(report_data, f)
            print(f"回测报告已保存到: {output_path}")
        
        return report_data
    
    def plot_results(self):
        """
        绘制回测结果图表
        """
        # 创建图表
        fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(12, 12))
        
        # 绘制价格和PNL
        timestamps = self.results['timestamps']
        prices = [(data['bid'] + data['ask']) / 2 for data in self.results['market_data']]
        cumulative_pnl = np.cumsum(self.results['pnl'])
        
        ax1.plot(timestamps, prices, label='Price')
        ax1.set_ylabel('Price')
        ax1.set_title('Price and Cumulative PNL')
        ax1.legend(loc='upper left')
        
        ax1_twin = ax1.twinx()
        ax1_twin.plot(timestamps, cumulative_pnl, 'r-', label='Cumulative PNL')
        ax1_twin.set_ylabel('PNL', color='r')
        ax1_twin.tick_params(axis='y', labelcolor='r')
        ax1_twin.legend(loc='upper right')
        
        # 绘制仓位
        ax2.plot(timestamps, self.results['positions'], 'g-', label='Position')
        ax2.set_ylabel('Position')
        ax2.set_title('Position Changes')
        ax2.legend()
        
        # 绘制订单数量
        order_counts = [len(orders) for orders in self.results['orders']]
        ax3.plot(timestamps, order_counts, 'b-', label='Active Orders')
        ax3.set_xlabel('Time')
        ax3.set_ylabel('Number of Orders')
        ax3.set_title('Active Orders')
        ax3.legend()
        
        # 调整布局
        plt.tight_layout()
        
        # 显示图表
        plt.show()

class BacktestRunner:
    """回测运行器"""
    
    def __init__(self):
        """初始化回测运行器"""
        self.engines = []
    
    def add_backtest(self, config):
        """
        添加回测配置
        
        参数:
            config: 回测配置字典
        """
        engine = BacktestEngine(config)
        self.engines.append(engine)
    
    def run_all(self):
        """
        运行所有回测
        """
        results = []
        for i, engine in enumerate(self.engines):
            print(f"\n=== 运行回测 {i+1}/{len(self.engines)} ===")
            engine.run()
            results.append(engine.performance)
        return results
    
    def compare_results(self):
        """
        比较回测结果
        """
        if len(self.engines) < 2:
            print("至少需要2个回测才能比较")
            return
        
        # 创建比较表格
        import pandas as pd
        
        comparison_data = []
        for i, engine in enumerate(self.engines):
            config = engine.config
            performance = engine.performance
            comparison_data.append({
                '回测ID': i+1,
                '策略名称': config.get('strategy_name', 'MarketMaker'),
                '交易对': config.get('symbol', 'BTCUSDT'),
                '总收益': performance.get('total_pnl', 0.0),
                '最大回撤': performance.get('max_drawdown', 0.0),
                '胜率': performance.get('win_rate', 0.0),
                '盈亏比': performance.get('profit_factor', 0.0),
                '总交易次数': performance.get('total_trades', 0)
            })
        
        df = pd.DataFrame(comparison_data)
        print("\n回测结果比较:")
        print(df)
        
        return df