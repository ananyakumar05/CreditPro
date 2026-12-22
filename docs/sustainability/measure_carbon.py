"""Measure the estimated energy and CO2e of the backend test suite with CodeCarbon.

CodeCarbon is NOT an app dependency. Install it in a separate environment and run:
    <env>/bin/python docs/sustainability/measure_carbon.py [runs]
Offline tracker: no IP or location lookup; the grid is set to India (IND).
"""

import subprocess
import sys
from pathlib import Path

from codecarbon import OfflineEmissionsTracker

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
runs = int(sys.argv[1]) if len(sys.argv) > 1 else 3

for i in range(1, runs + 1):
    tracker = OfflineEmissionsTracker(
        country_iso_code="IND", project_name=f"creditpro-pytest-run-{i}", measure_power_secs=2,
        output_dir=str(Path(__file__).parent), output_file="emissions.csv", log_level="warning",
        allow_multiple_runs=True,
    )
    tracker.start()
    result = subprocess.run([str(BACKEND / ".venv/bin/python"), "-m", "pytest", "-q"], cwd=BACKEND,
                            capture_output=True, text=True)
    kg = tracker.stop()
    d = tracker.final_emissions_data
    print(f"run {i}: {result.stdout.strip().splitlines()[-1]} | {d.duration:.1f}s | "
          f"{d.energy_consumed * 1000:.4f} Wh | {kg * 1000:.4f} gCO2e")
    if result.returncode:
        sys.exit("tests failed")
