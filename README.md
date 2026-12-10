# Phantom drift: release-minute diagnostic

Code accompanying *"Phantom drift: time-stamp misalignment in retail trading-platform data and
spurious post-announcement returns"*.

Retail platform data (e.g. MetaTrader 5) are stored in undocumented and time-varying server
clocks, and a platform's economic calendar may use another clock. A one-hour error moves the
announcement reaction into later windows and creates a spurious "post-announcement drift"
that survives standard multiple-testing corrections.

`release_minute_diagnostic.py` provides:

* `diagnose(prices, releases, to_utc)` - share of clear reactions that peak in the release
  minute versus one hour away. Aligned data: most peaks at minute 0, almost none at +/-60.
* `infer_offsets(prices, releases)` - the hour offset that best fits each release; grouping
  by year and daylight-saving season recovers the server's clock rule.

Requirements: Python 3.9+, pandas, NumPy.

Inputs: 1-minute bars with `open` and `close`, and a list of release times in UTC (for
example, U.S. CPI, payrolls, retail sales, ISM). Use releases with large surprises.

Raw broker, Dukascopy and CME data are not included because of the providers' terms.
