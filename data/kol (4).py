import streamlit as st
import pandas as pd
from fima.Options import download_chain_contracts
from sqlalchemy import create_engine, text
from urllib.parse import quote_plus
from datetime import datetime
import jdatetime
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

# تنظیمات صفحه
st.set_page_config(
    page_title="قراردادهای اختیار معامله",
    page_icon="📊",
    layout="wide"
)

# تنظیمات دیتابیس
DB_USERNAME = "postgres"
DB_PASSWORD = "*dm42433@#"
DB_HOST = "localhost"
DB_PORT = 5432
DB_NAME = "opsh"

# لیست دارایی‌های پایه
UNDERLYING_ASSETS = ["خودرو", "اهرم","شستا","وبملت","خساپا","فملي","وبصادر","وتجارت","ذوب","شپنا","اخابر"]
TABLE_NAME = "kol"
UPDATE_INTERVAL = 100  # ثانیه

def create_db_connection():
    encoded_password = quote_plus(DB_PASSWORD)
    connection_string = f"postgresql://{DB_USERNAME}:{encoded_password}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
    engine = create_engine(connection_string, pool_size=5, max_overflow=10, pool_pre_ping=True)
    return engine

def standardize_date(date_str):
    if isinstance(date_str, str):
        return date_str.replace('-', '/')
    return date_str

def prepare_data_for_db(df):
    df_prepared = df.copy()
    date_columns = ['BeginDate', 'EndDate']
    
    for col in df_prepared.columns:
        sample_values = df_prepared[col].dropna()
        if len(sample_values) > 0:
            first_val = sample_values.iloc[0]
            
            if isinstance(first_val, jdatetime.date):
                df_prepared[col] = df_prepared[col].apply(
                    lambda x: x.strftime('%Y/%m/%d') if isinstance(x, jdatetime.date) else x
                )
            elif col in date_columns and isinstance(first_val, str):
                df_prepared[col] = df_prepared[col].apply(standardize_date)
    
    return df_prepared

def download_single_asset(asset):
    try:
        start_time = time.time()
        chain = download_chain_contracts(
            underlying_ticker=asset,
            j_date=True,
            bsm=False,
            greeks=False ,
            implied_volatility=False,
        )
        elapsed = time.time() - start_time
        if chain is not None and not chain.empty:
            return chain, elapsed, asset
        return None, elapsed, asset
    except Exception as e:
        return None, 0, asset

def get_all_data_parallel():
    all_data = []
    download_times = {}
    
    with ThreadPoolExecutor(max_workers=len(UNDERLYING_ASSETS)) as executor:
        future_to_asset = {
            executor.submit(download_single_asset, asset): asset 
            for asset in UNDERLYING_ASSETS
        }
        
        for future in as_completed(future_to_asset):
            asset = future_to_asset[future]
            try:
                result, elapsed, asset_name = future.result()
                download_times[asset_name] = elapsed
                if result is not None:
                    all_data.append(result)
            except Exception as e:
                st.error(f"خطا در پردازش {asset}: {str(e)}")
    
    if all_data:
        combined_data = pd.concat(all_data, ignore_index=True)
        return combined_data, download_times
    return pd.DataFrame(), download_times

def save_to_database(df, engine):
    try:
        df_ready = prepare_data_for_db(df)
        with engine.begin() as connection:
            connection.execute(text(f"TRUNCATE TABLE {TABLE_NAME}"))
        df_ready.to_sql(TABLE_NAME, engine, if_exists='append', index=False, method='multi', chunksize=1000)
        return True
    except Exception as e:
        st.error(f"❌ خطا در ذخیره‌سازی: {str(e)}")
        return False

def update_data():
    start_time = time.time()
    
    all_data, download_times = get_all_data_parallel()
    
    if not all_data.empty:
        engine = create_db_connection()
        if engine:
            try:
                df_ready = prepare_data_for_db(all_data)
                df_ready.head(0).to_sql(TABLE_NAME, engine, if_exists='fail', index=False)
            except:
                pass
            
            save_start = time.time()
            if save_to_database(all_data, engine):
                save_time = time.time() - save_start
                total_time = time.time() - start_time
                return len(all_data), total_time, download_times, save_time
    return 0, 0, {}, 0

def load_data_from_db():
    """بارگذاری داده‌ها از دیتابیس"""
    try:
        engine = create_db_connection()
        if engine:
            data = pd.read_sql(f"SELECT * FROM {TABLE_NAME}", engine)
            return data
    except:
        pass
    return pd.DataFrame()

# Initialize session state
if 'last_update' not in st.session_state:
    st.session_state.last_update = None
if 'record_count' not in st.session_state:
    st.session_state.record_count = 0
if 'auto_refresh' not in st.session_state:
    st.session_state.auto_refresh = True
if 'update_counter' not in st.session_state:
    st.session_state.update_counter = 0
if 'update_times' not in st.session_state:
    st.session_state.update_times = {}
if 'cached_data' not in st.session_state:
    st.session_state.cached_data = pd.DataFrame()
if 'last_db_load' not in st.session_state:
    st.session_state.last_db_load = None

