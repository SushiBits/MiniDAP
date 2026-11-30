# Experimental tests

These are diagnostic scripts, not a fully automated test suite. The Python HID
client requires Windows and Python 3; OpenOCD fragments also require an
appropriate interface and target configuration supplied by the caller.

Run the host-only checks from the repository root:

```sh
python -m unittest discover -s tests -p "test_*.py"
```

For a boundary case, **physically disconnect the target** first. Even a
malformed packet may drive debug or reset pins, or perform a target transfer.
Select the intended CMSIS-DAP probe before running the test: the Windows HID
client chooses the first matching device. For example:

```sh
python tests/fuzz_case.py --case swd_block_read_16 --target-disconnected
python tests/fuzz_case.py --help
```

Each case reports the request, response, and timing; a response alone is not a
pass/fail assertion about the protocol. HID pads packets to 64 bytes, so cases
named `short` or `nodata` contain zero padding rather than genuinely truncated
reports. A timeout may leave the probe wedged; unplug and reconnect it. Cases
can also alter the probe's clock, mode, or pin state. Do not run these against
a connected target.

The other Python diagnostics and OpenOCD `.cfg` fragments are **not** part of
the host-only check. They can drive pins, communicate with a target, halt or
reset it, and some expect an STM32F1 or missing target-side test firmware.
Read each script before use. `stress_dap.py` no longer writes target RAM, but
its reset mode resets the target and its SWD modes access debug registers.
No target flash programming or mass erase is included.
Some fragment names mention a speed or transport, but these must be selected
separately in the OpenOCD configuration.

The repeated fault and reset loops are consolidated in
`target_fault_loop.cfg` and `target_reset_loop.cfg`. These are STM32F1
diagnostics: provide `-c "set ITERATIONS 50"` and the appropriate interface,
transport, and target configuration. The fault loop deliberately attempts to
read an invalid address; the reset loop repeatedly resets the target.

The repeated flash-dump fragments are consolidated in `dump_flash.cfg`. It
halts the target and reads from address `0x08000000`; it does not program or
erase. Supply the output path and length, alongside your interface and target
configuration, for example from the repository root:

```sh
openocd -f interface/cmsis-dap.cfg -c "transport select swd" \
  -f target/stm32f1x.cfg \
  -c "set DUMP_FILE dump.bin; set DUMP_LENGTH 0x1000" \
  -f tests/dump_flash.cfg
```

Paths are relative to the OpenOCD working directory. Dump files may contain
target firmware; treat them accordingly.
