# 做市商量化交易系统配置

# 基本设置
SYSTEM_NAME = "MarketMakerQuant"
VERSION = "1.0.0"
LOG_LEVEL = "INFO"  # DEBUG, INFO, WARNING, ERROR, CRITICAL

# 市场数据配置
DATA_SOURCE = "simulated"  # simulated, binance, coinbase
UPDATE_INTERVAL = 0.1  # 数据更新间隔（秒）

# 交易对配置
TRADING_PAIRS = ["BTCUSDT", "ETHUSDT"]
BASE_CURRENCY = "USDT"

# 做市商策略配置
SPREAD = 0.001  # 买卖价差（相对于中间价的百分比）
ORDER_SIZE = 0.001  # 单笔订单大小
MIN_ORDER_SIZE = 0.0001  # 最小订单大小
MAX_POSITION = 0.1  # 最大持仓限额
POSITION_LIMIT = 0.05  # 持仓限制
ORDER_LIFETIME = 60  # 订单生命周期（秒）
REFRESH_INTERVAL = 1  # 策略刷新间隔（秒）

# 订单配置
ORDER_TYPE = "limit"  # limit, market
FEE_RATE = 0.0001  # 交易手续费率
SLIPPAGE = 0.0001  # 滑点率

# 风险管理配置
MAX_DAILY_LOSS = 1000  # 每日最大亏损限额（基础货币）
MAX_HOURLY_LOSS = 500  # 每小时最大亏损限额（基础货币）
MAX_DRAWDOWN = 0.1  # 最大回撤比例（相对于初始资金）
STOP_LOSS = 0.05  # 止损比例
TAKE_PROFIT = 0.05  # 止盈比例

# 资金管理配置
INITIAL_CAPITAL = 10000  # 初始资金（基础货币）
RISK_PER_TRADE = 0.01  # 每笔交易的风险比例
LEVERAGE = 1  # 杠杆倍数

# 回测配置
BACKTEST_START_DATE = "2026-01-01"
BACKTEST_END_DATE = "2026-12-31"
BACKTEST_DATA_PATH = "data/backtest_data/"
BACKTEST_INTERVAL = "1m"  # 回测数据间隔

# 日志配置
LOG_PATH = "logs/"
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

# 完整配置字典，供系统使用
CONFIG = {
    # 基本配置
    'system_config': {
        'system_name': SYSTEM_NAME,
        'version': VERSION,
        'log_level': LOG_LEVEL,
        'log_path': LOG_PATH,
        'log_format': LOG_FORMAT
    },
    
    # 市场数据配置
    'data_config': {
        'type': DATA_SOURCE,
        'update_interval': UPDATE_INTERVAL,
        'trading_pairs': TRADING_PAIRS
    },
    
    # 订单配置
    'order_config': {
        'order_type': ORDER_TYPE,
        'fee_rate': FEE_RATE,
        'slippage': SLIPPAGE
    },
    
    # 策略配置
    'strategy_config': {
        'trading_pairs': TRADING_PAIRS,
        'spread': SPREAD,
        'order_size': ORDER_SIZE,
        'min_order_size': MIN_ORDER_SIZE,
        'max_position': MAX_POSITION,
        'position_limit': POSITION_LIMIT,
        'order_lifetime': ORDER_LIFETIME,
        'refresh_interval': REFRESH_INTERVAL
    },
    
    # 风险管理配置
    'risk_config': {
        'position_limit': POSITION_LIMIT,
        'total_position_limit': MAX_POSITION,
        'order_size_limit': ORDER_SIZE * 10,  # 单笔订单大小限制
        'price_change_limit': 0.05,  # 价格波动限制（百分比）
        'order_rate_limit': 10,  # 订单频率限制（每秒）
        'cancel_rate_limit': 5,  # 撤单频率限制（每秒）
        'price_history_window': 100,  # 价格历史窗口大小
        'risk_check_interval': 1  # 风控检查间隔（秒）
    },
    
    # 资金管理配置
    'capital_config': {
        'initial_capital': INITIAL_CAPITAL,
        'risk_per_trade': RISK_PER_TRADE,
        'leverage': LEVERAGE,
        'max_daily_loss': MAX_DAILY_LOSS,
        'max_hourly_loss': MAX_HOURLY_LOSS,
        'max_drawdown': MAX_DRAWDOWN
    },
    
    # 回测配置
    'backtest_config': {
        'start_date': BACKTEST_START_DATE,
        'end_date': BACKTEST_END_DATE,
        'data_path': BACKTEST_DATA_PATH,
        'interval': BACKTEST_INTERVAL,
        'initial_capital': INITIAL_CAPITAL,
        'fee_rate': FEE_RATE,
        'slippage': SLIPPAGE,
        'step_size': 1,  # 步长，每次推进多少根K线
        'plot_results': False  # 是否绘制结果图表
    }
}