"""Rebuild the approved Somo/Pedreña footprint without touching the base world."""
from __future__ import annotations
import argparse, json, shutil, sys
from pathlib import Path
from shapely.geometry import box, shape

ROOT=Path(__file__).resolve().parents[2]
ROI=box(436475,4808450,442550,4813950)


def bake(stage: Path) -> None:
    target=stage/'datos_reales'; vector=target/'vectorial'; vector.mkdir(parents=True,exist_ok=True)
    for name in ('island_blueprint.json','road_terminals.json','manifest.json'):
        shutil.copyfile(ROOT/'datos_reales'/name,target/name)
    common=target/'comun'
    if not common.exists(): common.symlink_to(ROOT/'datos_reales/comun',target_is_directory=True)
    config=stage/'config';config.mkdir(exist_ok=True)
    params=json.loads((ROOT/'config/pipeline_params.json').read_text()); params['terrain']['regional_lattice']=True
    (config/'pipeline_params.json').write_text(json.dumps(params))
    for f in (ROOT/'datos_reales/vectorial').glob('*.geojson'):
        g=json.loads(f.read_text());g['features']=[v for v in g['features'] if v['geometry'] and shape(v['geometry']).intersects(ROI)]
        (vector/f.name).write_text(json.dumps(g,ensure_ascii=False))
    result=stage/'data/processed/world'
    if result.exists():shutil.rmtree(result)
    sys.path.insert(0,str(ROOT/'pipeline'));import run_pipeline as pipeline
    build_mask=pipeline.build_island_mask
    dem=pipeline.read_dem_metadata
    def scoped(*args,**kw):
        out=build_mask(*args,**kw);proj=args[2]
        out.active_chunks=[(x,y) for x,y in out.active_chunks if ROI.intersects(box(*proj.chunk_bounds_utm(x,y))) and x>=32 and y<=14]
        out.active_chunk_grid[:]=False
        for x,y in out.active_chunks:out.active_chunk_grid[y,x]=True
        return out
    def local_dem(path):
        z,x,n,step=dem(path);e0,n0,e1,n1=(435950,4807750,442750,4814500)
        r0,r1=int((n-n1)/step),int((n-n0)/step);c0,c1=int((e0-x)/step),int((e1-x)/step)
        return z[r0:r1,c0:c1].copy(),x+c0*step,n-r0*step,step
    pipeline.build_island_mask=scoped;pipeline.read_dem_metadata=local_dem
    pipeline.run(stage)
    if not (result/'world_index.json').exists():raise RuntimeError('Somo scoped stage did not produce a world index')
    sys.path.insert(0,str(ROOT));from pipeline.bridges import puente_somo
    from pipeline.pilots import somo_landscape,somo_shore_structures
    puente_somo.bake(result,stage/'puente-qa.json')
    somo_landscape.atlas();somo_landscape.canopy(result)
    decorations=somo_shore_structures.Bake(result)
    somo_shore_structures.pedrena(decorations);somo_shore_structures.terminals(decorations);decorations.apply()
    from pipeline.pilots import ria_cubas_water
    ria_cubas_water.build()

if __name__=='__main__':
    cli=argparse.ArgumentParser();cli.add_argument('stage',type=Path);args=cli.parse_args()
    path=args.stage.resolve()
    if path==ROOT or ROOT in path.parents:cli.error('Run in a separate staging folder outside the repository')
    bake(path)
