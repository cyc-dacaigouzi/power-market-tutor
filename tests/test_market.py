"""Unit tests for SMP, 2-bus/3-bus LMP, CfD settlement, and MCP JSON-RPC protocol."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from power_market_tutor import (
    GeneratorOffer,
    clear_smp,
    clear_three_bus_loop_lmp,
    clear_two_bus_lmp,
    settle_cfd_spot,
)
from power_market_tutor.mcp_server import handle_rpc_request


class TestElectricityMarketSandbox(unittest.TestCase):
    def test_smp_merit_order_clearing(self) -> None:
        offers = [
            GeneratorOffer("Solar", 150, 0),
            GeneratorOffer("Hydro", 150, 120),
            GeneratorOffer("Coal-A", 200, 320),
            GeneratorOffer("Gas", 200, 650),
        ]
        res = clear_smp(offers, demand_mw=420)
        self.assertEqual(res["smp"], 320.0)
        self.assertEqual(res["marginal_unit"], "Coal-A")
        self.assertEqual(res["total_consumer_payment"], 420 * 320)
        # Cost = 150*0 + 150*120 + 120*320 = 56,400
        self.assertEqual(res["total_generation_cost"], 56400.0)
        self.assertEqual(res["total_generator_surplus"], 420 * 320 - 56400)

    def test_two_bus_lmp_uncongested_and_congested(self) -> None:
        uncon = clear_two_bus_lmp(400, 100, 400, 450, load_b_mw=250, line_ab_limit_mw=300)
        self.assertFalse(uncon["congested"])
        self.assertEqual(uncon["lmp"]["bus_a"]["total"], 100.0)
        self.assertEqual(uncon["lmp"]["bus_b"]["total"], 100.0)
        self.assertEqual(uncon["congestion_rent"], 0.0)

        cong = clear_two_bus_lmp(400, 100, 400, 450, load_b_mw=300, line_ab_limit_mw=120)
        self.assertTrue(cong["congested"])
        self.assertEqual(cong["dispatch"]["gen_a_mw"], 120.0)
        self.assertEqual(cong["dispatch"]["gen_b_mw"], 180.0)
        self.assertEqual(cong["lmp"]["bus_a"]["total"], 100.0)
        self.assertEqual(cong["lmp"]["bus_b"]["total"], 450.0)
        # Congestion rent = (450 - 100) * 120 = 42,000
        self.assertEqual(cong["congestion_rent"], 42000.0)

    def test_three_bus_kirchhoff_loop_lmp_exceeds_highest_bid(self) -> None:
        res = clear_three_bus_loop_lmp(
            gen_a_price=100,
            gen_b_price=450,
            load_c_mw=300,
            line_ac_limit_mw=120,
        )
        self.assertTrue(res["congested"])
        # gA = 3*120 - 300 = 60 MW; gB = 240 MW
        self.assertAlmostEqual(res["dispatch"]["gen_a_mw"], 60.0)
        self.assertAlmostEqual(res["dispatch"]["gen_b_mw"], 240.0)
        self.assertAlmostEqual(res["flows_mw"]["line_ac"], 120.0)
        # LMP_C = 2*450 - 100 = 800 > 450!
        self.assertAlmostEqual(res["lmp"]["bus_c"], 800.0)
        # Congestion rent = mu_AC * limit = 3*(450-100) * 120 = 126,000
        self.assertAlmostEqual(res["congestion_rent"], 126000.0)

    def test_cfd_dual_and_triple_settlement_equivalence(self) -> None:
        res = settle_cfd_spot(
            contract_qty_mwh=300,
            contract_price=380,
            day_ahead_qty_mwh=200,
            day_ahead_price=150,
            variable_cost=300,
        )
        # Contract: 300*380 = 114,000; DA dev: (200-300)*150 = -15,000 => Rev = 99,000
        self.assertEqual(res["total_revenue"], 99000.0)
        # Equivalent view: physical 200*150=30,000 + CfD 300*(380-150)=69,000 => 99,000
        self.assertAlmostEqual(
            res["equivalent_cfd_view"]["physical_spot_revenue"]
            + res["equivalent_cfd_view"]["cfd_price_diff_payout"],
            res["total_revenue"],
        )
        # Net profit = 99,000 - 200*300 = 39,000
        self.assertEqual(res["net_profit"], 39000.0)

    def test_mcp_json_rpc_lifecycle(self) -> None:
        init_resp = handle_rpc_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        self.assertIsNotNone(init_resp)
        self.assertEqual(init_resp["result"]["serverInfo"]["name"], "power-market-tutor")

        list_resp = handle_rpc_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        self.assertEqual(len(list_resp["result"]["tools"]), 4)

        call_resp = handle_rpc_request(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "simulate_three_bus_loop_lmp",
                    "arguments": {
                        "gen_a_price": 100,
                        "gen_b_price": 450,
                        "load_c_mw": 300,
                        "line_ac_limit_mw": 120,
                    },
                },
            }
        )
        payload = json.loads(call_resp["result"]["content"][0]["text"])
        self.assertAlmostEqual(payload["lmp"]["bus_c"], 800.0)


if __name__ == "__main__":
    unittest.main()
