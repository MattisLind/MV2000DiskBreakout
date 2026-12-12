#!/usr/bin/env python3
"""Generate the initial KiCad schematic and PCB placement, never the final routing.

Run with KiCad's Python (pcbnew required), for example:
  <kicad-python> tools/generate.py --out build/generated
The output directory is mandatory to avoid overwriting an edited design by accident.
"""

import argparse
import csv
import json
import math
import os
from pathlib import Path
import re
import sys
import uuid

try:
    import pcbnew as pcb
except ImportError:
    sys.path.append('/Applications/KiCad/KiCad.app/Contents/SharedSupport/scripting/plugins')
    import pcbnew as pcb

NAME = 'MV2000DiskBreakout'
ROOT_ID = str(uuid.uuid5(uuid.NAMESPACE_URL, 'https://github.com/MattisLind/' + NAME))
REVISION = '0.2'
BOARD_LEFT, BOARD_TOP = 40.0, 50.0
BOARD_WIDTH, BOARD_HEIGHT = 140.0, 65.0
HEADER_STYLE = 'Latch12.0mm_Vertical'
MOUNT_EDGE_OFFSET, MOUNT_KEEPOUT_RADIUS = 7.5, 6.0
MOUNTS = [('H1', BOARD_LEFT + MOUNT_EDGE_OFFSET, BOARD_TOP + BOARD_HEIGHT/2),
          ('H2', BOARD_LEFT + BOARD_WIDTH - MOUNT_EDGE_OFFSET, BOARD_TOP + BOARD_HEIGHT/2)]


def uid(name):
    return str(uuid.uuid5(uuid.UUID(ROOT_ID), name))


def q(s):
    return json.dumps(str(s))


# DEC EK-VTTAA-TM-001, Tables 3-47 and 3-49, pp. 3-235/236.
HOST = {n: 'GND' for n in [1,3,5,7,9,11,13,15,17,19,21,23,25,27,
                           31,34,37,40,43,46,48,51,54,57,60]}
HOST.update({2:'RX_LOSPEED', 4:'RX_INDEX', 6:'RX_SEL0', 10:'RX_MOTOR_ON',
             12:'RX_DIR', 14:'RX_STEP', 16:'RX_WRITE_DATA', 18:'RX_WRITE_GATE',
             20:'RX_TRACK0', 22:'RX_WRITE_PROTECT', 24:'RX_READ_DATA',
             26:'RX_HEAD0', 28:'RX_READY', 29:'RD_HEAD3', 30:'RD_HEAD2',
             32:'RD_WRITE_GATE', 33:'RD_SEEK_COMPLETE', 35:'RD_TRACK0',
             36:'RD_WRITE_FAULT', 38:'RD_HEAD0', 39:'RD_HEAD1', 41:'RD_INDEX',
             42:'RD_READY', 44:'RD_STEP', 45:'RD_SEL0', 47:'RD_SEL1',
             49:'RD_DIR', 50:'RD0_SELECTED', 55:'RD0_WRITE_P', 56:'RD0_WRITE_N',
             58:'RD0_READ_P', 59:'RD0_READ_N'})

# Wire mappings from original cable 17-01107-02, Steven M. Schweda, 1999.
# The breakout routes RDSEL0 and RDSEL1 to the first two ST506 select positions.
FLOPPY_MAP = {2:2, 8:4, 10:6, 16:10, 18:12, 20:14, 22:16,
              24:18, 26:20, 28:22, 30:24, 32:26, 34:28}
CONTROL_MAP = {2:29, 4:30, 6:32, 8:33, 10:35, 12:36, 14:38,
               18:39, 20:41, 22:42, 24:44, 26:45, 28:47, 34:49}
DATA0_MAP = {1:50, 13:55, 14:56, 17:58, 18:59}
FLOPPY = {n:'GND' for n in range(1,35,2)}
FLOPPY.update({n:HOST[h] for n,h in FLOPPY_MAP.items()})
CONTROL = {n:'GND' for n in range(1,35,2)}
CONTROL.update({n:HOST[h] for n,h in CONTROL_MAP.items()})
DATA_GROUNDS = [2,4,6,8,10,11,12,15,16,19,20]
DATA0 = {n:'GND' for n in DATA_GROUNDS}
DATA0.update({n:HOST[h] for n,h in DATA0_MAP.items()})

