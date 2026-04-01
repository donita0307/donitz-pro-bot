import streamlit as st
import MetaTrader5 as mt5
import pandas as pd
import plotly.express as px
import time
import os
import warnings
from datetime import datetime

# ==========================================
# 1. INITIAL SETUP & PREMIUM CSS
# ==========================================
warnings.filterwarnings("ignore", category=DeprecationWarning)
st.set_page_config(page_title="Donitz Urban Forex PRO v3.0", layout="wide")

LOG_FILE = "trading_log.csv"

st.markdown("""
    <style>
    .main { background-color: #f4f7f9; }
    .stMetric { background-color: white; padding: 20px; border-radius: 12px; box-shadow: 0 4px 6px rgba(0,0,0,0.02); border: 1px solid #edf2f7; }
    </style>
    """, unsafe_allow_html=True)

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

# ==========================================
# 2. LOGIN & STRATEGY SIDEBAR
# ==========================================
with st.sidebar:
    st.markdown("<h2 style='text-align: center; color: #1a365d;'>🏛️ PRO TERMINAL</h2>", unsafe_allow_html=True)
    if not st.session_state.logged_in:
        acc_num = st.number_input("Account ID", value=413591350)
        acc_pass = st.text_input("Password", type="password", value="Donits@07")
        acc_serv = st.text_input("Server", value="Exness-MT5Trial6")
        if st.button("Connect Account 🚀", use_container_width=True):
            if mt5.initialize(login=acc_num, password=acc_pass, server=acc_serv):
                st.session_state.logged_in, st.session_state.acc, st.session_state.pw, st.session_state.srvr = True, acc_num, acc_pass, acc_serv
                st.rerun()
            else: st.error("❌ Login Failed")
    else:
        st.success(f"Connected: {st.session_state.acc}")
        st.divider()
        st.markdown("### 🏆 GOLD MASTER TIPS")
        st.warning("""
        **1. DXY Shield:**
        * DXY Pump 🚀 = Gold Dump 🔻
        * DXY Drop 🔻 = Gold Moon 🚀
        
        **2. Urban Execution:**
        * **FULL ALIGN:** D1 + H4 + H1 must agree.
        * **M15 ENTRY:** Check M15 momentum before entry.
        """)
        if st.button("🚪 Log Out", use_container_width=True):
            mt5.shutdown(); st.session_state.logged_in = False; st.rerun()

if not st.session_state.logged_in:
    st.warning("👈 Mag-login muna sa sidebar."); st.stop()

# ==========================================
# 3. ANALYSIS FUNCTIONS (FIXED STRENGTH METER)
# ==========================================

def get_trend(pair, tf):
    rates = mt5.copy_rates_from_pos(pair, tf, 0, 20)
    if rates is None or len(rates) == 0: return 0.0
    df = pd.DataFrame(rates)
    op = float(df['open'].iloc[0])
    cl = float(df['close'].iloc[-1])
    return ((cl - op) / op) * 100

def get_adr_pct(pair):
    dr = mt5.copy_rates_from_pos(pair, mt5.TIMEFRAME_D1, 0, 6)
    if dr is None or len(dr) < 2: return 0.0
    df = pd.DataFrame(dr)
    df['rng'] = df['high'] - df['low']
    adr = df['rng'].iloc[:-1].mean()
    curr_rng = df['high'].iloc[-1] - df['low'].iloc[-1]
    return round((curr_rng / adr) * 100, 1) if adr > 0 else 0.0

def get_market_data():
    # Idinagdag ang AUDUSDm para mas kumpleto ang strength meter
    pairs = ['XAUUSDm', 'EURUSDm', 'GBPUSDm', 'USDJPYm', 'USDCHFm', 'AUDUSDm', 'DXYm']
    strength_map, signals, table_rows = {}, [], []
    
    for p in pairs:
        d1, h4, h1, m15 = get_trend(p, mt5.TIMEFRAME_D1), get_trend(p, mt5.TIMEFRAME_H4), get_trend(p, mt5.TIMEFRAME_H1), get_trend(p, mt5.TIMEFRAME_M15)
        adr_val = get_adr_pct(p)
        rates = mt5.copy_rates_from_pos(p, mt5.TIMEFRAME_M15, 0, 10)
        vol_label = "LOW"
        if rates is not None:
            avg_vol = pd.DataFrame(rates)['tick_volume'].mean()
            if rates[-1]['tick_volume'] > (avg_vol * 1.3): vol_label = "HIGH 🔥"

        if d1 > 0 and h4 > 0 and h1 > 0: adv, clr, icon = "BULLISH ALIGN", "#38a169", "📈"
        elif d1 < 0 and h4 < 0 and h1 < 0: adv, clr, icon = "BEARISH ALIGN", "#e53e3e", "📉"
        else: adv, clr, icon = "TF CONFLICT", "#d69e2e", "⌛"
        
        signals.append({"Pair": p, "Adv": adv, "Clr": clr, "Icon": icon, "Vol": vol_label, "ADR": adr_val, "D1": d1, "H4": h4, "H1": h1, "M15": m15})
        table_rows.append({"Pair": p, "Volume": vol_label, "ADR (%)": adr_val, "H1 Trend": round(h1, 4), "M15 Trend": round(m15, 4)})
        
        # --- FIXED STRENGTH CALCULATION ---
        if p == 'DXYm':
            strength_map['DXY'] = m15
        elif 'XAU' in p:
            strength_map['XAU'] = strength_map.get('XAU', 0) + m15
            strength_map['USD'] = strength_map.get('USD', 0) - m15
        else:
            base, quote = p[:3], p[3:6]
            strength_map[base] = strength_map.get(base, 0) + m15
            strength_map[quote] = strength_map.get(quote, 0) - m15

    df_strength = pd.DataFrame(list(strength_map.items()), columns=['Currency', 'Strength']).sort_values(by='Strength')
    return df_strength, signals, pd.DataFrame(table_rows)

