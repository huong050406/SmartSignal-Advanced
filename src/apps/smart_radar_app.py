import textwrap


# SmartSignal package path bootstrap

import sys as _ss_sys

from pathlib import Path as _SSPath

_SS_PROJECT_ROOT = str(_SSPath(__file__).resolve().parent.parent)

if _SS_PROJECT_ROOT not in _ss_sys.path:

    _ss_sys.path.insert(0, _SS_PROJECT_ROOT)

del _SS_PROJECT_ROOT, _SSPath, _ss_sys





import json

import math

import sqlite3

from datetime import datetime

from patterns.pattern_education import PATTERN_GUIDES, display_pattern_guide

from zoneinfo import ZoneInfo



import pandas as pd

import plotly.graph_objects as go

from plotly.subplots import make_subplots

import streamlit as st



try:

    from apps.ui_consistency import ss_apply_global_theme, ss_page_banner

except ModuleNotFoundError:

    from apps.ui_consistency import ss_apply_global_theme, ss_page_banner



try:

    from apps.ui_consistency import apply_ui_consistency

except ModuleNotFoundError:

    from apps.ui_consistency import apply_ui_consistency





# === SmartSignal UI column cleanup ===

_HIDDEN_UI_COLUMNS = {

    "Kết hợp mẫu hình",

    "+Đồng thuận giảm",

    "+Đồng thuận tăng",

    "Lý do xếp hạng",

}



def _ss_hide_ui_columns(data):

    try:

        if isinstance(data, pd.DataFrame):

            drop_cols = [c for c in _HIDDEN_UI_COLUMNS if c in data.columns]

            if drop_cols:

                return data.drop(columns=drop_cols, errors="ignore")

    except Exception:

        pass

    return data



if not getattr(st, "_ss_hidden_cols_patched", False):

    _ss_orig_dataframe = st.dataframe



    def _ss_patched_dataframe(data=None, *args, **kwargs):

        return _ss_orig_dataframe(_ss_hide_ui_columns(data), *args, **kwargs)



    st.dataframe = _ss_patched_dataframe



    if hasattr(st, "data_editor"):

        _ss_orig_data_editor = st.data_editor



        def _ss_patched_data_editor(data=None, *args, **kwargs):

            return _ss_orig_data_editor(_ss_hide_ui_columns(data), *args, **kwargs)



        st.data_editor = _ss_patched_data_editor



    st._ss_hidden_cols_patched = True

# === end SmartSignal UI column cleanup ===





from apps.radar_day5 import (

    DB, VN, STATUS, DURATION,

    read_all, build_radar

)



from patterns.patterns_day3 import TERMS, get_pivots, detect_one

from engine.scores_day6 import pattern_direction as d6_pattern_direction

from patterns.pattern_plot import detailed_chart

from pipeline.ssi_daily_sync import synchronize, recent_auto_attempt, now_local, latest_allowed_day, SyncError

from apps.learning_sim_pages import render_scenarios, render_paper

from apps.s8_expansion_page import render_s8_expansion



# Tu dien S7/S8 de hien thi, KHONG thay ma pattern trong SQLite.

VN.update(TERMS)



st.set_page_config(

    page_title="SmartSignal",

    layout="wide"

)



ss_apply_global_theme()

apply_ui_consistency()







# =========================

# SMARTSIGNAL DESIGN SYSTEM 2026

# =========================

st.markdown("""

<style>

@import url('https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700;800;900&display=swap');

:root{--ss-violet:#5b21b6;--ss-deep:#211448;--ss-ink:#17223d;--ss-muted:#40516d;--ss-border:#d9def1;--ss-surface:#ffffff}

html,body,[class*="css"],div[data-testid="stApp"],button,input,select,textarea{font-family:'Be Vietnam Pro','Segoe UI',sans-serif!important}

[data-testid="stAppViewContainer"]{background:radial-gradient(ellipse at 83% 0%,#ece5ff 0%,transparent 40%),linear-gradient(125deg,#f5f7ff 0%,#f8faff 48%,#f3efff 100%);color:var(--ss-ink)}

[data-testid="stMainBlockContainer"],.block-container{max-width:1660px;padding-top:1.25rem;padding-bottom:4rem}

[data-testid="stSidebar"]{background:linear-gradient(170deg,#ffffff 0%,#f7f4ff 65%,#ece8ff 100%);border-right:1px solid #d9d4ee;box-shadow:6px 0 30px rgba(35,21,89,.055)}

[data-testid="stSidebar"] [data-testid="stSidebarUserContent"]{padding-top:1.4rem}

[data-testid="stSidebar"] div.stButton>button{background:transparent!important;color:#30234e!important;border:1px solid transparent!important;text-align:left!important;justify-content:flex-start!important;padding-left:15px!important;font-size:.93rem!important;font-weight:700!important;min-height:46px!important;border-radius:11px!important;box-shadow:none!important}

[data-testid="stSidebar"] div.stButton>button:hover{background:#ebe3ff!important;color:#4c1d95!important;border-color:#d9c9ff!important}

[data-testid="stSidebar"] div.stButton>button[kind="primary"], [data-testid="stSidebar"] div.stButton>button[data-testid="stBaseButton-primary"]{background:linear-gradient(100deg,#692de0,#5123bd)!important;color:#fff!important;border:1px solid #622ada!important;box-shadow:0 6px 14px rgba(83,36,177,.24)!important}

[data-testid="stSidebar"] div.stButton>button[kind="primary"] p,[data-testid="stSidebar"] div.stButton>button[data-testid="stBaseButton-primary"] p{color:white!important}

[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p{color:#465472!important;line-height:1.6!important}

h1,h2,h3,h4,h5{color:var(--ss-deep)!important;letter-spacing:-.03em!important;font-weight:850!important}

h1{font-size:2rem!important}h2{font-size:1.52rem!important}h3{font-size:1.2rem!important}

p,li,span,label{line-height:1.6} [data-testid="stMarkdownContainer"] p{color:#293655;font-size:.96rem}

[data-testid="stCaptionContainer"] p,small{color:#53617c!important;font-size:.81rem!important}

[data-testid="stMetric"]{background:linear-gradient(135deg,#fff 45%,#f1ecff 100%);border:1px solid #d9d8f0;border-top:3px solid #8b5cf6;border-radius:17px;padding:18px 20px;box-shadow:0 10px 26px rgba(44,26,98,.085)}

[data-testid="stMetricLabel"] p{color:#3c4563!important;font-size:.83rem!important;font-weight:750!important}

[data-testid="stMetricValue"]{color:#2b1b64!important;font-weight:900!important;font-size:2rem!important;letter-spacing:-.035em}

[data-testid="stVerticalBlockBorderWrapper"]{border-radius:16px!important;border-color:#d8d8ef!important;background:linear-gradient(140deg,#ffffff 0%,#faf9ff 100%)!important;box-shadow:0 6px 22px rgba(53,35,109,.055)}

[data-testid="stExpander"]{border-radius:14px!important;border:1px solid #d7d8eb!important;background:#fff!important;box-shadow:0 4px 15px rgba(46,31,102,.045)}

[data-testid="stExpander"] details summary{font-weight:750!important;color:#2c205c!important;background:#f8f6ff!important;padding:4px 8px!important}

[data-testid="stDataFrame"]{border:1px solid #d8d9eb;border-radius:13px;overflow:hidden;background:#fff;box-shadow:0 5px 14px rgba(39,28,87,.04)}

[data-testid="stSelectbox"]>div,[data-testid="stMultiSelect"]>div,[data-testid="stNumberInput"]>div{border-radius:11px}

[data-baseweb="select"]>div,[data-baseweb="input"]>div{background:#fff!important;border-color:#c9cde4!important}

[data-testid="stWidgetLabel"] p{color:#2c3255!important;font-weight:750!important;font-size:.85rem!important}

div.stButton>button{border-radius:12px!important;border:1px solid #cbc9e9!important;background:#fff!important;color:#402886!important;font-weight:750!important;min-height:2.75rem!important;transition:background .16s,box-shadow .16s,transform .16s}

div.stButton>button:hover{border-color:#8053ed!important;background:#f2ebff!important;color:#5025bb!important;box-shadow:0 5px 16px rgba(94,49,189,.14)!important}

div.stButton>button[kind="primary"],div.stButton>button[data-testid="stBaseButton-primary"]{background:linear-gradient(110deg,#8246ed,#5921c8)!important;border:1px solid #6f36dc!important;color:#fff!important;box-shadow:0 7px 17px rgba(92,36,188,.24)!important}

div.stButton>button[kind="primary"] p,div.stButton>button[data-testid="stBaseButton-primary"] p{color:white!important}

div.stButton>button[kind="primary"]:hover,div.stButton>button[data-testid="stBaseButton-primary"]:hover{background:linear-gradient(110deg,#7437e5,#481ba9)!important;transform:translateY(-1px)!important}

[data-testid="stAlert"]{border-radius:12px!important;border-width:1px!important}

[data-testid="stAlert"] p{color:#273856!important;font-weight:600!important}

[data-testid="stTabs"] [data-baseweb="tab"]{font-weight:750!important;color:#3a3258!important}

.ss-eyebrow{color:#6330ce;font-size:.77rem;text-transform:uppercase;letter-spacing:.14em;font-weight:900}

.ss-hero{padding:23px 28px;border:1px solid #cfc0f2;border-left:6px solid #7943e7;border-radius:18px;background:linear-gradient(110deg,#ffffff 35%,#eee6ff 100%);box-shadow:0 9px 26px rgba(76,42,165,.08);margin:0 0 17px}

.ss-hero h2{font-size:1.72rem;margin:.3rem 0 .45rem;font-weight:900;color:#29185a!important}

.ss-hero p{margin:0;color:#454268!important;font-size:.97rem;font-weight:550}

.ss-section{font-size:1.22rem;font-weight:900;color:#25134f;margin:1.25rem 0 .68rem;padding-left:12px;border-left:5px solid #8148f2;line-height:1.45}

.ss-guide-note{background:linear-gradient(100deg,#fff6e7,#fffaf3);border-left:5px solid #d97706;border-radius:12px;padding:17px 20px;color:#683c0c;font-size:.94rem;font-weight:650;line-height:1.8}

.ss-sidebar-logo{font-size:1.45rem;font-weight:900;color:#351673;margin-bottom:5px;letter-spacing:-.04em}

.ss-sidebar-sub{font-size:.78rem;color:#4d5674;margin-bottom:23px;font-weight:600}

.ss-nav-label{font-weight:850;font-size:.72rem;letter-spacing:.1em;color:#655383;margin-bottom:9px}

.ss-step{display:inline-block;font-weight:900;color:#ffffff;background:linear-gradient(110deg,#8b5cf6,#5921c7);padding:5px 11px;border-radius:9px;margin-bottom:9px;font-size:.76rem;letter-spacing:.06em}

.ss-guide-head{background:linear-gradient(105deg,#42218c 0%,#7544dd 68%,#9569ee 100%);color:#fff;padding:28px 30px;border-radius:18px;margin:12px 0 25px;box-shadow:0 12px 24px rgba(79,39,168,.2)}

.ss-guide-head h2{color:#fff!important;font-size:1.9rem!important;margin:0 0 9px!important}

.ss-guide-head p{color:#f4edff!important;margin:0;font-weight:550}

.ss-guide-card-title{font-size:1.08rem;color:#25134f;font-weight:850;margin:0 0 9px}

.ss-guide-card-body{color:#394866;line-height:1.75;font-size:.91rem}

@media(max-width:900px){.block-container{padding:1rem}.ss-hero{padding:14px}h1{font-size:1.55rem!important}.ss-guide-head{padding:16px}}

.ss-mode-current,.ss-mode-history{padding:17px 21px;border-radius:15px;margin:10px 0 16px;line-height:1.65}

.ss-mode-current{background:linear-gradient(100deg,#ebf9f5,#f4fbff);border:1px solid #a7e4cc;border-left:5px solid #13876a;color:#14513d}

.ss-mode-history{background:linear-gradient(100deg,#f3edff,#faf8ff);border:1px solid #cab8f3;border-left:5px solid #7042db;color:#39246d}

.ss-mode-current strong,.ss-mode-history strong{letter-spacing:.06em;font-size:.94rem}

.ss-mode-current p,.ss-mode-history p{margin:5px 0 0;color:#34445d!important}



/* Newcomer readability; preserve layout without overwriting charts */

[data-testid="stMarkdownContainer"] p{font-size:1.06rem!important;line-height:1.8!important}

[data-testid="stWidgetLabel"] p{font-size:1rem!important}

[data-testid="stCaptionContainer"] p{font-size:.92rem!important;line-height:1.65!important}

[data-testid="stRadio"] label p{font-size:1.02rem!important}

[data-testid="stSidebar"] button p{font-size:1.02rem!important}

/* D6 multi-pattern confluence: information hierarchy and contrast */

.ss-conf-card{border-radius:18px;border:1px solid #cec4ef;background:linear-gradient(115deg,#f8f6ff,#ffffff);padding:18px 20px;margin:15px 0 17px;box-shadow:0 7px 22px rgba(43,24,94,.08)}

.ss-conf-heading{color:#24104c;font-size:1.06rem;font-weight:900;margin-bottom:6px}

.ss-conf-meta{color:#475272;font-size:.88rem;line-height:1.7;font-weight:550}

.ss-conf-badge{display:inline-block;font-size:.77rem;letter-spacing:.02em;font-weight:850;padding:5px 11px;border-radius:999px;margin:0 7px 8px 0}

.ss-conf-agree{background:#d9f7e8;color:#075a3a;border:1px solid #8cdbb5}

.ss-conf-conflict{background:#fff0dd;color:#89440b;border:1px solid #f3bc78}

.ss-conf-neutral{background:#e9e9f5;color:#474265;border:1px solid #d0cae6}

.ss-conf-positive{color:#05603d;font-weight:850}.ss-conf-negative{color:#a33b2d;font-weight:850}

.ss-conf-peer{padding:10px 13px;border-radius:10px;background:#ffffff;border:1px solid #e3dff0;margin:7px 0;color:#26234c;font-weight:650;font-size:.91rem}



/* Customer-first UI: clear navigation and hierarchy */

.ss-customer-header{background:linear-gradient(112deg,#26124d,#48248e 68%,#6840bc);border-radius:21px;padding:25px 29px;margin-bottom:10px;box-shadow:0 14px 28px rgba(49,22,104,.17)}

.ss-customer-header .ss-eyebrow{color:#d6c6ff!important;font-size:.72rem;letter-spacing:.15em}

.ss-customer-header h2{color:#fff!important;font-size:1.83rem!important;margin:8px 0 8px!important;font-weight:900!important}

.ss-customer-header p{color:#f0eaff!important;font-size:.97rem!important;max-width:940px;margin:0!important;line-height:1.7}

.ss-freshness{background:#fff;border:1px solid #d6d7ea;border-radius:13px;padding:11px 16px;color:#243453;font-weight:600;font-size:.86rem;margin-bottom:15px}

.ss-freshness b{color:#341974}.ss-freshness-dot{color:#7a4be4;font-weight:900;margin:0 10px}.ss-freshness-note{color:#5f6880;font-weight:500}

.ss-feature-number{font-size:1.03rem;font-weight:900;color:#7136cd;letter-spacing:.12em;margin:4px 0 9px}

.ss-feature-title{color:#261343;font-size:1.17rem;font-weight:900;margin-bottom:8px}

.ss-feature-subtitle{color:#3c4663;font-size:.93rem;line-height:1.8;min-height:3.7rem;margin-bottom:15px}

[data-testid="stSidebar"] .ss-sidebar-sub{line-height:1.55!important}



/* Readability upgrade for desktop: no changes to analytical data */

html, body, [data-testid="stAppViewContainer"], [data-testid="stMarkdownContainer"] {font-size:17px!important;}

[data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li{font-size:1.07rem!important;line-height:1.74!important;color:#1b2740!important;}

[data-testid="stCaptionContainer"] p, [data-testid="stCaptionContainer"] span, small{font-size:.93rem!important;line-height:1.58!important;color:#485771!important;}

[data-testid="stWidgetLabel"] p{font-size:1.02rem!important;color:#212c48!important;font-weight:800!important;}

[data-testid="stSidebar"] div.stButton>button{font-size:1.03rem!important;min-height:49px!important;}

[data-testid="stSidebar"] .ss-sidebar-sub{font-size:.88rem!important;}

[data-testid="stMetricLabel"] p{font-size:.99rem!important;}

[data-testid="stMetricValue"]{font-size:2.12rem!important;}

[data-testid="stExpander"] details summary p{font-size:1.01rem!important;}

[data-testid="stAlert"] p{font-size:1.04rem!important;line-height:1.65!important;}

.ss-section{font-size:1.36rem!important;}

.ss-conf-meta,.ss-conf-peer{font-size:1rem!important;}

.ss-guide-card-body,.ss-feature-subtitle{font-size:1.03rem!important;}

[data-testid="stDataFrame"]{font-size:1rem!important;}

@media(max-width:820px){[data-testid="stMarkdownContainer"] p{font-size:1rem!important;}[data-testid="stCaptionContainer"] p{font-size:.86rem!important;}}



/* SmartSignal readability pass: desktop and responsive, preserve data and calculations */

html,body,[data-testid="stAppViewContainer"]{font-size:19px!important;}

[data-testid="stMarkdownContainer"] p,[data-testid="stMarkdownContainer"] li{font-size:1.15rem!important;line-height:1.85!important;color:#17243e!important;}

[data-testid="stMarkdownContainer"] h1{font-size:2.35rem!important;line-height:1.3!important;}

[data-testid="stMarkdownContainer"] h2{font-size:1.9rem!important;line-height:1.35!important;}

[data-testid="stMarkdownContainer"] h3{font-size:1.55rem!important;line-height:1.4!important;}

[data-testid="stMarkdownContainer"] h4{font-size:1.3rem!important;line-height:1.45!important;}

[data-testid="stCaptionContainer"] p,[data-testid="stCaptionContainer"] span{font-size:1.0rem!important;color:#3f4d68!important;}

[data-testid="stWidgetLabel"] p{font-size:1.14rem!important;font-weight:800!important;color:#14243d!important;}

[data-testid="stSidebar"] div.stButton>button{font-size:1.14rem!important;min-height:55px!important;}

[data-testid="stExpander"] details summary p{font-size:1.17rem!important;font-weight:800!important;}

[data-testid="stAlert"] p{font-size:1.13rem!important;}

[data-testid="stMetricLabel"] p{font-size:1.1rem!important;}

.stSelectbox [data-baseweb="select"] *, .stTextInput input, .stRadio label p {font-size:1.08rem!important;}

.ss-section{font-size:1.5rem!important;}

.ss-knowledge-intro{font-size:1.2rem;line-height:1.75;font-weight:600;color:#253453;padding:14px 18px;border-left:5px solid #7c3aed;background:#f6f2ff;border-radius:9px;margin:12px 0 17px;}

.ss-knowledge-footer{padding:14px 18px;border-radius:12px;background:#fff7e9;color:#643a0b;font-size:1.07rem;line-height:1.7;margin:14px 0;}

@media(max-width:850px){[data-testid="stMarkdownContainer"] p,[data-testid="stMarkdownContainer"] li{font-size:1.04rem!important;}[data-testid="stWidgetLabel"] p{font-size:1.02rem!important;}}





/* SMARTSIGNAL UNIFIED DESIGN SYSTEM - SIDEBAR AND PAGE HEADER */

[data-testid="stSidebar"] {

    background: linear-gradient(180deg,#25145f,#321779 58%,#211052) !important;

    border-right: 1px solid rgba(255,255,255,.14) !important;

}

[data-testid="stSidebar"] * { color: #f7f3ff; }

[data-testid="stSidebar"] .ss-sidebar-logo {

    color: #fff !important;

    font-size: 1.55rem !important;

    font-weight: 900 !important;

}

[data-testid="stSidebar"] .ss-sidebar-sub { color: #d8ccfa !important; }

[data-testid="stSidebar"] .ss-nav-label { color: #c8b5fa !important; }

[data-testid="stSidebar"] div.stButton > button {

    background: transparent !important;

    color: #f5efff !important;

    border: 1px solid transparent !important;

    border-radius: 12px !important;

    min-height: 45px !important;

    font-weight: 700 !important;

    box-shadow: none !important;

}

[data-testid="stSidebar"] div.stButton > button p { color: #f5efff !important; }

[data-testid="stSidebar"] div.stButton > button:hover {

    background: rgba(153,111,255,.24) !important;

    border-color: rgba(255,255,255,.16) !important;

}

[data-testid="stSidebar"] div.stButton > button[kind="primary"],

[data-testid="stSidebar"] div.stButton > button[data-testid="stBaseButton-primary"] {

    background: linear-gradient(100deg,#8245ed,#a044e9) !important;

    color: white !important;

    box-shadow: 0 5px 16px rgba(132,65,230,.35) !important;

}

[data-testid="stSidebar"] div.stButton > button[kind="primary"] p,

[data-testid="stSidebar"] div.stButton > button[data-testid="stBaseButton-primary"] p {

    color: white !important;

}

.ss-customer-header {

    background:

        radial-gradient(circle at 85% 30%,rgba(255,255,255,.17),transparent 24%),

        linear-gradient(105deg,#291568 0%,#5926bc 57%,#176eaa 100%) !important;

    border: none !important;

    border-radius: 17px !important;

    padding: 25px 29px !important;

    box-shadow: 0 9px 24px rgba(63,24,131,.17) !important;

}

.ss-customer-header h2 { color: white !important; }

.ss-customer-header p { color: #f5efff !important; }

.ss-customer-header .ss-eyebrow { color: #e2d5ff !important; }

[data-testid="stVerticalBlockBorderWrapper"] {

    border-radius: 16px !important;

    border: 1px solid #e0d9f0 !important;

    background: rgba(255,255,255,.91) !important;

    box-shadow: 0 5px 17px rgba(65,39,125,.055) !important;

}

[data-testid="stDataFrame"] {

    border: 1px solid #ded7ed !important;

    border-radius: 13px !important;

    overflow: hidden !important;

}





/* SS_SIDEBAR_FINAL_OVERRIDE_20261201 */



/* Sidebar background */

[data-testid="stSidebar"],

section[data-testid="stSidebar"] {

    background: linear-gradient(

        180deg, #25145f 0%, #321779 58%, #211052 100%

    ) !important;

    border-right: 1px solid rgba(255,255,255,.14) !important;

}



/* Sidebar branding */

[data-testid="stSidebar"] .ss-sidebar-logo {

    color: #ffffff !important;

    font-size: 1.55rem !important;

    font-weight: 900 !important;

}



[data-testid="stSidebar"] .ss-sidebar-sub {

    color: #ded3ff !important;

}



[data-testid="stSidebar"] .ss-nav-label {

    color: #c8b5fa !important;

}



/* All unselected navigation buttons */

[data-testid="stSidebar"] div[data-testid="stButton"] > button,

[data-testid="stSidebar"] div.stButton > button {

    background: transparent !important;

    background-color: transparent !important;

    color: #f7f3ff !important;

    -webkit-text-fill-color: #f7f3ff !important;

    border: 1px solid transparent !important;

    border-radius: 12px !important;

    min-height: 47px !important;

    font-size: 1.03rem !important;

    font-weight: 700 !important;

    text-align: left !important;

    justify-content: flex-start !important;

    padding-left: 15px !important;

    box-shadow: none !important;

    transition: all .2s ease !important;

}



/* Force all inner text to remain visible */

[data-testid="stSidebar"] div[data-testid="stButton"] > button *,

[data-testid="stSidebar"] div.stButton > button * {

    color: #f7f3ff !important;

    -webkit-text-fill-color: #f7f3ff !important;

}



/* Hover */

[data-testid="stSidebar"] div[data-testid="stButton"] > button:hover,

[data-testid="stSidebar"] div.stButton > button:hover {

    background: rgba(153,111,255,.24) !important;

    background-color: rgba(153,111,255,.24) !important;

    border-color: rgba(255,255,255,.2) !important;

}



/* Active navigation */

[data-testid="stSidebar"] div[data-testid="stButton"] > button[kind="primary"],

[data-testid="stSidebar"] div[data-testid="stButton"] > button[data-testid="stBaseButton-primary"],

[data-testid="stSidebar"] div.stButton > button[kind="primary"],

[data-testid="stSidebar"] div.stButton > button[data-testid="stBaseButton-primary"] {

    background: linear-gradient(100deg,#8245ed,#a044e9) !important;

    background-color: #8245ed !important;

    color: #ffffff !important;

    -webkit-text-fill-color: #ffffff !important;

    border: 1px solid rgba(255,255,255,.18) !important;

    box-shadow: 0 5px 16px rgba(132,65,230,.35) !important;

}



[data-testid="stSidebar"] div[data-testid="stButton"] > button[kind="primary"] *,

[data-testid="stSidebar"] div[data-testid="stButton"] > button[data-testid="stBaseButton-primary"] *,

[data-testid="stSidebar"] div.stButton > button[kind="primary"] *,

[data-testid="stSidebar"] div.stButton > button[data-testid="stBaseButton-primary"] * {

    color: #ffffff !important;

    -webkit-text-fill-color: #ffffff !important;

}



/* Sidebar captions */

[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {

    color: #ded3ff !important;

}



/* Sidebar divider */

[data-testid="stSidebar"] hr {

    border-color: rgba(255,255,255,.3) !important;

}



</style>

""", unsafe_allow_html=True)



# =========================

# 1. CAU HINH VA DIEU HUONG

# =========================



PAGES = ["Tổng quan", "Smart Radar", "Chart Analyzer", "Pattern Academy", "Trade Lab", "Kịch bản giá", "Giao dịch ảo", "Thư viện kiến thức", "Khám phá mẫu hình giá", "Hướng dẫn"]



OUTCOME_VN = {

    "SUCCESS": "Thành công",

    "FAILURE": "Thất bại",

    "NO_TOUCH": "Chưa chạm ngưỡng",

    "AMBIGUOUS": "Chưa rõ kết quả",

    "CENSORED": "Chưa đủ dữ liệu",

    "DIRECTION_UNKNOWN": "Chưa rõ hướng",

    "FORMATION_INVALIDATED": "Mẫu hình mất hiệu lực",

    "FORMATION_PENDING": "Chờ xác nhận",

    "NOT_EVALUATED": "Chưa đánh giá"

}



# Nhóm nội dung dành cho người sử dụng; không thay đổi mã D3/S7/S8.

CANDLE_CODES = {

    'DOJI', 'HAMMER', 'INVERTED_HAMMER', 'HANGING_MAN',

    'SHOOTING_STAR', 'BULLISH_ENGULFING', 'BEARISH_ENGULFING',

    'BULLISH_HARAMI', 'BEARISH_HARAMI', 'MORNING_STAR',

    'EVENING_STAR', 'PIERCING', 'DARK_CLOUD_COVER'

}





def nhom_mau_hinh(code):

    return 'Mẫu hình nến (S7)' if str(code) in CANDLE_CODES else 'Mẫu hình giá (S8)'





def tim_mau_hinh(text, query):

    # Tìm không phân biệt dấu tiếng Việt, cho phép tìm bằng mã hoặc tên.

    import unicodedata

    def normal(x):

        chars = unicodedata.normalize('NFD', str(x).lower().replace('đ', 'd'))

        return ''.join(c for c in chars if unicodedata.category(c) != 'Mn')

    return normal(query.strip()) in normal(text)





def muc_uu_tien_lich_su(row):

    """Ưu tiên xem lại cấu trúc có căn cứ hình học, KHÔNG ước lượng tỉ lệ thắng.



    Không đọc outcome của D4 hoặc giá ở các phiên sau ngày tín hiệu.

    """

    status = str(row.get('latest_status', '')).upper()

    score = {'CONFIRMED': 50, 'CANDIDATE': 31,

             'FORMING': 18, 'BREAKOUT_WEAK': 26,

             'INVALIDATED': 4, 'EXPIRED': 4}.get(status, 10)

    try:

        attrs = json.loads(row.get('attributes_json') or '{}')

        if not isinstance(attrs, dict):

            attrs = {}

    except (TypeError, ValueError):

        attrs = {}

    anchors = attrs.get('anchors')

    if isinstance(anchors, list) and len(anchors) >= 2:

        score += 12

    if any(isinstance(attrs.get(k), list) and len(attrs[k]) == 2

           for k in ('upper_points', 'lower_points', 'neck_points')):

        score += 10

    if str(row.get('start_date', '')) and str(row.get('available_date', '')):

        score += 4

    if status in ('INVALIDATED', 'EXPIRED'):

        score = min(score, 14)

    return (round(min(score, 100)),

            'Cao' if score >= 65 else ('Trung bình' if score >= 35 else 'Thấp'))



def ten_mau(x):

    return VN.get(str(x), str(x).replace("_", " ").title())



def ten_trang_thai(x):

    return STATUS.get(str(x), str(x))



# Nhom ket qua de hieu cho khach hang; nhan D4 nguyen goc van duoc giu.

KET_QUA_NHOM = ("Tất cả", "Thành công", "Thất bại", "Chưa có kết luận")



def nhom_ket_qua(x):

    code = str(x).strip().upper()

    if code == "SUCCESS":

        return "Thành công"

    if code == "FAILURE":

        return "Thất bại"

    # Bao gom pending, censored, ambiguous, invalidated, unknown va gia tri thieu.

    return "Chưa có kết luận"



def ten_ket_qua(x):

    return OUTCOME_VN.get(str(x), "Chưa đánh giá" if pd.isna(x) else str(x))



def chuyen_trang(page, symbol=None, event=None):

    # Callback chay truoc khi widget trang duoc tao lai

    st.session_state.page_d5 = page



    if symbol is not None:

        st.session_state.active_symbol_d5 = symbol



    if event is not None:

        st.session_state.active_event_d5 = event



    # Gan gia tri truoc lan Streamlit tao lai cac widget chuyen trang.

    if symbol is not None and page == "Chart Analyzer":

        st.session_state.chart_symbol_d5 = symbol

        st.session_state.chart_current_symbol = symbol

        st.session_state.chart_live_event_id = str(event["event_id"]) if event is not None and event.get("event_id") is not None else st.session_state.get("chart_live_event_id")

        st.session_state.chart_mode_d5 = "Tín hiệu hiện tại"

    if symbol is not None and page == "Pattern Academy":

        st.session_state.academy_symbol_d5 = symbol





# SS_RADAR_VISUAL_V11: presentation only.



# SS_RADAR_ICON_COLOR_V121: visual-only helpers.



