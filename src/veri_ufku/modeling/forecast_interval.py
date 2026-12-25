"""How far a forecast can miss: spread by lead time and the points shown on screen.

Every spread is the one-step error seen in the training prefix, carried forward by
the forecasting rule itself, so nothing after the forecast origin is ever read.
"""

import math

import numpy as np
import pandas as pd
from scipy.stats import norm

from veri_ufku.storage.project_model import ProjectError


def spread(one_step, weights):
    """Forecast sd by lead time; weights[i] is the effect of an error after i+1 steps."""
    if not math.isfinite(one_step) or one_step <= 1e-12:
        return None
    carried = np.concatenate([[1.0], np.square(np.asarray(weights, float))])
    return (one_step * np.sqrt(np.cumsum(carried))).tolist()


def root_mean_square(errors, parameters=0):
    errors = np.asarray(errors, float)
    count = len(errors) - parameters
    return float(np.sqrt(np.sum(errors**2) / count)) if count > 0 else math.nan


def naive_sd(history, steps, period=1):
    """Last value (period 1) or last season: only errors one season apart add up."""
    y = np.asarray(history, float)
    lead = np.arange(1, steps)
    return spread(root_mean_square(y[period:] - y[:-period]), lead % period == 0)


def smoothing_sd(fit, steps, trend, period):
    """Additive exponential smoothing; period is 0 without a season."""
    values = fit.params
    level = float(values["smoothing_level"])
    slope = level * float(values["smoothing_trend"]) if trend else 0.0
    season = float(values["smoothing_seasonal"]) if period else 0.0
    lead = np.arange(1, steps)
    weights = level + slope * lead + (season * (lead % period == 0) if period else 0.0)
    parameters = 2 + 2 * bool(trend) + period
    return spread(root_mean_square(fit.resid, parameters), weights)


def recursive_sd(one_step, coefficients, steps):
    """Autoregression fed with its own output; coefficients[0] belongs to lag 1."""
    effect = [1.0]
    for i in range(1, steps):
        effect.append(
            float(
                sum(c * effect[i - k] for k, c in enumerate(coefficients, 1) if k <= i)
            )
        )
    return spread(one_step, effect[1:])


def points(dates, predicted, sd, alpha, actual=None, nonnegative=False):
    """Rows for tables and plots; bounds are None when no spread can be computed."""
    wide = float(norm.ppf(1 - alpha / 2))
    result = []
    for i, (date, value) in enumerate(zip(dates, predicted)):
        value = float(value)
        reach = wide * sd[i] if sd else None
        lower = None if reach is None else value - reach
        if nonnegative and lower is not None:
            lower = max(0.0, lower)
        result.append(
            dict(
                date=date.isoformat(),
                predicted=value,
                actual=None if actual is None else float(actual[i]),
                lower=lower,
                upper=None if reach is None else value + reach,
            )
        )
    return result


def inside(actual, predicted, sd, alpha):
    """How many real values fell inside the band."""
    reach = float(norm.ppf(1 - alpha / 2)) * np.asarray(sd)
    return int(np.sum(np.abs(np.asarray(actual) - np.asarray(predicted)) <= reach))


def check(future, after, horizon):
    """Saved rows after the end of the data; older runs have fewer fields or no rows."""
    if not future:
        return
    if len(future) != horizon:
        raise ProjectError("Kayıtlı ileri tarih tahmini eksik; hesabı yeniden yap.")
    previous = pd.Timestamp(after)
    for p in future:
        date = pd.Timestamp(p["date"])
        low, high = p.get("lower"), p.get("upper")
        if (
            date <= previous
            or p["actual"] is not None
            or not math.isfinite(p["predicted"])
            or (low is None) != (high is None)
            or low is not None
            and not (math.isfinite(high) and low <= p["predicted"] <= high)
        ):
            raise ProjectError("Kayıtlı ileri tarih tahmini bozuk; hesabı yeniden yap.")
        previous = date
