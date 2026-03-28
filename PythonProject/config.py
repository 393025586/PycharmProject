import os
from datetime import datetime, timedelta

# 查询周期
END_DATE = datetime.now()
START_DATE = (datetime.now() - timedelta(days=365*3))

# 市场基准指数
CHINA_MARKET = '000300.SH'  # 沪深300
AMERICA_MARKET = '^IXIC'    # 纳斯达克

# API Token（从环境变量读取）
TUSHARE_TOKEN = os.environ.get('TUSHARE_TOKEN', '')
DEEPSEEK_TOKEN = os.environ.get('DEEPSEEK_TOKEN', '')
FRED_TOKEN = os.environ.get('FRED_TOKEN', '')
ANTHROPIC_API_KEY = os.environ.get('ANTHROPIC_API_KEY', '')

# 邮件配置（Gmail）
GMAIL_USER = os.environ.get('GMAIL_USER', '')
GMAIL_APP_PASSWORD = os.environ.get('GMAIL_APP_PASSWORD', '')
REPORT_RECIPIENT = os.environ.get('REPORT_RECIPIENT', '')

# 每日报告发送时间（北京时间）
REPORT_HOUR = int(os.environ.get('REPORT_HOUR', '10'))
REPORT_MINUTE = int(os.environ.get('REPORT_MINUTE', '0'))

# 汇率（用于资产配置占比计算，可定期手动更新）
USD_TO_CNY = float(os.environ.get('USD_TO_CNY', '7.25'))
