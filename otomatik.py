import yfinance as yf
import requests
import schedule
import time

TELEGRAM_TOKEN = "8768126891:AAG0gTkhWPmoJARtjiu1eP_OOlKxJkZ5Uhg"
TELEGRAM_CHAT_ID = "7597543604"

ABD = ['NVDA', 'JPM', 'META', 'VIG', 'V', 'MSFT', 'UNH', 'AAPL', 'AMD']
BIST = ['ASELS.IS', 'TCELL.IS', 'TURSG.IS', 'FROTO.IS', 'TUPRS.IS',
        'TTRAK.IS', 'DOAS.IS', 'CCOLA.IS', 'EKGYO.IS', 'TRGYO.IS',
        'KCHOL.IS', 'THYAO.IS', 'ISGYO.IS']
KRIPTO = ['BTC-USD', 'ETH-USD']

def telegram_gonder(mesaj):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    requests.post(url, data={"chat_id": TELEGRAM_CHAT_ID, "text": mesaj})



    if son['MACD'] > son['MACD_signal'] and onceki['MACD'] <= onceki['MACD_signal']:
        oylar.append('AL')
    elif son['MACD'] < son['MACD_signal'] and onceki['MACD'] >= onceki['MACD_signal']:
        oylar.append('SAT')
    else:
        oylar.append('NÖTR')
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

def tara():
    print("Taranıyor...")
    mesajlar = []
    for h in ABD + BIST + KRIPTO:
        try:
            df = yf.Ticker(h).history(period="6mo")
            df = hesapla(df)
            karar = sinyal_hesapla(df)
            fiyat = df['Close'].iloc[-1]
            rsi_val = df['RSI'].iloc[-1]
            if 'GÜÇLÜ AL' in karar or ('SAT' in karar and 'ZAYIF' not in karar):
                mesajlar.append(f"{karar} → {h.replace('.IS','')} | Fiyat: {fiyat:.2f} | RSI: {rsi_val:.1f}")
        except:
            pass

    if mesajlar:
        telegram_gonder("📊 Günlük Borsa AI Sinyalleri:\n\n" + "\n".join(mesajlar))
        print(f"{len(mesajlar)} sinyal gönderildi!")
    else:
        telegram_gonder("📊 Bugün güçlü sinyal bulunamadı.")
        print("Sinyal yok.")

# Her gün saat 10:00'da çalış
schedule.every().day.at("10:00").do(tara)

print("✅ Otomatik tarama başladı! Her gün 10:00'da çalışacak.")
telegram_gonder("✅ Borsa AI Asistanı başlatıldı! Her gün 10:00'da sinyal gelecek.")

while True:
    schedule.run_pending()
    time.sleep(60)