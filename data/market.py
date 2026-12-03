import streamlit as st
import finpy_tse as fpy
import pandas as pd
import psycopg2
from sqlalchemy import create_engine
from datetime import datetime
from urllib.parse import quote_plus
import jdatetime

# تنظیمات صفحه Streamlit
st.set_page_config(
    page_title="Market Watch Dashboard",
    layout="wide",
    initial_sidebar_state="expanded"
)

# تنظیمات اتصال به دیتابیس
DB_CONFIG = {
    "user": "postgres",
    "password": "*dm42433@#",
    "host": "localhost",
    "port": "5432",
    "dbname": "smn"
}

# تابع استانداردسازی حروف عربی به فارسی
def normalize_persian_text(text):
    """تبدیل حروف عربی به فارسی در متن"""
    if text is None or pd.isna(text):
        return text
    
    # اگر text رشته نیست، تبدیل به رشته کن
    if not isinstance(text, str):
        return text
    
    # نگاشت حروف عربی به فارسی
    arabic_to_persian = {
        'ك': 'ک',  # کاف عربی به کاف فارسی
        'ي': 'ی',  # یای عربی به یای فارسی
        'ى': 'ی',  # الف مقصوره به یای فارسی
        'ة': 'ه',  # تاء مربوطه به هاء
        'أ': 'ا',  # الف با همزه به الف
        'إ': 'ا',  # الف با همزه پایین به الف
        'آ': 'ا',  # الف با کلاه به الف
        'ؤ': 'و',  # واو با همزه به واو
        'ئ': 'ی',  # یای با همزه به یای فارسی
        'ء': '',   # حذف همزه
        '٠': '۰',  # اعداد عربی به فارسی
        '١': '۱',
        '٢': '۲',
        '٣': '۳',
        '٤': '۴',
        '٥': '۵',
        '٦': '۶',
        '٧': '۷',
        '٨': '۸',
        '٩': '۹',
    }
    
    # تبدیل حروف
    normalized = text
    for arabic_char, persian_char in arabic_to_persian.items():
        normalized = normalized.replace(arabic_char, persian_char)
    
    return normalized

# تابع استانداردسازی دیتافریم
def normalize_dataframe_persian(df):
    """استانداردسازی تمام ستون‌های متنی دیتافریم"""
    if df is None or df.empty:
        return df
    
    df_normalized = df.copy()
    
    # استانداردسازی در ستون Ticker (مهم‌ترین ستون)
    if 'Ticker' in df_normalized.columns:
        df_normalized['Ticker'] = df_normalized['Ticker'].apply(normalize_persian_text)
    
    # استانداردسازی در سایر ستون‌های متنی
    for col in df_normalized.columns:
        if df_normalized[col].dtype == 'object':  # فقط ستون‌های متنی
            df_normalized[col] = df_normalized[col].apply(normalize_persian_text)
    
    return df_normalized

# ایجاد engine برای pandas با encode کردن رمز عبور
def get_db_engine():
    encoded_password = quote_plus(DB_CONFIG["password"])
    connection_string = (
        f'postgresql://{DB_CONFIG["user"]}:{encoded_password}@'
        f'{DB_CONFIG["host"]}:{DB_CONFIG["port"]}/{DB_CONFIG["dbname"]}'
    )
    return create_engine(connection_string)

# تابع ایجاد اتصال مستقیم psycopg2
@st.cache_resource
def get_db_connection():
    try:
        conn = psycopg2.connect(
            user=DB_CONFIG["user"],
            password=DB_CONFIG["password"],
            host=DB_CONFIG["host"],
            port=DB_CONFIG["port"],
            dbname=DB_CONFIG["dbname"]
        )
        return conn
    except Exception as e:
        st.error(f"خطا در اتصال به دیتابیس: {e}")
        return None

