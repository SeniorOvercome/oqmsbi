import os
import time
import httpx
import pandas as pd
from datetime import date, timedelta
from dotenv import load_dotenv

load_dotenv()

CLIENT_ID    = os.getenv("DHAN_CLIENT_ID")
ACCESS_TOKEN = os.getenv("DHAN_ACCESS_TOKEN")
BASE_URL     = "https://api.dhan.co/v2"
HEADERS = {
    "access-token": ACCESS_TOKEN,
    "client-id"   : CLIENT_ID,
    "Content-Type": "application/json",
}

BATCH_DAYS    = 90
RETRY_DELAY   = 5    # seconds between retries
MAX_RETRIES   = 3    # retry count per batch
BATCH_DELAY   = 2    # seconds between each batch


def get_fyers_auto():
    print(f"✅ Dhan ready — Client: {CLIENT_ID}")
    return {"client_id": CLIENT_ID, "access_token": ACCESS_TOKEN}


def _fetch_batch_with_retry(payload):
    """Fetch one batch — retry on 429 Rate Limit."""
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            with httpx.Client(verify=False) as client:
                resp = client.post(
                    f"{BASE_URL}/charts/intraday",
                    json=payload,
                    headers=HEADERS,
                    timeout=20,
                )

            if resp.status_code == 200:
                data = resp.json()
                if "open" in data and len(data["open"]) > 0:
                    candles = []
                    for j in range(len(data["open"])):
                        candles.append({
                            "timestamp": data["timestamp"][j],
                            "open"     : data["open"][j],
                            "high"     : data["high"][j],
                            "low"      : data["low"][j],
                            "close"    : data["close"][j],
                            "volume"   : data["volume"][j],
                        })
                    return candles, "ok"
                else:
                    return [], "no_data"

            elif resp.status_code == 429:
                wait = RETRY_DELAY * attempt
                print(f"⏳ Rate limit — waiting {wait}s (attempt {attempt}/{MAX_RETRIES})")
                time.sleep(wait)
                continue

            else:
                return [], f"error_{resp.status_code}"

        except Exception as e:
            print(f"❌ Exception: {e}")
            time.sleep(RETRY_DELAY)

    return [], "max_retries"


def fetch_nifty_data(dhan_creds=None, days=365):
    all_data = []
    today    = date.today()
    batches  = (days // BATCH_DAYS) + 1

    print(f"📊 Fetching {days} days NIFTY 5-min data ({batches} batches)...")

    failed_batches = []

    for i in range(batches):
        to_dt   = today - timedelta(days=i * BATCH_DAYS)
        from_dt = to_dt - timedelta(days=BATCH_DAYS)

        if from_dt < today - timedelta(days=1825):
            from_dt = today - timedelta(days=1825)

        payload = {
            "securityId"     : "13",
            "exchangeSegment": "IDX_I",
            "instrument"     : "INDEX",
            "interval"       : "5",
            "oi"             : False,
            "fromDate"       : str(from_dt),
            "toDate"         : str(to_dt),
        }

        print(f"  Batch {i+1}/{batches}: {from_dt} → {to_dt}", end=" ", flush=True)

        candles, status = _fetch_batch_with_retry(payload)

        if status == "ok":
            all_data.extend(candles)
            print(f"✅ {len(candles)} candles")
        elif status == "no_data":
            print("⚠️  no data")
        elif status == "max_retries":
            print(f"❌ Failed after {MAX_RETRIES} retries — skipping")
            failed_batches.append(i + 1)
        else:
            print(f"❌ {status}")
            failed_batches.append(i + 1)

        # Delay between batches — avoid rate limit
        if i < batches - 1:
            time.sleep(BATCH_DELAY)

    if failed_batches:
        print(f"\n⚠️  Failed batches: {failed_batches} — partial data")

    if not all_data:
        raise Exception("❌ Data fetch failed! Token expire ஆச்சா?")

    df = pd.DataFrame(all_data)
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="s")
    df["timestamp"] = df["timestamp"] + pd.Timedelta(hours=5, minutes=30)
    df.set_index("timestamp", inplace=True)
    df = df[~df.index.duplicated(keep="last")]
    df.sort_index(inplace=True)

    print(f"\n✅ Total candles: {len(df)}")
    print(f"   From : {df.index[0]}")
    print(f"   To   : {df.index[-1]}")
    return df