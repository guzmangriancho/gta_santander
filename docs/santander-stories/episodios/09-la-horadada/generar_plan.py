import json
from pathlib import Path
P=[]
def shot(id,k,seconds,eye,focus,fov,**kw):
 P.append(dict(id=id,type=k,secs=seconds,eye=eye,aim=focus,fov=fov,**kw))
A=[2652.7,1.95,-238.8]
shot('subida1','flight',.32,[794,112,-3116],[880,55,-3144],50,end=[790,213,-3107],aim_end=[890,2,-3131],far=6800)
shot('subida2','flight',.43,[885,696,-3060],[890,0,-3110],54,end=[910,840,-3000],far=7800,top=True)
shot('bahia','flight',2.60,[1020,2420,-2445],[1019,0,-2460],57,end=[2240,2250,-997],aim_end=[2239,0,-1008],top=True,far=9000)
shot('bajada1','flight',.46,[2645,685,-585],[2670,2,-615],54,end=[2664,430,-622],far=6200,top=True)
shot('bajada2','flight',.58,[2674,145,-627],[2672,7,-617],52,end=[2672,36,-631],aim_end=[2674,7,-613],far=5500)
shot('costa','quiet',8.8,[2675,10.15,-625.8],[2672.2,9.40,-616.4],51,end=[2674.2,10.01,-624.8],aim_end=[2672.1,9.20,-615.8],actor=True,far=2900)
shot('torre','quiet',8.1,[2659,58,-680],[2531,0,-295],65,end=[2659,52,-667],aim_end=[2530,0,-292],far=3500)
shot('arco','arch',5.0,[2674.7,6.2,-217.9],A,48,end=[2673.2,6.10,-219.0],hist=.26)
shot('proa','boat',6.8,[2697,3.60,-208],[2691,.40,-216],43,end=[2690.7,3.16,-211.5],aim_end=[2684.0,.31,-219.8],boat=[2690.7,0,-216],boat_end=[2684,0,-219.8],hist=.84,far=2250)
shot('reliquias','boat',5.0,[2687,2.25,-213],[2683,.50,-217],39,end=[2682.4,1.89,-215.3],aim_end=[2678.2,.34,-220],boat=[2683,0,-217],boat_end=[2678.2,0,-220],hist=.80)
shot('llega','boat',5.25,[2680,6.4,-213.5],[2655,1.2,-238.1],47,end=[2675.4,5.80,-215.3],boat=[2674.9,0,-220.1],boat_end=[2660.2,0,-234.0],hist=.72)
shot('golpe','hit',4.0,[2664.9,4.3,-230.0],A,44,end=[2664.0,4.35,-230.4],hist=.69,hit=1.40)
shot('boca','arch',3.2,[2685.1,7.3,-220.2],A,38,end=[2684.4,7.35,-219.9],hist=.30,storm=.38,endstorm=.72)
shot('entra_mar','storm',4.7,[2669.4,9.0,-209.1],[2656,2.4,-240],49,end=[2669.1,8.9,-211.1],storm=.86,offset=0.,hit=11.48)
shot('rompe','storm',4.30,[2674,10.4,-219.2],[2655.3,2.45,-240.1],50,end=[2672.9,10.8,-219.1],storm=.96,offset=4.7,hit=11.48)
shot('cede','storm',5.5,[2667.1,8.7,-215.4],[2654.3,2.1,-240.3],48,end=[2667.3,8.71,-216.1],storm=1.,offset=9.,hit=11.48)
shot('baliza','quiet',6.7,[2667.3,8.71,-216.1],[2654.3,2.1,-240.3],48,end=[2672.8,9.36,-215.3],aim_end=[2651.0,2.08,-238.8],fov_end=57,far=2300)
shot('vuelta','quiet',11.4,[2674.6,10.1,-625.4],[2672.3,9.28,-615.8],51,end=[2673.2,10.20,-625.0],aim_end=[2671.7,9.29,-613.1],actor=True,far=2800,offset=5.4)
Path(__file__).with_name('plan.json').write_text(json.dumps(P,indent=2)); t=.55
for p in P:
 print(round(t,2),p['id']);t+=p['secs']
print(t)
