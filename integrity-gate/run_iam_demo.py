"""Run the IAM lifecycle pack on two weekly snapshots of a synthetic portfolio.

Writes:
  data/iam/      components_wk*.csv, signins_wk*.csv (collector inputs),
                 inventory_wk*.csv (collector outputs), support_dates.csv
  outputs/iam/   iam_register.csv, iam_dispositions.csv, iam_summary.md

Usage:  python run_iam_demo.py
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from integritygate import samples_iam as s
from integritygate.engine import carry_forward, run_pack, summarise
from integritygate.iam import IAM_LIFECYCLE, build_iam_frame, recommend_dispositions

ROOT = Path(__file__).parent
DATA, OUT = ROOT / "data" / "iam", ROOT / "outputs" / "iam"


def main() -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    s.SUPPORT.to_csv(DATA / "support_dates.csv", index=False)

    frames, registers = {}, []
    for week, as_of in ((1, s.WEEK1), (2, s.WEEK2)):
        components = s.component_register(week)
        events = s.signin_events(as_of)
        inventory = s.aggregate_signins(components, events, as_of)
        components.to_csv(DATA / f"components_wk{week}.csv", index=False)
        events.to_csv(DATA / f"signins_wk{week}.csv", index=False)
        inventory.to_csv(DATA / f"inventory_wk{week}.csv", index=False)
        frames[week] = build_iam_frame(inventory, s.SUPPORT, as_of)
        registers.append(run_pack(IAM_LIFECYCLE, frames[week], as_of))

    register = carry_forward(registers[0], registers[1])
    dispositions = recommend_dispositions(frames[2])
    summary = summarise(register, {"iam_lifecycle": len(frames[2])})

    register.to_csv(OUT / "iam_register.csv", index=False)
    dispositions.to_csv(OUT / "iam_dispositions.csv", index=False)

    row = summary.iloc[0]
    lines = [
        f"# IAM lifecycle run (synthetic data, week of {s.WEEK2.isoformat()})",
        "",
        f"- Components checked: {row['records_checked']}; without findings: {row['records_clean']}",
        f"- Open findings: {row['open_breaks']} (new this week: {row['new_breaks']}; high severity: {row['high_severity_open']})",
        f"- Resolved since last run: {row['resolved_since_last_run']}",
        "",
        "## Recommended dispositions (the team decides)",
        "",
        "| Component | Product | Disposition | Why | Apps to move first |",
        "|---|---|---|---|---|",
    ]
    for _, d in dispositions.iterrows():
        lines.append(f"| {d['component_id']} | {d['product']} {d['version']} | {d['disposition']} | {d['why']} | {d['phase_out_blockers']} |")
    (OUT / "iam_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(summary.to_string(index=False))
    print()
    print(dispositions[["component_id", "disposition", "why", "phase_out_blockers"]].to_string(index=False))


if __name__ == "__main__":
    main()
