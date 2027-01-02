#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Fail a routed build on missing or failed CMOS5L physical measurements."""
import argparse
import csv
import json
import math
from pathlib import Path

CORNERS = ("nom_fast_1p32V_m40C", "nom_typ_1p20V_25C", "nom_slow_1p08V_125C")
VIOLATIONS = (
    "design__max_fanout_violation__count",
    "design__max_cap_violation__count",
    "design__max_slew_violation__count",
    "timing__setup_vio__count",
    "timing__hold_vio__count",
)
FINAL = ("route__drc_errors", "magic__drc_error__count", "design__lvs_error__count",
         "route__antenna_violation__count", "timing__unannotated_net_filtered__count")


def check(folder):
    cfg = json.loads((folder / "resolved.json").read_text())
    with (folder / "stats/metrics.csv").open(newline="") as stream:
        rows = csv.DictReader(stream)
        metrics = {}
        for row in rows:
            key = row["Metric"]
            if key in metrics:
                raise ValueError(f"duplicate metric {key}")
            metrics[key] = row["Value"]

    errors = []
    for key, expected in (("CLOCK_PERIOD", 25), ("MAX_FANOUT_CONSTRAINT", 8),
                          ("RUN_ANTENNA_REPAIR", True),
                          ("CTS_SINK_CLUSTERING_ENABLE", True),
                          ("CTS_SINK_CLUSTERING_SIZE", 4),
                          ("CTS_DISTANCE_BETWEEN_BUFFERS", 65),
                          ("DESIGN_REPAIR_MAX_WIRE_LENGTH", 180)):
        if cfg.get(key) != expected:
            errors.append(f"expected {key}={expected}, got {cfg.get(key)}")
    for key, name in (("PNR_SDC_FILE", "pnr.sdc"), ("SIGNOFF_SDC_FILE", "signoff.sdc")):
        if Path(cfg.get(key) or "").name != name:
            errors.append(f"expected {key} to use {name}")

    def measure(key):
        try:
            value = float(metrics[key])
            if math.isfinite(value):
                return value
        except (KeyError, TypeError, ValueError):
            pass
        errors.append(f"invalid or missing metric {key}")
        return None

    def zero(key):
        value = measure(key)
        if value is not None and value != 0:
            errors.append(f"{key}={value:g}")

    for key in FINAL:
        zero(key)
    for corner in (*CORNERS, None):
        suffix = "__corner:" + corner if corner else ""
        for key in VIOLATIONS:
            zero(key + suffix)
        for kind in ("setup", "hold"):
            key = f"timing__{kind}__ws" + suffix
            slack = measure(key)
            if slack is not None and slack < 0:
                errors.append(f"{key}={slack:g}")
    return errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("submission", type=Path)
    failures = check(parser.parse_args().submission)
    if failures:
        raise SystemExit("\n".join(failures))
    print("PASS CMOS5L fanout, capacitance, slew, setup and hold at three corners")
    print("PASS final DRC, LVS, antenna and filtered annotation checks")
