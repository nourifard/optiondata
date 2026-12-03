



import streamlit as st
import pandas as pd
import numpy as np
from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool
import time
from datetime import datetime
from urllib.parse import quote_plus
import warnings
warnings.filterwarnings('ignore')
# ============================================
# توابع نقشه بازار سهام
# ============================================
import requests
import plotly.graph_objects as go

# لیست نمادها برای نقشه بازار
STOCKS_MAP = [
    {"name": "اهرم", "url": "https://rahavard365.com/api/v2/asset/18335"},
    {"name": "خودرو", "url": "https://rahavard365.com/api/v2/asset/167"},
    {"name": "شستا", "url": "https://rahavard365.com/api/v2/asset/7836"},
    {"name": "فملی", "url": "https://rahavard365.com/api/v2/asset/451"},
    {"name": "اخابر", "url": "https://rahavard365.com/api/v2/asset/489"},

]

HEADERS_MAP = {
    'accept': 'application/json',
    'application-name': 'rahavard',
    'platform': 'web',
    'user-agent': 'Mozilla/5.0'
}

def fetch_map(url):
    """دریافت داده از API نقشه بازار"""
    try:
        r = requests.get(url, headers=HEADERS_MAP, timeout=10)
        return r.json() if r.status_code == 200 else None
    except:
        return None

def parse_map(data):
    """پردازش داده و تشخیص صف خرید/فروش"""
    if not data or 'data' not in data:
        return None
    
    d = data['data']
    
    info = {
        'name': d['asset']['slug'],
        'full_name': d['asset']['name'],
        'type': d['asset']['type_title'],
        'exchange': d['asset']['exchange']['title'],
        'state': d['asset']['instrument_state']['description'],
    }
    
    lt = d.get('last_trade', {})
    info['price'] = lt.get('real_close_price', 0)
    info['change_pct'] = lt.get('real_close_price_change_percent', 0) * 100
    info['change_amount'] = lt.get('real_close_price_change', 0)
    info['value'] = lt.get('value', 0)
    info['volume'] = lt.get('volume', 0)
    info['trade_count'] = lt.get('trade_count', 0)
    info['high'] = lt.get('high_price', 0)
    info['low'] = lt.get('low_price', 0)
    info['open'] = lt.get('open_price', 0)
    
    orders = d.get('bid_ask', {}).get('orders', [])
    if orders:
        o = orders[0]
        pct = info['change_pct']
        
        if pct > 0:
            info['queue_side'] = 'buy'
            info['queue_count'] = o['ask_count']
            info['queue_price'] = o['ask_price']
            info['queue_volume'] = o['ask_volume']
        elif pct < 0:
            info['queue_side'] = 'sell'
            info['queue_count'] = o['bid_count']
            info['queue_price'] = o['bid_price']
            info['queue_volume'] = o['bid_volume']
        else:
            info['queue_side'] = 'neutral'
            info['queue_count'] = 0
            info['queue_price'] = 0
            info['queue_volume'] = 0
        
        info['ask_count'] = o.get('ask_count', 0)
        info['ask_price'] = o.get('ask_price', 0)
        info['ask_volume'] = o.get('ask_volume', 0)
        info['bid_count'] = o.get('bid_count', 0)
        info['bid_price'] = o.get('bid_price', 0)
        info['bid_volume'] = o.get('bid_volume', 0)
    
    return info

def fmt_map(n):
    """فرمت عدد به صورت خلاصه"""
    if abs(n) >= 1e9:
        return f"{n/1e9:.1f}B"
    if abs(n) >= 1e6:
        return f"{n/1e6:.1f}M"
    if abs(n) >= 1e3:
        return f"{n/1e3:.1f}K"
    return f"{n:,.0f}"

