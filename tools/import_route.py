#!/usr/bin/env python3
"""Import a Specctra session and add GND pours to both copper layers.

Usage: <kicad-python> tools/import_route.py input.kicad_pcb route.ses output.kicad_pcb
Run KiCad DRC with --refill-zones --save-board afterwards to fill the pours.
"""

from pathlib import Path
import sys

from generate import BOARD_LEFT, BOARD_TOP, BOARD_WIDTH, BOARD_HEIGHT

try:
    import pcbnew as pcb
except ImportError:
    sys.path.append('/Applications/KiCad/KiCad.app/Contents/SharedSupport/scripting/plugins')
    import pcbnew as pcb


def xy(x,y):
    return pcb.VECTOR2I(pcb.FromMM(x),pcb.FromMM(y))


def main():
    if len(sys.argv)!=4:
        raise SystemExit(__doc__)
    source,session,dest=map(Path,sys.argv[1:])
    project_path=source.with_suffix('.kicad_pro')
    project=project_path.read_bytes() if project_path.exists() else None
    b=pcb.LoadBoard(str(source))
    if any(not z.GetIsRuleArea() for z in b.Zones()):
        raise SystemExit('Input already has copper pours; use the initial placement board.')
    assert pcb.ImportSpecctraSES(b,str(session)), 'Session import failed'
    ground=b.FindNet('/GND')
    assert ground is not None
    for layer in [pcb.F_Cu,pcb.B_Cu]:
        z=pcb.ZONE(b)
        z.SetLayer(layer)
        z.SetNet(ground)
        z.SetZoneName('GND / '+b.GetLayerName(layer))
        z.SetPadConnection(pcb.ZONE_CONNECTION_THT_THERMAL)
        z.SetLocalClearance(pcb.FromMM(.25))
        z.SetMinThickness(pcb.FromMM(.25))
        z.SetThermalReliefGap(pcb.FromMM(.25))
        z.SetThermalReliefSpokeWidth(pcb.FromMM(.5))
        z.SetIslandRemovalMode(pcb.ISLAND_REMOVAL_MODE_ALWAYS)
        outline=z.Outline()
        outline.NewOutline()
        left,top=BOARD_LEFT+.5,BOARD_TOP+.5
        right,bottom=BOARD_LEFT+BOARD_WIDTH-.5,BOARD_TOP+BOARD_HEIGHT-.5
        for x,y in [(left,top),(right,top),(right,bottom),(left,bottom)]:
            outline.Append(xy(x,y))
        b.Add(z)
    pcb.ZONE_FILLER(b).Fill(b.Zones())
    assert pcb.SaveBoard(str(dest),b)
    # The standalone pcbnew API does not load project rules with LoadBoard.
    # Preserve them when SaveBoard emits its default project settings.
    if project is not None:
        project_path.write_bytes(project)
        dest.with_suffix('.kicad_pro').write_bytes(project)
    print('Imported route and added two ground pours:',dest)


if __name__=='__main__':
    main()
