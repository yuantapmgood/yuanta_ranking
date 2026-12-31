import io
import os
import re
from pathlib import Path

import pandas as pd
import streamlit as st

# =====================================================================
# 基本設定
# =====================================================================
st.set_page_config(
    page_title="投信公會｜複委託排名與基金研究平台",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

BASE_DIR = Path(__file__).resolve().parent
MAPPING_FILE = BASE_DIR / "funds_mapping.csv"
CURRENT_FILE = BASE_DIR / "latest_report.csv"
PREVIOUS_FILE = BASE_DIR / "previous_report.csv"
SCALE_FILE = BASE_DIR / "scale_report.csv"
MANAGER_FILE = BASE_DIR / "manager_report.csv"
HOLDINGS_FILE = BASE_DIR / "holdings_report.csv"
PRO_INVESTOR_FILE = BASE_DIR / "professional_investor_report.csv"

DEFAULT_CURRENT_PERIOD = "2026/1月-11月"
# 建議部署到 Streamlit Cloud 時，將 ADMIN_PASSWORD 設定在 Secrets，避免密碼寫在程式碼內。
try:
    ADMIN_PASSWORD = st.secrets["ADMIN_PASSWORD"]
except Exception:
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "yuantadavid")

RANK_COLUMNS = [
    "基金名稱", "名次", "券商", "總手續費", "總手續費占比",
    "交易金額", "股票手續費", "平均手續費率"
]
HOLDING_COLUMNS = [
    "基金名稱", "名次", "標的種類", "標的代號", "標的名稱", "金額",
    "擔保機構", "次順位債券", "受益權單位數", "占基金淨資產價值之比例(%)"
]

