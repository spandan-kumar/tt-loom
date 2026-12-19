#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Bundle verified pin samples into the offline demo."""
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
traces = {name: json.loads((root / "test/output" / (name + ".json")).read_text())
          for name in ("ethernet", "usb")}
(root / "demo/traces.js").write_text("const traces = " + json.dumps(traces, indent=2) + ";\n")

page = root / "demo/repair.html"
raw = page.read_text()
marker = '<script id="capture" type="application/json">'
first = raw.index(marker) + len(marker)
last = raw.index('</script>', first)
record = json.loads((root / "test/output/repair.json").read_text())
data = json.dumps(record, sort_keys=True).replace("<", "\\u003c")
page.write_text(raw[:first] + data + raw[last:])

page = root / "demo/field.html"
raw = page.read_text()
first = raw.index(marker) + len(marker)
last = raw.index('</script>', first)
record = json.loads((root / "test/output/field.json").read_text())
data = json.dumps(record, sort_keys=True).replace("<", "\\u003c")
page.write_text(raw[:first] + data + raw[last:])
