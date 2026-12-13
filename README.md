# Loom

Two cooperating programmable wire engines on a Tiny Tapeout IHP CMOS5L tile
array. Each runs its own 64-word program and owns four pins. Both see all
eight synchronized inputs. Two independent byte queues connect the engines.

The 40 MHz clock is a design target. See the GDS workflow for physical results.

## Quick start

Install Icarus Verilog and run the following from this directory.

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r test/requirements.txt
tools/test.sh
```

Original Loom sources use the [MIT license](LICENSE-MIT). Template files
retain the [Apache 2.0 license](LICENSE) from
[Tiny Tapeout](https://github.com/TinyTapeout/ttihp-verilog-template).
