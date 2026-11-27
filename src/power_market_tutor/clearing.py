"""Deterministic Electricity Market Clearing Engines (SMP & DC-Flow LMP)."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class GeneratorOffer:
    """Single-block generator offer into the day-ahead or real-time energy market."""

    name: str
    capacity_mw: float
    offer_price: float  # Currency per MWh (can be <= 0 for renewables)


def clear_smp(offers: list[GeneratorOffer], demand_mw: float) -> dict[str, Any]:
    """Clear a single-bus energy market under Uniform Marginal Pricing (SMP).

    Sorts generator offers in merit order (lowest offer price first, preserving
    input order on ties) and dispatches up to ``demand_mw``.
    """
    if demand_mw <= 0:
        raise ValueError("demand_mw must be strictly positive.")
    if not offers:
        raise ValueError("offers list cannot be empty.")

    total_cap = sum(g.capacity_mw for g in offers)
    if demand_mw > total_cap + 1e-9:
        raise ValueError(
            f"Insufficient total generation capacity ({total_cap} MW) to meet demand ({demand_mw} MW)."
        )

    sorted_offers = sorted(offers, key=lambda g: g.offer_price)
    remaining = float(demand_mw)
    smp = sorted_offers[0].offer_price
    marginal_unit = sorted_offers[0].name
    dispatch_schedule: list[dict[str, Any]] = []

    for gen in sorted_offers:
        dispatched = max(0.0, min(float(gen.capacity_mw), remaining))
        remaining -= dispatched
        if dispatched > 1e-9:
            smp = float(gen.offer_price)
            marginal_unit = gen.name
        dispatch_schedule.append(
            {
                "name": gen.name,
                "capacity_mw": float(gen.capacity_mw),
                "offer_price": float(gen.offer_price),
                "dispatched_mw": round(dispatched, 4),
            }
        )

    total_gen_cost = 0.0
    for item in dispatch_schedule:
        mw = item["dispatched_mw"]
        cost = mw * item["offer_price"]
        rev_smp = mw * smp
        item["generation_cost"] = round(cost, 2)
        item["revenue_smp"] = round(rev_smp, 2)
        item["inframarginal_profit"] = round(rev_smp - cost, 2)
        total_gen_cost += cost

    total_consumer_payment = demand_mw * smp
    return {
        "mechanism": "Uniform Marginal Pricing (SMP)",
        "demand_mw": round(float(demand_mw), 4),
        "smp": round(smp, 4),
        "marginal_unit": marginal_unit,
        "total_consumer_payment": round(total_consumer_payment, 2),
        "total_generation_cost": round(total_gen_cost, 2),
        "total_generator_surplus": round(total_consumer_payment - total_gen_cost, 2),
        "pay_as_bid_naive_cost": round(total_gen_cost, 2),
        "dispatch": dispatch_schedule,
    }


def clear_two_bus_lmp(
    gen_a_cap_mw: float,
    gen_a_price: float,
    gen_b_cap_mw: float,
    gen_b_price: float,
    load_b_mw: float,
    line_ab_limit_mw: float,
) -> dict[str, Any]:
    """Clear a lossless 2-bus radial grid (Bus A -> Bus B) and decompose LMPs.

    Bus A hosts generator A; Bus B hosts generator B and inelastic load ``load_b_mw``.
    Transmission line A->B has thermal limit ``line_ab_limit_mw``.
    """
    if load_b_mw <= 0 or line_ab_limit_mw < 0:
        raise ValueError("load_b_mw must be > 0 and line_ab_limit_mw must be >= 0.")

    max_supply_at_b = min(gen_a_cap_mw, line_ab_limit_mw) + gen_b_cap_mw
    if load_b_mw > max_supply_at_b + 1e-9:
        raise ValueError(
            f"Infeasible load ({load_b_mw} MW): max deliverable power at Bus B is {max_supply_at_b} MW."
        )

    if gen_a_price <= gen_b_price:
        max_from_a = min(gen_a_cap_mw, line_ab_limit_mw)
        dispatch_a = min(load_b_mw, max_from_a)
        dispatch_b = load_b_mw - dispatch_a
        flow_ab = dispatch_a

        # Marginal +1 MW injection analysis at Bus A and Bus B
        lmp_a = gen_a_price if dispatch_a < gen_a_cap_mw - 1e-9 else gen_b_price
        if dispatch_b > 1e-9 or (
            abs(flow_ab - line_ab_limit_mw) <= 1e-9 and load_b_mw >= max_from_a - 1e-9
        ):
            lmp_b = gen_b_price if dispatch_b > 1e-9 else gen_a_price
            if abs(flow_ab - line_ab_limit_mw) <= 1e-9 and dispatch_b > 1e-9:
                congested = True
            else:
                congested = False
        else:
            lmp_b = lmp_a
            congested = False
    else:
        dispatch_b = min(load_b_mw, gen_b_cap_mw)
        dispatch_a = load_b_mw - dispatch_b
        flow_ab = dispatch_a
        congested = False
        lmp_b = gen_b_price if dispatch_b < gen_b_cap_mw - 1e-9 else gen_a_price
        lmp_a = gen_a_price if dispatch_a > 1e-9 else lmp_b

    shadow_price_ab = max(0.0, lmp_b - lmp_a)
    load_payment = load_b_mw * lmp_b
    gen_revenue = dispatch_a * lmp_a + dispatch_b * lmp_b
    congestion_rent = load_payment - gen_revenue

    return {
        "topology": "2-Bus Lossless Radial (Bus A -> Bus B)",
        "congested": congested,
        "line_ab_flow_mw": round(flow_ab, 4),
        "line_ab_limit_mw": round(line_ab_limit_mw, 4),
        "line_shadow_price": round(shadow_price_ab, 4),
        "dispatch": {"gen_a_mw": round(dispatch_a, 4), "gen_b_mw": round(dispatch_b, 4)},
        "lmp": {
            "bus_a": {
                "total": round(lmp_a, 4),
                "energy": round(lmp_a, 4),
                "congestion": 0.0,
                "loss": 0.0,
            },
            "bus_b": {
                "total": round(lmp_b, 4),
                "energy": round(lmp_a, 4),
                "congestion": round(lmp_b - lmp_a, 4),
                "loss": 0.0,
            },
        },
        "load_payment": round(load_payment, 2),
        "generator_revenue": round(gen_revenue, 2),
        "congestion_rent": round(congestion_rent, 2),
    }


def clear_three_bus_loop_lmp(
    gen_a_price: float,
    gen_b_price: float,
    load_c_mw: float,
    line_ac_limit_mw: float,
    gen_a_cap_mw: float = 1000.0,
    gen_b_cap_mw: float = 1000.0,
) -> dict[str, Any]:
    """Clear a lossless 3-bus equal-reactance triangle network (A, B, C).

    - Bus A: Cheap generator (offer ``gen_a_price``)
    - Bus B: Expensive generator (offer ``gen_b_price`` >= ``gen_a_price``)
    - Bus C: Load center (``load_c_mw``), reference slack bus
    - Equal reactance X on lines A-B, B-C, and A-C:
      * PTDF of Line A->C for injection at A (withdrawn at C) = +2/3
      * PTDF of Line A->C for injection at B (withdrawn at C) = +1/3
    When Line A->C binds, serving +1 MW at Bus C requires +2 MW from B and -1 MW
    from A so that (2/3)(-1) + (1/3)(+2) = 0 additional flow on A->C, yielding
    the classic counter-intuitive result: ``LMP_C = 2 * gen_b_price - gen_a_price``!
    """
    if load_c_mw <= 0 or line_ac_limit_mw <= 0:
        raise ValueError("load_c_mw and line_ac_limit_mw must be > 0.")
    if gen_b_price < gen_a_price:
        raise ValueError("Expected gen_b_price >= gen_a_price for standard 3-bus loop case.")

    # Minimum possible flow on A->C occurs when all power comes from Bus B: flow_ac = (1/3)*load_c_mw
    if (load_c_mw / 3.0) > line_ac_limit_mw + 1e-9:
        raise ValueError(
            f"Infeasible loop dispatch: even 100% Gen B creates {load_c_mw / 3.0:.2f} MW on Line A->C "
            f"(exceeds limit {line_ac_limit_mw} MW)."
        )

    unconstrained_a = min(load_c_mw, gen_a_cap_mw)
    unconstrained_b = load_c_mw - unconstrained_a
    unconstrained_flow_ac = (2.0 / 3.0) * unconstrained_a + (1.0 / 3.0) * unconstrained_b

    if unconstrained_flow_ac <= line_ac_limit_mw + 1e-9:
        congested = False
        dispatch_a = unconstrained_a
        dispatch_b = unconstrained_b
        base_lmp = gen_a_price if dispatch_b <= 1e-9 else gen_b_price
        lmp_a = lmp_b = lmp_c = base_lmp
        mu_ac = 0.0
    else:
        congested = True
        # Binding constraint: (2/3)*gA + (1/3)*(load - gA) = limit => gA = 3*limit - load
        dispatch_a = 3.0 * line_ac_limit_mw - load_c_mw
        dispatch_b = load_c_mw - dispatch_a
        if dispatch_a < -1e-9 or dispatch_b > gen_b_cap_mw + 1e-9:
            raise ValueError("Generator capacity limits exceeded under binding loop flow.")
        # KKT conditions with Bus C as reference:
        # LMP_A = LMP_C - mu_AC * (2/3) = gen_a_price
        # LMP_B = LMP_C - mu_AC * (1/3) = gen_b_price
        # Subtracting: (1/3) * mu_AC = gen_b_price - gen_a_price => mu_AC = 3 * (gen_b_price - gen_a_price)
        mu_ac = 3.0 * (gen_b_price - gen_a_price)
        lmp_a = gen_a_price
        lmp_b = gen_b_price
        lmp_c = 2.0 * gen_b_price - gen_a_price

    flow_ac = (2.0 / 3.0) * dispatch_a + (1.0 / 3.0) * dispatch_b
    flow_ab = (1.0 / 3.0) * dispatch_a - (1.0 / 3.0) * dispatch_b
    flow_bc = (1.0 / 3.0) * dispatch_a + (2.0 / 3.0) * dispatch_b

    load_payment = load_c_mw * lmp_c
    gen_revenue = dispatch_a * lmp_a + dispatch_b * lmp_b
    congestion_rent = load_payment - gen_revenue  # Equals mu_ac * flow_ac!

    return {
        "topology": "3-Bus Equal-Reactance Kirchhoff Loop (Triangle A-B-C)",
        "congested": congested,
        "ptdf_to_bus_c": {
            "line_ac": {"bus_a": round(2 / 3, 4), "bus_b": round(1 / 3, 4), "bus_c": 0.0},
            "line_ab": {"bus_a": round(1 / 3, 4), "bus_b": round(-1 / 3, 4), "bus_c": 0.0},
            "line_bc": {"bus_a": round(1 / 3, 4), "bus_b": round(2 / 3, 4), "bus_c": 0.0},
        },
        "dispatch": {"gen_a_mw": round(dispatch_a, 4), "gen_b_mw": round(dispatch_b, 4)},
        "flows_mw": {
            "line_ac": round(flow_ac, 4),
            "line_ac_limit": round(line_ac_limit_mw, 4),
            "line_ab": round(flow_ab, 4),
            "line_bc": round(flow_bc, 4),
        },
        "line_ac_shadow_price": round(mu_ac, 4),
        "lmp": {
            "bus_a": round(lmp_a, 4),
            "bus_b": round(lmp_b, 4),
            "bus_c": round(lmp_c, 4),
        },
        "load_payment": round(load_payment, 2),
        "generator_revenue": round(gen_revenue, 2),
        "congestion_rent": round(congestion_rent, 2),
    }
