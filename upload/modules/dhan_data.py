# 📡 Signals → https://194-242-56-10.sslip.io/m/gh
import os
import httpx
import pandas as pd
from datetime import date, timedelta
from dotenv import load_dotenv

load_dotenv()

CLIENT_ID = os.getenv("DHAN_CLIENT_ID")
ACCESS_TOKEN = os.getenv("DHAN_ACCESS_TOKEN")
BASE_URL = "https://api.dhan.co/v2"

def fetch_nifty_historical(days=365):
    today = date.today()
    from_date = today - timedelta(days=days)

    payload = {
        "securityId": "13",
        "exchangeSegment": "IDX_I",
        "instrument": "INDEX",
        "expiryCode": 0,
        "oi": False,
        "fromDate": str(from_date),
        "toDate": str(today)
    }

    headers = {
        "access-token": ACCESS_TOKEN,
        "client-id": CLIENT_ID,
        "Content-Type": "application/json"
    }

    with httpx.Client(verify=False) as client:
        response = client.post(
            f"{BASE_URL}/charts/historical",
            json=payload,
            headers=headers
        )

    print("Status:", response.status_code)
    print("Response:", response.text[:300])

    if response.status_code == 200:
        data = response.json()
        if 'open' in data:
            df = pd.DataFrame({
                'open': data['open'],
                'high': data['high'],
                'low': data['low'],
                'close': data['close'],
                'volume': data['volume'],
                'timestamp': data['timestamp']
            })
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='s')
            df['timestamp'] = df['timestamp'] + pd.Timedelta(hours=5, minutes=30)
            df.set_index('timestamp', inplace=True)
            print(f"Dhan data: {len(df)} fetched!")
            return df
    raise Exception(f"Failed: {response.text[:200]}")