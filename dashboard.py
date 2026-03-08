from lstm_model import LSTMModel, lstm_tahmin
import streamlit as st
import yfinance as yf
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
import requests
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
import numpy as np
from deep_translator import GoogleTranslator
import numpy as np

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
    df['MA200'] = df['Close'].rolling(200).mean()
    return df
def fear_greed_index():
    try:
        url = "https://api.alternative.me/fng/"
        response = requests.get(url, timeout=5)
        data = response.json()
        deger = int(data['data'][0]['value'])
        isim = data['data'][0]['value_classification']
        return deger, isim
    except:
        return None, None

def destek_direnc(df):
    fiyatlar = df['Close'].tail(50)
    direnc = []
    destek = []
    for i in range(2, len(fiyatlar)-2):
        if fiyatlar.iloc[i] > fiyatlar.iloc[i-1] and fiyatlar.iloc[i] > fiyatlar.iloc[i+1]:
            direnc.append(fiyatlar.iloc[i])
        if fiyatlar.iloc[i] < fiyatlar.iloc[i-1] and fiyatlar.iloc[i] < fiyatlar.iloc[i+1]:
            destek.append(fiyatlar.iloc[i])
    return sorted(destek)[-3:] if destek else [], sorted(direnc)[:3] if direnc else []
def ml_model_egit(df):
    df = df.copy()
    
    # Özellikler
    df['RSI_onceki'] = df['RSI'].shift(1)
    df['MACD_fark'] = df['MACD'] - df['MACD_signal']
    df['BB_pozisyon'] = (df['Close'] - df['BB_lower']) / (df['BB_upper'] - df['BB_lower'])
    df['Hacim_oran'] = df['Volume'] / df['Volume'].rolling(20).mean()
    df['Fiyat_degisim'] = df['Close'].pct_change()
    df['MA50_uzaklik'] = (df['Close'] - df['MA50']) / df['MA50']
    
    # Hedef: 7 gün sonra %3 üstünde mi?
    df['Hedef'] = (df['Close'].shift(-7) > df['Close'] * 1.03).astype(int)
    
    ozellikler = ['RSI', 'RSI_onceki', 'MACD_fark', 'BB_pozisyon', 
                  'Hacim_oran', 'Fiyat_degisim', 'MA50_uzaklik']
    
    df = df.dropna()
    print("Dropna sonrası veri:", len(df))

    if len(df) < 70:
        print("Veri yetersiz!")
        return None, None
    
    X = df[ozellikler]
    y = df['Hedef']
    
    # Son 20 gün test, geri kalanı eğitim
    X_train = X.iloc[:-20]
    y_train = y.iloc[:-20]
    X_test = X.iloc[-1:]
    
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)
    
    model = RandomForestClassifier(n_estimators=100, random_state=42)
    model.fit(X_train_scaled, y_train)
    
    tahmin_olasilik = model.predict_proba(X_test_scaled)[0][1]
    tahmin = "🤖 AL" if tahmin_olasilik > 0.6 else "🤖 SAT/BEKLE"
    
    return tahmin, tahmin_olasilik, model

