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

DEFAULT_CURRENT_PERIOD = "2026/1月-10月"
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
