from pathlib import Path
import json,struct
import numpy as np
D=Path(__file__).parent/'native'
def glb(f):
 b=f.read_bytes(); n=struct.unpack_from('<I',b,12)[0]; return json.loads(b[20:n+20]),bytearray(b[28+n:])
def read(g,b,n):
 a=g['accessors'][n]; v=g['bufferViews'][a['bufferView']]; d={5126:'<f4',5123:'<u2',5125:'<u4'}[a['componentType']]; k={'SCALAR':1,'VEC2':2,'VEC3':3}[a['type']]
 return np.frombuffer(bytes(b),dtype=d,count=a['count']*k,offset=v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,k)
def save(g,b,f):
 g['buffers'][0]['byteLength']=len(b); b+=b'\0'*((-len(b))%4)
 j=json.dumps(g,separators=(',',':')).encode(); j+=b' '*((-len(j))%4)
 f.write_bytes(struct.pack('<4sII',b'glTF',2,28+len(j)+len(b))+struct.pack('<I4s',len(j),b'JSON')+j+struct.pack('<I4s',len(b),b'BIN\0')+b)
rock={'ph_dark_rock','ph_fracture','ph_limestone'}
g,b=glb(D/'rock-now.glb'); now={g['materials'][p['material']]['name']:p for p in g['meshes'][0]['primitives']}; g['meshes'][0]['primitives']=[p for k,p in now.items() if k in rock]; save(g,b,D/'rock-base.glb')
a,ab=glb(D/'rock-arch.glb'); ps=[]
for p in a['meshes'][0]['primitives']:
 m=a['materials'][p['material']]['name']
 if m not in rock: continue
 ip=p['indices']; idx=read(a,ab,ip).ravel(); j=now[m]; old=read(g,b,j['indices']).ravel(); va=read(a,ab,p['attributes']['POSITION']); vb=read(g,b,j['attributes']['POSITION']); assert np.array_equal(va[idx[:len(old)]],vb[old]),m
 rem=idx[len(old):]; print(m,len(rem)//3)
 if len(rem):
  ab+=b'\0'*((-len(ab))%4); no=len(a['bufferViews']); a['bufferViews'].append({'buffer':0,'byteOffset':len(ab),'byteLength':rem.nbytes,'target':34963}); ab.extend(rem.tobytes()); a['accessors'][ip].update({'bufferView':no,'count':len(rem)}); ps.append(p)
a['meshes'][0]['primitives']=ps;save(a,ab,D/'arch-span.glb')
