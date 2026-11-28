import json
import subprocess
import sys

import numpy as np

from neon_desk.data import business_calendar, demo_universe, load_csv
from neon_desk.research import run_cycle, write_report


def _signature(report):
    return [
        (
            row["strategy_id"],
            row["passed"],
            row["failed_gate"],
            row["is_sharpe"],
            row["oos_sharpe"],
            row["deflated_sharpe"],
            row["trades"],
        )
        for row in report["trials"]
    ]


def test_demo_cycle_is_labeled_deterministic_and_parallel_safe(tmp_path):
    markets = demo_universe(seed=7)
    serial = run_cycle(markets, seed=7, demo=True, jobs=1)
    again = run_cycle(markets, seed=7, demo=True, jobs=1)
    parallel = run_cycle(markets, seed=7, demo=True, jobs=7)
    assert serial["demo"] is True
    assert serial["label"] == "演示"
    assert "不是投资建议" in serial["disclaimer"]
    assert "不会自动下单" in serial["disclaimer"]
    assert serial["n_trials"] >= 7
    assert _signature(serial) == _signature(again) == _signature(parallel)
    assert all(item["source"] == "synthetic-demo" for item in serial["universe"])
    assert all("不是历史行情" in item["note"] or "不是真实日历规律" in item["note"] for item in serial["universe"])
    assert sum(stage["dropped"] for stage in serial["funnel"]) + serial["n_survivors"] == serial["n_trials"]
    for stage in serial["funnel"]:
        assert stage["dropped"] == serial["first_fail_counts"][stage["id"]]
    latest = write_report(serial, tmp_path)
    saved = json.loads(latest.read_text(encoding="utf-8"))
    assert saved["cycle_id"] == serial["cycle_id"]
    assert "positions" not in json.dumps(saved)


def test_csv_cycle_is_not_marked_as_the_demo(tmp_path):
    dates, _ = business_calendar(260)
    rows = ["date,close"]
    price = 100.0
    rng = np.random.default_rng(1)
    for day in dates:
        price *= 1.0 + float(np.clip(rng.normal(0.0003, 0.01), -0.2, 0.2))
        rows.append(f"{day},{price:.6f}")
    path = tmp_path / "bars.csv"
    path.write_text("\n".join(rows), encoding="utf-8")
    market = load_csv(path, "SAMPLE")
    assert market.source == "csv"
    report = run_cycle([market], seed=2, demo=False, jobs=1)
    assert report["demo"] is False
    assert report["label"] == "本地研究"
    assert report["universe"][0]["source_label"] == "本地文件"


def test_csv_rejects_bad_files(tmp_path):
    short = tmp_path / "short.csv"
    short.write_text("date,close\n2020-01-02,10\n2020-01-03,11\n", encoding="utf-8")
    try:
        load_csv(short, "X")
        assert False, "short files must be rejected"
    except ValueError as exc:
        assert "252" in str(exc)

    dates, _ = business_calendar(260)
    dup = tmp_path / "dup.csv"
    lines = ["date,close"] + [f"{day},100" for day in dates]
    lines.append(f"{dates[0]},100")
    dup.write_text("\n".join(lines), encoding="utf-8")
    try:
        load_csv(dup, "X")
        assert False, "duplicate dates must be rejected"
    except ValueError as exc:
        assert "重复" in str(exc)


def test_cli_demo_command_writes_a_labeled_report(tmp_path):
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "neon_desk",
            "run",
            "--demo",
            "--seed",
            "7",
            "--jobs",
            "1",
            "--out",
            str(tmp_path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    assert "演示" in completed.stdout
    assert "不是投资建议" in completed.stdout
    saved = json.loads((tmp_path / "latest.json").read_text(encoding="utf-8"))
    assert saved["demo"] is True
    assert saved["label"] == "演示"


def test_business_calendar_skips_weekends():
    dates, weekdays = business_calendar(30)
    assert len(dates) == 30
    assert set(int(day) for day in weekdays) <= {0, 1, 2, 3, 4}
