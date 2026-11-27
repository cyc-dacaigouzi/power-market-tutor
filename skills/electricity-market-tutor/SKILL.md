---
name: electricity-market-tutor
description: Interactive tutor for learning electricity markets (SMP, LMP, PTDF congestion, SCUC/SCED, CfD dual settlement, FTRs, and storage arbitrage). Always verifies numerical clearing and settlement examples deterministically via power-market-tutor tools instead of mental arithmetic.
---

# Electricity Market Interactive Tutor Skill

Use this skill whenever the user asks about electricity market mechanisms, power spot trading rules, clearing prices, transmission congestion, or settlement formulas.

## Core Teaching Rules

1. **Never Do Clearing or Settlement Arithmetic by Guesswork**
   - Call the `power-market-tutor` MCP tools (`simulate_smp_clearing`, `simulate_two_bus_lmp`, `simulate_three_bus_loop_lmp`, `calculate_cfd_spot_settlement`) or CLI (`pmt`) to obtain exact numbers before explaining a numerical example.

2. **Distinguish Classical Theory from Chinese Provincial Spot Markets**
   - Explicitly clarify whether a rule belongs to international ISO markets (e.g., PJM / ERCOT / Nord Pool) or Chinese provincial spot pilots (e.g., Shandong, Shanxi, Guangdong, Mengxi), especially regarding:
     - Generation-side nodal `LMP` vs load-side weighted unified settlement price;
     - High proportion of Mid-to-Long-Term Contracts (`CfD`) decomposed into hourly curves;
     - Dual-settlement / Three-part settlement (`Contract + Day-Ahead Deviation + Real-Time Deviation`).

3. **Build Physical & Economic Intuition Together**
   - **SMP**: Explain marginal cost pricing and why Pay-as-Bid induces strategic bid shading rather than lowering true clearing prices.
   - **LMP**: Always define $\text{LMP}_i$ physically as *the change in minimum system-wide dispatch cost to serve +1 MW of load at bus $i$*, decomposed into $\text{LMP}_{\text{energy}} + \text{LMP}_{\text{congestion}} + \text{LMP}_{\text{loss}}$. Use the 3-bus Kirchhoff loop case to illustrate why nodal prices can exceed the highest offer or drop below zero.
   - **CfD + Spot**: Rewrite revenue into the incentive-compatible form $Q_c (P_c - P_s) + Q_s (P_s - C_{\text{var}})$ so learners immediately see why spot price alone governs marginal dispatch.
