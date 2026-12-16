from pathlib import Path
import json,sys
import numpy as np
from shapely.geometry import Point,LineString
plan_path,preview=Path(sys.argv[1]),Path(sys.argv[2]); D=Path(sys.argv[3]); BASE=Path(sys.argv[4]); D.mkdir(parents=True,exist_ok=True)
cfg=json.loads(plan_path.read_text()); curves=[]; cases=[]; cams=[]
def xz(p):return [p[0]-435192.,4812440.-p[1]]
for r in cfg['plan']:
 w=preview/'chunks'/r['chunk'];p=json.loads((w/'road_graph.json').read_text()); before=json.loads((BASE/'chunks'/r['chunk']/'road_graph.json').read_text());x,z=p['chunk_center_world_xz'];old=next(e for e in before['edges'] if e['id']==r['edge']);cuts=[e for e in p['edges'] if e['id']==r['edge']];
 e=np.array(old['spline_points_local'])+[x,0,z];g=LineString(e[:,[0,2]]);S=np.r_[0,np.cumsum(np.linalg.norm(np.diff(e[:,[0,2]],axis=0),axis=1))];ut=xz(r['old_endpoint_e_n']);sa=0 if Point(ut).distance(Point(g.coords[0]))<Point(ut).distance(Point(g.coords[-1])) else g.length
 if r['full_edge']:
  assert not cuts,(r['edge'],'still present')
  jn=np.array(g.coords[-1]) if Point(ut).distance(Point(g.coords[0]))<Point(ut).distance(Point(g.coords[-1])) else np.array(g.coords[0])
  us=[g.length*q for q in (.26,.46,.66,.85)];gone=[[g.interpolate(u).x,float(np.interp(u,S,e[:,1])),g.interpolate(u).y] for u in us];gone=[a for a in gone if np.linalg.norm(np.array([a[0],a[2]])-jn)>9.5];cases.append({'id':r['edge'],'gone':gone,'deck':[]});continue
 assert len(cuts)==1,(r['edge'],len(cuts));A=np.array(cuts[0]['spline_points_local'])+[x,0,z];J=LineString(A[:,[0,2]]);c=Point(xz(r['cut_e_n']));tol=3.2 if r.get('treatment')=='cap_here' else .065;assert J.distance(c)<tol,(r['edge'],J.distance(c))
 m=g.project(c);sg=1 if sa>m else -1.;gone=[];deck=[]
 def at(s):return [g.interpolate(s).x,float(np.interp(s,S,e[:,1])),g.interpolate(s).y]
 for dd in np.arange(6.,abs(sa-m)-4,4.):gone.append(at(m+sg*dd))
 for dd in np.linspace(1.8,17.,34):deck.append(at(m-sg*dd))
 assert abs(J.length-(g.length-abs(sa-m)))<3.2 if r.get('treatment')=='cap_here' else abs(J.length-(g.length-abs(sa-m)))<.085,(r['edge'],'length mismatch')
 cases.append({'id':r['edge'],'gone':gone,'deck':deck});curves.append({'id':r['edge'],'points':deck[::-1],'endpoint':xz(r['cut_e_n'])})
 # camera: stream at cut, camera 30 m back along kept road, +16 m up
 back=at(max(0.,min(g.length,m-sg*30.)));cut=at(m);cams.append(f"{cut[0]:.2f} {cut[1]:.1f} {cut[2]:.2f} {r['edge'][2:]} {back[0]:.1f} {back[1]+16:.1f} {back[2]:.1f} 62")
print('Graph plants',len(cases),'native road ends;',len(curves),'drivable cuts')
(D/'test-rays.json').write_text(json.dumps(cases));(D/'test-routes.json').write_text(json.dumps(curves));(D/'cameras').write_text('\n'.join(cams)+'\n')