# تابع دریافت داده‌های بازار با استخراج Ticker از ایندکس
def get_market_data():
    st.write("========== MARKET WATCH DEBUG ==========")

    try:
        # --------------------------------------------------
        # مرحله 1: بررسی نسخه finpy_tse
        # --------------------------------------------------
        import finpy_tse as fpy

        st.write("✅ finpy_tse imported successfully")
        st.write("finpy_tse version:", getattr(fpy, "__version__", "Unknown"))

        # --------------------------------------------------
        # مرحله 2: اجرای مستقیم Get_MarketWatch
        # --------------------------------------------------
        st.write("🔵 Calling Get_MarketWatch...")

        result = fpy.Get_MarketWatch(save_excel=False)

        st.write("✅ Get_MarketWatch executed successfully")

        # --------------------------------------------------
        # مرحله 3: بررسی نوع خروجی
        # --------------------------------------------------
        st.write("Result type:", type(result))

        try:
            st.write("Result length:", len(result))
        except Exception:
            st.write("Result has no len()")

        st.write("Result:", result)

        # --------------------------------------------------
        # مرحله 4: بررسی result[0]
        # --------------------------------------------------
        st.write("🔵 Trying result[0]...")

        data = result[0]

        st.write("✅ result[0] obtained")
        st.write("data type:", type(data))

        # --------------------------------------------------
        # مرحله 5: بررسی ساختار داده قبل از DataFrame
        # --------------------------------------------------
        if isinstance(data, pd.DataFrame):
            st.write("Data is already DataFrame")
            st.write("Shape:", data.shape)
            st.write("Columns:", data.columns.tolist())
            st.write("Index:", data.index.tolist()[:10])
            st.write("Head:")
            st.dataframe(data.head())

        elif isinstance(data, (list, tuple)):
            st.write("Data is list/tuple")
            st.write("Length:", len(data))

            if len(data) > 0:
                st.write("First element type:", type(data[0]))
                st.write("First element:", data[0])

        elif isinstance(data, dict):
            st.write("Data is dictionary")
            st.write("Keys:", list(data.keys()))

        else:
            st.write("Data:", data)

        # --------------------------------------------------
        # مرحله 6: تبدیل به DataFrame
        # --------------------------------------------------
        st.write("🔵 Converting to DataFrame...")

        data = pd.DataFrame(data)

        st.write("✅ DataFrame created successfully")

        st.write("DataFrame shape:", data.shape)
        st.write("DataFrame columns:", data.columns.tolist())
        st.write("DataFrame index:", data.index.tolist()[:10])

        st.write("DataFrame head:")
        st.dataframe(data.head())

        # --------------------------------------------------
        # مرحله 7: بررسی Ticker
        # --------------------------------------------------
        st.write("🔵 Checking Ticker column...")

        if 'Ticker' not in data.columns:
            st.write("⚠️ Ticker column does not exist")
            st.write("Adding Ticker from index...")

            data.insert(0, 'Ticker', data.index)

        else:
            st.write("✅ Ticker column exists")

        # --------------------------------------------------
        # مرحله 8: Reset index
        # --------------------------------------------------
        st.write("🔵 Resetting index...")

        data = data.reset_index(drop=True)

        st.write("✅ Index reset successfully")

        # --------------------------------------------------
        # مرحله 9: Normalize
        # --------------------------------------------------
        st.write("🔵 Normalizing Persian text...")

        data = normalize_dataframe_persian(data)

        st.write("✅ Normalization successful")

        # --------------------------------------------------
        # مرحله 10: خروجی نهایی
        # --------------------------------------------------
        st.write("========== FINAL DATA ==========")
        st.write("Shape:", data.shape)
        st.write("Columns:", data.columns.tolist())
        st.dataframe(data.head())

        st.success("✅ MARKET WATCH DEBUG COMPLETED")

        return data

    except Exception as e:

        st.error("❌ ERROR IN MARKET WATCH")

        st.write("Error type:")
        st.write(type(e).__name__)

        st.write("Error message:")
        st.write(str(e))

        import traceback

        st.write("========== FULL TRACEBACK ==========")

        st.code(
            traceback.format_exc(),
            language="text"
        )

        st.write("====================================")

        return None

