import time
from datetime import date, timedelta

SYMBOLES = {"XAUUSD": ("GC=F", 1000, float("inf")),
            "BTCUSD": ("BTC-USD", 10000, float("inf")),
            "EURUSD": ("EURUSD=X", 0.9, 1.3)}


def _openbb(symbole, debut):
    from openbb import obb
    return obb.equity.price.historical(symbole, provider="yfinance",
                                       interval="1h", start_date=debut).to_df()


def _yfinance(symbole, debut):
    import yfinance as yf
    df = yf.Ticker(symbole).history(start=debut, interval="1h")
    df.columns = [c.lower() for c in df.columns]
    return df


def prix(actif):
    symbole, mini, maxi = SYMBOLES[actif]
    debut = date.today() - timedelta(days=30)
    erreur = None
    for essai in range(3):
        for source, lire in (("OpenBB", _openbb), ("yfinance direct", _yfinance)):
            try:
                df = lire(symbole, debut).dropna(subset=["high", "low", "close"])
                if len(df) >= 100 and mini < df["close"].iloc[-1] < maxi:
                    return df, source
                erreur = "données insuffisantes ou hors plage"
            except Exception as e:
                erreur = e
        time.sleep(2 ** essai)
    raise RuntimeError(f"{actif} indisponible : {erreur}")


def atr(df, n=14):
    veille = df["close"].shift()
    tr = (df["high"] - df["low"]).combine((df["high"] - veille).abs(), max)
    tr = tr.combine((df["low"] - veille).abs(), max)
    return float(tr.ewm(alpha=1/n, adjust=False, min_periods=n).mean().iloc[-1])
