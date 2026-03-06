import streamlit as st
import yfinance as yf
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
import requests

TELEGRAM_TOKEN = "8768126891:AAG0gTkhWPmoJARtjiu1eP_OOlKxJkZ5Uhg"
TELEGRAM_CHAT_ID = "7597543604"

def telegram_gonder(mesaj):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    requests.post(url, data={"chat_id": TELEGRAM_CHAT_ID, "text": mesaj})

st.set_page_config(page_title="Borsa AI", page_icon="📈", layout="wide")

st.markdown("""
<style>
    .main { background-color: #0e1117; }
    .stApp { background-color: #0e1117; }
    h1 { color: #00d4aa !important; text-align: center; font-size: 2.5rem !important; }
    h2, h3 { color: #00d4aa !important; }
    .metric-card {
        background: #1a1f2e;
        border-radius: 12px;
        padding: 20px;
        text-align: center;
        border: 1px solid #2d3748;
    }
    .guclu-al { color: #00ff88; font-weight: bold; font-size: 1.2rem; }
    .zayif-al { color: #ffd700; font-weight: bold; font-size: 1.2rem; }
    .sat { color: #ff4444; font-weight: bold; font-size: 1.2rem; }
    .bekle { color: #888888; font-weight: bold; font-size: 1.2rem; }
</style>
""", unsafe_allow_html=True)

ABD = ['NVDA', 'JPM', 'META', 'VIG', 'V', 'MSFT', 'UNH', 'AAPL', 'AMD']
BIST = ['ASELS.IS', 'TCELL.IS', 'TURSG.IS', 'FROTO.IS', 'TUPRS.IS',
        'TTRAK.IS', 'DOAS.IS', 'CCOLA.IS', 'EKGYO.IS', 'TRGYO.IS',
        'KCHOL.IS', 'THYAO.IS', 'ISGYO.IS']
KRIPTO = ['BTC-USD', 'ETH-USD']
def hesapla(df):
    delta = df['Close'].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    rs = gain.rolling(14).mean() / loss.rolling(14).mean()
    df['RSI'] = 100 - (100 / (1 + rs))
    df['MACD'] = df['Close'].ewm(span=12).mean() - df['Close'].ewm(span=26).mean()
    df['MACD_signal'] = df['MACD'].ewm(span=9).mean()
    df['MA20'] = df['Close'].rolling(20).mean()
    df['BB_upper'] = df['MA20'] + 2 * df['Close'].rolling(20).std()
    df['BB_lower'] = df['MA20'] - 2 * df['Close'].rolling(20).std()
    df['MA50'] = df['Close'].rolling(50).mean()
    return df

def sinyal_hesapla(df):
    son = df.iloc[-1]
    onceki = df.iloc[-2]
    oylar = []

    if son['RSI'] < 35:
        oylar.append(('RSI', 'AL'))
    elif son['RSI'] > 65:
        oylar.append(('RSI', 'SAT'))
    else:
        oylar.append(('RSI', 'NÖTR'))

    if son['MACD'] > son['MACD_signal'] and onceki['MACD'] <= onceki['MACD_signal']:
        oylar.append(('MACD', 'AL'))
    elif son['MACD'] < son['MACD_signal'] and onceki['MACD'] >= onceki['MACD_signal']:
        oylar.append(('MACD', 'SAT'))
    else:
        oylar.append(('MACD', 'NÖTR'))

    if son['Close'] < son['BB_lower']:
        oylar.append(('Bollinger', 'AL'))
    elif son['Close'] > son['BB_upper']:
        oylar.append(('Bollinger', 'SAT'))
    else:
        oylar.append(('Bollinger', 'NÖTR'))

    if son['Close'] > son['MA50']:
        oylar.append(('MA50', 'AL'))
    else:
        oylar.append(('MA50', 'SAT'))

    ort_hacim = df['Volume'].rolling(20).mean().iloc[-1]
    if son['Volume'] > ort_hacim * 1.2:
        oylar.append(('Hacim', 'AL'))
    else:
        oylar.append(('Hacim', 'NÖTR'))

    al = sum(1 for _, o in oylar if o == 'AL')
    sat = sum(1 for _, o in oylar if o == 'SAT')

    if al >= 4:
        karar = "🟢 GÜÇLÜ AL"
    elif al == 3:
        karar = "🟡 ZAYIF AL"
    elif sat >= 3:
        karar = "🔴 SAT"
    else:
        karar = "⚪ BEKLE"

    return karar, oylar, son['RSI']

# BAŞLIK
st.title("📈 Borsa AI Asistanı")

if st.button("🔄 Yenile"):
    with st.spinner("Sinyaller taranıyor..."):
        mesajlar = []
        for h in ABD + BIST + KRIPTO:
            try:
                df_h = yf.Ticker(h).history(period="6mo")
                df_h = hesapla(df_h)
                karar_h, _, rsi_h = sinyal_hesapla(df_h)
                fiyat_h = df_h['Close'].iloc[-1]
                if 'GÜÇLÜ AL' in karar_h or ('SAT' in karar_h and 'ZAYIF' not in karar_h):
                    mesajlar.append(f"{karar_h} → {h.replace('.IS','')} | Fiyat: {fiyat_h:.2f} | RSI: {rsi_h:.1f}")
            except:
                pass
        if mesajlar:
            telegram_gonder("📊 Borsa AI Sinyalleri:\n\n" + "\n".join(mesajlar))
            st.success(f"✅ {len(mesajlar)} sinyal Telegram'a gönderildi!")
        else:
            st.info("ℹ️ Güçlü sinyal bulunamadı.")
    st.rerun()