def clean_column_name(col_name):
    """تمیز کردن نام ستون برای استفاده در SQL - فقط برای سازگاری با برنامه دوم"""
    # تبدیل نام ستون‌ها به فرمتی که برنامه دوم انتظار دارد
    replacements = {
        ' ': '_',
        '/': '_',
        '\\': '_',
        '.': '_',
        '(': '_',
        ')': '_',
        '%': 'percent',
        '-': '_'
    }
    
    safe_name = str(col_name)
    for old, new in replacements.items():
        safe_name = safe_name.replace(old, new)
    
    return safe_name

# تابع ایجاد جدول در دیتابیس
def initialize_database():
    conn = get_db_connection()
    if conn is None:
        return False
    
    try:
        cur = conn.cursor()
        
        # بررسی وجود جدول
        cur.execute("""
            SELECT EXISTS (
                SELECT FROM information_schema.tables 
                WHERE table_name = 'market'
            );
        """)
        table_exists = cur.fetchone()[0]
        
        if not table_exists:
            # دریافت یک نمونه دیتافریم برای ساختار جدول
            sample_df = get_market_data()
            if sample_df is not None and not sample_df.empty:
                columns = sample_df.columns.tolist()
                columns_sql = []
                
                # نقشه نام ستون‌ها - نام‌هایی که برنامه دوم انتظار دارد
                column_mapping = {
                    'Trade Type': 'Trade_Type',
                    'Close(%)': 'Close_percent',
                    'Final(%)': 'Final_percent',
                    'Day_UL': 'Day_UL',
                    'Day_LL': 'Day_LL',
                    'BQ-Value': 'BQ_Value',
                    'SQ-Value': 'SQ_Value',
                    'BQPC': 'BQPC',
                    'SQPC': 'SQPC',
                    'Vol_Buy_R': 'Vol_Buy_R',
                    'Vol_Buy_I': 'Vol_Buy_I',
                    'Vol_Sell_R': 'Vol_Sell_R',
                    'Vol_Sell_I': 'Vol_Sell_I',
                    'No_Buy_R': 'No_Buy_R',
                    'No_Buy_I': 'No_Buy_I',
                    'No_Sell_R': 'No_Sell_R',
                    'No_Sell_I': 'No_Sell_I',
                    'Share-No': 'Share_No',
                    'Base-Vol': 'Base_Vol',
                    'Market Cap': 'Market_Cap'
                }
                
                for col in columns:
                    # استفاده از نگاشت خاص اگر وجود دارد
                    if col in column_mapping:
                        safe_col = column_mapping[col]
                    else:
                        safe_col = clean_column_name(col)
                    columns_sql.append(f'"{safe_col}" TEXT')
                
                create_table_sql = f"""
                    CREATE TABLE market (
                        id SERIAL PRIMARY KEY,
                        last_update TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        {', '.join(columns_sql)}
                    );
                """
                cur.execute(create_table_sql)
                conn.commit()
                return True
        
        cur.close()
        return True
    except Exception as e:
        st.error(f"خطا در ایجاد جدول: {e}")
        conn.rollback()
        return False