def make_map_chart(stock_data):
    """ساخت نمودار نقشه درختی"""
    if not stock_data:
        fig = go.Figure()
        fig.add_annotation(
            text="در حال بارگذاری داده‌ها...",
            x=0.5, y=0.5,
            showarrow=False,
            font=dict(size=24, color="white")
        )
        fig.update_layout(
            height=700,
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)'
        )
        return fig
    
    rows = []
    for name, s in stock_data.items():
        pct = s['change_pct']
        val = max(s['value'], 1)
        price = s['price']
        
        side = s.get('queue_side', 'neutral')
        cnt = s.get('queue_count', 0)
        vol = s.get('queue_volume', 0)
        q_price = s.get('queue_price', 0)
        
        if side == 'buy':
            text = (
                f"<b style='font-size:18px'>{name}</b><br>"
                f"<b style='font-size:20px'>{pct:+.1f}%</b><br>"
                f"<span style='font-size:14px'>🟢 خرید: {cnt:,} نفر</span><br>"
                f"<span style='font-size:13px'>حجم: {fmt_map(vol)}</span><br>"
                f"<span style='font-size:12px'>قیمت: {q_price:,}</span>"
            )
        elif side == 'sell':
            text = (
                f"<b style='font-size:18px'>{name}</b><br>"
                f"<b style='font-size:20px'>{pct:+.1f}%</b><br>"
                f"<span style='font-size:14px'>🔴 فروش: {cnt:,} نفر</span><br>"
                f"<span style='font-size:13px'>حجم: {fmt_map(vol)}</span><br>"
                f"<span style='font-size:12px'>قیمت: {q_price:,}</span>"
            )
        else:
            text = (
                f"<b style='font-size:18px'>{name}</b><br>"
                f"<b style='font-size:20px'>{pct:+.1f}%</b><br>"
                f"<span style='font-size:14px'>⚪ متعادل</span>"
            )
        
        hover = (
            f"<b style='font-size:16px'>{name}</b> | {s['type']} | {s['exchange']}<br>"
            f"━━━━━━━━━━━━━━━━━━━━<br>"
            f"💰 <b>قیمت پایانی:</b> {price:,.0f} ریال<br>"
            f"📊 <b>تغییر:</b> {s['change_amount']:+,.0f} ({pct:+.2f}%)<br>"
            f"━━━━━━━━━━━━━━━━━━━━<br>"
            f"📈 <b>بیشترین:</b> {s['high']:,.0f} | <b>کمترین:</b> {s['low']:,.0f}<br>"
            f"📦 <b>حجم معاملات:</b> {fmt_map(s['volume'])}<br>"
            f"💎 <b>ارزش معاملات:</b> {fmt_map(val)}<br>"
            f"🔄 <b>تعداد معاملات:</b> {s['trade_count']:,}<br>"
            f"━━━━━━━━━━━━━━━━━━━━<br>"
        )
        
        if side == 'buy':
            hover += (
                f"🟢 <b>صف خرید:</b> {cnt:,} نفر<br>"
                f"   قیمت: {q_price:,} | حجم: {fmt_map(vol)}<br>"
            )
        elif side == 'sell':
            hover += (
                f"🔴 <b>صف فروش:</b> {cnt:,} نفر<br>"
                f"   قیمت: {q_price:,} | حجم: {fmt_map(vol)}<br>"
            )
        else:
            hover += f"⚪ <b>وضعیت:</b> متعادل<br>"
        
        hover += (
            f"━━━━━━━━━━━━━━━━━━━━<br>"
            f"🟢 خریداران: {s.get('bid_count', 0):,} | 🔴 فروشندگان: {s.get('ask_count', 0):,}<br>"
            f"📋 <b>وضعیت:</b> {s['state']}<br>"
            f"🏢 <b>نام کامل:</b> {s['full_name']}"
        )
        
        rows.append({
            'name': name,
            'pct': pct,
            'value': val,
            'text': text,
            'hover': hover
        })
    
    df = pd.DataFrame(rows)
    
    fig = go.Figure(go.Treemap(
        labels=df['name'],
        parents=[''] * len(df),
        values=df['value'],
        texttemplate='%{customdata[0]}',
        textposition="middle center",
        textfont=dict(size=14, color='white', family='Tahoma'),
        marker=dict(
            colors=df['pct'],
            colorscale=[
                [0.0, 'rgb(180, 0, 0)'],
                [0.3, 'rgb(255, 60, 60)'],
                [0.5, 'rgb(255, 255, 255)'],
                [0.7, 'rgb(60, 200, 60)'],
                [1.0, 'rgb(0, 120, 0)']
            ],
            cmid=0,
            showscale=True,
            colorbar=dict(
                title=dict(text="درصد تغییر", font=dict(size=16, color='white')),
                tickfont=dict(size=14, color='white'),
                tickformat='.1f',
                ticksuffix='%',
                thickness=20,
                len=0.9,
                x=1.02
            )
        ),
        customdata=np.column_stack((df['text'],)),
        hovertemplate='%{hovertext}<extra></extra>',
        hovertext=df['hover'],
        textinfo="text",
        hoverlabel=dict(
            bgcolor='rgba(20, 25, 35, 0.97)',
            font=dict(size=14, color='white', family='Tahoma'),
            bordercolor='rgba(74, 144, 226, 0.5)',
            align='auto'
        ),
        pathbar=dict(visible=False)
    ))
    
    fig.update_layout(
        title=dict(
            text="📊 نقشه بازار سهام",
            font=dict(size=28, color='white', family='Tahoma'),
            x=0.5,
            xanchor='center'
        ),
        height=750,
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        margin=dict(t=80, l=20, r=20, b=20)
    )
    
    return fig

def render_market_map():
    """رندر کامل نقشه بازار - این تابع رو در انتهای کد اصلی صدا بزن"""
    st.markdown("---")
    st.markdown("## 📊 نقشه بازار سهام")
    
    # دریافت و پردازش داده‌ها
    stock_data = {}
    for s in STOCKS_MAP:
        raw = fetch_map(s['url'])
        if raw:
            parsed = parse_map(raw)
            if parsed:
                stock_data[s['name']] = parsed
    
    # نمایش خلاصه وضعیت

    
    # نمایش نمودار
    fig = make_map_chart(stock_data)
    st.plotly_chart(
        fig,
        use_container_width=True,
        config={'displayModeBar': False}
    )
