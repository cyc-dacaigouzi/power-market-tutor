"""Zero-dependency Model Context Protocol (MCP) Server over stdio (JSON-RPC 2.0)."""

from __future__ import annotations

import json
import sys
from typing import Any

from . import __version__
from .clearing import (
    GeneratorOffer,
    clear_smp,
    clear_three_bus_loop_lmp,
    clear_two_bus_lmp,
)
from .settlement import settle_cfd_spot

TOOLS: list[dict[str, Any]] = [
    {
        "name": "simulate_smp_clearing",
        "description": (
            "Clear a merit-order single-bus electricity market under Uniform Marginal Pricing (SMP). "
            "Returns exact SMP, marginal unit, generator schedule, inframarginal profits, and Pay-as-Bid comparison."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "demand_mw": {"type": "number", "description": "Total inelastic system load in MW."},
                "offers": {
                    "type": "array",
                    "description": "List of generator offers.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "capacity_mw": {"type": "number"},
                            "offer_price": {"type": "number"},
                        },
                        "required": ["name", "capacity_mw", "offer_price"],
                    },
                },
            },
            "required": ["demand_mw", "offers"],
        },
    },
    {
        "name": "simulate_two_bus_lmp",
        "description": (
            "Simulate a 2-bus radial transmission grid (Bus A -> Bus B) and decompose Locational Marginal Prices "
            "(LMP = energy + congestion) and Congestion Rent."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "gen_a_cap_mw": {"type": "number"},
                "gen_a_price": {"type": "number"},
                "gen_b_cap_mw": {"type": "number"},
                "gen_b_price": {"type": "number"},
                "load_b_mw": {"type": "number"},
                "line_ab_limit_mw": {"type": "number"},
            },
            "required": [
                "gen_a_cap_mw",
                "gen_a_price",
                "gen_b_cap_mw",
                "gen_b_price",
                "load_b_mw",
                "line_ab_limit_mw",
            ],
        },
    },
    {
        "name": "simulate_three_bus_loop_lmp",
        "description": (
            "Simulate a 3-bus equal-reactance Kirchhoff loop grid (A, B, C) with thermal limit on Line A->C. "
            "Demonstrates PTDF loop flows and why Bus C LMP can exceed every generator's offer price."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "gen_a_price": {"type": "number"},
                "gen_b_price": {"type": "number"},
                "load_c_mw": {"type": "number"},
                "line_ac_limit_mw": {"type": "number"},
            },
            "required": ["gen_a_price", "gen_b_price", "load_c_mw", "line_ac_limit_mw"],
        },
    },
    {
        "name": "calculate_cfd_spot_settlement",
        "description": (
            "Calculate Chinese electricity spot market settlement combining Mid-to-Long-Term CfD contracts, "
            "Day-Ahead deviation, and Real-Time deviation."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "contract_qty_mwh": {"type": "number"},
                "contract_price": {"type": "number"},
                "day_ahead_qty_mwh": {"type": "number"},
                "day_ahead_price": {"type": "number"},
                "real_time_qty_mwh": {"type": "number"},
                "real_time_price": {"type": "number"},
                "variable_cost": {"type": "number", "default": 0.0},
            },
            "required": [
                "contract_qty_mwh",
                "contract_price",
                "day_ahead_qty_mwh",
                "day_ahead_price",
            ],
        },
    },
]


def call_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Dispatch an MCP tool call and format the result payload."""
    if name == "simulate_smp_clearing":
        offers = [GeneratorOffer(**item) for item in arguments["offers"]]
        data = clear_smp(offers=offers, demand_mw=float(arguments["demand_mw"]))
    elif name == "simulate_two_bus_lmp":
        data = clear_two_bus_lmp(
            gen_a_cap_mw=float(arguments["gen_a_cap_mw"]),
            gen_a_price=float(arguments["gen_a_price"]),
            gen_b_cap_mw=float(arguments["gen_b_cap_mw"]),
            gen_b_price=float(arguments["gen_b_price"]),
            load_b_mw=float(arguments["load_b_mw"]),
            line_ab_limit_mw=float(arguments["line_ab_limit_mw"]),
        )
    elif name == "simulate_three_bus_loop_lmp":
        data = clear_three_bus_loop_lmp(
            gen_a_price=float(arguments["gen_a_price"]),
            gen_b_price=float(arguments["gen_b_price"]),
            load_c_mw=float(arguments["load_c_mw"]),
            line_ac_limit_mw=float(arguments["line_ac_limit_mw"]),
        )
    elif name == "calculate_cfd_spot_settlement":
        data = settle_cfd_spot(
            contract_qty_mwh=float(arguments["contract_qty_mwh"]),
            contract_price=float(arguments["contract_price"]),
            day_ahead_qty_mwh=float(arguments["day_ahead_qty_mwh"]),
            day_ahead_price=float(arguments["day_ahead_price"]),
            real_time_qty_mwh=arguments.get("real_time_qty_mwh"),
            real_time_price=arguments.get("real_time_price"),
            variable_cost=float(arguments.get("variable_cost", 0.0)),
        )
    else:
        raise ValueError(f"Unknown tool: {name}")

    return {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False, indent=2)}]}


def handle_rpc_request(req: dict[str, Any]) -> dict[str, Any] | None:
    """Process a single JSON-RPC 2.0 message according to the MCP specification."""
    method = req.get("method", "")
    req_id = req.get("id")

    if req_id is None:
        return None  # Notifications do not receive a response

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "power-market-tutor", "version": __version__},
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = req.get("params", {})
        try:
            result = call_tool(params.get("name", ""), params.get("arguments", {}))
            return {"jsonrpc": "2.0", "id": req_id, "result": result}
        except Exception as exc:  # noqa: BLE001
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "isError": True,
                    "content": [{"type": "text", "text": f"Error: {exc}"}],
                },
            }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def main() -> None:
    """Run the stdio MCP server loop."""
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = handle_rpc_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