# ref, pin count, value, schematic x/y, PCB pin-1 x/y, rotation, nets
CONNECTORS = [
    ('J1',60,'HOST J7 / RD-RX 60', 65,95, 73.17,61,90, HOST),
    ('J2',34,'RX33 FLOPPY / 34', 165,75, 89.68,76,90, FLOPPY),
    ('J3',34,'ST506 CONTROL / 34', 280,75, 89.68,91,90, CONTROL),
    ('J4',20,'ST506 DATA 0 / 20', 375,75, 98.57,106,90, DATA0),
]


def library_root():
    for candidate in [os.environ.get('KICAD_LIBRARY_ROOT',''),
                      '/Applications/KiCad/KiCad.app/Contents/SharedSupport',
                      '/usr/share/kicad']:
        path = Path(candidate)
        if (path/'symbols/Connector_Generic.kicad_sym').is_file():
            return path
    raise RuntimeError('Set KICAD_LIBRARY_ROOT to the directory containing symbols/ and footprints/.')


def symbol_block(text, name):
    start = text.index('(symbol ' + q(name))
    depth, quoted, escaped = 0, False, False
    for i in range(start,len(text)):
        c=text[i]
        if quoted:
            if escaped: escaped=False
            elif c=='\\': escaped=True
            elif c=='"': quoted=False
        elif c=='"': quoted=True
        elif c=='(': depth+=1
        elif c==')':
            depth-=1
            if depth==0: return text[start:i+1]
    raise ValueError(name)


def effect(size=1.27, justify=''):
    return '(effects (font (size %g %g))%s)' % (size,size, (' (justify '+justify+')') if justify else '')


def text_note(text, x, y, size=1.5):
    return '(text %s (at %g %g 0) %s (uuid %s))' % (q(text), x,y,effect(size,'left top'),uid('text:'+text))