# =====================================================================
# Session State 與快取資料
# =====================================================================
def init_state():
    defaults = {
        "raw_data": None,
        "previous_data": None,
        "fund_scale_data": None,
        "fund_manager_data": None,
        "fund_holdings_data": None,
        "professional_investor_data": None,
        "current_period": DEFAULT_CURRENT_PERIOD,
        "previous_period": "前期",
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value

    cache_specs = [
        ("raw_data", CURRENT_FILE),
        ("previous_data", PREVIOUS_FILE),
        ("fund_scale_data", SCALE_FILE),
        ("fund_manager_data", MANAGER_FILE),
        ("fund_holdings_data", HOLDINGS_FILE),
        ("professional_investor_data", PRO_INVESTOR_FILE),
    ]
    for state_key, path in cache_specs:
        if st.session_state[state_key] is None and path.exists():
            try:
                st.session_state[state_key] = pd.read_csv(path, encoding="utf-8-sig")
            except Exception:
                try:
                    st.session_state[state_key] = pd.read_csv(path)
                except Exception:
                    pass

    # 舊版 manager_report.csv 的欄名為「經理 人姓名」，在載入時自動轉成新版欄名。
    manager_cache = st.session_state.get("fund_manager_data")
    if isinstance(manager_cache, pd.DataFrame):
        if "基金經理人" not in manager_cache.columns and "經理 人姓名" in manager_cache.columns:
            manager_cache = manager_cache.rename(columns={"經理 人姓名": "基金經理人"})
            st.session_state.fund_manager_data = manager_cache


init_state()

# =====================================================================
# 視覺設計：深色漸層、玻璃感卡片、互動狀態
# =====================================================================
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Noto+Sans+TC:wght@400;500;600;700;800&display=swap');
    html, body, [class*="css"] { font-family: 'DM Sans', 'Noto Sans TC', sans-serif; }
    .stApp {
        background:
          radial-gradient(circle at 8% 0%, rgba(48, 91, 166, .20), transparent 28%),
          radial-gradient(circle at 94% 8%, rgba(14, 165, 162, .13), transparent 25%),
          linear-gradient(145deg, #07111f 0%, #0b1728 48%, #101d31 100%);
        color: #edf4ff;
    }
    [data-testid="stHeader"] { background: rgba(7,17,31,.68); }
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, rgba(12,25,43,.98), rgba(8,18,31,.98));
        border-right: 1px solid rgba(144,178,221,.14);
    }
    [data-testid="stSidebar"] * { color: #e5eefc; }
    .hero {
        position: relative; overflow: hidden; padding: 28px 32px 26px;
        margin: 4px 0 24px; border-radius: 22px;
        border: 1px solid rgba(170,205,255,.20);
        background: linear-gradient(115deg, rgba(31,67,116,.82), rgba(18,113,123,.55) 58%, rgba(71,58,132,.55));
        box-shadow: 0 18px 45px rgba(0,0,0,.22);
        animation: riseIn .65s ease-out both;
    }
    .hero:after {
        content: ''; position: absolute; width: 280px; height: 280px; right: -65px; top: -145px;
        border-radius: 50%; border: 1px solid rgba(255,255,255,.20);
        box-shadow: 0 0 0 28px rgba(255,255,255,.035), 0 0 0 58px rgba(255,255,255,.025);
    }
    .hero-kicker { color: #b8dbff; font-size: .78rem; letter-spacing: .18em; font-weight: 800; text-transform: uppercase; }
    .hero h1 { color: white; font-size: clamp(1.7rem, 3vw, 2.55rem); font-weight: 800; margin: 8px 0 7px; letter-spacing: -.035em; }
    .hero p { color: #d6e8fb; margin: 0; font-size: .98rem; }
    .section-kicker { color: #72cdd0; font-size: .75rem; font-weight: 800; letter-spacing: .15em; margin-bottom: 5px; }
    .soft-card {
        background: linear-gradient(145deg, rgba(27,45,68,.88), rgba(16,31,50,.88));
        border: 1px solid rgba(150,184,225,.15); border-radius: 17px;
        padding: 16px 18px; box-shadow: 0 10px 28px rgba(0,0,0,.13);
    }
    .small-muted { color: #a9bdd7; font-size: .84rem; }
    div[data-testid="stMetric"] {
        background: linear-gradient(145deg, rgba(29,51,78,.82), rgba(17,34,54,.82));
        border: 1px solid rgba(160,193,230,.16); border-radius: 16px;
        padding: 14px 17px; box-shadow: 0 8px 24px rgba(0,0,0,.12);
    }
    div[data-testid="stMetricLabel"] { color: #a8bfdc !important; }
    div[data-testid="stMetricValue"] { color: #f5f9ff !important; font-weight: 800; }
    div[data-testid="stMetricDelta"] { font-weight: 700; }
    .stButton > button, .stDownloadButton > button {
        border-radius: 11px; border: 1px solid rgba(117,190,215,.35);
        background: linear-gradient(110deg, #176f87, #285b9a); color: white;
        font-weight: 700; transition: all .2s ease;
    }
    .stButton > button:hover, .stDownloadButton > button:hover {
        border-color: rgba(155,226,236,.8); transform: translateY(-1px);
        box-shadow: 0 8px 22px rgba(13,128,153,.25); color: white;
    }
    .stTabs [data-baseweb="tab-list"] { gap: 8px; border-bottom: 1px solid rgba(150,184,225,.15); }
    .stTabs [data-baseweb="tab"] {
        background: rgba(26,43,65,.55); border-radius: 10px 10px 0 0;
        padding: 10px 18px; color: #afc4df; font-weight: 700;
    }
    .stTabs [aria-selected="true"] { background: rgba(32,100,132,.55) !important; color: white !important; }
    [data-testid="stDataFrame"] { border: 1px solid rgba(150,184,225,.18); border-radius: 12px; overflow: hidden; }
    [data-testid="stExpander"] { border: 1px solid rgba(150,184,225,.16); border-radius: 13px; background: rgba(18,34,54,.42); }
    .stAlert { border-radius: 12px; }
    @keyframes riseIn { from { opacity: 0; transform: translateY(9px); } to { opacity: 1; transform: translateY(0); } }
    </style>
    """,
    unsafe_allow_html=True,
)

# =====================================================================
# 共用工具函數
# =====================================================================
def clean_text(value):
    if pd.isna(value):
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def compact_text(value):
    return re.sub(r"\s+", "", clean_text(value))


def to_number(series):
    return pd.to_numeric(
        series.astype(str)
        .str.replace(",", "", regex=False)
        .str.replace("%", "", regex=False)
        .str.replace("NT$", "", regex=False)
        .str.strip(),
        errors="coerce",
    ).fillna(0)


def normalize_bool(value):
    if isinstance(value, bool):
        return value
    if pd.isna(value):
        return False
    return str(value).strip().lower() in {"true", "1", "yes", "y", "是", "t"}


def get_main_fund_name(name):
    """去除級別、幣別與公會警語，取得可供跨報表比對的主基金名稱。"""
    clean_name = clean_text(name)
    clean_name = re.sub(r"\s*[（(](本基金|基金之|基金有).*?[）)]", "", clean_name).strip()
    if "基金" in clean_name:
        match = re.match(r"^(.*基金)", clean_name)
        if match:
            clean_name = match.group(1).strip()
    else:
        suffixes = r"(?:[A-Za-z]+[類型別]|累積|配息|收益|新臺幣|新台幣|美元|美金|人民幣|日圓|澳幣|南非幣|後收|各級別)"
        clean_name = re.split(rf"-{suffixes}", clean_name)[0].strip()
        clean_name = re.sub(r"-([A-Za-z]+)$", "", clean_name).strip()
    return clean_name


def get_base_id(fund_id):
    if pd.isna(fund_id):
        return None
    match = re.search(r"^(\d+)", str(fund_id).strip())
    return match.group(1) if match else str(fund_id).strip()


def read_report_tables(file_bytes):
    """同時支援公會常見的 HTML 假 XLS，以及真正的 XLS/XLSX。"""
    if not file_bytes:
        raise ValueError("檔案內容是空的。")

    # 真正的 Excel 檔案：XLSX(zip) 或舊版 XLS(OLE)；依賴套件依檔案格式而定。
    if file_bytes.startswith(b"PK\x03\x04") or file_bytes.startswith(bytes.fromhex("D0CF11E0A1B11AE1")):
        excel_sheets = pd.read_excel(io.BytesIO(file_bytes), sheet_name=None, header=None)
        return list(excel_sheets.values())

    if file_bytes.startswith(b"\xef\xbb\xbf"):
        html_text = file_bytes.decode("utf-8-sig", errors="replace")
    else:
        try:
            html_text = file_bytes.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            html_text = file_bytes.decode("big5", errors="replace")

    return pd.read_html(io.StringIO(html_text), flavor="lxml", header=None)


def find_header_row(table, required_words, scan_rows=12):
    for idx in range(min(scan_rows, len(table))):
        row_words = {compact_text(v) for v in table.iloc[idx].tolist()}
        if all(any(word in cell for cell in row_words) for word in required_words):
            return idx
    return None


def clean_broker_name(name):
    original_name = clean_text(name)
    overseas_keywords = r"韓國|Korea|越南|Vietnam|香港|Hong Kong|HK|印尼|Indonesia|泰國|Thailand|新加坡|Singapore|亞洲|Asia"
    if re.search(overseas_keywords, original_name, re.IGNORECASE):
        return original_name

    clean_name = re.split(r"\(|（", original_name)[0].strip()
    broker_rules = [
        (r"元大|yuanta", "元大證券"),
        (r"凱基|kgi", "凱基證券"),
        (r"台新", "台新證券"),
        (r"中信|中國信託|ctbc", "中信證券"),
        (r"永豐|sinopac", "永豐金證券"),
        (r"群益|capital", "群益金鼎證券"),
        (r"富邦|fubon", "富邦證券"),
    ]
    for pattern, canonical in broker_rules:
        if re.search(pattern, clean_name, re.IGNORECASE):
            return canonical
    return clean_name


def extract_amc_name(fund_name):
    name = clean_text(fund_name)
    special_amcs = [
        "富蘭克林華美", "中國信託", "華南永昌", "鋒裕匯理", "PGIM保德信",
        "第一金", "大華銀", "貝萊德", "路博邁", "施羅德", "保德信", "台中銀",
    ]
    for amc in sorted(special_amcs, key=len, reverse=True):
        if name.startswith(amc):
            return amc + "投信"
    return name[:2] + "投信" if name else "未分類投信"


def table_with_header(table, expected_headers, required_words):
    """把第一列或偵測到的欄名列轉為欄名，兼容 read_html 與 read_excel。"""
    table = table.copy()
    normalized_columns = [compact_text(c) for c in table.columns]
    if all(any(word in c for c in normalized_columns) for word in required_words):
        table.columns = [clean_text(c) for c in table.columns]
        return table

    header_idx = find_header_row(table, required_words)
    if header_idx is None:
        header_idx = 0
    headers = [clean_text(v) for v in table.iloc[header_idx].tolist()]
    data = table.iloc[header_idx + 1:].copy()
    if len(headers) == len(data.columns):
        data.columns = headers
    else:
        data.columns = expected_headers[:len(data.columns)]
    return data


# =====================================================================
# 公會報表解析
# =====================================================================
@st.cache_data(show_spinner=False)
def process_raw_data(file_bytes):
    tables = read_report_tables(file_bytes)
    if not tables:
        raise ValueError("排名報表中找不到資料表。")
    table = tables[0].copy()

    # 原始公會排名報表通常前兩列為報表標題、欄位名稱；新版則優先掃描欄名。
    header_idx = find_header_row(table, ["基金名稱", "券商", "交易金額"], scan_rows=15)
    if header_idx is not None:
        headers = [clean_text(v) for v in table.iloc[header_idx].tolist()]
        df = table.iloc[header_idx + 1:].copy()
        if len(headers) == len(df.columns):
            df.columns = headers
        else:
            df = table.iloc[2:].copy()
            df.columns = RANK_COLUMNS[:len(df.columns)]
    elif all(isinstance(c, str) and c.strip() for c in table.columns) and any("基金名稱" in compact_text(c) for c in table.columns):
        df = table.copy()
        df.columns = [clean_text(c) for c in df.columns]
    else:
        if table.shape[1] < len(RANK_COLUMNS):
            raise ValueError(f"排名報表欄位不足，預期至少 {len(RANK_COLUMNS)} 欄，目前只有 {table.shape[1]} 欄。")
        df = table.iloc[2:].copy()
        df = df.iloc[:, :len(RANK_COLUMNS)]
        df.columns = RANK_COLUMNS

    # 不同下載版本的欄名可能有空白差異，統一映射。
    rename_map = {}
    for col in df.columns:
        key = compact_text(col)
        aliases = {
            "基金名稱": "基金名稱", "名次": "名次", "券商": "券商",
            "總手續費": "總手續費", "總手續費占比": "總手續費占比",
            "交易金額": "交易金額", "股票手續費": "股票手續費",
            "平均手續費率": "平均手續費率",
        }
        for alias, canonical in aliases.items():
            if alias in key:
                rename_map[col] = canonical
                break
    df = df.rename(columns=rename_map)

    if "基金名稱" not in df.columns or "券商" not in df.columns:
        # 兼容原始舊版報表：資料從第三列開始、欄位順序固定。
        if table.shape[1] >= 8:
            df = table.iloc[2:, :8].copy()
            df.columns = RANK_COLUMNS
        else:
            raise ValueError("無法辨識排名報表欄位，請確認上傳的是公會排名報表。")

    for col in RANK_COLUMNS:
        if col not in df.columns:
            df[col] = ""
    df = df[RANK_COLUMNS].copy()
    df["基金名稱"] = df["基金名稱"].apply(clean_text)
    df["券商"] = df["券商"].apply(clean_broker_name)
    df = df[(df["基金名稱"] != "") & (~df["基金名稱"].str.contains("合計|總計", na=False))]
    df["交易金額"] = to_number(df["交易金額"])
    df["名次"] = pd.to_numeric(df["名次"], errors="coerce")
    df["投信"] = df["基金名稱"].apply(extract_amc_name)
    df["主基金名稱"] = df["基金名稱"].apply(get_main_fund_name)
    return df.reset_index(drop=True)


@st.cache_data(show_spinner=False)
def process_scale_data(file_bytes):
    tables = read_report_tables(file_bytes)
    if not tables:
        raise ValueError("規模報表中找不到資料表。")
    df = table_with_header(tables[0], [], ["基金統編", "基金規模"])
    compact_columns = {compact_text(c): c for c in df.columns}
    id_col = next((v for k, v in compact_columns.items() if "基金統編" in k), None)
    name_col = next((v for k, v in compact_columns.items() if "基金名稱" in k), None)
    scale_col = next((v for k, v in compact_columns.items() if "基金規模" in k), None)
    if not all([id_col, name_col, scale_col]):
        raise ValueError("規模報表需要包含基金統編、基金名稱、基金規模欄位。")
    df["主基金統編"] = df[id_col].apply(get_base_id)
    df["基金規模 (台幣)"] = to_number(df[scale_col])
    grouped = df.groupby("主基金統編", dropna=False).agg({name_col: "first", "基金規模 (台幣)": "sum"}).reset_index()
    grouped["主基金名稱"] = grouped[name_col].apply(get_main_fund_name)
    return grouped[["主基金名稱", "基金規模 (台幣)"]]


@st.cache_data(show_spinner=False)
def process_manager_data(file_bytes):
    tables = read_report_tables(file_bytes)
    if not tables:
        raise ValueError("基本資料報表中找不到資料表。")
    df = table_with_header(tables[0], [], ["基金統編", "基金名稱"])
    compact_columns = {compact_text(c): c for c in df.columns}
    id_col = next((v for k, v in compact_columns.items() if "基金統編" in k), None)
    name_col = next((v for k, v in compact_columns.items() if "基金名稱" in k), None)
    manager_col = next((v for k, v in compact_columns.items() if "經理" in k and "姓名" in k), None)
    if not all([id_col, name_col, manager_col]):
        raise ValueError("基本資料報表需要包含基金統編、基金名稱、經理人姓名欄位。")
    df["主基金統編"] = df[id_col].apply(get_base_id)
    df[manager_col] = df[manager_col].apply(clean_text)
    managers = df[df[manager_col] != ""].groupby("主基金統編").agg({name_col: "first", manager_col: "first"}).reset_index()
    managers["主基金名稱"] = managers[name_col].apply(get_main_fund_name)
    return managers[["主基金名稱", manager_col]].rename(columns={manager_col: "基金經理人"})


@st.cache_data(show_spinner=False)
def process_holdings_data(file_bytes):
    """解析基金成分股，補齊合併儲存格的基金名稱，並完整保留投信與基金索引。"""
    tables = read_report_tables(file_bytes)
    if not tables:
        raise ValueError("成分股檔案中找不到資料表。")

    parsed_tables = []
    for raw in tables:
        if raw is None or raw.empty:
            continue
        try:
            candidate = table_with_header(raw, HOLDING_COLUMNS, ["基金名稱", "名次", "標的名稱"])
        except Exception:
            continue

        # 正規化欄名，兼容公會報表不同版本的空白與英文欄名。
        column_map = {}
        for col in candidate.columns:
            key = compact_text(col)
            if "基金名稱" in key:
                column_map[col] = "基金名稱"
            elif key == "名次":
                column_map[col] = "名次"
            elif "標的種類" in key:
                column_map[col] = "標的種類"
            elif "標的代號" in key or "BloombergIsinCode" in key:
                column_map[col] = "標的代號"
            elif "標的名稱" in key:
                column_map[col] = "標的名稱"
            elif key == "金額":
                column_map[col] = "金額"
            elif "擔保機構" in key:
                column_map[col] = "擔保機構"
            elif "次順位債券" in key:
                column_map[col] = "次順位債券"
            elif "受益權單位數" in key:
                column_map[col] = "受益權單位數"
            elif "占基金淨資產價值" in key or ("比例" in key and "基金" in key):
                column_map[col] = "占基金淨資產價值之比例(%)"
        candidate = candidate.rename(columns=column_map)

        # 欄名偵測成功但仍有未命名欄位時，才使用欄位位置作為備援。
        for idx, canonical in enumerate(HOLDING_COLUMNS):
            if canonical not in candidate.columns and idx < len(candidate.columns):
                candidate = candidate.rename(columns={candidate.columns[idx]: canonical})
        if "基金名稱" not in candidate.columns or "標的名稱" not in candidate.columns:
            continue

        for col in HOLDING_COLUMNS:
            if col not in candidate.columns:
                candidate[col] = ""
        candidate = candidate[HOLDING_COLUMNS].copy()

        # 關鍵修正：遇到合併儲存格／跨列基金名稱空白時向下補齊。
        # 「合計／總計」列會保留其標記，避免補成前一檔基金的名稱。
        fund_names = candidate["基金名稱"].apply(clean_text)
        candidate["基金名稱"] = fund_names.replace("", pd.NA).ffill().fillna("")

        candidate["基金名稱"] = candidate["基金名稱"].apply(clean_text)
        candidate["標的名稱"] = candidate["標的名稱"].apply(clean_text)
        candidate = candidate[
            (candidate["基金名稱"] != "")
            & (~candidate["基金名稱"].str.contains(r"合計|總計", na=False))
            & (candidate["標的名稱"] != "")
            & (~candidate["標的名稱"].str.contains(r"合計|總計", na=False))
        ].copy()
        if candidate.empty:
            continue

        # 保留原始基金名作為別名搜尋依據；主基金名稱則用於整合不同級別。
        candidate["基金原始名稱"] = candidate["基金名稱"]
        candidate["主基金名稱"] = candidate["基金原始名稱"].apply(get_main_fund_name)
        candidate["投信"] = candidate["基金原始名稱"].apply(extract_amc_name)
        candidate["名次"] = pd.to_numeric(candidate["名次"], errors="coerce")
        candidate["金額"] = to_number(candidate["金額"])
        candidate["占基金淨資產價值之比例(%)"] = to_number(candidate["占基金淨資產價值之比例(%)"])
        parsed_tables.append(candidate)

    if not parsed_tables:
        raise ValueError("無法辨識成分股報表欄位，請確認檔案包含基金名稱、名次及標的名稱。")

    result = pd.concat(parsed_tables, ignore_index=True)
    result = result.drop_duplicates(
        subset=["投信", "基金原始名稱", "名次", "標的代號", "標的名稱", "金額"],
        keep="first",
    )
    result = result.sort_values(["投信", "主基金名稱", "名次"], na_position="last")
    return result.reset_index(drop=True)


@st.cache_data(show_spinner=False)
def process_professional_investor_data(file_bytes):
    """解析複委託報表，將最近三個有資料月份各自獨立排名，不計算三個月合計。"""
    try:
        sheets = pd.read_excel(io.BytesIO(file_bytes), sheet_name=None, header=None)
    except Exception as exc:
        raise ValueError(f"無法讀取 Excel 檔案：{exc}") from exc

    if not sheets:
        raise ValueError("Excel 檔案中沒有工作表。")

    # 優先選擇名稱含「複委託」的工作表，避免混入期貨商或基富通統計。
    selected_name = next((name for name in sheets if "複委託" in str(name)), None)
    if selected_name is None:
        for name, candidate in sheets.items():
            text_blob = " ".join(candidate.fillna("").astype(str).values.flatten().tolist())
            if "專業機構投資人" in text_blob and "券商代號" in text_blob:
                selected_name = name
                break
    if selected_name is None:
        raise ValueError("找不到「複委託」工作表，或工作表缺少專業機構投資人資料。")

    raw = sheets[selected_name].copy()
    header_idx = None
    for idx in range(min(20, len(raw))):
        row = [compact_text(v) for v in raw.iloc[idx].tolist()]
        has_broker_fields = (
            any("券商代號" in v for v in row)
            and any("證券商名稱" in v for v in row)
        )
        has_month_field = any(
            re.search(r"\d{2,4}年\d{1,2}月份", v) for v in row
        )
        if has_broker_fields and has_month_field:
            header_idx = idx
            break
    if header_idx is None:
        raise ValueError("複委託工作表中找不到「券商代號／證券商名稱／月份」欄位。")

    headers = [clean_text(v) for v in raw.iloc[header_idx].tolist()]
    data = raw.iloc[header_idx + 1:].copy()
    data.columns = headers

    def find_col(keyword):
        return next((col for col in data.columns if keyword in compact_text(col)), None)

    code_col = find_col("券商代號")
    name_col = find_col("證券商名稱")

    # 從欄名擷取年月並排序；不使用年度累計欄。
    month_meta = {}
    for col in data.columns:
        match = re.search(r"(\d{2,4})年(\d{1,2})月份", compact_text(col))
        if match:
            month_meta[col] = (int(match.group(1)), int(match.group(2)))
    month_cols = sorted(month_meta, key=lambda col: month_meta[col])

    if not code_col or not name_col or not month_cols:
        raise ValueError("缺少必要欄位：券商代號、證券商名稱或月份金額欄位。")

    records = []
    active_code = ""
    active_broker = ""
    category_names = {"非專業投資人", "專業投資人", "高資產客戶", "專業機構投資人"}
    market_month_totals = {col: 0.0 for col in month_cols}

    for _, row in data.iterrows():
        broker_cell = clean_text(row.get(name_col, ""))
        code_cell = clean_text(row.get(code_col, ""))

        # 避免總計列沿用上一家券商名稱。
        if code_cell in {"合計", "總計"} or broker_cell in {"合計", "總計", "總金額"}:
            active_code = ""
            active_broker = ""
            continue

        # 券商主資料列：代號與名稱同時出現，後續分類列沿用該券商。
        if code_cell and broker_cell and broker_cell not in category_names and not re.search(r"合計|總計", broker_cell):
            active_code = code_cell
            active_broker = broker_cell
            for col in month_cols:
                value = pd.to_numeric(pd.Series([row.get(col)]), errors="coerce").fillna(0).iloc[0]
                market_month_totals[col] += float(value)
            continue

        # 只取「專業機構投資人」子列，保留各月金額。
        if broker_cell == "專業機構投資人" and active_broker:
            month_values = {}
            for col in month_cols:
                value = pd.to_numeric(pd.Series([row.get(col)]), errors="coerce").fillna(0).iloc[0]
                month_values[col] = float(value)
            records.append({
                "券商代號": active_code,
                "券商": active_broker,
                **month_values,
            })

    broker_month_data = pd.DataFrame(records)
    if broker_month_data.empty:
        raise ValueError("未找到任何券商的「專業機構投資人」月份金額列，請確認上傳的報表格式。")

    # 以券商主資料列的月合計判斷月份是否已更新，排除整欄皆 0 的未來月份。
    available_months = [col for col in month_cols if market_month_totals.get(col, 0) > 0]
    selected_months = available_months[-3:]
    if not selected_months:
        raise ValueError("報表中的月份金額皆為 0，無法判斷最近三個有資料的月份。")

    # 將寬表轉成長表，每一個月份各自排序、各自排名。
    ranking_frames = []
    grouped = broker_month_data.groupby(["券商代號", "券商"], as_index=False)[selected_months].sum()
    for month_col in selected_months:
        month_ranking = grouped[["券商代號", "券商", month_col]].copy()
        month_ranking = month_ranking.rename(columns={month_col: "專業機構投資人金額"})
        month_ranking["專業機構投資人金額"] = pd.to_numeric(
            month_ranking["專業機構投資人金額"], errors="coerce"
        ).fillna(0)
        month_ranking = month_ranking.sort_values(
            ["專業機構投資人金額", "券商"], ascending=[False, True]
        ).reset_index(drop=True)
        month_ranking.insert(0, "排名", range(1, len(month_ranking) + 1))
        month_ranking.insert(0, "月份", compact_text(month_col))
        month_ranking["統計口徑"] = "該月份專業機構投資人金額獨立排名（新臺幣元）"
        month_ranking["來源工作表"] = selected_name
        ranking_frames.append(month_ranking)

    result = pd.concat(ranking_frames, ignore_index=True)
    return result[
        ["月份", "排名", "券商代號", "券商", "專業機構投資人金額", "統計口徑", "來源工作表"]
    ]

# =====================================================================
# 基金分類與排名比較邏輯
# =====================================================================
def load_mapping():
    if MAPPING_FILE.exists():
        try:
            mapping = pd.read_csv(MAPPING_FILE, encoding="utf-8-sig")
        except Exception:
            mapping = pd.read_csv(MAPPING_FILE)
    else:
        mapping = pd.DataFrame(columns=["基金名稱", "是複委託"])

    if "基金名稱" not in mapping.columns:
        mapping["基金名稱"] = ""
    if "是複委託" not in mapping.columns:
        mapping["是複委託"] = False
    mapping["基金名稱"] = mapping["基金名稱"].apply(clean_text)
    mapping["是複委託"] = mapping["是複委託"].apply(normalize_bool)
    return mapping[["基金名稱", "是複委託"]].drop_duplicates("基金名稱", keep="last")


def get_sub_broker_data(raw_df, mapping_df):
    if raw_df is None or raw_df.empty:
        return pd.DataFrame()
    merged = raw_df.copy()
    merged["基金名稱"] = merged["基金名稱"].apply(clean_text)
    mapping = mapping_df.copy()
    mapping["是複委託"] = mapping["是複委託"].apply(normalize_bool)
    merged = merged.merge(mapping, on="基金名稱", how="left")
    merged["是複委託"] = merged["是複委託"].fillna(False).apply(normalize_bool)
    return merged[merged["是複委託"]].copy()


def build_rank_snapshot(raw_df, mapping_df):
    sub_data = get_sub_broker_data(raw_df, mapping_df)
    if sub_data.empty:
        return pd.DataFrame(columns=["投信", "券商", "交易金額", "名次"]), sub_data
    summary = sub_data.groupby(["投信", "券商"], as_index=False)["交易金額"].sum()
    summary["名次"] = summary.groupby("投信")["交易金額"].rank(ascending=False, method="min")
    summary["名次"] = summary["名次"].astype(int)
    return summary, sub_data


def build_rank_comparison(current_snapshot, previous_snapshot):
    keys = ["投信", "券商"]
    current = current_snapshot.rename(columns={"名次": "本期名次", "交易金額": "本期交易金額"})
    previous = previous_snapshot.rename(columns={"名次": "前期名次", "交易金額": "前期交易金額"})
    # 僅比較前後期皆有資料的「投信 × 券商」組合。
    comparison = current.merge(previous, on=keys, how="inner")

    for col in ["本期交易金額", "前期交易金額"]:
        comparison[col] = comparison[col].fillna(0)
    comparison["交易金額變化"] = comparison["本期交易金額"] - comparison["前期交易金額"]
    comparison["名次變化數字"] = comparison["前期名次"] - comparison["本期名次"]

    def rank_label(row):
        old_rank, new_rank = row["前期名次"], row["本期名次"]
        if pd.isna(old_rank) and pd.isna(new_rank):
            return "—"
        if pd.isna(old_rank):
            return "新進"
        if pd.isna(new_rank):
            return "本期未上榜"
        change = int(old_rank - new_rank)
        if change > 0:
            return f"↑ {change}"
        if change < 0:
            return f"↓ {abs(change)}"
        return "持平"

    comparison["名次變化"] = comparison.apply(rank_label, axis=1)
    comparison["本期名次排序"] = comparison["本期名次"].fillna(999999)
    return comparison.sort_values(["本期名次排序", "前期名次"], na_position="last").reset_index(drop=True)


def format_money(value):
    return f"{value:,.0f}"


def format_trillion(value):
    """新臺幣元轉為兆元顯示。"""
    return f"{value / 1_000_000_000_000:,.4f} 兆"


def format_hundred_million(value):
    """新臺幣元轉為億元顯示。"""
    return f"{value / 100_000_000:,.2f}"


def display_comparison_table(df, first_col):
    show = df.copy()
    columns = [
        first_col, "前期名次", "本期名次", "名次變化",
        "前期交易金額", "本期交易金額", "交易金額變化"
    ]
    show = show[columns].copy()
    for col in ["前期名次", "本期名次"]:
        show[col] = show[col].apply(lambda x: "—" if pd.isna(x) else int(x))
    for col in ["前期交易金額", "本期交易金額", "交易金額變化"]:
        show[col] = show[col].apply(format_money)
    return show

# =====================================================================
# 側邊欄：基金複委託設定
# =====================================================================
mapping_df = load_mapping()

with st.sidebar:
    st.markdown("### ⚙️ 基金分類管理")
    st.caption(f"目前已記錄 {len(mapping_df):,} 檔基金")
    pwd_input = st.text_input("管理員密碼", type="password", key="admin_password")
    is_admin = pwd_input == ADMIN_PASSWORD

    if is_admin:
        st.success("管理員模式已解鎖")
        edited_mapping = st.data_editor(
            mapping_df,
            num_rows="dynamic",
            use_container_width=True,
            hide_index=True,
            column_config={
                "基金名稱": st.column_config.TextColumn("基金名稱", required=True),
                "是複委託": st.column_config.CheckboxColumn("納入複委託分析"),
            },
            key="mapping_editor",
        )
        if st.button("💾 儲存基金分類", use_container_width=True):
            edited_mapping["是複委託"] = edited_mapping["是複委託"].apply(normalize_bool)
            edited_mapping.to_csv(MAPPING_FILE, index=False, encoding="utf-8-sig")
            st.success("基金分類已儲存")
            st.rerun()
        st.download_button(
            "📥 下載分類備份",
            data=edited_mapping.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig"),
            file_name="funds_mapping.csv",
            mime="text/csv",
            use_container_width=True,
        )
    else:
        if pwd_input:
            st.error("密碼錯誤")
        st.info("唯讀模式：輸入管理員密碼後可編輯分類。")
        if not mapping_df.empty:
            st.dataframe(mapping_df, use_container_width=True, hide_index=True, height=260)

    st.divider()
    st.markdown("<div class='small-muted'>資料快取儲存在程式所在資料夾。部署平台若使用暫存磁碟，請定期下載備份 CSV。</div>", unsafe_allow_html=True)

# =====================================================================
# Hero 區
# =====================================================================
current_period = st.session_state.current_period
previous_period = st.session_state.previous_period
st.markdown(
    f"""
    <div class="hero">
      <div class="hero-kicker">Investment Intelligence · Fund Flow Analytics</div>
      <h1>投信公會｜複委託排名與基金研究平台</h1>
      <p>跨期排名比較、券商競爭位置、基金規模與經理人資訊，以及基金持股拆解。</p>
    </div>
    """,
    unsafe_allow_html=True,
)
# =====================================================================
# 資料上傳區
# =====================================================================
with st.expander("📂 報表上傳中心｜排名、基金成分股與專業機構投資人統計", expanded=(st.session_state.raw_data is None or st.session_state.previous_data is None)):
    pcol1, pcol2 = st.columns(2)
    with pcol1:
        st.session_state.current_period = st.text_input("本期排名期間", value=st.session_state.current_period, key="period_current_input")
    with pcol2:
        st.session_state.previous_period = st.text_input("前期排名期間", value=st.session_state.previous_period, key="period_previous_input")

    up1, up2, up3 = st.columns(3)
    with up1:
        file_current = st.file_uploader("① 本期排名報表（必傳／更新）", type=["xls", "xlsx", "html"], key="upload_current")
    with up2:
        file_previous = st.file_uploader("② 前期排名報表（比較用）", type=["xls", "xlsx", "html"], key="upload_previous")
    with up3:
        file_holdings = st.file_uploader("③ 基金成分股報表", type=["xls", "xlsx", "html"], key="upload_holdings")

    up4, up5, up6 = st.columns(3)
    with up4:
        file_scale = st.file_uploader("④ 基金規模報表（選傳）", type=["xls", "xlsx", "html"], key="upload_scale")
    with up5:
        file_manager = st.file_uploader("⑤ 基金基本資料／經理人（選傳）", type=["xls", "xlsx", "html"], key="upload_manager")
    with up6:
        file_professional = st.file_uploader("⑥ 外國買賣彙總統計表（複委託專業機構投資人）", type=["xlsx", "xls"], key="upload_professional_investor")

    if st.button("🚀 上傳並解析所有檔案", type="primary", use_container_width=True):
        uploaded_any = any([file_current, file_previous, file_holdings, file_scale, file_manager, file_professional])
        if not uploaded_any:
            st.warning("請至少選擇一份報表。")
        else:
            success_messages = []
            error_messages = []
            jobs = [
                (file_current, process_raw_data, "raw_data", CURRENT_FILE, "本期排名"),
                (file_previous, process_raw_data, "previous_data", PREVIOUS_FILE, "前期排名"),
                (file_holdings, process_holdings_data, "fund_holdings_data", HOLDINGS_FILE, "基金成分股"),
                (file_scale, process_scale_data, "fund_scale_data", SCALE_FILE, "基金規模"),
                (file_manager, process_manager_data, "fund_manager_data", MANAGER_FILE, "經理人資料"),
                (file_professional, process_professional_investor_data, "professional_investor_data", PRO_INVESTOR_FILE, "專業機構投資人統計"),
            ]
            progress = st.progress(0, text="準備解析檔案…")
            active_jobs = [job for job in jobs if job[0] is not None]
            for idx, (uploaded, parser, state_key, output_path, label) in enumerate(active_jobs, start=1):
                try:
                    parsed = parser(uploaded.getvalue())
                    if parsed is None or parsed.empty:
                        raise ValueError("解析後沒有可用資料列。")
                    st.session_state[state_key] = parsed
                    parsed.to_csv(output_path, index=False, encoding="utf-8-sig")
                    success_messages.append(f"{label}：{len(parsed):,} 列")
                except Exception as exc:
                    error_messages.append(f"{label}：{exc}")
                progress.progress(idx / len(active_jobs), text=f"已處理 {idx}/{len(active_jobs)} 份檔案")

            if success_messages:
                st.success("已完成：" + "；".join(success_messages))
            if error_messages:
                for message in error_messages:
                    st.error(message)
            if success_messages and not error_messages:
                st.rerun()

    st.caption("支援公會 HTML 格式 XLS 及真正的 XLS/XLSX。專業機構投資人 TOP 10 會將最近三個有資料的月份分開排名，不會加總；尚未更新、整欄為 0 的月份會自動略過。")

st.caption(f"目前期間設定：本期 {st.session_state.current_period}　｜　前期 {st.session_state.previous_period}")

# =====================================================================
# 載入快取狀態與基金分類
# =====================================================================
current_df = st.session_state.raw_data
previous_df = st.session_state.previous_data
holdings_df = st.session_state.fund_holdings_data
professional_investor_df = st.session_state.professional_investor_data
scale_df = st.session_state.fund_scale_data
manager_df = st.session_state.fund_manager_data
mapping_df = load_mapping()

# 舊版快取相容：為既有 holdings_report.csv 補上投信、主基金與原始基金名稱欄位。
# 重新上傳最新成分股報表後，會以新版解析器重建完整資料。
if isinstance(holdings_df, pd.DataFrame) and not holdings_df.empty:
    if "基金名稱" not in holdings_df.columns and "基金原始名稱" in holdings_df.columns:
        holdings_df["基金名稱"] = holdings_df["基金原始名稱"]
    if "基金原始名稱" not in holdings_df.columns and "基金名稱" in holdings_df.columns:
        holdings_df["基金原始名稱"] = holdings_df["基金名稱"].map(clean_text)
    if "主基金名稱" not in holdings_df.columns and "基金原始名稱" in holdings_df.columns:
        holdings_df["主基金名稱"] = holdings_df["基金原始名稱"].apply(get_main_fund_name)
    if "投信" not in holdings_df.columns and "基金原始名稱" in holdings_df.columns:
        holdings_df["投信"] = holdings_df["基金原始名稱"].apply(extract_amc_name)
    if "投信" in holdings_df.columns:
        holdings_df["投信"] = holdings_df["投信"].fillna("").astype(str)

# 找出尚未分類的基金；不阻擋既有資料分析，只提醒管理員補設定。
all_rank_funds = set()
for source_df in [current_df, previous_df]:
    if source_df is not None and not source_df.empty and "基金名稱" in source_df.columns:
        all_rank_funds.update(source_df["基金名稱"].dropna().astype(str).map(clean_text).tolist())
known_funds = set(mapping_df["基金名稱"].astype(str))
new_funds = sorted(f for f in all_rank_funds if f and f not in known_funds)

if new_funds:
    with st.expander(f"⚠️ 發現 {len(new_funds)} 檔尚未分類的基金", expanded=is_admin):
        st.caption("新基金尚未納入複委託統計。管理員可在左側分類表新增基金並勾選是否納入。")
        new_fund_table = pd.DataFrame({"基金名稱": new_funds, "是複委託": False})
        st.dataframe(new_fund_table, use_container_width=True, hide_index=True)
        if is_admin and st.button("➕ 將新基金加入分類資料庫"):
            updated = pd.concat([mapping_df, new_fund_table], ignore_index=True).drop_duplicates("基金名稱", keep="last")
            updated.to_csv(MAPPING_FILE, index=False, encoding="utf-8-sig")
            st.success("已新增基金分類欄位，請在左側勾選複委託屬性後儲存。")
            st.rerun()

# =====================================================================
# 產生排名快照與跨期比較表
# =====================================================================
current_snapshot, current_sub_data = build_rank_snapshot(current_df, mapping_df)
previous_snapshot, previous_sub_data = build_rank_snapshot(previous_df, mapping_df)
has_previous = previous_df is not None and not previous_df.empty
comparison_df = build_rank_comparison(current_snapshot, previous_snapshot)
if not has_previous and not comparison_df.empty:
    comparison_df["名次變化"] = "尚無前期資料"
    comparison_df["名次變化數字"] = float("nan")

# =====================================================================
# 主功能分頁
# =====================================================================
tab_overview, tab_fund, tab_data = st.tabs(["🏆 排名總覽與跨期比較", "🧩 基金資料與成分股", "📦 資料庫狀態與備份"])

with tab_overview:
    st.markdown("<div class='section-kicker'>RANKING MONITOR</div>", unsafe_allow_html=True)
    st.subheader("複委託交易排名儀表板")

    if current_df is None or current_df.empty:
        st.info("請先在上方上傳本期排名報表，或將 latest_report.csv 放在程式所在資料夾。")
    elif current_sub_data.empty:
        st.warning("目前分類為複委託的基金尚無交易紀錄。請先至左側基金分類管理確認勾選設定。")
    else:
        total_volume = current_sub_data["交易金額"].sum()
        active_amcs = current_sub_data["投信"].nunique()
        active_brokers = current_sub_data["券商"].nunique()
        matched_count = len(comparison_df) if has_previous else 0
        improved_count = int((comparison_df["名次變化數字"] > 0).sum()) if has_previous and not comparison_df.empty else 0
        declined_count = int((comparison_df["名次變化數字"] < 0).sum()) if has_previous and not comparison_df.empty else 0

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("本期複委託交易金額", format_trillion(total_volume), help="僅統計已勾選為複委託的基金；單位為新臺幣兆元。")
        k2.metric("涵蓋投信", f"{active_amcs} 家")
        k3.metric("參與券商", f"{active_brokers} 家")
        if has_previous:
            k4.metric("前後期皆有資料", f"{matched_count:,} 組", delta=f"上升 {improved_count}／下降 {declined_count}", delta_color="normal")
        else:
            k4.metric("前期比較", "尚未上傳")

        if not has_previous:
            st.info("目前尚未載入前期排名報表。跨期比較僅會列出前後期皆有資料的券商組合。")
        elif comparison_df.empty:
            st.warning("前期與本期沒有可相互比較的投信／券商組合，請確認兩份排名報表與基金分類設定。")
        else:
            view_col, target_col = st.columns([1, 2])
            with view_col:
                view_mode = st.radio(
                    "分析視角",
                    ["券商視角｜查看單一券商在各投信的排名", "投信視角｜查看單一投信的券商排名"],
                    horizontal=False,
                    key="rank_view_mode",
                )

            if "券商視角" in view_mode:
                broker_options = sorted(comparison_df["券商"].dropna().astype(str).unique())
                default_broker_idx = broker_options.index("元大證券") if "元大證券" in broker_options else 0
                with target_col:
                    target_broker = st.selectbox("選擇券商", broker_options, index=default_broker_idx, key="target_broker")
                selected_compare = comparison_df[comparison_df["券商"] == target_broker].copy()
                table_view = display_comparison_table(selected_compare, "投信")
                st.markdown(f"#### {target_broker}｜各投信排名比較")
                st.caption("僅顯示前期與本期都有交易資料的投信／券商組合；本頁不顯示名次走勢圖。")
                st.dataframe(table_view, use_container_width=True, hide_index=True)
            else:
                amc_options = sorted(comparison_df["投信"].dropna().astype(str).unique())
                with target_col:
                    target_amc = st.selectbox("選擇投信", amc_options, key="target_amc")
                selected_compare = comparison_df[comparison_df["投信"] == target_amc].copy()
                table_view = display_comparison_table(selected_compare, "券商")
                st.markdown(f"#### {target_amc}｜券商排名比較")
                st.caption("僅顯示前期與本期皆有資料的券商；新進或本期無資料的券商不列入比較。")
                st.dataframe(table_view, use_container_width=True, hide_index=True)

    st.divider()
    st.markdown("##### 本期交易量概況｜複委託專業機構投資人近三個月「各月」TOP 10")
    if professional_investor_df is None or professional_investor_df.empty:
        st.info("尚未上傳外國買賣彙總統計表。請於上方上傳 Excel，系統會將最近三個有資料的月份分開計算專業機構投資人 TOP 10。")
    elif not {"月份", "排名", "券商", "專業機構投資人金額"}.issubset(professional_investor_df.columns):
        st.warning("目前載入的是舊版專業機構投資人快取，無法直接呈現逐月獨立排名。請重新上傳外國買賣彙總統計表，以更新快取資料。")
    else:
        month_names = professional_investor_df["月份"].dropna().astype(str).drop_duplicates().tolist()
        st.caption(
            "每個月份分別依該月專業機構投資人金額由高至低排名；各月排名互相獨立，" 
            "不計算三個月合計。金額單位為新臺幣億元。"
        )
        month_tabs = st.tabs(month_names)
        for month_tab, month_name in zip(month_tabs, month_names):
            with month_tab:
                month_data = professional_investor_df[
                    professional_investor_df["月份"].astype(str) == month_name
                ].copy()
                month_top10 = month_data.sort_values(
                    ["排名", "專業機構投資人金額"], ascending=[True, False]
                ).head(10).copy()
                month_top10["專業機構投資人金額（億元）"] = (
                    month_top10["專業機構投資人金額"] / 100_000_000
                )

                metric_cols = st.columns(3)
                with metric_cols[0]:
                    st.metric("統計月份", month_name)
                with metric_cols[1]:
                    st.metric("上榜券商", f"{len(month_top10)} 家")
                with metric_cols[2]:
                    top_broker = month_top10.iloc[0]["券商"] if not month_top10.empty else "—"
                    st.metric("本月第一名", str(top_broker))

                chart_col, table_col = st.columns([1.0, 1.2])
                with chart_col:
                    st.markdown(f"**{month_name}｜專業機構投資人金額 TOP 10**")
                    chart_data = month_top10.set_index("券商")[["專業機構投資人金額（億元）"]]
                    st.bar_chart(chart_data, height=360)
                with table_col:
                    st.markdown(f"**{month_name}｜券商排名**")
                    top10_show = month_top10[["排名", "券商代號", "券商", "專業機構投資人金額（億元）"]].copy()
                    top10_show["專業機構投資人金額（億元）"] = top10_show[
                        "專業機構投資人金額（億元）"
                    ].map(lambda x: f"{x:,.2f}")
                    st.dataframe(top10_show, use_container_width=True, hide_index=True, height=360)

        st.download_button(
            "📥 下載最近三個月各月獨立排名（完整券商名單）",
            data=professional_investor_df.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig"),
            file_name="professional_investor_monthly_top10_ranking.csv",
            mime="text/csv",
        )

with tab_fund:
    st.markdown("<div class='section-kicker'>FUND LOOK-THROUGH</div>", unsafe_allow_html=True)
    st.subheader("基金資料庫與持股穿透")

    # 基金交易明細依目前所選排名視角，延續原先快速查看基金的工作流程。
    if current_sub_data.empty:
        st.info("目前沒有可供查看的複委託基金交易資料；仍可直接使用下方成分股查詢（若已上傳）。")
        target_funds_raw = pd.DataFrame()
    else:
        detail_mode = st.radio("基金明細篩選方式", ["依券商篩選", "依投信篩選", "全部複委託基金"], horizontal=True, key="fund_detail_mode")
        if detail_mode == "依券商篩選":
            opts = sorted(current_sub_data["券商"].dropna().astype(str).unique())
            dflt = opts.index("元大證券") if "元大證券" in opts else 0
            target = st.selectbox("選擇券商", opts, index=dflt, key="detail_broker")
            target_funds_raw = current_sub_data[current_sub_data["券商"] == target].copy()
        elif detail_mode == "依投信篩選":
            opts = sorted(current_sub_data["投信"].dropna().astype(str).unique())
            target = st.selectbox("選擇投信", opts, key="detail_amc")
            target_funds_raw = current_sub_data[current_sub_data["投信"] == target].copy()
        else:
            target_funds_raw = current_sub_data.copy()

        fund_list = target_funds_raw.groupby(["投信", "主基金名稱"], as_index=False)["交易金額"].sum()
        fund_list = fund_list.rename(columns={"主基金名稱": "基金名稱", "交易金額": "複委託交易金額"})
        if scale_df is not None and not scale_df.empty:
            fund_list = fund_list.merge(scale_df, left_on="基金名稱", right_on="主基金名稱", how="left").drop(columns=["主基金名稱"])
            fund_list["基金規模（億台幣）"] = (fund_list["基金規模 (台幣)"].fillna(0) / 100000000).round(2)
            fund_list = fund_list.drop(columns=["基金規模 (台幣)"])
        else:
            fund_list["基金規模（億台幣）"] = "未上傳"
        if manager_df is not None and not manager_df.empty:
            fund_list = fund_list.merge(manager_df, left_on="基金名稱", right_on="主基金名稱", how="left").drop(columns=["主基金名稱"])
            fund_list["基金經理人"] = fund_list["基金經理人"].fillna("查無資料")
        else:
            fund_list["基金經理人"] = "未上傳"
        fund_list = fund_list.sort_values("複委託交易金額", ascending=False)
        show_fund_list = fund_list.copy()
        show_fund_list["複委託交易金額"] = show_fund_list["複委託交易金額"].apply(format_money)
        st.markdown("##### 基金交易與基本資料")
        st.dataframe(show_fund_list, use_container_width=True, hide_index=True)

    st.divider()
    st.markdown("##### 🔎 基金成分股查詢")
    if holdings_df is None or holdings_df.empty:
        st.info("尚未上傳基金成分股報表。請在頁面上方的「報表上傳中心」上傳公會成分股 XLS/XLSX。")
    elif not {"投信", "主基金名稱", "基金原始名稱"}.issubset(holdings_df.columns):
        st.warning("目前成分股快取缺少基金索引欄位，請重新上傳原始成分股報表，以完整建立投信與基金清單。")
    else:
        # 第一層依投信篩選；基金清單直接取自成分股報表，不受複委託分類限制。
        holdings_amcs = sorted(
            holdings_df.loc[holdings_df["投信"].astype(str).str.strip() != "", "投信"]
            .dropna().astype(str).unique().tolist()
        )
        if not holdings_amcs:
            st.warning("成分股報表中沒有辨識到投信名稱，請重新上傳原始檔案。")
        else:
            selected_amc = st.selectbox("① 選擇投信", holdings_amcs, key="holdings_amc_select")
            amc_holdings = holdings_df[holdings_df["投信"] == selected_amc].copy()

            # 建立基金名稱索引：同一主基金若有不同級別／原始名稱，仍可透過別名搜尋到。
            fund_index = (
                amc_holdings.groupby("主基金名稱", as_index=False)
                .agg(
                    原始基金名稱=("基金原始名稱", lambda values: "、".join(sorted(set(v for v in values.astype(str) if v)))),
                    持股筆數=("標的名稱", "count"),
                )
            )
            search_word = st.text_input(
                "搜尋基金名稱（可輸入完整名稱或部分關鍵字）",
                placeholder="例如：全球、科技、債券…",
                key=f"holdings_fund_search_{selected_amc}",
            ).strip()
            if search_word:
                search_mask = (
                    fund_index["主基金名稱"].str.contains(re.escape(search_word), case=False, na=False)
                    | fund_index["原始基金名稱"].str.contains(re.escape(search_word), case=False, na=False)
                )
                filtered_fund_index = fund_index[search_mask].copy()
            else:
                filtered_fund_index = fund_index.copy()

            st.caption(
                f"{selected_amc}：共 {len(fund_index):,} 檔基金、{len(amc_holdings):,} 筆持股資料；"
                f"目前符合搜尋條件 {len(filtered_fund_index):,} 檔。基金清單來自成分股原始報表，不限於複委託基金。"
            )
            if filtered_fund_index.empty:
                st.warning("找不到符合關鍵字的基金，請調整搜尋內容或清空搜尋欄位。")
            else:
                fund_options = filtered_fund_index["主基金名稱"].tolist()
                selected_fund = st.selectbox(
                    "② 選擇基金",
                    fund_options,
                    key=f"holdings_fund_select_{selected_amc}",
                )
                one_fund = amc_holdings[amc_holdings["主基金名稱"] == selected_fund].copy()
                one_fund = one_fund.sort_values("名次", na_position="last")

                holding_count = len(one_fund)
                total_holding_amount = one_fund["金額"].sum()
                total_weight = one_fund["占基金淨資產價值之比例(%)"].sum()
                top_holding = one_fund.iloc[0]["標的名稱"] if not one_fund.empty else "—"
                h1, h2, h3, h4 = st.columns(4)
                h1.metric("持有標的數", f"{holding_count} 檔")
                h2.metric("揭露持股金額", format_money(total_holding_amount))
                h3.metric("揭露持股比重", f"{total_weight:.2f}%")
                h4.metric("最大持股", top_holding)

                aliases = sorted(one_fund["基金原始名稱"].dropna().astype(str).unique().tolist())
                if aliases and (len(aliases) > 1 or aliases[0] != selected_fund):
                    st.caption("報表原始基金名稱／級別：" + "；".join(aliases))

                chart_col, holdings_col = st.columns([1, 1.35])
                with chart_col:
                    st.markdown("##### 前十大持股比重")
                    top10 = one_fund.sort_values("占基金淨資產價值之比例(%)", ascending=False).head(10)
                    if not top10.empty:
                        st.bar_chart(top10.set_index("標的名稱")[["占基金淨資產價值之比例(%)"]], height=340)
                with holdings_col:
                    st.markdown("##### 持股明細")
                    visible_cols = ["名次", "標的種類", "標的代號", "標的名稱", "金額", "占基金淨資產價值之比例(%)"]
                    visible = one_fund[visible_cols].copy()
                    visible["金額"] = visible["金額"].apply(format_money)
                    visible["占基金淨資產價值之比例(%)"] = visible["占基金淨資產價值之比例(%)"].map(lambda x: f"{x:.2f}%")
                    st.dataframe(visible, use_container_width=True, hide_index=True, height=410)

                st.download_button(
                    "📥 下載此基金成分股明細",
                    data=one_fund.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig"),
                    file_name=f"{selected_amc}_{selected_fund}_成分股.csv",
                    mime="text/csv",
                )


with tab_data:
    st.markdown("<div class='section-kicker'>DATA CONTROL CENTER</div>", unsafe_allow_html=True)
    st.subheader("資料庫狀態與備份")
    state_rows = [
        ("本期排名", current_df, CURRENT_FILE),
        ("前期排名", previous_df, PREVIOUS_FILE),
        ("基金成分股", holdings_df, HOLDINGS_FILE),
        ("專業機構投資人統計", professional_investor_df, PRO_INVESTOR_FILE),
        ("基金規模", scale_df, SCALE_FILE),
        ("經理人資料", manager_df, MANAGER_FILE),
    ]
    status_data = []
    for label, data, path in state_rows:
        status_data.append({
            "資料類型": label,
            "狀態": "已載入" if data is not None and not data.empty else "未載入",
            "資料筆數": f"{len(data):,}" if data is not None else "—",
            "快取檔案": path.name,
            "檔案存在": "是" if path.exists() else "否",
        })
    st.dataframe(pd.DataFrame(status_data), use_container_width=True, hide_index=True)

    st.markdown("##### 📥 下載處理後的 CSV 快取")
    downloads = [
        ("本期排名", current_df, "latest_report.csv"),
        ("前期排名", previous_df, "previous_report.csv"),
        ("基金成分股", holdings_df, "holdings_report.csv"),
        ("專業機構投資人統計", professional_investor_df, "professional_investor_report.csv"),
        ("基金規模", scale_df, "scale_report.csv"),
        ("經理人資料", manager_df, "manager_report.csv"),
        ("基金分類", mapping_df, "funds_mapping.csv"),
    ]
    download_cols = st.columns(3)
    for idx, (label, data, filename) in enumerate(downloads):
        if data is not None and not data.empty:
            with download_cols[idx % 3]:
                st.download_button(
                    f"⬇️ {label}｜{filename}",
                    data=data.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig"),
                    file_name=filename,
                    mime="text/csv",
                    use_container_width=True,
                    key=f"download_{filename}",
                )
    st.caption("若部署在 Streamlit Cloud 或其他非永久磁碟環境，請定期下載 CSV 備份；重新部署後再將 CSV 放回程式目錄即可載入。")

# =====================================================================
# 頁尾狀態
# =====================================================================
st.markdown(
    "<div style='text-align:center;color:#7892b2;font-size:.76rem;padding:22px 0 8px;'>"
    "FUND FLOW INTELLIGENCE · Built for internal analysis · 請以原始公會報表為準"
    "</div>",
    unsafe_allow_html=True,
)
