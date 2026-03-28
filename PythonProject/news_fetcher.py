import yfinance as yf
import time
import config

try:
    import tushare as ts
    if config.TUSHARE_TOKEN:
        ts.set_token(config.TUSHARE_TOKEN)
        pro = ts.pro_api()
    else:
        pro = None
except Exception:
    pro = None


def fetch_us_news(symbol, max_news=3):
    try:
        ticker = yf.Ticker(symbol)
        raw = ticker.news or []
        result = []
        for item in raw[:max_news]:
            content = item.get('content', {})
            title = content.get('title', '')
            url = content.get('canonicalUrl', {}).get('url', '')
            pub = content.get('pubDate', '')
            if title:
                result.append({'title': title, 'url': url, 'published': pub})
        return result
    except Exception as e:
        print(f"获取 {symbol} 新闻失败: {e}")
        return []


def fetch_cn_news(symbol, max_news=3):
    if not pro:
        return []
    try:
        df = pro.news(src='sina', limit=max_news)
        result = []
        if df is not None and not df.empty:
            for _, row in df.head(max_news).iterrows():
                title = row.get('title', '')
                if title:
                    result.append({
                        'title': title,
                        'url': row.get('url', ''),
                        'published': str(row.get('datetime', ''))
                    })
        return result
    except Exception as e:
        print(f"获取 {symbol} 新闻失败: {e}")
        return []


def fetch_all_news(positions):
    """返回 {symbol: [news_item, ...]} 字典"""
    news_map = {}
    for pos in positions:
        symbol = pos['symbol']
        if pos['market'] == 'US':
            news_map[symbol] = fetch_us_news(symbol)
        else:
            news_map[symbol] = fetch_cn_news(symbol)
        time.sleep(0.2)
    return news_map
