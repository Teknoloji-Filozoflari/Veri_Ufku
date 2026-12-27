"""Small RNN and LSTM forecasters for one series, trained on its past only.

The network learns the change from the last value it sees, so an untrained one
repeats that value. The newest fifth of the training windows decides how many rounds
are enough; a second training then uses every window for that many rounds.
`exports/forecast_python.py` holds the same steps as a script: change both together.
"""

import numpy as np

from veri_ufku.modeling import forecast_interval as band
from veri_ufku.modeling.neural import framework
from veri_ufku.storage.project_model import ProjectError

PATIENCE = 30
# Training windows below this count cannot be split into learning and stopping parts.
MINIMUM_WINDOWS = 24


def network(t, kind, options):
    cell = t.nn.RNN if kind == "rnn" else t.nn.LSTM

    class SeriesNetwork(t.nn.Module):
        def __init__(self):
            super().__init__()
            self.cell = cell(
                1,
                options["hidden"],
                options["layers"],
                batch_first=True,
                dtype=t.float64,
            )
            self.head = t.nn.Linear(options["hidden"], 1, dtype=t.float64)
            t.nn.init.zeros_(self.head.weight)
            t.nn.init.zeros_(self.head.bias)

        def forward(self, window):
            output, _ = self.cell(window.unsqueeze(-1))
            return window[:, -1] + self.head(output[:, -1]).squeeze(-1)

    return SeriesNetwork()


def fit(t, kind, options, seed, x, y, rounds, control, held=None):
    """(network, rounds kept, mean squared error of the held windows)."""
    t.manual_seed(seed)
    model = network(t, kind, options)
    step = t.optim.Adam(model.parameters(), lr=options["learning_rate"])
    square = t.nn.functional.mse_loss

    def held_error():
        with t.no_grad():
            return square(model(held[0]), held[1]).item()

    best, kept = (held_error(), 0) if held else (None, rounds)
    for number in range(1, rounds + 1):
        control.check()
        step.zero_grad()
        loss = square(model(x), y)
        loss.backward()
        t.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        step.step()
        if not np.isfinite(loss.item()):
            raise ProjectError("Ağ kararlı öğrenemedi. Öğrenme hızını küçült.")
        if held:
            error = held_error()
            if error < best:
                best, kept = error, number
            elif number - kept >= PATIENCE:
                break
    return model, kept, best


def predict(kind, history, steps, options, seed, control):
    """(predictions, spread by lead time or None, what the training did)."""
    t = framework()
    lookback = options["lookback"]
    if len(history) < lookback + MINIMUM_WINDOWS:
        raise ProjectError(short_series(lookback))
    threads = t.get_num_threads()
    # One thread is fastest for networks this small and repeats bit for bit.
    t.set_num_threads(1)
    try:
        centre = float(np.mean(history))
        scale = float(np.std(history))
        scale = scale if scale > 1e-12 else 1.0
        scaled = (np.asarray(history, float) - centre) / scale
        windows = np.lib.stride_tricks.sliding_window_view(scaled, lookback + 1)
        x = t.tensor(windows[:, :-1].copy())
        y = t.tensor(windows[:, -1].copy())
        held = max(4, len(y) // 5)
        _, rounds, error = fit(
            t,
            kind,
            options,
            seed,
            x[:-held],
            y[:-held],
            options["epochs"],
            control,
            (x[-held:], y[-held:]),
        )
        model, _, _ = fit(t, kind, options, seed, x, y, rounds, control)
        miss = float(np.sqrt(error))
        # The second path starts with one typical miss; how far it drifts from the
        # first shows what an early error does to later steps.
        paths = t.tensor(np.tile(scaled[-lookback:], (2, 1)))
        with t.no_grad():
            for step in range(steps):
                control.check()
                value = model(paths[:, -lookback:])
                if step == 0:
                    value[1] += miss
                paths = t.cat([paths, value.unsqueeze(1)], dim=1)
        plain, shaken = paths[:, lookback:].numpy()
        if not np.isfinite(paths.numpy()).all():
            raise ProjectError(
                "Ağ geçerli bir tahmin üretemedi. Öğrenme hızını küçült."
            )
        sd = (
            band.spread(miss * scale, (shaken - plain)[1:] / miss)
            if miss > 1e-12
            else None
        )
        return (
            plain * scale + centre,
            sd,
            dict(
                windows=len(y),
                stopping_windows=held,
                rounds=rounds,
                parameters=sum(p.numel() for p in model.parameters()),
                torch=str(t.__version__),
                scaling="mean and sd of the training past only",
                band="one-step misses on the stopping windows, carried forward by the network",
            ),
        )
    finally:
        t.set_num_threads(threads)


def short_series(lookback):
    return (
        f"Seri bu ağ için kısa. {lookback} dönem geriye bakmak için, son sınav ve "
        f"denemeler dışında en az {lookback + MINIMUM_WINDOWS} dönem gerekir. "
        "Geriye bakılan dönemi ya da deneme sayısını azalt."
    )
