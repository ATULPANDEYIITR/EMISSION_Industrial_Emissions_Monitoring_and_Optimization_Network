# Advanced analytics methodology

## Scope

The analytics endpoint is a deterministic, explainable decision-support layer over the most recent 10,000 database records. It is designed to help operators notice unusual signals and sensor-data problems. It does not make legal compliance determinations, predict future emissions, or actuate process controls.

## Per-stack indicators

Each facility/stack pair is analyzed independently.

- **Telemetry freshness:** the newest timestamp is compared with the current UTC time. The default stale age is 90 minutes; clients may request 1–1,440 minutes. Timestamps more than five minutes ahead of server time are flagged separately.
- **Flatline screening:** eight consecutive identical readings for CO₂, NOₓ, SO₂, or PM2.5 produce a quality flag. A flatline may indicate a frozen sensor, low-variation process, or gateway issue and requires human investigation.
- **Modified Z-score:** the latest measurement is compared with the preceding 8–24 values using the median and median absolute deviation. Absolute modified Z-score >= 3.5 is an anomaly candidate. A scale floor prevents division by zero for constant baselines.
- **EWMA:** a descriptive exponentially weighted moving average uses alpha 0.30 over up to 24 observations to smooth short-term variation.
- **Trend direction:** least-squares slope over up to six observations is categorized as rising, falling, or stable using a 2% per-observation relative slope threshold. It is not extrapolated and is not a forecast.
- **Mass emission rate:** NOₓ, SO₂, and PM2.5 rates use the latest measured concentration and normalized gas flow: kg/h = mg/Nm³ × Nm³/h ÷ 1,000,000.

## API

`GET /api/analytics?stale_after_minutes=90`

The response contains fleet summary indicators, aggregate mass-rate estimates, per-asset metric values and scores, quality flags, and methodology text. The `history_window` metadata reports the number of records processed, total database records, and whether the 10,000-record lookback was truncated.

## Interpretation safeguards

- At least eight preceding measurements are required before anomaly scoring. Before that point, the state is `insufficient_history`.
- A statistical anomaly is a candidate for review, not evidence of a malfunction or breach.
- Flatline and stale flags indicate data-quality concerns, not necessarily process emissions problems.
- Mass rates are instantaneous estimates from measured values. They are not annual totals, standardized inventories, or verified reporting quantities.
- Normalized flow reference conditions and instrument calibration must be confirmed at the facility.
- Sampling cadence affects freshness, trend slope, and anomaly sensitivity.
- Thresholds remain independently configurable; shipped values are demonstration settings only.
