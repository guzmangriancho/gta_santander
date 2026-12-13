"""Restore the park over the underground garage without changing native paths."""
import json,struct
import numpy as np
from shapely import intersects_xy,union_all
from shapely.geometry import Point,Polygon
from hernan_cortes import ROOT,WORLD,center,read
from parque_vaca import native

HOME='c_25_12'; GARAGE='3227401VP3132G'; PAVILIONS='3227403VP3132G'
ZONE='centro/mendicouague'

def trim_garage():
    # The two basement volumes were extruded over the park. Their XZ extents meet and
    # overlap the separate one-storey access pavilions: match BOTH footprint and height.
    d=WORLD/HOME; records=read(d/'buildings_and_pois.json')['buildings']
    garage=next(b for b in records if b['ref_catastro']==GARAGE)
    pavilions=next(b for b in records if b['ref_catastro']==PAVILIONS)
    assert [p['floors_raw'] for p in garage['parts']]==[3,4]
    assert [p['floors_raw'] for p in pavilions['parts']]==[1,1,1]
    footprints=[Polygon(p['outer_ring_local']).buffer(.025) for p in garage['parts']]
    clip=union_all(footprints);path=d/'buildings_mesh.bin';raw=path.read_bytes();off=12;out=bytearray(raw[:12]);report={}
    assert struct.unpack_from('<4sII',raw)==(b'GTAB',2,12)
    for group in range(12):
        n,k=struct.unpack_from('<II',raw,off);off+=8
        v=np.frombuffer(raw,'<f4',3*n,off).reshape(-1,3)
        ix=np.frombuffer(raw,'<i4',k,off+24*n).reshape(-1,3);yy=v[ix,1]
        inside=intersects_xy(clip,v[:,0],v[:,2])[ix].all(axis=1)
        rm=np.zeros(len(ix),dtype=bool)
        for p in garage['parts']:
            base=p['base_elevation_m'];top=base+p['height_m'];bottom=p['foundation_bottom_y_m']
            skirt=max(base+.55,min(p['terrain_z_max_m']+.35,base+2.4))
            def span(a,b):return np.isclose(yy.min(axis=1),a,atol=.0015,rtol=0)&np.isclose(yy.max(axis=1),b,atol=.0015,rtol=0)
            if group==0:rm|=inside&span(skirt,top)
            if group==9:rm|=inside&span(bottom,skirt)
            if group==10:rm|=inside&span(top,top)
        keep=ix[~rm];out+=struct.pack('<II',n,keep.size)+raw[off:off+24*n]+keep.tobytes();off+=24*n+4*k
        if rm.any():report[group]=int(rm.sum())
    assert off==len(raw) and report in ({},{0:56,9:56,10:26}),report
    if report:path.write_bytes(out)
    print('False above-ground GTAB triangles removed; access pavilions kept:',report)

# Crown centers digitized from the PNOA reference, with varying size to keep open sightlines.
# Column and row in the 1055 x 1089 preview of the 189 x 195 m rectangle.
TREES=[(247,471,.64),(215,543,.75),(219,590,.59),(320,599,.69),(361,565,.72),
       (386,578,.66),(356,715,.81),(372,775,.72),(444,631,1.04),(470,526,1.03),
       (430,546,.87),(640,264,1.10),(658,311,1.06),(669,349,1.07),(723,249,1.01),
       (709,353,.75),(752,399,.97),(693,441,1.34),(648,486,1.25),(703,521,1.21),
       (754,552,1.1),(791,593,1.0),(796,704,.92),(858,664,.87),(894,689,.72),
       (937,630,.80),(982,611,.85),(571,804,.90),(680,768,.96),(744,743,.79),
       (514,844,.95),(469,859,.85),(404,394,.60),(427,365,.65),(321,395,.68),
       (606,714,.40),(489,713,.36),(538,672,.39),(588,685,.44)]

def xy(px,py):return [-2166+px*189/1055,-221+py*195/1089]

def register():
    bundles=[native(ch) for ch in ('c_25_11',HOME)];roads,marks,ped=[union_all([row[i] for row in bundles]) for i in range(3)]
    cat=read(ROOT/'assets/biblioteca/catalogo/indice.json')['recursos']['modelos'];pavs=read(WORLD/HOME/'buildings_and_pois.json')['buildings'];pavs=next(b for b in pavs if b['ref_catastro']==PAVILIONS)
    built=union_all([Polygon(np.array(p['outer_ring_local'])+center(HOME)) for p in pavs['parts']]);items=[]
    def add(pos,name,asset,scale,rot,width,collision=None):
        pt=Point(pos);fp=pt.buffer(width)
        if min(ped.distance(fp),roads.distance(fp),marks.distance(fp),built.distance(fp))<.27:return
        assert asset in cat,asset
        it=dict(id='mendicouague_'+name,asset_id=asset,pos_xz=[round(v,3) for v in pos],scale=scale,rot_deg=rot,snap_to_ground=True,is_building=True)
        if collision:it.update(collision_asset_id=collision,collision_layer=4)
        items.append(it)
    for j,(u,v,s) in enumerate(TREES):
        mature=11<=j<=20 or 22<=j<=31
        asset=('roble_prado_abierto' if j%2 else 'castano_copa_extensa') if mature else ['arbol_pereda','roble_prado_abierto','castano_copa_extensa'][j%3]
        s=round(s*(1.43 if mature else 1.14),3)
        add(xy(u,v),f'arbol_{j:02}',asset,s,j*39%360,max(.62,.76*s if asset=='arbol_pereda' else .27*s),'canadio_arbol_col')
    for j,(u,v,ang) in enumerate([(299,504,-27),(285,661,4),(378,797,-26),(526,738,-32),(714,663,-34),(611,459,-42),(690,381,-32),(509,587,33),(383,513,57),(681,798,66)]):
        add(xy(u,v),f'banco_{j:02}','banco_barrio_respaldo',.94,ang,1.08)
    for j,(u,v) in enumerate([(321,452),(354,489),(422,580),(630,685),(665,775),(487,779),(723,640),(831,569),(769,370),(594,490),(270,621)]):
        add(xy(u,v),f'farola_{j:02}','farola_globo',.85,j*13,.45)
    for j,(u,v) in enumerate([(298,512),(474,589),(652,683),(874,565)]):
        add(xy(u,v),f'papelera_{j:02}','papelera_parque_cubierta',.82,0,.45)
    assert len(items)>=42,len(items)
    zone=ROOT/'assets/mapa/zonas'/ZONE;zone.mkdir(parents=True,exist_ok=True)
    def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
    save(zone/'zona.json',dict(id=ZONE,nombre='Parque de Mendicouague',activa=True,version=1));save(zone/'objetos.json',dict(items=items))
    idx=ROOT/'assets/mapa/indice_zonas.json';v=read(idx)
    if ZONE not in v['zonas']:v['zonas'].append(ZONE);save(idx,v)
    print('Park placements:',len(items),{kind:sum(kind in it['id'] for it in items) for kind in ('arbol','banco','farola','papelera')})

if __name__=='__main__':
    trim_garage();register()