# تابع آپدیت داده‌ها با جایگزینی کامل و اتمیک
def upsert_market_data(df):
    if df is None or df.empty:
        return False
    
    conn = get_db_connection()
    if conn is None:
        return False
    
    try:
        cur = conn.cursor()
        
        # حذف جدول موقت اگر وجود دارد
        cur.execute("DROP TABLE IF EXISTS market_new CASCADE;")
        
        # گرفتن لیست ستون‌ها از دیتافریم
        columns = df.columns.tolist()
        
        # نقشه نام ستون‌ها - نام‌هایی که برنامه دوم انتظار دارد
        column_mapping = {
            'Trade Type': 'Trade_Type',
            'Close(%)': 'Close_percent',
            'Final(%)': 'Final_percent',
            'Day_UL': 'Day_UL',
            'Day_LL': 'Day_LL',
            'BQ-Value': 'BQ_Value',
            'SQ-Value': 'SQ_Value',
            'BQPC': 'BQPC',
            'SQPC': 'SQPC',
            'Vol_Buy_R': 'Vol_Buy_R',
            'Vol_Buy_I': 'Vol_Buy_I',
            'Vol_Sell_R': 'Vol_Sell_R',
            'Vol_Sell_I': 'Vol_Sell_I',
            'No_Buy_R': 'No_Buy_R',
            'No_Buy_I': 'No_Buy_I',
            'No_Sell_R': 'No_Sell_R',
            'No_Sell_I': 'No_Sell_I',
            'Share-No': 'Share_No',
            'Base-Vol': 'Base_Vol',
            'Market Cap': 'Market_Cap'
        }
        
        # تمیز کردن نام ستون‌ها
        safe_columns = []
        seen_columns = set()
        column_name_map = {}  # نگاشت نام اصلی به نام تمیز شده
        
        for col in columns:
            if col in column_mapping:
                safe_col = column_mapping[col]
            else:
                safe_col = clean_column_name(col)
            
            # اگر نام تکراری بود، یک شماره اضافه کن
            original_safe_col = safe_col
            counter = 1
            while safe_col in seen_columns:
                safe_col = f"{original_safe_col}_{counter}"
                counter += 1
            
            safe_columns.append(safe_col)
            column_name_map[col] = safe_col
            seen_columns.add(safe_col)
        
        # ایجاد جدول جدید با ستون‌های مناسب
        columns_sql = []
        for safe_col in safe_columns:
            columns_sql.append(f'"{safe_col}" TEXT')
        
        create_new_sql = f"""
            CREATE TABLE market_new (
                id SERIAL PRIMARY KEY,
                last_update TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                {', '.join(columns_sql)}
            );
        """
        cur.execute(create_new_sql)
        
        # وارد کردن داده‌ها به جدول جدید
        batch_size = 100
        total_rows = len(df)
        
        for start_idx in range(0, total_rows, batch_size):
            end_idx = min(start_idx + batch_size, total_rows)
            batch_df = df.iloc[start_idx:end_idx]
            
            values_list = []
            for _, row in batch_df.iterrows():
                values = []
                for col in columns:
                    val = row[col]
                    if pd.isna(val):
                        values.append('NULL')
                    else:
                        # استانداردسازی حروف عربی به فارسی قبل از ذخیره
                        val = normalize_persian_text(val)
                        escaped_val = str(val).replace("'", "''")
                        values.append(f"'{escaped_val}'")
                values_list.append(f"({', '.join(values)})")
            
            if values_list:
                safe_col_names = [f'"{col}"' for col in safe_columns]
                insert_sql = f"""
                    INSERT INTO market_new ({', '.join(safe_col_names)})
                    VALUES {', '.join(values_list)}
                """
                cur.execute(insert_sql)
        
        # جایگزینی اتمیک جدول اصلی با جدول جدید
        cur.execute("""
            BEGIN;
            DROP TABLE IF EXISTS market CASCADE;
            ALTER TABLE market_new RENAME TO market;
            COMMIT;
        """)
        
        conn.commit()
        cur.close()
        return True
        
    except Exception as e:
        st.error(f"خطا در آپدیت داده‌ها: {str(e)}")
        conn.rollback()
        try:
            cur.execute("DROP TABLE IF EXISTS market_new CASCADE;")
            conn.commit()
        except:
            pass
        return False

# تابع خواندن داده‌ها از دیتابیس
@st.cache_data(ttl=14)
def load_data_from_db():
    try:
        conn = get_db_connection()
        if conn is None:
            return pd.DataFrame(), None
        
        # بررسی وجود جدول
        cur = conn.cursor()
        cur.execute("""
            SELECT EXISTS (
                SELECT FROM information_schema.tables 
                WHERE table_name = 'market'
            );
        """)
        table_exists = cur.fetchone()[0]
        cur.close()
        
        if not table_exists:
            return pd.DataFrame(), None
        
        # خواندن آخرین زمان بروزرسانی
        cur = conn.cursor()
        cur.execute("SELECT MAX(last_update) FROM market")
        last_update = cur.fetchone()[0]
        cur.close()
        
        # خواندن داده‌ها
        query = """
            SELECT * FROM market 
            ORDER BY id
        """
        df = pd.read_sql_query(query, conn)
        
        # حذف ستون‌های سیستمی
        if 'id' in df.columns:
            df = df.drop('id', axis=1)
        if 'last_update' in df.columns:
            df = df.drop('last_update', axis=1)
        
        return df, last_update
    except Exception as e:
        return pd.DataFrame(), None

