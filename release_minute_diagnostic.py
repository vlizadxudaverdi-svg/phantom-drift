"""Release-minute diagnostic for intraday price data.

Checks whether the time stamps of a 1-minute price series are aligned with a list of
scheduled release times (e.g. U.S. macro announcements in UTC). In correctly aligned data
the largest absolute 1-minute return around a major release falls in the release minute.
A cluster of peaks at +/-60 minutes signals a one-hour clock error.

Usage
-----
    import pandas as pd
    from release_minute_diagnostic import diagnose, infer_offsets

    prices = pd.read_csv("EURUSD_M1.csv", parse_dates=["time"], index_col="time")  # open, close columns
    releases = pd.to_datetime(pd.read_csv("releases_utc.csv").utc)                 # release times in UTC

    # 1) Does the data, converted with my clock rule, peak at the release minute?
    print(diagnose(prices, releases, to_utc=lambda idx: idx - pd.Timedelta(hours=2)))

    # 2) Which offset (server time = UTC + k hours) fits each release?
    table = infer_offsets(prices, releases)
    print(table.groupby([table.utc.dt.year, "k"]).size().unstack(fill_value=0))
"""
from __future__ import annotations
import numpy as np
import pandas as pd


def _abs_returns(prices: pd.DataFrame) -> pd.Series:
    return ((prices["close"] / prices["open"] - 1.0) * 1e4).abs()


def release_lags(prices: pd.DataFrame, releases, window: int = 90, ratio: float = 8.0,
                 min_bars: int = 50) -> pd.DataFrame:
    """Lag (minutes) between each release and the largest 1-minute move within +/- `window`.

    `prices` must already be indexed in UTC. Only releases with a clear reaction
    (max / median absolute return > `ratio`) are flagged as `clear`.
    """
    r = _abs_returns(prices).sort_index()
    rows = []
    for t in pd.to_datetime(pd.Series(releases)):
        w = r.loc[t - pd.Timedelta(minutes=window): t + pd.Timedelta(minutes=window)]
        if len(w) < min_bars or w.median() == 0:
            continue
        rows.append({"release": t, "lag_min": (w.idxmax() - t).total_seconds() / 60.0,
                     "peak_ratio": w.max() / w.median()})
    out = pd.DataFrame(rows)
    if not out.empty:
        out["clear"] = out.peak_ratio > ratio
    return out


def diagnose(prices: pd.DataFrame, releases, to_utc=None, **kw) -> dict:
    """Summary of the diagnostic. `to_utc` converts the price index to UTC (identity if None)."""
    p = prices.copy()
    if to_utc is not None:
        p.index = to_utc(p.index)
        p = p[~p.index.duplicated()].sort_index()
    lags = release_lags(p, releases, **kw)
    c = lags[lags.clear] if not lags.empty else lags
    if c.empty:
        return {"clear_events": 0}
    return {"clear_events": int(len(c)),
            "share_at_release_minute": float((c.lag_min.abs() <= 1).mean()),
            "share_at_plus_minus_60": float(c.lag_min.abs().between(59, 61).mean()),
            "verdict": ("aligned" if (c.lag_min.abs() <= 1).mean() > 0.5 and c.lag_min.abs().between(59, 61).mean() < 0.05
                        else "check clock: peaks are not at the release minute")}


def infer_offsets(prices: pd.DataFrame, releases, offsets=range(-12, 13), ratio: float = 8.0) -> pd.DataFrame:
    """For each release (UTC) find the whole-hour offset k such that the largest move sits at
    server time t + k hours. Group the result by year and daylight-saving season to recover
    the clock rule of an undocumented server."""
    r = _abs_returns(prices).sort_index()
    rows = []
    for t in pd.to_datetime(pd.Series(releases)):
        sc = {k: r.get(t + pd.Timedelta(hours=k), np.nan) for k in offsets}
        sc = {k: v for k, v in sc.items() if np.isfinite(v)}
        if not sc:
            continue
        k = max(sc, key=sc.get)
        base = r.loc[t + pd.Timedelta(hours=k, minutes=-150): t + pd.Timedelta(hours=k, minutes=150)].median()
        rows.append({"utc": t, "k": k, "move_bp": sc[k], "clear": bool(base and sc[k] > ratio * base)})
    out = pd.DataFrame(rows)
    return out[out.clear] if not out.empty else out
