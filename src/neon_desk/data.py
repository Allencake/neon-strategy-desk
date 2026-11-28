"""Market series for the desk.

The built-in symbols are synthetic processes with a planted pattern so the
research cycle has something real to accept or reject. They are not historical
prices, and the dashboard must keep calling them a demo.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import numpy as np

from neon_desk.stats import downsample

MIN_BARS = 252
DEMO_BARS = 12 * 252


@dataclass
class Market:
    symbol: str
    title: str
    close: np.ndarray
    weekdays: np.ndarray
    dates: list[str]
    source: str
    note: str

    def __post_init__(self) -> None:
        self.close = np.asarray(self.close, dtype=float).reshape(-1)
        self.weekdays = np.asarray(self.weekdays, dtype=int).reshape(-1)
        if self.close.shape != self.weekdays.shape:
            raise ValueError(f"{self.symbol} 的价格和星期长度不一致")
        if len(self.dates) != int(self.close.size):
            raise ValueError(f"{self.symbol} 的日期和价格长度不一致")
        if np.any(~np.isfinite(self.close)) or np.any(self.close <= 0):
            raise ValueError(f"{self.symbol} 的价格必须是有限正数")

    @property
    def last(self) -> float:
        return float(self.close[-1])

    @property
    def change(self) -> float:
        if self.close.size < 2:
            return 0.0
        return float(self.close[-1] / self.close[-2] - 1.0)

    def spark(self, points: int = 48) -> list[float]:
        window = self.close[-min(self.close.size, 160) :]
        return downsample(window, points)


def business_calendar(n_bars: int, start: date = date(2014, 1, 6)) -> tuple[list[str], np.ndarray]:
    """Weekday sessions only. The start date is walked forward until `n_bars` exist."""
    if n_bars < 1:
        raise ValueError("K 线数量至少为 1")
    dates: list[str] = []
    weekdays: list[int] = []
    cursor = start
    while len(dates) < n_bars:
        if cursor.weekday() < 5:
            dates.append(cursor.isoformat())
            weekdays.append(cursor.weekday())
        cursor += timedelta(days=1)
    return dates, np.asarray(weekdays, dtype=int)


def _rng(seed: int, stream: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([int(seed), int(stream)]))


def _clip_shock(value: float) -> float:
    return float(np.clip(value, -0.4, 0.4))


def synthetic_trend(n_bars: int, rng: np.random.Generator) -> np.ndarray:
    """Alternating drifts. A slow momentum rule can see them; a coin flip should not."""
    price = np.empty(n_bars, dtype=float)
    price[0] = 100.0
    direction = 1.0
    remaining = int(rng.integers(55, 95))
    for i in range(1, n_bars):
        if remaining <= 0:
            direction *= -1.0
            remaining = int(rng.integers(55, 95))
        shock = _clip_shock(float(rng.normal(direction * 0.00115, 0.0065)))
        price[i] = price[i - 1] * (1.0 + shock)
        remaining -= 1
    return price


def synthetic_range(n_bars: int, rng: np.random.Generator) -> np.ndarray:
    """Ornstein-Uhlenbeck log-price. Deviations fade; they do not trend forever."""
    x = 0.0
    kappa = 0.06
    sigma = 0.014
    price = np.empty(n_bars, dtype=float)
    for i in range(n_bars):
        x = x + kappa * (0.0 - x) + float(rng.normal(0.0, sigma))
        x = float(np.clip(x, -1.2, 1.2))
        price[i] = 100.0 * float(np.exp(x))
    return price


def synthetic_season(n_bars: int, rng: np.random.Generator, weekdays: np.ndarray) -> np.ndarray:
    """Monday and Friday carry an exaggerated planted gap so the cost gate has a job.

    The gap is larger than a real weekday effect. It exists to exercise the
    seasonality agent, not to describe a calendar anomaly in any market.
    """
    drift = {0: -0.0045, 1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0045}
    price = np.empty(n_bars, dtype=float)
    price[0] = 100.0
    for i in range(1, n_bars):
        day = int(weekdays[i])
        shock = _clip_shock(float(rng.normal(drift.get(day, 0.0), 0.0055)))
        price[i] = price[i - 1] * (1.0 + shock)
    return price


def synthetic_chop(n_bars: int, rng: np.random.Generator) -> np.ndarray:
    price = np.empty(n_bars, dtype=float)
    price[0] = 100.0
    for i in range(1, n_bars):
        shock = _clip_shock(float(rng.normal(0.0, 0.01)))
        price[i] = price[i - 1] * (1.0 + shock)
    return price


def demo_universe(seed: int = 7, n_bars: int = DEMO_BARS) -> list[Market]:
    dates, weekdays = business_calendar(n_bars)
    specs = (
        (
            "DEMO-TREND",
            "趋势体制",
            synthetic_trend(n_bars, _rng(seed, 1)),
            "合成数据，埋了交替出现的涨跌段，用来让动量规则接受检验。不是历史行情。",
        ),
        (
            "DEMO-RANGE",
            "均值回归",
            synthetic_range(n_bars, _rng(seed, 2)),
            "合成的均值回归序列。不是历史行情。",
        ),
        (
            "DEMO-SEASON",
            "星期效应",
            synthetic_season(n_bars, _rng(seed, 3), weekdays),
            "合成序列。周一和周五被植入了偏大的涨跌差，用来看季节性规则能不能扛住成本。不是真实日历规律。",
        ),
        (
            "DEMO-CHOP",
            "纯噪声",
            synthetic_chop(n_bars, _rng(seed, 4)),
            "合成白噪声，用来确认没有优势的序列会被关卡挡住。不是历史行情。",
        ),
    )
    return [
        Market(
            symbol=symbol,
            title=title,
            close=close,
            weekdays=weekdays.copy(),
            dates=list(dates),
            source="synthetic-demo",
            note=note,
        )
        for symbol, title, close, note in specs
    ]


def _parse_date(raw: str) -> date:
    text = raw.strip()
    if not text:
        raise ValueError("日期是空的")
    try:
        return date.fromisoformat(text[:10])
    except ValueError as exc:
        raise ValueError(f"无法解析日期 {raw!r}，请使用 YYYY-MM-DD") from exc


def load_csv(path: str | Path, symbol: str) -> Market:
    """Load one symbol. Required columns: date, close. Extra OHLC columns are ignored."""
    file_path = Path(path)
    if not file_path.is_file():
        raise ValueError(f"找不到行情文件 {file_path}")
    symbol = symbol.strip()
    if not symbol:
        raise ValueError("请提供标的名称")
    rows: list[tuple[date, float]] = []
    with file_path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError("CSV 缺少表头，至少需要 date, close")
        fields = {name.strip().lower(): name for name in reader.fieldnames if name}
        if "date" not in fields or "close" not in fields:
            raise ValueError("CSV 至少需要 date 和 close 两列")
        for line_no, row in enumerate(reader, start=2):
            try:
                when = _parse_date(row[fields["date"]])
                close = float(row[fields["close"]])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"第 {line_no} 行无法读取") from exc
            if not np.isfinite(close) or close <= 0:
                raise ValueError(f"第 {line_no} 行的收盘价必须是正数")
            rows.append((when, close))
    if len(rows) < MIN_BARS:
        raise ValueError(f"至少需要 {MIN_BARS} 根 K 线，当前只有 {len(rows)} 根")
    rows.sort(key=lambda item: item[0])
    dates = [item[0] for item in rows]
    if len(set(dates)) != len(dates):
        raise ValueError("CSV 里有重复日期")
    return Market(
        symbol=symbol,
        title=symbol,
        close=np.asarray([item[1] for item in rows], dtype=float),
        weekdays=np.asarray([item[0].weekday() for item in rows], dtype=int),
        dates=[item.isoformat() for item in dates],
        source="csv",
        note="本地 CSV 收盘价。回测只用收盘价，结果仍是研究记录，不是实盘业绩。",
    )
