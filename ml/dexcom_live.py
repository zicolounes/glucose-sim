# Shows my current Dexcom glucose and 30-minute trend. Runs on my computer only.
# Run with: python -m ml.dexcom_live
import os
from datetime import timedelta
from dotenv import load_dotenv


def current_and_trend(readings):
    # glucose now, and how much it changed in the last 30 minutes (same idea as trend_30)
    now = max(readings, key=lambda r: r.datetime)
    target = now.datetime - timedelta(minutes=30)
    before = min(readings, key=lambda r: abs(r.datetime - target))
    if abs(before.datetime - target) > timedelta(minutes=5):
        return now, None
    return now, now.value - before.value


def main():
    # imported here because only this function needs it (GitHub's tests don't install pydexcom)
    from pydexcom import Dexcom
    from pydexcom.errors import DexcomError

    load_dotenv()
    username = os.environ.get("DEXCOM_USERNAME")
    password = os.environ.get("DEXCOM_PASSWORD")
    account_id = os.environ.get("DEXCOM_ACCOUNT_ID")  # optional, for when the email login is refused
    if not username or not password:
        print("Add DEXCOM_USERNAME and DEXCOM_PASSWORD to the .env file first.")
        return

    try:
        if account_id:
            dexcom = Dexcom(account_id=account_id, password=password)
        else:
            dexcom = Dexcom(username=username, password=password)
        readings = dexcom.get_glucose_readings(minutes=60)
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