# ==========================================
# 4. DASHBOARD UI
# ==========================================
placeholder = st.empty()

while True:
    is_connected = mt5.initialize(login=st.session_state.acc, password=st.session_state.pw, server=st.session_state.srvr)
    df_strength, sigs, df_summary = get_market_data()
    acc = mt5.account_info()
    
    with placeholder.container():
        # --- TOP CARDS (VOLUME & STATUS) ---
        k1, k2, k3 = st.columns(3)
        if acc:
            k1.metric("Current Equity", f"${acc.equity:,.2f}", f"${acc.profit:,.2f} Net")
            k2.metric("Market Session", "LONDON/NY 🔥" if 15 <= datetime.now().hour <= 23 else "ASIAN 😴")
            k3.metric("System Status", "HUNTING GOLD 🎯")
        
        st.divider()
        
        # --- PAIR CARDS ---
        for row_idx in range(0, len(sigs), 3):
            cols = st.columns(3)
            for i, s in enumerate(sigs[row_idx:row_idx+3]):
                with cols[i]:
                    st.markdown(f"""
                    <div style="background:white; border:1px solid #e2e8f0; padding:22px; border-radius:15px; text-align:center; box-shadow: 0 4px 6px rgba(0,0,0,0.05); margin-bottom:15px;">
                        <h2 style="margin:0; font-size:26px; color:{'#d69e2e' if 'XAU' in s['Pair'] else '#2d3748'};">{s['Pair']}</h2>
                        <p style="color:#718096; font-size:10px; margin-bottom:8px;">D1: {s['D1']:.2f}% | H4: {s['H4']:.2f}% | H1: {s['H1']:.2f}%</p>
                        <p style="color:#e53e3e; font-size:12px; font-weight:700; margin-bottom:12px;">VOL: {s['Vol']} | ADR: {s['ADR']}% | <span style="color:#3182ce;">M15: {s['M15']:.2f}%</span></p>
                        <div style="font-size:11px; color:#a0aec0; margin-bottom:5px; font-weight:bold;">WAITING ⌛</div>
                        <div style="background:{s['Clr']}; color:white; padding:12px; border-radius:10px; font-weight:bold; font-size:15px; text-transform: uppercase;">
                            {s['Icon']} {s['Adv']}
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

        st.divider()
        
        # --- MARKET DATA SUMMARY & CURRENCY STRENGTH (KUMPLETO NA!) ---
        col_table, col_chart = st.columns([1.5, 1])
        with col_table:
            st.markdown("### 📋 Market Data Summary")
            st.dataframe(df_summary, use_container_width=True, hide_index=True, height=280)
            
        with col_chart:
            st.markdown("### 📊 Currency Strength (M15)")
            # Ang chart na ito ay magpapakita na ng XAU, EUR, GBP, JPY, CHF, AUD, USD, at DXY
            fig = px.bar(df_strength, x='Strength', y='Currency', orientation='h', color='Strength', 
                         color_continuous_scale=['#f56565', '#ecc94b', '#48bb78'])
            fig.update_layout(height=280, margin=dict(l=0, r=0, t=0, b=0), showlegend=False, paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)')
            st.plotly_chart(fig, use_container_width=True)

        # --- DXY ADVICE & RECENT LOGS ---
        st.divider()
        col_adv, col_logs = st.columns([1.2, 1])
        with col_adv:
            dxy_h1 = sigs[-1]['H1']
            trend, recommend = ("PAG-ANGAT 🚀", "SELL Gold 🔻") if dxy_h1 > 0 else ("PAGBABA 🔻", "BUY Gold 🚀")
            st.markdown(f"""
            <div style="background:#ebf8ff; border-left:6px solid #3182ce; padding:20px; border-radius:12px;">
                <h4 style="margin:0; color:#2b6cb0;">💎 DXY Correlation Insights</h4>
                <p style="margin:12px 0; font-size:16px; color:#2c5282;">
                    Ang <b>DXYm</b> ay kasalukuyang nasa <b>{trend}</b>. Base sa alignment, mas pabor na maghanap ng <b>{recommend}</b>.
                </p>
            </div>
            """, unsafe_allow_html=True)
            
        with col_logs:
            st.markdown("##### 📜 Recent Activity")
            if os.path.exists("trading_log.csv"):
                st.table(pd.read_csv("trading_log.csv").tail(3))
            else:
                st.info("Nag-aabang ng Urban Forex signals... 🏹")

        st.markdown(f"""<div style="font-size:11px; color:#a0aec0; text-align:center; margin-top:30px; padding-top:15px; border-top:1px solid #e2e8f0;">
            Last Update: {datetime.now().strftime('%H:%M:%S')} | Connection: {'🟢 Active' if is_connected else '🔴 Error'} | Donitz Urban PRO v3.0
        </div>""", unsafe_allow_html=True)

    time.sleep(10)
