# MiniDAP

MiniDAP is a standalone USB CMSIS-DAP debug probe for SWD and JTAG. It is
derived from the embedded `dap042` probe and uses the
[free-dap](https://github.com/ataradov/free-dap) protocol implementation.
Existing source and linker filenames, including the `dap042.elf` output, are
retained to make upstream merges easier.

The probe exposes a single HID interface with 64-byte reports (CMSIS-DAP v1
USB transport); its CMSIS-DAP protocol version string is `2.0.0`. It does not
provide a CMSIS-DAP v2 bulk interface, CDC serial port, or SWO trace.

## Supported chips

These are probe MCU options, not debug target chips.

| Probe MCU | Status |
|---|---|
| STM32F042F4P6 | Supported on `main` |
| STM32F042F6P6 | Supported on `main` |
| STM32F070F6P6 | Supported on [`feature/stm32f070`](https://github.com/SushiBits/MiniDAP/tree/feature/stm32f070) |
| AT32F425F8P7 | Upcoming |
| MM32L073TW | Upcoming |
| FCM32F042F6P6 | Upcoming |
| CH32V203F8P6 | Upcoming |

## Hardware

The [schematic](hardware/MiniDAP.kicad_sch) describes the current board.
PDF schematics for earlier revisions are available for
[r1p0](hardware/MiniDAP-r1p0.pdf) and [r1p2](hardware/MiniDAP-r1p2.pdf).

| Item | Configuration |
|---|---|
| MCU | STM32F042F4, 16 KiB flash (schematic) |
| Clock | 8 MHz crystal, PLL x6 = 48 MHz; USB clock from PLL |
| USB | `0x0002:0xDA70`, product string `MiniDAP CMSIS-DAP` |
| Target connector | 10-pin ARM Cortex debug connector, SWD or JTAG |
| Level translation | SN74LVC4T774; target-side supply connected to VTref |
| Target reset | Inverting transistor, driven by PB1 |

The USB vendor ID is a legacy ID and is not assigned to this project by the
USB-IF. Use a crystal, not a ceramic resonator: USB full-speed requires the
48 MHz clock to remain within its tolerance across temperature and ageing.

Power the target separately and connect its debug voltage to VTref and its
ground to the probe. Consult the schematic and the level shifter and target
datasheets for voltage limits and connections before attaching a target.
The target-side nRESET is pulled low through a transistor; the reported reset
state is read from the probe's control pin, not measured at the target.
nTRST and SWO are not implemented.

| MCU pin | Function |
|---|---|
| PA0 / PA1 | SWDIO/TMS and SWCLK/TCK level-shifter direction |
| PA2 / PA3 | TDO and TDI level-shifter direction |
| PA4 / PA5 | SWDIO/TMS and SWCLK/TCK |
| PA6 / PA7 | TDO and TDI |
| PB1 | Inverted nRESET control |
| PB8 | Onboard LED, controlled by CMSIS-DAP host status |

## Building

Requires `arm-none-eabi-gcc`, `make`, and Python 3 for the generated IRQ
handler headers. Initialize the submodules, then build:

```sh
git submodule update --init --recursive
make
```

The default `stm32f042x4` memory map limits the image to the schematic's
16 KiB part. To build for a 32 KiB STM32F042F6 instead, use
`make MEMORY_LD=stm32f042x6`. If changing build options, clean or use a
fresh build directory first: make does not track changes to command-line
flags. The ELF is `dap042.elf`; `make hex`, `make bin`, `make size`, and
`make clean` are also available. `make distclean` additionally removes the
generated handler headers.

## Tests

The experimental scripts in [tests](tests/README.md) include CMSIS-DAP
boundary cases and target-dependent diagnostics. Hardware tests are opt-in:
disconnect any target before running the probe boundary cases, and review the
instructions and warnings before running target diagnostics.

## OpenOCD

Select the HID backend and the probe's VID/PID. For example, with an
AT32F403A and a compatible OpenOCD build:

```sh
openocd -f interface/cmsis-dap.cfg \
  -c "cmsis-dap backend hid" \
  -c "cmsis-dap vid_pid 0x0002 0xda70" \
  -c "transport select swd" \
  -f target/artery/at32f4x.cfg \
  -c "adapter speed 1000"
```

Change `swd` to `jtag` for JTAG, and use the appropriate target configuration
for other devices. To save a debug log, add `-d3 -l openocd.log`. OpenOCD
initialization accesses debug registers; commands to program, erase, or reset
the target are separate and may alter its state.

## Implementation and limitations

- `src/dap.c` and `include/dap.h` implement the CMSIS-DAP protocol;
  `include/dap_config.h` maps it to the board pins and timing.
- `src/usbmain.c`, `src/usbhid.c`, and `contrib/libusb_stm32` implement
  the HID transport. The USB interrupt moves data; the main loop processes
  commands, with one request in flight.
- Timing constants were inherited from the embedded probe's `-Og` calibration,
  not verified for this board. Measure SWCLK/TCK on MiniDAP before relying on
  reported rates, especially after hardware, clock, compiler, or optimization
  changes. Communication at 1 MHz has been checked with an AT32F403A.
- `DAP_TransferBlock` is limited by the report size (15 words read, 14
  written). `DAP_JTAG_IDCODE` is unreliable on multi-TAP chains; hosts can
  use `DAP_JTAG_Sequence` instead. A wedged command requires a probe replug.

### Differences from upstream free-dap

- `DAP_SWJ_Pins` interprets `Wait` as microseconds.
- `DAP_SWJ_Clock` rejects 0 Hz; `DAP_SWJ_Sequence` treats a zero length as
  256 bits.
- `DAP_TransferBlock` rejects counts that do not fit the HID report.
- `DAP_{JTAG,SWD}_Sequence` rejects requests whose results will not fit before
  driving the clock.
- The USB glue replaces buffer-overrun responses with a minimal valid response
  for the command, using `dap_build_error_response()`.

## License

BSD 3-Clause; see [LICENSE.md](LICENSE.md). `src/dap.c`, `include/dap.h`,
and the original `include/dap_config.h` are copyright Alex Taradov
(free-dap). `contrib/libusb_stm32` is Apache 2.0, copyright Dmitry
Filimonchuk. The CMSIS device headers under `contrib/platform` are
STMicroelectronics'.
