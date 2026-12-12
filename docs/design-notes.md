# Design notes, revision 0.2

## Sources and scope

The motherboard signal assignments come from DEC,
[*VAXstation 2000 and MicroVAX 2000 Technical Manual*, EK-VTTAA-TM-001, July 1987](https://bitsavers.trailing-edge.com/pdf/dec/vax/2000/EK-VTTAA-TM.001_VAXstation_2000_and_MicroVAX_2000_Technical_Manual_Jul1987.pdf):

- §2.7, p. 2-13: controller configuration limit of one floppy and two hard disks.
- Table 3-47, pp. 3-235–3-236 (PDF pages 287–288): J7, 60-pin RD/RX connector.
- Table 3-49, p. 3-236 (PDF page 288): J9, expansion disk data connector.
- §3.8.11.6, p. 3-196: floppy drive selection on pin 10 and DEC hard disk selection on pin 30.
- §3.8.13, pp. 3-197–3-198: MFM disk interface and original enclosure/power limits.
- §8.2.2, p. 8-5: RX33 jumper configuration, including mode and termination.

The connector-to-connector mapping is based on Steven M. Schweda's
[*VAXstation 2000 Disk Cables*, 3 June 1999](https://antinode.info/dec/disk_cable.html),
particularly cable 17-01107-02. The breakout moves the two hard-disk select
lines to the first and second ST506 select positions, as defined in
[Seagate's ST251 OEM Manual, Table 1](https://www.bitsavers.org/pdf/seagate/mfm/ST-251/36016-001A_ST251_OEM_Manual_198511.pdf#page=15).
[VaxArchive's pinout](https://www.vaxarchive.org/hardware/vs2000/index.html)
was used as a secondary cross-check of the motherboard connections.

This adapter replaces the passive fan-out wiring. It does not emulate drives,
alter the controller, supply drive power, or implement the original external
50-pin D connector. Drive 1 data cables directly from motherboard J9 to the
drive, using a longer cable if required; it does not pass through this board.
Both hard disks still share the control cable from J3.
The separate SCSI/tape connector is not part of the 60-pin disk interface.

## Pin mapping

`../pinout.csv` lists every pin, including all grounds and deliberately
unconnected pins. Signal names retain their DEC meaning; this adapter changes
neither polarity nor voltage. P/N suffixes identify differential MFM pairs.

| Floppy J2 pin | Host J1 pin | Signal |
| ---: | ---: | --- |
| 2 | 2 | LOSPEED |
| 8 | 4 | RXINDEX |
| 10 | 6 | RXSEL0 |
| 16 | 10 | MORON / motor on |
| 18 | 12 | RXDIR |
| 20 | 14 | RXSTEP |
| 22 | 16 | RXWD |
| 24 | 18 | RXWRGT |
| 26 | 20 | RXTK00 |
| 28 | 22 | WRTPROT |
| 30 | 24 | RXRDATA |
| 32 | 26 | RXHSEL0 |
| 34 | 28 | RXRDY |

J2 odd pins are GND; 4, 6, 12 and 14 are NC. The original cable carries
motherboard NC pin J7.8 to floppy pin 12; this board leaves both isolated.
The signal called RXRDY in DEC's table is preserved on pin 34; confirm the
drive's ready/change mode using its manual. Pin 2 is the RX33 speed/mode
signal. No PC cable twist or generic PC drive conversion is implemented.

| Control J3 pin | Host J1 pin | Signal |
| ---: | ---: | --- |
| 2 | 29 | RDHSEL3 |
| 4 | 30 | RDHSEL2 |
| 6 | 32 | RDWRGT |
| 8 | 33 | SKCOMPL |
| 10 | 35 | RDTK00 |
| 12 | 36 | WRTFAULT |
| 14 | 38 | RDHSEL0 |
| 18 | 39 | RDHSEL1 |
| 20 | 41 | RDINDEX |
| 22 | 42 | RDRDY |
| 24 | 44 | RDSTEP |
| 26 | 45 | RDSEL0, DUA0, first jumper position |
| 28 | 47 | RDSEL1, DUA1, second jumper position |
| 34 | 49 | RDDIR |

J3 odd pins are GND. Pins 16, 30 and 32 are NC. For DUA0 and DUA1, use DS0
and DS1 on drives labeled DS0–DS3, or DS1 and DS2 on drives labeled DS1–DS4.
Use the jumper that selects the documented physical pin for each drive.
The factory harness selects both drives on pin 30 at the drive end by swapping
pins 30 and 32 on the expansion branch. Rejumper drives from the factory
configuration for this breakout. Both drives share one straight daisy-chain
control cable with termination at the final drive.

| Drive data J4 pin | Host J1 pin | Signal |
| ---: | ---: | --- |
| 1 | 50 | Drive selected acknowledge |
| 13 | 55 | MFM write + |
| 14 | 56 | MFM write − |
| 17 | 58 | MFM read + |
| 18 | 59 | MFM read − |

J4 pins 2, 4, 6, 8, 10, 11, 12, 15, 16, 19 and 20 are GND; pins 3,
5, 7 and 9 are NC. The original 60-way cable takes motherboard NC pins
52/53 to data pins 5/9; this board leaves all four isolated. Extra ground
pins are connected to the common ground planes instead of being omitted
as they were in portions of the original ribbon cable.

For the separate drive 1 cable, motherboard J9 signal pins 1, 13, 14, 17
and 18 go to the corresponding drive data pins. Preserve the original cable's
ground and reserved-pin wiring: J9 pin 7 carries +5 V and is omitted from the
original expansion drive data connection. This cable is external to the PCB.

## Mechanical and electrical assumptions

- Rectangular 140 × 65 mm board, nominal 1.6 mm FR4 and two copper layers.
- Two 5.3 mm unplated M5 holes, centred 7.5 mm from each short edge and
  32.5 mm from each long edge. Hole spacing is 125 mm. Copper is excluded
  within a 6 mm radius on both sides to leave room for screw heads/washers.
- Four parallel connector rows with 15 mm pitch. The [KiCad IDC footprints](https://kicad.github.io/footprints/Connector_IDC.html)
  use `Latch12.0mm_Vertical` variants, reserving their complete open-arm
  envelopes. Adjacent connector courtyards are 5.2 mm apart. All courtyards
  fit within the board, clear of the 12 mm M5 hardware keepouts.
- The 12 mm and 9.5 mm ejector variants and ordinary box headers have the
  same numbered signal-pad positions and 1 mm drills. Plain headers can be
  fitted instead of ejector headers. This layout uses the variants without
  extra mounting pegs; verify the selected manufacturer's body and full
  latch travel against the reserved courtyard. It does not claim to fit
  every manufacturer's ejector design.
- 0.25 mm traces/clearance, 0.6 mm vias with 0.3 mm drills; 0.5 mm copper
  edge clearance. Both sides have GND pours and thermal connections.
- No added pull-ups, LEDs or control termination. The drive/controller
  electronics provide the interface circuitry and required termination.
- This draft does not claim controlled differential impedance or validated
  signal integrity. Keep the disk cables short and validate with the actual
  controller and drives. The board has not been powered or fitted in a chassis.
- Drive power stays separate. DEC's two-drive configuration uses a powered
  expansion box; the original internal supply is not specified to start two
  hard disks together. The adapter does not replace the original PSU load
  board in a lightly-loaded, diskless system.

## Review artifacts

The native project, schematic, PCB and full pinout are in the repository root.
PDF/SVG previews are in this directory. No fabrication release is implied by
the prototype files. See `validation.txt` for the final automated check results.