def ss_v121_icon(name):

    from html import escape



    s = str(name).casefold()



    if "hai đỉnh" in s or "double top" in s:

        path = "M2 18 L6 6 L10 17 L14 6 L22 18"

    elif "hai đáy" in s or "double bottom" in s:

        path = "M2 6 L6 18 L10 7 L14 18 L22 6"

    elif "tam giác" in s:

        path = "M3 4 L21 12 L3 20 Z"

    elif "nêm" in s:

        path = "M3 4 L21 9 M3 20 L21 15 M21 9 L21 15"

    elif "cờ" in s:

        path = "M5 22 V3 L20 6 L20 15 L5 12"

    elif "vai đầu vai" in s:

        path = "M2 19 L5 12 L8 16 L12 4 L16 16 L19 12 L22 19"

    elif "cốc" in s:

        path = "M3 5 Q3 19 12 19 T21 5"

    elif "đáy tròn" in s:

        path = "M2 5 Q12 27 22 5"

    elif "EMA" in s:

        path = "M2 18 C7 18 8 6 13 10 S19 15 22 4"

    elif "RSI" in s:

        path = "M2 15 L6 15 L9 6 L13 20 L17 9 L22 9"

    elif "MACD" in s:

        path = "M3 20 V11 M8 20 V5 M13 20 V14 M18 20 V7"

    elif "khối lượng" in s:

        path = "M3 20 V13 M8 20 V7 M13 20 V11 M18 20 V3"

    else:

        path = "M2 18 L7 12 L11 15 L16 5 L22 9"



    return (

        '<span class="ss-v121-icon" aria-hidden="true">'

        '<svg viewBox="0 0 24 24" '

        'fill="none" stroke="currentColor" '

        'stroke-width="1.8" '

        'stroke-linecap="round" '

        'stroke-linejoin="round">'

        '<path d="' + escape(path, quote=True) + '"/>'

        '</svg></span>'

    )





def ss_v121_d6_table(df):

    from html import escape

    import pandas as pd



    if df is None or df.empty:

        return ""



    result = [

        '<div class="ss-v121-table-wrap">',

        '<table class="ss-v121-table">',

        '<thead><tr>'

    ]



    for name in df.columns:

        result.append(

            "<th>" + escape(str(name)) + "</th>"

        )



    result.append("</tr></thead><tbody>")



    def safe(value):

        if value is None:

            return "—"

        try:

            if pd.isna(value):

                return "—"

        except (ValueError, TypeError):

            pass

        return escape(str(value))



    for values in df.itertuples(index=False, name=None):

        result.append("<tr>")



        for i, value in enumerate(values):

            if i == 0:

                result.append(

                    '<td class="ss-v121-factor">'

                    + ss_v121_icon(value)

                    + '<span>'

                    + safe(value)

                    + '</span></td>'

                )

            elif i == 1:

                result.append(

                    '<td class="ss-v121-up">'

                    + safe(value)

                    + '</td>'

                )

            elif i == 2:

                result.append(

                    '<td class="ss-v121-down">'

                    + safe(value)

                    + '</td>'

                )

            else:

                result.append(

                    '<td class="ss-v121-note">'

                    + safe(value)

                    + '</td>'

                )



        result.append("</tr>")



    result.append("</tbody></table></div>")

    return "".join(result)





def ss_v11_radar_table_html(table):

    from html import escape

    import pandas as pd



    cols = [

        "Mã", "Mẫu hình", "Trạng thái",

        "Ngày nhận diện", "Điểm tăng",

        "Điểm giảm", "MUA/BÁN/CHỜ"

    ]



    missing = [x for x in cols if x not in table.columns]

    if missing:

        raise ValueError(

            "Radar missing columns: " + ", ".join(missing)

        )



    df = table.loc[:, cols]



    output = [

        '<div class="ss-v11-scroll">',

        '<table class="ss-v11-table">',

        '<thead><tr>'

    ]



    titles = [

        "Mã", "Mẫu hình", "Trạng thái",

        "Ngày tín hiệu", "Điểm tăng",

        "Điểm giảm", "Đánh giá D6"

    ]



    for title in titles:

        output.append(

            "<th>" + escape(title) + "</th>"

        )



    output.append("</tr></thead><tbody>")



    def clean(value):

        if value is None:

            return "—"

        try:

            if pd.isna(value):

                return "—"

        except (TypeError, ValueError):

            pass

        return escape(str(value))



    def number(value):

        try:

            value = float(value)

            if pd.notna(value):

                return f"{value:.1f}"

        except (TypeError, ValueError):

            pass

        return clean(value)



    for values in df.itertuples(index=False, name=None):

        symbol, pattern, status, day, bull, bear, decision = values



        state = str(status or "")

        result = str(decision or "")



        if "Vừa xác nhận" in state or "Đã xác nhận" in state:

            state_class = "confirmed"

        elif "Chờ xác nhận" in state:

            state_class = "pending"

        else:

            state_class = "forming"



        if "BÁN" in result.upper():

            result_class = "sell"

        elif "MUA" in result.upper():

            result_class = "buy"

        else:

            result_class = "watch"



        output.append("<tr>")

        output.append(

            '<td class="ss-v11-ticker">'

            + clean(symbol) + "</td>"

        )

        output.append(

            '<td><div class="ss-v121-pattern">'

            + ss_v121_icon(pattern)

            + '<span>' + clean(pattern) + '</span>'

            + '</div></td>'

        )

        output.append(

            '<td><span class="ss-v11-pill ' +

            state_class + '">' +

            clean(status) + "</span></td>"

        )

        output.append("<td>" + clean(day) + "</td>")

        output.append(

            '<td class="ss-v11-number">' +

            number(bull) + "</td>"

        )

        output.append(

            '<td class="ss-v11-number">' +

            number(bear) + "</td>"

        )

        output.append(

            '<td><span class="ss-v11-pill ' +

            result_class + '">' +

            clean(decision) + "</span></td>"

        )

        output.append("</tr>")



    output.append("</tbody></table></div>")

    return "".join(output)







# SS_CHART_ANALYZER_V13 - UI presentation only



def ss_ca13_icon(name):

    from html import escape

    text = str(name).casefold()



    if "tam giác" in text:

        d = "M3 4 L21 12 L3 20 Z"

    elif "hai đỉnh" in text:

        d = "M2 18 L6 5 L11 18 L16 5 L22 18"

    elif "hai đáy" in text:

        d = "M2 5 L6 18 L11 5 L16 18 L22 5"

    elif "vai đầu vai" in text:

        d = "M2 19 L5 12 L8 16 L12 4 L16 16 L19 12 L22 19"

    elif "cờ" in text:

        d = "M5 22 V3 L20 6 L20 15 L5 12"

    elif "nêm" in text:

        d = "M3 4 L21 9 M3 20 L21 15"

    elif "rsi" in text:

        d = "M2 15 L6 15 L9 5 L13 20 L17 9 L22 9"

    elif "macd" in text:

        d = "M3 20 V11 M8 20 V5 M13 20 V13 M18 20 V7"

    elif "ema" in text:

        d = "M2 18 C7 18 8 6 13 10 S19 15 22 4"

    elif "khối lượng" in text:

        d = "M3 20 V13 M8 20 V7 M13 20 V11 M18 20 V3"

    else:

        d = "M2 18 L7 12 L11 15 L16 5 L22 9"



    return (

        '<span class="ss-ca13-icon">'

        '<svg viewBox="0 0 24 24" fill="none" '

        'stroke="currentColor" stroke-width="1.8" '

        'stroke-linecap="round" stroke-linejoin="round">'

        '<path d="' + escape(d, quote=True) + '"/>'

        '</svg></span>'

    )





def ss_ca13_selected(event, latest):

    from html import escape



    name = ten_mau(event.get("pattern"))

    status = ten_trang_thai(event.get("latest_status"))

    day = str(

        event.get("status_date")

        or event.get("available_date")

        or latest

    )



    return (

        '<div class="ss-ca13-selected">'

        + ss_ca13_icon(name)

        + '<div><div class="ss-ca13-name">'

        + escape(name)

        + '</div><span class="ss-ca13-status">'

        + escape(status)

        + '</span><span class="ss-ca13-date">'

        + escape(day)

        + '</span></div></div>'

    )





def ss_ca13_knowledge(event):

    from html import escape



    name = ten_mau(event.get("pattern"))

    text = name.casefold()



    if "tam giác rào chắn tăng" in text:

        description = (

            "Các đỉnh gần ngang nhau và các đáy cao dần "

            "tạo thành vùng giá thu hẹp. Mẫu hình thường "

            "được theo dõi như khả năng tiếp diễn xu hướng "

            "tăng, nhưng cần phá vỡ cạnh trên để xác nhận."

        )

    elif "tam giác" in text:

        description = (

            "Giá dao động giữa hai cạnh hội tụ. "

            "Hướng phá vỡ cần được xác nhận bằng diễn biến "

            "giá, không mặc định sẽ tăng."

        )

    elif "hai đỉnh" in text:

        description = (

            "Giá tạo hai đỉnh gần nhau. Khả năng đảo chiều "

            "giảm được củng cố khi phá vùng đáy giữa hai đỉnh."

        )

    elif "hai đáy" in text:

        description = (

            "Giá hình thành hai vùng đáy gần nhau. "

            "Khả năng tăng được củng cố khi vượt "

            "vùng đỉnh ở giữa."

        )

    elif "nêm" in text:

        description = (

            "Hai cạnh giá thu hẹp dần. Cần kiểm tra "

            "hướng phá vỡ và xu hướng trước mẫu hình."

        )

    elif "cờ" in text:

        description = (

            "Sau một nhịp giá rõ rệt, giá tích lũy "

            "trong vùng hẹp. Hướng tiếp diễn cần được "

            "xác nhận bằng phá vỡ phù hợp."

        )

    else:

        description = (

            "Mẫu hình được nhận diện từ cấu trúc giá. "

            "Cần xem vị trí các đỉnh, đáy và điều kiện "

            "xác nhận trực tiếp trên biểu đồ."

        )



    rows = [

        ("Mẫu hình là gì?", description),

        (

            "Tỷ lệ thành công",

            "Chưa có tỷ lệ kiểm định riêng đủ căn cứ "

            "để công bố."

        ),

        (

            "Điểm D6 là gì?",

            "Đánh giá tổng hợp mẫu hình, EMA, RSI, "

            "MACD, khối lượng và phân kỳ. Điểm này "

            "không phải xác suất thắng."

        )

    ]



    html = [

        '<div class="ss-ca13-knowledge">',

        '<div class="ss-ca13-knowledge-title">',

        ss_ca13_icon(name),

        '<span>Kiến thức: ',

        escape(name),

        '</span></div>'

    ]



    for label, value in rows:

        html.append(

            '<div class="ss-ca13-knowledge-row">'

            '<b>' + escape(label) + '</b>'

            '<span>' + escape(value) + '</span>'

            '</div>'

        )



    html.append("</div>")

    return "".join(html)





def ss_ca13_table(df):

    from html import escape

    import pandas as pd



    if df is None or df.empty:

        return ""



    columns = list(df.columns)



    out = [

        '<div class="ss-ca13-table-wrap">',

        '<table class="ss-ca13-table"><thead><tr>'

    ]



    for column in columns:

        out.append(

            "<th>" + escape(str(column)) + "</th>"

        )



    out.append("</tr></thead><tbody>")



    def safe(value):

        if value is None:

            return "—"

        try:

            if pd.isna(value):

                return "—"

        except (ValueError, TypeError):

            pass

        return escape(str(value))



    for values in df.itertuples(index=False, name=None):

        out.append("<tr>")



        for i, value in enumerate(values):

            field = str(columns[i]).casefold()



            if field == "yếu tố":

                out.append(

                    '<td class="ss-ca13-factor">'

                    + ss_ca13_icon(value)

                    + '<b>' + safe(value) + '</b></td>'

                )



            elif field in ("điểm tăng", "điểm giảm"):

                color = (

                    "up" if field == "điểm tăng"

                    else "down"

                )

                out.append(

                    '<td class="ss-ca13-num">'

                    '<span class="ss-ca13-' + color + '">'

                    + safe(value)

                    + '</span></td>'

                )



            else:

                out.append(

                    '<td class="ss-ca13-explain">'

                    + safe(value)

                    + '</td>'

                )



        out.append("</tr>")



    out.append("</tbody></table></div>")

    return "".join(out)



st.session_state.setdefault("page_d5", "Tổng quan")

if st.session_state.page_d5 in {"Học từ đầu", "Giải thích thị trường"}:

    st.session_state.page_d5 = "Tổng quan"

st.session_state.setdefault("active_symbol_d5", None)

st.session_state.setdefault("active_event_d5", None)



DECISION_VN = {"MUA": "MUA (mô phỏng)", "BAN": "BÁN (mô phỏng)", "CHO": "CHỜ"}



# Góc nhìn theo dõi: phân lớp GIẢI THÍCH từ điểm D6 đã lưu,

# tuyệt đối không đổi quyết định MUA/BÁN/CHỜ và không ghi database.

# 12 điểm là ngưỡng hiển thị định hướng, KHÔNG phải ngưỡng giao dịch.

THEO_DOI_MARGIN = 12.0



def goc_nhin_d6(score):

    if not score:

        return 'Chưa chấm', 'Chưa có điểm D6 cho sự kiện này.'

    decision = str(score.get('decision') or 'CHO')

    if decision == 'MUA':

        return 'MUA', 'Đã đáp ứng các điều kiện MUA của D6.'

    if decision == 'BAN':

        return 'BÁN', 'Đã đáp ứng các điều kiện BÁN của D6.'

    bull = _safe_number(score.get('bull_score'))

    bear = _safe_number(score.get('bear_score'))

    direction = str(score.get('pattern_direction') or '').upper()

    conflict = score.get('confluence_status') == 'MÂU THUẪN'

    if conflict:

        return 'Tín hiệu trái chiều', 'Có mẫu hình khác hướng; không nên suy ra kịch bản duy nhất.'

    diff = bull - bear

    if diff >= THEO_DOI_MARGIN and direction != 'DOWN':

        return 'Theo dõi tăng', f'Điểm tăng vượt điểm giảm {diff:.1f}; D6 vẫn CHỜ do chưa đủ điều kiện xác nhận hoặc ngưỡng giao dịch.'

    if diff <= -THEO_DOI_MARGIN and direction != 'UP':

        return 'Theo dõi giảm', f'Điểm giảm vượt điểm tăng {-diff:.1f}; D6 vẫn CHỜ do chưa đủ điều kiện xác nhận hoặc ngưỡng giao dịch.'

    if abs(diff) >= THEO_DOI_MARGIN:

        return 'Tín hiệu trái chiều', 'Điểm kỹ thuật nghiêng ngược hướng mẫu hình; cần kiểm tra trên biểu đồ.'

    return 'Trung lập', f'Chênh lệch hai phía chỉ {abs(diff):.1f} điểm, chưa có ưu thế rõ.'





# Muc uu tien kiem chung mau hinh (KHONG la xac suat dung).

# Chi dung du lieu da biet tai as-of, khong dung nhan ket qua tuong lai D4.

# Khong thay doi D3, D6 hoac gia tri diem trong SQLite.

def xep_uu_tien_mau_hinh(radar_rows, score_map, bars_df):

    if radar_rows.empty:

        return radar_rows.copy()

    out = radar_rows.copy()

    dates_by_symbol = {str(sym): sorted(str(d) for d in group['trading_date'].unique())

                       for sym, group in bars_df.groupby('symbol')}

    records = out.to_dict('records')

    # Gan co CAN KIEM TRA TRUNG, khong tu dong gop boi chua co fingerprint pivot.

    duplicate_candidates = set()

    indices={sym:{d:i for i,d in enumerate(days)} for sym,days in dates_by_symbol.items()}

    groups={}

    for row in records:

        sym=str(row.get('symbol')); pos=indices.get(sym,{}).get(str(row.get('available_date')))

        if pos is not None: groups.setdefault((sym,str(row.get('pattern'))),[]).append((pos,str(row.get('event_id'))))

    for group in groups.values():

        group.sort()

        for (a,e1),(b,e2) in zip(group,group[1:]):

            if b-a<=5: duplicate_candidates.update((e1,e2))

    rank_data = []

    for row in records:

        event_id = str(row.get('event_id'))

        status = str(row.get('latest_status') or '').upper()

        points = {'CONFIRMED':45, 'CANDIDATE':27, 'FORMING':14, 'BREAKOUT_WEAK':20}.get(status, 0)

        why = []

        if status in ('INVALIDATED', 'EXPIRED'):

            points = 0

            why.append('Cau truc het hieu luc')

        elif status == 'CONFIRMED':

            why.append('Da xac nhan theo quy tac D3')

        elif status == 'CANDIDATE':

            why.append('Chua co breakout xac nhan')

        else:

            why.append('Dang hinh thanh / chua hoan tat')

        dates = dates_by_symbol.get(str(row.get('symbol')), [])

        date_index = indices.get(str(row.get("symbol")), {})

        idx = date_index.get(str(row.get('available_date')))

        age = len(dates)-1-idx if idx is not None else None

        if age is not None and status not in ('INVALIDATED','EXPIRED'):

            if age <= 3:

                points += 15

            elif age <= 10:

                points += 8

            else:

                why.append('Su kien khong con moi')

        score = score_map.get(event_id)

        if score and str(score.get('asof_date')) == str(dates[-1] if dates else ''):

            bull = _safe_number(score.get('bull_score'))

            bear = _safe_number(score.get('bear_score'))

            direction = str(score.get('pattern_direction') or '').upper()

            margin = bull-bear

            if direction in ('UP','DOWN'):

                same = (direction == 'UP' and margin >= 15) or (direction == 'DOWN' and margin <= -15)

                opposite = (direction == 'UP' and margin <= -15) or (direction == 'DOWN' and margin >= 15)

                if same:

                    points += 12

                    why.append('Chi bao D6 dong huong')

                elif opposite:

                    points -= 20

                    why.append('Chi bao D6 trai huong')

            cf = str(score.get('confluence_status') or '').upper()

            if any(t in cf for t in ('MÂU THUẪN','MAU THUAN','CONFLICT')):

                points -= 15

                why.append('Cac mau hinh lien quan mau thuan')

            elif any(t in cf for t in ('ĐỒNG THUẬN','DONG THUAN','AGREE')):

                points += 5

                why.append('Co dong thuan mau hinh D6')

        if event_id in duplicate_candidates:

            points -= 8

            why.append('Co su kien cung loai gan ngay: can doi chieu pivot')

        points = max(0,min(100,points))

        if status in ('INVALIDATED', 'EXPIRED'):

            level = 'Thấp'

        elif points >= 65:

            level = 'Cao'

        elif points >= 38:

            level = 'Trung bình'

        else:

            level = 'Thấp'

        rank_data.append((points,level,'; '.join(why)))

    out['uu_tien_diem_noi_bo'] = [x[0] for x in rank_data]

    out['uu_tien_mau_hinh'] = [x[1] for x in rank_data]

    out['uu_tien_ly_do'] = [x[2] for x in rank_data]

    return out.sort_values(['uu_tien_diem_noi_bo','status_date','available_date'],

                           ascending=[False,False,False],kind='stable')



@st.cache_data(show_spinner=False, max_entries=4, ttl=120)

def tai_diem_d6(mtime):

    # Chi doc bang diem; khong can chay lai D1-D4.

    with sqlite3.connect(DB.resolve().as_uri()+'?mode=ro', uri=True) as con:

        available = con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='signal_scores_day6'").fetchone()

        if not available:

            return pd.DataFrame()

        return pd.read_sql_query("SELECT * FROM signal_scores_day6", con)



def _safe_number(value, default=0.0):

    try:

        n = float(value)

        return n if pd.notna(n) else default

    except (TypeError, ValueError):

        return default





def _confluence_payload(score):

    # Strictly read stored, D6-audited confluence. Never infer support from

    # nearby chart patterns or from D4 future outcomes.

    status = score.get('confluence_status')

    if not isinstance(status, str) or not status.strip():

        return None

    raw = score.get('confluence_peers_json')

    try:

        peers = json.loads(raw) if isinstance(raw, str) and raw else {}

    except (ValueError, TypeError):

        peers = {}

    if not isinstance(peers, dict):

        peers = {}

    return status, peers.get('agree') or [], peers.get('oppose') or []





def hien_dong_thuan_d6(score, compact=False):

    """SS_D6_SIMPLIFIED_V10: display stored D6 evidence only."""

    if not score:

        return



    parsed = _confluence_payload(score)

    if parsed is None:

        return



    status, agrees, opposes = parsed

    from html import escape



    n_same = len(agrees)

    n_other = len(opposes)



    if n_same and n_other:

        title = "Có mẫu hình hỗ trợ và trái chiều"

        explanation = (

            f"Có {n_same} mẫu hình cùng hướng và "

            f"{n_other} mẫu hình trái hướng trong 5 phiên. "

            "Các dấu hiệu chưa thống nhất về hướng."

        )

    elif n_other or "MÂU THUẪN" in str(status).upper():

        title = "Có mẫu hình cho tín hiệu trái chiều"

        explanation = (

            f"Ghi nhận {n_other} mẫu hình khác nhóm trái hướng "

            "trong 5 phiên. Nên kiểm tra thêm trên biểu đồ."

        )

    elif n_same:

        title = "Có mẫu hình khác hỗ trợ"

        explanation = (

            f"Ghi nhận {n_same} mẫu hình khác nhóm cùng hướng "

            "trong 5 phiên gần đây."

        )

    else:

        title = "Chưa tìm thấy mẫu hình hỗ trợ thêm"

        explanation = (

            "Trong 5 phiên gần đây, hệ thống chưa tìm thấy "

            "mẫu hình khác nhóm, cùng hướng, đủ điều kiện "

            "hỗ trợ mẫu hình đang xem. Điều này không có nghĩa "

            "các chỉ báo đang mâu thuẫn hoặc tín hiệu chính "

            "bị bác bỏ."

        )



    st.markdown(

        '<div class="ss-conf-card">'

        '<div class="ss-conf-heading">'

        'Mẫu hình khác có hỗ trợ không?'

        '</div><div class="ss-conf-meta">'

        '<b>' + escape(title) + '</b>'

        '<div>' + escape(explanation) + '</div>'

        '</div></div>',

        unsafe_allow_html=True

    )



    if not compact and (agrees or opposes):

        with st.expander("Xem các mẫu hình liên quan",

                         expanded=False):

            for label, items in (

                ("Cùng hướng", agrees),

                ("Trái hướng", opposes)

            ):

                if items:

                    st.markdown("**" + label + "**")

                    for item in items[:5]:

                        pat = ten_mau(item.get("pattern", ""))

                        state = ten_trang_thai(

                            item.get("status", "")

                        )

                        dist = item.get(

                            "distance_sessions", "—"

                        )

                        st.markdown(

                            f"- **{pat}** · {state} · "

                            f"cách {dist} phiên"

                        )









# SS_RADAR_TERMINAL_V8 - display only

def ss_v8_card(label, value, theme, note):

    from html import escape

    if theme not in (

        "ss-v8-green","ss-v8-pink",

        "ss-v8-purple","ss-v8-orange"

    ):

        theme = "ss-v8-purple"

    st.markdown(

        '<div class="ss-v8-kpi '+theme+'">'

        + '<div class="label">'+escape(str(label))+'</div>'

        + '<div class="value">'+escape(str(value))+'</div>'

        + '<div class="note">'+escape(str(note))+'</div>'

        + '</div>',

        unsafe_allow_html=True

    )



# SS_CHART_CLEANUP_V15

def hien_chi_tiet_diem(event_id, score_lookup, show_watch=True, show_confluence=True):

    """Hien diem dung event_id, khong gan nhan D6 cho cac ca lich su khac."""

    score = score_lookup.get(str(event_id))

    st.markdown('<div class="ss-v8-heading">Vì sao SmartSignal đưa ra đánh giá này?</div>', unsafe_allow_html=True)

    if score is None:

        st.info("Dấu hiệu này chưa có điểm phân tích trong lần quét gần nhất. Vui lòng chọn một sự kiện hiện tại khác.")

        return

    c1, c2, c3, c4 = st.columns(4)

    with c1:

        ss_v8_card("Điểm tăng", f"{float(score['bull_score']):.1f}/100", "ss-v8-green", "Điều kiện hỗ trợ tăng")

    with c2:

        ss_v8_card("Điểm giảm", f"{float(score['bear_score']):.1f}/100", "ss-v8-pink", "Điều kiện hỗ trợ giảm")

    with c3:

        ss_v8_card("Chênh lệch", f"{float(score['score_margin']):.1f}", "ss-v8-purple", "Điểm tăng trừ điểm giảm")

    with c4:

        ss_v8_card("Đánh giá D6", DECISION_VN.get(score['decision'],score['decision']), "ss-v8-orange", "Không phải khuyến nghị")

    if show_watch:

        watch_label, watch_note = goc_nhin_d6(score)

        if str(score.get('decision')) == 'CHO':

            st.markdown(f'**Góc nhìn theo dõi: {watch_label}** · Quyết định D6 chính thức: **CHỜ**')

            st.caption(watch_note)

    st.caption(f"Mẫu hình: {ten_mau(score['pattern'])} · Dữ liệu chấm: {score['asof_date']} · Phiên giá: {score['bar_date']}")

    if show_confluence:

        hien_dong_thuan_d6(score)

    if score.get("warning"):

        warning_text = str(score["warning"])

        redundant = (

            "Điểm mang tính tham khảo" in warning_text

            or "mẫu hình và trọng số chưa được kiểm định"

               in warning_text

        )

        if not redundant:

            st.warning(warning_text)

    try:

        parts = json.loads(score.get('explanation_json') or '[]')

    except (ValueError, TypeError):

        parts = []

    if isinstance(parts, list) and parts:

        df = pd.DataFrame(parts)

        cols = [x for x in ['group','bullish','bearish','explanation'] if x in df]

        df = df[cols].rename(columns={

            'group':'Yếu tố', 'bullish':'Điểm tăng',

            'bearish':'Điểm giảm', 'explanation':'Giải thích'

        })

        st.markdown(ss_ca13_table(df), unsafe_allow_html=True)

    st.caption("Cách hiểu: hệ thống tổng hợp xu hướng, động lượng, khối lượng, phân kỳ và các mẫu hình có liên quan. Muốn được đánh giá MUA/BÁN theo mô hình, mẫu hình chính phải xác nhận và điểm cần vượt ngưỡng. Các điểm này chưa phải xác suất thắng.")



# =========================

# 2. DOC DU LIEU

# =========================



# Read-only, bounded caches; full per-symbol history preserves D3 anchor indices.

from contextlib import closing



def db_stamp():

    from pathlib import Path

    return tuple((p.stat().st_mtime_ns,p.stat().st_size) if p.exists() else (0,0)

                 for p in (DB,Path(str(DB)+'-wal')))



@st.cache_data(show_spinner=False, max_entries=24, ttl=120)

def sql_read(stamp, query, params=()):

    with closing(sqlite3.connect(DB.resolve().as_uri()+'?mode=ro',uri=True)) as con:

        return pd.read_sql_query(query,con,params=params)



def q(query, params=()):

    return sql_read(db_stamp(),query,tuple(params))



def scalar(query, params=()):

    return q(query,params).iat[0,0]



def tai_du_lieu(symbol, radar_only=False):

    where = ' WHERE symbol=?' if symbol else ''

    args = (symbol,) if symbol else ()

    bars = q('SELECT symbol,trading_date,open,high,low,close,volume FROM daily_bars'+where+' ORDER BY symbol,trading_date',args)

    ind = q('SELECT * FROM daily_indicators'+where+' ORDER BY symbol,trading_date',args) if not radar_only else pd.DataFrame()

    piv = q('SELECT * FROM pivot_events'+where+' ORDER BY symbol,confirmed_date',args)

    div = q('SELECT * FROM divergence_events'+where+' ORDER BY symbol,confirmed_date',args)

    events = q('SELECT * FROM pattern_events'+where,args)

    hist = q('SELECT h.* FROM pattern_status_history h JOIN pattern_events e ON e.event_id=h.event_id'+(' WHERE e.symbol=?' if symbol else '')+' ORDER BY h.status_date,h.sequence',args)

    ac = q('SELECT * FROM academy_evaluations'+where,args)

    return bars,ind,piv,div,events,hist,ac



class SymbolEvents:

    # Narrow adapter for learning_sim_pages: events[events.symbol == sym].

    empty=False

    columns=('symbol',)

    class Selector:

        def __eq__(self, symbol): return str(symbol)

    symbol=Selector()

    def __getitem__(self,symbol):

        return q('SELECT * FROM pattern_events WHERE symbol=?',(symbol,))



def radar_inputs(symbol, watch, confirm):

    selected = (symbol,) if symbol else tuple(symbols)

    if not selected:

        raise ValueError("Empty Stock Universe")



    marks = ",".join("?" for _ in selected)

    where = " WHERE symbol IN (" + marks + ")"



    dates = q(

        "SELECT DISTINCT trading_date FROM daily_bars "

        "ORDER BY trading_date DESC LIMIT ?",

        (max(watch, confirm),)

    )

    cut = str(dates.trading_date.iloc[-1])



    bars = q(

        "SELECT symbol,trading_date,open,high,low,close,volume "

        "FROM daily_bars" + where + " ORDER BY symbol,trading_date",

        selected

    )



    piv = q(

        "SELECT * FROM pivot_events" + where +

        " ORDER BY symbol,confirmed_date", selected

    )



    div = q(

        "SELECT * FROM divergence_events" + where +

        " AND confirmed_date>=?", selected + (cut,)

    )



    cond = (

        "e.available_date>=? AND e.available_date<=? "

        "AND e.symbol IN (" + marks + ")"

    )



    params = (cut, latest) + selected



    events = q(

        "SELECT e.* FROM pattern_events e WHERE " + cond,

        params

    )



    hist = q(

        "SELECT h.* FROM pattern_status_history h "

        "JOIN pattern_events e ON e.event_id=h.event_id "

        "WHERE " + cond + " ORDER BY h.status_date,h.sequence",

        params

    )



    ac = q(

        "SELECT a.event_id,a.duration_sessions,a.duration_group "

        "FROM academy_evaluations a JOIN pattern_events e "

        "ON e.event_id=a.event_id WHERE " + cond,

        params

    )



    return bars,piv,div,events,hist,ac



@st.cache_data(show_spinner='Đang đọc Radar...',max_entries=4,ttl=120)

def cached_radar(stamp,watch,confirm,show_invalid):

    bars,piv,div,events,hist,academy=radar_inputs(None,watch,confirm)

    return build_radar(bars,piv,div,events,hist,academy,latest,watch=watch,confirm=confirm,show_invalid=show_invalid)



# =========================

# DỮ LIỆU SSI - MANUAL + AUTO CHECK

# =========================

# Đồng bộ SSI thủ công: vẫn dùng logic cũ; lịch Windows phụ trách tự cập nhật D1-D8.

def run_sync(should_apply=False):

    st.warning("G2.5 preview: SSI sync disabled.")

    return

    try:

        with st.spinner("Đang kiểm tra dữ liệu SSI..."):

            info = synchronize(apply=should_apply, auto=False)

        if info['errors']:

            st.error(f"SSI lỗi ở {len(info['errors'])} mã. Chưa thêm nến.")

        elif info['inserted']:

            st.success(f"Đã thêm {info['inserted']} nến mới và sao lưu SQLite.")

            st.warning("Nến mới đã vào D1; cần chạy pipeline D2-D8 trước khi đọc tín hiệu mới. Dùng: python -m scripts.daily_pipeline --rebuild")

            sql_read.clear()

            tai_diem_d6.clear()

        elif info['status'] == 'READY':

            st.info(f"SSI phát hiện {info['fetched_new']} nến mới. Chưa ghi vào database.")

        else:

            st.info(f"SSI: {info['status']} · {info['fetched_new']} nến mới.")

        st.json(info, expanded=False)

    except Exception as exc:

        st.error(f"Không đồng bộ được SSI: {exc}")



