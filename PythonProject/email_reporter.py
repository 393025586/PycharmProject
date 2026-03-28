import smtplib
import ssl
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
import config


def _allocation_section(positions, target):
    """生成资产配置偏离表格 HTML"""
    class_values = {}
    for pos in positions:
        ac = pos.get('asset_class', '其他')
        mv = pos.get('market_value_cny', 0)
        class_values[ac] = class_values.get(ac, 0) + mv

    total = sum(class_values.values()) or 1
    rows = ''
    for cls, tgt_pct in target.items():
        actual_pct = class_values.get(cls, 0) / total * 100
        diff = actual_pct - tgt_pct
        color = '#dc2626' if abs(diff) > 5 else '#16a34a'
        diff_str = f'+{diff:.1f}%' if diff >= 0 else f'{diff:.1f}%'
        rows += (
            f'<tr>'
            f'<td style="padding:8px;border-bottom:1px solid #e5e7eb;">{cls}</td>'
            f'<td style="padding:8px;text-align:right;border-bottom:1px solid #e5e7eb;">{tgt_pct}%</td>'
            f'<td style="padding:8px;text-align:right;border-bottom:1px solid #e5e7eb;">{actual_pct:.1f}%</td>'
            f'<td style="padding:8px;text-align:right;border-bottom:1px solid #e5e7eb;color:{color};">{diff_str}</td>'
            f'</tr>'
        )
    return rows


def _holdings_rows(positions):
    rows = ''
    for pos in positions:
        pnl = pos.get('pnl_pct', 0)
        color = '#16a34a' if pnl >= 0 else '#dc2626'
        pnl_str = f'+{pnl:.1f}%' if pnl >= 0 else f'{pnl:.1f}%'
        r30 = pos.get('30日涨幅', '-')
        r180 = pos.get('半年涨幅', '-')
        beta = pos.get('beta', '-')
        alpha = pos.get('年化alpha', '-')
        name = pos.get('name', pos.get('股票代码', ''))
        code = pos.get('股票代码', '')
        price = pos.get('昨日收盘价', '-')
        currency = pos.get('currency', '')
        rows += (
            f'<tr>'
            f'<td style="padding:8px;border-bottom:1px solid #e5e7eb;">{name}'
            f'<br><span style="font-size:11px;color:#9ca3af;">{code} · {currency}</span></td>'
            f'<td style="padding:8px;text-align:right;border-bottom:1px solid #e5e7eb;">{price}</td>'
            f'<td style="padding:8px;text-align:right;border-bottom:1px solid #e5e7eb;color:{color};font-weight:600;">{pnl_str}</td>'
            f'<td style="padding:8px;text-align:right;border-bottom:1px solid #e5e7eb;">{r30}</td>'
            f'<td style="padding:8px;text-align:right;border-bottom:1px solid #e5e7eb;">{r180}</td>'
            f'<td style="padding:8px;text-align:right;border-bottom:1px solid #e5e7eb;">{beta}</td>'
            f'<td style="padding:8px;text-align:right;border-bottom:1px solid #e5e7eb;">{alpha}</td>'
            f'</tr>'
        )
    return rows


def _news_section(positions):
    html = ''
    for pos in positions:
        news = pos.get('news', [])
        if not news:
            continue
        items_html = ''.join(
            f'<li style="margin:4px 0;"><a href="{n.get("url","#")}" style="color:#3b82f6;text-decoration:none;">'
            f'{n.get("title","")}</a></li>'
            for n in news[:3] if n.get('title')
        )
        if items_html:
            name = pos.get('name', pos.get('股票代码', ''))
            html += (
                f'<div style="margin-bottom:16px;">'
                f'<strong style="font-size:14px;">{name}</strong>'
                f'<ul style="margin:6px 0;padding-left:20px;font-size:13px;color:#374151;">{items_html}</ul>'
                f'</div>'
            )
    return html


