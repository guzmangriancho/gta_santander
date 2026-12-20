"""Replace just five exact H.264 GOP intervals; keep original AAC packets.
Usage: python empalmar-porticada.py original.mp4 corregido.mp4
Requires PyAV and montar-fhd.py render cadiz ascenso alto descenso calvo.
"""
from pathlib import Path
import sys, json, hashlib
import av
P=Path(__file__).resolve().parent
names={'cadiz','ascenso','alto','descenso','calvo'}
plan=json.loads((P/'plan-fhd.json').read_text())['plan']
S=512
intervals=[(a,b,n) for a,b,n,_ in plan if n in names]

def pack(c,s):return [p for p in c.demux(s) if p.dts is not None]

def main(src,dst):
 with av.open(src) as c,av.open(src) as ca,av.open(dst,'w',options={'movflags':'+faststart'}) as out:
  v=c.streams.video[0]; a=ca.streams.audio[0]
  ov=out.add_stream_from_template(v); oa=out.add_stream_from_template(a)
  packets=pack(c,v); pos=0
  def copy(p,s,off=0):
   if off: p.pts+=off; p.dts+=off
   p.stream=s;return p
  pp=[]
  for start,end,name in intervals:
   prev=[p for p in packets if pos<=p.pts<start*S]
   if prev: pp.extend(copy(p,ov) for p in prev)
   path=P/'hd'/'fhd'/'clips'/f'{start:04d}-{name}.mp4'
   with av.open(str(path)) as new:
    s=new.streams.video[0]; ret=pack(new,s)
    assert (s.frames,s.time_base,s.codec_context.extradata)==(end-start,v.time_base,v.codec_context.extradata),path
    oldseg=[p for p in packets if start*S<=p.pts<end*S]
    assert sorted(p.pts for p in oldseg)==list(range(start*S,end*S,S)),name
    assert oldseg[0].is_keyframe and oldseg[0].pts==start*S and ret[0].is_keyframe,name
    pp.extend(copy(p,ov,start*S) for p in ret)
   pos=end*S
  pp.extend(copy(p,ov) for p in packets if p.pts>=pos)
  assert len(pp)==2291 and all(b.dts-a.dts==S for a,b in zip(pp,pp[1:])),[(a.dts,b.dts) for a,b in zip(pp,pp[1:]) if b.dts-a.dts!=S]
  aa=pack(ca,a)
  both=pp+[copy(p,oa) for p in aa]
  for packet in sorted(both,key=lambda p:p.dts*p.time_base):out.mux(packet)
 with av.open(src) as o,av.open(dst) as r:
  vp=lambda f: {p.pts:(p.dts,p.duration,hashlib.sha256(bytes(p)).hexdigest()) for p in pack(f,f.streams.video[0])}
  oo,rr=vp(o),vp(r); assert oo.keys()==rr.keys()
  unch=[k for k in oo if not any(s*S<=k<e*S for s,e,_ in intervals)]
  assert all(oo[k]==rr[k] for k in unch)
  assert sorted(v[0] for v in oo.values())==sorted(v[0] for v in rr.values())
  assert all(oo[k][1]==rr[k][1] for k in oo)
  print(f'OK video: {len(unch)} packets unchanged, {len(oo)-len(unch)} frames on replaced takes; all PTS/DTS unchanged')
 with av.open(src) as o,av.open(dst) as r:
  ap=lambda f: [(p.pts,p.dts,p.duration,hashlib.sha256(bytes(p)).hexdigest()) for p in pack(f,f.streams.audio[0])]
  oo,rr=ap(o),ap(r); assert oo==rr
  print(f'OK audio: {len(rr)} AAC packets byte-for-byte and identical timestamps')
if __name__=='__main__': main(*sys.argv[1:])