with st.sidebar:

    st.markdown('<div class="ss-sidebar-logo">◈ SmartSignal</div><div class="ss-sidebar-sub">Công cụ quan sát và học phân tích cổ phiếu</div>', unsafe_allow_html=True)

    st.markdown('<div class="ss-nav-label">KHÁM PHÁ SMARTSIGNAL</div>', unsafe_allow_html=True)

    navs = [('⌂','Tổng quan'),('◎','Smart Radar'),('⌁','Chart Analyzer'),('◈','Kịch bản giá'),('▱','Pattern Academy'),('◈','Trade Lab'),('▣','Giao dịch ảo')]

    for glyph, pname in navs:

        st.button(f"{glyph}  {pname}", use_container_width=True, type='primary' if st.session_state.page_d5 == pname else 'secondary', key=f'nav_{pname}', on_click=chuyen_trang, args=(pname,))

    st.divider()

    st.button('▤  Thư viện 32 mẫu hình', use_container_width=True, type='primary' if st.session_state.page_d5 == 'Thư viện kiến thức' else 'secondary', key='nav_library', on_click=chuyen_trang, args=('Thư viện kiến thức',))

    st.button('◇  Khám phá 68 mẫu hình giá', use_container_width=True, type='primary' if st.session_state.page_d5 == 'Khám phá mẫu hình giá' else 'secondary', key='nav_s8_expand', on_click=chuyen_trang, args=('Khám phá mẫu hình giá',))

    st.button('▤  Bắt đầu & Hướng dẫn', use_container_width=True, type='primary' if st.session_state.page_d5 == 'Hướng dẫn' else 'secondary', key='nav_help', on_click=chuyen_trang, args=('Hướng dẫn',))

    st.caption('Mới sử dụng? Hãy mở **Bắt đầu & Hướng dẫn** trước. Các kết quả chỉ mang tính tham khảo.')



# Tất cả tác vụ kỹ thuật được ẩn khỏi màn hình chính để khách hàng tập trung vào cách dùng.

# Task Scheduler tiếp tục tự cập nhật D1-D8; Streamlit không chạy nền ghi SQLite.

pass  # Visual-only preview banner removed



if not DB.exists():

    st.error("Không tìm thấy data/smartsignal.db")

    st.stop()



try:

    latest = str(scalar('SELECT MAX(trading_date) FROM daily_bars'))

    from pipeline.daily_pipeline import ACTIVE_UNIVERSE

    universe_df = pd.DataFrame({'symbol': list(ACTIVE_UNIVERSE)})

    symbols = universe_df['symbol'].tolist()

    st.sidebar.caption(f"Stock Universe: {len(symbols)}/300")

    with st.sidebar.expander("Stock Universe - Danh sach"):

        st.write(", ".join(symbols))



    if not symbols: raise ValueError('daily_bars rỗng')

    indicator_latest = str(scalar('SELECT MAX(trading_date) FROM daily_indicators'))

    if indicator_latest != latest:

        st.warning('Nến và chỉ báo D2 chưa đồng bộ.')

    if scalar('SELECT EXISTS(SELECT 1 FROM pattern_events e WHERE NOT EXISTS(SELECT 1 FROM academy_evaluations a WHERE a.event_id=e.event_id))'):

        st.warning('D3/D4 chưa đồng bộ.')

except Exception as ex:

    st.error(f'Không đọc được dữ liệu: {type(ex).__name__}: {ex}')

    st.exception(ex)

    st.stop()



try:

    diem_d6 = tai_diem_d6(db_stamp())

except Exception as ex:

    diem_d6 = pd.DataFrame()

    st.warning(f"Không đọc được bảng điểm D6: {ex}")

score_lookup = (

    {str(x['event_id']): x for x in diem_d6.to_dict('records')}

    if not diem_d6.empty else {}

)

if diem_d6.empty:

    st.info("Chưa có bảng điểm D6. Chạy: python -m scripts.scores_day6")

elif 'asof_date' in diem_d6 and not diem_d6['asof_date'].eq(latest).all():

    st.warning("Bảng điểm D6 không khớp phiên dữ liệu cuối. Chạy lại scores_day6 để đồng bộ, không sử dụng điểm cũ làm tín hiệu hiện tại.")



today = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date()

age = (today - pd.to_datetime(latest).date()).days



page = st.session_state.page_d5



# Trạng thái dễ hiểu thay vì thuật ngữ nội bộ D1-D8.

indicators_current = indicator_latest == latest

scores_current = (not diem_d6.empty and 'asof_date' in diem_d6.columns

                  and diem_d6['asof_date'].eq(latest).all())

customer_status = 'Phân tích đã cập nhật' if indicators_current and scores_current else 'Cần đồng bộ kết quả phân tích'

from html import escape as html_escape

page_title = {

    'Tổng quan': 'Khám phá SmartSignal',

    'Smart Radar': 'Tìm tín hiệu cổ phiếu',

    'Chart Analyzer': 'Đọc biểu đồ & mẫu hình',

    'Pattern Academy': 'Học mẫu hình từ cơ bản',

    'Trade Lab': 'Thử nghiệm ý tưởng giao dịch',

    'Thư viện kiến thức': 'Thư viện kiến thức 32 mẫu hình',

    'Khám phá mẫu hình giá': 'Khám phá các mẫu hình giá mở rộng',

    'Hướng dẫn': 'Bắt đầu cùng SmartSignal',

    'Kịch bản giá': 'Khám phá các kịch bản giá',

    'Giao dịch ảo': 'Phòng thực hành chứng khoán',

    'Học từ đầu': 'Học chứng khoán từng bước',

    'Giải thích thị trường': 'Giải thích tín hiệu dễ hiểu',

}

page_subtitle = {

    'Tổng quan': 'Không cần biết phân tích kỹ thuật từ trước. Chọn điều bạn muốn làm, SmartSignal sẽ dẫn đường.',

    'Smart Radar': 'Xem thị trường đang xuất hiện dấu hiệu nào; mỗi dòng là một sự kiện, không phải lệnh mua bán.',

    'Chart Analyzer': 'Kiểm tra mẫu hình trên biểu đồ gần nhất hoặc xem lại những mẫu hình từng xuất hiện.',

    'Pattern Academy': 'Hiểu hình dạng, ý nghĩa và tình huống sử dụng các mẫu hình nến và giá.',

    'Trade Lab': 'Xem một quy tắc giao dịch từng hoạt động thế nào trong dữ liệu quá khứ.',

    'Thư viện kiến thức': 'Tra cứu và học đủ 13 mẫu hình nến Nhật cùng 19 mẫu hình giá, có ví dụ nhận diện và điều kiện xác nhận.',

    'Khám phá mẫu hình giá': 'Thư viện 68 nhóm mẫu hình, trong đó các thuật toán mới đang ở chế độ nghiên cứu.',

    'Hướng dẫn': 'SmartSignal là gì, bắt đầu từ đâu và đọc kết quả thế nào cho đúng.',

    'Kịch bản giá': 'Quan sát điều kiện vượt kháng cự hoặc thủng hỗ trợ trên nến SSI, không dự đoán chắc chắn.',

    'Giao dịch ảo': 'Dùng tiền giả lập để học đặt lệnh từng phiên mà không mua bán thật.',

    'Học từ đầu': 'Bài học ngắn, câu hỏi thực hành và thuật ngữ thông dụng dành cho người mới.',

    'Giải thích thị trường': 'Diễn giải giá, khối lượng và chỉ báo từ dữ liệu SSI; không đoán nguyên nhân hay phát lệnh.',

}

st.markdown(f'<div class="ss-customer-header"><div class="ss-eyebrow">SMARTSIGNAL · HỖ TRỢ PHÂN TÍCH CỔ PHIẾU</div><h2>{html_escape(page_title[page])}</h2><p>{html_escape(page_subtitle[page])}</p></div>', unsafe_allow_html=True)

st.markdown(f'<div class="ss-freshness">📅 Dữ liệu giá gần nhất: <b>{html_escape(latest)}</b> <span class="ss-freshness-dot">•</span> {html_escape(customer_status)} <span class="ss-freshness-note">(dữ liệu cuối phiên, không phải thời gian thực)</span></div>', unsafe_allow_html=True)

# SS_RADAR_SHARED_HEADER_FIX_V1
st.markdown('''<style>
body:has(#ss-radar-v8) .ss-v8-hero {
    display: none !important;
}
</style>''', unsafe_allow_html=True)



# =========================

# 3. HAM VE BIEU DO CHUNG

# =========================



def _nearby_comparison(primary, other, dates, limit=20):

    """Two events of SAME stock, within N trading sessions; no future information used."""

    if str(primary.get('symbol')) != str(other.get('symbol')):

        return False

    if str(primary.get('event_id')) == str(other.get('event_id')):

        return False

    pos = {str(day): i for i, day in enumerate(dates)}

    d1 = pos.get(str(primary.get('available_date')))

    d2 = pos.get(str(other.get('available_date')))

    return d1 is not None and d2 is not None and abs(d1 - d2) <= limit





def _select_comparison(primary, candidate_rows, symbol, namespace):

    """Explicit user choice: one auxiliary pattern, never a silent 'confluence' claim."""

    days = (bars[bars.symbol == symbol]

            .sort_values('trading_date').trading_date.astype(str).tolist())

    options = [r for r in candidate_rows if _nearby_comparison(primary, r, days)]

    by_id = {str(r['event_id']): r for r in options}

    st.caption('Có thể chồng tối đa **hai mẫu hình** cùng mã và cách nhau tối đa 20 phiên. Mỗi mẫu có màu riêng; không tự cộng thêm điểm D6.')

    selected = st.selectbox('Mẫu hình thứ hai (tùy chọn)',

        [''] + list(by_id), key=namespace,

        format_func=lambda eid: 'Không chồng mẫu hình khác' if not eid else

        f"{ten_mau(by_id[eid]['pattern'])} · {by_id[eid]['available_date']} · {ten_trang_thai(by_id[eid].get('latest_status'))}")

    return by_id.get(selected)





def _show_pattern_knowledge(event, historical=False, title=None):

    if event is None:

        return

    name = ten_mau(event.get('pattern'))

    with st.expander(title or f'📖 Kiến thức: {name}', expanded=True):

        st.caption(f"{nhom_mau_hinh(event.get('pattern'))} · {ten_trang_thai(event.get('latest_status'))} · {event.get('available_date', '')}")

        guide = PATTERN_GUIDES.get(str(event.get('pattern')))

        if guide:

            display_pattern_guide(st, event['pattern'], guide, historical=historical)

        else:

            st.info('Chưa có thuyết minh đã kiểm chứng cho mẫu hình này.')





# Chart Analyzer: geometry is sourced from D3 event metadata, never guessed from plotted price.

_SWING_SHAPES = {

    'DOUBLE_TOP', 'DOUBLE_BOTTOM', 'TRIPLE_TOP', 'TRIPLE_BOTTOM',

    'HEAD_SHOULDERS', 'INVERSE_HEAD_SHOULDERS'

}



def _d3_event_attrs(event):

    """Read original D3 geometry even if D5 Radar omitted attributes_json."""

    if not event:

        return {}

    raw = event.get('attributes_json')

    try:

        meta = json.loads(raw) if isinstance(raw, str) and raw.strip() else (raw if isinstance(raw, dict) else {})

        if isinstance(meta, dict) and (meta.get('anchors') or meta.get('upper_points') or meta.get('lower_points')):

            return meta

    except (ValueError, TypeError):

        pass

    event_id = str(event.get('event_id', '')).strip()

    if not event_id:

        return {}

    try:

        # Read only, never modify existing D1-D8 tables.

        from pathlib import Path as _Path

        uri = f"file:{_Path(DB).resolve().as_posix()}?mode=ro"

        con = sqlite3.connect(uri, uri=True)

        try:

            result = con.execute('SELECT attributes_json FROM pattern_events WHERE event_id=?', (event_id,)).fetchone()

        finally:

            con.close()

        meta = json.loads(result[0]) if result and result[0] else {}

        return meta if isinstance(meta, dict) else {}

    except (sqlite3.Error, ValueError, TypeError):

        return {}





def _d3_nodes(meta, full_bars, visible_dates=None):

    """Pivot D3 gốc, chỉ lấy giá/ngày có thật, sắp xếp theo phiên."""

    nodes = {}

    dates = full_bars['trading_date'].astype(str).tolist()

    for pt in meta.get('anchors', []):

        if not isinstance(pt, dict):

            continue

        try:

            i, y = int(pt['index']), float(pt['price'])

            if not (0 <= i < len(dates) and math.isfinite(y)):

                continue

            if visible_dates is not None and dates[i] not in visible_dates:

                continue

            nodes[i] = (i, dates[i], y, str(pt.get('label') or 'Điểm xoay'))

        except (ValueError, TypeError, KeyError):

            continue

    return [nodes[i] for i in sorted(nodes)]





def _extra_confirmed_pivots(major, pivots, full_bars, cutoff, density):

    """Đỉnh/đáy bổ trợ đã được xác nhận <= ngày nhận diện D3.



    Không thay thế anchors gốc và không suy đoán điểm neo mới của D3.

    Chỉ dùng pivot SSI/D2 trong từng khoảng giữa hai anchor đã có.

    """

    if density == 'Chỉ điểm chính' or pivots is None or pivots.empty or len(major) < 2:

        return []

    day_index = {str(d): i for i, d in enumerate(full_bars['trading_date'].astype(str))}

    try:

        eligible = pivots[pivots['confirmed_date'].astype(str) <= str(cutoff)]

    except (KeyError, TypeError):

        return []

    eligible = eligible[eligible['pivot_date'].astype(str).isin(day_index)]

    all_candidates = {}

    for _, q in eligible.iterrows():

        try:

            day = str(q['pivot_date']); i = day_index[day]

            price = float(q['price']); direction = str(q['direction']).upper()

            if math.isfinite(price) and direction in ('HIGH','LOW'):

                all_candidates[i] = (i, day, price, direction)

        except (KeyError, ValueError, TypeError):

            continue

    # Chọn các điểm phụ lệch rõ khỏi đoạn thẳng nối hai anchor,

    # giới hạn độ dày để nến và đường biên không bị che khuất.

    max_per_section = 2 if density == 'Rõ cấu trúc' else 4

    relative_min = .012 if density == 'Rõ cấu trúc' else .006

    chosen = []

    for m0, m1 in zip(major, major[1:]):

        i0, i1 = m0[0], m1[0]

        if i1-i0 < 5:

            continue

        candidates=[]

        for i in range(i0+2, i1-1):

            if i not in all_candidates:

                continue

            item=all_candidates[i]

            baseline=m0[2]+(m1[2]-m0[2])*(i-i0)/(i1-i0)

            deviation=abs(item[2]-baseline)

            if deviation >= relative_min*max(abs(baseline),1):

                candidates.append((deviation,item))

        candidates.sort(key=lambda x:x[0],reverse=True)

        section=[]

        for _,point in candidates:

            if all(abs(point[0]-prev[0]) >= 3 for prev in section):

                section.append(point)

                if len(section)>=max_per_section:

                    break

        chosen.extend(section)

    return sorted(chosen,key=lambda x:x[0])





def _draw_d3_path(fig, meta, kind, full_bars, visible_dates, color, label,

                  pivots=None, cutoff=None, density='Rõ cấu trúc'):

    """Nối các mốc D3 và nhịp bổ trợ đã xác nhận, không giới hạn 4 điểm.



    Mốc lớn A/B/C... là anchors nguyên bản; chấm nhỏ chỉ là pivot phụ.

    Không biến pivot bổ trợ thành bằng chứng thuật toán D3 đã nhận diện.

    """

    if kind in CANDLE_CODES:

        return 0

    major = _d3_nodes(meta, full_bars)

    if len(major) < 2:

        return 0

    cutoff = str(cutoff or full_bars['trading_date'].iloc[-1])

    extras = _extra_confirmed_pivots(major, pivots, full_bars, cutoff, density)

    # Giữ vị trí và giá mốc D3 bất biến, chỉ chèn pivot phụ ở giữa.

    primary_indices = {m[0] for m in major}

    nodes = sorted(major + [e for e in extras if e[0] not in primary_indices],key=lambda q:q[0])

    # Dòng đường có thể bị cắt khỏi khung xem; tránh nối qua khoảng không nhìn thấy.

    visible = [n for n in nodes if n[1] in visible_dates]

    if len(visible) >= 2:

        xs=[n[1] for n in visible]; ys=[n[2] for n in visible]

        fig.add_trace(go.Scatter(

            x=xs,y=ys,mode='lines',line=dict(color=color,width=3.7),

            hoverinfo='skip',showlegend=False,legendgroup=label

        ),row=1,col=1)

        fig.add_trace(go.Scatter(

            x=xs,y=ys,mode='lines',line=dict(color='white',width=1.6),

            name=f'{label} · Cấu trúc giá ({len(visible)} điểm)',legendgroup=label,

            hovertemplate='Ngày %{x}<br>Giá %{y:,.0f}<extra>'+label+'</extra>'

        ),row=1,col=1)

    extra_visible=[n for n in extras if n[1] in visible_dates and n[0] not in primary_indices]

    if extra_visible:

        fig.add_trace(go.Scatter(

            x=[n[1] for n in extra_visible],y=[n[2] for n in extra_visible],

            mode='markers',name=f'{label} · Pivot phụ (đã xác nhận)',

            marker=dict(color=color,size=3,opacity=.55),legendgroup=label,

            hovertemplate='Pivot phụ %{x}<br>Giá %{y:,.0f}<extra>Nhịp bổ trợ, không phải mốc D3</extra>'

        ),row=1,col=1)

    # A, B, C, D... của thuật toán luôn nổi bật hơn điểm bổ trợ.

    for j, (_idx, day, price, detail) in enumerate(major):

        if day not in visible_dates:

            continue

        letter=chr(65+j) if j<26 else str(j+1)

        fig.add_trace(go.Scatter(

            x=[day],y=[price],mode='markers',showlegend=False,

            marker=dict(color=color,size=5,line=dict(color='white',width=.8)),

            hovertemplate=f'Mốc D3 {letter} · {detail}<br>%{{x}}<br>%{{y:,.0f}}<extra>{label}</extra>',

            legendgroup=label

        ),row=1,col=1)

        fig.add_annotation(

            x=day,y=price,text=f'<b>{letter}</b>',showarrow=True,

            arrowhead=0,ax=(-12 if j%2==0 else 12),ay=(-17 if j%2==0 else 17),

            bgcolor='rgba(255,255,255,0.90)',bordercolor=color,borderwidth=.8,

            borderpad=1,font=dict(color='#17223d',size=9),arrowcolor=color,

            row=1,col=1

        )

    return len(major)





def _draw_d3_boundaries(fig, meta, kind, full_bars, visible_dates, color, label):

    """Nổi bật 2 cạnh thực tế của S8 (không ngoại suy đến phiên tương lai)."""

    if kind in CANDLE_CODES:

        return 0

    anchors = _d3_nodes(meta, full_bars)

    if not anchors:

        return 0

    first, last = anchors[0][0], anchors[-1][0]

    count = 0

    for key, title in [('upper_points', 'Kháng cự'), ('lower_points', 'Hỗ trợ')]:

        pts = meta.get(key)

        if not isinstance(pts, list) or len(pts) != 2:

            continue

        try:

            (i0, v0), (i1, v1) = pts

            i0, i1 = int(i0), int(i1)

            v0, v1 = float(v0), float(v1)

            if i0 == i1 or not (math.isfinite(v0) and math.isfinite(v1)):

                continue

            left = max(first, min(i0, i1))

            right = last

            candidates = [i for i in range(left, right + 1) if 0 <= i < len(full_bars)

                          and str(full_bars.at[i, 'trading_date']) in visible_dates]

            if len(candidates) < 2:

                continue

            a, b = candidates[0], candidates[-1]

            at = lambda i: v0 + (v1 - v0) * (i - i0) / (i1 - i0)

            fig.add_trace(go.Scatter(

                x=[full_bars.at[a, 'trading_date'], full_bars.at[b, 'trading_date']],

                y=[at(a), at(b)], mode='lines',

                line=dict(color=color, width=3.5, dash='dash' if key == 'lower_points' else 'solid'),

                name=f'{label} · {title} D3',

                hovertemplate=f'{title}: %{{y:,.0f}}<extra>{label}</extra>'

            ), row=1, col=1)

            count += 1

        except (ValueError, TypeError, IndexError, KeyError, OverflowError):

            continue

    return count





def _draw_neckline(fig, meta, kind, full_bars, visible_dates, color, label):

    """A short 1-bar segment from D3 is extended through the pattern's last anchor only."""

    if str(kind) not in _SWING_SHAPES:

        return False

    pts = meta.get('neck_points')

    anchors = meta.get('anchors') or []

    if not isinstance(pts, list) or len(pts) != 2:

        return False

    try:

        (i0, y0), (i1, y1) = pts

        i0,i1=int(i0),int(i1);y0,y1=float(y0),float(y1)

        if i0 == i1 or not all(math.isfinite(y) for y in (y0,y1)):

            return False

        ends=[int(pt['index']) for pt in anchors if isinstance(pt,dict) and 'index' in pt]

        # Extend a neckline only through already observed pattern geometry;

        # never assume future prices.

        end=max([i0,i1]+ends)

        start=min(i0,i1)

        viable=[i for i in range(start,end+1) if 0 <= i < len(full_bars) and str(full_bars.at[i,'trading_date']) in visible_dates]

        if len(viable)<2:

            return False

        a,b=viable[0],viable[-1]

        interp=lambda i:y0+(y1-y0)*(i-i0)/(i1-i0)

        fig.add_trace(go.Scatter(

            x=[full_bars.at[a,'trading_date'],full_bars.at[b,'trading_date']],

            y=[interp(a),interp(b)], mode='lines',

            line=dict(color=color, width=2.8, dash='dash'),

            name=f'{label} · neckline D3',

            hovertemplate='%{y:,.0f} · neckline<extra>'+label+'</extra>'

        ), row=1,col=1)

        return True

    except (IndexError, KeyError, TypeError, ValueError, OverflowError):

        return False