# ÖZET TABLO
st.markdown("## 📊 Tüm Hisseler - Sinyal Özeti")

borsa_tab = st.selectbox("Özet için borsa:", ["ABD", "BIST İstanbul", "Kripto"])
tum_hisseler = ABD if borsa_tab == "ABD" else BIST if borsa_tab == "BIST İstanbul" else KRIPTO

with st.spinner("Tüm hisseler analiz ediliyor..."):
    tablo = []
    for h in tum_hisseler:
        try:
            df_h = yf.Ticker(h).history(period="6mo")
            df_h = hesapla(df_h)
            karar, _, rsi = sinyal_hesapla(df_h)
            fiyat = df_h['Close'].iloc[-1]
            degisim = ((df_h['Close'].iloc[-1] - df_h['Close'].iloc[-2]) / df_h['Close'].iloc[-2]) * 100
            tablo.append({
                'Hisse': h.replace('.IS', ''),
                'Fiyat': f"{fiyat:.2f}",
                'Değişim %': f"{degisim:+.2f}%",
                'RSI': f"{rsi:.1f}",
                'Sinyal': karar
            })
        except:
            pass

df_tablo = pd.DataFrame(tablo)

def renk_sinyal(val):
    if 'GÜÇLÜ AL' in str(val):
        return 'background-color: #003320; color: #00ff88'
    elif 'ZAYIF AL' in str(val):
        return 'background-color: #332b00; color: #ffd700'
    elif 'SAT' in str(val):
        return 'background-color: #330000; color: #ff4444'
    return 'color: #888888'

st.dataframe(
    df_tablo.style.applymap(renk_sinyal, subset=['Sinyal']),
    use_container_width=True,
    height=400
)

# DETAYLI ANALİZ
st.markdown("---")
st.markdown("## 🔍 Detaylı Analiz")

col_b, col_h = st.columns(2)
with col_b:
    borsa = st.selectbox("Borsa:", ["ABD", "BIST İstanbul", "Kripto"])
with col_h:
    hisseler = ABD if borsa == "ABD" else BIST if borsa == "BIST İstanbul" else KRIPTO
    sembol = st.selectbox("Hisse:", hisseler)

period = st.selectbox("Periyot:", ["3mo", "6mo", "1y"])

with st.spinner("Yükleniyor..."):
    df = yf.Ticker(sembol).history(period=period)
    df = hesapla(df)

karar, oylar, rsi = sinyal_hesapla(df)
son = df.iloc[-1]

# Metrikler
c1, c2, c3, c4 = st.columns(4)
c1.metric("💰 Son Fiyat", f"{son['Close']:.2f}")
c2.metric("📊 RSI", f"{rsi:.1f}")
c3.metric("📈 MA50", f"{son['MA50']:.2f}")
c4.metric("🎯 Karar", karar)
if st.button("📲 Telegram'a Gönder"):
    telegram_gonder(f"📈 {sembol}\n🎯 Sinyal: {karar}\n📊 RSI: {rsi:.1f}\n💰 Fiyat: {son['Close']:.2f}")
    st.success("✅ Telegram'a gönderildi!")

# Oylar
st.markdown("### İndikatör Sinyalleri")
cols = st.columns(5)
for i, (ind, oy) in enumerate(oylar):
    with cols[i]:
        if oy == 'AL':
            st.success(f"**{ind}**\n\n🟢 AL")
        elif oy == 'SAT':
            st.error(f"**{ind}**\n\n🔴 SAT")
        else:
            st.info(f"**{ind}**\n\n⚪ NÖTR")

# Grafik
fig = make_subplots(rows=3, cols=1, row_heights=[0.5, 0.25, 0.25],
                    shared_xaxes=True,
                    subplot_titles=('Fiyat + Bollinger + MA50', 'MACD', 'RSI'))

fig.add_trace(go.Candlestick(
    x=df.index, open=df['Open'], high=df['High'],
    low=df['Low'], close=df['Close'], name="Fiyat",
    increasing_line_color='#00ff88', decreasing_line_color='#ff4444'), row=1, col=1)

fig.add_trace(go.Scatter(x=df.index, y=df['BB_upper'],
    line=dict(color='rgba(100,100,255,0.5)', dash='dash'), name="BB Üst"), row=1, col=1)
fig.add_trace(go.Scatter(x=df.index, y=df['BB_lower'],
    line=dict(color='rgba(100,100,255,0.5)', dash='dash'), name="BB Alt",
    fill='tonexty', fillcolor='rgba(100,100,255,0.05)'), row=1, col=1)
fig.add_trace(go.Scatter(x=df.index, y=df['MA50'],
    line=dict(color='#ffd700', width=2), name="MA50"), row=1, col=1)

fig.add_trace(go.Scatter(x=df.index, y=df['MACD'],
    line=dict(color='#00d4aa'), name="MACD"), row=2, col=1)
fig.add_trace(go.Scatter(x=df.index, y=df['MACD_signal'],
    line=dict(color='#ff6b6b'), name="Sinyal"), row=2, col=1)

fig.add_trace(go.Scatter(x=df.index, y=df['RSI'],
    line=dict(color='#a855f7'), name="RSI"), row=3, col=1)
fig.add_hline(y=70, line_dash="dash", line_color="#ff4444", row=3, col=1)
fig.add_hline(y=30, line_dash="dash", line_color="#00ff88", row=3, col=1)

fig.update_layout(
    height=700,
    paper_bgcolor='#0e1117',
    plot_bgcolor='#1a1f2e',
    font_color='#ffffff',
    xaxis_rangeslider_visible=False,
    showlegend=False
)

st.plotly_chart(fig, use_container_width=True)