# تابع آپدیت کامل داده‌ها
def update_market_data():
    try:
        df = get_market_data()
        if df is not None and not df.empty:
            if upsert_market_data(df):
                load_data_from_db.clear()
                return True
            else:
                return False
        else:
            return False
    except Exception as e:
        return False

def format_persian_datetime(dt):
    """تبدیل تاریخ میلادی به شمسی"""
    if dt is None:
        return "نامشخص"
    try:
        jdate = jdatetime.datetime.fromgregorian(datetime=dt)
        return f"{jdate.strftime('%Y/%m/%d')} - {jdate.strftime('%H:%M:%S')}"
    except:
        return dt.strftime('%Y-%m-%d %H:%M:%S')

# ============================================
# رابط کاربری Streamlit
# ============================================

def main():
    st.title("📊 Market Watch Dashboard - بورس تهران")
    
    # ============================================
    # سایدبار فقط با اسلایدر تنظیم زمان
    # ============================================
    with st.sidebar:
        st.header("⚙️ تنظیمات")
        
        # تنظیم زمان بروزرسانی
        refresh_interval = st.slider(
            "⏱️ زمان بروزرسانی (ثانیه):",
            min_value=10,
            max_value=120,
            value=15,
            step=5,
            help="بازه زمانی بروزرسانی خودکار داده‌ها را تنظیم کنید"
        )
    
    # مقداردهی اولیه
    if 'initialized' not in st.session_state:
        with st.spinner("🔧 در حال راه‌اندازی اولیه..."):
            if initialize_database():
                df = get_market_data()
                if df is not None and not df.empty:
                    upsert_market_data(df)
                    load_data_from_db.clear()
                st.session_state.initialized = True
                st.session_state.last_update = datetime.now()
                st.rerun()
            else:
                st.error("❌ خطا در راه‌اندازی دیتابیس")
                st.stop()
    
    # ============================================
    # بخش اصلی: نمایش جدول با آپدیت خودکار
    # ============================================
    
    @st.fragment(run_every=f"{refresh_interval}s")
    def live_market_table():
        # بروزرسانی داده‌ها در پس‌زمینه
        success = update_market_data()
        if success:
            st.session_state.last_update = datetime.now()
        
        # خواندن داده‌ها از دیتابیس
        df, last_db_update = load_data_from_db()
        
        # نمایش جدول در expander
        with st.expander("📋 Market Data - تمام نمادهای بازار", expanded=True):
            # نمایش زمان‌های بروزرسانی
            col1, col2 = st.columns(2)
            with col1:
                if last_db_update:
                    st.caption(f"📆 تاریخ و ساعت آخرین بروزرسانی: {format_persian_datetime(last_db_update)}")
                else:
                    st.caption("📆 در حال بارگذاری...")
            with col2:
                if 'last_update' in st.session_state:
                    time_diff = (datetime.now() - st.session_state.last_update).seconds
                    time_left = max(0, refresh_interval - time_diff)
                    st.caption(f"⏳ بروزرسانی بعدی: {time_left} ثانیه دیگر")
            
            st.markdown("---")
            
            # نمایش دیتافریم
            if not df.empty:
                st.dataframe(
                    df,
                    use_container_width=True,
                    height=600,
                    hide_index=True
                )
                
                # نمایش اطلاعات آماری در یک خط
                st.caption(f"📊 تعداد کل نمادها: {len(df)} | 📋 تعداد ستون‌ها: {len(df.columns)}")
            else:
                st.warning("⚠️ در حال بارگذاری داده‌ها... لطفاً منتظر بمانید")
    
    # اجرای فرگمنت
    live_market_table()

if __name__ == "__main__":
    main()