def ve_bieu_do(symbol, event=None, history_mode=False, n=110, show_scenarios=False, projection_direction=None, projection_conflict=False, history_wide=False, secondary_event=None, show_all_pivots=False, structure_density="Rõ cấu trúc"):

    bars, ind, piv, div, events, hist, academy = tai_du_lieu(symbol)

    g = bars.copy()



    if g.empty:

        st.warning("Không có dữ liệu giá.")

        return



    g = g.sort_values("trading_date").reset_index(drop=True)



    g = g.merge(

        ind[ind.symbol == symbol],

        on=["symbol", "trading_date"],

        how="left",

        suffixes=("", "_indicator")

    )



    dates = list(g.trading_date)

    positions = {d: i for i, d in enumerate(dates)}



    if history_mode and event is not None:

        event_date = str(event.get('available_date', latest))

        pos = positions.get(event_date, len(g) - 1)

        beginning = positions.get(str(event.get('start_date', '')), pos)

        if secondary_event is not None:

            alt_pos = positions.get(str(secondary_event.get('available_date')), pos)

            alt_begin = positions.get(str(secondary_event.get('start_date')), alt_pos)

            beginning = min(beginning, alt_begin)

            pos = max(pos, alt_pos)

        if history_wide:

            left = max(0, min(beginning, pos) - 32)

            right = min(len(g), pos + 26)

        else:

            # Phóng vào phần hình thành để khách hàng thấy được mẫu hình.

            # Chỉ lấy thông tin từ ngày bắt đầu/nhận diện đã lưu trong D3.

            left = max(0, min(beginning, pos) - 7)

            right = min(len(g), max(pos + 9, left + 20))

    else:

        left = max(0, len(g) - n)

        right = len(g)

        # Keep both selected formations visible when their D3 start dates

        # are within the latest 240 trading sessions. Never widen indefinitely.

        starts = [positions.get(str(e.get('start_date', '')))

                  for e in (event, secondary_event) if isinstance(e, dict)]

        starts = [i for i in starts if i is not None and len(g) - i <= 240]

        if starts:

            left = min(left, max(0, min(starts) - 5))



    sub = g.iloc[left:right].copy()



    if sub.empty:

        st.info("Không có nến trong khoảng thời gian được chọn.")

        return



    x = sub.trading_date.tolist()



    fig = make_subplots(

        rows=3,

        cols=1,

        shared_xaxes=True,

        vertical_spacing=0.045,

        row_heights=[0.60, 0.18, 0.22],

        subplot_titles=[

            "Giá cổ phiếu – EMA – Mẫu hình",

            "RSI (14)",

            "MACD (12,26,9)"

        ]

    )



    # Nen Nhat

    fig.add_trace(

        go.Candlestick(

            x=x,

            open=sub.open,

            high=sub.high,

            low=sub.low,

            close=sub.close,

            name="Giá cổ phiếu",

            increasing_line_color="#159b83",

            decreasing_line_color="#e34f50"

        ),

        row=1, col=1

    )



    # EMA

    for col, label, color in [

        ("ema20", "EMA20", "#d49a23"),

        ("ema50", "EMA50", "#8555ba")

    ]:

        if col in sub.columns:

            fig.add_trace(

                go.Scatter(

                    x=x,

                    y=sub[col],

                    name=label,

                    mode="lines",

                    line=dict(color=color, width=1.6)

                ),

                row=1, col=1

            )



    # Pivot - chi hien nhung pivot da xac nhan

    p = piv[

        (piv.symbol == symbol) &

        (piv.confirmed_date <= x[-1]) &

        (piv.pivot_date.isin(x))

    ]



    for direction, label, color, marker in ([

        ("HIGH", "Đỉnh Pivot", "#b63d77", "triangle-down"),

        ("LOW", "Đáy Pivot", "#188c68", "triangle-up")

    ] if show_all_pivots else []):

        t = p[p.direction == direction]



        if not t.empty:

            fig.add_trace(

                go.Scatter(

                    x=t.pivot_date,

                    y=t.price,

                    mode="markers",

                    name=label,

                    marker=dict(

                        color=color,

                        symbol=marker,

                        size=5, opacity=0.50

                    )

                ),

                row=1, col=1

            )



    # RSI

    if "rsi14" in sub.columns:

        fig.add_trace(

            go.Scatter(

                x=x,

                y=sub.rsi14,

                name="RSI14",

                line=dict(color="#7160ce")

            ),

            row=2, col=1

        )



        for level in [30, 70]:

            fig.add_hline(

                y=level,

                line_dash="dot",

                line_color="#999999",

                row=2, col=1

            )



    # MACD

    for col, color, label in [

        ("macd", "#1978b1", "MACD"),

        ("macd_signal", "#de8e1a", "Signal")

    ]:

        if col in sub.columns:

            fig.add_trace(

                go.Scatter(

                    x=x,

                    y=sub[col],

                    name=label,

                    line=dict(color=color)

                ),

                row=3, col=1

            )



    if "macd_hist" in sub.columns:

        fig.add_trace(

            go.Bar(

                x=x,

                y=sub.macd_hist,

                name="MACD Histogram",

                marker_color="#9eabc1"

            ),

            row=3, col=1

        )



    # Cac duong va moc cua mau hinh

    if event is not None:

        start_date = event.get("start_date")

        available_date = event.get("available_date")

        status_date = event.get("status_date")



        if available_date in x:

            signal_price = float(

                sub.loc[

                    sub.trading_date == available_date,

                    "close"

                ].iloc[0]

            )



            fig.add_trace(

                go.Scatter(

                    x=[available_date],

                    y=[signal_price],

                    name="Ngày nhận diện",

                    mode="markers",

                    marker=dict(

                        symbol="diamond",

                        color="#e78917",

                        size=8

                    )

                ),

                row=1, col=1

            )



        if (

            start_date in positions and

            available_date in positions and

            start_date <= available_date

        ):

            fig.add_vrect(

                x0=start_date,

                x1=available_date,

                fillcolor="#e7a94b",

                opacity=0.08,

                line_width=0,

                row=1, col=1

            )



        aux = _d3_event_attrs(event)

        # Display swing structure explicitly: dots alone do not show Double Top/Bottom.

        main_swing_nodes = _draw_d3_path(

            fig, aux, event.get('pattern'), g, set(x), '#2563eb',

            f'Mẫu 1 · {ten_mau(event.get("pattern"))}',

            pivots=piv[piv.symbol == symbol], cutoff=event.get("available_date"), density=structure_density

        )

        main_neckline = _draw_neckline(

            fig, aux, event.get('pattern'), g, set(x), '#2563eb',

            f'Mẫu 1 · {ten_mau(event.get("pattern"))}'

        )

        main_boundaries = _draw_d3_boundaries(

            fig, aux, event.get('pattern'), g, set(x), '#2563eb',

            f'Mẫu 1 · {ten_mau(event.get("pattern"))}'

        )

        if event.get('pattern') not in CANDLE_CODES and not main_swing_nodes:

            st.warning('D3 chưa có ít nhất 2 điểm neo của mẫu hình chính trong cửa sổ đang xem. Không tự dựng đường giả.')



        # Các điểm cấu thành được lưu trực tiếp bởi bộ nhận diện 32 mẫu hình.

        # Không suy luận lại đỉnh/đáy trong lớp giao diện.

        anchors = aux.get('anchors', [])

        markers = []

        for pt in anchors:

            try:

                ix = int(pt.get('index', -1))

                if 0 <= ix < len(g):

                    day = str(g.at[ix, 'trading_date'])

                    if day in x:

                        markers.append((day, float(pt['price']), str(pt.get('label',''))))

            except (ValueError, TypeError, KeyError):

                continue

        if markers and not main_swing_nodes:

            fig.add_trace(go.Scatter(

                x=[a[0] for a in markers], y=[a[1] for a in markers],

                mode='markers',

                text=[a[2] for a in markers], hovertemplate='%{text}<br>%{x}<br>%{y:,.0f}<extra></extra>',

                name='Mẫu 1 · Điểm cấu thành',line=dict(color='#2563eb',width=2.5),

                marker=dict(color='#2563eb',size=5)

            ), row=1, col=1)

        # Ve trendline tu cac diem neo cua D3

        drawn = set()



        for key, label, color in [

            ("upper_points", "Kháng cự", "#2563eb"),

            ("lower_points", "Hỗ trợ", "#2563eb"),

            ("neck_points", "Đường cổ (Neckline)", "#2563eb")

        ]:

            if (key == 'neck_points' and main_neckline) or (key in ('upper_points', 'lower_points') and main_boundaries):

                drawn.add(key)

                continue

            pts = aux.get(key)



            if not isinstance(pts, list) or len(pts) != 2:

                continue



            try:

                a, ya = pts[0]

                b, yb = pts[1]



                a, b = int(a), int(b)

                ya, yb = float(ya), float(yb)



                if a == b or not (

                    0 <= a < len(g) and 0 <= b < len(g)

                ):

                    continue



                # Đường LIỀN nối các mốc đã được thuật toán D3 ghi nhận.

                # Không kéo đường ngược về đầu biểu đồ nếu D3 chưa có dữ liệu.

                first, second = sorted((a, b))

                def line_at(i):

                    return ya + (yb - ya) * (i - a) / (b - a)

                if left <= second and first < right:

                    p0, p1 = max(first,left), min(second,right-1)

                    if p0 < p1:

                        fig.add_trace(go.Scatter(

                            x=[g.at[p0,'trading_date'],g.at[p1,'trading_date']],

                            y=[line_at(p0),line_at(p1)], name=label+' · đã có',

                            mode='lines+markers',

                            line=dict(color=color,width=2.6),

                            marker=dict(size=4,color=color)

                        ),row=1,col=1)

                # Phần kéo tiếp từ điểm neo cuối đến phiên hiện tại là

                # đường NÉT ĐỨT theo cấu trúc, không phải giá thực tế.

                if second < right-1 and not history_mode:

                    fig.add_trace(go.Scatter(

                        x=[g.at[second,'trading_date'],g.at[right-1,'trading_date']],

                        y=[line_at(second),line_at(right-1)],

                        name=label+' · kéo dài tham chiếu', mode='lines',

                        line=dict(color=color,width=1.8,dash='dash'),

                        opacity=.73

                    ),row=1,col=1)

                drawn.add(key)



            except (TypeError, ValueError, IndexError):

                continue



        # Ve nguong ngang neu khong co diem neo

        for key, label, color, skip in [

            ("upper_level", "Ngưỡng trên", "#d99a24",

             {"upper_points", "neck_points"}),

            ("lower_level", "Ngưỡng dưới", "#158863",

             {"lower_points", "neck_points"})

        ]:

            value = event.get(key)



            if skip & drawn:

                continue



            if value is None or pd.isna(value):

                continue



            fig.add_trace(

                go.Scatter(

                    x=[x[0], x[-1]],

                    y=[float(value), float(value)],

                    mode="lines",

                    name=label,

                    line=dict(color=color, dash="dot")

                ),

                row=1, col=1

            )



        # MOT kịch bản theo hướng MẪU HÌNH; không vẽ đồng thời hai hướng.

        # Chỉ sử dụng ngưỡng do D3 lưu, không gán giá mục tiêu dự báo.

        pending = str(event.get('latest_status', '')).upper() in ('FORMING', 'CANDIDATE', 'BREAKOUT_WEAK')

        if show_scenarios and not history_mode and pending:

            direction = str(projection_direction or '').upper()

            if not direction:

                direction = str(d6_pattern_direction(event) or '').upper()

            if projection_conflict:

                st.info('Các yếu tố kỹ thuật hoặc mẫu hình liên quan đang mâu thuẫn: chưa vẽ đường dự phóng ưu tiên.')

            elif direction not in ('UP', 'DOWN'):

                st.info('Mẫu hình trung lập/chưa rõ hướng (ví dụ Doji): không vẽ đường dự phóng một chiều.')

            else:

                # Ưu tiên ngưỡng phù hợp hướng: UP cần vượt ngưỡng trên,

                # DOWN cần thủng ngưỡng dưới. Không tự tạo neckline mới.

                level_key = 'upper_level' if direction == 'UP' else 'lower_level'

                raw_level = event.get(level_key)

                try:

                    threshold = float(raw_level)

                    if not math.isfinite(threshold) or threshold <= 0:

                        threshold = None

                except (ValueError, TypeError):

                    threshold = None

                if threshold is None:

                    st.caption('Chưa có ngưỡng xác nhận phù hợp được D3 lưu; không vẽ đường dự phóng để tránh gây hiểu nhầm.')

                else:

                    from datetime import date as _date, timedelta as _timedelta

                    last = str(x[-1]); future_day = _date.fromisoformat(last)

                    future = []

                    while len(future) < 3:

                        future_day += _timedelta(days=1)

                        if future_day.weekday() < 5:

                            future.append(future_day.isoformat())

                    close_now = float(sub.close.iloc[-1])

                    # Kịch bản MINH HỌA: đi tới ngưỡng, rồi đi tiếp cùng hướng.

                    # Biên độ chỉ giúp nhìn thấy đường; không phải target/forecast.

                    price_range = float(sub.high.tail(35).max() - sub.low.tail(35).min())

                    illustrative_step = max(price_range * .12, close_now * .005)

                    final_level = threshold + illustrative_step * (1 if direction == 'UP' else -1)

                    # Không vẽ đường ngược hướng giá hiện tại để gọi là breakout.

                    correct_side = (direction == 'UP' and threshold >= close_now) or (direction == 'DOWN' and threshold <= close_now)

                    if not correct_side:

                        st.caption('Giá đã nằm phía bên kia ngưỡng ghi nhận. Cần kiểm tra trạng thái/breakout trước; không vẽ đường tương lai ngược chiều để áp đặt kịch bản.')

                    else:

                        projection_color = '#087c67' if direction == 'UP' else '#cd525c'

                        projection_label = 'Kịch bản mẫu hình · hướng tăng' if direction == 'UP' else 'Kịch bản mẫu hình · hướng giảm'

                        fig.add_trace(go.Scatter(

                            x=[last, future[0], future[2]],

                            y=[close_now, threshold, final_level],

                            mode='lines+markers',

                            name=projection_label + ' (minh họa)',

                            line=dict(color=projection_color, width=2.8, dash='dash'),

                            marker=dict(size=[4, 6, 7], symbol=['circle', 'diamond', 'triangle-up' if direction == 'UP' else 'triangle-down']),

                            hovertemplate='Kịch bản theo hướng mẫu hình, KHÔNG phải giá dự báo<extra></extra>'

                        ), row=1, col=1)

                        st.caption(('**Dự phóng tăng:** chỉ có ý nghĩa nếu giá vượt ngưỡng xác nhận.' if direction == 'UP' else '**Dự phóng giảm:** chỉ có ý nghĩa nếu giá thủng ngưỡng xác nhận.') + ' Nét đứt là hướng đi giả định, không phải dự báo giá hoặc lệnh giao dịch.')



        st.caption(

            f"Mẫu hình: {ten_mau(event.get('pattern'))} · "

            f"Ngày nhận diện: {available_date} · "

            f"Ngày trạng thái: {status_date}"

        )



    # Overlay explicitly selected 2nd event. Use ONLY anchors and levels stored by D3.

    # Never infer the pattern from the already plotted future OHLCV data.

    if secondary_event is not None:

        secondary_attrs = _d3_event_attrs(secondary_event)

        palette = '#f97316'  # Orange, distinct from main blue

        second_name = ten_mau(secondary_event.get('pattern'))

        anchor_list = []

        for pt in secondary_attrs.get('anchors', []):

            if not isinstance(pt, dict):

                continue

            try:

                index = int(pt.get('index', -1))

                price = float(pt['price'])

                if 0 <= index < len(g) and math.isfinite(price):

                    day = str(g.at[index, 'trading_date'])

                    if day in x:

                        anchor_list.append((index, day, price, str(pt.get('label',''))))

            except (ValueError, TypeError, KeyError):

                continue

        anchor_list.sort(key=lambda z: z[0])

        overlay_swing_nodes = _draw_d3_path(

            fig, secondary_attrs, secondary_event.get('pattern'), g, set(x),

            palette, f'Mẫu 2 · {second_name}',

            pivots=piv[piv.symbol == symbol], cutoff=secondary_event.get("available_date"), density=structure_density

        )

        overlay_neckline = _draw_neckline(

            fig, secondary_attrs, secondary_event.get('pattern'), g, set(x),

            palette, f'Mẫu 2 · {second_name}'

        )

        overlay_boundaries = _draw_d3_boundaries(

            fig, secondary_attrs, secondary_event.get('pattern'), g, set(x),

            palette, f'Mẫu 2 · {second_name}'

        )

        if anchor_list and not overlay_swing_nodes:

            # Plot anchors as markers only: D3 anchor order may not be a connected path.

            fig.add_trace(go.Scatter(

                x=[a[1] for a in anchor_list], y=[a[2] for a in anchor_list],

                text=[a[3] for a in anchor_list], textposition='bottom center',

                mode='markers', name=f'Mẫu 2 · {second_name} · mốc cấu trúc',

                marker=dict(color=palette, size=5, symbol='circle-open', line=dict(width=1))

            ), row=1, col=1)

        secondary_lines = 0

        for key, label in [('upper_points','Kháng cự'), ('lower_points','Hỗ trợ'),

                           ('neck_points','Neckline')]:

            if (key == 'neck_points' and overlay_neckline) or (key in ('upper_points','lower_points') and overlay_boundaries):

                secondary_lines += 1

                continue

            pts = secondary_attrs.get(key)

            if not isinstance(pts, list) or len(pts) != 2:

                continue

            try:

                (i0, y0), (i1, y1) = pts

                i0, i1 = int(i0), int(i1)

                y0, y1 = float(y0), float(y1)

                if i0 == i1 or not (0 <= i0 < len(g) and 0 <= i1 < len(g)):

                    continue

                lo, hi = sorted((i0,i1))

                left_index, right_index = max(left,lo), min(right-1,hi)

                if left_index >= right_index:

                    continue

                def interpolated(index):

                    return y0+(y1-y0)*(index-i0)/(i1-i0)

                fig.add_trace(go.Scatter(

                    x=[g.at[left_index,'trading_date'],g.at[right_index,'trading_date']],

                    y=[interpolated(left_index),interpolated(right_index)],

                    mode='lines', name=f'Mẫu 2 · {second_name} · {label}',

                    line=dict(color=palette, width=3),

                ), row=1, col=1)

                secondary_lines += 1

            except (ValueError, TypeError, KeyError, IndexError):

                continue

        second_day = str(secondary_event.get('available_date', ''))

        if second_day in x:

            fig.add_trace(go.Scatter(

                x=[second_day], y=[float(sub.loc[sub.trading_date == second_day, 'close'].iloc[0])],

                mode='markers', name=f'Mẫu 2 · {second_name} · ngày nhận diện',

                marker=dict(color=palette, symbol='diamond-open', size=8, line=dict(width=1.5))

            ), row=1, col=1)

        st.caption(f'🔵 Mẫu 1: {ten_mau(event.get("pattern")) if event else "—"} · '

                   f'🟠 Mẫu 2: {second_name}. Chỉ vẽ mốc/đường đã lưu trong D3; '

                   'cùng xuất hiện không chứng minh hai mẫu hình độc lập hoặc chính xác.')

        if not anchor_list and not secondary_lines and not overlay_swing_nodes:

            st.warning('D3 chưa lưu đủ điểm neo/đường cấu trúc cho mẫu thứ hai, hoặc các điểm nằm ngoài vùng biểu đồ. '

                       'Chỉ đánh dấu ngày nhận diện; không dựng đường giá giả.')



    fig.update_layout(

        height=800,

        hovermode="x unified",

        xaxis_rangeslider_visible=False,

        margin=dict(l=20, r=20, t=55, b=20),

        legend=dict(orientation="h", y=-0.10)

    )



    # Font biểu đồ đủ lớn để đọc trên desktop (không sửa dữ liệu giá).

    fig.update_layout(font=dict(size=14), title_font=dict(size=17),

                      legend=dict(orientation="h", y=-0.10, font=dict(size=13)))

    fig.update_xaxes(tickfont=dict(size=12), title_font=dict(size=14))

    fig.update_yaxes(tickfont=dict(size=12), title_font=dict(size=14))



    # Truc X theo phien, khong de khoang trong cuoi tuan

    fig.update_xaxes(type="category", tickangle=-25, nticks=13)

    if history_mode and event is not None and not history_wide:

        # Co giãn mức giá theo đoạn mẫu hình được chọn thay vì nhiều tháng giá.

        lo = float(sub.low.min())

        hi = float(sub.high.max())

        if math.isfinite(lo) and math.isfinite(hi) and hi > lo:

            pad = (hi-lo)*.12

            fig.update_yaxes(range=[lo-pad, hi+pad], row=1, col=1)



    st.plotly_chart(fig, width="stretch")





# =========================

# 4. SMART RADAR

# =========================



if page == "Tổng quan":

    # SS_HOME_FINTECH_V4

    st.markdown('\n<style>\n/* SS_HOME_FINTECH_V4 */\n\n.ss-home-about {\n    background:linear-gradient(\n        115deg,#ffffff,#f0f4ff 60%,#eaf6f8\n    );\n    border:1px solid #d8e2f2;\n    border-left:4px solid #6668bf;\n    border-radius:18px;\n    padding:22px 26px;\n    margin:8px 0 24px;\n    box-shadow:0 7px 21px rgba(42,57,99,.05);\n}\n.ss-home-about .eyebrow {\n    color:#6559a7;\n    font-size:.75rem;\n    letter-spacing:.12em;\n    font-weight:800;\n}\n.ss-home-about .heading {\n    font-size:1.35rem;\n    color:#223154;\n    font-weight:850;\n    margin:8px 0;\n}\n.ss-home-about .body {\n    color:#465672;\n    font-size:.96rem;\n    line-height:1.75;\n}\n.ss-home-feature {\n    min-height:145px;\n    padding:5px 2px 1px;\n}\n.ss-home-feature .top {\n    display:flex;\n    justify-content:space-between;\n    align-items:center;\n    margin-bottom:13px;\n}\n.ss-home-feature .icon {\n    width:43px;\n    height:43px;\n    display:flex;\n    align-items:center;\n    justify-content:center;\n    border-radius:12px;\n    background:var(--tint);\n    color:var(--accent);\n    border:1px solid var(--outline);\n}\n.ss-home-feature svg {\n    width:22px;\n    height:22px;\n    fill:none;\n    stroke:currentColor;\n    stroke-width:1.8;\n    stroke-linecap:round;\n    stroke-linejoin:round;\n}\n.ss-home-feature .number {\n    font-size:.77rem;\n    font-weight:850;\n    color:var(--accent);\n    letter-spacing:.10em;\n}\n.ss-home-feature .title {\n    color:#223154;\n    font-size:1.13rem;\n    font-weight:850;\n    line-height:1.45;\n    margin-bottom:8px;\n}\n.ss-home-feature .description {\n    color:#53627a;\n    line-height:1.7;\n    font-size:.94rem;\n}\n.ss-tone-0 {\n    --accent:#684cba;\n    --tint:#ede9fa;\n    --outline:#dcd3f3;\n}\n.ss-tone-1 {\n    --accent:#277fba;\n    --tint:#e4f1fb;\n    --outline:#d1e5f5;\n}\n.ss-tone-2 {\n    --accent:#168c82;\n    --tint:#e1f3ee;\n    --outline:#cdeae2;\n}\n.ss-tone-3 {\n    --accent:#bb8348;\n    --tint:#fbf0df;\n    --outline:#efdfc7;\n}\n.ss-tone-4 {\n    --accent:#3277a4;\n    --tint:#e5f0fa;\n    --outline:#cfe2f1;\n}\n.ss-tone-5 {\n    --accent:#5573b4;\n    --tint:#e7edfa;\n    --outline:#d6e0f5;\n}\n.ss-tone-6 {\n    --accent:#a75b8b;\n    --tint:#f8eaf3;\n    --outline:#efd8e8;\n}\n.ss-tone-7 {\n    --accent:#288b98;\n    --tint:#e3f3f4;\n    --outline:#cce8eb;\n}\n\n/* Homepage feature cards only */\nbody:has(.ss-home-about)\n[data-testid="stVerticalBlockBorderWrapper"]:has(.ss-home-feature) {\n    border-radius:17px!important;\n    border:1px solid #dce3f0!important;\n    background:linear-gradient(\n        125deg,#ffffff,#f7faff\n    )!important;\n    box-shadow:0 7px 20px rgba(42,56,99,.06)!important;\n}\n\n/* Individual accent at the card edge */\nbody:has(.ss-home-about)\n[data-testid="stVerticalBlockBorderWrapper"]:has(.ss-tone-0) {\n    border-top:3px solid #684cba!important;\n}\nbody:has(.ss-home-about)\n[data-testid="stVerticalBlockBorderWrapper"]:has(.ss-tone-1) {\n    border-top:3px solid #277fba!important;\n}\nbody:has(.ss-home-about)\n[data-testid="stVerticalBlockBorderWrapper"]:has(.ss-tone-2) {\n    border-top:3px solid #168c82!important;\n}\nbody:has(.ss-home-about)\n[data-testid="stVerticalBlockBorderWrapper"]:has(.ss-tone-3) {\n    border-top:3px solid #bb8348!important;\n}\nbody:has(.ss-home-about)\n[data-testid="stVerticalBlockBorderWrapper"]:has(.ss-tone-4) {\n    border-top:3px solid #3277a4!important;\n}\nbody:has(.ss-home-about)\n[data-testid="stVerticalBlockBorderWrapper"]:has(.ss-tone-5) {\n    border-top:3px solid #5573b4!important;\n}\nbody:has(.ss-home-about)\n[data-testid="stVerticalBlockBorderWrapper"]:has(.ss-tone-6) {\n    border-top:3px solid #a75b8b!important;\n}\nbody:has(.ss-home-about)\n[data-testid="stVerticalBlockBorderWrapper"]:has(.ss-tone-7) {\n    border-top:3px solid #288b98!important;\n}\n\nbody:has(.ss-home-about) .ss-customer-header {\n    background:linear-gradient(\n        115deg,#292158,#4d3d96 54%,#255c90\n    )!important;\n    box-shadow:0 12px 27px rgba(41,49,102,.15);\n}\n\nbody:has(.ss-home-about)\n[data-testid="stVerticalBlockBorderWrapper"]:has(.ss-home-feature)\n.stButton button {\n    background:#ffffff!important;\n    color:#50438d!important;\n    border:1px solid #d6daed!important;\n    border-radius:10px!important;\n    box-shadow:none!important;\n}\nbody:has(.ss-home-about)\n[data-testid="stVerticalBlockBorderWrapper"]:has(.ss-home-feature)\n.stButton button:hover {\n    background:#f0f3ff!important;\n}\n\n@media(max-width:800px) {\n    .ss-home-about {padding:16px}\n    .ss-home-feature {min-height:0}\n}\n</style>\n', unsafe_allow_html=True)

    st.markdown('\n<div class="ss-home-about">\n  <div class="eyebrow">SMARTSIGNAL / FINTECH ANALYTICS</div>\n  <div class="heading">SmartSignal là gì?</div>\n  <div class="body">\n    SmartSignal là nền tảng hỗ trợ\n    phân tích kỹ thuật cổ phiếu,\n    giúp nhà đầu tư\n    nhận diện mẫu hình giá,\n    theo dõi tín hiệu đang hình\n    thành và đánh giá\n    các điều kiện xác nhận\n    trên biểu đồ.\n    Nền tảng cung cấp bộ quét,\n    biểu đồ, thư viện mẫu\n    hình và công cụ mô phỏng.\n  </div>\n</div>\n', unsafe_allow_html=True)

    st.markdown('<div class="ss-section">Bạn muốn làm gì hôm nay?</div>', unsafe_allow_html=True)

    # SS_HOME_GRID_V42

    st.markdown('\n<style>\n/* SS_HOME_GRID_V42 */\n\n/* Consistent typography */\n.ss-home-feature {\n    box-sizing:border-box!important;\n    width:100%!important;\n    min-height:166px!important;\n    padding:13px 12px 10px!important;\n    border-radius:13px!important;\n    background:linear-gradient(\n        145deg,\n        var(--home-card-bg,#f2effc) 0%,\n        #ffffff 100%\n    )!important;\n    border:1px solid var(--home-card-border,#ddd6f5)!important;\n}\n\n/* Eight restrained technology color schemes */\n.ss-home-feature.ss-tone-0 {\n    --home-card-bg:#eee7fc;\n    --home-card-border:#d9cdf6;\n    --accent:#6847b9;\n    --tint:#e8dff9;\n    --outline:#d8cbf3;\n}\n.ss-home-feature.ss-tone-1 {\n    --home-card-bg:#e6f2ff;\n    --home-card-border:#cce3fa;\n    --accent:#217bbd;\n    --tint:#dbeeff;\n    --outline:#c3def7;\n}\n.ss-home-feature.ss-tone-2 {\n    --home-card-bg:#e4f6ef;\n    --home-card-border:#c9eadd;\n    --accent:#128a7b;\n    --tint:#d7f0e7;\n    --outline:#bce5d6;\n}\n.ss-home-feature.ss-tone-3 {\n    --home-card-bg:#fff1df;\n    --home-card-border:#f3dfc1;\n    --accent:#b67a36;\n    --tint:#fcedd6;\n    --outline:#edd7b3;\n}\n.ss-home-feature.ss-tone-4 {\n    --home-card-bg:#e4f4fa;\n    --home-card-border:#cce6ee;\n    --accent:#247f9b;\n    --tint:#d9eef7;\n    --outline:#c1e0ed;\n}\n.ss-home-feature.ss-tone-5 {\n    --home-card-bg:#ebedff;\n    --home-card-border:#d9dff8;\n    --accent:#566db4;\n    --tint:#e2e8fc;\n    --outline:#cdd7f5;\n}\n.ss-home-feature.ss-tone-6 {\n    --home-card-bg:#fcebf4;\n    --home-card-border:#f1d8e7;\n    --accent:#aa5c8b;\n    --tint:#f8dfee;\n    --outline:#edcde0;\n}\n.ss-home-feature.ss-tone-7 {\n    --home-card-bg:#e5f7f5;\n    --home-card-border:#cae9e5;\n    --accent:#238b8d;\n    --tint:#d8f0ed;\n    --outline:#bee3df;\n}\n\n/* Smaller professional SVG icons */\n.ss-home-feature .top {\n    margin-bottom:10px!important;\n}\n.ss-home-feature .icon {\n    width:37px!important;\n    height:37px!important;\n    border-radius:10px!important;\n}\n.ss-home-feature svg {\n    width:20px!important;\n    height:20px!important;\n    stroke-width:1.75!important;\n}\n.ss-home-feature .number {\n    font-size:.69rem!important;\n}\n.ss-home-feature .title {\n    font-size:.94rem!important;\n    line-height:1.4!important;\n    font-weight:800!important;\n    margin-bottom:7px!important;\n    min-height:2.7em;\n}\n.ss-home-feature .description {\n    font-size:.79rem!important;\n    line-height:1.5!important;\n    color:#52627b!important;\n    min-height:3.4em;\n}\n\n/* Compact Streamlit card container */\n[data-testid="stVerticalBlockBorderWrapper"]:\nhas(.ss-home-feature) {\n    border-radius:15px!important;\n    border:1px solid #dce3f0!important;\n    background:#ffffff!important;\n    box-shadow:\n        0 5px 16px rgba(39,56,105,.065)!important;\n}\n\n/* Real navigation buttons: smaller and consistent */\n[data-testid="stVerticalBlockBorderWrapper"]:\nhas(.ss-home-feature) .stButton button {\n    min-height:36px!important;\n    border-radius:9px!important;\n    padding:.32rem .45rem!important;\n    background:#fff!important;\n    border:1px solid #d6dceb!important;\n    box-shadow:none!important;\n}\n\n[data-testid="stVerticalBlockBorderWrapper"]:\nhas(.ss-home-feature) .stButton button p {\n    font-size:.78rem!important;\n    font-weight:700!important;\n    line-height:1.25!important;\n    color:#2c3b65!important;\n}\n\n/* Preserve the primary purple Smart Radar button */\n[data-testid="stVerticalBlockBorderWrapper"]:\nhas(.ss-tone-0) .stButton button {\n    background:linear-gradient(\n        110deg,#7546d0,#512eb6\n    )!important;\n    border-color:#6740c0!important;\n}\n[data-testid="stVerticalBlockBorderWrapper"]:\nhas(.ss-tone-0) .stButton button p {\n    color:#ffffff!important;\n}\n\n/* Headings and metrics: restrained sizing */\n.ss-section {\n    font-size:1.27rem!important;\n}\nbody:has(.ss-home-feature)\n[data-testid="stMetricValue"] {\n    font-size:1.55rem!important;\n}\n\n/* Hero text contrast */\n.ss-customer-header p {\n    color:#f3f2ff!important;\n}\n.ss-customer-header h2 {\n    color:#ffffff!important;\n}\n\n/* Responsive adjustments */\n@media(max-width:1100px) {\n    .ss-home-feature .title {\n        font-size:.88rem!important;\n    }\n    .ss-home-feature .description {\n        font-size:.76rem!important;\n    }\n}\n</style>\n', unsafe_allow_html=True)

    feature_cards = [

        ('01', '◎', 'Smart Radar', 'Tìm cơ hội đang được theo dõi', 'Xem cổ phiếu có mẫu hình mới xuất hiện, đang hình thành hay chờ xác nhận.'),

        ('02', '⌁', 'Chart Analyzer', 'Kiểm tra biểu đồ trước khi đánh giá', 'Chọn chế độ tín hiệu hiện tại hoặc xem mẫu hình từng xảy ra trong lịch sử.'),

        ('03', '▱', 'Pattern Academy', 'Học mẫu hình và cách hiểu', 'Học Doji, Hai đáy, Sao Mai… và biết khi nào dấu hiệu có ý nghĩa.'),

        ('04', '◈', 'Trade Lab', 'Xem kết quả mô phỏng quá khứ', 'Thử cách đặt điểm vào, cắt lỗ và chốt lời bằng dữ liệu lịch sử.'),

        ('05', '⌁', 'Kịch bản giá', 'Hiểu các điều kiện giá', 'Theo dõi vùng hỗ trợ/kháng cự, điều kiện xác nhận và vô hiệu.'),

        ('06', '▣', 'Giao dịch ảo', 'Luyện tập với 100 triệu tiền ảo', 'Đặt lệnh cho phiên sau, kiểm tra phí, rủi ro và kết quả thực hành.'),

        ('07', '✎', 'Học từ đầu', 'Học từng bước', '7 bài ngắn và câu hỏi kiểm tra cho người mới.'),

        ('08', '♧', 'Giải thích thị trường', 'Hiểu điều biểu đồ đang cho thấy', 'Giải thích dữ liệu và giới hạn của các tín hiệu.'),

    ]

    cols = st.columns(4, gap='small')

    ss_home_icons = ('<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3"/>', '<path d="M3 3v18h18"/><path d="m6 16 4-5 4 3 5-8"/>', '<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M8 7h8M8 11h8M8 15h5"/>', '<path d="M3 17 9 11 13 14 21 5"/><path d="M16 5h5v5"/>', '<path d="M3 7h18M3 17h18"/><path d="m7 12 3-3 3 3 4-4"/>', '<rect x="3" y="5" width="18" height="15" rx="2"/><path d="M3 10h18"/><circle cx="16" cy="15" r="2"/>', '<path d="M4 5c3-2 5-2 8 0v16c-3-2-5-2-8 0z"/><path d="M20 5c-3-2-5-2-8 0v16c3-2 5-2 8 0z"/>', '<path d="M4 18V9M10 18V5M16 18v-7M22 18V7"/><path d="M2 21h20"/>')

    for index, (n, ico, name, title, desc) in enumerate(feature_cards):

        with cols[index % 4]:

            with st.container(border=True):



                svg = (

                    '<svg viewBox="0 0 24 24" aria-hidden="true">'

                    + ss_home_icons[index]

                    + '</svg>'

                )

                st.markdown(

                    f'<div class="ss-home-feature ss-tone-{index}">'

                    f'<div class="top">'

                    f'<span class="icon">{svg}</span>'

                    f'<span class="number">{n}</span>'

                    f'</div>'

                    f'<div class="title">{title}</div>'

                    f'<div class="description">{desc}</div>'

                    f'</div>',

                    unsafe_allow_html=True

                )

                st.button(f'Mở {name}  →', key=f'home_open_{index}', on_click=chuyen_trang, args=(name,), type='primary' if index == 0 else 'secondary', use_container_width=True)

    st.markdown('<div class="ss-section">Nếu bạn lần đầu biết đến SmartSignal</div>', unsafe_allow_html=True)

    with st.container(border=True):

        x, y = st.columns([3, 1])

        with x:

            st.markdown('**Bắt đầu:** Học từ đầu → Thư viện 32 mẫu hình → Smart Radar → Chart Analyzer → Kịch bản giá → Giao dịch ảo. **Trade Lab** dành cho việc kiểm tra thống kê chiến lược, không phải sổ lệnh tiền ảo.')

            st.caption('Ví dụ: Sao Mai và Hai đáy cùng xuất hiện có thể hỗ trợ cùng kịch bản, nhưng Hai đáy đang chờ xác nhận thì chưa thể coi là đã phá neckline.')

        with y:

            st.button('Xem hướng dẫn cho người mới →', key='home_guide', on_click=chuyen_trang, args=('Hướng dẫn',), use_container_width=True)

    st.markdown('<div class="ss-section">Thông tin thị trường đang theo dõi</div>', unsafe_allow_html=True)

    c1, c2, c3 = st.columns(3)

    c1.metric('Cổ phiếu đang theo dõi', f'{len(symbols)} mã')

    c2.metric('Dấu hiệu mẫu hình đã lưu', f"{scalar('SELECT COUNT(*) FROM pattern_events'):,}")

    c3.metric('Dấu hiệu trong lần quét gần nhất', f'{len(diem_d6):,}' if not diem_d6.empty else 'Chưa có')

    st.caption('Số mẫu hình lịch sử là tổng số lần xuất hiện, không phải số lượng khuyến nghị giao dịch. Từng mã có thể có nhiều dấu hiệu khác nhau.')

    st.info('SmartSignal là công cụ nghiên cứu và học phân tích kỹ thuật, không kết nối đặt lệnh mua bán và không đảm bảo dự báo đúng hướng giá.')



