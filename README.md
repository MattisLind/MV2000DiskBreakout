# MV2000DiskBreakout

Passive disk cable breakout for the MicroVAX 2000 and VAXstation 2000. Open
[`MV2000DiskBreakout.kicad_pro`](MV2000DiskBreakout.kicad_pro) in **KiCad 10**.
This is a prototype sketch, with a schematic and a routed two-layer PCB; it has
not been tested on hardware. The dimensions are provisional and do not claim
to match mounting points inside the computer.

| Board connector | Function | Cable |
| --- | --- | --- |
| J1 | Motherboard J7 disk/floppy interface | 60-way, straight |
| J2 | RX33-compatible floppy | 34-way, straight, DS0 |
| J3 | Shared ST506 control for two disks | 34-way, straight, daisy chain |
| J4 | ST506 drive 0 data | 20-way, point to point |

The controller supports **one floppy and two hard disks**, but **the 60-pin
connector provides data for only the first hard disk**. The second data channel
comes from the motherboard's separate J9 and cables directly to the second
drive, using a longer cable if needed. Both disks share the control cable from
J3. This follows DEC's [technical manual](https://bitsavers.trailing-edge.com/pdf/dec/vax/2000/EK-VTTAA-TM.001_VAXstation_2000_and_MicroVAX_2000_Technical_Manual_Jul1987.pdf),
§2.7 and Tables 3-47/3-49.

The board is **140 × 65 mm**, 1.6 mm thick, with F.Cu and B.Cu only and GND
pours on both sides. Two **5.3 mm NPTH mounting holes for M5** sit at opposite
short ends. Relative to the upper-left board corner their centres are
(7.5, 32.5) and (132.5, 32.5) mm, 125 mm apart. A 12 mm diameter copper keepout
surrounds each hole. Signal traces and clearance are 0.25 mm, with 0.6/0.3 mm
vias. The four vertical, shrouded 2.54 mm IDC headers are arranged in parallel
rows, 15 mm apart. The footprints reserve the full open-arm envelopes of
**12 mm ejector latches**, with **5.2 mm between adjacent courtyards**.
Ordinary box headers and the 9.5 mm latch variants have matching signal pin
holes; optional ejectors need no PCB modification. Use versions without extra
mounting pegs, and check the chosen part's body and latch travel against the
reserved envelope.

![PCB overview](docs/pcb.png)

Use the existing separate drive power harness. There are no power outputs or
terminators on this adapter. The tape/SCSI interface is a separate motherboard
connector and is outside this breakout.

Use straight cables and check pin 1 at both ends. On the shared control cable,
drive 0 selects on **pin 30 (DS3)** and drive 1 on **pin 32 (DS4)**, using
one-based ST506 select numbering. DEC's original expansion adapter swapped
those two lines to allow both drives to use DS3; this board exposes both
selects directly, so the second drive must use DS4. The mapping is documented
in the [original cable reference](https://antinode.info/dec/disk_cable.html).
Keep the control terminator on the last drive only. Do not join the two data
cables together. RX33 mode/speed and pin-34 behaviour must match the drive's
configuration; a PC floppy drive is not automatically compatible.

The board headers mate with female IDC cable plugs. Drives with card-edge
interfaces need the corresponding card-edge cable ends. Verify the actual
connector key orientation and cable continuity before connecting the computer.

The review files are [schematic PDF](docs/schematic.pdf),
[schematic SVG](docs/schematic.svg), [PCB SVG](docs/pcb.svg),
[pinout CSV](pinout.csv), [BOM](docs/bom.csv), and
[design notes and sources](docs/design-notes.md).

ERC, schematic/PCB netlist and connectivity checks, and independent pad/trace/via
clearance and latch-envelope checks pass. The full PCB DRC could not be run
inside the sandbox; see the current
[validation record](docs/validation.txt).

`tools/generate.py --out build/generated` regenerates the initial schematic,
project, placement and router input using KiCad's Python and standard libraries.
It does not reproduce the final routing. `tools/import_route.py` imports a
Specctra session and adds the ground pours. Native KiCad files are the design
to edit; generating into a separate directory preserves those edits.
`tools/check_layout.py` checks the exported XML netlist, mounting geometry,
header compatibility, latch clearances and pad/trace/via clearances. It does
not replace KiCad's full DRC.