# بروزرسانی خودکار در پس‌زمینه
if st.session_state.auto_refresh:
    current_time = datetime.now()
    
    # بررسی是否需要 بروزرسانی
    need_update = False
    if st.session_state.last_update is None:
        need_update = True
    elif (current_time - st.session_state.last_update).total_seconds() >= UPDATE_INTERVAL:
        need_update = True
    
    if need_update:
        count, total_time, download_times, save_time = update_data()
        if count > 0:
            st.session_state.last_update = current_time
            st.session_state.record_count = count
            st.session_state.update_counter += 1
            st.session_state.update_times = {
                'total': total_time,
                'download': download_times,
                'save': save_time
            }
            # بارگذاری مجدد داده‌ها از دیتابیس
            st.session_state.cached_data = load_data_from_db()
            st.session_state.last_db_load = current_time

# بارگذاری اولیه داده‌ها
if st.session_state.cached_data.empty and st.session_state.last_update is not None:
    st.session_state.cached_data = load_data_from_db()
    st.session_state.last_db_load = datetime.now()

# رابط کاربری
st.title("📊 قراردادهای اختیار معامله")

# نوار کناری (سایدبار)
with st.sidebar:
    st.header("⚙️ تنظیمات")
    
    # دکمه بروزرسانی دستی
    if st.button("🔄 بروزرسانی دستی", use_container_width=True, type="primary"):
        with st.spinner("⚡ در حال بروزرسانی..."):
            count, total_time, download_times, save_time = update_data()
            if count > 0:
                current_time = datetime.now()
                st.session_state.last_update = current_time
                st.session_state.record_count = count
                st.session_state.update_counter += 1
                st.session_state.update_times = {
                    'total': total_time,
                    'download': download_times,
                    'save': save_time
                }
                # بروزرسانی کش
                st.session_state.cached_data = load_data_from_db()
                st.session_state.last_db_load = current_time
                st.success(f"✅ {count} رکورد در {total_time:.2f} ثانیه")
            else:
                st.warning("⚠️ داده‌ای دریافت نشد")
    
    st.markdown("---")
    
    # تاگل بروزرسانی خودکار
    st.session_state.auto_refresh = st.toggle(
        "🔄 بروزرسانی خودکار (هر ۱۰ ثانیه)",
        value=st.session_state.auto_refresh
    )
    
    st.markdown("---")
    
    # نمایش وضعیت
    st.subheader("📊 وضعیت بروزرسانی")
    current_time = datetime.now()
    st.metric("⏱️ ساعت فعلی", current_time.strftime('%H:%M:%S'))
    
    if st.session_state.last_update:
        time_diff = (current_time - st.session_state.last_update).total_seconds()
        st.info(f"🕐 آخرین بروزرسانی:\n{st.session_state.last_update.strftime('%H:%M:%S')}")
        st.info(f"📈 تعداد رکوردها: {st.session_state.record_count}")
        st.info(f"🔄 تعداد بروزرسانی: {st.session_state.update_counter}")
        
        # جزئیات سرعت
        if st.session_state.update_times:
            with st.expander("⚡ جزئیات سرعت", expanded=False):
                st.write(f"⏱️ زمان کل: {st.session_state.update_times['total']:.2f} ثانیه")
                st.write(f"💾 زمان ذخیره‌سازی: {st.session_state.update_times['save']:.2f} ثانیه")
                st.write("📥 زمان دانلود هر نماد:")
                for asset, time_val in st.session_state.update_times['download'].items():
                    st.write(f"  • {asset}: {time_val:.2f} ثانیه")
        
        # تایمر
        if st.session_state.auto_refresh:
            remaining = max(0, UPDATE_INTERVAL - time_diff)
            st.metric("⏳ بروزرسانی بعدی", f"{int(remaining)} ثانیه", 
                     delta=f"-{int(time_diff)} ثانیه")
    else:
        st.warning("در حال دریافت اولیه...")

# محتوای اصلی
st.markdown("---")
st.caption(f"🕐 زمان فعلی سیستم: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

# نمایش داده‌ها در اکسپندر
with st.expander("📋 مشاهده داده‌های ذخیره شده", expanded=True):
    # نمایش زمان‌های دقیق
    col1, col2 = st.columns(2)
    with col1:
        if st.session_state.last_update:
            st.info(f"🕐 آخرین بروزرسانی داده‌ها: {st.session_state.last_update.strftime('%Y-%m-%d %H:%M:%S')}")
        else:
            st.warning("⏳ در انتظار اولین بروزرسانی...")
    
    with col2:
        st.info(f"⏱️ زمان فعلی: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # نمایش داده‌ها از کش
    if not st.session_state.cached_data.empty:
        # نمایش نمونه تاریخ‌ها
        col1, col2 = st.columns(2)
        with col1:
            if 'BeginDate' in st.session_state.cached_data.columns:
                st.caption(f"📅 نمونه تاریخ شروع: {st.session_state.cached_data['BeginDate'].iloc[0]}")
        with col2:
            if 'EndDate' in st.session_state.cached_data.columns:
                st.caption(f"📅 نمونه تاریخ پایان: {st.session_state.cached_data['EndDate'].iloc[0]}")
        
        st.dataframe(st.session_state.cached_data, use_container_width=True, height=600)
        st.caption(f"📊 تعداد کل رکوردها: {len(st.session_state.cached_data)}")
    else:
        st.info("📭 در حال بارگذاری داده‌ها...")
        # تلاش برای بارگذاری
        data = load_data_from_db()
        if not data.empty:
            st.session_state.cached_data = data
            st.session_state.last_db_load = datetime.now()
            st.rerun()
        else:
            st.warning("هنوز داده‌ای ذخیره نشده. لطفاً منتظر بمانید یا دکمه بروزرسانی دستی را بزنید.")

# رفرش خودکار صفحه
if st.session_state.auto_refresh:
    time.sleep(1)
    st.rerun()