# ============================================
# تنظیمات صفحه Streamlit
# ============================================
st.set_page_config(
    page_title="داشبورد Covered Call DITM",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .stDataFrame {
        font-size: 13px;
    }
    .filter-header {
        font-size: 18px;
        font-weight: bold;
        color: #1f77b4;
        margin-bottom: 10px;
        padding: 10px;
        background-color: #f0f2f6;
        border-radius: 5px;
    }
    .update-time {
        font-size: 16px;
        font-weight: bold;
        color: #1f77b4;
        text-align: center;
        padding: 8px;
        background-color: #f0f2f6;
        border-radius: 5px;
        margin-bottom: 10px;
    }
    .active-filter {
        background-color: #e3f2fd;
        padding: 10px;
        border-radius: 5px;
        border-left: 4px solid #1f77b4;
        margin-bottom: 5px;
    }
    .sidebar-filter {
        background-color: #f8f9fa;
        padding: 15px;
        border-radius: 10px;
        margin-bottom: 15px;
        border: 1px solid #dee2e6;
    }
    div[data-testid="stExpander"] div[role="button"] p {
        font-size: 14px;
        font-weight: bold;
    }
</style>
""", unsafe_allow_html=True)

# ============================================
# تنظیمات اتصال به دیتابیس
# ============================================
DB_USERNAME = "postgres"
DB_PASSWORD = "*dm42433@#"
DB_HOST = "localhost"
DB_PORT = 5432
DB_NAME = "opsh"

encoded_password = quote_plus(DB_PASSWORD)
DATABASE_URL = f"postgresql://{DB_USERNAME}:{encoded_password}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
"#cbadd3"
# ============================================
# توابع اتصال به دیتابیس
# ============================================
@st.cache_resource
def get_engine():
    return create_engine(
        DATABASE_URL,
        poolclass=NullPool,
        isolation_level="AUTOCOMMIT",
        connect_args={'connect_timeout': 10}
    )

def safe_date_parser(date_str):
    if date_str is None or pd.isna(date_str):
        return pd.NaT
    
    try:
        if isinstance(date_str, str):
            persian_numbers = '۰۱۲۳۴۵۶۷۸۹'
            english_numbers = '0123456789'
            for p, e in zip(persian_numbers, english_numbers):
                date_str = date_str.replace(p, e)
            
            parts = date_str.replace('/', '-').replace(' ', '-').split('-')
            parts = [p.strip() for p in parts if p.strip()]
            
            if len(parts) == 3:
                year = int(parts[0])
                month = int(parts[1])
                day = int(parts[2])
                
                if month >= 1 and month <= 6:
                    max_day = 31
                elif month >= 7 and month <= 11:
                    max_day = 30
                elif month == 12:
                    max_day = 29
                else:
                    return pd.NaT
                
                if day > max_day:
                    day = max_day
                
                return pd.Timestamp(f"{year:04d}-{month:02d}-{day:02d}")
            
        return pd.Timestamp(date_str)
    except:
        return pd.NaT

def fetch_data():
    engine = get_engine()
    query = """
    SELECT 
        "Ticker-C" as ticker,
        "Status-C" as status,
        "Value-C" as value,
        "NotionalValue-C" as notional_value,
        "ClosePrice-C" as close_price_option,
        "LastPrice-C" as last_price_option,
        "BidPrice-C" as bid_price_option,
        "AskPrice-C" as ask_price_option,
        "StrikePrice" as strike_price,
        "DaysToMaturity" as days_to_maturity,
        "EndDate" as end_date,
        "LastPrice-UA" as last_price_ua,
        "Ticker-UA" as ticker_ua
    FROM kol
    """
    
    try:
        with engine.connect() as conn:
            df = pd.read_sql_query(text(query), conn)
        
        numeric_columns = [
            'value', 'notional_value', 'close_price_option', 
            'last_price_option', 'bid_price_option', 'ask_price_option',
            'strike_price', 'days_to_maturity', 'last_price_ua'
        ]
        
        for col in numeric_columns:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')
        
        if 'end_date' in df.columns:
            df['end_date'] = df['end_date'].apply(
                lambda x: safe_date_parser(str(x)) if pd.notna(x) else pd.NaT
            )
        
        return df
    except Exception as e:
        st.error(f"خطا در خواندن داده‌ها: {e}")
        return pd.DataFrame()
def fetch_queue_tickers():
    """
    خواندن نمادهایی که دارایی پایه اونها صف خرید یا صف فروش هستن از جدول market
    - BQ_Value != 0 → صف خرید
    - SQ_Value != 0 → صف فروش
    نرمال‌سازی: حذف اعداد از انتهای نماد (فملی3 -> فملی)
    """
    engine = get_engine()
    query = """
    SELECT 
        "Ticker", 
        CAST("BQ_Value" AS TEXT) as bq,
        CAST("SQ_Value" AS TEXT) as sq
    FROM market
    WHERE "Ticker" IS NOT NULL
    """
    
    try:
        with engine.connect() as conn:
            df = pd.read_sql_query(text(query), conn)
        
        if df.empty:
            return set(), set()
        
        import re
        buy_queue = set()
        sell_queue = set()
        
        for _, row in df.iterrows():
            ticker = str(row['Ticker']).strip()
            if not ticker:
                continue
            
            # نرمال‌سازی نماد (حذف اعداد انتهایی)
            normalized_ticker = re.sub(r'\d+$', '', ticker).strip()
            if not normalized_ticker:
                continue
            
            # بررسی صف خرید
            bq = str(row['bq']).strip() if pd.notna(row['bq']) else ''
            try:
                if bq and float(bq) != 0:
                    buy_queue.add(normalized_ticker)
            except (ValueError, TypeError):
                if bq and bq not in ('', '0', '0.0', '0.00', 'None'):
                    buy_queue.add(normalized_ticker)
            
            # بررسی صف فروش
            sq = str(row['sq']).strip() if pd.notna(row['sq']) else ''
            try:
                if sq and float(sq) != 0:
                    sell_queue.add(normalized_ticker)
            except (ValueError, TypeError):
                if sq and sq not in ('', '0', '0.0', '0.00', 'None'):
                    sell_queue.add(normalized_ticker)
        
        return buy_queue, sell_queue
    except Exception as e:
        st.warning(f"خطا در خواندن جدول market: {e}")
        return set(), set()


def extract_base_ticker(option_ticker):
    """
    استخراج نماد دارایی پایه از نماد قرارداد اختیار
    مثال: ضخودرو4012 -> خودرو | ضفملی4011 -> فملی
    """
    if pd.isna(option_ticker):
        return ''
    
    ticker = str(option_ticker).strip()
    
    # حذف پیشوند "ض" یا "ضهرم" یا حروف اضافی اول
    # فرمت معمول: ض + نماد پایه + شماره قرارداد
    # مثال: ضخودرو4012 -> خودرو
    
    # حذف "ض" از ابتدا
    if ticker.startswith('ض'):
        ticker = ticker[1:]
    
    # حذف اعداد از انتها
    import re
    ticker = re.sub(r'\d+$', '', ticker).strip()
    
    return ticker
# ============================================
# توابع محاسباتی Covered Call
# ============================================
def calculate_covered_call_metrics(df):
    """
    محاسبه متریک‌های Covered Call با کارمزد
    کارمزد: اهرمی 0.46% - سهام 1.25%
    بازدهی: (K - (S - C + commission)) / (S - C + commission) × 100
    حاشیه امنیت: (S / K - 1) × 100
    """
    result_df = df.copy()
    
    S = result_df['last_price_ua']
    K = result_df['strike_price']
    days = result_df['days_to_maturity']
    
    C_bid = result_df['bid_price_option']
    C_ask = result_df['ask_price_option']
    C_last = result_df['last_price_option']
    
    # تعیین درصد کارمزد
    commission_percent = np.where(
        result_df['ticker'].astype(str).str.contains('ضهرم', case=False, na=False),
        0.46,
        1.25
    )
    
    # محاسبه مبلغ کارمزد
    commission_amount = (commission_percent * S) / 100
    
    result_df['commission_percent'] = commission_percent
    result_df['commission_amount'] = commission_amount
    
    # قیمت تمام شده = S - C
    cost_basis_bid = S - C_bid
    cost_basis_ask = S - C_ask
    cost_basis_last = S - C_last
    
    # هزینه کل = قیمت تمام شده + کارمزد
    total_cost_bid = cost_basis_bid + commission_amount
    total_cost_ask = cost_basis_ask + commission_amount
    total_cost_last = cost_basis_last + commission_amount
    
    # بازدهی حداکثر
    result_df['max_return_bid_pct'] = np.where(
        (total_cost_bid > 0) & (total_cost_bid.notna()),
        ((K - total_cost_bid) / total_cost_bid) * 100,
        np.nan
    )
    
    result_df['max_return_ask_pct'] = np.where(
        (total_cost_ask > 0) & (total_cost_ask.notna()),
        ((K - total_cost_ask) / total_cost_ask) * 100,
        np.nan
    )
    
    result_df['max_return_last_pct'] = np.where(
        (total_cost_last > 0) & (total_cost_last.notna()),
        ((K - total_cost_last) / total_cost_last) * 100,
        np.nan
    )
    
    # بازدهی سالانه
    result_df['annual_return_bid_pct'] = np.where(
        (days > 0) & (days.notna()) & (result_df['max_return_bid_pct'].notna()),
        (np.power(1 + result_df['max_return_bid_pct'] / 100, 365 / days) - 1) * 100,
        np.nan
    )
    
    result_df['annual_return_ask_pct'] = np.where(
        (days > 0) & (days.notna()) & (result_df['max_return_ask_pct'].notna()),
        (np.power(1 + result_df['max_return_ask_pct'] / 100, 365 / days) - 1) * 100,
        np.nan
    )
    
    result_df['annual_return_last_pct'] = np.where(
        (days > 0) & (days.notna()) & (result_df['max_return_last_pct'].notna()),
        (np.power(1 + result_df['max_return_last_pct'] / 100, 365 / days) - 1) * 100,
        np.nan
    )
    
    # قیمت سر به سر
    result_df['breakeven_price'] = S - C_last
    
    # حاشیه امنیت = (S/K - 1) × 100
    # حاشیه امنیت = (K - S) / S × 100 × -1
    result_df['safety_margin_pct'] = np.where(
        (K > 0) & (K.notna()) & (S > 0) & (S.notna()),
        ((K - S) / S) * 100 * -1,
        np.nan
    )
    
    # پاکسازی مقادیر نامعتبر
    for col in result_df.columns:
        if 'pct' in col:
            result_df[col] = result_df[col].replace([np.inf, -np.inf], np.nan)
            result_df[col] = result_df[col].clip(-1000, 1000)
    
    return result_df

# ============================================
# تابع اعمال فیلترها
# ============================================
def apply_filters(df, active_filters):
    filtered_df = df.copy()
    
    for filter_item in active_filters:
        col = filter_item['column']
        if col not in filtered_df.columns:
            continue
        
        try:
            # فیلترهای متنی
            if filter_item.get('filter_type') == 'text':
                text_val = filter_item.get('text', '')
                if text_val and str(text_val).strip():
                    filtered_df = filtered_df[
                        filtered_df[col].astype(str).str.contains(
                            str(text_val), case=False, na=False
                        )
                    ]
            # فیلترهای عددی
            else:
                min_val = filter_item.get('min')
                max_val = filter_item.get('max')
                
                if min_val is not None and str(min_val).strip() != '':
                    filtered_df = filtered_df[filtered_df[col] >= float(min_val)]
                if max_val is not None and str(max_val).strip() != '':
                    filtered_df = filtered_df[filtered_df[col] <= float(max_val)]
        except:
            continue
    
    return filtered_df
"#F8AA00"
# ============================================
# تابع رنگ‌آمیزی - YTM Last و YTM Bid
# ============================================
def style_dataframe(df, buy_queue_flags=None, sell_queue_flags=None):
    """
    رنگ‌آمیزی سلول‌ها
    - YTM: بر اساس مقدار
    - ستون نماد: صف خرید = بنفش، صف فروش = قرمز
    """
    def color_ytm(val, col_name):
        if 'YTM (Last)' in str(col_name) or 'YTM (Bid)' in str(col_name):
            try:
                num_val = float(str(val).replace('%', '').replace(',', ''))
                if num_val > 75:
                    return 'background-color: #006100; color: white; font-weight: bold'
                elif num_val > 55:
                    return 'background-color: #2e8b57; color: white; font-weight: bold'
                elif num_val > 25:
                    return 'background-color: #90ee90; color: #006100'
            except:
                pass
        return ''
    
    # ریست ایندکس
    df = df.reset_index(drop=True)
    
    styled = df.style
    
    # اعمال رنگ‌آمیزی YTM به همه ستون‌ها
    for col in df.columns:
        styled = styled.map(
            lambda x, col=col: color_ytm(x, col),
            subset=[col]
        )
    
    # ============================================
    # رنگ‌آمیزی فقط ستون «نماد»
    # ============================================
    if buy_queue_flags is not None and sell_queue_flags is not None:
        if len(buy_queue_flags) == len(df) and len(sell_queue_flags) == len(df):
            
            # پیدا کردن نام ستون نماد (فارسی)
            ticker_col_name = None
            for col in df.columns:
                if col == 'نماد':
                    ticker_col_name = col
                    break
            
            if ticker_col_name is not None:
                def color_ticker_cell(val):
                    # پیدا کردن ایندکس این سلول
                    # از طریق مقایسه مقدار و موقعیت
                    return ''
                
                # روش بهتر: استفاده از applymap روی ستون نماد
                # ولی چون applymap ایندکس نداره، از apply با axis=0 استفاده می‌کنیم
                
                def style_ticker_column(series):
                    """رنگ‌آمیزی هر سلول ستون نماد بر اساس فلگ‌ها"""
                    styles = []
                    for i, val in enumerate(series):
                        if i < len(buy_queue_flags) and buy_queue_flags[i]:
                            styles.append('background-color: #7DC1E9; color: white; font-weight: bold')
                        elif i < len(sell_queue_flags) and sell_queue_flags[i]:
                            styles.append('background-color: #F8AA00; color: white; font-weight: bold')
                        else:
                            styles.append('')
                    return styles
                
                styled = styled.apply(
                    style_ticker_column,
                    subset=[ticker_col_name],
                    axis=0
                )
    
    return styled
# ============================================
# تعریف ستون‌های قابل فیلتر (محدود شده)
# ============================================
FILTERABLE_COLUMNS = {
    'ticker': {'label': 'نماد', 'type': 'text'},
    'status': {'label': 'وضعیت', 'type': 'text'},
    'days_to_maturity': {'label': 'DTM', 'type': 'numeric'},
    'value': {'label': 'ارزش معاملات', 'type': 'numeric'},
    'max_return_last_pct': {'label': 'بازدهی (Last) %', 'type': 'numeric'},
    'max_return_bid_pct': {'label': 'بازدهی (Bid) %', 'type': 'numeric'},
    'max_return_ask_pct': {'label': 'بازدهی (Ask) %', 'type': 'numeric'},
    'annual_return_last_pct': {'label': 'YTM (Last) %', 'type': 'numeric'},
    'annual_return_bid_pct': {'label': 'YTM (Bid) %', 'type': 'numeric'},
    'annual_return_ask_pct': {'label': 'YTM (Ask) %', 'type': 'numeric'},
    'safety_margin_pct': {'label': 'حاشیه امنیت %', 'type': 'numeric'},

}





# ============================================
# اصلی برنامه
# ============================================
def main():
    st.title("📊 داشبورد Covered Call DITM")
    
    # Session state
    if 'active_filters' not in st.session_state:
        st.session_state.active_filters = []
    if 'last_update_time' not in st.session_state:
        st.session_state.last_update_time = datetime.now()
    if 'show_filter_adder' not in st.session_state:
        st.session_state.show_filter_adder = False
    if 'editing_filter_index' not in st.session_state:
        st.session_state.editing_filter_index = None
    if 'selected_strategy' not in st.session_state:
        st.session_state.selected_strategy = 'covered_call'
    
    # ============================================
    # Sidebar - فیلترهای پیشفرض
    # ============================================
    with st.sidebar:
        st.header("⚙️ فیلترهای پیشفرض")
        
        st.markdown("---")
        
        # فیلتر ارزش معاملات
        st.markdown('<div class="sidebar-filter">', unsafe_allow_html=True)
        st.markdown("**💰 ارزش معاملات (تومان)**")
        
        value_options = {
            "۳ میلیارد تومان": 3_000_000_000,
            "۱۰ میلیارد تومان": 10_000_000_000,
            "۳۰ میلیارد تومان": 30_000_000_000,
            "مقدار دلخواه": "custom"
        }
        
        selected_value_option = st.selectbox(
            "انتخاب مقدار",
            options=list(value_options.keys()),
            index=1,  # پیشفرض ۱۰ میلیارد
            key="value_select"
        )
        
        if selected_value_option == "مقدار دلخواه":
            custom_value = st.number_input(
                "ارزش معاملات (تومان)",
                min_value=0,
                value=10000000000,
                step=1000000000,
                format="%d",
                key="custom_value"
            )
            value_filter = custom_value
        else:
            value_filter = value_options[selected_value_option]
        
        st.session_state.value_filter = value_filter
        st.markdown('</div>', unsafe_allow_html=True)
        
        st.markdown("---")
        
        # فیلتر حاشیه امنیت
        st.markdown('<div class="sidebar-filter">', unsafe_allow_html=True)
        st.markdown("**🛡️ حداقل حاشیه امنیت (%)**")
        
        safety_margin = st.slider(
            "حاشیه امنیت",
            min_value=-50.0,
            max_value=100.0,
            value=15.0,
            step=0.5,
            key="safety_margin_slider"
        )
        st.session_state.safety_margin_filter = safety_margin
        st.markdown('</div>', unsafe_allow_html=True)
        
        st.markdown("---")
        
        # فیلتر YTM Bid
        st.markdown('<div class="sidebar-filter">', unsafe_allow_html=True)
        st.markdown("**📈 حداقل YTM (Bid) (%)**")
        
        ytm_bid_min = st.slider(
            "YTM Bid",
            min_value=-100.0,
            max_value=500.0,
            value=50.0,
            step=1.0,
            key="ytm_bid_slider"
        )
        st.session_state.ytm_bid_filter = ytm_bid_min
        st.markdown('</div>', unsafe_allow_html=True)
        
        st.markdown("---")
        
        # فیلتر وضعیت (ITM)
        st.markdown('<div class="sidebar-filter">', unsafe_allow_html=True)
        st.markdown("**📌 وضعیت قرارداد**")
        
        status_options = ["همه", "ITM", "OTM", "ATM"]
        selected_status = st.selectbox(
            "وضعیت",
            options=status_options,
            index=1,  # پیشفرض ITM
            key="status_select"
        )
        st.session_state.status_filter = selected_status
        st.markdown('</div>', unsafe_allow_html=True)
        
        st.markdown("---")
        
        # تنظیمات بروزرسانی
        st.header("🔄 تنظیمات")
        
        refresh_rate = st.slider(
            "بروزرسانی خودکار (ثانیه)",
            min_value=10,
            max_value=300,
            value=30,
            step=10
        )
        
        if st.button("🔄 بروزرسانی دستی", use_container_width=True):
            st.cache_data.clear()
            st.session_state.last_update_time = datetime.now()
            st.rerun()
        
        if st.button("🗑️ حذف فیلترهای پیشرفته", use_container_width=True):
            st.session_state.active_filters = []
            st.session_state.show_filter_adder = False
            st.session_state.editing_filter_index = None
            st.rerun()
        
        st.markdown("---")
        
        with st.spinner("در حال بارگذاری..."):
            raw_data = fetch_data()
        
        if not raw_data.empty:
            full_data = calculate_covered_call_metrics(raw_data)
            st.info(f"📈 کل قراردادها: {len(full_data):,}")
            
            if st.session_state.active_filters:
                st.success(f"🔍 فیلترهای فعال: {len(st.session_state.active_filters)}")
    
    # ============================================
    # استراتژی‌های موجود
    # ============================================
    strategies = {
        'covered_call': '📈 Covered Call',
        'protective_put': '🛡️ Protective Put',
        'bull_call_spread': '🐂 Bull Call Spread',
        'bear_put_spread': '🐻 Bear Put Spread',
        'iron_condor': '🦅 Iron Condor',
        'butterfly': '🦋 Butterfly',
        'calendar_spread': '📅 Calendar Spread',
        'straddle': '🎯 Straddle',
        'strangle': '⚡ Strangle'
    }
    
    # نمایش زمان بروزرسانی
    st.markdown(
        f"<div class='update-time'>🕐 آخرین بروزرسانی: {st.session_state.last_update_time.strftime('%H:%M:%S')} | "
        f"📅 {st.session_state.last_update_time.strftime('%Y-%m-%d')}</div>",
        unsafe_allow_html=True
    )
    
    # ============================================
    # دکمه‌های سگمنتیشن استراتژی
    # ============================================
    st.markdown("### 🎯 انتخاب استراتژی")
    
    strategy_cols = st.columns(5)
    strategy_items = list(strategies.items())
    
    for i, (key, label) in enumerate(strategy_items):
        col_idx = i % 5
        if i < 5:
            with strategy_cols[col_idx]:
                if st.button(
                    label,
                    key=f"strategy_{key}",
                    use_container_width=True,
                    type="primary" if st.session_state.selected_strategy == key else "secondary"
                ):
                    st.session_state.selected_strategy = key
                    st.rerun()
    
    if len(strategy_items) > 5:
        strategy_cols_2 = st.columns(4)
        for i, (key, label) in enumerate(strategy_items[5:]):
            with strategy_cols_2[i]:
                if st.button(
                    label,
                    key=f"strategy_{key}_2",
                    use_container_width=True,
                    type="primary" if st.session_state.selected_strategy == key else "secondary"
                ):
                    st.session_state.selected_strategy = key
                    st.rerun()
    
    st.markdown("---")
    
    # نمایش استراتژی فعال
    active_strategy_label = strategies.get(st.session_state.selected_strategy, 'Unknown')
    st.markdown(f"**🟢 استراتژی فعال: {active_strategy_label}**")
    
    # ============================================
    # بارگذاری داده‌ها
    # ============================================
    current_data = fetch_data()
    
    if not current_data.empty:
        calculated_data = calculate_covered_call_metrics(current_data)
        
        # ============================================
        # تشخیص صف خرید و صف فروش دارایی پایه
        # ============================================
        buy_queue_tickers, sell_queue_tickers = fetch_queue_tickers()
        
        # دیباگ - نمایش نمادهای صف فروش
        # st.write("نمادهای صف فروش:", sorted(sell_queue_tickers))
        
        # استفاده از ستون Ticker-UA (اگه وجود داره)
        if 'ticker_ua' in calculated_data.columns:
            calculated_data['base_ticker'] = calculated_data['ticker_ua'].astype(str).str.strip()
        else:
            # در غیر این صورت از ticker قرارداد استخراج کن
            calculated_data['base_ticker'] = calculated_data['ticker'].apply(extract_base_ticker)
        
        # نرمال‌سازی base_ticker (حذف اعداد انتهایی در صورت وجود)
        import re
        calculated_data['base_ticker'] = calculated_data['base_ticker'].apply(
            lambda x: re.sub(r'\d+$', '', str(x)).strip() if pd.notna(x) else ''
        )
        
        # بررسی صف خرید بودن
        calculated_data['is_base_in_buy_queue'] = calculated_data['base_ticker'].apply(
            lambda x: x in buy_queue_tickers if x else False
        )
        
        # بررسی صف فروش بودن
        calculated_data['is_base_in_sell_queue'] = calculated_data['base_ticker'].apply(
            lambda x: x in sell_queue_tickers if x else False
        )
        # ============================================
        # اعمال فیلترهای پیشفرض سایدبار
        # ============================================
        filtered_data = calculated_data.copy()
        
        # فیلتر ارزش معاملات
        if hasattr(st.session_state, 'value_filter'):
            filtered_data = filtered_data[filtered_data['value'] >= st.session_state.value_filter]
        
        # فیلتر حاشیه امنیت
        if hasattr(st.session_state, 'safety_margin_filter'):
            filtered_data = filtered_data[filtered_data['safety_margin_pct'] >= st.session_state.safety_margin_filter]
        
        # فیلتر YTM Bid
        if hasattr(st.session_state, 'ytm_bid_filter'):
            filtered_data = filtered_data[filtered_data['annual_return_bid_pct'] >= st.session_state.ytm_bid_filter]
        
        # فیلتر وضعیت
        if hasattr(st.session_state, 'status_filter') and st.session_state.status_filter != "همه":
            if st.session_state.status_filter == "ITM":
                filtered_data = filtered_data[filtered_data['last_price_ua'] > filtered_data['strike_price']]
            elif st.session_state.status_filter == "OTM":
                filtered_data = filtered_data[filtered_data['last_price_ua'] < filtered_data['strike_price']]
            elif st.session_state.status_filter == "ATM":
                filtered_data = filtered_data[
                    abs(filtered_data['last_price_ua'] - filtered_data['strike_price']) / filtered_data['strike_price'] < 0.02
                ]
        
        # ============================================
        # بخش فیلترهای پیشرفته
        # ============================================
        st.markdown('<div class="filter-header">🔍 فیلترهای پیشرفته</div>', unsafe_allow_html=True)
        
        # نمایش فیلترهای فعال با قابلیت ویرایش
        if st.session_state.active_filters:
            st.markdown("**فیلترهای فعال:**")
            
            for idx, filter_item in enumerate(st.session_state.active_filters):
                is_editing = (st.session_state.editing_filter_index == idx)
                
                with st.expander(
                    f"{'✏️ در حال ویرایش - ' if is_editing else ''}{filter_item['label']} | "
                    f"{'متن: ' + str(filter_item.get('text', '')) if filter_item.get('filter_type') == 'text' else 'حداقل: ' + str(filter_item.get('min', 'نامحدود')) + ' | حداکثر: ' + str(filter_item.get('max', 'نامحدود'))}",
                    expanded=is_editing
                ):
                    col1, col2, col3 = st.columns([2, 2, 1])
                    
                    if is_editing:
                        if filter_item.get('filter_type') == 'text':
                            with col1:
                                new_text = st.text_input(
                                    "متن جستجو",
                                    value=filter_item.get('text', ''),
                                    key=f"edit_text_{idx}"
                                )
                            with col2:
                                if st.button("💾 ذخیره تغییرات", key=f"save_text_{idx}", use_container_width=True):
                                    st.session_state.active_filters[idx]['text'] = new_text
                                    st.session_state.editing_filter_index = None
                                    st.rerun()
                        else:
                            with col1:
                                new_min = st.number_input(
                                    "حداقل",
                                    value=float(filter_item.get('min')) if filter_item.get('min') and str(filter_item.get('min', '')).strip() else None,
                                    step=1.0,
                                    format="%.2f",
                                    key=f"edit_min_{idx}"
                                )
                            with col2:
                                new_max = st.number_input(
                                    "حداکثر",
                                    value=float(filter_item.get('max')) if filter_item.get('max') and str(filter_item.get('max', '')).strip() else None,
                                    step=1.0,
                                    format="%.2f",
                                    key=f"edit_max_{idx}"
                                )
                            with col3:
                                st.markdown("<br>", unsafe_allow_html=True)
                                if st.button("💾 ذخیره", key=f"save_num_{idx}", use_container_width=True):
                                    st.session_state.active_filters[idx]['min'] = new_min if new_min is not None and not np.isnan(new_min) else None
                                    st.session_state.active_filters[idx]['max'] = new_max if new_max is not None and not np.isnan(new_max) else None
                                    st.session_state.editing_filter_index = None
                                    st.rerun()
                        
                        with col3:
                            if st.button("❌ لغو", key=f"cancel_edit_{idx}", use_container_width=True):
                                st.session_state.editing_filter_index = None
                                st.rerun()
                    else:
                        with col1:
                            if st.button("✏️ ویرایش", key=f"edit_btn_{idx}", use_container_width=True):
                                st.session_state.editing_filter_index = idx
                                st.rerun()
                        with col2:
                            if st.button("🗑️ حذف", key=f"delete_btn_{idx}", use_container_width=True):
                                st.session_state.active_filters.pop(idx)
                                st.session_state.editing_filter_index = None
                                st.rerun()
            
            st.markdown("---")
        
        # دکمه افزودن فیلتر جدید
        col1, col2, col3 = st.columns([1, 2, 1])
        with col1:
            if not st.session_state.show_filter_adder:
                if st.button("➕ افزودن فیلتر جدید", use_container_width=True, type="primary"):
                    st.session_state.show_filter_adder = True
                    st.session_state.editing_filter_index = None
                    st.rerun()
            else:
                if st.button("✖️ بستن فرم", use_container_width=True):
                    st.session_state.show_filter_adder = False
                    st.rerun()
        
        # فرم افزودن فیلتر جدید
        if st.session_state.show_filter_adder:
            st.markdown("---")
            st.markdown("**⚡ افزودن فیلتر جدید:**")
            
            col1, col2, col3 = st.columns([2, 2, 2])
            
            with col1:
                selected_column = st.selectbox(
                    "انتخاب ستون",
                    options=list(FILTERABLE_COLUMNS.keys()),
                    format_func=lambda x: FILTERABLE_COLUMNS[x]['label'],
                    key="new_filter_column"
                )
            
            filter_type = FILTERABLE_COLUMNS[selected_column]['type']
            
            if filter_type == 'text':
                with col2:
                    search_text = st.text_input(
                        "متن جستجو",
                        key="new_filter_text",
                        placeholder="متن مورد نظر..."
                    )
                with col3:
                    st.markdown("<br>", unsafe_allow_html=True)
                    if st.button("✅ اعمال فیلتر متنی", use_container_width=True):
                        if search_text and search_text.strip():
                            st.session_state.active_filters = [
                                f for f in st.session_state.active_filters 
                                if f['column'] != selected_column
                            ]
                            st.session_state.active_filters.append({
                                'column': selected_column,
                                'label': FILTERABLE_COLUMNS[selected_column]['label'],
                                'filter_type': 'text',
                                'text': search_text,
                                'min': None,
                                'max': None
                            })
                            st.session_state.show_filter_adder = False
                            st.rerun()
            else:
                with col2:
                    min_value = st.number_input(
                        "حداقل",
                        value=None,
                        step=1.0,
                        format="%.2f",
                        key="new_filter_min",
                        placeholder="حداقل مقدار"
                    )
                with col3:
                    max_value = st.number_input(
                        "حداکثر",
                        value=None,
                        step=1.0,
                        format="%.2f",
                        key="new_filter_max",
                        placeholder="حداکثر مقدار"
                    )
                
                col_btn1, col_btn2 = st.columns([1, 1])
                with col_btn1:
                    if st.button("✅ اعمال فیلتر عددی", use_container_width=True):
                        if (min_value is not None and not np.isnan(min_value)) or \
                           (max_value is not None and not np.isnan(max_value)):
                            st.session_state.active_filters = [
                                f for f in st.session_state.active_filters 
                                if f['column'] != selected_column
                            ]
                            st.session_state.active_filters.append({
                                'column': selected_column,
                                'label': FILTERABLE_COLUMNS[selected_column]['label'],
                                'filter_type': 'numeric',
                                'text': None,
                                'min': min_value if min_value is not None and not np.isnan(min_value) else None,
                                'max': max_value if max_value is not None and not np.isnan(max_value) else None
                            })
                            st.session_state.show_filter_adder = False
                            st.rerun()
        
        st.markdown("---")
        
        # ============================================
        # اعمال فیلترهای پیشرفته
        # ============================================
        if st.session_state.active_filters:
            filtered_data = apply_filters(filtered_data, st.session_state.active_filters)
        
        # ============================================
        # آمار کلی
        # ============================================
        col1, col2, col3, col4, col5, col6 = st.columns(6)
        with col1:
            st.metric("📊 تعداد", f"{len(filtered_data):,}")
        with col2:
            avg_ret = filtered_data['max_return_last_pct'].mean()
            st.metric("💰 میانگین بازدهی", f"{avg_ret:.2f}%" if pd.notna(avg_ret) else "N/A")
        with col3:
            avg_ytm_last = filtered_data['annual_return_last_pct'].mean()
            st.metric("📈 میانگین YTM (Last)", f"{avg_ytm_last:.2f}%" if pd.notna(avg_ytm_last) else "N/A")
        with col4:
            avg_ytm_bid = filtered_data['annual_return_bid_pct'].mean()
            st.metric("📈 میانگین YTM (Bid)", f"{avg_ytm_bid:.2f}%" if pd.notna(avg_ytm_bid) else "N/A")
        with col5:
            max_ytm = filtered_data['annual_return_last_pct'].max()
            st.metric("🚀 بهترین YTM (Last)", f"{max_ytm:.2f}%" if pd.notna(max_ytm) else "N/A")
        with col6:
            min_dtm = filtered_data['days_to_maturity'].min()
            st.metric("⏰ کمترین DTM", f"{int(min_dtm):,}" if pd.notna(min_dtm) else "N/A")
        
        st.markdown("---")
        
        # ============================================
        # نمایش جدول
        # ============================================
        if len(filtered_data) > 0:
            all_columns = [
                # مشخصات
                'ticker', 'status', 'strike_price', 'days_to_maturity',
                # حاشیه امنیت
                'safety_margin_pct',
                # بازدهی‌ها
                'max_return_bid_pct', 'max_return_ask_pct', 'max_return_last_pct',
                'annual_return_bid_pct', 'annual_return_ask_pct', 'annual_return_last_pct',
                # قیمت‌ها
                'last_price_ua', 'last_price_option', 'bid_price_option',
                'ask_price_option', 'close_price_option', 'breakeven_price',
                # کارمزد
                'commission_percent', 'commission_amount',
                # ارزش معاملات
                'value', 'notional_value'
            ]
            
            persian_columns = {
                # مشخصات
                'ticker': 'نماد',
                'status': 'وضعیت',
                'strike_price': 'قیمت اعمال',
                'days_to_maturity': 'DTM',

                # حاشیه امنیت
                'safety_margin_pct': 'حاشیه امنیت %',

                # بازدهی‌ها
                'max_return_bid_pct': 'بازدهی (Bid) %',
                'max_return_ask_pct': 'بازدهی (Ask) %',
                'max_return_last_pct': 'بازدهی (Last) %',
                'annual_return_bid_pct': 'YTM (Bid) %',
                'annual_return_ask_pct': 'YTM (Ask) %',
                'annual_return_last_pct': 'YTM (Last) %',

                # قیمت‌ها
                'last_price_ua': 'قیمت دارایی پایه',
                'last_price_option': 'آخرین قیمت',
                'bid_price_option': 'Bid',
                'ask_price_option': 'Ask',
                'close_price_option': 'قیمت پایانی',
                'breakeven_price': 'قیمت سر به سر',

                # کارمزد
                'commission_percent': 'کارمزد (%)',
                'commission_amount': 'مبلغ کارمزد',

                # ارزش معاملات
                'value': 'ارزش معاملات',
                'notional_value': 'ارزش مفهومی',
            }
            
            existing_columns = [col for col in all_columns if col in filtered_data.columns]
            
            # اضافه کردن ستون‌های کمکی برای تشخیص صف خرید و صف فروش
            extra_cols = ['is_base_in_buy_queue', 'is_base_in_sell_queue']
            cols_to_copy = existing_columns + [c for c in extra_cols if c in filtered_data.columns and c not in existing_columns]
            
            display_df_full = filtered_data[cols_to_copy].copy()
            
            if 'annual_return_last_pct' in display_df_full.columns:
                display_df_full = display_df_full.sort_values('annual_return_last_pct', ascending=False)
            
            # استخراج فلگ‌های صف خرید و صف فروش بعد از مرتب‌سازی
            buy_queue_flags = display_df_full['is_base_in_buy_queue'].tolist() if 'is_base_in_buy_queue' in display_df_full.columns else None
            sell_queue_flags = display_df_full['is_base_in_sell_queue'].tolist() if 'is_base_in_sell_queue' in display_df_full.columns else None
            
            # حالا display_df رو با ستون‌های نمایشی بساز
            display_df = display_df_full[existing_columns].copy()
            
            # فرمت‌دهی
            # فرمت‌دهی
            for col in ['max_return_bid_pct', 'max_return_ask_pct', 'max_return_last_pct',
                       'annual_return_bid_pct', 'annual_return_ask_pct', 'annual_return_last_pct',
                       'safety_margin_pct']:
                if col in display_df.columns:
                    display_df[col] = display_df[col].apply(
                        lambda x: f"{x:.2f}" if pd.notna(x) and np.isfinite(x) else "N/A"
                    )
            
            for col in ['value', 'notional_value']:
                if col in display_df.columns:
                    display_df[col] = display_df[col].apply(
                        lambda x: f"{x:,.0f}" if pd.notna(x) and np.isfinite(x) else "N/A"
                    )
            
            for col in ['close_price_option', 'last_price_option', 'bid_price_option', 
                       'ask_price_option', 'strike_price', 'last_price_ua', 
                       'breakeven_price', 'commission_amount']:
                if col in display_df.columns:
                    display_df[col] = display_df[col].apply(
                        lambda x: f"{x:,.0f}" if pd.notna(x) and np.isfinite(x) else "N/A"
                    )
            
            if 'days_to_maturity' in display_df.columns:
                display_df['days_to_maturity'] = display_df['days_to_maturity'].apply(
                    lambda x: f"{int(x):,}" if pd.notna(x) and np.isfinite(x) else "N/A"
                )
            
            if 'commission_percent' in display_df.columns:
                display_df['commission_percent'] = display_df['commission_percent'].apply(
                    lambda x: f"{x:.2f}%" if pd.notna(x) and np.isfinite(x) else "N/A"
                )
            
            display_df.columns = [persian_columns[col] for col in existing_columns]
            
            st.markdown(f"### 📋 نتایج تحلیل {active_strategy_label} (تعداد: {len(display_df):,})")
            
            # راهنما
            guide_msgs = []
            if buy_queue_flags and any(buy_queue_flags):
                count_bq = sum(buy_queue_flags)
                guide_msgs.append(f"🟣 {count_bq} ردیف بنفش = دارایی پایه در صف خرید")
            if sell_queue_flags and any(sell_queue_flags):
                count_sq = sum(sell_queue_flags)
                guide_msgs.append(f"🔴 {count_sq} ردیف قرمز = دارایی پایه در صف فروش")
            
            if guide_msgs:
                st.info(" | ".join(guide_msgs))
            
            styled_df = style_dataframe(display_df, buy_queue_flags, sell_queue_flags)
            
            st.dataframe(
                styled_df,
                use_container_width=True,
                hide_index=True,
                height=650
            )
            
            # استخراج فلگ صف خرید قبل از تغییر نام ستون‌ها
            
            
            display_df.columns = [persian_columns[col] for col in existing_columns]
            
            st.markdown(f"### 📋 نتایج تحلیل {active_strategy_label} (تعداد: {len(display_df):,})")
            
            # راهنما
            if buy_queue_flags and any(buy_queue_flags):
                st.info("🟣 ردیف‌های بنفش = دارایی پایه در صف خرید")
            
            styled_df = style_dataframe(display_df, buy_queue_flags)
            
            st.dataframe(
                styled_df,
                use_container_width=True,
                hide_index=True,
                height=650
            )
        else:
            st.warning("⛔ هیچ نتیجه‌ای با این فیلترها یافت نشد!")
    else:
        st.error("❌ خطا در دریافت داده‌ها!")

    render_market_map()
    # بروزرسانی خودکار
    time.sleep(refresh_rate)
    st.session_state.last_update_time = datetime.now()
    st.cache_data.clear()
    st.rerun()

if __name__ == "__main__":
    main()




######################################################################################
