"""Merge a road-end plan into the source manifest used by geometry and game map."""
import argparse,json
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__)
for key in ('base','plan','output'):p.add_argument(key,type=Path)
a=p.parse_args(); source=json.loads(a.base.read_text()); update=json.loads(a.plan.read_text()); src=source['ways'];
for way,item in update['ways'].items():
 if way not in src:src[way]=item;continue
 assert abs(src[way]['source_length_m']-item['source_length_m'])<.001,way
 for candidate in item['remove']:
  cuts=src[way]['remove']; lo,hi=candidate['stations_m']
  if candidate in cuts:continue
  assert not any(min(hi,x['stations_m'][1])-max(lo,x['stations_m'][0])>.015 for x in cuts),(way,candidate)
  cuts.append(candidate)
 cuts.sort(key=lambda x:x['stations_m'])
a.output.write_text(json.dumps(source,ensure_ascii=False,indent=2)+'\n')
