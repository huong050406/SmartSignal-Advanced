import streamlit as st
from html import escape

def ss_apply_global_theme():
    st.markdown("""
    <style>
    .stApp {
        background:
            radial-gradient(circle at top left, #f0eaff, transparent 35%),
            linear-gradient(135deg, #f8f7ff, #f1efff);
        color: #242044;
    }

    [data-testid="stSidebar"] {
        background: linear-gradient(180deg,#25145f,#351b83);
        border-right: 1px solid rgba(255,255,255,.12);
    }

    [data-testid="stSidebar"] * {
        color: #f8f7ff;
    }

    [data-testid="stSidebar"] button {
        border-radius: 12px !important;
        border: 1px solid transparent !important;
        transition: .2s ease;
    }

    [data-testid="stSidebar"] button:hover {
        background: rgba(139,92,246,.35) !important;
        border-color: rgba(255,255,255,.2) !important;
    }

    [data-testid="stSidebar"] button[kind="primary"] {
        background: linear-gradient(90deg,#7c3aed,#9333ea) !important;
        border-radius: 13px !important;
        box-shadow: 0 5px 16px rgba(139,92,246,.3);
    }

    
    /* SS_SIDEBAR_DESIGN_SYSTEM_V2 */
    [data-testid="stSidebar"] button,
    [data-testid="stSidebar"] button[kind="secondary"],
    [data-testid="stSidebar"] button[kind="tertiary"] {
        background: transparent !important;
        color: #f8f7ff !important;
        border: 1px solid transparent !important;
        border-radius: 12px !important;
        box-shadow: none !important;
        transition: all .2s ease !important;
    }

    [data-testid="stSidebar"] button p,
    [data-testid="stSidebar"] button span,
    [data-testid="stSidebar"] button svg {
        color: #f8f7ff !important;
        fill: #f8f7ff;
    }

    [data-testid="stSidebar"] button:hover {
        background: rgba(139,92,246,.30) !important;
        border-color: rgba(255,255,255,.16) !important;
    }

    [data-testid="stSidebar"] button[kind="primary"],
    [data-testid="stSidebar"] button[kind="primary"]:hover {
        background: linear-gradient(100deg,#7138d4,#963fe8) !important;
        color: white !important;
        border: 1px solid rgba(255,255,255,.18) !important;
        box-shadow: 0 5px 16px rgba(139,92,246,.30) !important;
    }

    [data-testid="stSidebar"] button[kind="primary"] *,
    [data-testid="stSidebar"] button[kind="primary"] svg {
        color: white !important;
        fill: white !important;
    }

    [data-testid="stSidebar"] a[aria-current="page"],
    [data-testid="stSidebar"] [data-testid="stPageLink"] a[aria-current="page"] {
        background: linear-gradient(100deg,#7138d4,#963fe8) !important;
        color: white !important;
        border-radius: 12px !important;
    }

    [data-testid="stSidebar"] a {
        color: #f8f7ff !important;
    }

    [data-testid="stSidebar"] button:focus:not(:active) {
        outline-color: rgba(196,181,253,.8) !important;
    }

    
    .block-container {
        max-width: 1500px;
        padding-top: 1.2rem;
        padding-bottom: 2.5rem;
    }

    .ss-banner-v2 {
        padding: 28px 30px;
        margin: 4px 0 14px;
        border-radius: 22px;
        color: white;
        background:
            radial-gradient(circle at 85% 30%,rgba(255,255,255,.18),transparent 22%),
            linear-gradient(105deg,#291568 0%,#5926bc 55%,#176eaa 100%);
        box-shadow: 0 12px 28px rgba(63,24,131,.17);
    }

    .ss-banner-v2 .eyebrow {
        font-size: 11px;
        letter-spacing: .17em;
        font-weight: 800;
        margin-bottom: 12px;
    }

    .ss-banner-v2 .title {
        font-size: 30px;
        font-weight: 850;
        line-height: 1.2;
        margin-bottom: 8px;
    }

    .ss-banner-v2 .subtitle {
        font-size: 15px;
        line-height: 1.6;
        opacity: .96;
    }

    div[data-testid="stVerticalBlockBorderWrapper"] {
        border-radius: 19px;
        border-color: #e2d9f7;
        background: rgba(255,255,255,.75);
        box-shadow: 0 5px 18px rgba(76,29,149,.045);
    }

    div[data-testid="stMetric"] {
        background: linear-gradient(145deg,#fff,#f5f1ff);
        border: 1px solid #e4dcf5;
        border-radius: 17px;
        padding: 15px;
        box-shadow: 0 5px 16px rgba(76,29,149,.06);
    }

    .stSelectbox > div > div,
    .stMultiSelect > div > div,
    .stTextInput input,
    .stNumberInput input {
        border-radius: 12px !important;
    }

    .stButton > button,
    .stDownloadButton > button {
        border-radius: 12px !important;
        font-weight: 650;
        transition: .2s ease;
    }

    .stButton > button[kind="primary"] {
        background: linear-gradient(90deg,#7138d4,#8b45e9);
        color: white;
        border: none;
    }

    .stDataFrame {
        border: 1px solid #e1d9f2;
        border-radius: 15px;
        overflow: hidden;
    }

    .stTabs [data-baseweb="tab-list"] {
        gap: 9px;
    }

    .stTabs [data-baseweb="tab"] {
        border-radius: 12px;
    }

    h1,h2,h3 {
        color: #30205f;
    }
    
/* SMARTSIGNAL_DESIGN_SYSTEM_V3 */

/* Global typography */
html, body, [data-testid="stAppViewContainer"] {
    font-size: 16px !important;
}

[data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li {
    font-size: 1rem !important;
    line-height: 1.72 !important;
    color: #27334b !important;
}

[data-testid="stMarkdownContainer"] h1 {
    font-size: 1.9rem !important;
    font-weight: 850 !important;
    color: #29185a !important;
}

[data-testid="stMarkdownContainer"] h2 {
    font-size: 1.55rem !important;
    font-weight: 850 !important;
    color: #30205f !important;
}

[data-testid="stMarkdownContainer"] h3 {
    font-size: 1.22rem !important;
    font-weight: 800 !important;
    color: #38246d !important;
}

[data-testid="stCaptionContainer"] p {
    font-size: .88rem !important;
    line-height: 1.6 !important;
    color: #667085 !important;
}

/* Main content */
.block-container {
    max-width: 1500px !important;
    padding-top: 1.35rem !important;
    padding-bottom: 2.5rem !important;
}

/* Sidebar */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg,#25145f,#321779 58%,#211052) !important;
}

[data-testid="stSidebar"] div.stButton > button {
    min-height: 45px !important;
    border-radius: 11px !important;
    font-size: .96rem !important;
    font-weight: 700 !important;
    transition: all .18s ease !important;
}

[data-testid="stSidebar"] div.stButton > button[kind="primary"] {
    background: linear-gradient(100deg,#8245ed,#963fe8) !important;
    border: 1px solid rgba(255,255,255,.2) !important;
    box-shadow: 0 4px 13px rgba(132,65,230,.25) !important;
}

/* Shared page header */
.ss-customer-header,
.ss-banner-v2 {
    border-radius: 17px !important;
    box-shadow: 0 9px 24px rgba(63,24,131,.12) !important;
    margin-bottom: 15px !important;
}

/* KPI cards */
div[data-testid="stMetric"] {
    background: linear-gradient(145deg,#ffffff,#f6f2ff) !important;
    border: 1px solid #e2d9f2 !important;
    border-radius: 15px !important;
    padding: 15px 16px !important;
    box-shadow: 0 4px 13px rgba(76,29,149,.045) !important;
}

[data-testid="stMetricLabel"] p {
    font-size: .88rem !important;
    font-weight: 750 !important;
    color: #5b5278 !important;
}

[data-testid="stMetricValue"] {
    font-size: 1.85rem !important;
    font-weight: 850 !important;
    color: #382078 !important;
}

/* Containers */
div[data-testid="stVerticalBlockBorderWrapper"] {
    border: 1px solid #e3dcef !important;
    border-radius: 15px !important;
    background: #ffffff !important;
    box-shadow: 0 4px 14px rgba(65,39,125,.045) !important;
}

/* Inputs */
.stSelectbox [data-baseweb="select"],
.stMultiSelect [data-baseweb="select"],
.stTextInput input,
.stNumberInput input,
.stDateInput input {
    border-radius: 10px !important;
}

[data-testid="stWidgetLabel"] p {
    font-size: .93rem !important;
    font-weight: 750 !important;
    color: #30234f !important;
}

/* Buttons */
.stButton > button,
.stDownloadButton > button {
    min-height: 39px !important;
    border-radius: 10px !important;
    font-weight: 700 !important;
    transition: all .18s ease !important;
}

.stButton > button:hover,
.stDownloadButton > button:hover {
    transform: translateY(-1px);
}

/* Data tables */
[data-testid="stDataFrame"],
[data-testid="stTable"] {
    border: 1px solid #e1d9ef !important;
    border-radius: 13px !important;
    overflow: hidden !important;
}

/* Tabs */
.stTabs [data-baseweb="tab-list"] {
    gap: 8px !important;
    border-bottom: 1px solid #e6e0f1 !important;
}

.stTabs [data-baseweb="tab"] {
    border-radius: 9px 9px 0 0 !important;
    font-weight: 700 !important;
}

/* Alerts */
[data-testid="stAlert"] {
    border-radius: 12px !important;
}

/* Charts */
[data-testid="stPlotlyChart"] {
    border: 1px solid #e5dfef;
    border-radius: 14px;
    padding: 5px;
    background: #ffffff;
}

/* Responsive */
@media(max-width: 850px) {
    .block-container {
        padding: 1rem .8rem !important;
    }

    [data-testid="stMetricValue"] {
        font-size: 1.45rem !important;
    }

    .ss-customer-header {
        padding: 17px !important;
    }
}


/* SMARTSIGNAL_SIDEBAR_CONTRAST_V4 */

/* All sidebar navigation buttons */
[data-testid="stSidebar"] .stButton > button,
[data-testid="stSidebar"] button[kind="secondary"],
[data-testid="stSidebar"] button[data-testid="stBaseButton-secondary"] {
    background: rgba(255,255,255,.055) !important;
    background-color: rgba(255,255,255,.055) !important;
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
    border: 1px solid rgba(255,255,255,.10) !important;
    border-radius: 11px !important;
    box-shadow: none !important;
    opacity: 1 !important;
}

/* Force readable text and icons */
[data-testid="stSidebar"] .stButton > button *,
[data-testid="stSidebar"] button[kind="secondary"] *,
[data-testid="stSidebar"] button[data-testid="stBaseButton-secondary"] * {
    color: #ffffff !important;
    fill: #ffffff !important;
    opacity: 1 !important;
}

/* Hover */
[data-testid="stSidebar"] .stButton > button:hover {
    background: rgba(139,92,246,.38) !important;
    border-color: rgba(196,181,253,.55) !important;
    color: #ffffff !important;
}

/* Active navigation */
[data-testid="stSidebar"] .stButton > button[kind="primary"],
[data-testid="stSidebar"] button[data-testid="stBaseButton-primary"] {
    background: linear-gradient(100deg,#7138d4,#963fe8) !important;
    background-color: #7138d4 !important;
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
    border: 1px solid rgba(255,255,255,.25) !important;
    box-shadow: 0 4px 15px rgba(139,92,246,.30) !important;
}

[data-testid="stSidebar"] button[kind="primary"] *,
[data-testid="stSidebar"] button[data-testid="stBaseButton-primary"] * {
    color: #ffffff !important;
    fill: #ffffff !important;
}

/* Keep disabled controls readable */
[data-testid="stSidebar"] button:disabled {
    opacity: .75 !important;
    color: #ffffff !important;
}

</style>
    """, unsafe_allow_html=True)


def ss_page_banner(title, subtitle):
    st.markdown(f"""
    <div class="ss-banner-v2">
        <div class="eyebrow">SMARTSIGNAL • HỖ TRỢ PHÂN TÍCH CỔ PHIẾU</div>
        <div class="title">{escape(str(title))}</div>
        <div class="subtitle">{escape(str(subtitle))}</div>
    </div>
    """, unsafe_allow_html=True)

# Backward-compatible interface for existing application modules
def apply_ui_consistency(*args, **kwargs):
    return ss_apply_global_theme()

