#!/usr/bin/env python3
"""Check the compact board's netlist, connector envelopes and basic clearances.

Usage: <kicad-python> tools/check_layout.py board.kicad_pcb schematic-netlist.xml
This is an independent check of pads, straight tracks and vias, not a substitute
for KiCad's full DRC. Copper-zone thermals and silkscreen are not checked here.
"""

import itertools
import math
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

try:
    import pcbnew as p
except ImportError:
    sys.path.append('/Applications/KiCad/KiCad.app/Contents/SharedSupport/scripting/plugins')
    import pcbnew as p

from generate import BOARD_LEFT, BOARD_TOP, BOARD_WIDTH, BOARD_HEIGHT, MOUNTS, library_root

LAYERS = (p.F_Cu,p.B_Cu)
TOL = 0.002


def point(v):
    return p.ToMM(v.x),p.ToMM(v.y)


def point_segment(pt,a,b):
    vx,vy=b[0]-a[0],b[1]-a[1]
    length=vx*vx+vy*vy
    u=max(0,min(1,((pt[0]-a[0])*vx+(pt[1]-a[1])*vy)/length)) if length else 0
    return math.hypot(pt[0]-a[0]-u*vx,pt[1]-a[1]-u*vy)


def cross(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def segment_distance(a,b,c,d):
    overlap=all(max(min(a[i],b[i]),min(c[i],d[i])) <=
                min(max(a[i],b[i]),max(c[i],d[i]))+1e-10 for i in (0,1))
    if overlap and cross(a,b,c)*cross(a,b,d)<=0 and cross(c,d,a)*cross(c,d,b)<=0:
        return 0
    return min(point_segment(a,c,d),point_segment(b,c,d),
               point_segment(c,a,b),point_segment(d,a,b))


def inside(pt,rect):
    return rect[0]<=pt[0]<=rect[2] and rect[1]<=pt[1]<=rect[3]


def primitive(name,net,layers,a,b,radius=0,rect=None):
    segments=[(a,b)]
    if rect:
        x1,y1,x2,y2=rect
        corners=[(x1,y1),(x2,y1),(x2,y2),(x1,y2)]
        segments=list(zip(corners,corners[1:]+corners[:1]))
    return dict(name=name,net=net,layers=set(layers),segments=segments,radius=radius,rect=rect)


def separation(a,b):
    if (a['rect'] and inside(b['segments'][0][0],a['rect'])) or \
       (b['rect'] and inside(a['segments'][0][0],b['rect'])):
        distance=0
    else:
        distance=min(segment_distance(*s,*t) for s in a['segments'] for t in b['segments'])
    return distance-a['radius']-b['radius']


def courtyard(fp):
    pts=[point(v) for s in fp.GraphicalItems() if s.GetLayer()==p.F_CrtYd
         for v in (s.GetStart(),s.GetEnd())]
    return min(x for x,y in pts),min(y for x,y in pts),max(x for x,y in pts),max(y for x,y in pts)


def pad_pattern(fp):
    return {pad.GetNumber():(point(pad.GetPosition()),point(pad.GetDrillSize())) for pad in fp.Pads()}


def check(board_path,netlist_path):
    b=p.LoadBoard(str(board_path))
    fs={f.GetReference():f for f in b.GetFootprints()}
    assert set(fs)=={'J1','J2','J3','J4','H1','H2'}
    assert b.GetCopperLayerCount()==2
    xml=ET.parse(netlist_path).getroot()
    actual={(r,v.GetNumber()):v.GetNetname() for r,f in fs.items() if r.startswith('J') for v in f.Pads()}
    expected={(n.attrib['ref'],n.attrib['pin']):net.attrib['name']
              for net in xml.findall('nets/net') for n in net.findall('node')}
    assert actual==expected and len(actual)==148
    for component in xml.findall('components/comp'):
        fp_id=fs[component.attrib['ref']].GetFPID()
        assert str(fp_id.GetLibNickname())+':'+str(fp_id.GetLibItemName())==component.findtext('footprint')
    b.BuildConnectivity()
    b.GetConnectivity().RecalculateRatsnest()
    assert b.GetConnectivity().GetUnconnectedCount(False)==0
    assert all(z.IsFilled() for z in b.Zones() if not z.GetIsRuleArea())
    print('All 148 connector pads match schematic; zero unconnected items.')

    left,top=BOARD_LEFT,BOARD_TOP
    right,bottom=left+BOARD_WIDTH,top+BOARD_HEIGHT
    edge_points=[point(v) for s in b.GetDrawings() if s.GetLayer()==p.Edge_Cuts
                 for v in (s.GetStart(),s.GetEnd())]
    assert set(edge_points)=={(left,top),(right,top),(right,bottom),(left,bottom)}
    for ref,x,y in MOUNTS:
        f=fs[ref]
        assert point(f.GetPosition())==(x,y)
        pads=list(f.Pads())
        assert len(pads)==1 and pads[0].GetAttribute()==p.PAD_ATTRIB_NPTH
        assert point(pads[0].GetDrillSize())==(5.3,5.3)
    print('%g x %g mm; two layers; two 5.3 mm NPTH M5 holes.' % (BOARD_WIDTH,BOARD_HEIGHT))

    boxes={r:courtyard(fs[r]) for r in ('J1','J2','J3','J4')}
    for ref,rect in boxes.items():
        assert left<=rect[0]<rect[2]<=right and top<=rect[1]<rect[3]<=bottom
        for hole,x,y in MOUNTS:
            near=(max(rect[0],min(rect[2],x)),max(rect[1],min(rect[3],y)))
            assert math.dist((x,y),near)>=6
        f=fs[ref]
        for style in ('Vertical','Latch9.5mm_Vertical'):
            name=str(f.GetFPID().GetLibItemName()).replace('Latch12.0mm_Vertical',style)
            alt=p.FootprintLoad(str(library_root()/'footprints/Connector_IDC.pretty'),name)
            alt.SetOrientationDegrees(f.GetOrientationDegrees())
            alt.SetPosition(f.GetPosition())
            assert pad_pattern(alt)==pad_pattern(f)
    gaps=[separation(primitive(a,'',[],(0,0),(0,0),rect=boxes[a]),
                     primitive(c,'',[],(0,0),(0,0),rect=boxes[c])) for a,c in itertools.combinations(boxes,2)]
    assert min(gaps)>=5-TOL
    print('Open-latch courtyards: minimum gap %.2f mm; clear of M5 hardware.' % min(gaps))
    print('Ordinary headers and 9.5 mm latch variants have matching pads and drills.')

    copper=[]
    for ref,f in fs.items():
        if not ref.startswith('J'): continue
        for pad in f.Pads():
            pos=point(pad.GetPosition())
            layers=[layer for layer in LAYERS if pad.IsOnLayer(layer)]
            sx,sy=point(pad.GetSize())
            rect=None
            radius=sx/2
            if pad.GetShape() in (p.PAD_SHAPE_RECT,p.PAD_SHAPE_ROUNDRECT):
                assert abs(pad.GetOrientationDegrees()%90)<1e-6
                if round(pad.GetOrientationDegrees()/90)%2: sx,sy=sy,sx
                radius=p.ToMM(pad.GetRoundRectCornerRadius()) if pad.GetShape()==p.PAD_SHAPE_ROUNDRECT else 0
                rect=(pos[0]-sx/2+radius,pos[1]-sy/2+radius,
                      pos[0]+sx/2-radius,pos[1]+sy/2-radius)
            else:
                assert pad.GetShape()==p.PAD_SHAPE_CIRCLE and abs(sx-sy)<1e-6
            copper.append(primitive(ref+'.'+pad.GetNumber(),pad.GetNetname(),layers,
                                    pos,pos,radius,rect))
    for i,track in enumerate(b.GetTracks()):
        via=track.GetClass()=='PCB_VIA'
        assert via or track.GetClass()=='PCB_TRACK'
        layers=LAYERS if via else [track.GetLayer()]
        width=p.ToMM(track.GetWidth(p.F_Cu) if via else track.GetWidth())
        if via: assert p.ToMM(track.GetDrillValue())>=.3-TOL
        else: assert width>=.25-TOL
        copper.append(primitive('via/track '+str(i),track.GetNetname(),layers,
                                point(track.GetStart()),point(track.GetEnd()),width/2))

    violations=[]
    minimum=math.inf
    for a,c in itertools.combinations(copper,2):
        if a['net']==c['net'] or not a['layers']&c['layers']: continue
        gap=separation(a,c)
        minimum=min(minimum,gap)
        if gap<.25-TOL: violations.append((a['name'],c['name'],round(gap,4)))
    for a in copper:
        for segment in a['segments']:
            for x,y in segment:
                assert min(x-left,right-x,y-top,bottom-y)-a['radius']>=.5-TOL
        for ref,x,y in MOUNTS:
            assert min(point_segment((x,y),*s) for s in a['segments'])-a['radius']>=6-TOL
    assert not violations, violations[:20]
    print('Independent pad/trace/via clearance check: minimum %.4f mm; zero violations.' % minimum)
    print('Copper edge clearance >= 0.5 mm; M5 copper keepout radius >= 6 mm.')
    print('Full KiCad DRC, zone thermals and silkscreen still need a native check.')


if __name__=='__main__':
    if len(sys.argv)!=3: raise SystemExit(__doc__)
    check(Path(sys.argv[1]),Path(sys.argv[2]))
