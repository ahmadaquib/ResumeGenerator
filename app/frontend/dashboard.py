import os
import sys
from pathlib import Path
import pandas as pd
import psycopg2
import streamlit as st
import plotly.express as px
from dotenv import load_dotenv

# Load environment variables from project root
_env_path = Path(__file__).resolve().parent.parent.parent / ".env"
load_dotenv(_env_path)

# Retrieve configurations
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/resumebuilder")
DASHBOARD_PASSWORD = os.getenv("DASHBOARD_PASSWORD", "adminsecretpassword")

# Page Configuration
st.set_page_config(
    page_title="Resume Builder Analytics Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Premium Style Tweaks
st.markdown("""
    <style>
    .main {
        background-color: #f8f9fa;
    }
    .metric-card {
        background-color: #ffffff;
        border-radius: 12px;
        padding: 24px;
        box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.05), 0 4px 6px -2px rgba(0, 0, 0, 0.05);
        border: 1px solid #f1f3f5;
        text-align: center;
        margin-bottom: 20px;
        transition: transform 0.2s ease-in-out;
    }
    .metric-card:hover {
        transform: translateY(-4px);
    }
    .metric-value {
        font-size: 36px;
        font-weight: 800;
        color: #4f46e5;
    }
    .metric-label {
        font-size: 13px;
        font-weight: 600;
        color: #6b7280;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        margin-top: 8px;
    }
    .stButton>button {
        background-color: #4f46e5;
        color: white;
        border-radius: 8px;
        padding: 10px 24px;
        font-weight: 600;
        border: none;
        transition: all 0.3s;
    }
    .stButton>button:hover {
        background-color: #4338ca;
        box-shadow: 0 4px 12px rgba(79, 70, 229, 0.35);
    }
    </style>
""", unsafe_allow_html=True)

# 1. Gate Dashboard with simple password
def check_password():
    """Returns True if the user had the correct password."""
    if "password_correct" not in st.session_state:
        st.session_state["password_correct"] = False

    if st.session_state["password_correct"]:
        return True

    # Centered container for login
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.markdown("<br/><br/><br/>", unsafe_allow_html=True)
        st.subheader("🔒 Internal Analytics Portal")
        st.caption("Authorized access only. Enter password below to unlock.")
        password_input = st.text_input("Password", type="password", key="dashboard_pwd")
        
        if st.button("Unlock System"):
            if password_input == DASHBOARD_PASSWORD:
                st.session_state["password_correct"] = True
                st.rerun()
            else:
                st.error("❌ Incorrect Password. Please try again.")
            
    return False

if not check_password():
    st.stop()

# 2. Establish Database connection helper
@st.cache_data(ttl=60)
def fetch_data(query: str) -> pd.DataFrame:
    """
    Executes a read-only query on the PostgreSQL database.
    """
    conn = None
    try:
        conn = psycopg2.connect(DATABASE_URL)
        df = pd.read_sql_query(query, conn)
        return df
    except Exception as e:
        st.error(f"Failed to connect to database: {e}")
        return pd.DataFrame()
    finally:
        if conn:
            conn.close()

# 3. Load Datasets
resumes_df = fetch_data("SELECT id, background, font, last_ats_score, created_at FROM resumes")
uploaded_df = fetch_data("SELECT id, background, font, created_at FROM uploaded_resumes")
users_df = fetch_data("SELECT id FROM users")

# --- Sidebar Controls ---
with st.sidebar:
    st.image("https://img.icons8.com/color/96/000000/combo-chart.png", width=64)
    st.title("System Health")
    st.caption("Database Connection: Active ✅")
    st.markdown("---")
    
    st.subheader("🛠️ Settings")
    time_frame = st.selectbox("Aggregation Timeframe", ["Daily", "Cumulative"])
    
    st.markdown("<br/><br/><br/><br/><br/><br/>", unsafe_allow_html=True)
    st.markdown("<small style='color: #9ca3af;'>Resume Builder Telemetry v1.1.0</small>", unsafe_allow_html=True)

# Dashboard Title
st.title("📊 Resume Builder Analytics Dashboard")
st.markdown("Real-time telemetry and usage analytics for user resumes, background customizations, and ATS performance.")
st.markdown("---")

if resumes_df.empty and uploaded_df.empty and users_df.empty:
    st.warning("⚠️ Database is currently empty. Start backend server and register users to see statistics.")
    st.stop()

# --- KPI Metrics Row ---
col1, col2, col3, col4 = st.columns(4)

total_users = len(users_df) if not users_df.empty else 0
total_resumes = len(resumes_df) if not resumes_df.empty else 0
total_uploaded = len(uploaded_df) if not uploaded_df.empty else 0
avg_ats = int(resumes_df["last_ats_score"].dropna().mean()) if not resumes_df.empty and resumes_df["last_ats_score"].dropna().size > 0 else 0

with col1:
    st.markdown(f'<div class="metric-card"><div class="metric-value">{total_users}</div><div class="metric-label">Total Signups</div></div>', unsafe_allow_html=True)
with col2:
    st.markdown(f'<div class="metric-card"><div class="metric-value">{total_resumes}</div><div class="metric-label">Resumes Created</div></div>', unsafe_allow_html=True)
with col3:
    st.markdown(f'<div class="metric-card"><div class="metric-value">{total_uploaded}</div><div class="metric-label">Uploaded PDF/Word</div></div>', unsafe_allow_html=True)
with col4:
    st.markdown(f'<div class="metric-card"><div class="metric-value">{avg_ats}/100</div><div class="metric-label">Average ATS Score</div></div>', unsafe_allow_html=True)

st.markdown("<br/>", unsafe_allow_html=True)

# --- Graphs Row 1: Creation Over Time ---
st.subheader("📈 Resumes Creation Telemetry")
c_col1, c_col2 = st.columns(2)

with c_col1:
    if not resumes_df.empty:
        # Convert created_at to date for plotting
        resumes_df["date"] = pd.to_datetime(resumes_df["created_at"]).dt.date
        resumes_over_time = resumes_df.groupby("date").size().reset_index(name="Count")
        resumes_over_time = resumes_over_time.sort_values("date")
        
        if time_frame == "Cumulative":
            resumes_over_time["Count"] = resumes_over_time["Count"].cumsum()
        
        fig = px.line(
            resumes_over_time, 
            x="date", 
            y="Count", 
            title="In-App Created Resumes Over Time",
            markers=True,
            color_discrete_sequence=["#4f46e5"]
        )
        fig.update_layout(xaxis_title="Date", yaxis_title="Number of Resumes", plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No built resumes statistics to display.")

with c_col2:
    if not uploaded_df.empty:
        # Convert created_at to date for plotting
        uploaded_df["date"] = pd.to_datetime(uploaded_df["created_at"]).dt.date
        uploads_over_time = uploaded_df.groupby("date").size().reset_index(name="Count")
        uploads_over_time = uploads_over_time.sort_values("date")
        
        if time_frame == "Cumulative":
            uploads_over_time["Count"] = uploads_over_time["Count"].cumsum()
            
        fig2 = px.line(
            uploads_over_time, 
            x="date", 
            y="Count", 
            title="Uploaded Resumes Over Time",
            markers=True,
            color_discrete_sequence=["#f59e0b"]
        )
        fig2.update_layout(xaxis_title="Date", yaxis_title="Number of Uploads", plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig2, use_container_width=True)
    else:
        st.info("No uploaded resumes statistics to display.")

st.markdown("<br/>", unsafe_allow_html=True)

# --- Graphs Row 2: Visual Customizations (Backgrounds & Fonts) ---
st.subheader("🎨 Customization Whitelist Analytics")
cust_col1, cust_col2 = st.columns(2)

# Merge backgrounds and fonts for overall statistics
all_backgrounds = []
all_fonts = []

if not resumes_df.empty:
    all_backgrounds.extend(resumes_df["background"].tolist())
    all_fonts.extend(resumes_df["font"].tolist())
if not uploaded_df.empty:
    all_backgrounds.extend(uploaded_df["background"].tolist())
    all_fonts.extend(uploaded_df["font"].tolist())

bg_series = pd.Series([bg for bg in all_backgrounds if bg]) # filter out empty strings
font_series = pd.Series([font for font in all_fonts if font])

with cust_col1:
    if not bg_series.empty:
        bg_counts = bg_series.value_counts().reset_index(name="Count")
        bg_counts.columns = ["Background Tile", "Count"]
        
        fig_bg = px.bar(
            bg_counts.head(10),
            x="Background Tile",
            y="Count",
            title="Most-Used Background Tiles (Top 10)",
            color="Count",
            color_continuous_scale=px.colors.sequential.Agsunset
        )
        fig_bg.update_layout(plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig_bg, use_container_width=True)
    else:
        st.info("No background customization statistics available yet.")

with cust_col2:
    if not font_series.empty:
        font_counts = font_series.value_counts().reset_index(name="Count")
        font_counts.columns = ["Font Family", "Count"]
        
        fig_font = px.bar(
            font_counts.head(10),
            x="Font Family",
            y="Count",
            title="Most-Used Google Fonts (Top 10)",
            color="Count",
            color_continuous_scale=px.colors.sequential.Electric
        )
        fig_font.update_layout(plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig_font, use_container_width=True)
    else:
        st.info("No font customization statistics available yet.")

st.markdown("<br/>", unsafe_allow_html=True)

# --- Graphs Row 3: ATS Score Distribution ---
st.subheader("🎯 Rule-Based ATS Performance Distribution")

if not resumes_df.empty and resumes_df["last_ats_score"].dropna().size > 0:
    ats_scores = resumes_df["last_ats_score"].dropna().reset_index(name="ATS Score")
    
    fig_ats = px.histogram(
        ats_scores,
        x="ATS Score",
        nbins=20,
        title="Distribution of Calculated ATS Completeness Scores",
        color_discrete_sequence=["#10b981"],
        marginal="box" # adds a box plot on top to see median & spread
    )
    fig_ats.update_layout(
        xaxis_title="Score (out of 100)", 
        yaxis_title="Resume Count", 
        plot_bgcolor="rgba(0,0,0,0)"
    )
    st.plotly_chart(fig_ats, use_container_width=True)
else:
    st.info("No ATS Scores calculated yet. Run score checks via the API to populate.")
