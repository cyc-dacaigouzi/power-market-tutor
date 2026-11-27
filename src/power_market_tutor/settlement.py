"""Mid-to-Long-Term Contract for Differences (CfD) & Spot Dual/Triple Settlement."""

from __future__ import annotations

from typing import Any


def settle_cfd_spot(
    contract_qty_mwh: float,
    contract_price: float,
    day_ahead_qty_mwh: float,
    day_ahead_price: float,
    real_time_qty_mwh: float | None = None,
    real_time_price: float | None = None,
    variable_cost: float = 0.0,
) -> dict[str, Any]:
    """Compute Chinese electricity spot market generation-side settlement.

    Formula (Three-part settlement: CfD + Day-Ahead + Real-Time):
        Total Revenue = P_c * Q_c
                      + P_da * (Q_da - Q_c)
                      + P_rt * (Q_rt - Q_da)

    If ``real_time_qty_mwh`` / ``real_time_price`` are omitted, defaults to a clean
    two-settlement (Contract + Spot) breakdown where Q_rt == Q_da.
    """
    q_rt = day_ahead_qty_mwh if real_time_qty_mwh is None else real_time_qty_mwh
    p_rt = day_ahead_price if real_time_price is None else real_time_price

    rev_contract = contract_qty_mwh * contract_price
    dev_da_qty = day_ahead_qty_mwh - contract_qty_mwh
    rev_da_dev = dev_da_qty * day_ahead_price

    dev_rt_qty = q_rt - day_ahead_qty_mwh
    rev_rt_dev = dev_rt_qty * p_rt

    # Equivalent CfD decomposition: Physical spot revenue + Financial CfD payout
    physical_spot_rev = day_ahead_qty_mwh * day_ahead_price + dev_rt_qty * p_rt
    financial_cfd_diff = contract_qty_mwh * (contract_price - day_ahead_price)

    total_revenue = rev_contract + rev_da_dev + rev_rt_dev
    total_variable_cost = q_rt * variable_cost
    net_profit = total_revenue - total_variable_cost

    if p_rt < variable_cost:
        incentive = (
            f"Spot price ({p_rt}) < marginal cost ({variable_cost}): reducing physical output "
            f"saves {round(variable_cost - p_rt, 2)} per MWh while preserving locked CfD gain."
        )
    elif p_rt > variable_cost:
        incentive = (
            f"Spot price ({p_rt}) > marginal cost ({variable_cost}): generating extra MWh "
            f"earns +{round(p_rt - variable_cost, 2)} per MWh above variable cost."
        )
    else:
        incentive = "Spot price equals marginal variable cost: generator is indifferent at the margin."

    return {
        "inputs": {
            "contract_qty_mwh": contract_qty_mwh,
            "contract_price": contract_price,
            "day_ahead_qty_mwh": day_ahead_qty_mwh,
            "day_ahead_price": day_ahead_price,
            "real_time_qty_mwh": q_rt,
            "real_time_price": p_rt,
            "variable_cost": variable_cost,
        },
        "three_part_settlement": {
            "contract_settlement": round(rev_contract, 2),
            "day_ahead_deviation_qty": round(dev_da_qty, 4),
            "day_ahead_deviation_settlement": round(rev_da_dev, 2),
            "real_time_deviation_qty": round(dev_rt_qty, 4),
            "real_time_deviation_settlement": round(rev_rt_dev, 2),
        },
        "equivalent_cfd_view": {
            "physical_spot_revenue": round(physical_spot_rev, 2),
            "cfd_price_diff_payout": round(financial_cfd_diff, 2),
        },
        "total_revenue": round(total_revenue, 2),
        "total_variable_cost": round(total_variable_cost, 2),
        "net_profit": round(net_profit, 2),
        "dispatch_incentive": incentive,
    }
