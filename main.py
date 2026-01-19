#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
做市商量化交易系统主程序
"""

import argparse
import time
import logging
import signal
import sys
import os
from datetime import datetime

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from market_maker.config import CONFIG
from market_maker.data import create_data_handler
from market_maker.order import OrderManager
from market_maker.strategy import MultiSymbolMarketMaker
from market_maker.risk import RiskManager
from market_maker.backtest import BacktestEngine, BacktestRunner

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(f'market_maker_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class MarketMakerSystem:
    """做市商量化交易系统"""
    
    def __init__(self, config=None):
        """
        初始化做市商系统
        
        参数:
            config: 配置字典，如果为None则使用默认配置
        """
        self.config = config or CONFIG
        
        # 系统状态
        self.running = False
        self.components = {}
        
        # 初始化组件
        self._initialize_components()
        
        # 注册信号处理
        signal.signal(signal.SIGINT, self._handle_signal)
        signal.signal(signal.SIGTERM, self._handle_signal)
    
    def _initialize_components(self):
        """
        初始化系统组件
        """
        logger.info("正在初始化做市商系统组件...")
        
        # 1. 创建数据处理器
        data_config = self.config.get('data_config', {})
        data_handler_type = data_config.get('type', 'simulated')
        trading_pairs = data_config.get('trading_pairs', [])
        update_interval = data_config.get('update_interval', 0.1)
        
        self.components['data_handler'] = create_data_handler(
            data_handler_type,
            trading_pairs,
            update_interval
        )
        logger.info(f"数据处理器初始化完成: {data_handler_type}")
        
        # 2. 创建订单管理器
        order_config = self.config.get('order_config', {})
        self.components['order_manager'] = OrderManager(order_config)
        logger.info("订单管理器初始化完成")
        
        # 3. 创建风险管理模块
        risk_config = self.config.get('risk_config', {})
        self.components['risk_manager'] = RiskManager(risk_config)
        logger.info("风险管理模块初始化完成")
        
        # 4. 创建策略引擎
        strategy_config = self.config.get('strategy_config', {})
        self.components['strategy'] = MultiSymbolMarketMaker(
            data_handler=self.components['data_handler'],
            order_manager=self.components['order_manager'],
            config=strategy_config
        )
        logger.info("策略引擎初始化完成")
        
        # 5. 注册策略到风险管理模块
        for symbol in strategy_config.get('trading_pairs', []):
            strategy = self.components['strategy'].get_strategy(symbol)
            if strategy:
                self.components['risk_manager'].register_strategy(symbol, strategy)
        
        # 6. 注册订单回调
        self.components['order_manager'].register_callback(
            self.components['strategy'].update_position
        )
        
        logger.info("所有组件初始化完成")
    
    def start(self):
        """
        启动做市商系统
        """
        if self.running:
            logger.warning("系统已经在运行中")
            return
        
        logger.info("正在启动做市商系统...")
        
        # 启动各个组件
        try:
            # 启动策略
            self.components['strategy'].start()
            
            # 启动数据处理器
            if not hasattr(self.components['data_handler'], 'running') or not self.components['data_handler'].running:
                self.components['data_handler'].start()
            
            self.running = True
            logger.info("做市商系统启动成功")
        
        except Exception as e:
            logger.error(f"系统启动失败: {e}")
            self.stop()
            raise
    
    def stop(self):
        """
        停止做市商系统
        """
        if not self.running:
            logger.warning("系统已经停止")
            return
        
        logger.info("正在停止做市商系统...")
        
        try:
            # 停止策略
            if 'strategy' in self.components:
                self.components['strategy'].stop()
            
            # 停止数据处理器
            if 'data_handler' in self.components:
                if hasattr(self.components['data_handler'], 'stop'):
                    self.components['data_handler'].stop()
            
            # 取消所有订单
            if 'order_manager' in self.components:
                self.components['order_manager'].cancel_all_orders()
            
            self.running = False
            logger.info("做市商系统停止成功")
        
        except Exception as e:
            logger.error(f"系统停止失败: {e}")
            raise
    
    def reset(self):
        """
        重置做市商系统
        """
        logger.info("正在重置做市商系统...")
        
        # 停止系统
        self.stop()
        
        # 重新初始化组件
        self._initialize_components()
        
        logger.info("做市商系统重置成功")
    
    def get_status(self):
        """
        获取系统状态
        
        返回:
            系统状态字典
        """
        status = {
            'running': self.running,
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        
        # 添加各组件状态
        for name, component in self.components.items():
            if hasattr(component, 'get_status'):
                status[name] = component.get_status()
        
        return status
    
    def _handle_signal(self, sig, frame):
        """
        信号处理函数
        
        参数:
            sig: 信号类型
            frame: 当前栈帧
        """
        logger.info(f"收到信号 {sig}，正在停止系统...")
        self.stop()
        sys.exit(0)
    
    def run(self):
        """
        运行系统主循环
        """
        self.start()
        
        try:
            # 主循环
            while self.running:
                # 定期更新风险状态
                if 'risk_manager' in self.components:
                    self.components['risk_manager'].update_risk_status()
                
                # 打印系统状态（可选）
                # logger.debug(f"系统状态: {self.get_status()}")
                
                time.sleep(1)
        
        except KeyboardInterrupt:
            logger.info("收到键盘中断，正在停止系统...")
            self.stop()
        
        except Exception as e:
            logger.error(f"系统运行出错: {e}")
            self.stop()
            raise

def run_backtest(config):
    """
    运行回测
    
    参数:
        config: 回测配置字典
    """
    logger.info("正在启动回测...")
    
    try:
        # 创建回测引擎
        backtest_engine = BacktestEngine(config)
        
        # 加载数据
        data_file = config.get('data_file', 'data/btcusdt_1min.csv')
        backtest_engine.load_data(data_file)
        
        # 运行回测
        backtest_engine.run()
        
        # 生成报告
        report_path = config.get('report_path', 'backtest_report.pkl')
        backtest_engine.generate_report(report_path)
        
        # 绘制结果
        if config.get('plot_results', True):
            backtest_engine.plot_results()
        
        logger.info("回测完成")
        return backtest_engine.performance
    
    except Exception as e:
        logger.error(f"回测失败: {e}")
        raise

def main():
    """
    主函数
    """
    # 解析命令行参数
    parser = argparse.ArgumentParser(description='做市商量化交易系统')
    
    parser.add_argument(
        '--mode', 
        choices=['live', 'backtest', 'simulation'], 
        default='simulation',
        help='运行模式: live(实盘), backtest(回测), simulation(模拟)'
    )
    
    parser.add_argument(
        '--config', 
        type=str,
        default=None,
        help='配置文件路径'
    )
    
    parser.add_argument(
        '--data-file', 
        type=str,
        default='data/btcusdt_1min.csv',
        help='回测数据文件路径'
    )
    
    args = parser.parse_args()
    
    logger.info(f"启动做市商系统，运行模式: {args.mode}")
    
    # 加载配置
    config = CONFIG.copy()
    
    if args.mode == 'backtest':
        # 运行回测
        backtest_config = config.get('backtest_config', {})
        backtest_config['data_file'] = args.data_file
        backtest_config['symbol'] = config.get('strategy_config', {}).get('trading_pairs', ['BTCUSDT'])[0]
        
        run_backtest(backtest_config)
    
    else:
        # 运行实盘或模拟模式
        if args.mode == 'live':
            # 切换到实盘数据和订单接口
            config['data_config']['type'] = 'binance'
            config['order_config']['type'] = 'binance'
        
        # 创建并启动系统
        market_maker = MarketMakerSystem(config)
        market_maker.run()

if __name__ == '__main__':
    main()