def generate_email_html(data):
    positions = data.get('positions', [])
    target = data.get('target_allocation', {})
    date_str = datetime.now().strftime('%Y年%m月%d日')

    alloc_rows = _allocation_section(positions, target)
    holding_rows = _holdings_rows(positions)
    news_html = _news_section(positions)
    news_block = (
        f'<div style="padding:0 24px 24px;">'
        f'<h2 style="font-size:16px;color:#374151;margin:0 0 12px;">最新动态</h2>'
        f'{news_html}</div>'
    ) if news_html else ''

    return f'''<!DOCTYPE html>
<html><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
</head>
<body style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:#f9fafb;margin:0;padding:20px;">
<div style="max-width:700px;margin:0 auto;background:white;border-radius:12px;overflow:hidden;box-shadow:0 1px 3px rgba(0,0,0,.1);">

  <div style="background:#1e293b;color:white;padding:24px;">
    <h1 style="margin:0;font-size:20px;">个人理财日报</h1>
    <p style="margin:4px 0 0;color:#94a3b8;font-size:14px;">{date_str}</p>
  </div>

  <div style="padding:24px;">
    <h2 style="font-size:16px;color:#374151;margin:0 0 12px;">资产配置偏离</h2>
    <table style="width:100%;border-collapse:collapse;font-size:14px;">
      <thead><tr style="background:#f1f5f9;">
        <th style="padding:8px;text-align:left;">类别</th>
        <th style="padding:8px;text-align:right;">目标</th>
        <th style="padding:8px;text-align:right;">当前</th>
        <th style="padding:8px;text-align:right;">偏离</th>
      </tr></thead>
      <tbody>{alloc_rows}</tbody>
    </table>
  </div>

  <div style="padding:0 24px 24px;">
    <h2 style="font-size:16px;color:#374151;margin:0 0 12px;">持仓概览</h2>
    <div style="overflow-x:auto;">
    <table style="width:100%;border-collapse:collapse;font-size:13px;">
      <thead><tr style="background:#f1f5f9;">
        <th style="padding:8px;text-align:left;">标的</th>
        <th style="padding:8px;text-align:right;">现价</th>
        <th style="padding:8px;text-align:right;">持仓盈亏</th>
        <th style="padding:8px;text-align:right;">30日</th>
        <th style="padding:8px;text-align:right;">半年</th>
        <th style="padding:8px;text-align:right;">Beta</th>
        <th style="padding:8px;text-align:right;">年化α</th>
      </tr></thead>
      <tbody>{holding_rows}</tbody>
    </table>
    </div>
  </div>

  {news_block}

  <div style="background:#f1f5f9;padding:16px 24px;font-size:12px;color:#6b7280;">
    数据更新：{data.get('last_updated','')} · 汇率 USD/CNY {config.USD_TO_CNY} · 仅供参考
  </div>
</div>
</body></html>'''


def send_daily_report(data):
    if not config.GMAIL_USER or not config.GMAIL_APP_PASSWORD:
        print("邮件配置未填写（GMAIL_USER / GMAIL_APP_PASSWORD），跳过发送")
        return False

    recipient = config.REPORT_RECIPIENT or config.GMAIL_USER
    html = generate_email_html(data)
    date_str = datetime.now().strftime('%Y/%m/%d')

    msg = MIMEMultipart('alternative')
    msg['Subject'] = f'理财日报 {date_str}'
    msg['From'] = config.GMAIL_USER
    msg['To'] = recipient
    msg.attach(MIMEText(html, 'html', 'utf-8'))

    ctx = ssl.create_default_context()
    with smtplib.SMTP_SSL('smtp.gmail.com', 465, context=ctx) as server:
        server.login(config.GMAIL_USER, config.GMAIL_APP_PASSWORD)
        server.sendmail(config.GMAIL_USER, recipient, msg.as_string())

    print(f"日报已发送至 {recipient}")
    return True
