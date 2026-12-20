import wave, json
from pathlib import Path
import numpy as np
from scipy.signal import sosfilt, butter, resample_poly
R=Path(__file__).resolve().parent.parent
C=json.loads((R/'edit/timeline.json').read_text()); rate=48000
N=int(71.1*rate);t=np.arange(N,dtype=np.float32)/rate
rng=np.random.default_rng(1908)
def bp(lo,hi):
 x=rng.standard_normal(N).astype('float32'); y=sosfilt(butter(2,[lo,hi],fs=rate,btype='bandpass',output='sos'),x).astype('float32');return y/(np.std(y)+1e-9)
def soft(a,b):
 return np.minimum(1,np.maximum(0,(t-a)/(b-a)))**2*(3-2*np.minimum(1,np.maximum(0,(t-a)/(b-a))))
def window(a,b,c,d):return soft(a,b)*(1-soft(c,d))
def transient(at,l,h,d,amp):
 ix=int(at*rate); ln=int(d*rate); z=np.arange(ln)/rate
 raw=rng.standard_normal(ln)
 band=sosfilt(butter(2,[l,h],fs=rate,btype='bandpass',output='sos'),raw); band/=np.std(band)+1e-9
 env=np.exp(-z/(d*.19))*np.minimum(1,z/.009)
 return ix,(amp*band*env).astype('float32')
wind=bp(115,670);air=bp(500,1580);rip=bp(350,2580)
water=(.015+.005*np.sin(t*1.9)+.003*np.sin(t*.88))*rip
under=window(31.22,31.47,34.59,35.0)
amb=(.013*wind+.003*air+water*soft(2.4,8.6))*(1-under*.79)
amb+=window(.32,1.25,6.65,9.47)*(.014*bp(120,980)+.005*bp(310,2290))
swish=np.zeros(N,np.float32)
for when in [.30,1.1,1.57,2.13,2.75,3.27,3.85,6.85,7.31,7.80,8.31,8.87]:
 i,sea=transient(when,145,1740,.31,.054); swish[i:i+len(sea)]+=sea
for when,amp in [(25.7,.018),(27.78,.022),(29.05,.029),(30.58,.048),(35.0,.025),(42.05,.038)]:
 i,c=transient(when,100,1780,.65,amp);amb[i:i+len(c)]+=c
phase=np.mod((t-31.10)*1.23,1.0);hits=np.exp(-phase*15)*(1-np.exp(-phase*185))
metal=hits*(.020*np.sin(t*2*np.pi*74)+.014*np.sin(t*2*np.pi*202)+bp(140,1030)*.033)
work=window(30.39,31.42,37.68,43)
amb+=metal*work
rush=window(34.79,36.8,41.0,43.1)
amb+=rush*(.017*bp(500,3200)+.005*np.sin(t*2*np.pi*43))
for at,s,p in [(1.72,.81,1.0),(54.4,1.05,.86),(65.93,1.25,1.),(68.5,.66,1.17)]:
 ii=int(at*rate); jj=ii+int(s*rate);x=np.arange(jj-ii,dtype=np.float32)/rate
 env=np.sin(np.pi*x/s)**2
 f=p*(660+310*np.exp(-5*x)+135*np.sin(2*np.pi*2.9*x)); ph=2*np.pi*np.cumsum(f)/rate
 amb[ii:jj]+= .013*env*(np.sin(ph)+.39*np.sin(2*ph))*(.6+.4*np.sin(2*np.pi*4.5*x)**2)
voice=np.zeros(N,np.float32)
def wav_file(path,samples):
 with wave.open(str(path),'wb') as f:
  f.setnchannels(2 if samples.ndim==2 else 1);f.setsampwidth(2);f.setframerate(rate);f.writeframes((np.clip(samples,-.98,.98)*32767).astype('<i2').tobytes())
for j,a in enumerate(C['voice'],1):
 with wave.open(str(R/'voz'/f'{j:02d}.wav'),'rb') as f:
  data=np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype('float32')/32768
 data=resample_poly(data,2,1).astype('float32');data=sosfilt(butter(2,74,btype='highpass',fs=rate,output='sos'),data).astype('float32'); active=np.abs(data)>.024
 gain=.155/(np.sqrt(np.mean(data[active]**2))+.001)
 data=np.tanh(data*gain*1.10)/1.1
 data[:360]*=np.linspace(0,1,360);data[-900:]*=np.linspace(1,0,900)
 i=int(a*rate);voice[i:i+len(data)]+=data
L=(amb+swish+bp(450,2100)*.004);Rr=np.roll(amb,46)+swish*.92+bp(420,2100)*.004
ster=np.stack([L,Rr],axis=-1)
ster*=soft(0,.12)[:,None]*(1-soft(70.40,71.075))[:,None]
assert np.max(np.abs(voice[:,None]+ster))<.98
wav_file(R/'edit/locucion.wav',voice);wav_file(R/'edit/ambientes-y-efectos.wav',ster);wav_file(R/'edit/mezcla.wav',voice[:,None]+ster)
