import torch
import torch.nn as nn
import numpy as np
import pandas as pd

class LSTMModel(nn.Module):
    def __init__(self):
        super(LSTMModel, self).__init__()
        self.lstm = nn.LSTM(input_size=5, hidden_size=64, num_layers=2, batch_first=True, dropout=0.2)
        self.fc = nn.Linear(64, 1)
        self.sigmoid = nn.Sigmoid()

    def forward(self, x):
        out, _ = self.lstm(x)
        out = self.fc(out[:, -1, :])
        return self.sigmoid(out)

def lstm_tahmin(df):
    try:
        df = df.copy()
        # Sadece temel kolonları tut
        df = df[['Close', 'High', 'Low', 'Volume', 'RSI', 'MACD', 'MACD_signal', 'BB_upper', 'BB_lower', 'MA20']].dropna()
        print("LSTM veri:", len(df))
        # MA200 kolonunu çıkar, az veriyle çalışsın
        for col in ['MA200']:
            if col in df.columns:
                df = df.drop(columns=[col])
        if len(df) < 30:
            return None, None

        df['RSI_n'] = df['RSI'] / 100
        df['MACD_n'] = (df['MACD'] - df['MACD'].mean()) / (df['MACD'].std() + 1e-8)
        df['BB_n'] = (df['Close'] - df['BB_lower']) / (df['BB_upper'] - df['BB_lower'] + 1e-8)
        df['Vol_n'] = df['Volume'] / df['Volume'].rolling(20).mean()
        df['Close_n'] = df['Close'].pct_change()
        df = df.dropna()

        ozellikler = ['Close_n', 'RSI_n', 'MACD_n', 'BB_n', 'Vol_n']
        veri = df[ozellikler].values

        X, y = [], []
        pencere = 20
        for i in range(pencere, len(veri) - 1):
            X.append(veri[i-pencere:i])
            y.append(1 if veri[i+1][0] > 0 else 0)

        X = torch.FloatTensor(np.array(X, dtype=np.float32))
        if len(X.shape) == 1:
            X = X.unsqueeze(0).unsqueeze(0)
        y = torch.FloatTensor(np.array(y))

        model = LSTMModel()
        optimizer = torch.optim.Adam(model.parameters(), lr=0.001)
        criterion = nn.BCELoss()

        model.train()
        for epoch in range(30):
            optimizer.zero_grad()
            cikti = model(X).squeeze()
            kayip = criterion(cikti, y)
            kayip.backward()
            optimizer.step()

        model.eval()
        with torch.no_grad():
            son_veri = torch.FloatTensor(veri[-pencere:]).unsqueeze(0)
            olasilik = model(son_veri).item()

        tahmin = "🧠 YUKARI" if olasilik > 0.55 else "🧠 AŞAĞI"
        return tahmin, olasilik

    except Exception as e:
        print(f"LSTM Hata: {e}")
        return None, None