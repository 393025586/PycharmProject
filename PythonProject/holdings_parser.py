"""
使用 Claude Vision API 解析持仓截图，自动更新 holdings.json
"""
import base64
import json
import config


def _detect_media_type(image_bytes):
    if image_bytes[:8] == b'\x89PNG\r\n\x1a\n':
        return 'image/png'
    if image_bytes[:3] == b'\xff\xd8\xff':
        return 'image/jpeg'
    if image_bytes[:4] == b'GIF8':
        return 'image/gif'
    return 'image/jpeg'


def parse_holdings_screenshot(image_bytes):
    """
    解析持仓截图，返回持仓列表，格式：
    [{"symbol": "AAPL", "name": "苹果", "shares": 10, "cost_price": 150.0,
      "market": "US", "asset_class": "美股", "currency": "USD"}, ...]
    """
    if not config.ANTHROPIC_API_KEY:
        print("ANTHROPIC_API_KEY 未配置，无法解析截图")
        return None

    from anthropic import Anthropic
    client = Anthropic(api_key=config.ANTHROPIC_API_KEY)

    media_type = _detect_media_type(image_bytes)
    image_b64 = base64.standard_b64encode(image_bytes).decode('utf-8')

    prompt = """请分析这张持仓截图，提取所有持仓信息。

对于每个持仓，请提取：
- symbol: 股票代码（A股格式如 688981.SH，美股如 AAPL）
- name: 股票/基金名称
- shares: 持仓数量（股数或份数）
- cost_price: 成本价（每股/每份均价）
- market: CN（A股/港股）或 US（美股）
- asset_class: "A股"、"港股"、"美股" 或 "ETF" 等
- currency: CNY 或 USD 或 HKD

只返回 JSON 数组，不要任何解释文字。无法识别的字段设为 null。
示例格式：
[
  {"symbol":"AAPL","name":"苹果","shares":10,"cost_price":150.0,"market":"US","asset_class":"美股","currency":"USD"}
]"""

    response = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=1024,
        messages=[{
            "role": "user",
            "content": [
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": media_type,
                        "data": image_b64
                    }
                },
                {"type": "text", "text": prompt}
            ]
        }]
    )

    text = response.content[0].text.strip()
    # 去除可能的 markdown 代码块
    if '```' in text:
        parts = text.split('```')
        for part in parts:
            part = part.strip()
            if part.startswith('json'):
                part = part[4:].strip()
            try:
                return json.loads(part)
            except Exception:
                continue

    try:
        return json.loads(text)
    except Exception as e:
        print(f"截图解析 JSON 失败: {e}\n原始内容: {text[:200]}")
        return None