def sinyal_hesapla(df):
    son = df.iloc[-1]
    onceki = df.iloc[-2]
    oylar = []

    # Trend filtresi — MA200 altındaysa hiç AL sinyali verme
    trend_yukari = son['Close'] > son['MA200'] if not pd.isna(son['MA200']) else True

    # RSI — çok sert eşik
    if son['RSI'] < 30:
        oylar.append(('RSI', 'AL'))
    elif son['RSI'] > 70:
        oylar.append(('RSI', 'SAT'))
    else:
        oylar.append(('RSI', 'NÖTR'))

    # MACD kesişim
    if son['MACD'] > son['MACD_signal'] and onceki['MACD'] <= onceki['MACD_signal']:
        oylar.append(('MACD', 'AL'))
    elif son['MACD'] < son['MACD_signal'] and onceki['MACD'] >= onceki['MACD_signal']:
        oylar.append(('MACD', 'SAT'))
    else:
        oylar.append(('MACD', 'NÖTR'))

    # Bollinger
    if son['Close'] < son['BB_lower']:
        oylar.append(('Bollinger', 'AL'))
    elif son['Close'] > son['BB_upper']:
        oylar.append(('Bollinger', 'SAT'))
    else:
        oylar.append(('Bollinger', 'NÖTR'))

    # MA50
    if son['Close'] > son['MA50']:
        oylar.append(('MA50', 'AL'))
    else:
        oylar.append(('MA50', 'SAT'))

    # Hacim
    ort_hacim = df['Volume'].rolling(20).mean().iloc[-1]
    if son['Volume'] > ort_hacim * 1.5:
        oylar.append(('Hacim', 'AL'))
    else:
        oylar.append(('Hacim', 'NÖTR'))

    # Çoklu zaman dilimi — haftalık RSI
    haftalik = df['Close'].resample('W').last()
    delta_h = haftalik.diff()
    gain_h = delta_h.clip(lower=0)
    loss_h = delta_h.clip(upper=0).abs()
    rs_h = gain_h.rolling(14).mean() / loss_h.rolling(14).mean()
    rsi_haftalik = (100 - (100 / (1 + rs_h))).iloc[-1]

    if rsi_haftalik < 35:
        oylar.append(('Haftalık RSI', 'AL'))
    elif rsi_haftalik > 65:
        oylar.append(('Haftalık RSI', 'SAT'))
    else:
        oylar.append(('Haftalık RSI', 'NÖTR'))

    al = sum(1 for _, o in oylar if o == 'AL')
    sat = sum(1 for _, o in oylar if o == 'SAT')

    # Trend filtresi uygula
    if al >= 3 and trend_yukari:
        karar = "🟢 GÜÇLÜ AL"
    elif al >= 2 and trend_yukari:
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
# ML Tahmini
df_lstm = df.copy()
with st.spinner("🧠 LSTM modeli eğitiliyor..."):
    lstm_tahmin_sonuc, lstm_olasilik = lstm_tahmin(df_lstm)

if lstm_tahmin_sonuc:
    c1b, c2b = st.columns(2)
    c1b.metric("🧠 LSTM Tahmini", lstm_tahmin_sonuc)
    c2b.metric("📊 LSTM Güven", f"%{lstm_olasilik*100:.1f}")
    if lstm_olasilik > 0.55:
        st.success(f"🧠 LSTM %{lstm_olasilik*100:.1f} güvenle yükseliş bekliyor!")
    else:
        st.error(f"🧠 LSTM %{(1-lstm_olasilik)*100:.1f} güvenle düşüş bekliyor!")

with st.spinner("🤖 AI modeli eğitiliyor..."):
    ml_tahmin, ml_olasilik = ml_model_egit(df)

df_lstm = df.dropna().copy()
with st.spinner("🧠 LSTM modeli eğitiliyor..."):
    lstm_tahmin_sonuc, lstm_olasilik = lstm_tahmin(df_lstm)
st.write("Debug:", len(df_lstm), lstm_tahmin_sonuc, lstm_olasilik)
if lstm_tahmin_sonuc:
    c1b, c2b = st.columns(2)
    c1b.metric("🧠 LSTM Tahmini", lstm_tahmin_sonuc)
    c2b.metric("📊 LSTM Güven", f"%{lstm_olasilik*100:.1f}")
    if lstm_olasilik > 0.55:
        st.success(f"🧠 LSTM %{lstm_olasilik*100:.1f} güvenle yükseliş bekliyor!")
    else:
        st.error(f"🧠 LSTM %{(1-lstm_olasilik)*100:.1f} güvenle düşüş bekliyor!")

if ml_tahmin:
    c1b, c2b = st.columns(2)
    c1b.metric("🤖 AI Tahmini", ml_tahmin)
    c2b.metric("📊 AI Güven", f"%{ml_olasilik*100:.1f}")
    # Otomatik yorum
