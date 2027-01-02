# Gets my current Dexcom glucose and 30-minute trend. The private page (/me) in api/main.py uses it too.
# Run with: python -m ml.dexcom_live
import os
from datetime import timedelta
from dotenv import load_dotenv
from pydexcom import Dexcom
from pydexcom.errors import DexcomError


def current_and_trend(readings):
    # glucose now, and how much it changed in the last 30 minutes (same idea as trend_30)
    now = max(readings, key=lambda r: r.datetime)
    target = now.datetime - timedelta(minutes=30)
    before = min(readings, key=lambda r: abs(r.datetime - target))
    if abs(before.datetime - target) > timedelta(minutes=5):
        return now, None
    return now, now.value - before.value


def read_dexcom(minutes=60):
    # logs in with the details from .env (or Render's settings) and returns the newest readings (last hour by default)
    username = os.environ.get("DEXCOM_USERNAME")
    password = os.environ.get("DEXCOM_PASSWORD")
    account_id = os.environ.get("DEXCOM_ACCOUNT_ID")  # optional, for when the email login is refused
    if account_id:
        dexcom = Dexcom(account_id=account_id, password=password)
    else:
        dexcom = Dexcom(username=username, password=password)
    return dexcom.get_glucose_readings(minutes=minutes)


def main():
    load_dotenv()
    if not os.environ.get("DEXCOM_USERNAME") or not os.environ.get("DEXCOM_PASSWORD"):
        print("Add DEXCOM_USERNAME and DEXCOM_PASSWORD to the .env file first.")
        return

    try:
        readings = read_dexcom()
    except DexcomError as error:
        print("Dexcom said no:", error)
        return
    if not readings:
        print("Logged in, but there are no readings from the last hour. Is Share turned on?")
        return

    now, trend = current_and_trend(readings)
    print("glucose now:", now.value, "mg/dL at", now.datetime.strftime("%I:%M %p"))
    print("trend_30:", "unknown (no reading from 30 minutes ago)" if trend is None else f"{trend:+d}")


if __name__ == "__main__":
    main()
