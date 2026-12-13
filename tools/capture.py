#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Bundle verified pin samples into the offline demo."""
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
traces = {name: json.loads((root / "test/output" / (name + ".json")).read_text())
          for name in ("ethernet", "usb")}
(root / "demo/traces.js").write_text("const traces = " + json.dumps(traces, indent=2) + ";\n")