def schematic(out, lib):
    generic=(lib/'symbols/Connector_Generic.kicad_sym').read_text()
    mechanical=(lib/'symbols/Mechanical.kicad_sym').read_text()
    libs={}
    for n in [10,17,30]:
        name='Conn_02x%02d_Odd_Even' % n
        libs['Connector_Generic:'+name]=symbol_block(generic,name)
    libs['Mechanical:MountingHole']=symbol_block(mechanical,'MountingHole')
    s=['(kicad_sch (version 20250114) (generator "eeschema")',
       '(uuid %s) (paper "A3")' % ROOT_ID,
       '(title_block (title "MicroVAX / VAXstation 2000 disk breakout") (date "2026-12-11") (rev %s)' % q(REVISION),
       '(comment 1 "Passive cable adapter - prototype; verify cable orientation before use")',
       '(comment 2 "%g x %g mm; 2 copper layers; 2 x 5.3 mm NPTH for M5"))' % (BOARD_WIDTH,BOARD_HEIGHT),
       '(lib_symbols']
    for name,block in libs.items():
        s.append(block.replace('(symbol '+q(name.split(':')[1]), '(symbol '+q(name),1))
    s.append(')')
    for ref,count,value,x,y,px,py,angle,nets in CONNECTORS:
        x,y=round(x/1.27)*1.27,round(y/1.27)*1.27
        name='Connector_Generic:Conn_02x%02d_Odd_Even' % (count//2)
        block=libs[name]
        pins=re.findall(r'\(pin passive line\s*\(at ([\d.-]+) ([\d.-]+) ([\d.-]+)\).*?\(number "(\d+)"',block,re.S)
        assert len(pins)==count, (ref,len(pins))
        top=min(y-float(b) for a,b,c,n in pins)-5.08
        fp='Connector_IDC:IDC-Header_2x%02d_P2.54mm_%s' % (count//2,HEADER_STYLE)
        s.extend(['(symbol (lib_id %s) (at %g %g 0) (unit 1)' % (q(name),x,y),
                  '(in_bom yes) (on_board yes) (dnp no) (uuid %s)' % uid(ref),
                  '(property "Reference" %s (at %g %g 0) %s)' % (q(ref),x+1.27,top-2.54,effect()),
                  '(property "Value" %s (at %g %g 0) %s)' % (q(value),x+1.27,top,effect()),
                  '(property "Footprint" %s (at %g %g 0) (effects (font (size 1.27 1.27)) (hide yes)))' % (q(fp),x,y),
                  '(instances (project %s (path %s (reference %s) (unit 1)))))' % (q(NAME),q('/'+ROOT_ID),q(ref))])
        for a,b,c,n in pins:
            a,b,n=float(a),float(b),int(n)
            xx,yy=round(x+a,4),round(y-b,4)
            if n not in nets:
                s.append('(no_connect (at %g %g) (uuid %s))' % (xx,yy,uid('%s.%d.nc'%(ref,n))))
                continue
            left=a<0
            end=round(xx+(-5.08 if left else 5.08),4)
            s.append('(wire (pts (xy %g %g) (xy %g %g)) (stroke (width 0) (type default)) (uuid %s))' % (xx,yy,end,yy,uid('%s.%d.wire'%(ref,n))))
            s.append('(label %s (at %g %g 0) %s (uuid %s))' % (q(nets[n]),end,yy,effect(1.0,'right bottom' if left else 'left bottom'),uid('%s.%d.label'%(ref,n))))
    for ref,x,y in [('H1',345,160),('H2',375,160)]:
        s.append('''(symbol (lib_id "Mechanical:MountingHole") (at %g %g 0) (unit 1)
            (in_bom no) (on_board yes) (dnp no) (uuid %s)
            (property "Reference" %s (at %g %g 0) %s)
            (property "Value" "M5 / 5.3 mm NPTH" (at %g %g 0) %s)
            (property "Footprint" "MountingHole:MountingHole_5.3mm_M5" (at %g %g 0) (effects (font (size 1 1)) (hide yes)))
            (instances (project %s (path %s (reference %s) (unit 1)))))''' %
            (x,y,uid(ref),q(ref),x,y-4,effect(),x,y+5,effect(1),x,y,q(NAME),q('/'+ROOT_ID),q(ref)))
    notes=[
        ('HOST: straight 60-way IDC cable to motherboard J7',18,24,1.5),
        ('FLOPPY: straight cable; drive select DS0\nPin 34 = RXRDY (DEC name); check drive mode.\nPin 2 = DEC speed select; use RX33-compatible drive.',120,109,1.3),
        ('HARD DISKS: shared, straight 34-way control cable\nDUA0: pin 26, first select (DS0 / DS1).\nDUA1: pin 28, second select (DS1 / DS2).\nJumper names are zero-based / one-based.\nFit control termination only at the last drive.',232,109,1.3),
        ('One RX33 + two ST506 drives maximum.\nJ1 provides data for drive 0 through J4.\nDrive 1 data cables directly to motherboard J9.\nBoth hard disks share the J3 control cable.',18,152,1.4),
        ('Signal names follow DEC; TTL polarity is unchanged.\nAll marked GND pins share the ground planes.\nNo drive power, active parts, or extra terminators.\nUse the original separate drive power harness.',18,190,1.3),
        ('M5 mounting: one hole at each short end.\n5.3 mm drill; 12 mm copper keepout diameter.\nHole centres: 125 mm apart, on board midline.\n140 x 65 mm board; dimensions are provisional.',320,184,1.3),
        ('All four headers allow ejector latches.\n12 mm latch footprint envelopes; 5.2 mm row gaps.\nStandard box headers use the same pin holes.\nCheck the chosen connector body and latch travel.',120,185,1.3),
        ('Sources: DEC EK-VTTAA-TM-001, Tables 3-47 / 3-49, pp. 3-235 / 3-236; original cable 17-01107-02 mapping by Steven M. Schweda (1999).',18,237,1.25),
        ('Prototype sketch: check pin 1, cable keying, drive jumpers and continuity against the actual machine before fabrication / connection.',18,247,1.4),
    ]
    s.extend(text_note(*note) for note in notes)
    s.append(')')
    (out/(NAME+'.kicad_sch')).write_text('\n'.join(s)+'\n')


def xy(x,y):
    return pcb.VECTOR2I(pcb.FromMM(x),pcb.FromMM(y))


def board(out, lib):
    b=pcb.BOARD()
    b.SetCopperLayerCount(2)
    b.GetDesignSettings().SetBoardThickness(pcb.FromMM(1.6))
    b.GetTitleBlock().SetTitle('MicroVAX / VAXstation 2000 disk breakout')
    b.GetTitleBlock().SetRevision(REVISION)
    b.GetTitleBlock().SetDate('2026-12-11')
    nets={}
    for name in sorted({net for c in CONNECTORS for net in c[-1].values()}):
        net=pcb.NETINFO_ITEM(b,'/'+name)
        b.Add(net)
        nets[name]=net
    for ref,count,value,sx,sy,x,y,angle,mapping in CONNECTORS:
        fpname='IDC-Header_2x%02d_P2.54mm_%s' % (count//2,HEADER_STYLE)
        fp=pcb.FootprintLoad(str(lib/'footprints/Connector_IDC.pretty'),fpname)
        fp.SetFPID(pcb.LIB_ID('Connector_IDC',fpname))
        fp.SetReference(ref)
        fp.SetValue(value)
        fp.SetPath(pcb.KIID_PATH('/'+ROOT_ID+'/'+uid(ref)))
        fp.SetOrientationDegrees(angle)
        fp.SetPosition(xy(x,y))
        # Label outside the connector body, readable from the board's long edge.
        fp.Reference().SetTextAngle(pcb.EDA_ANGLE(0,pcb.DEGREES_T))
        fp.Reference().SetTextPos(xy(x+((count//2)-1)*1.27,y-7.5))
        fp.Value().SetVisible(False)
        for pad in fp.Pads():
            number=int(pad.GetNumber())
            if number in mapping:
                pad.SetNet(nets[mapping[number]])
            else:
                # KiCad assigns an individual named net even to a pin carrying
                # a schematic no-connect flag. Preserve those names for parity.
                net=pcb.NETINFO_ITEM(b,'unconnected-(%s-Pin_%d-Pad%d)' % (ref,number,number))
                b.Add(net)
                pad.SetNet(net)
        b.Add(fp)
    for ref,x,y in MOUNTS:
        fp=pcb.FootprintLoad(str(lib/'footprints/MountingHole.pretty'),'MountingHole_5.3mm_M5')
        fp.SetFPID(pcb.LIB_ID('MountingHole','MountingHole_5.3mm_M5'))
        fp.SetReference(ref)
        fp.SetValue('M5 / 5.3 mm NPTH')
        fp.SetPath(pcb.KIID_PATH('/'+ROOT_ID+'/'+uid(ref)))
        fp.SetPosition(xy(x,y))
        fp.Value().SetVisible(False)
        fp.Reference().SetTextPos(xy(x,y-7.5))
        b.Add(fp)
        ko=pcb.ZONE(b)
        ko.SetIsRuleArea(True)
        layers=pcb.LSET()
        layers.AddLayer(pcb.F_Cu)
        layers.AddLayer(pcb.B_Cu)
        ko.SetLayerSet(layers)
        ko.SetDoNotAllowTracks(True)
        ko.SetDoNotAllowVias(True)
        ko.SetDoNotAllowZoneFills(True)
        ko.SetDoNotAllowPads(False)
        ko.SetDoNotAllowFootprints(False)
        ko.SetZoneName(ref+' M5 hardware clearance')
        outline=ko.Outline()
        outline.NewOutline()
        for i in range(64):
            a=2*math.pi*i/64
            outline.Append(xy(x+MOUNT_KEEPOUT_RADIUS*math.cos(a),y+MOUNT_KEEPOUT_RADIUS*math.sin(a)))
        b.Add(ko)
    right,bottom=BOARD_LEFT+BOARD_WIDTH,BOARD_TOP+BOARD_HEIGHT
    for start,end in [((BOARD_LEFT,BOARD_TOP),(right,BOARD_TOP)),
                      ((right,BOARD_TOP),(right,bottom)),
                      ((right,bottom),(BOARD_LEFT,bottom)),
                      ((BOARD_LEFT,bottom),(BOARD_LEFT,BOARD_TOP))]:
        edge=pcb.PCB_SHAPE()
        edge.SetShape(pcb.SHAPE_T_SEGMENT)
        edge.SetStart(xy(*start))
        edge.SetEnd(xy(*end))
        edge.SetWidth(pcb.FromMM(.05))
        edge.SetLayer(pcb.Edge_Cuts)
        b.Add(edge)

    def silk(text,x,y,size=1.1):
        t=pcb.PCB_TEXT(b)
        t.SetText(text)
        t.SetPosition(xy(x,y))
        t.SetTextSize(xy(size,size))
        t.SetTextThickness(pcb.FromMM(.15))
        t.SetLayer(pcb.F_SilkS)
        b.Add(t)

    silk('MV2000 DISK BREAKOUT   /   REV '+REVISION,110,52,1.3)
    silk('J7 HOST 60',110,66.5)
    silk('RX33 FLOPPY / DS0',110,81.5)
    silk('ST506 CONTROL / DS0 + DS1 (26/28)',110,96.5,1.0)
    silk('DATA 0',110,111.5)
    silk('SEPARATE DRIVE POWER',153,112,0.9)
    for ref,x,y in MOUNTS:
        silk('M5',x,y+8,1.0)
    for ref,count,val,sx,sy,x,y,angle,mapping in CONNECTORS:
        silk('1',x-5,y+5.0,1.0)
        silk(str(count),x+(count//2-1)*2.54+5,y+5.0,1.0)
    assert pcb.SaveBoard(str(out/(NAME+'.kicad_pcb')),b)
    dsn=out/(NAME+'.dsn')
    assert pcb.ExportSpecctraDSN(b,str(dsn))
    # A newly-created BOARD has KiCad's default 0.2 mm netclass until its
    # project is opened. Make the router export match the supplied project.
    dsn.write_text(dsn.read_text().replace('(width 200)', '(width 250)')
                   .replace('(clearance 200)', '(clearance 250)'))


def project(out):
    settings={
        'meta':{'filename':NAME+'.kicad_pro','version':3},
        'board':{'design_settings':{'meta':{'version':2},
            'rules':{'min_clearance':.25,'min_track_width':.25,
                     'min_via_diameter':.6,'min_through_hole_diameter':.3,
                     'min_hole_clearance':.25,'min_copper_edge_clearance':.5},
            'track_widths':[0,.25,.5],
            'via_dimensions':[{'diameter':0,'drill':0},{'diameter':.6,'drill':.3}]}},
        'net_settings':{'meta':{'version':5},'classes':[{
            'name':'Default','clearance':.25,'track_width':.25,
            'via_diameter':.6,'via_drill':.3,'microvia_diameter':.3,
            'microvia_drill':.1,'diff_pair_width':.25,'diff_pair_gap':.25,
            'diff_pair_via_gap':.25,'pcb_color':'rgba(0, 0, 0, 0.000)',
            'schematic_color':'rgba(0, 0, 0, 0.000)','wire_width':6,
            'bus_width':12,'line_style':0,'priority':2147483647}],
            'netclass_assignments':{},'netclass_patterns':[]},
        'schematic':{'meta':{'version':1}},
        'text_variables':{}
    }
    (out/(NAME+'.kicad_pro')).write_text(json.dumps(settings,indent=2)+'\n')


def mapping_csv(out):
    with (out/'pinout.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['connector','role','pin','net','note'])
        for ref,count,value,*rest in CONNECTORS:
            mapping=rest[-1]
            for n in range(1,count+1):
                note=''
                if ref=='J3' and n==26: note='DUA0, first select: DS0 (zero-based) / DS1 (one-based)'
                if ref=='J3' and n==28: note='DUA1, second select: DS1 (zero-based) / DS2 (one-based)'
                if ref=='J2' and n==34: note='RXRDY in DEC manual; check drive configuration'
                w.writerow([ref,value,n,mapping.get(n,'NC'),note])


def main():
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--out',type=Path,required=True)
    opt=args.parse_args()
    opt.out.mkdir(parents=True,exist_ok=True)
    lib=library_root()
    schematic(opt.out,lib)
    board(opt.out,lib)
    # pcbnew.SaveBoard can emit a default project; install our rules last.
    project(opt.out)
    mapping_csv(opt.out)
    print('Generated schematic, placement PCB, project, DSN and pinout.csv in',opt.out)


if __name__=='__main__':
    main()
