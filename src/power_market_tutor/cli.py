"""Command-Line Interface for running benchmark electricity market teaching cases."""

from __future__ import annotations

import argparse
import json

from .clearing import (
    GeneratorOffer,
    clear_smp,
    clear_three_bus_loop_lmp,
    clear_two_bus_lmp,
)
from .settlement import settle_cfd_spot


def build_default_smp_case(demand_mw: float) -> dict:
    offers = [
        GeneratorOffer("Solar", 150, 0),
        GeneratorOffer("Hydro", 150, 120),
        GeneratorOffer("Coal-A", 200, 320),
        GeneratorOffer("Coal-B", 200, 400),
        GeneratorOffer("Gas-Peaker", 200, 650),
    ]
    return clear_smp(offers, demand_mw=demand_mw)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="pmt",
        description="Power Market Tutor CLI: SMP, 2-Bus/3-Bus LMP, and CfD Dual Settlement.",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_smp = sub.add_parser("smp", help="Run benchmark 5-generator SMP clearing.")
    p_smp.add_argument("--demand", type=float, default=420.0, help="System demand in MW.")

    p_lmp2 = sub.add_parser("lmp2", help="Run 2-bus radial transmission congestion case.")
    p_lmp2.add_argument("--load", type=float, default=300.0)
    p_lmp2.add_argument("--limit", type=float, default=120.0)

    p_lmp3 = sub.add_parser("lmp3", help="Run 3-bus Kirchhoff loop-flow LMP case.")
    p_lmp3.add_argument("--load", type=float, default=300.0)
    p_lmp3.add_argument("--limit", type=float, default=120.0)

    p_cfd = sub.add_parser("settle", help="Run CfD + Spot dual settlement benchmark.")
    p_cfd.add_argument("--qc", type=float, default=300.0, help="Contract MWh")
    p_cfd.add_argument("--pc", type=float, default=380.0, help="Contract price")
    p_cfd.add_argument("--qs", type=float, default=200.0, help="Spot generation MWh")
    p_cfd.add_argument("--ps", type=float, default=150.0, help="Spot clearing price")
    p_cfd.add_argument("--cost", type=float, default=300.0, help="Variable fuel cost")

    args = parser.parse_args(argv)
    if args.cmd == "smp":
        res = build_default_smp_case(args.demand)
    elif args.cmd == "lmp2":
        res = clear_two_bus_lmp(450, 100, 450, 450, args.load, args.limit)
    elif args.cmd == "lmp3":
        res = clear_three_bus_loop_lmp(100, 450, args.load, args.limit)
    else:
        res = settle_cfd_spot(args.qc, args.pc, args.qs, args.ps, variable_cost=args.cost)

    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
