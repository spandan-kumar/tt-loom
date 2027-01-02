# Verify the review branch

The physical design is [c14394c](https://github.com/spandan-kumar/tt-loom/tree/c14394c87958177553bda9a25e23ddc76c7b38e0). This review branch adds the write-up and reproduction tools. Start in a full Git checkout so the checker can compare both revisions. Use Python 3.11 or newer. The exhaustive demo check also needs Node.js 20+.

```sh
git clone --branch review/loom https://github.com/spandan-kumar/tt-loom.git
cd tt-loom
python3 verification/review/check.py
node verification/review/demo.mjs
```

The first command after checkout compares the hardware, firmware, tools, tests, demos, workflows and ISA to the built revision. The Node script runs the embedded model in four workers, one byte range each. Using the program words, input levels, observed output levels, enables and returned bytes, it reconstructs the files that drove the original RTL simulation. All three pairs of program and trace hashes must match [the recorded values](expected.json). This verifies the model and data in the HTML. Browser controls are a separate check.

## Start from the RTL

With Icarus Verilog installed, run the [pin comparison](../blind/README.md) directly. The second command recomputes the trace hashes from the protocol generators and requires every observed clock to match. The deliberately altered programs should produce three first-failure witnesses.

```sh
python3 verification/blind/run.py --sample --controls
python3 verification/blind/run.py --controls
python3 verification/blind/bundle --check
python3 verification/review/figure.py
git diff --exit-code -- verification/review/first-reply.svg
```

## Start from the routed artifacts

The [layout run](https://github.com/spandan-kumar/tt-loom/actions/runs/53310362172) and [replay](https://github.com/spandan-kumar/tt-loom/actions/runs/53327072831) each produced a gate simulation report. While the artifacts are retained, use an authenticated GitHub CLI with read access. Run in a fresh checkout or use new output directories.

```sh
gh run download 53310362172 -n tt_submission -D build/review/route
gh run download 53310362172 -n gatelevel_test_results -D build/review/gates
gh run download 53327072831 -n gatelevel_test_results -D build/review/replay
python3 verification/review/check.py \
  --submission build/review/route/tt_submission \
  --results build/review/gates/results.xml build/review/replay/results.xml
```

This checks the build identity, all source inputs, the netlist, nominal SPEF and OASIS hashes, and the physical measurements. Each XML report must contain the 41 expected test names exactly once with no errors, failures or skips. The checker inspects existing reports. To simulate the blind programs on the extracted netlist, follow the [cell model instructions](../blind/README.md#replay-from-the-repository-root).

## Check what is live

```sh
python3 verification/review/check.py --published
```

This compares the deployed [workbench](https://spandan-kumar.github.io/tt-loom/demo/live.html), [blind challenge](https://spandan-kumar.github.io/tt-loom/demo/blind.html) and [viewer layout](https://spandan-kumar.github.io/tt-loom/tinytapeout.oas) to the recorded hashes. A future Pages release may legitimately change the files. The offline checks remain pinned to c14394c.
