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
        oylar.append('AL')
    elif son['RSI'] > 65:
        oylar.append('SAT')
    else:
        oylar.append('NÖTR')

    if son['MACD'] > son['MACD_signal'] and onceki['MACD'] <= onceki['MACD_signal']:
        oylar.append('AL')
    elif son['MACD'] < son['MACD_signal'] and onceki['MACD'] >= onceki['MACD_signal']:
        oylar.append('SAT')
    else:
        oylar.append('NÖTR')

    if son['Close'] < son['BB_lower']:
        oylar.append('AL')
    elif son['Close'] > son['BB_upper']:
        oylar.append('SAT')
    else:
        oylar.append('NÖTR')

    if son['Close'] > son['MA50']:
        oylar.append('AL')
    else:
        oylar.append('SAT')

    ort_hacim = df['Volume'].rolling(20).mean().iloc[-1]
    if son['Volume'] > ort_hacim * 1.2:
        oylar.append('AL')
    else:
        oylar.append('NÖTR')

    al = oylar.count('AL')
    sat = oylar.count('SAT')

    if al >= 4:
        return "🟢 GÜÇLÜ AL"
    elif al == 3:
        return "🟡 ZAYIF AL"
    elif sat >= 3:
        return "🔴 SAT"
    else:
        return "⚪ BEKLE"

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