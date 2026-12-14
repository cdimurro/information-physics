# Worked Examples

All seven bundled cases are illustrative teaching cases with round, invented
numbers (not empirical measurements, live market quotes, or investment advice).

Run any case from the CLI:

```bash
information-physics examples <case_id>
information-physics examples <case_id> --json | information-physics report --input - --format html --output memo.html
```

## 1. `industrial_heat_pump_matching` (Industrial Energy Telemetry)
- **Bottleneck**: An `F0` steam record omits header temperature (`temperature_basis = "not_stated"`).
- **Insight**: Missing temperature is unidentified, not a cold stream. A calibrated thermocouple on the steam header unlocks exergy-matched heat-pump capex with positive net `MWh_ex` and `MJ/K` Value of Information.

## 2. `data_center_cooling_telemetry` (Data-Center Cooling Telemetry)
- **Bottleneck**: Facility utility bills (`F0`) hide cooling return-water temperature and localized rack hotspots that breach ASHRAE thermal limits.
- **Insight**: A `$6,500` return-header RTD sensor array clears the ASHRAE thermal guardrail, avoids hundreds of `MWh_ex/yr` of cooling waste, and outperforms a `$48,000` thermal CFD study on net dollar VoI. Includes full `measurement_economics` output and multi-party accounts (data-center operator + district-heat partner).

## 3. `copper_circularity` (Material Feedstock Assay)
- **Bottleneck**: Visual sorting pools high-grade e-waste concentrate with uneconomic dilute tailings.
- **Insight**: Inline copper assay telemetry unlocks secondary material recovery with high avoided exergy destruction (`MWh_ex`) and entropy (`MJ/K`).

## 4. `commodity_grade_pricing` (Physical Commodity Assay)
- **Bottleneck**: Pricing a physical concentrate lot on aggregate tonnage (`F0`) pools profitable lots with off-spec impurity-penalty material.
- **Insight**: A `$4,500` inline XRF + moisture assay isolates off-spec lots before smelter intake and captures almost all available Value of Information at a fraction of a `$28,000` referee lab assay.

## 5. `facility_acquisition_diligence` (Real-Asset Diligence)
- **Bottleneck**: A seller pro forma hides roof condition under a hard `1.25x` lender DSCR covenant.
- **Insight**: A free flood insurance re-quote has `EVSI = 0` for the decisive covenant state; an `$8,500` engineering roof core survey resolves the covenant and delivers the highest net Value of Information.

## 6. `wetland_preservation` (Non-Compensatory Guardrail)
- **Bottleneck**: Coarse satellite thumbnails cannot verify whether minimum environmental flow holds.
- **Insight**: Financial cash flow from drainage cannot compensate a breached physical/ecological guardrail (`admissible = False`).

## 7. `open_science_option` (Research Measurement Option)
- **Bottleneck**: A single paper gives noisy signal on reproducibility.
- **Insight**: Small private cash capture belongs to one party while large resilience optionality belongs to society; keeping party accounts separate prevents misallocation.
