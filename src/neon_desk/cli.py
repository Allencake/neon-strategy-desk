"""Command line for a demo cycle, a CSV cycle, and the local dashboard."""

from __future__ import annotations

import argparse
import sys

from neon_desk import __version__
from neon_desk.config import DISCLAIMER, CostModel, GateThresholds
from neon_desk.data import demo_universe, load_csv
from neon_desk.llm import ModelError, client_from_env
from neon_desk.research import format_summary, run_cycle, write_report


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="neon-desk",
        description="本地量化研究台。七道关卡都通过才把策略交给人。不是投资建议，也不会下单。",
    )
    parser.add_argument("--version", action="version", version=f"neon-strategy-desk {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="跑一轮研究")
    _add_run_args(run)
    dash = sub.add_parser("dashboard", help="打开本地看板")
    _add_dashboard_args(dash)
    demo = sub.add_parser("demo", help="跑一轮演示，然后打开看板")
    _add_run_args(demo)
    _add_dashboard_args(demo)
    return parser


def _add_run_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--demo", action="store_true", help="使用合成演示行情，不访问网络")
    parser.add_argument("--csv", help="本地 CSV，至少包含 date, close")
    parser.add_argument("--symbol", default="CSV", help="CSV 模式下的标的名称")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--out", default="runs", help="结果目录，默认 runs/")
    parser.add_argument("--jobs", type=int, default=7, help="并行进程数。1 为顺序运行")
    parser.add_argument("--model", action="store_true", help="额外向 OpenAI 兼容接口要参数")
    parser.add_argument("--fee-bps", type=float, default=5.0)
    parser.add_argument("--slippage-bps", type=float, default=5.0)
    parser.add_argument("--long-only", action="store_true", help="把空头削成空仓")
    parser.add_argument("--min-trades", type=int, default=None)
    parser.add_argument("--min-is-sharpe", type=float, default=None)
    parser.add_argument("--min-oos-sharpe", type=float, default=None)
    parser.add_argument("--max-drawdown", type=float, default=None, help="小数，0.30 表示 30%%")
    parser.add_argument("--min-dsr", type=float, default=None, help="紧缩夏普概率，例如 0.95")


def _add_dashboard_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--runs", default=None, help="看板读取的结果目录，默认和 --out 相同")


def _thresholds(args: argparse.Namespace) -> GateThresholds:
    base = GateThresholds()
    values = base.to_dict()
    if args.min_trades is not None:
        values["min_trades"] = args.min_trades
    if args.min_is_sharpe is not None:
        values["min_is_sharpe"] = args.min_is_sharpe
    if args.min_oos_sharpe is not None:
        values["min_oos_sharpe"] = args.min_oos_sharpe
    if args.max_drawdown is not None:
        if args.max_drawdown > 1:
            raise ValueError("最大回撤请用小数，例如 0.30 表示 30%。")
        values["max_drawdown"] = args.max_drawdown
    if args.min_dsr is not None:
        values["min_deflated_sharpe"] = args.min_dsr
    return GateThresholds(**values)


def _markets(args: argparse.Namespace):
    if args.demo and args.csv:
        raise ValueError("请只选择一种行情：--demo 或 --csv")
    if args.demo:
        return demo_universe(seed=args.seed), True
    if args.csv:
        return [load_csv(args.csv, args.symbol)], False
    raise ValueError("请加上 --demo 跑合成演示，或用 --csv 提供本地行情。")


def cmd_run(args: argparse.Namespace) -> int:
    markets, demo = _markets(args)
    client = None
    if args.model:
        client = client_from_env()
        if demo:
            print("模型会在合成演示行情上额外提议参数。样本外仍然不参与定参。")
    report = run_cycle(
        markets,
        seed=args.seed,
        thresholds=_thresholds(args),
        costs=CostModel(fee_bps=args.fee_bps, slippage_bps=args.slippage_bps),
        jobs=args.jobs,
        model_client=client,
        demo=demo,
        long_only=args.long_only,
    )
    latest = write_report(report, args.out)
    print(format_summary(report))
    print(f"明细：{latest}")
    return 0


def cmd_dashboard(args: argparse.Namespace) -> int:
    from neon_desk.dashboard.server import serve

    runs = args.runs or getattr(args, "out", None) or "runs"
    host = args.host
    if host not in {"127.0.0.1", "localhost", "::1"}:
        print("警告：看板没有登录。不要把它暴露到公网。", file=sys.stderr)
    print(DISCLAIMER)
    serve(runs, host, args.port)
    return 0


def cmd_demo(args: argparse.Namespace) -> int:
    args.demo = True
    cmd_run(args)
    if args.runs is None:
        args.runs = args.out
    return cmd_dashboard(args)


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            return cmd_run(args)
        if args.command == "dashboard":
            return cmd_dashboard(args)
        if args.command == "demo":
            return cmd_demo(args)
    except (ValueError, ModelError, OSError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    parser.error(f"未知命令 {args.command}")
    return 2
