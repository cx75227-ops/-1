# 回测模块
"""
回测模块用于测试做市商策略在历史数据上的表现，包括数据加载、订单匹配、性能分析等功能。
"""

from .backtest_engine import BacktestEngine, BacktestRunner, BacktestDataHandler, BacktestOrderManager

__all__ = ['BacktestEngine', 'BacktestRunner', 'BacktestDataHandler', 'BacktestOrderManager']