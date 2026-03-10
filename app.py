import streamlit as st
import fastf1
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
import os

# Cache FastF1 data
CACHE_DIR = os.path.join(os.path.dirname(__file__), "cache")
os.makedirs(CACHE_DIR, exist_ok=True)
fastf1.Cache.enable_cache(CACHE_DIR)

st.set_page_config(page_title="TARTAGUTI", layout="wide", page_icon="🏎️")

# Dark theme CSS
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700;900&family=Inter:wght@300;400;600&display=swap');

    .stApp {
        background-color: #0a0a0a;
    }
    .main-title {
        font-family: 'Orbitron', monospace;
        font-size: 3.2rem;
        font-weight: 900;
        text-align: center;
        background: linear-gradient(135deg, #e10600 0%, #ff6b6b 50%, #e10600 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        letter-spacing: 0.3em;
        margin-bottom: 0;
        padding-top: 1rem;
    }
    .sub-title {
        font-family: 'Inter', sans-serif;
        font-size: 0.9rem;
        text-align: center;
        color: #555;
        letter-spacing: 0.15em;
        margin-top: -0.5rem;
        margin-bottom: 2rem;
    }
    .driver-card {
        background: linear-gradient(145deg, #141414, #1a1a1a);
        border: 1px solid #222;
        border-radius: 12px;
        padding: 1rem 1.2rem;
        margin-bottom: 0.5rem;
        transition: all 0.2s;
    }
    .driver-card:hover {
        border-color: #e10600;
        transform: translateX(4px);
    }
    .pos-number {
        font-family: 'Orbitron', monospace;
        font-size: 1.4rem;
        font-weight: 900;
        color: #e10600;
        min-width: 2rem;
        display: inline-block;
    }
    .driver-name {
        font-family: 'Inter', sans-serif;
        font-weight: 600;
        color: #eee;
        font-size: 1rem;
    }
    .driver-team {
        font-family: 'Inter', sans-serif;
        color: #666;
        font-size: 0.75rem;
    }
    .lap-time {
        font-family: 'Orbitron', monospace;
        color: #aaa;
        font-size: 0.85rem;
    }
    .stat-box {
        background: linear-gradient(145deg, #111, #161616);
        border: 1px solid #222;
        border-radius: 12px;
        padding: 1.5rem;
        text-align: center;
    }
    .stat-value {
        font-family: 'Orbitron', monospace;
        font-size: 2rem;
        font-weight: 700;
        color: #e10600;
    }
    .stat-label {
        font-family: 'Inter', sans-serif;
        color: #555;
        font-size: 0.75rem;
        letter-spacing: 0.1em;
        text-transform: uppercase;
    }
    /* Sidebar */
    section[data-testid="stSidebar"] {
        background-color: #0f0f0f;
        border-right: 1px solid #1a1a1a;
    }
    section[data-testid="stSidebar"] .stSelectbox label,
    section[data-testid="stSidebar"] .stSlider label {
        color: #888 !important;
        font-family: 'Inter', sans-serif;
        letter-spacing: 0.05em;
    }
    /* Hide streamlit branding */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}
</style>
""", unsafe_allow_html=True)

st.markdown('<div class="main-title">TARTAGUTI</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-title">FORMULA 1 RACE PLAYBACK</div>', unsafe_allow_html=True)

# Sidebar controls
with st.sidebar:
    st.markdown("### 🏁 Select Session")
    year = st.selectbox("Year", list(range(2024, 2017, -1)), index=0)

    @st.cache_data(show_spinner="Loading schedule...")
    def get_schedule(y):
        schedule = fastf1.get_event_schedule(y)
        return schedule[schedule['EventFormat'] != 'testing']

    schedule = get_schedule(year)
    race_names = schedule['EventName'].tolist()
    race = st.selectbox("Race", race_names, index=0)

    session_type = st.selectbox("Session", ["Race", "Qualifying", "Sprint"])

    lap_num = st.slider("Lap", min_value=1, max_value=70, value=1, key="lap_slider")

    load = st.button("🏎️ Load Session", use_container_width=True)


@st.cache_data(show_spinner="Downloading telemetry... this may take a minute")
def load_session(y, r, s):
    session = fastf1.get_session(y, r, s)
    session.load()
    return session


if load or "session" in st.session_state:
    if load:
        session = load_session(year, race, session_type)
        st.session_state["session"] = session
        st.session_state["year"] = year
        st.session_state["race"] = race
        st.session_state["stype"] = session_type
    else:
        session = st.session_state["session"]

    laps = session.laps
    total_laps = int(laps['LapNumber'].max()) if not laps.empty else 70

    # Update slider max
    current_lap = min(lap_num, total_laps)

    lap_data = laps[laps['LapNumber'] == current_lap].copy()

    if lap_data.empty:
        st.warning("No data for this lap.")
    else:
        # Sort by position
        lap_data = lap_data.sort_values('Position')

        # --- Track Map ---
        try:
            fastest = laps.pick_fastest()
            tel = fastest.get_telemetry()
            track_x = tel['X'].values
            track_y = tel['Y'].values

            fig_track = go.Figure()

            # Track outline
            fig_track.add_trace(go.Scatter(
                x=track_x, y=track_y,
                mode='lines',
                line=dict(color='#222', width=4),
                hoverinfo='skip',
                showlegend=False
            ))

            # Driver dots on track for this lap
            for _, row in lap_data.iterrows():
                try:
                    driver = row['Driver']
                    drv_lap = laps.pick_drivers(driver).pick_laps(current_lap)
                    if drv_lap.empty:
                        continue
                    drv_tel = drv_lap.iloc[0].get_telemetry()
                    if drv_tel.empty:
                        continue
                    # Pick midpoint of lap telemetry as position
                    mid = len(drv_tel) // 2
                    color = f"#{row.get('TeamColor', 'ffffff')}" if pd.notna(row.get('TeamColor')) else '#fff'
                    fig_track.add_trace(go.Scatter(
                        x=[drv_tel['X'].iloc[mid]],
                        y=[drv_tel['Y'].iloc[mid]],
                        mode='markers+text',
                        marker=dict(size=12, color=color, line=dict(width=1, color='#333')),
                        text=[driver],
                        textposition='top center',
                        textfont=dict(size=9, color='#aaa', family='Inter'),
                        hovertemplate=f"<b>{driver}</b><br>P{int(row['Position']) if pd.notna(row['Position']) else '?'}<extra></extra>",
                        showlegend=False
                    ))
                except Exception:
                    continue

            fig_track.update_layout(
                plot_bgcolor='#0a0a0a',
                paper_bgcolor='#0a0a0a',
                xaxis=dict(visible=False, scaleanchor='y'),
                yaxis=dict(visible=False),
                margin=dict(l=0, r=0, t=0, b=0),
                height=500,
            )

            col_track, col_board = st.columns([3, 2])

            with col_track:
                st.plotly_chart(fig_track, use_container_width=True, config={'displayModeBar': False})

        except Exception as e:
            col_track, col_board = st.columns([3, 2])
            with col_track:
                st.info(f"Track map unavailable: {e}")

        # --- Leaderboard ---
        with col_board:
            st.markdown(f"#### Lap {current_lap} / {total_laps}")
            for _, row in lap_data.iterrows():
                pos = int(row['Position']) if pd.notna(row['Position']) else '?'
                driver = row['Driver']
                team = row.get('Team', '')
                lt = row.get('LapTime', None)
                time_str = str(lt).split(' ')[-1][:11] if pd.notna(lt) else '-'
                color = f"#{row.get('TeamColor', '555')}" if pd.notna(row.get('TeamColor')) else '#555'
                compound = row.get('Compound', '')
                tire_emoji = {'SOFT': '🔴', 'MEDIUM': '🟡', 'HARD': '⚪', 'INTERMEDIATE': '🟢', 'WET': '🔵'}.get(str(compound), '⚫')

                st.markdown(f"""
                <div class="driver-card" style="border-left: 3px solid {color};">
                    <span class="pos-number">{pos}</span>
                    <span class="driver-name">{driver}</span>
                    <span class="driver-team"> {team}</span>
                    <span style="float:right;">
                        <span>{tire_emoji}</span>
                        <span class="lap-time">{time_str}</span>
                    </span>
                </div>
                """, unsafe_allow_html=True)

        # --- Stats row ---
        st.markdown("---")
        s1, s2, s3, s4 = st.columns(4)

        fastest_lap = laps.pick_fastest()
        fl_time = str(fastest_lap['LapTime']).split(' ')[-1][:11] if fastest_lap is not None else '-'
        fl_driver = fastest_lap['Driver'] if fastest_lap is not None else '-'

        with s1:
            st.markdown(f'<div class="stat-box"><div class="stat-label">Fastest Lap</div><div class="stat-value" style="font-size:1.2rem">{fl_time}</div><div class="stat-label">{fl_driver}</div></div>', unsafe_allow_html=True)
        with s2:
            st.markdown(f'<div class="stat-box"><div class="stat-label">Total Laps</div><div class="stat-value">{total_laps}</div></div>', unsafe_allow_html=True)
        with s3:
            drivers_count = len(lap_data)
            st.markdown(f'<div class="stat-box"><div class="stat-label">Drivers</div><div class="stat-value">{drivers_count}</div></div>', unsafe_allow_html=True)
        with s4:
            st.markdown(f'<div class="stat-box"><div class="stat-label">Session</div><div class="stat-value" style="font-size:1.2rem">{st.session_state.get("race", "")}</div></div>', unsafe_allow_html=True)

else:
    # Landing state
    st.markdown("""
    <div style="text-align:center; padding: 4rem 2rem;">
        <div style="font-size: 4rem; margin-bottom: 1rem;">🏎️</div>
        <div style="font-family: 'Inter', sans-serif; color: #444; font-size: 1.1rem;">
            Select a race from the sidebar and hit <b style="color:#e10600;">Load Session</b> to begin
        </div>
    </div>
    """, unsafe_allow_html=True)