st.markdown("### 💬 AI Yorum")
yorumlar = []
if son['RSI'] < 30:
    yorumlar.append(f"📉 RSI {son['RSI']:.1f} — hisse aşırı satılmış, toparlanma gelebilir.")
elif son['RSI'] > 70:
    yorumlar.append(f"📈 RSI {son['RSI']:.1f} — hisse aşırı alınmış, düzeltme gelebilir.")
else:
    yorumlar.append(f"➡️ RSI {son['RSI']:.1f} — nötr bölgede.")

if son['Close'] > son['MA50']:
    yorumlar.append("📈 Fiyat MA50 üstünde — orta vadeli trend yukarı.")
else:
    yorumlar.append("📉 Fiyat MA50 altında — orta vadeli trend aşağı.")

if son['Close'] > son['MA200']:
    yorumlar.append("💪 Fiyat MA200 üstünde — uzun vadeli trend güçlü.")
else:
    yorumlar.append("⚠️ Fiyat MA200 altında — uzun vadeli trend zayıf.")

if son['Close'] < son['BB_lower']:
    yorumlar.append("🔔 Fiyat Bollinger alt bandının altında — güçlü AL bölgesi.")
elif son['Close'] > son['BB_upper']:
    yorumlar.append("🔔 Fiyat Bollinger üst bandının üstünde — SAT bölgesi.")

if ml_tahmin and ml_olasilik > 0.6:
    yorumlar.append(f"🤖 AI modeli %{ml_olasilik*100:.1f} güvenle yükseliş bekliyor.")
elif ml_tahmin:
    yorumlar.append(f"🤖 AI modeli %{ml_olasilik*100:.1f} güvenle düşüş bekliyor.")

for yorum in yorumlar:
    st.write(yorum)
    # Fear & Greed Index (sadece kripto için)
if 'USD' in sembol:
    fg_deger, fg_isim = fear_greed_index()
    if fg_deger:
        st.markdown("### 😱 Fear & Greed Index")
        if fg_deger < 25:
            st.error(f"😱 Aşırı Korku: {fg_deger}/100 — {fg_isim} (Güçlü AL bölgesi!)")
        elif fg_deger < 45:
            st.warning(f"😟 Korku: {fg_deger}/100 — {fg_isim}")
        elif fg_deger < 55:
            st.info(f"😐 Nötr: {fg_deger}/100 — {fg_isim}")
        elif fg_deger < 75:
            st.warning(f"😊 Açgözlülük: {fg_deger}/100 — {fg_isim}")
        else:
            st.error(f"🤑 Aşırı Açgözlülük: {fg_deger}/100 — {fg_isim} (SAT bölgesi!)")

# Destek ve Direnç
st.markdown("### 📊 Destek & Direnç Seviyeleri")
destekler, direncler = destek_direnc(df)

col_d, col_r = st.columns(2)
with col_d:
    st.markdown("**🟢 Destek Seviyeleri**")
    for d in destekler:
        st.write(f"• {d:.2f}")
with col_r:
    st.markdown("**🔴 Direnç Seviyeleri**")
    for r in direncler:
        st.write(f"• {r:.2f}")
if st.button("📲 Telegram'a Gönder"):
    telegram_gonder(f"📈 {sembol}\n🎯 Sinyal: {karar}\n📊 RSI: {rsi:.1f}\n💰 Fiyat: {son['Close']:.2f}")
    st.success("✅ Telegram'a gönderildi!")

# Oylar
st.markdown("### İndikatör Sinyalleri")
cols = st.columns(6)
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
# GEÇMİŞ SİNYAL TESTİ
st.markdown("---")
st.markdown("## 🧪 Geçmiş Sinyal Testi")

test_sembol = st.selectbox("Test için hisse:", ABD + BIST + KRIPTO, key="test")
test_period = st.selectbox("Test periyodu:", ["6mo", "1y", "2y"], key="test_period")

