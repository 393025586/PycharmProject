import json
import threading
from datetime import datetime

from flask import Flask, jsonify, render_template, request
from apscheduler.schedulers.background import BackgroundScheduler

import config
import stock_data_fetcher as sdf
import data_calculation as dc
from news_fetcher import fetch_all_news
from email_reporter import send_daily_report
from holdings_parser import parse_holdings_screenshot

app = Flask(__name__)

# ---------- 持仓文件 ----------

HOLDINGS_FILE = 'holdings.json'

def load_holdings():
    with open(HOLDINGS_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)

def save_holdings(data):
    with open(HOLDINGS_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ---------- 数据缓存 ----------

_cache = {'data': None}
_lock = threading.Lock()


def _safe_val(v):
    """把 pandas/numpy 类型转为 Python 原生类型"""
    try:
        import pandas as pd
        if isinstance(v, pd.Timestamp):
            return v.strftime('%Y-%m-%d')
    except ImportError:
        pass
    try:
        import numpy as np
        if isinstance(v, (np.integer,)):
            return int(v)
        if isinstance(v, (np.floating,)):
            return float(v)
    except ImportError:
        pass
    return v


def build_dashboard_data():
    holdings = load_holdings()
    positions = holdings['positions']
    target = holdings['target_allocation']

    cn_symbols = [p['symbol'] for p in positions if p['market'] == 'CN']
    us_symbols = [p['symbol'] for p in positions if p['market'] == 'US']

    metrics_list = []

    if cn_symbols:
        cn_prices = sdf.fetch_stock_price(cn_symbols)
        cn_market = sdf.fetch_index_price(config.CHINA_MARKET)
        if not cn_prices.empty:
            df = dc.analyze_stocks(cn_prices, cn_market)
            for _, row in df.iterrows():
                metrics_list.append({k: _safe_val(v) for k, v in row.items()})

    if us_symbols:
        us_prices = sdf.fetch_american_stock(us_symbols)
        us_market = sdf.fetch_american_index(config.AMERICA_MARKET)
        if not us_prices.empty:
            df = dc.analyze_stocks(us_prices, us_market)
            for _, row in df.iterrows():
                metrics_list.append({k: _safe_val(v) for k, v in row.items()})

    news_map = fetch_all_news(positions)
    pos_map = {p['symbol']: p for p in positions}

    enriched = []
    for m in metrics_list:
        symbol = m.get('股票代码', '')
        pos = pos_map.get(symbol, {})
        last_price = m.get('昨日收盘价', 0) or 0
        cost = pos.get('cost_price', 0) or 0
        shares = pos.get('shares', 0) or 0
        currency = pos.get('currency', 'USD')

        # 统一换算为人民币计算配置占比
        market_value = last_price * shares
        if currency == 'USD':
            market_value_cny = market_value * config.USD_TO_CNY
        else:
            market_value_cny = market_value

        pnl_pct = ((last_price - cost) / cost * 100) if cost > 0 else 0

        enriched.append({
            **m,
            'name': pos.get('name', symbol),
            'asset_class': pos.get('asset_class', ''),
            'shares': shares,
            'cost_price': cost,
            'currency': currency,
            'market_value': round(market_value, 2),
            'market_value_cny': round(market_value_cny, 2),
            'pnl_pct': round(pnl_pct, 2),
            'news': news_map.get(symbol, [])
        })

    # 计算各资产类别实际占比
    class_values = {}
    total_cny = 0
    for pos in enriched:
        ac = pos.get('asset_class', '其他')
        mv = pos.get('market_value_cny', 0)
        class_values[ac] = class_values.get(ac, 0) + mv
        total_cny += mv

    allocation_actual = {
        k: round(v / total_cny * 100, 1) if total_cny else 0
        for k, v in class_values.items()
    }

    return {
        'positions': enriched,
        'target_allocation': target,
        'actual_allocation': allocation_actual,
        'total_value_cny': round(total_cny, 2),
        'last_updated': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }


def get_cached_data(force_refresh=False):
    with _lock:
        if force_refresh or _cache['data'] is None:
            _cache['data'] = build_dashboard_data()
    return _cache['data']


# ---------- 路由 ----------

@app.route('/')
def dashboard():
    return render_template('dashboard.html')


@app.route('/api/data')
def api_data():
    try:
        return jsonify(get_cached_data())
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/refresh', methods=['POST'])
def api_refresh():
    try:
        data = get_cached_data(force_refresh=True)
        return jsonify({'status': 'ok', 'last_updated': data['last_updated']})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/holdings', methods=['GET'])
def api_holdings():
    return jsonify(load_holdings())


@app.route('/api/holdings', methods=['POST'])
def api_update_holdings():
    """直接更新持仓 JSON（前端编辑器用）"""
    data = request.get_json()
    if not data:
        return jsonify({'error': '无效数据'}), 400
    save_holdings(data)
    get_cached_data(force_refresh=True)
    return jsonify({'status': 'ok'})


@app.route('/api/upload-screenshot', methods=['POST'])
def upload_screenshot():
    if 'file' not in request.files:
        return jsonify({'error': '未包含文件'}), 400
    f = request.files['file']
    if not f.filename:
        return jsonify({'error': '文件名为空'}), 400

    parsed = parse_holdings_screenshot(f.read())
    if not parsed:
        return jsonify({'error': '解析失败，请确认 ANTHROPIC_API_KEY 已配置'}), 500

    holdings = load_holdings()
    pos_map = {p['symbol']: p for p in holdings['positions']}
    for item in parsed:
        sym = item.get('symbol')
        if not sym:
            continue
        if sym in pos_map:
            pos_map[sym].update({k: v for k, v in item.items() if v is not None})
        else:
            pos_map[sym] = item
    holdings['positions'] = list(pos_map.values())
    save_holdings(holdings)
    get_cached_data(force_refresh=True)
    return jsonify({'status': 'ok', 'parsed': parsed})


@app.route('/api/send-report', methods=['POST'])
def api_send_report():
    """手动触发发送日报"""
    try:
        data = get_cached_data()
        send_daily_report(data)
        return jsonify({'status': 'ok'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ---------- 定时任务 ----------

def _daily_job():
    print(f"[{datetime.now().strftime('%H:%M')}] 执行每日定时报告...")
    try:
        data = get_cached_data(force_refresh=True)
        send_daily_report(data)
    except Exception as e:
        print(f"定时任务失败: {e}")


scheduler = BackgroundScheduler(timezone='Asia/Shanghai')
scheduler.add_job(
    _daily_job,
    'cron',
    hour=config.REPORT_HOUR,
    minute=config.REPORT_MINUTE,
    id='daily_report'
)
scheduler.start()


if __name__ == '__main__':
    print("理财看板启动中：http://localhost:5000")
    app.run(host='0.0.0.0', port=8080, debug=False)