elif page == "Smart Radar":



    st.markdown('\n<style>\n/* SS_RADAR_ICON_COLOR_V121 */\n\n.ss-v121-pattern {\n    display:flex;\n    align-items:center;\n    gap:10px;\n}\n\n.ss-v121-icon {\n    width:33px;\n    height:33px;\n    display:inline-flex;\n    align-items:center;\n    justify-content:center;\n    flex-shrink:0;\n    border-radius:10px;\n    color:#7645d7;\n    background:linear-gradient(135deg,#e9e0ff,#f7f3ff);\n    border:1px solid #e2d6ff;\n}\n\n.ss-v121-icon svg {\n    width:19px;\n    height:19px;\n}\n\n.ss-v11-table thead th {\n    color:white!important;\n    background:linear-gradient(\n        110deg,#48359b,#8050df\n    )!important;\n}\n\n.ss-v11-table tbody tr:nth-child(odd) {\n    background:#ffffff!important;\n}\n\n.ss-v11-table tbody tr:nth-child(even) {\n    background:#f0edff!important;\n}\n\n.ss-v11-table tbody tr:hover {\n    background:#e5f1ff!important;\n}\n\nbody:has(#ss-radar-v8) .ss-conf-card {\n    background:linear-gradient(\n        110deg,#f5edff,#eef7ff\n    )!important;\n    border:1px solid #d7cbfa!important;\n    border-left:4px solid #8050da!important;\n    border-radius:15px!important;\n    padding:18px 20px!important;\n    box-shadow:0 6px 20px #3a32850b!important;\n}\n\nbody:has(#ss-radar-v8) .ss-conf-heading {\n    color:#482b99!important;\n    font-size:1.02rem!important;\n    font-weight:850!important;\n}\n\nbody:has(#ss-radar-v8) .ss-conf-meta {\n    color:#344a71!important;\n    font-size:.86rem!important;\n    line-height:1.65!important;\n}\n\n.ss-v121-table-wrap {\n    max-height:520px;\n    overflow:auto;\n    border:1px solid #dcd8f0;\n    border-radius:15px;\n    background:white;\n    box-shadow:0 8px 22px #302d7710;\n    margin:14px 0 18px;\n}\n\n.ss-v121-table {\n    width:100%;\n    min-width:750px;\n    border-collapse:separate;\n    border-spacing:0;\n    font-size:.84rem;\n    color:#263657;\n}\n\n.ss-v121-table thead th {\n    position:sticky;\n    top:0;\n    z-index:2;\n    padding:13px 14px;\n    text-align:left;\n    color:#fff;\n    font-weight:850;\n    background:linear-gradient(\n        110deg,#483597,#8050e0\n    );\n}\n\n.ss-v121-table tbody tr:nth-child(odd) {\n    background:#fff;\n}\n\n.ss-v121-table tbody tr:nth-child(even) {\n    background:#f3efff;\n}\n\n.ss-v121-table tbody tr:hover {\n    background:#eaf3ff;\n}\n\n.ss-v121-table td {\n    padding:9px 13px;\n    border-bottom:1px solid #e8e5f5;\n    vertical-align:middle;\n}\n\n.ss-v121-factor {\n    color:#3d3777;\n    font-weight:800;\n    white-space:nowrap;\n}\n\n.ss-v121-factor .ss-v121-icon {\n    width:28px;\n    height:28px;\n    margin-right:9px;\n    vertical-align:middle;\n}\n\n.ss-v121-factor .ss-v121-icon svg {\n    width:17px;\n    height:17px;\n}\n\n.ss-v121-up {\n    background:#e8f8f0a8;\n    color:#087b50;\n    text-align:right;\n    font-weight:800;\n}\n\n.ss-v121-down {\n    background:#fff0f5a8;\n    color:#b64173;\n    text-align:right;\n    font-weight:800;\n}\n\n.ss-v121-note {\n    min-width:300px;\n    color:#4e5d77;\n    line-height:1.5;\n}\n</style>\n', unsafe_allow_html=True)

    st.markdown('\n<style>\n/* SS_RADAR_TERMINAL_V8 */\nbody:has(#ss-radar-v8) .ss-customer-header {\n display:none!important;\n}\nbody:has(#ss-radar-v8) .ss-radar-v5 {\n display:none!important;\n}\nbody:has(#ss-radar-v8) [data-testid="stAppViewContainer"] {\n background:#f5f7fc!important;\n}\nbody:has(#ss-radar-v8) [data-testid="stMarkdownContainer"] p {\n font-size:.88rem!important;\n line-height:1.55!important;\n}\nbody:has(#ss-radar-v8) [data-testid="stWidgetLabel"] p {\n font-size:.84rem!important;\n}\nbody:has(#ss-radar-v8) [data-testid="stCaptionContainer"] p {\n font-size:.77rem!important;\n}\nbody:has(#ss-radar-v8) [data-testid="stExpander"] {\n border-radius:14px!important;\n border:1px solid #dcdcf4!important;\n}\nbody:has(#ss-radar-v8) [data-testid="stDataFrame"] {\n border-radius:14px!important;\n border:1px solid #d9e4f5!important;\n box-shadow:0 6px 22px #23315a13!important;\n}\n.ss-v8-hero {\n border-radius:19px;\n background:\n  radial-gradient(circle at 80% 20%,#8f5fdb99,transparent 34%),\n  linear-gradient(115deg,#252568,#5935ad 58%,#087da4);\n padding:26px 29px;\n margin:4px 0 20px;\n box-shadow:0 12px 27px #25226e22;\n position:relative;\n overflow:hidden;\n}\n.ss-v8-hero:after {\n content:\'\';\n border:2px solid #b3eafe55;\n width:190px;height:190px;\n position:absolute;\n right:7%;top:-68px;\n border-radius:50%;\n box-shadow:0 0 0 30px #b3eafe1a,0 0 0 65px #b3eafe0b;\n pointer-events:none;\n}\n.ss-v8-hero .eyebrow {\n color:#d8e9ff;\n font-size:.7rem;\n letter-spacing:.15em;\n font-weight:800;\n}\n.ss-v8-hero .headline {\n color:white;\n font-weight:900;\n font-size:1.9rem;\n margin:7px 0;\n}\n.ss-v8-hero .lead {\n color:#f0f5ff;\n font-size:.91rem;\n max-width:700px;\n line-height:1.65;\n}\n.ss-v8-heading {\n font-size:1.08rem;\n font-weight:850;\n color:#2d3d72;\n border-left:4px solid #8060d9;\n padding-left:11px;\n margin:16px 0 10px;\n}\n.ss-v8-kpi {\n background:linear-gradient(125deg,var(--tint),#fff);\n border:1px solid var(--line);\n border-top:4px solid var(--accent);\n border-radius:15px;\n padding:15px 16px;\n min-height:111px;\n box-shadow:0 5px 18px #252a6b0d;\n}\n.ss-v8-kpi .label {\n font-size:.78rem;\n color:#576279;\n font-weight:750;\n}\n.ss-v8-kpi .value {\n font-size:1.4rem;\n font-weight:850;\n color:#273354;\n margin:7px 0;\n overflow-wrap:anywhere;\n}\n.ss-v8-kpi .note {\n font-size:.73rem;\n color:#66758e;\n}\n.ss-v8-green {\n --tint:#e7f9f1;--line:#c7eadb;--accent:#21a777;\n}\n.ss-v8-pink {\n --tint:#fff0f6;--line:#f3d7e6;--accent:#d65c94;\n}\n.ss-v8-purple {\n --tint:#f0eaff;--line:#e0d7fa;--accent:#8050d8;\n}\n.ss-v8-orange {\n --tint:#fff4e4;--line:#f1dfc6;--accent:#e29a45;\n}\n@media(max-width:850px) {\n .ss-v8-hero {padding:18px}\n .ss-v8-hero .headline {font-size:1.5rem}\n}\n</style>\n', unsafe_allow_html=True)

    st.markdown('\n<div id="ss-radar-v8" class="ss-v8-hero">\n <div class="eyebrow">SMARTSIGNAL / STOCK RADAR</div>\n <div class="headline">Radar cổ phiếu</div>\n <div class="lead">\n Tìm nhanh cổ phiếu có dấu hiệu đáng chú ý\n và xem lý do hệ thống đánh giá.\n </div>\n</div>\n', unsafe_allow_html=True)

    scan_notice = st.empty()



    st.markdown('\n<style>\n/* SS_RADAR_VISUAL_V11 */\n\nbody:has(#ss-radar-v8)\n[data-testid="stAppViewContainer"] {\n    background:\n      radial-gradient(circle at 90% 0%,\n        #ece8ff, transparent 36%),\n      #f7f9fe!important;\n}\n\n/* Advanced filters */\nbody:has(#ss-radar-v8)\n[data-testid="stExpander"] {\n    background:\n      linear-gradient(135deg,#ffffff,#f8f6ff)!important;\n    border:1px solid #d9d5f5!important;\n    border-radius:16px!important;\n    box-shadow:0 8px 22px #30348312!important;\n    overflow:hidden;\n}\n\nbody:has(#ss-radar-v8)\n[data-testid="stExpander"] summary {\n    background:\n      linear-gradient(100deg,\n        #e9e0ff,#eaf0ff 60%,#e8f9fc)!important;\n    color:#4f2fb0!important;\n    padding:10px 16px!important;\n}\n\nbody:has(#ss-radar-v8)\n[data-testid="stExpander"] summary p {\n    font-weight:850!important;\n    color:#502dae!important;\n}\n\nbody:has(#ss-radar-v8)\n[data-testid="stWidgetLabel"] p {\n    font-size:.83rem!important;\n    font-weight:750!important;\n    color:#303261!important;\n}\n\nbody:has(#ss-radar-v8)\n[data-baseweb="select"]>div {\n    border:1px solid #d4d8ef!important;\n    border-radius:10px!important;\n    box-shadow:0 2px 6px #313b6e08!important;\n}\n\nbody:has(#ss-radar-v8)\n[data-testid="stSlider"] [role="slider"] {\n    background:#7845db!important;\n    border:2px solid white!important;\n    box-shadow:0 0 0 2px #835cdb!important;\n}\n\n.ss-v11-search-label {\n    color:#38246d;\n    font-weight:850;\n    font-size:1.04rem;\n    margin:15px 0 9px;\n}\n\n.ss-v11-search-label:before {\n    content:"▰";\n    color:#8550e8;\n    margin-right:9px;\n}\n\n.ss-v11-result-header {\n    display:flex;\n    align-items:center;\n    flex-wrap:wrap;\n    gap:12px;\n    margin:23px 0 12px;\n}\n\n.ss-v11-result-title {\n    color:#2e236b;\n    font-size:1.24rem;\n    font-weight:900;\n}\n\n.ss-v11-result-count {\n    padding:5px 12px;\n    border-radius:999px;\n    background:#ebe3ff;\n    color:#5634ae;\n    font-size:.82rem;\n    font-weight:800;\n}\n\n/* The actual result table */\n.ss-v11-scroll {\n    max-height:550px;\n    overflow:auto;\n    border:1px solid #dcdaf2;\n    border-radius:15px;\n    background:#fff;\n    box-shadow:0 8px 23px #34368012;\n    margin:9px 0 18px;\n}\n\n.ss-v11-table {\n    width:100%;\n    min-width:880px;\n    border-collapse:separate;\n    border-spacing:0;\n    font-size:.82rem;\n    color:#273151;\n}\n\n.ss-v11-table thead th {\n    position:sticky;\n    top:0;\n    z-index:2;\n    color:white;\n    text-align:left;\n    font-weight:800;\n    background:\n      linear-gradient(100deg,#453391,#7349d4);\n    padding:13px 14px;\n    white-space:nowrap;\n    border-bottom:2px solid #b4a4f0;\n}\n\n.ss-v11-table tbody td {\n    padding:11px 14px;\n    border-bottom:1px solid #e8e8f5;\n    vertical-align:middle;\n    white-space:nowrap;\n}\n\n.ss-v11-table tbody tr:nth-child(odd) {\n    background:#ffffff;\n}\n\n.ss-v11-table tbody tr:nth-child(even) {\n    background:#f1efff;\n}\n\n.ss-v11-table tbody tr:hover {\n    background:#e9f2ff;\n}\n\n.ss-v11-table tbody tr:last-child td {\n    border-bottom:0;\n}\n\n.ss-v11-ticker {\n    color:#6531c5;\n    font-weight:900;\n    font-size:.9rem;\n}\n\n.ss-v11-number {\n    font-variant-numeric:tabular-nums;\n    font-weight:800;\n    text-align:center;\n}\n\n/* Status and D6 decision badges */\n.ss-v11-pill {\n    display:inline-block;\n    padding:5px 9px;\n    border-radius:999px;\n    font-size:.72rem;\n    font-weight:800;\n}\n\n.ss-v11-pill.confirmed,\n.ss-v11-pill.buy {\n    background:#ddf6e8;\n    color:#096341;\n}\n\n.ss-v11-pill.pending {\n    background:#fff0db;\n    color:#a65009;\n}\n\n.ss-v11-pill.forming,\n.ss-v11-pill.watch {\n    background:#e1efff;\n    color:#1459a7;\n}\n\n.ss-v11-pill.sell {\n    background:#ffe3e8;\n    color:#ab293e;\n}\n\n@media(max-width:900px) {\n    .ss-v11-table{min-width:850px}\n}\n</style>\n', unsafe_allow_html=True)

    st.markdown('<div class="ss-v11-search-label">Bộ lọc tìm kiếm</div>', unsafe_allow_html=True)

    a, b, c, d = st.columns(4)



    symbol_filter = a.selectbox(

        "Mã cổ phiếu",

        ["Tất cả"] + symbols

    )



    family_filter = b.selectbox(

        "Nhóm mẫu hình",

        ["Tất cả", "Đảo chiều", "Tiếp diễn", "Lưỡng tính"]

    )



    duration_filter = c.selectbox(

        "Thời hạn",

        ["Tất cả"] + list(DURATION.keys()),

        format_func=lambda x: DURATION.get(x, x)

    )



    state_filter = d.multiselect(

        "Trạng thái",

        ["FORMING", "CANDIDATE", "CONFIRMED", "INVALIDATED"],

        default=["FORMING", "CANDIDATE", "CONFIRMED"],

        format_func=ten_trang_thai

    )



    with st.expander("Bộ lọc nâng cao", expanded=False):

        a, b, c, d = st.columns(4)



        pattern_filter = a.selectbox(

            "Loại mẫu hình",

            ["Tất cả"] + q("SELECT DISTINCT pattern FROM pattern_events WHERE category='S8' ORDER BY pattern").pattern.tolist(),

            format_func=lambda x: (

                "Tất cả" if x == "Tất cả" else ten_mau(x)

            )

        )



        rsi_filter = b.selectbox(

            "Phân kỳ RSI",

            ["Tất cả", "Có", "Tăng", "Giảm", "Không"]

        )



        macd_filter = c.selectbox(

            "Phân kỳ MACD",

            ["Tất cả", "Có", "Tăng", "Giảm", "Không"]

        )



        include_invalid = d.checkbox(

            "Hiện mẫu mất hiệu lực",

            value=False

        )

        decision_filter = st.selectbox(

            "Kết luận của hệ thống",

            ["Tất cả", "MUA", "BAN", "CHO"],

            format_func=lambda x: "Tất cả" if x == "Tất cả" else DECISION_VN[x]

        )



        v11_window, v11_recent = st.columns(2, gap="medium")

        lookback = v11_window.slider(

            "Cửa sổ quét (phiên)",

            5, 80, 20, 5

        )



        confirm_days = v11_recent.slider(

            "Vừa xác nhận trong số phiên",

            1, 20, 5

        )



    scan_notice.info("Đang dò tín hiệu cổ phiếu từ dữ liệu cuối phiên...")

    try:

        radar = cached_radar(db_stamp(),lookback,confirm_days,include_invalid)

    except Exception as ex:

        st.error(f"Lỗi quét Radar: {ex}")

        st.stop()

    scan_notice.empty()



    if not radar.empty:

        if symbol_filter != "Tất cả":

            radar = radar[radar.symbol == symbol_filter]



        if family_filter != "Tất cả":

            radar = radar[radar.family == family_filter]



        if duration_filter != "Tất cả":

            radar = radar[

                radar.duration_group == duration_filter

            ]



        if pattern_filter != "Tất cả":

            radar = radar[

                radar.pattern == pattern_filter

            ]



        radar = radar[

            radar.latest_status.isin(state_filter)

        ]



        for value, col in [

            (rsi_filter, "rsi_divergence"),

            (macd_filter, "macd_divergence")

        ]:

            if value == "Có":

                radar = radar[radar[col] != "Không"]

            elif value != "Tất cả":

                radar = radar[radar[col] == value]



    # Ghep diem dung event_id. Tuyet doi khong ghep theo ma co phieu

    # vi mot ma co the co nhieu mau hinh voi diem khac nhau.

    if not radar.empty:

        if not diem_d6.empty:

            score_cols = ['event_id', 'bull_score', 'bear_score', 'decision', 'asof_date']

            score_cols += [x for x in ['confluence_status','confluence_bonus_bull','confluence_bonus_bear'] if x in diem_d6.columns]

            radar = radar.merge(diem_d6[score_cols], on='event_id', how='left', validate='one_to_one')

            mismatch = radar['asof_date'].notna() & radar['asof_date'].ne(latest)

            stale_cols = [c for c in ['bull_score','bear_score','decision','confluence_status','confluence_bonus_bull','confluence_bonus_bear'] if c in radar.columns]

            radar.loc[mismatch, stale_cols] = None

        else:

            radar['bull_score'] = None

            radar['bear_score'] = None

            radar['decision'] = None

            radar['confluence_status'] = None

            radar['confluence_bonus_bull'] = None

            radar['confluence_bonus_bear'] = None

        if decision_filter != 'Tất cả':

            radar = radar[radar.decision == decision_filter].copy()



    if not radar.empty:

        syms=sorted(set(radar.symbol)); chunks=[]

        with closing(sqlite3.connect(DB.resolve().as_uri()+'?mode=ro',uri=True)) as con:

            for i in range(0,len(syms),400):

                part=syms[i:i+400]

                chunks.append(pd.read_sql_query('SELECT symbol,trading_date FROM daily_bars WHERE symbol IN ('+','.join('?' for _ in part)+')',con,params=part))

        dates=pd.concat(chunks,ignore_index=True)

        radar = xep_uu_tien_mau_hinh(radar, score_lookup, dates)

    st.markdown(f'<div class="ss-v11-result-header"><div class="ss-v11-result-title">Kết quả tìm kiếm</div><span class="ss-v11-result-count">{len(radar):,} tín hiệu phù hợp</span></div>', unsafe_allow_html=True)

    st.caption('Mặc định xếp theo **mức ưu tiên kiểm chứng**: Cao → Trung bình → Thấp. Đây là thứ tự dựa trên trạng thái, độ mới và sự đồng thuận chỉ báo, **không phải xác suất thắng hay kết quả kiểm định thực nghiệm**.')



    if radar.empty:

        st.info("Không có tín hiệu phù hợp với bộ lọc.")

    else:

        rp=int(st.number_input('Trang Radar (100 tín hiệu/trang)',min_value=1,max_value=max(1,(len(radar)+99)//100),value=1,key='radar_sql_page'))

        radar=radar.iloc[(rp-1)*100:rp*100].copy()

        # Radar continues to show every event separately; peer relationships

        # belong to each D6 event and must not be joined on symbol alone.

        st.caption('Đồng thuận mẫu hình: đánh giá các sự kiện khác nhóm trên cùng mã trong tối đa 5 phiên. Điểm và nhãn được gắn với đúng từng sự kiện.')

        table = radar[[

            "symbol", "name_vn", "family",

            "status_vn", "available_date",

            "status_date", "duration_vn",

            "rsi_divergence", "macd_divergence",

            "bull_score", "bear_score", "decision",

            "is_provisional"

        ]].copy()



        table.columns = [

            "Mã", "Mẫu hình", "Nhóm",

            "Trạng thái", "Ngày nhận diện",

            "Ngày trạng thái", "Thời hạn",

            "Phân kỳ RSI", "Phân kỳ MACD",

            "Điểm tăng", "Điểm giảm", "MUA/BÁN/CHỜ",

            "Ứng viên sơ bộ"

        ]



        # Nhãn diễn giải bổ sung: không làm thay đổi quyết định D6 đã kiểm toán.

        table.insert(11, 'Góc nhìn theo dõi', [

            goc_nhin_d6(score_lookup.get(str(eid)))[0]

            for eid in radar['event_id'].tolist()

        ])

        table.insert(3, 'Mức ưu tiên', radar['uu_tien_mau_hinh'].to_numpy())

        table['Lý do xếp hạng'] = radar['uu_tien_ly_do'].to_numpy()

        table['MUA/BÁN/CHỜ'] = table['MUA/BÁN/CHỜ'].map(

            lambda x: DECISION_VN.get(x, 'Chưa chấm') if pd.notna(x) else 'Chưa chấm'

        )

        st.markdown(ss_v11_radar_table_html(table), unsafe_allow_html=True)



        choices = radar.to_dict("records")



        event_pos = st.selectbox(

            "Chọn mẫu hình để phân tích",

            list(range(len(choices))),

            format_func=lambda i: (

                f"{choices[i]['symbol']} · "

                f"{ten_mau(choices[i]['pattern'])} · "

                f"{ten_trang_thai(choices[i]['latest_status'])} · "

                f"{choices[i]['status_date']}"

            )

        )



        selected_event = choices[event_pos]

        hien_chi_tiet_diem(selected_event['event_id'], score_lookup)



        st.button(

            "Xem trong Chart Analyzer",

            type="primary",

            on_click=chuyen_trang,

            args=(

                "Chart Analyzer",

                selected_event["symbol"],

                selected_event

            )

        )







# =========================

# 5. CHART ANALYZER

# =========================



elif page == "Chart Analyzer":



    # SS_CHART_STOCK_INFO_V161 - display only

    from html import escape as _ca161_escape



    st.markdown("""

    <style>

    .ca161-panel {

        border:1px solid #d9d3f5;

        border-radius:17px;

        background:linear-gradient(

            110deg,#ffffff,#f4efff 60%,#edf7ff

        );

        padding:17px 19px;

        margin:13px 0 19px;

        box-shadow:0 8px 22px #3d32820d;

    }

    .ca161-title {

        display:flex;

        align-items:center;

        gap:9px;

        font-size:1.02rem;

        font-weight:850;

        color:#39257e;

        margin-bottom:13px;

    }

    .ca161-grid {

        display:grid;

        grid-template-columns:.75fr 2fr 1fr 1fr;

        gap:11px;

    }

    .ca161-cell {

        border:1px solid #dedcf2;

        border-radius:12px;

        padding:11px 14px;

        background:white;

        min-width:0;

    }

    .ca161-cell:nth-child(1) {

        background:#efe8ff;

        border-color:#dccbff;

    }

    .ca161-cell:nth-child(3) {

        background:#eaf4ff;

        border-color:#d2e7ff;

    }

    .ca161-cell:nth-child(4) {

        background:#e7f8ef;

        border-color:#c8ebda;

    }

    .ca161-label {

        color:#66728d;

        font-size:.73rem;

        font-weight:750;

        margin-bottom:6px;

    }

    .ca161-value {

        font-size:1rem;

        font-weight:850;

        color:#27345b;

        overflow-wrap:anywhere;

    }

    .ca161-cell:nth-child(1) .ca161-value {

        color:#7039cb;

        font-size:1.22rem;

    }

    .ca161-cell:nth-child(3) .ca161-value {

        color:#176cba;

    }

    .ca161-cell:nth-child(4) .ca161-value {

        color:#087e51;

    }

    .ca161-foot {

        color:#697995;

        font-size:.75rem;

        margin-top:11px;

    }

    @media(max-width:950px) {

        .ca161-grid {

            grid-template-columns:repeat(2,minmax(0,1fr));

        }

    }

    @media(max-width:550px) {

        .ca161-grid {

            grid-template-columns:1fr;

        }

    }

    </style>

    """, unsafe_allow_html=True)



    # Existing Chart Analyzer selection, no API calls.

    _ca161_mode = st.session_state.get(

        "chart_mode_d5", "Tín hiệu hiện tại"

    )



    _ca161_symbol = None



    if _ca161_mode == "Lịch sử mẫu hình":

        for _ca161_key in (

            "chart_history_symbol",

            "chart_symbol_d5",

            "active_symbol_d5"

        ):

            _ca161_candidate = st.session_state.get(

                _ca161_key

            )

            if _ca161_candidate in symbols:

                _ca161_symbol = _ca161_candidate

                break

    else:

        for _ca161_key in (

            "chart_current_symbol",

            "chart_symbol_d5",

            "active_symbol_d5"

        ):

            _ca161_candidate = st.session_state.get(

                _ca161_key

            )

            if _ca161_candidate in symbols:

                _ca161_symbol = _ca161_candidate

                break



    if _ca161_symbol is None and symbols:

        _ca161_symbol = symbols[0]



    _ca161_name = "Chưa có dữ liệu"

    _ca161_open = "—"

    _ca161_close = "—"

    _ca161_date = "—"





    # SS_CHART_STOCK_INFO_V163

    # Read existing OHLC prices directly from SQLite (read only).

    import sqlite3 as _ca163_sqlite

    from pathlib import Path as _ca163_Path



    _ca163_db = globals().get("DB")



    if _ca163_db is None:

        _ca163_db = (

            _ca163_Path(__file__).resolve().parent.parent

            / "data" / "smartsignal.db"

        )



    _ca163_db = _ca163_Path(_ca163_db)



    def _ca163_identifier(value):

        return '"' + str(value).replace('"', '""') + '"'



    def _ca163_col(mapping, names):

        for name in names:

            actual = mapping.get(name.lower())

            if actual:

                return actual

        return None



    _ca163_read_ok = False

    _ca163_error = ""



    if _ca161_symbol is not None and _ca163_db.exists():

        try:

            _ca163_uri = (

                "file:"

                + _ca163_db.resolve().as_posix()

                + "?mode=ro"

            )



            with _ca163_sqlite.connect(

                _ca163_uri, uri=True

            ) as _ca163_con:



                _ca163_objects = _ca163_con.execute(

                    "SELECT name FROM sqlite_master "

                    "WHERE type IN ('table', 'view')"

                ).fetchall()



                _ca163_candidates = []



                for (_ca163_table,) in _ca163_objects:

                    _ca163_columns = _ca163_con.execute(

                        "PRAGMA table_info("

                        + _ca163_identifier(_ca163_table)

                        + ")"

                    ).fetchall()



                    _ca163_mapping = {

                        str(row[1]).lower(): str(row[1])

                        for row in _ca163_columns

                    }



                    _ca163_symcol = _ca163_col(

                        _ca163_mapping,

                        ("symbol", "ticker", "stock_code")

                    )

                    _ca163_daycol = _ca163_col(

                        _ca163_mapping,

                        ("trading_date", "trade_date", "date")

                    )

                    _ca163_opencol = _ca163_col(

                        _ca163_mapping,

                        ("open", "open_price", "openprice")

                    )

                    _ca163_closecol = _ca163_col(

                        _ca163_mapping,

                        ("close", "close_price", "closeprice")

                    )



                    if all((

                        _ca163_symcol,

                        _ca163_daycol,

                        _ca163_opencol,

                        _ca163_closecol

                    )):

                        _ca163_lower = _ca163_table.lower()



                        _ca163_rank = (

                            0 if "price" in _ca163_lower

                            else 1 if "bar" in _ca163_lower

                            else 2

                        )



                        _ca163_candidates.append((

                            _ca163_rank,

                            _ca163_table,

                            _ca163_symcol,

                            _ca163_daycol,

                            _ca163_opencol,

                            _ca163_closecol,

                            _ca163_mapping,

                        ))



                _ca163_candidates.sort(key=lambda x: x[0])



                for (

                    _,

                    _ca163_table,

                    _ca163_symcol,

                    _ca163_daycol,

                    _ca163_opencol,

                    _ca163_closecol,

                    _ca163_mapping,

                ) in _ca163_candidates:



                    _ca163_sql = (

                        "SELECT "

                        + _ca163_identifier(_ca163_daycol)

                        + ", "

                        + _ca163_identifier(_ca163_opencol)

                        + ", "

                        + _ca163_identifier(_ca163_closecol)

                        + " FROM "

                        + _ca163_identifier(_ca163_table)

                        + " WHERE "

                        + _ca163_identifier(_ca163_symcol)

                        + " = ? ORDER BY "

                        + _ca163_identifier(_ca163_daycol)

                        + " DESC LIMIT 1"

                    )



                    _ca163_row = _ca163_con.execute(

                        _ca163_sql,

                        (str(_ca161_symbol),)

                    ).fetchone()



                    if _ca163_row is None:

                        continue



                    _ca163_day, _ca163_open, _ca163_close = (

                        _ca163_row

                    )



                    if (

                        _ca163_open is None

                        and _ca163_close is None

                    ):

                        continue



                    def _ca163_price(value):

                        try:

                            number = float(value)

                            if pd.notna(number):

                                return f"{number:,.2f}"

                        except (TypeError, ValueError):

                            pass

                        return "—"



                    _ca161_date = str(_ca163_day)

                    _ca161_open = _ca163_price(_ca163_open)

                    _ca161_close = _ca163_price(_ca163_close)

                    _ca163_read_ok = True



                    _ca163_namecol = _ca163_col(

                        _ca163_mapping,

                        (

                            "company_name",

                            "company_full_name",

                            "stock_name",

                            "security_name",

                            "organ_name",

                            "organization_name"

                        )

                    )



                    if _ca163_namecol:

                        _ca163_name_sql = (

                            "SELECT "

                            + _ca163_identifier(_ca163_namecol)

                            + " FROM "

                            + _ca163_identifier(_ca163_table)

                            + " WHERE "

                            + _ca163_identifier(_ca163_symcol)

                            + " = ? ORDER BY "

                            + _ca163_identifier(_ca163_daycol)

                            + " DESC LIMIT 1"

                        )



                        _ca163_name_row = _ca163_con.execute(

                            _ca163_name_sql,

                            (str(_ca161_symbol),)

                        ).fetchone()



                        if (

                            _ca163_name_row

                            and _ca163_name_row[0]

                        ):

                            _ca161_name = str(

                                _ca163_name_row[0]

                            )



                    break



        except Exception as _ca163_exc:

            _ca163_error = str(_ca163_exc)



    if not _ca163_read_ok:

        st.warning(

            "Chưa đọc được giá OHLC từ database cho "

            + str(_ca161_symbol or "mã đang chọn")

            + (

                ". Chi tiết: " + _ca163_error

                if _ca163_error else

                ". Cần kiểm tra tên bảng hoặc cột giá."

            )

        )



    def _ca161_cell(label, value, icon):

        return (

            '<div class="ca161-cell">'

            '<div class="ca161-label">'

            + icon + " " + _ca161_escape(label)

            + '</div>'

            '<div class="ca161-value">'

            + _ca161_escape(str(value))

            + '</div></div>'

        )





    # SS_SSI_COMPANY_NAME_V164

    # Read-only SSI V3 security-name lookup.

    # Does not update market data or the SQLite database.



    @st.cache_data(

        ttl=86400,

        show_spinner=False

    )

    def _ss_v164_company(symbol):

        import urllib.parse

        from scripts.ssi_daily_sync import (

            BASE,

            authenticate,

            _request_json

        )



        symbol = str(symbol).strip().upper()



        if not symbol:

            return None, "No symbol selected"



        token = authenticate()



        url = (

            BASE

            + "/data/securitiesByBoard?"

            + urllib.parse.urlencode(

                {"symbol": symbol}

            )

        )



        response = _request_json(

            url,

            token=token,

            timeout=10

        )



        if isinstance(response, list):

            items = response

        elif isinstance(response, dict):

            items = response.get("data", [])

        else:

            items = []



        if isinstance(items, dict):

            items = [items]



        if not isinstance(items, list):

            return None, "Unexpected SSI response format"



        for item in items:

            if not isinstance(item, dict):

                continue



            normalized = {

                str(key).lower(): value

                for key, value in item.items()

            }



            actual_symbol = str(

                normalized.get("symbol") or ""

            ).strip().upper()



            if actual_symbol != symbol:

                continue



            # Both spellings appear in SSI V3 documentation.

            name = (

                normalized.get("symbolnamevi")

                or normalized.get("symbonamevi")

                or normalized.get("stockname")

            )



            if (

                isinstance(name, str)

                and name.strip()

            ):

                return name.strip(), None



        return None, "SSI returned no Vietnamese name"



    _ss_v164_status = None



    if _ca161_symbol:

        try:

            _ss_v164_name, _ss_v164_status = (

                _ss_v164_company(_ca161_symbol)

            )



            if _ss_v164_name:

                _ca161_name = _ss_v164_name



        except Exception as _ss_v164_exc:

            # Never expose credentials or Bearer tokens.

            _ss_v164_status = (

                type(_ss_v164_exc).__name__

            )



    if _ca161_name == "Chưa có dữ liệu":

        st.caption(

            "Tên doanh nghiệp: chưa tra cứu được từ SSI"

            + (

                " (" + _ss_v164_status + ")"

                if _ss_v164_status

                else ""

            )

            + ". Giá mở/đóng cửa vẫn lấy từ SQLite."

        )



    _ca161_html = (

        '<div class="ca161-panel">'

        '<div class="ca161-title">'

        '◈ Thông tin cổ phiếu'

        '</div><div class="ca161-grid">'

        + _ca161_cell(

            "Mã cổ phiếu",

            _ca161_symbol or "—",

            "◆"

        )

        + _ca161_cell(

            "Tên doanh nghiệp",

            _ca161_name,

            "▤"

        )

        + _ca161_cell(

            "Giá mở cửa",

            _ca161_open,

            "↗"

        )

        + _ca161_cell(

            "Giá đóng cửa",

            _ca161_close,

            "●"

        )

        + '</div><div class="ca161-foot">'

        'Phiên dữ liệu: '

        + _ca161_escape(_ca161_date)

        + ' · Giá lịch sử, không phải giá thời gian thực'

        '</div></div>'

    )



    st.markdown(

        _ca161_html,

        unsafe_allow_html=True

    )



    st.markdown('\n<style>\n/* SS_CHART_VISUAL_V14 */\n\n/* Comparison section */\n.ss-ca14-comparison {\n    display:flex;\n    align-items:center;\n    gap:14px;\n    border:1px solid #d8c9fb;\n    border-left:5px solid #9351eb;\n    border-radius:16px;\n    padding:17px 20px;\n    background:linear-gradient(\n       110deg,#f6eeff,#f3f4ff 58%,#eaf5ff\n    );\n    box-shadow:0 8px 22px rgba(71,45,143,.065);\n    margin:20px 0 13px;\n}\n\n.ss-ca14-comparison-icon {\n    width:52px;\n    height:52px;\n    flex-shrink:0;\n    border-radius:13px;\n    background:linear-gradient(130deg,#e5d6ff,#dce9ff);\n    color:#7945db;\n    display:flex;\n    align-items:center;\n    justify-content:center;\n}\n\n.ss-ca14-comparison-icon svg {\n    width:28px;\n    height:28px;\n}\n\n.ss-ca14-comparison-title {\n    color:#33216b;\n    font-size:1.1rem;\n    font-weight:850;\n    line-height:1.4;\n}\n\n.ss-ca14-comparison-description {\n    color:#617092;\n    font-size:.79rem;\n    line-height:1.55;\n    margin-top:4px;\n}\n\n/* Comparison selector */\nbody:has(#ss-chart-v13)\n.st-key-chart_live_compare {\n    background:linear-gradient(110deg,#fbfaff,#f2efff);\n    border:1px solid #e1d8fb;\n    padding:13px 17px 16px;\n    border-radius:14px;\n    box-shadow:0 5px 15px rgba(69,46,125,.045);\n}\n\nbody:has(#ss-chart-v13)\n.st-key-chart_live_compare\n[data-baseweb="select"]>div {\n    min-height:48px;\n    border:1px solid #cab8f4!important;\n    background:#ffffff!important;\n    border-radius:11px!important;\n}\n\nbody:has(#ss-chart-v13)\n.st-key-chart_live_compare\n[data-testid="stWidgetLabel"] p {\n    color:#42258e!important;\n    font-size:.84rem!important;\n    font-weight:800!important;\n}\n\n/* D6 section titles */\nbody:has(#ss-chart-v13)\n.ss-section {\n    border-left-color:#8051e7!important;\n    color:#302069!important;\n}\n\nbody:has(#ss-chart-v13)\n.ss-v8-heading {\n    font-size:1.05rem!important;\n    font-weight:850!important;\n    color:#34227b!important;\n    margin:15px 0 13px!important;\n    border-left:4px solid #9358e5!important;\n}\n\n/* Four colorful D6 cards */\nbody:has(#ss-chart-v13)\n.ss-v8-kpi {\n    position:relative;\n    overflow:hidden;\n    min-height:145px;\n    padding:19px 16px 16px 76px;\n    border-radius:17px;\n    box-shadow:0 8px 20px rgba(49,41,107,.075);\n    transition:transform .15s ease;\n}\n\nbody:has(#ss-chart-v13)\n.ss-v8-kpi:hover {\n    transform:translateY(-2px);\n}\n\nbody:has(#ss-chart-v13)\n.ss-v8-kpi:before {\n    position:absolute;\n    left:16px;\n    top:26px;\n    width:46px;\n    height:46px;\n    border-radius:50%;\n    display:flex;\n    align-items:center;\n    justify-content:center;\n    font-size:29px;\n    font-weight:800;\n}\n\nbody:has(#ss-chart-v13)\n.ss-v8-green {\n    background:linear-gradient(115deg,#effdf5,#dff9e9)!important;\n    border:1px solid #b4eccb!important;\n}\n\nbody:has(#ss-chart-v13)\n.ss-v8-green:before {\n    content:"↗";\n    background:#d2f8e1;\n    color:#08a451;\n}\n\nbody:has(#ss-chart-v13)\n.ss-v8-pink {\n    background:linear-gradient(115deg,#fff4f7,#ffe4ee)!important;\n    border:1px solid #f6c3d7!important;\n}\n\nbody:has(#ss-chart-v13)\n.ss-v8-pink:before {\n    content:"↘";\n    background:#ffdce9;\n    color:#d9355a;\n}\n\nbody:has(#ss-chart-v13)\n.ss-v8-purple {\n    background:linear-gradient(115deg,#edf7ff,#dceeff)!important;\n    border:1px solid #b8dfff!important;\n}\n\nbody:has(#ss-chart-v13)\n.ss-v8-purple:before {\n    content:"⚖";\n    background:#d8edff;\n    color:#168bd7;\n    font-size:25px;\n}\n\nbody:has(#ss-chart-v13)\n.ss-v8-orange {\n    background:linear-gradient(115deg,#f7f0ff,#eaddff)!important;\n    border:1px solid #d9c2fa!important;\n}\n\nbody:has(#ss-chart-v13)\n.ss-v8-orange:before {\n    content:"✦";\n    background:#e9d8ff;\n    color:#8746db;\n}\n\nbody:has(#ss-chart-v13)\n.ss-v8-kpi .label {\n    font-size:.87rem;\n    font-weight:850;\n    color:#334062;\n}\n\nbody:has(#ss-chart-v13)\n.ss-v8-kpi .value {\n    font-size:1.55rem;\n    font-weight:900;\n    margin:9px 0 7px;\n    line-height:1.28;\n    color:#25235e;\n}\n\nbody:has(#ss-chart-v13)\n.ss-v8-green .value {\n    color:#078447;\n}\n\nbody:has(#ss-chart-v13)\n.ss-v8-kpi .note {\n    font-size:.76rem;\n    line-height:1.5;\n    color:#6d7690;\n}\n\n/* Make D6 metadata clearer */\nbody:has(#ss-chart-v13)\n[data-testid="stCaptionContainer"] p {\n    font-size:.77rem!important;\n    line-height:1.55!important;\n    color:#667795!important;\n}\n\n/* Mobile responsiveness */\n@media(max-width:850px) {\n    .ss-ca14-comparison {\n        padding:14px;\n    }\n\n    .ss-ca14-comparison-icon {\n        width:43px;\n        height:43px;\n    }\n\n    .ss-ca14-comparison-title {\n        font-size:.96rem;\n    }\n\n    body:has(#ss-chart-v13)\n    .ss-v8-kpi {\n        padding:14px 14px 14px 66px;\n        min-height:116px;\n    }\n\n    body:has(#ss-chart-v13)\n    .ss-v8-kpi:before {\n        left:12px;\n        top:21px;\n        width:42px;\n        height:42px;\n    }\n\n    body:has(#ss-chart-v13)\n    .ss-v8-kpi .value {\n        font-size:1.25rem;\n    }\n}\n</style>\n', unsafe_allow_html=True)

    st.markdown('\n<style>\n/* SS_CHART_ANALYZER_V13 */\n\nbody:has(#ss-chart-v13) .ss-customer-header {\n background:linear-gradient(\n  110deg,#2b175d,#6530bc 65%,#145d9e\n )!important;\n}\n\nbody:has(#ss-chart-v13) .ss-customer-header p {\n color:#f3edff!important;\n}\n\nbody:has(#ss-chart-v13)\n[data-testid="stWidgetLabel"] p {\n font-size:.85rem!important;\n}\n\nbody:has(#ss-chart-v13)\n[data-testid="stCaptionContainer"] p {\n font-size:.77rem!important;\n}\n\nbody:has(#ss-chart-v13) .ss-section {\n font-size:1.16rem!important;\n}\n\n/* Two large mode choices */\nbody:has(#ss-chart-v13)\n[data-testid="stRadio"] [role="radiogroup"] {\n display:flex;\n gap:10px;\n flex-wrap:wrap;\n}\n\nbody:has(#ss-chart-v13)\n[data-testid="stRadio"] [role="radiogroup"] label {\n padding:11px 20px!important;\n background:#f1eeff;\n border:1px solid #d4c9f7;\n border-radius:12px;\n min-width:205px;\n justify-content:center;\n cursor:pointer;\n}\n\nbody:has(#ss-chart-v13)\n[data-testid="stRadio"] [role="radiogroup"]\nlabel:has(input:checked) {\n background:linear-gradient(\n  100deg,#8442e7,#236cf3\n )!important;\n border-color:#7045de;\n}\n\nbody:has(#ss-chart-v13)\n[data-testid="stRadio"] [role="radiogroup"]\nlabel:has(input:checked) p {\n color:white!important;\n}\n\n.ss-ca13-mode {\n padding:10px 14px;\n background:linear-gradient(100deg,#eafaf3,#eff8ff);\n border:1px solid #c0e9d9;\n border-radius:12px;\n color:#176750;\n font-size:.82rem;\n font-weight:750;\n margin:8px 0 14px;\n}\n\n/* Selected pattern */\n.ss-ca13-selected {\n display:flex;\n align-items:center;\n gap:17px;\n min-height:128px;\n padding:18px;\n border:2px solid #b982fa;\n border-right-color:#43c9e4;\n border-radius:17px;\n background:linear-gradient(112deg,#fcf3ff,#eff5ff);\n box-shadow:0 8px 20px #3f2f8711;\n margin:12px 0;\n}\n\n.ss-ca13-icon {\n width:29px;\n height:29px;\n display:inline-flex;\n align-items:center;\n justify-content:center;\n flex-shrink:0;\n border-radius:9px;\n background:#eee7ff;\n color:#7543d4;\n}\n\n.ss-ca13-icon svg {\n width:18px;\n height:18px;\n}\n\n.ss-ca13-selected>.ss-ca13-icon {\n width:72px;\n height:72px;\n border-radius:15px;\n}\n\n.ss-ca13-selected>.ss-ca13-icon svg {\n width:52px;\n height:52px;\n}\n\n.ss-ca13-name {\n font-weight:850;\n font-size:1.07rem;\n color:#2b206c;\n line-height:1.5;\n margin-bottom:8px;\n}\n\n.ss-ca13-status,\n.ss-ca13-date {\n display:inline-block;\n padding:4px 10px;\n border-radius:20px;\n font-size:.75rem;\n font-weight:800;\n margin:0 6px 5px 0;\n background:#dbf7e9;\n color:#086943;\n}\n\n.ss-ca13-date {\n background:#eae4ff;\n color:#5133a7;\n}\n\n/* Compact pattern knowledge */\n.ss-ca13-knowledge {\n border:1px solid #d7c6fc;\n border-radius:17px;\n background:linear-gradient(130deg,#fff,#f2efff);\n padding:15px 18px;\n box-shadow:0 8px 20px #4027800e;\n margin:12px 0;\n}\n\n.ss-ca13-knowledge-title {\n display:flex;\n align-items:center;\n gap:9px;\n font-weight:850;\n font-size:.96rem;\n color:#392278;\n padding-bottom:9px;\n border-bottom:1px solid #e8ddfa;\n}\n\n.ss-ca13-knowledge-row {\n display:grid;\n grid-template-columns:130px 1fr;\n gap:10px;\n padding:9px 0;\n border-bottom:1px solid #ebe6f7;\n font-size:.79rem;\n line-height:1.55;\n color:#3f4f70;\n}\n\n.ss-ca13-knowledge-row:last-child {\n border-bottom:0;\n}\n\n.ss-ca13-knowledge-row b {\n color:#43288c;\n}\n\n/* Compact D6 scoring table */\n.ss-ca13-table-wrap {\n border:1px solid #d9d0f6;\n border-radius:15px;\n overflow:auto;\n max-height:480px;\n box-shadow:0 8px 22px #43318b10;\n margin:12px 0 16px;\n}\n\n.ss-ca13-table {\n width:100%;\n min-width:780px;\n border-collapse:collapse;\n font-size:.81rem;\n}\n\n.ss-ca13-table th {\n position:sticky;\n top:0;\n background:linear-gradient(\n  100deg,#55329c,#8150df\n );\n color:white;\n padding:10px 13px;\n text-align:left;\n font-weight:850;\n}\n\n.ss-ca13-table td {\n padding:8px 13px;\n border-bottom:1px solid #e8e3f6;\n color:#34425c;\n}\n\n.ss-ca13-table tbody tr:nth-child(odd) {\n background:#fff;\n}\n\n.ss-ca13-table tbody tr:nth-child(even) {\n background:#f1edff;\n}\n\n.ss-ca13-table tbody tr:hover {\n background:#e8f2ff;\n}\n\n.ss-ca13-factor {\n display:flex;\n align-items:center;\n gap:9px;\n white-space:nowrap;\n}\n\n.ss-ca13-num {\n text-align:center;\n font-variant-numeric:tabular-nums;\n}\n\n.ss-ca13-up,\n.ss-ca13-down {\n display:inline-block;\n min-width:54px;\n border-radius:20px;\n padding:3px 10px;\n background:#dff8e9;\n color:#057348;\n font-weight:800;\n}\n\n.ss-ca13-down {\n background:#ffe3ee;\n color:#b33968;\n}\n\n.ss-ca13-explain {\n min-width:330px;\n line-height:1.5;\n}\n\n@media(max-width:800px) {\n .ss-ca13-knowledge-row {\n  grid-template-columns:1fr;\n  gap:3px;\n }\n .ss-ca13-selected>.ss-ca13-icon {\n  width:46px;height:46px;\n }\n .ss-ca13-selected>.ss-ca13-icon svg {\n  width:30px;height:30px;\n }\n}\n</style>\n', unsafe_allow_html=True)

    st.markdown('<div id="ss-chart-v13"></div>', unsafe_allow_html=True)

    st.markdown('<div class="ss-section">⌁ Chart Analyzer — Phân tích biểu đồ</div>', unsafe_allow_html=True)

    st.caption("Tách biệt dữ liệu **gần nhất** và **lịch sử**. Đừng coi mẫu hình quá khứ là tín hiệu MUA/BÁN hiện tại.")

    if 'chart_mode_d5' not in st.session_state:

        st.session_state.chart_mode_d5 = 'Tín hiệu hiện tại'

    mode = st.radio(

        'Chế độ xem', ['Tín hiệu hiện tại', 'Lịch sử mẫu hình'],

        horizontal=True, key='chart_mode_d5',

        help='Tín hiệu hiện tại: quét trên dữ liệu gần nhất. Lịch sử: xem lại mẫu hình đã từng xuất hiện.'

    )

    if mode == 'Tín hiệu hiện tại':

        st.markdown('<div class="ss-ca13-mode">Tín hiệu hiện tại · Dữ liệu cuối phiên đang được theo dõi</div>', unsafe_allow_html=True)

        if indicator_latest < latest:

            st.error('Nến giá đã mới hơn chỉ báo D2. Hãy chạy pipeline D2–D8 trước khi dùng tín hiệu hiện tại.')

        c_symbol, c_window, c_confirm = st.columns([2, 1, 1])

        defsym = st.session_state.get('chart_symbol_d5') or st.session_state.get('active_symbol_d5')

        if defsym not in symbols:

            defsym = symbols[0]

        sym = c_symbol.selectbox('Mã cổ phiếu', symbols, index=symbols.index(defsym), key='chart_current_symbol')

        watch = c_window.selectbox('Quét trong (phiên)', [10, 20, 40, 60, 80], index=1, key='chart_live_window')

        confirm = c_confirm.selectbox('Vừa xác nhận trong (phiên)', [3, 5, 10, 20], index=1, key='chart_live_confirm')

        bars, ind, piv, div, events, hist, academy = tai_du_lieu(sym)

        try:

            live = cached_radar(db_stamp(),watch,confirm,False)

            live = live[live.symbol == sym].copy() if not live.empty else live

        except Exception as exc:

            live = pd.DataFrame()

            st.error(f'Không tải được Radar hiện tại: {exc}')

        active = st.session_state.get('active_event_d5')

        chosen = None

        if live.empty:

            st.info(f'Không có mẫu hình Radar gần nhất của {sym} trong {watch} phiên. Có thể vẫn xem biểu đồ nến và chỉ báo hiện tại bên dưới.')

        else:

            all_live = live.copy()  # For S7+S8 overlay even when primary group is filtered.

            live_group = st.radio('Chọn loại tín hiệu để xem',

                ['Tất cả', 'Nến Nhật (S7)', 'Mẫu hình giá (S8)'],

                horizontal=True, key='chart_live_group')

            if live_group != 'Tất cả':

                is_candle = live.pattern.astype(str).isin(CANDLE_CODES)

                live = live[is_candle if live_group == 'Nến Nhật (S7)' else ~is_candle].copy()

            if live.empty:

                st.info('Không có mẫu hình thuộc nhóm này trong cửa sổ quét. Hãy chọn nhóm khác.')

                st.stop()

            live = xep_uu_tien_mau_hinh(live, score_lookup, bars) if not live.empty else live

            rows = live.to_dict('records')

            lookup = {str(x['event_id']): x for x in rows}

            ids = list(lookup)

            desired = str(active.get('event_id')) if isinstance(active, dict) and active.get('symbol') == sym else None

            if st.session_state.get('chart_live_event_id') not in ids or (desired in ids and st.session_state.get('chart_last_jump') != desired):

                st.session_state['chart_live_event_id'] = desired if desired in ids else ids[0]

                st.session_state['chart_last_jump'] = desired

            picked = st.selectbox('Mẫu hình đang theo dõi', ids, key='chart_live_event_id',

                format_func=lambda x: f"[{lookup[x]['uu_tien_mau_hinh']}] {ten_mau(lookup[x]['pattern'])} · {ten_trang_thai(lookup[x]['latest_status'])} · {lookup[x]['status_date']}")

            chosen = lookup[picked]

            matched = events[events.event_id.astype(str) == picked]

            if not matched.empty:

                chosen = {**matched.iloc[0].to_dict(), **chosen}

            status = str(chosen.get('latest_status', ''))

            live_score = score_lookup.get(str(chosen.get('event_id')))

            ca13_left, ca13_right = st.columns([1.05, 1], gap="medium")

            with ca13_left:

                st.markdown(

                    ss_ca13_selected(chosen, latest),

                    unsafe_allow_html=True

                )

                if live_score:

                    hien_dong_thuan_d6(live_score, compact=True)

            with ca13_right:

                st.markdown(

                    ss_ca13_knowledge(chosen),

                    unsafe_allow_html=True

                )

        auxiliary = None

        if chosen is not None and not live.empty:

            # Compare ONLY recent Radar events, not older hindsight examples.

            candidates = []

            for r in all_live.to_dict('records'):

                found = events[events.event_id.astype(str) == str(r.get('event_id'))]

                candidates.append({**(found.iloc[0].to_dict() if not found.empty else {}), **r})

            st.markdown('\n<div class="ss-ca14-comparison">\n  <div class="ss-ca14-comparison-icon">\n    <svg viewBox="0 0 24 24"\n         fill="none"\n         stroke="currentColor"\n         stroke-width="1.8"\n         stroke-linecap="round"\n         stroke-linejoin="round">\n      <path d="M12 3v17"/>\n      <path d="M5 7h14"/>\n      <path d="M5 7L2 14h6L5 7Z"/>\n      <path d="M19 7l-3 7h6l-3-7Z"/>\n      <path d="M8 21h8"/>\n      <path d="M12 20v1"/>\n    </svg>\n  </div>\n  <div>\n    <div class="ss-ca14-comparison-title">\n      So sánh hai mẫu hình trên cùng biểu đồ\n    </div>\n    <div class="ss-ca14-comparison-description">\n      Chọn thêm một mẫu hình\n      để quan sát các cấu trúc giá\n      trên cùng biểu đồ.\n      Mỗi mẫu hình có màu riêng.\n    </div>\n  </div>\n</div>\n', unsafe_allow_html=True)

            auxiliary = _select_comparison(chosen, candidates, sym, 'chart_live_compare')

        # Đọc kết quả D6 và lời giải thích TRƯỚC, rồi mới kiểm chứng bằng biểu đồ.

        if chosen is not None:

            st.markdown('<div class="ss-section">Đánh giá tín hiệu & giải thích điểm</div>', unsafe_allow_html=True)

            hien_chi_tiet_diem(chosen.get('event_id'), score_lookup, show_watch=False, show_confluence=False)

        st.markdown('<div class="ss-section">Biểu đồ kiểm chứng mẫu hình</div>', unsafe_allow_html=True)

        st.caption('**Nét trắng viền xanh/cam:** nối mốc D3 và thêm nhịp pivot đã xác nhận trong vùng mẫu hình. A–B–C là mốc chính; chấm nhỏ là pivot bổ trợ. Không dùng dữ liệu tương lai.')

        n_col, scenario_col, pivot_col, density_col = st.columns([2.3, 1.8, 1.5, 2.2])

        n = n_col.slider('Số phiên biểu đồ gần nhất', 40, 240, 110, 10, key='chart_live_bars')

        show_scenarios = scenario_col.checkbox('Hiện hướng dự phóng của mẫu hình (nét đứt)', value=True, key='chart_scenarios')

        show_pivots = pivot_col.checkbox('Pivot ngoài mẫu', value=False, key='chart_live_pivots')

        density_live = density_col.selectbox('Chi tiết đường nối', ['Rõ cấu trúc','Nhiều nhịp','Chỉ điểm chính'], key='chart_live_density')

        active_score = score_lookup.get(str(chosen.get('event_id'))) if chosen is not None else None

        current_direction = (active_score or {}).get('pattern_direction')

        current_conflict = bool(active_score and (str(active_score.get('confluence_status', '')).upper() in ('MÂU THUẪN', 'MAU THUAN', 'CONFLICT') or goc_nhin_d6(active_score)[0] == 'Tín hiệu trái chiều'))

        ve_bieu_do(sym, event=chosen, history_mode=False, n=n, show_scenarios=show_scenarios, projection_direction=current_direction, projection_conflict=current_conflict, secondary_event=auxiliary, show_all_pivots=show_pivots, structure_density=density_live)

        st.caption('Góc nhìn theo dõi là nhãn giải thích từ chênh lệch điểm, không phải khuyến nghị giao dịch. Đường nét đứt chỉ minh họa hướng kỳ vọng theo mẫu hình, không phải dự báo giá.')



    else:

        st.markdown('<div class="ss-mode-history"><strong>◷ TRA CỨU MẪU HÌNH LỊCH SỬ</strong><p>Tìm ví dụ nến Nhật hoặc mô hình giá, xem cấu trúc được ghi nhận trên biểu đồ và hiểu vì sao mẫu hình thành công hay thất bại. Các nhãn đánh giá được xác định sau sự kiện.</p></div>', unsafe_allow_html=True)

        st.markdown('**1. Tìm mẫu hình muốn xem**')

        h1, h2 = st.columns([1, 2])

        preferred = st.session_state.get('active_symbol_d5')

        sym = h1.selectbox('Mã cổ phiếu', symbols,

                           index=symbols.index(preferred) if preferred in symbols else 0,

                           key='chart_history_symbol')

        query = h2.text_input('Tìm kiếm tên mẫu hình / nến',

                              placeholder='Ví dụ: Doji, Sao Mai, Hai đáy, tam giác, HAMMER...',

                              key='history_pattern_search')

        bars, ind, piv, div, events, hist, academy = tai_du_lieu(sym)

        historical = events.copy()

        historical['event_day'] = historical['available_date'].astype(str)

        historical['nhom_nguoi_dung'] = historical['pattern'].map(nhom_mau_hinh)

        group = st.radio('Nhóm mẫu hình',

                         ['Tất cả', 'Mẫu hình nến (S7)', 'Mẫu hình giá (S8)'],

                         horizontal=True, key='history_pattern_group')

        if group != 'Tất cả':

            historical = historical[historical['nhom_nguoi_dung'] == group]

        if query.strip():

            historical = historical[historical['pattern'].map(

                lambda p: tim_mau_hinh(ten_mau(p) + ' ' + str(p), query))]

        p1,p2,p3=st.columns([1.3,1,1.2])

        kinds = sorted(historical.pattern.dropna().unique(), key=ten_mau)

        kind = p1.selectbox('Tên mẫu hình', ['Tất cả'] + kinds,

                            format_func=lambda x: x if x=='Tất cả' else ten_mau(x),

                            key='chart_history_kind')

        if kind != 'Tất cả':

            historical = historical[historical.pattern == kind]

        status_options = ['Tất cả'] + sorted(historical.latest_status.dropna().unique())

        status_choice = p2.selectbox('Trạng thái ghi nhận', status_options,

                                     format_func=lambda x: x if x=='Tất cả' else ten_trang_thai(x),

                                     key='chart_history_status')

        if status_choice != 'Tất cả':

            historical = historical[historical.latest_status == status_choice]

        sort_choice = p3.selectbox('Sắp xếp',

            ['Ưu tiên kiểm chứng', 'Gần đây nhất', 'Cũ nhất'],

            key='chart_history_sort')

        if not historical.empty:

            priorities = historical.apply(muc_uu_tien_lich_su, axis=1)

            historical['priority_value'] = priorities.map(lambda t:t[0])

            historical['priority_label'] = priorities.map(lambda t:t[1])

            if sort_choice == 'Ưu tiên kiểm chứng':

                historical = historical.sort_values(['priority_value','event_day'],

                                                    ascending=[False,False])

            else:

                historical = historical.sort_values('event_day',

                                                    ascending=sort_choice == 'Cũ nhất')

        st.caption(f'Có **{len(historical):,}** ví dụ phù hợp của **{sym}**. Ưu tiên kiểm chứng là mức độ đầy đủ của thông tin cấu trúc, **không phải xác suất giao dịch thành công**.')

        if historical.empty:

            st.info('Chưa tìm thấy mẫu hình phù hợp. Hãy thử từ khóa khác hoặc chọn Tất cả.')

        else:

            choices = historical.to_dict('records')

            item_map = {str(e['event_id']): e for e in choices}

            ids = list(item_map)

            if st.session_state.get('chart_history_selected') not in ids:

                st.session_state['chart_history_selected'] = ids[0]

            st.markdown('**2. Chọn lần xuất hiện cụ thể**')

            chosen_id = st.selectbox('Ví dụ lịch sử', ids, key='chart_history_selected',

                format_func=lambda eid: (f"[{item_map[eid]['priority_label']}] "

                    f"{ten_mau(item_map[eid]['pattern'])} · {item_map[eid]['event_day']} · "

                    f"{ten_trang_thai(item_map[eid]['latest_status'])}"))

            chosen = item_map[chosen_id]

            st.markdown(f"### {sym} · {ten_mau(chosen['pattern'])}")

            st.caption(f"Nhóm: {nhom_mau_hinh(chosen['pattern'])} · Ngày bắt đầu: {chosen.get('start_date', '—')} · Ngày nhận diện: {chosen['event_day']} · Trạng thái: {ten_trang_thai(chosen.get('latest_status'))}")

            st.info(f"**Ưu tiên xem lại: {chosen['priority_label']}** · Dựa trên trạng thái ghi nhận và thông tin điểm/đường cấu trúc được lưu. Không dùng lợi suất tương lai để xếp hạng.")

            st.markdown('**3. Kiến thức mẫu hình & chọn so sánh**')

            _show_pattern_knowledge(chosen, historical=True)

            # Compare against all historical D3 events of same stock, within 20 sessions.

            historical_candidates = events[events.symbol == sym].to_dict('records')

            auxiliary_history = _select_comparison(chosen, historical_candidates, sym,

                                                   'chart_history_compare')

            # Kết quả hồi cứu xuất hiện TRƯỚC biểu đồ, gắn nhãn rõ ràng.

            st.markdown('**4. Kết quả và giải thích lịch sử**')

            if isinstance(chosen.get('note'), str) and chosen['note'].strip():

                with st.expander('Điều kiện mà thuật toán ghi nhận', expanded=True):

                    st.write(chosen['note'])

            try:

                matched_a = academy[academy.event_id.astype(str) == chosen_id]

                if not matched_a.empty:

                    ea = matched_a.iloc[0]

                    if 'outcome_20' in ea:

                        st.info(f"**Kết quả hồi cứu: {ten_ket_qua(ea['outcome_20'])}.** Đây là đánh giá từ dữ liệu sau sự kiện (D4), không phải điểm D6 hoặc tín hiệu có sẵn tại ngày nhận diện.")

            except (KeyError, AttributeError):

                pass

            st.markdown('**5. Nhìn rõ cấu trúc mẫu hình trên biểu đồ**')

            st.caption('Đường trắng nối cả mốc D3 và các pivot phụ đã xác nhận trong quá trình hình thành mẫu. Chọn độ chi tiết để nhìn rõ nhiều nhịp giá, không ép đường cho đẹp.')

            density_history = st.selectbox('Mức chi tiết đường nối', ['Rõ cấu trúc','Nhiều nhịp','Chỉ điểm chính'], key='history_density')

            history_pivots = st.checkbox('Hiện thêm pivot toàn biểu đồ (ngoài vùng mẫu)', value=False, key='history_all_pivots')

            history_wide = st.toggle('Xem rộng hơn để thấy bối cảnh trước và sau mẫu hình',

                                      value=False, key='history_chart_wide')

            st.caption('Mặc định phóng vào giai đoạn hình thành, tô vùng nhận diện, đánh dấu điểm D3 và các đường cấu trúc nếu được lưu. Bật Xem rộng hơn để thấy xu hướng trước/sau; nến sau ngày nhận diện chỉ dùng để hồi cứu.')

            with st.container(border=True):

                ve_bieu_do(sym, event=chosen, history_mode=True,

                           n=110, history_wide=history_wide, secondary_event=auxiliary_history, show_all_pivots=history_pivots, structure_density=density_history)

            st.button('Xem trong Pattern Academy →', type='secondary', key='history_to_academy',

                      on_click=chuyen_trang, args=('Pattern Academy', sym, chosen))

        st.caption('Bài học dựa trên các mẫu hình nến và giá; một số ngưỡng nhận diện là quy tắc nghiên cứu của hệ thống. Giá điều chỉnh SSI chưa được xác minh đầy đủ.')





# =========================

# THƯ VIỆN KIẾN THỨC ĐỘC LẬP VỚI KẾT QUẢ NHẬN DIỆN

# =========================

elif page == "Khám phá mẫu hình giá":

    render_s8_expansion(DB)



elif page == "Thư viện kiến thức":

    st.markdown('<div class="ss-guide-head"><h2>Thư viện kiến thức 32 mẫu hình</h2><p>13 mẫu nến Nhật (S7) và 19 mẫu hình giá (S8). Xem lý thuyết trước khi lựa chọn cổ phiếu; không yêu cầu mẫu hình phải xuất hiện trong dữ liệu.</p></div>', unsafe_allow_html=True)

    col_query, col_kind = st.columns([2, 1])

    library_query = col_query.text_input('Tìm mẫu hình theo tên tiếng Việt hoặc mã tiếng Anh', placeholder='Doji, Hai đáy, Tam giác giảm, Engulfing…', key='library_search')

    library_kind = col_kind.selectbox('Nhóm mẫu hình', ['Tất cả', 'Nến Nhật (S7) — 13 mẫu', 'Mẫu hình giá (S8) — 19 mẫu'], key='library_kind')

    all_codes = [code for code in TERMS if code in PATTERN_GUIDES]

    if library_kind.startswith('Nến Nhật'):

        all_codes = [code for code in all_codes if code in CANDLE_CODES]

    elif library_kind.startswith('Mẫu hình giá'):

        all_codes = [code for code in all_codes if code not in CANDLE_CODES]

    if library_query.strip():

        all_codes = [code for code in all_codes if tim_mau_hinh(ten_mau(code) + ' ' + code, library_query)]

    all_codes = sorted(all_codes, key=lambda code: ten_mau(code))

    st.caption(f'Tìm thấy {len(all_codes)} mẫu hình. Đây là thư viện lý thuyết, không phải số tín hiệu vừa phát hiện.')

    if not all_codes:

        st.info('Không có mẫu hình trùng từ khóa. Thử bỏ dấu hoặc tìm bằng tên tiếng Anh.')

    else:

        selected_code = st.selectbox('Chọn mẫu hình muốn học', all_codes,

                                    format_func=lambda code: f'{ten_mau(code)} · {"Nến Nhật" if code in CANDLE_CODES else "Mẫu hình giá"}',

                                    key='library_select')

        guide = PATTERN_GUIDES[selected_code]

        st.markdown(f'<div class="ss-section">{ten_mau(selected_code)}</div>', unsafe_allow_html=True)

        st.info(f'**Đặc tính:** {guide["orientation"]} · **Nhóm:** {nhom_mau_hinh(selected_code)}')

        with st.container(border=True):

            display_pattern_guide(st, selected_code, guide, historical=True)

        st.caption('Tài liệu tham khảo: slide S7/S8 và các tài liệu người dùng cung cấp. Ngưỡng định lượng trong D3 là quy tắc thử nghiệm của SmartSignal, không phải xác suất thành công.')

        st.button('Xem ví dụ lịch sử trong Pattern Academy →', key='library_to_academy',

                  on_click=chuyen_trang, args=('Pattern Academy',))



# =========================

# 6. PATTERN ACADEMY

# =========================



elif page == "Pattern Academy":





    # SS_ACADEMY_FILTERS_V192

    st.markdown("""

    <style>

    /* Academy V19.2 colorful controls */



    body:has(#ss-ac19-root) [data-testid="stMain"]

    div[data-testid="stTextInput"],

    body:has(#ss-ac19-root) [data-testid="stMain"]

    div[data-testid="stSelectbox"],

    body:has(#ss-ac19-root) [data-testid="stMain"]

    div[data-testid="stNumberInput"] {

        padding:10px 12px 13px;

        border-radius:15px;

        border:1px solid #d8c6f9;

        background:linear-gradient(120deg,#f0e8ff,#fcfaff);

        box-shadow:0 5px 16px rgba(63,39,126,.07);

        transition:border-color .2s,box-shadow .2s;

    }



    /* Blue second column */

    body:has(#ss-ac19-root) [data-testid="stMain"]

    [data-testid="stHorizontalBlock"]

    > [data-testid="stColumn"]:nth-child(2)

    div[data-testid="stSelectbox"] {

        background:linear-gradient(120deg,#e8f3ff,#fff);

        border-color:#b9d7ff;

    }



    /* Green third column */

    body:has(#ss-ac19-root) [data-testid="stMain"]

    [data-testid="stHorizontalBlock"]

    > [data-testid="stColumn"]:nth-child(3)

    div[data-testid="stSelectbox"] {

        background:linear-gradient(120deg,#e7f9ef,#fff);

        border-color:#b8e8d1;

    }



    /* Pink fourth column */

    body:has(#ss-ac19-root) [data-testid="stMain"]

    [data-testid="stHorizontalBlock"]

    > [data-testid="stColumn"]:nth-child(4)

    div[data-testid="stSelectbox"] {

        background:linear-gradient(120deg,#fff0f7,#fff);

        border-color:#f1c3d7;

    }



    body:has(#ss-ac19-root) [data-testid="stMain"]

    div[data-testid="stTextInput"] {

        border:1.5px solid #ab89ed;

        background:linear-gradient(115deg,#eee4ff,#faf7ff);

    }



    body:has(#ss-ac19-root) [data-testid="stMain"]

    div[data-testid="stTextInput"]

    [data-baseweb="input"],

    body:has(#ss-ac19-root) [data-testid="stMain"]

    div[data-testid="stNumberInput"]

    [data-baseweb="input"] {

        border:1px solid #c8b8ed!important;

        border-radius:11px!important;

        background:#fff!important;

    }



    body:has(#ss-ac19-root) [data-testid="stMain"]

    div[data-testid="stSelectbox"]

    [data-baseweb="select"] > div {

        border:1px solid #c8b7e9!important;

        border-radius:11px!important;

        background:rgba(255,255,255,.96)!important;

        min-height:44px!important;

    }



    body:has(#ss-ac19-root) [data-testid="stMain"]

    div[data-testid="stTextInput"] input,

    body:has(#ss-ac19-root) [data-testid="stMain"]

    div[data-testid="stNumberInput"] input {

        background:#fff!important;

        color:#332466!important;

        font-weight:750!important;

    }



    body:has(#ss-ac19-root) [data-testid="stMain"]

    div[data-testid="stTextInput"] input::placeholder {

        color:#8777a9!important;

        opacity:1!important;

    }



    body:has(#ss-ac19-root) [data-testid="stMain"]

    div[data-testid="stSelectbox"]:focus-within,

    body:has(#ss-ac19-root) [data-testid="stMain"]

    div[data-testid="stTextInput"]:focus-within,

    body:has(#ss-ac19-root) [data-testid="stMain"]

    div[data-testid="stNumberInput"]:focus-within {

        border-color:#8650d9!important;

        box-shadow:0 0 0 3px #8d63de30,

                   0 7px 20px #54349a1a!important;

    }



    body:has(#ss-ac19-root) [data-testid="stMain"]

    div[data-testid="stTextInput"] label p,

    body:has(#ss-ac19-root) [data-testid="stMain"]

    div[data-testid="stSelectbox"] label p,

    body:has(#ss-ac19-root) [data-testid="stMain"]

    div[data-testid="stNumberInput"] label p {

        color:#35216f!important;

        font-weight:850!important;

        font-size:.83rem!important;

    }



    body:has(#ss-ac19-root) [data-testid="stMain"]

    div[data-testid="stCheckbox"] {

        display:inline-flex;

        align-items:center;

        min-height:54px;

        padding:12px 17px!important;

        border:1px solid #cbb4f6!important;

        border-radius:13px!important;

        background:linear-gradient(110deg,#eaddff,#f5efff)!important;

        box-shadow:0 5px 16px #56339014;

    }



    body:has(#ss-ac19-root) [data-testid="stMain"]

    div[data-testid="stCheckbox"] label p {

        font-weight:850!important;

        color:#4b288e!important;

    }



    /* Pagination */

    body:has(#ss-ac19-root) [data-testid="stMain"]

    div[data-testid="stNumberInput"] {

        border:1px solid #b5cbff;

        background:linear-gradient(110deg,#e9f3ff,#f1eaff);

    }



    body:has(#ss-ac19-root) [data-testid="stMain"]

    div[data-testid="stNumberInput"] button {

        color:#6034ad!important;

        background:#e8ddff!important;

        border-radius:6px!important;

    }



    body:has(#ss-ac19-root) [data-testid="stMain"]

    div[data-testid="stNumberInput"] button:hover {

        background:#d8c5ff!important;

    }



    body:has(#ss-ac19-root) [data-testid="stMain"]

    .stButton > button {

        border:1px solid #c1a8f2!important;

        border-radius:11px!important;

        background:linear-gradient(110deg,#eee4ff,#e7f1ff)!important;

        color:#4b2b89!important;

        font-weight:800!important;

    }



    @media(max-width:750px) {

        body:has(#ss-ac19-root) [data-testid="stMain"]

        div[data-testid="stTextInput"],

        body:has(#ss-ac19-root) [data-testid="stMain"]

        div[data-testid="stSelectbox"],

        body:has(#ss-ac19-root) [data-testid="stMain"]

        div[data-testid="stNumberInput"] {

            padding:8px 9px 10px;

        }

    }

    </style>

    """, unsafe_allow_html=True)



    # SS_PATTERN_ACADEMY_V19

    st.markdown("""

    <style>

    /* Academy-only styling. Other pages are untouched. */

    body:has(#ss-ac19-root) [data-testid="stMain"] .ss-customer-header {

        background:linear-gradient(

            112deg,#281650,#5934af 62%,#176ab5

        )!important;

    }

    body:has(#ss-ac19-root) [data-testid="stMain"] .ss-customer-header p,

    body:has(#ss-ac19-root) [data-testid="stMain"] .ss-customer-header h2 {

        color:#fff!important;

        opacity:1!important;

        text-shadow:0 1px 3px #1c10463d;

    }

    body:has(#ss-ac19-root) [data-testid="stMain"] .ss-customer-header .ss-eyebrow {

        color:#e8ddff!important;

    }

    body:has(#ss-ac19-root) [data-testid="stMain"] [data-testid="stWidgetLabel"] p {

        color:#312367!important;

        font-size:.84rem!important;

        font-weight:800!important;

    }

    body:has(#ss-ac19-root) [data-testid="stMain"] div[data-testid="stTextInput"]

    input {

        border-radius:11px!important;

        background:#fff!important;

        color:#263257!important;

        caret-color:#7744df!important;

    }

    body:has(#ss-ac19-root) [data-testid="stMain"] [data-baseweb="input"] {

        border:1px solid #bfa7ee!important;

        border-radius:12px!important;

        background:#fff!important;

    }

    body:has(#ss-ac19-root) [data-testid="stMain"] [data-baseweb="select"]>div {

        border:1px solid #c7b7ed!important;

        background:linear-gradient(110deg,#fff,#f7f3ff)!important;

        border-radius:12px!important;

        min-height:43px!important;

    }

    body:has(#ss-ac19-root) [data-testid="stMain"] [data-baseweb="select"]:focus-within>div {

        box-shadow:0 0 0 2px #966cef42!important;

    }

    body:has(#ss-ac19-root) [data-testid="stMain"] [data-testid="stCheckbox"] {

        background:#f4edff;

        border:1px solid #dfd2f9;

        padding:8px 13px;

        border-radius:11px;

    }

    body:has(#ss-ac19-root) [data-testid="stMain"] [data-testid="stMetric"] {

        border:1px solid #ded7f4;

        border-top:4px solid #8652da;

        border-radius:14px;

        padding:14px 15px;

        background:linear-gradient(115deg,#f3edff,#fff);

        box-shadow:0 6px 18px #3827780d;

        min-height:124px;

    }

    body:has(#ss-ac19-root) [data-testid="stMain"] [data-testid="stMetricValue"] {

        font-size:1.25rem!important;

        font-weight:850!important;

        color:#36226f!important;

        overflow-wrap:anywhere;

    }

    body:has(#ss-ac19-root) [data-testid="stMain"] [data-testid="stMetricLabel"] p {

        font-size:.78rem!important;

    }

    body:has(#ss-ac19-root) [data-testid="stMain"] [data-testid="stHorizontalBlock"]:has(

        [data-testid="stMetric"]

    ) > [data-testid="stColumn"]:nth-child(2)

    [data-testid="stMetric"] {

        border-top-color:#178cc9;

        background:linear-gradient(115deg,#eaf5ff,#fff);

    }

    body:has(#ss-ac19-root) [data-testid="stMain"] [data-testid="stHorizontalBlock"]:has(

        [data-testid="stMetric"]

    ) > [data-testid="stColumn"]:nth-child(3)

    [data-testid="stMetric"] {

        border-top-color:#16a57c;

        background:linear-gradient(115deg,#ebfbf2,#fff);

    }

    body:has(#ss-ac19-root) [data-testid="stMain"] [data-testid="stHorizontalBlock"]:has(

        [data-testid="stMetric"]

    ) > [data-testid="stColumn"]:nth-child(4)

    [data-testid="stMetric"] {

        border-top-color:#df8e4c;

        background:linear-gradient(115deg,#fff4e7,#fff);

    }

    body:has(#ss-ac19-root) [data-testid="stMain"] [data-testid="stAlert"] {

        border-radius:13px;

    }

    body:has(#ss-ac19-root) [data-testid="stMain"] [data-testid="stVerticalBlockBorderWrapper"] {

        border-radius:15px;

    }

    body:has(#ss-ac19-root) [data-testid="stMain"] [data-testid="stToggle"] {

        padding:7px 0;

    }

    .ss-ac19-heading {

        color:#352176!important;

        font-size:1.07rem;

        font-weight:850;

        border-left:4px solid #8752dd;

        padding-left:12px;

        margin:19px 0 12px;

    }

    .ss-ac19-count {

        border:1px solid #ddd2fa;

        border-radius:12px;

        background:linear-gradient(105deg,#f1eaff,#eaf5ff);

        padding:12px 15px;

        margin:13px 0;

        color:#392575;

        font-weight:800;

    }

    .ss-ac19-tablewrap {

        overflow:auto;

        max-height:510px;

        border:1px solid #ded3f7;

        border-radius:15px;

        box-shadow:0 9px 25px #32216e11;

        margin:12px 0 19px;

        background:#fff;

    }

    .ss-ac19-table {

        border-collapse:separate;

        border-spacing:0;

        width:100%;

        min-width:1120px;

        font-size:.78rem;

    }

    .ss-ac19-table th {

        text-align:left;

        position:sticky;

        top:0;

        z-index:2;

        padding:12px 10px;

        white-space:nowrap;

        color:#fff!important;

        font-weight:850;

        background:linear-gradient(105deg,#50319f,#7850d2);

    }

    .ss-ac19-table td {

        padding:10px 10px;

        border-bottom:1px solid #e9e3f4;

        color:#2d3656;

        white-space:nowrap;

    }

    .ss-ac19-table tbody tr:nth-child(even) {

        background:#f3eeff;

    }

    .ss-ac19-table tbody tr:hover {

        background:#e8f4ff;

    }

    .ss-ac19-ticker {

        color:#5b34b0;

        font-weight:850;

    }

    .ss-ac19-pill {

        display:inline-block;

        border-radius:8px;

        padding:4px 8px;

        font-weight:800;

        font-size:.72rem;

    }

    .ss-ac19-green {

        background:#daf8e5;

        color:#087448;

    }

    .ss-ac19-orange {

        background:#fff0d5;

        color:#a35a0a;

    }

    .ss-ac19-red {

        background:#ffe2eb;

        color:#ae315f;

    }

    .ss-ac19-purple {

        background:#eae1ff;

        color:#6335b8;

    }

    .ss-ac19-muted {

        color:#8b94ab;

    }

    .ss-ac19-positive {

        color:#058357;

        font-weight:800;

    }

    .ss-ac19-negative {

        color:#cb4770;

        font-weight:800;

    }

    .ss-ac19-tablefoot {

        font-size:.75rem;

        color:#687692;

        margin:-7px 0 16px;

    }

    body:has(#ss-ac19-root) [data-testid="stMain"] .ss-section {

        background:linear-gradient(105deg,#f2ecff,#edf5ff);

        border:1px solid #dcd3f8;

        border-left:4px solid #8151de;

        border-radius:11px;

        padding:12px 15px;

        color:#33216d;

    }

    @media(max-width:750px) {

        .ss-ac19-table {font-size:.73rem}

        .ss-ac19-heading {font-size:.96rem}

    }

    </style>

    <div id="ss-ac19-root" style="display:none"></div>

    """, unsafe_allow_html=True)



    st.markdown(

        '<div class="ss-ac19-heading">'

        '▣ Thư viện mẫu hình & bộ lọc tìm kiếm'

        '</div>',

        unsafe_allow_html=True

    )



    st.subheader("Pattern Academy – Thư viện mẫu hình lịch sử")



    if not scalar('SELECT COUNT(*) FROM academy_evaluations'):

        st.error('Chưa có dữ liệu D4.')

        st.stop()

    kinds_all=q('SELECT DISTINCT pattern FROM academy_evaluations ORDER BY pattern').pattern.tolist()

    st.markdown('**Tìm ví dụ nến hoặc mẫu hình giá**')

    ac1, ac2 = st.columns([1.5,1])

    academy_query = ac1.text_input('Tìm tên mẫu hình / nến',

         placeholder='Ví dụ: Doji, Harami, Tam giác, Hai đáy...',

         key='academy_pattern_search')

    academy_group = ac2.selectbox('Nhóm kiến thức',

        ['Tất cả','Mẫu hình nến (S7)','Mẫu hình giá (S8)'],

        key='academy_pattern_group')

    kinds = [k for k in kinds_all if (academy_group == 'Tất cả' or nhom_mau_hinh(k)==academy_group) and (not academy_query.strip() or tim_mau_hinh(ten_mau(k)+' '+k,academy_query))]

    active_symbol = st.session_state.active_symbol_d5



    a1, a2, a3, a4 = st.columns(4)



    symbol_options = ["Tất cả"] + symbols

    default_index = (

        symbol_options.index(active_symbol)

        if active_symbol in symbols else 0

    )



    sym = a1.selectbox(

        "Mã cổ phiếu",

        symbol_options,

        index=default_index,

        key="academy_symbol_d5"

    )



    pattern = a2.selectbox(

        "Mẫu hình",

        ["Tất cả"] + kinds,

        format_func=lambda x: (

            "Tất cả" if x == "Tất cả" else ten_mau(x)

        )

    )



    period = a3.selectbox(

        "Thời hạn",

        ["Tất cả"] + list(DURATION.keys()),

        format_func=lambda x: DURATION.get(x, x)

    )



    state = a4.selectbox(

        "Trạng thái",

        ["Tất cả"] + q('SELECT DISTINCT latest_status FROM academy_evaluations WHERE latest_status IS NOT NULL ORDER BY latest_status').latest_status.tolist(),

        format_func=lambda x: (

            "Tất cả" if x == "Tất cả" else ten_trang_thai(x)

        )

    )



    a5, a6 = st.columns(2)



    outcome = a5.selectbox(

        "Kết quả lịch sử",

        list(KET_QUA_NHOM),

        help=("Thành công: đạt tiêu chí D4; Thất bại: chạm điều kiện thất bại D4; "

              "Chưa có kết luận: đang chờ, chưa đủ dữ liệu, không rõ hướng hoặc "

              "mất hiệu lực trước khi đủ điều kiện đánh giá. "

              "Không đồng nhất thất bại của mẫu hình với lỗ giao dịch."),

        key="academy_outcome_group_d5"

    )



    only_examples = a6.checkbox(

        "Chỉ xem ví dụ đại diện",

        value=True

    )



    clauses=['1=1']; params=[]

    if not kinds: clauses.append('0=1')

    else:

        clauses.append('a.pattern IN ('+','.join('?' for _ in kinds)+')'); params.extend(kinds)

    for col,val in [('symbol',sym),('pattern',pattern),('duration_group',period),('latest_status',state)]:

        if val != 'Tất cả': clauses.append('a.'+col+'=?'); params.append(val)

    if outcome in ('Thành công','Thất bại'):

        clauses.append('a.outcome_20=?'); params.append('SUCCESS' if outcome=='Thành công' else 'FAILURE')

    elif outcome != 'Tất cả': clauses.append("COALESCE(a.outcome_20,'') NOT IN ('SUCCESS','FAILURE')")

    if only_examples: clauses.append('a.academy_example=1')

    where=' AND '.join(clauses)

    academy_sort=st.selectbox('Sắp xếp ví dụ',['Mới nhất','Ưu tiên kiểm chứng','Cũ nhất'],key='academy_history_sort')

    total=int(scalar('SELECT COUNT(*) FROM academy_evaluations a WHERE '+where,params))

    st.write(f'**Có {total:,} mẫu hình lịch sử phù hợp.**')

    if not total: st.stop()

    pg=int(st.number_input('Trang kết quả (100 ví dụ/trang)',min_value=1,max_value=max(1,(total+99)//100),value=1,key='academy_sql_page'))

    with closing(sqlite3.connect(DB.resolve().as_uri()+'?mode=ro',uri=True)) as con:

        def priority(status,attrs,start,available):

            return muc_uu_tien_lich_su(dict(latest_status=status,attributes_json=attrs,start_date=start,available_date=available))[0]

        con.create_function('ss_priority',4,priority)

        expr='ss_priority(e.latest_status,e.attributes_json,e.start_date,e.available_date)'

        order={'Mới nhất':'a.available_date DESC,a.symbol','Cũ nhất':'a.available_date ASC,a.symbol','Ưu tiên kiểm chứng':'uu_tien_xem_lai DESC,a.available_date DESC'}[academy_sort]

        a=pd.read_sql_query('SELECT a.*, '+expr+' AS uu_tien_xem_lai FROM academy_evaluations a LEFT JOIN pattern_events e ON e.event_id=a.event_id WHERE '+where+' ORDER BY '+order+',a.event_id LIMIT 100 OFFSET ?',con,params=tuple(params)+(100*(pg-1),))

    a['name_vn']=a.pattern.map(ten_mau)

    a['status_vn']=a.latest_status.map(ten_trang_thai)

    a['outcome_group_vn']=a.outcome_20.map(nhom_ket_qua)

    a=a.reset_index(drop=True)



    if a.empty:

        st.info("Không có ví dụ. Hãy thay đổi bộ lọc.")

        st.stop()



    table = a[[

        "symbol", "name_vn", "duration_sessions",

        "duration_group", "available_date",

        "status_vn", "outcome_group_vn",

        "return_5d_pct", "return_10d_pct",

        "return_20d_pct"

    ]].copy()



    table.insert(2, 'Ưu tiên kiểm chứng', a['uu_tien_xem_lai'].map(

        lambda x: 'Cao' if x >= 65 else ('Trung bình' if x >= 35 else 'Thấp')))

    table["duration_group"] = table.duration_group.map(

        lambda x: DURATION.get(x, x)

    )



    table.columns = [

        "Mã", "Mẫu hình", "Ưu tiên kiểm chứng", "Số phiên",

        "Thời hạn", "Ngày nhận diện",

        "Trạng thái", "Kết quả",

        "Lợi suất 5p (%)",

        "Lợi suất 10p (%)",

        "Lợi suất 20p (%)"

    ]



    # SS_PATTERN_ACADEMY_V19_TABLE

    # Display only. D4 values, sorting, filters and

    # selected-event logic remain unchanged.

    from html import escape as _ac19_esc



    def _ac19_value(value):

        try:

            if pd.isna(value):

                return "—"

        except (TypeError, ValueError):

            pass

        return str(value)



    def _ac19_cell(column, value):

        raw = _ac19_value(value)

        shown = _ac19_esc(raw)



        if column == "Mã":

            return (

                '<span class="ss-ac19-ticker">'

                + shown + '</span>'

            )



        if column in ("Trạng thái", "Kết quả"):

            low = raw.lower()

            if any(x in low for x in (

                "thành công", "xác nhận"

            )):

                color = "ss-ac19-green"

            elif any(x in low for x in (

                "thất bại", "hủy", "vô hiệu"

            )):

                color = "ss-ac19-red"

            elif any(x in low for x in (

                "chưa", "chờ", "yếu"

            )):

                color = "ss-ac19-orange"

            else:

                color = "ss-ac19-purple"



            return (

                '<span class="ss-ac19-pill '

                + color + '">' + shown + '</span>'

            )



        if column.startswith("Lợi suất"):

            try:

                f = float(value)

                if f != f:

                    raise ValueError("NaN")

                color = (

                    "ss-ac19-positive" if f > 0

                    else "ss-ac19-negative" if f < 0

                    else ""

                )

                return (

                    '<span class="' + color + '">'

                    + f"{f:+.2f}%"

                    + '</span>'

                )

            except (ValueError, TypeError):

                return '<span class="ss-ac19-muted">—</span>'



        return shown



    _ac19_headers = "".join(

        "<th>" + _ac19_esc(str(col)) + "</th>"

        for col in table.columns

    )



    _ac19_body = ""

    for _ac19_record in table.head(100).to_dict("records"):

        _ac19_cells = "".join(

            "<td>" + _ac19_cell(col, _ac19_record.get(col)) + "</td>"

            for col in table.columns

        )

        _ac19_body += "<tr>" + _ac19_cells + "</tr>"



    st.markdown(

        '<div class="ss-ac19-count">'

        '◈ Có ' + f"{len(a):,}"

        + ' mẫu hình lịch sử phù hợp'

        '</div>',

        unsafe_allow_html=True

    )



    st.markdown(

        '<div class="ss-ac19-tablewrap">'

        '<table class="ss-ac19-table">'

        '<thead><tr>' + _ac19_headers + '</tr></thead>'

        '<tbody>' + _ac19_body + '</tbody>'

        '</table></div>',

        unsafe_allow_html=True

    )



    st.markdown(

        '<div class="ss-ac19-tablefoot">'

        'Hiển thị tối đa 100 kết quả đầu tiên theo bộ lọc và '

        'thứ tự đang chọn. Ô chọn mẫu hình phía dưới vẫn '

        'truy cập đầy đủ các kết quả phù hợp.'

        '</div>',

        unsafe_allow_html=True

    )





    active_id = (st.session_state.active_event_d5 or {}).get('event_id')

    selected_default = 0

    if active_id in set(a.event_id):

        selected_default = a.index[a.event_id == active_id][0]

    selected_index = st.selectbox(

        "Chọn một mẫu hình để xem biểu đồ",

        list(range(len(a))),

        index=int(selected_default),

        format_func=lambda i: (

            f"{a.at[i, 'symbol']} · "

            f"{a.at[i, 'name_vn']} · "

            f"{a.at[i, 'available_date']} · "

            f"{a.at[i, 'outcome_group_vn']}"

        )

    )



    selected = a.iloc[selected_index].to_dict()



    matched = q("SELECT * FROM pattern_events WHERE event_id=?",(selected["event_id"],))



    if not matched.empty:

        chart_event = matched.iloc[0].to_dict()

    else:

        chart_event = selected



    st.subheader(

        f"{selected['symbol']} – {ten_mau(selected['pattern'])}"

    )



    st.subheader("Giải thích và kết quả")



    b1, b2, b3, b4 = st.columns(4)



    b1.metric(

        "Thời gian hình thành",

        f"{int(selected['duration_sessions'])} phiên"

    )

    b2.metric(

        "Trạng thái",

        ten_trang_thai(selected["latest_status"])

    )

    b3.metric(

        "Kết quả",

        ten_ket_qua(selected["outcome_20"])

    )



    r20 = selected.get("return_20d_pct")

    b4.metric(

        "Lợi suất theo hướng sau 20 phiên",

        f"{r20:.2f}%" if pd.notna(r20) else "Chưa có"

    )



    # SS_ACADEMY_DETAILS_V193

    from html import escape as _ac193_esc



    _ac193_outcome = ten_ket_qua(

        selected["outcome_20"]

    )



    _ac193_available = _ac193_esc(

        str(selected.get("available_date") or "—")

    )



    _ac193_status_date = _ac193_esc(

        str(selected.get("status_date") or "—")

    )



    _ac193_note = chart_event.get("note")



    if (

        _ac193_note is not None

        and pd.notna(_ac193_note)

        and str(_ac193_note).strip()

    ):

        _ac193_note_html = (

            '<div class="ac193-insight">'

            '<div class="ac193-insight-title">'

            '◈ Nhận xét cấu trúc mẫu hình'

            '</div>'

            + _ac193_esc(str(_ac193_note))

            + '</div>'

        )

    else:

        _ac193_note_html = ""



    st.markdown("""

    <style>

    /* SS Academy V19.3: compact explanation */

    .ac193-panel {

        border:1px solid #dad1f6;

        border-radius:17px;

        padding:18px 20px;

        margin:13px 0 22px;

        background:linear-gradient(115deg,#fff,#f7f4ff);

        box-shadow:0 8px 24px rgba(44,31,111,.07);

    }

    .ac193-title {

        font-size:1.05rem;

        color:#362378!important;

        font-weight:850;

        margin-bottom:13px;

    }

    .ac193-dates {

        display:grid;

        grid-template-columns:repeat(2,minmax(0,1fr));

        gap:12px;

    }

    .ac193-date {

        padding:12px 15px;

        border:1px solid #d9ccfb;

        background:#f0eaff;

        border-radius:12px;

    }

    .ac193-date:nth-child(2) {

        background:#eaf4ff;

        border-color:#c4dcff;

    }

    .ac193-label {

        font-size:.74rem;

        color:#596382;

        font-weight:750;

        margin-bottom:5px;

    }

    .ac193-value {

        font-size:1.02rem;

        font-weight:850;

        color:#392579!important;

    }

    .ac193-date:nth-child(2) .ac193-value {

        color:#176caf!important;

    }

    .ac193-insight {

        background:linear-gradient(110deg,#eaf4ff,#f4f8ff);

        border:1px solid #c8dcfa;

        border-left:4px solid #398be6;

        color:#2c436a;

        border-radius:11px;

        padding:12px 15px;

        margin-top:12px;

        font-size:.85rem;

        line-height:1.65;

    }

    .ac193-insight-title {

        color:#225caa;

        font-weight:850;

        margin-bottom:5px;

    }

    .ac193-foot {

        border-top:1px solid #e2dcf3;

        margin-top:13px;

        padding-top:11px;

        color:#65708a;

        font-size:.78rem;

        line-height:1.65;

    }

    .ac193-foot strong {

        color:#423180;

    }

    @media(max-width:600px) {

        .ac193-dates {grid-template-columns:1fr}

        .ac193-panel {padding:14px}

    }

    </style>

    """, unsafe_allow_html=True)



    _ac193_html = (

        '<div class="ac193-panel">'

        '<div class="ac193-title">'

        '▣ Thông tin & diễn giải mẫu hình'

        '</div>'

        '<div class="ac193-dates">'

        '<div class="ac193-date">'

        '<div class="ac193-label">'

        '◷ Ngày có thể nhận diện'

        '</div>'

        '<div class="ac193-value">'

        + _ac193_available

        + '</div></div>'

        '<div class="ac193-date">'

        '<div class="ac193-label">'

        '◷ Ngày cập nhật trạng thái'

        '</div>'

        '<div class="ac193-value">'

        + _ac193_status_date

        + '</div></div></div>'

        + _ac193_note_html

        + '<div class="ac193-foot">'

        '<strong>Kết quả gốc:</strong> '

        + _ac193_esc(str(_ac193_outcome))

        + '. Kết quả được đánh giá từ dữ liệu lịch sử '

        'sau thời điểm tín hiệu có thể biết, với ngưỡng '

        'nghiên cứu ±3%. Đây không phải khuyến nghị '

        'giao dịch hay cam kết sinh lời. '

        'Giá chưa xác minh điều chỉnh cổ tức, chia tách; '

        'lợi suất chưa tính phí và trượt giá.'

        '</div></div>'

    )



    st.markdown(

        _ac193_html,

        unsafe_allow_html=True

    )



    st.markdown('<div class="ss-section">Biểu đồ kiểm chứng lịch sử</div>', unsafe_allow_html=True)

    with st.container(border=True):

        st.caption('Biểu đồ mặc định tập trung vào giai đoạn hình thành mẫu hình. Nét/điểm cấu trúc chỉ lấy từ sự kiện D3.')

        academy_wide = st.toggle('Xem bối cảnh rộng hơn', key='academy_chart_wide')

        ve_bieu_do(

            selected["symbol"],

            event=chart_event,

            history_mode=True,

            history_wide=academy_wide

        )



    st.button(

        "Quay lại Smart Radar",

        on_click=chuyen_trang,

        args=("Smart Radar",)

    )





# =========================

# 7. TRADE LAB - DAY 7

# =========================



elif page == "Trade Lab":

    



    



    



    st.markdown(textwrap.dedent("""

    <div class="tl-note">

        

    </div>

    """), unsafe_allow_html=True)



    @st.cache_data(show_spinner=False, max_entries=4, ttl=120)

    def tai_trade_lab_d7(mtime):

        with sqlite3.connect(

            DB.resolve().as_uri() + '?mode=ro', uri=True

        ) as con:

            exists = con.execute(

                "SELECT 1 FROM sqlite_master WHERE type='table' "

                "AND name='trade_lab_day7'"

            ).fetchone()

            return (

                pd.read_sql_query("SELECT * FROM trade_lab_day7", con)

                if exists else pd.DataFrame()

            )



    try:

        trades_d7 = tai_trade_lab_d7(DB.stat().st_mtime_ns)

    except Exception as exc:

        st.error(f"Lỗi đọc dữ liệu Trade Lab: {exc}")

        st.stop()



    if trades_d7.empty:

        st.info("Chưa có kết quả D7 để phân tích.")

        st.stop()



    if trades_d7['exit_date'].max() > latest:

        st.error("Phát hiện ngày thoát lệnh sau ngày dữ liệu cuối.")

        st.stop()



    st.caption(

        f"📅 Dữ liệu lịch sử: {trades_d7['entry_date'].min()} "

        f"→ {trades_d7['exit_date'].max()} "

        " · Dữ liệu cuối phiên, không phải thời gian thực."

    )



    st.markdown("### ⚙️ Thiết lập kiểm thử")



    options_trade = [

        "1 · Toàn bộ giao dịch D7 đã lưu",

        "2 · Kiểm tra đồng thuận mẫu hình + D6",

        "3 · Chỉ mẫu hình giá + D6"

    ]



    f1, f2, f3 = st.columns([1.6, 1, 1])



    mode = f1.radio(

        "Cách đánh giá",

        options_trade,

        index=1,

        help=(

            "D7 hiện chỉ lưu các giao dịch đã vượt điều kiện D6. "

            "Vì vậy cách 1 không phải tập đối chứng độc lập chưa lọc."

        ),

        key="tl_mode_new"

    )



    symbol_d7 = f2.selectbox(

        "Cổ phiếu",

        ["Tất cả"] + sorted(trades_d7.symbol.dropna().unique().tolist()),

        key="tl_symbol_new"

    )



    direction_d7 = f3.selectbox(

        "Hướng giả lập",

        ["Tất cả", "UP", "DOWN"],

        format_func=lambda v: {

            "Tất cả": "Tất cả",

            "UP": "MUA giả lập",

            "DOWN": "BÁN giả lập"

        }[v],

        key="tl_direction_new"

    )



    pattern_d7 = st.selectbox(

        "Loại mẫu hình",

        ["Tất cả"] + sorted(trades_d7.pattern.dropna().unique().tolist()),

        format_func=lambda v: ten_mau(v) if v != "Tất cả" else v,

        key="tl_pattern_new"

    )



    date_min = pd.to_datetime(trades_d7["entry_date"]).min().date()

    date_max = pd.to_datetime(trades_d7["entry_date"]).max().date()



    date_range = st.date_input(

        "Giai đoạn vào lệnh",

        value=(date_min, date_max),

        min_value=date_min,

        max_value=date_max,

        key="tl_date_range_new"

    )



    if mode == options_trade[0]:

        st.info(

            "Cách 1 – Hiển thị toàn bộ giao dịch đã được lưu trong D7. "

            "Đây không phải nhóm tín hiệu chưa qua D6."

        )

    elif mode == options_trade[1]:

        st.info(

            "Cách 2 – Kiểm tra các giao dịch có quyết định D6 "

            "đồng thuận với hướng mẫu hình."

        )

    else:

        st.info(

            "Cách 3 – Chỉ giữ các mẫu hình giá nhiều phiên, "

            "loại bỏ các mẫu hình nến đơn lẻ."

        )



    d7 = trades_d7.copy()



    d7["net_return_pct"] = pd.to_numeric(

        d7["net_return_pct"], errors="coerce"

    )

    d7["r_multiple"] = pd.to_numeric(

        d7["r_multiple"], errors="coerce"

    )

    d7["_entry_dt"] = pd.to_datetime(

        d7["entry_date"], errors="coerce"

    )



    if mode in options_trade[1:]:

        d7 = d7[

            (

                (d7.direction == "UP")

                & (d7.historical_d6_decision == "MUA")

            )

            |

            (

                (d7.direction == "DOWN")

                & (d7.historical_d6_decision == "BAN")

            )

        ]



    if mode == options_trade[2]:

        d7 = d7[

            ~d7.pattern.astype(str).isin(CANDLE_CODES)

        ]



    if symbol_d7 != "Tất cả":

        d7 = d7[d7.symbol == symbol_d7]



    if direction_d7 != "Tất cả":

        d7 = d7[d7.direction == direction_d7]



    if pattern_d7 != "Tất cả":

        d7 = d7[d7.pattern == pattern_d7]



    if isinstance(date_range, tuple) and len(date_range) == 2:

        d7 = d7[

            d7["_entry_dt"].dt.date.between(

                date_range[0], date_range[1]

            )

        ]



    d7 = d7.dropna(subset=["net_return_pct"]).copy()



    if d7.empty:

        st.warning("Không có giao dịch phù hợp với bộ lọc hiện tại.")

        st.stop()



    st.divider()

    st.markdown("### 📊 Kết quả tổng quan")



    wins = int((d7.net_return_pct > 0).sum())

    losses = len(d7) - wins



    positive = d7.loc[

        d7.net_return_pct > 0, "net_return_pct"

    ].sum()



    negative = -d7.loc[

        d7.net_return_pct < 0, "net_return_pct"

    ].sum()



    profit_factor = positive / negative if negative > 0 else None

    win_rate = 100 * wins / len(d7)

    avg_net = d7.net_return_pct.mean()

    avg_r = d7.r_multiple.mean()



    st.caption(

        f"Đang phân tích {len(d7):,} / "

        f"{len(trades_d7):,} giao dịch D7 đã lưu."

    )



    k1, k2, k3, k4, k5 = st.columns(5)



    



    k1.metric("Số giao dịch", f"{len(d7):,}")

    k2.metric("Tỷ lệ thắng", f"{win_rate:.2f}%")

    k3.metric("Lợi suất TB/giao dịch", f"{avg_net:.2f}%")

    k4.metric(

        "Lãi/lỗ theo R",

        f"{avg_r:.2f}R" if pd.notna(avg_r) else "N/A"

    )

    k5.metric(

        "Profit Factor",

        f"{profit_factor:.2f}" if profit_factor is not None else "N/A"

    )



    st.caption(

        "Lợi suất từng giao dịch sau chi phí mô hình. "

        "Không phải lợi nhuận danh mục cộng dồn."

    )



    st.divider()

    st.markdown("### 📈 Phân tích hiệu quả")



    left, middle, right = st.columns([1.25, 1, 1])



    with left:

        st.markdown("**Đường cong kết quả giao dịch**")



        eq = d7.sort_values(

            ["exit_date", "symbol"]

        ).copy()



        eq["CumNet"] = eq["net_return_pct"].cumsum()



        fig_eq = go.Figure()

        fig_eq.add_trace(go.Scatter(

            x=list(range(1, len(eq) + 1)),

            y=eq["CumNet"],

            mode="lines",

            fill="tozeroy",

            line=dict(color="#7541d8", width=2.5),

            name="Cộng dồn"

        ))



        fig_eq.update_layout(

            height=310,

            template="plotly_white",

            margin=dict(l=10, r=10, t=20, b=10),

            xaxis_title="Thứ tự giao dịch",

            yaxis_title="Tổng lợi suất cộng dồn (%)",

            showlegend=False

        )



        st.plotly_chart(

            fig_eq, use_container_width=True,

            config={"displaylogo": False}

        )



    with middle:

        st.markdown("**Hiệu quả theo tuần**")



        phase = d7.copy()

        phase["_week"] = (

            phase["_entry_dt"].dt.to_period("W").astype(str)

        )



        phase_group = phase.groupby("_week").agg(

            so_gd=("net_return_pct", "size"),

            avg_net=("net_return_pct", "mean")

        ).reset_index()



        fig_phase = go.Figure()

        fig_phase.add_trace(go.Bar(

            x=phase_group["_week"],

            y=phase_group["avg_net"],

            text=phase_group["avg_net"].round(2),

            textposition="outside",

            marker_color="#8950d8"

        ))



        fig_phase.update_layout(

            height=310,

            template="plotly_white",

            margin=dict(l=10, r=10, t=20, b=10),

            xaxis_title="Tuần vào lệnh",

            yaxis_title="Lợi suất TB (%)"

        )



        st.plotly_chart(

            fig_phase, use_container_width=True,

            config={"displaylogo": False}

        )



    with right:

        st.markdown("**Tỷ trọng thắng / thua**")



        fig_pie = go.Figure(go.Pie(

            labels=["Thắng", "Không thắng"],

            values=[wins, losses],

            hole=0.65,

            textinfo="label+percent",

            marker=dict(

                colors=["#27a879", "#e47a88"],

                line=dict(color="white", width=3)

            )

        ))



        fig_pie.update_layout(

            height=310,

            template="plotly_white",

            margin=dict(l=5, r=5, t=20, b=5),

            showlegend=False,

            annotations=[dict(

                text=f"<b>{len(d7):,}</b><br>giao dịch",

                x=0.5, y=0.5,

                font_size=17,

                showarrow=False

            )]

        )



        st.plotly_chart(

            fig_pie, use_container_width=True,

            config={"displaylogo": False}

        )



    st.caption(

        "Đường cong trên là tổng lợi suất các giao dịch theo thứ tự thoát lệnh, "

        "không phải equity curve của danh mục có quản lý vốn. "

        "Các giao dịch có thể chồng lấn."

    )



    st.divider()

    st.markdown("### 🧩 Phân tích theo mẫu hình")



    pattern_rows = []



    for pat, grp in d7.groupby("pattern", dropna=False):

        pos = grp.loc[

            grp.net_return_pct > 0, "net_return_pct"

        ].sum()



        neg = -grp.loc[

            grp.net_return_pct < 0, "net_return_pct"

        ].sum()



        pf = pos / neg if neg > 0 else None



        pattern_rows.append({

            "Mẫu hình": ten_mau(pat) if pd.notna(pat) else "Khác",

            "Số GD": len(grp),

            "Thắng (%)": round(

                100 * (grp.net_return_pct > 0).mean(), 2

            ),

            "Net TB (%)": round(

                grp.net_return_pct.mean(), 3

            ),

            "R TB": round(grp.r_multiple.mean(), 3),

            "Profit Factor": round(pf, 3) if pf is not None else None

        })



    pattern_table = pd.DataFrame(pattern_rows).sort_values(

        "Số GD", ascending=False

    )



    top_patterns = pattern_table.head(5)



    pattern_cols = st.columns(max(1, len(top_patterns)))



    for col, (_, row) in zip(

        pattern_cols, top_patterns.iterrows()

    ):

        with col:

            with st.container(border=True):

                st.markdown(f"**{row['Mẫu hình']}**")

                st.metric("Tỷ lệ thắng", f"{row['Thắng (%)']:.1f}%")

                st.metric("Net TB", f"{row['Net TB (%)']:.2f}%")

                st.caption(f"{int(row['Số GD'])} giao dịch")



    st.dataframe(

        pattern_table,

        hide_index=True,

        use_container_width=True

    )



    st.divider()

    st.markdown("### 💡 Nhận định nhanh")



    most_common = pattern_table.iloc[0]



    eligible = pattern_table[

        pattern_table["Số GD"] >= 10

    ]



    st.info(

        f"• Mẫu hình có số giao dịch nhiều nhất: "

        f"{most_common['Mẫu hình']} "

        f"({int(most_common['Số GD'])} giao dịch).\n\n"

        f"• Tỷ lệ thắng chung: {win_rate:.2f}%.\n\n"

        f"• Lợi suất trung bình: {avg_net:.3f}%/giao dịch.\n\n"

        + (

            f"• Trong nhóm có ít nhất 10 giao dịch, "

            f"{eligible.sort_values('Net TB (%)', ascending=False).iloc[0]['Mẫu hình']} "

            "có lợi suất trung bình cao nhất. "

            "Đây chỉ là thống kê mô tả, không phải khuyến nghị chọn chiến lược."

            if not eligible.empty else

            "• Chưa có đủ mẫu hình đạt tối thiểu 10 giao dịch để so sánh."

        )

    )



    st.warning(

        "Không chọn quy tắc chỉ vì backtest có lãi cao nhất. "

        "Cần tiếp tục kiểm tra look-ahead bias, kiểm thử ngoài mẫu, "

        "điều chỉnh giá, phí, trượt giá và giới hạn vốn. "

        "Chưa xem đây là chiến lược đã được xác nhận."

    )



    st.divider()

    st.markdown("### 📋 Nhật ký giao dịch giả lập")



    search_symbol = st.text_input(

        "Tìm mã cổ phiếu",

        placeholder="Ví dụ: HPG, FPT, SSI...",

        key="tl_journal_search"

    ).strip().upper()



    view = d7.sort_values(

        ["confirmed_date", "symbol"],

        ascending=[False, True]

    ).copy()



    view["Mẫu hình"] = view.pattern.map(ten_mau)

    view["Loại"] = view.direction.map({

        "UP": "MUA giả lập",

        "DOWN": "BÁN giả lập"

    })



    view["Kết quả"] = view.exit_reason.map({

        "TARGET": "Chạm Target",

        "TARGET_GAP": "Gap qua Target",

        "STOP": "Chạm Stop",

        "STOP_GAP": "Gap qua Stop",

        "STOP_FIRST": "Cùng nến: ưu tiên Stop",

        "TIME_EXIT": "Thoát hết thời hạn"

    })



    journal = view.copy()



    if search_symbol:

        journal = journal[

            journal.symbol.astype(str).str.upper().str.contains(

                search_symbol, na=False

            )

        ]



    st.caption(f"{len(journal):,} giao dịch phù hợp.")



    journal_display = journal[[

        "symbol", "Mẫu hình", "Loại",

        "confirmed_date", "entry_date", "exit_date",

        "entry_price", "stop_price", "target_price",

        "exit_price", "Kết quả",

        "net_return_pct", "r_multiple",

        "historical_d6_decision"

    ]].rename(columns={

        "symbol": "Mã",

        "confirmed_date": "Ngày xác nhận",

        "entry_date": "Vào lệnh",

        "exit_date": "Thoát lệnh",

        "entry_price": "Entry",

        "stop_price": "Stop",

        "target_price": "Target",

        "exit_price": "Exit",

        "net_return_pct": "Lợi suất ròng (%)",

        "r_multiple": "R",

        "historical_d6_decision": "Đánh giá D6"

    })



    st.dataframe(

        journal_display,

        hide_index=True,

        use_container_width=True,

        height=430

    )



    st.download_button(

        "⬇ Xuất CSV giao dịch",

        journal.to_csv(index=False).encode("utf-8-sig"),

        file_name="smartsignal_trade_lab.csv",

        mime="text/csv",

        key="tl_download_new"

    )



    st.divider()



    with st.expander("🔎 Xem chi tiết một giao dịch", expanded=False):

        options = view.to_dict("records")



        idx = st.selectbox(

            "Chọn giao dịch",

            list(range(len(options))),

            format_func=lambda i: (

                f"{options[i]['symbol']} · "

                f"{ten_mau(options[i]['pattern'])} · "

                f"{options[i]['confirmed_date']}"

            ),

            key="tl_review_trade"

        )



        selected_d7 = options[idx]



        eventmatch = q(

            "SELECT * FROM pattern_events WHERE event_id=?",

            (selected_d7["event_id"],)

        )



        if not eventmatch.empty:

            e7 = eventmatch.iloc[0].to_dict()

            e7["available_date"] = selected_d7["confirmed_date"]

            e7["status_date"] = selected_d7["confirmed_date"]



            ve_bieu_do(

                selected_d7["symbol"],

                event=e7,

                history_mode=True

            )

        else:

            st.warning(

                "Không tìm được sự kiện mẫu hình gốc để vẽ."

            )



        fig7 = go.Figure()



        fig7.add_trace(go.Scatter(

            x=[

                selected_d7["entry_date"],

                selected_d7["exit_date"]

            ],

            y=[

                selected_d7["entry_price"],

                selected_d7["exit_price"]

            ],

            mode="markers+lines",

            name="Entry → Exit"

        ))



        fig7.add_hline(

            y=selected_d7["stop_price"],

            line_dash="dash",

            annotation_text="Stop"

        )



        fig7.add_hline(

            y=selected_d7["target_price"],

            line_dash="dash",

            annotation_text="Target"

        )



        fig7.update_layout(

            height=300,

            template="plotly_white",

            title="Entry / Stop / Target / Exit",

            xaxis_title="Ngày",

            yaxis_title="Giá"

        )



        st.plotly_chart(

            fig7, use_container_width=True

        )



        st.caption(

            f"Xác nhận: {selected_d7['confirmed_date']} · "

            f"Vào lệnh: {selected_d7['entry_date']} · "

            f"Thoát lệnh: {selected_d7['exit_date']} · "

            f"Số phiên giữ: {selected_d7['holding_sessions']}."

        )



    with st.expander("🧮 Trade Planner – Ước tính Risk/Reward"):

        st.caption(

            "Công cụ tính độc lập, không phát sinh lệnh "

            "hoặc ghi dữ liệu vào database."

        )



        p1, p2, p3, p4 = st.columns(4)



        plan_side = p1.selectbox(

            "Hướng giao dịch",

            ["MUA", "BÁN giả lập"],

            key="tl_plan_side"

        )



        plan_entry = p2.number_input(

            "Entry",

            min_value=0.01,

            value=float(selected_d7["entry_price"]),

            step=0.1,

            key="tl_plan_entry"

        )



        plan_stop = p3.number_input(

            "Stop-loss",

            min_value=0.01,

            value=float(selected_d7["stop_price"]),

            step=0.1,

            key="tl_plan_stop"

        )



        plan_target = p4.number_input(

            "Take-profit",

            min_value=0.01,

            value=float(selected_d7["target_price"]),

            step=0.1,

            key="tl_plan_target"

        )



        risk = (

            plan_entry - plan_stop

            if plan_side == "MUA"

            else plan_stop - plan_entry

        )



        reward = (

            plan_target - plan_entry

            if plan_side == "MUA"

            else plan_entry - plan_target

        )



        if risk <= 0 or reward <= 0:

            st.warning(

                "Vị trí Stop/Target chưa hợp lệ với hướng giao dịch."

            )

        else:

            st.metric(

                "Risk / Reward",

                f"1 : {reward / risk:.2f}"

            )



            st.write(

                f"Rủi ro mỗi đơn vị: **{risk:.3f}** "

                f"· Lợi nhuận mục tiêu: **{reward:.3f}**"

            )



    st.caption(

        "SMARTSIGNAL · TRADE LAB · Công cụ nghiên cứu và học tập, "

        "không phải khuyến nghị đầu tư."

    )





elif page == 'Kịch bản giá':

    render_scenarios(DB, events=SymbolEvents())



elif page == 'Giao dịch ảo':

    render_paper(DB)



elif page == 'Hướng dẫn':

    st.markdown('<div class="ss-guide-head"><h2>SmartSignal giúp bạn làm gì?</h2><p>Một công cụ giúp người mới quan sát cổ phiếu qua biểu đồ, nhận diện mẫu hình, hiểu các dấu hiệu kỹ thuật và xem lại hiệu quả mô phỏng trong quá khứ. Bạn không cần biết D1–D8 để sử dụng.</p></div>', unsafe_allow_html=True)

    st.markdown('<div class="ss-section">Bắt đầu trong 3 bước</div>', unsafe_allow_html=True)

    h1, h2, h3 = st.columns(3)

    for col, n, title, body in [

        (h1, '01', 'Tìm dấu hiệu đáng chú ý', 'Vào Smart Radar. Chọn một mã cổ phiếu hoặc lọc các dấu hiệu đang hình thành, chờ xác nhận và vừa xác nhận.'),

        (h2, '02', 'Xem bằng mắt trên biểu đồ', 'Vào Chart Analyzer. Chọn Tín hiệu hiện tại để kiểm tra các nến, xu hướng và những mẫu hình hỗ trợ nhau.'),

        (h3, '03', 'Hiểu ý nghĩa, rồi tự đánh giá', 'Đọc giải thích mẫu hình và lý do hệ thống chấm điểm. Nếu cần, xem lại các ví dụ và kết quả mô phỏng lịch sử.')

    ]:

        with col:

            with st.container(border=True):

                st.markdown(f'<div class="ss-step">BƯỚC {n}</div><div class="ss-guide-card-title">{title}</div><div class="ss-guide-card-body">{body}</div>', unsafe_allow_html=True)

    st.button('Mở thư viện kiến thức 32 mẫu hình →', key='help_to_library', on_click=chuyen_trang, args=('Thư viện kiến thức',))

    st.markdown('<div class="ss-section">Bốn chức năng — mỗi chức năng trả lời một câu hỏi</div>', unsafe_allow_html=True)

    for n, name, question, detail in [

        ('1', 'Smart Radar', '“Hôm nay có dấu hiệu nào đáng xem?”', 'Bộ lọc các sự kiện mẫu hình của các cổ phiếu đang theo dõi. Một cổ phiếu có thể có nhiều dòng vì xuất hiện nhiều mẫu hình. Chỉ là danh sách theo dõi, không phải danh sách cổ phiếu nên mua.'),

        ('2', 'Chart Analyzer', '“Dấu hiệu đó có thực sự hiện trên biểu đồ không?”', 'Có hai chế độ: **Tín hiệu hiện tại** để kiểm tra những mẫu hình gần đây; **Lịch sử mẫu hình** để chọn lại một ngày trong quá khứ và hiểu đặc điểm của mẫu hình tại thời điểm đó. Mẫu hình hỗ trợ nhau được thể hiện trong phần giải thích đồng thuận.'),

        ('3', 'Pattern Academy', '“Doji, Sao Mai, Hai đáy nghĩa là gì?”', 'Thư viện giải thích cách hình thành, tâm lý mua/bán, điều kiện xác nhận và ví dụ đã từng xảy ra. Dành cho người mới học phân tích kỹ thuật.'),

        ('4', 'Trade Lab', '“Lọc thêm chỉ báo thay vì giao dịch từng cây nến có khác gì?”', 'So sánh ba mức: chỉ xác nhận mẫu hình, lọc thêm nhiều yếu tố kỹ thuật, và chỉ giữ mẫu hình giá nhiều phiên cùng bộ lọc kỹ thuật. Đây là mô phỏng lịch sử, không đặt lệnh thật.'),

    ]:

        with st.expander(f'{n}. {name} — {question}', expanded=(n == '1')):

            st.write(detail)

            st.button(f'Mở {name} →', key=f'customer_help_{n}', on_click=chuyen_trang, args=(name,))

    st.markdown('<div class="ss-section">Ví dụ dễ hiểu: nếu thấy nến Doji và mẫu hình Hai đáy?</div>', unsafe_allow_html=True)

    with st.container(border=True):

        st.markdown('**Doji** là nến có giá mở cửa và đóng cửa gần bằng nhau. Nó thường thể hiện sự **lưỡng lự giữa bên mua và bên bán**, chứ bản thân không nói chắc giá sẽ tăng hay giảm.')

        st.markdown('**Hai đáy** là cấu trúc giá tạo hai vùng đáy gần nhau. Nó có thể gợi ý sức bán đang yếu đi, nhưng thường cần giá vượt đường **neckline** và các điều kiện xác nhận khác trước khi gọi là mẫu hình đã xác nhận.')

        st.markdown('**Khi cả hai cùng xuất hiện:** xem chúng có thực sự hỗ trợ cùng một kịch bản không, có trùng lặp bằng chứng không, và mẫu hình nào còn cần xác nhận. SmartSignal có phần đánh giá **đồng thuận mẫu hình**, nhưng không cộng điểm vô điều kiện hay tự biến thành lệnh MUA.')

        st.button('Mở biểu đồ để xem cách đọc →', key='help_example_chart', on_click=chuyen_trang, args=('Chart Analyzer',))

    st.markdown('<div class="ss-section">Hiểu kết quả trong 1 phút</div>', unsafe_allow_html=True)

    with st.container(border=True):

        l, r = st.columns(2)

        with l:

            st.markdown('**Đang hình thành:** mẫu hình còn đang xuất hiện, chưa hoàn tất.')

            st.markdown('**Chờ xác nhận:** hình dạng bước đầu đã có, còn thiếu điều kiện xác nhận.')

            st.markdown('**Đã xác nhận:** thỏa điều kiện nhận diện của thuật toán, không bảo đảm giá đi đúng kỳ vọng.')

            st.markdown('**Mất hiệu lực:** giá hoặc cấu trúc đã vi phạm điều kiện mẫu hình.')

        with r:

            st.markdown('**Điểm tăng / giảm:** điểm quy tắc tổng hợp các yếu tố kỹ thuật, **không phải % xác suất thắng**.')

            st.markdown('**MUA / BÁN / CHỜ:** kết quả phân loại của mô hình, **không phải khuyến nghị đặt lệnh**.')

            st.markdown('**Đồng thuận:** nhiều mẫu hình gần nhau hỗ trợ cùng hướng, có kiểm soát bằng chứng trùng lặp.')

            st.markdown('**Mâu thuẫn:** các mẫu hình phát tín hiệu ngược hướng; cần cẩn trọng khi diễn giải.')

    st.markdown('<div class="ss-section">Câu hỏi thường gặp</div>', unsafe_allow_html=True)

    with st.expander('Tôi chưa biết gì về cổ phiếu, nên bắt đầu ở đâu?'):

        st.write('Vào **Pattern Academy** học Doji và các mẫu hình cơ bản; sau đó mở **Smart Radar** tìm một mã, chuyển sang **Chart Analyzer** để xem nến thực tế. Đừng bắt đầu bằng cách xem điểm MUA/BÁN rồi quyết định giao dịch.')

    with st.expander('Một mã có nhiều mẫu hình cùng lúc thì chọn cái nào?'):

        st.write('Không nhất thiết phải chọn một. Mở **Chart Analyzer → Tín hiệu hiện tại**, chọn mã và sự kiện chính. Hệ thống hiển thị các mẫu hình hỗ trợ hoặc mâu thuẫn trong phần đồng thuận, đồng thời vẫn giữ tình trạng xác nhận riêng của từng mẫu hình.')

    with st.expander('Tín hiệu hiện tại có phải dữ liệu thời gian thực không?'):

        st.write('Không. Hệ thống hiện phân tích **nến ngày sau khi kết thúc phiên**, và chỉ cập nhật khi dữ liệu SSI được đồng bộ thành công. Ngày dữ liệu mới nhất được hiển thị ở đầu trang.')

    with st.expander('Vì sao mẫu hình đã xác nhận mà kết luận vẫn CHỜ?'):

        st.write('Vì đánh giá còn xem xu hướng EMA, RSI, MACD, khối lượng, phân kỳ và mức độ đồng thuận; mẫu hình đã xác nhận không đồng nghĩa các tiêu chí khác cũng đạt.')

    with st.expander('SmartSignal có giao dịch thay tôi hay đảm bảo lợi nhuận không?'):

        st.write('Không. SmartSignal chỉ hỗ trợ nghiên cứu và mô phỏng. Việc xác nhận một mẫu hình hay lợi suất backtest không bảo đảm kết quả đầu tư thực tế.')

    with st.expander('Thiết lập kỹ thuật / Đồng bộ dữ liệu (dành cho người vận hành)', expanded=False):

        st.markdown('**Hệ thống hoạt động thế nào?** Kết nối SSI tải dữ liệu nến ngày → tính chỉ báo → nhận diện mẫu hình → đánh giá ví dụ lịch sử → lọc các tín hiệu đang quan sát → chấm điểm → mô phỏng → kiểm toán. Các bước này được gọi nội bộ là D1–D8, khách hàng không cần thao tác từng bước.')

        st.markdown('**Tự động cập nhật:** Windows Task Scheduler đã được cấu hình chạy vào **18:00, thứ Hai–thứ Sáu**, khi máy bật và user Windows đăng nhập. Đây là lịch trên máy, không bảo đảm dữ liệu SSI đã xuất bản đúng thời điểm.')

        st.markdown('**Đồng bộ thủ công:** chỉ thêm nến giá, không tự tính lại toàn bộ phân tích. Nếu có nến mới phải chạy bộ điều phối. Không chạy cùng lúc với Task Scheduler hoặc khi đang có tiến trình ghi SQLite.')

        with st.container(border=True):

            st.markdown('**Tùy chọn SSI nâng cao — chỉ dành cho người vận hành**')

            st.caption('Không cần API Key để chỉ xem các kết quả đã có trên dashboard. Không dán hoặc chia sẻ API Key/Secret trong ảnh, log hay chat.')

            x, y = st.columns(2)

            if x.button('Kiểm tra nến mới (không ghi)', key='customer_preview_ssi', use_container_width=True):

                run_sync(False)

            if y.button('Đồng bộ giá thủ công (cần tính lại phân tích)', key='customer_apply_ssi', use_container_width=True):

                run_sync(True)

        st.code('python -m scripts.daily_pipeline --status\npython -m scripts.daily_pipeline --rebuild', language='powershell')

    st.markdown('<div class="ss-guide-note">Ghi nhớ: SmartSignal giúp giải thích dấu hiệu thị trường chứ không dự báo chắc chắn. Khi chưa rõ vì sao có tín hiệu, hãy xem biểu đồ và điều kiện xác nhận trước.</div>', unsafe_allow_html=True)

# SS_SIDEBAR_TARGETED_TEXT_FIX
st.markdown('\n<style>\n/* Target the actual Streamlit sidebar navigation widget keys */\n[data-testid="stSidebar"] div[class*="st-key-nav_"] button,\n[data-testid="stSidebar"] div[class*="st-key-nav_"] button *,\n[data-testid="stSidebar"] div[class*="st-key-nav_"] button p,\n[data-testid="stSidebar"] div[class*="st-key-nav_"] button span,\n[data-testid="stSidebar"] div[class*="st-key-nav_"] button div,\n[data-testid="stSidebar"] div[class*="st-key-nav_"] button [data-testid="stMarkdownContainer"] {\n    color: #241b3b !important;\n    -webkit-text-fill-color: #241b3b !important;\n    opacity: 1 !important;\n}\n\n/* Preserve button backgrounds and navigation behavior */\n[data-testid="stSidebar"] div[class*="st-key-nav_"] button {\n    text-shadow: none !important;\n}\n\n/* Active item remains visually distinct */\n[data-testid="stSidebar"] div[class*="st-key-nav_"] button[kind="primary"] {\n    font-weight: 750 !important;\n}\n</style>\n', unsafe_allow_html=True)