if st.button("🔍 Test Et"):
    with st.spinner("Geçmiş veriler analiz ediliyor..."):
        df_test = yf.Ticker(test_sembol).history(period=test_period)
        df_test = hesapla(df_test)

        sonuclar = []
        for i in range(50, len(df_test) - 7):
            parca = df_test.iloc[:i]
            if len(parca) < 30:
                continue
            try:
                karar_test, _, _ = sinyal_hesapla(parca)
                if 'GÜÇLÜ AL' in karar_test or 'ZAYIF AL' in karar_test or '🔴 SAT' in karar_test:
                    fiyat_giris = df_test['Close'].iloc[i]
                    fiyat_cikis = df_test['Close'].iloc[i + 7]
                    getiri = ((fiyat_cikis - fiyat_giris) / fiyat_giris) * 100
                    sonuclar.append({
                        'Tarih': df_test.index[i].strftime('%Y-%m-%d'),
                        'Giriş Fiyatı': f"{fiyat_giris:.2f}",
                        'Çıkış Fiyatı (7 gün)': f"{fiyat_cikis:.2f}",
                        'Getiri %': f"{getiri:+.2f}%",
                        'Sonuç': '✅ Kar' if getiri > 0 else '❌ Zarar'
                    })
            except:
                pass

        if sonuclar:
            df_sonuc = pd.DataFrame(sonuclar)
            basari = sum(1 for s in sonuclar if '✅' in s['Sonuç'])
            oran = (basari / len(sonuclar)) * 100
            ort_getiri = sum(float(s['Getiri %'].replace('%','').replace('+','')) for s in sonuclar) / len(sonuclar)

            col1, col2, col3 = st.columns(3)
            col1.metric("📊 Toplam Sinyal", len(sonuclar))
            col2.metric("✅ Başarı Oranı", f"%{oran:.1f}")
            col3.metric("📈 Ortalama Getiri", f"%{ort_getiri:.2f}")

            def renk_sonuc(val):
                if '✅' in str(val):
                    return 'background-color: #003320; color: #00ff88'
                elif '❌' in str(val):
                    return 'background-color: #330000; color: #ff4444'
                return ''

            st.dataframe(
                df_sonuc.style.applymap(renk_sonuc, subset=['Sonuç']),
                use_container_width=True
            )
        else:
            st.warning("Bu periyotta GÜÇLÜ AL sinyali bulunamadı. Daha uzun periyot dene!")
# HABER TAKİBİ
st.markdown("---")
st.markdown("## 📰 Son Haberler")

try:
    ticker_obj = yf.Ticker(sembol)
    haberler = ticker_obj.news
    
    if haberler:
        for haber in haberler[:5]:
            icerik = haber.get('content', {})
            baslik = icerik.get('title', 'Başlık yok')
            link = icerik.get('canonicalUrl', {}).get('url', '#')
            kaynak = icerik.get('provider', {}).get('displayName', 'Bilinmiyor')
            tarih = icerik.get('pubDate', '')[:10]
            ozet = icerik.get('summary', '')
            thumbnail = icerik.get('thumbnail', {})

            try:
                baslik = GoogleTranslator(source='auto', target='tr').translate(baslik)
                if ozet:
                    ozet = GoogleTranslator(source='auto', target='tr').translate(ozet[:500])
            except:
                pass

            col_img, col_text = st.columns([1, 3])
            with col_img:
                if thumbnail:
                    resimler = thumbnail.get('resolutions', [])
                    if resimler:
                        st.image(resimler[0]['url'], width=120)
            with col_text:
                st.markdown(f"**[{baslik}]({link})**")
                if ozet:
                    st.write(ozet[:200] + "...")
                st.caption(f"📌 {kaynak} — {tarih}")
            st.markdown("---")
    else:
        st.info("Haber bulunamadı.")
except Exception as e:
    st.warning(f"Hata: {e}")