from pathlib import Path
import numpy as np, scipy.signal as sig, scipy.io.wavfile as wav, json
EP=Path(__file__).resolve().parent
OUT=EP/'salida'
OUT.mkdir(exist_ok=True)
sr=24000; T=83.7; n=round(sr*T); t=np.arange(n,dtype=np.float64)/sr; rng=np.random.default_rng(27191)
clips=[EP/'audio'/f'{i:02}.wav' for i in range(1,8)]; voices=[(.20,1,8.31),(8.95,2,13.34),(22.60,3,21.14),(48.6,4,5.98),(56.3,7,7.02),(65.95,5,9.78),(76.0,6,3.53)]
voice=np.zeros(n)
missing=[p.name for p in clips if not p.is_file()]
if missing:
    raise SystemExit('Faltan WAV del paquete privado en audio/: '+', '.join(missing)+'. Consulta README.md.')
for off,i,dur in voices:
 r,v=wav.read(clips[i-1]); y=v[:round(dur*sr)].astype(float)/32768; start=round(off*sr); y[:120]*=np.linspace(0,1,120); y[-240:]*=np.linspace(1,0,240); voice[start:start+len(y)]+=y*.98

def noise(lo,hi):
 x=sig.sosfilt(sig.butter(2,[lo,hi],btype='bandpass',fs=sr,output='sos'),rng.normal(size=n)); return x/(x.std()+1e-9)
def smooth(x):
 x=np.clip(x,0,1); return x*x*(3-2*x)
storm=smooth((t-46.4)/7.6)*(1-smooth((t-64.4)/2.8))
shore= .32+.24*np.sin(t*1.6+.4)**2+.19*np.sin(t*.54+2.1)**2
wash=noise(150,4600)*shore*.018+noise(60,580)*.021*shore
wind=noise(110,590)*(.006+.023*storm)*(.72+.28*np.sin(t*2.30)**2)+noise(330,1960)*.009*storm
base=wash+wind
waves=noise(35,390); wash_hi=noise(390,3200); peb=noise(710,5100); low=noise(23,71)
for hit,pow in [(45.29,.40),(53.22,.91),(57.87,.99),(62.52,1.19)]:
 d=t-hit; approach=smooth((d+2.2)/2.2)*np.exp(-np.maximum(0,d)*1.6); burst=smooth((d+.016)/.08)*np.exp(-np.maximum(0,d)*2.1); tail=smooth((d+.22)/.53)*np.exp(-np.maximum(0,d-.30)*.74);
 base+=pow*(waves*(.037*approach+.095*burst)+wash_hi*(.045*burst+.027*tail)+low*.062*burst+peb*.012*tail)
for h in [62.61,62.79,63.08]:
 d=t-h; fx=smooth(d/.027)*np.exp(-np.maximum(0,d)*9.2); base+=fx*(low*.035+peb*.035)
for h in [.53,.84,1.26,3.90,4.34]:
 d=t-h; fx=smooth((d+.14)/.12)*np.exp(-np.maximum(0,d)*17.);base+=fx*(noise(160,930)*.015+low*.009)
mask=sig.sosfilt(sig.butter(2,8,fs=sr,output='sos'),np.abs(voice)); duck=1.-.56*smooth(mask/.045)
ends=smooth(t/.12)*(1.-smooth((t-(T-.3))/.3)); base*=ends
l=voice+base*duck; r=voice+(base*.80+np.roll(wash,85)*.20)*duck
out=np.tanh(np.c_[l,r]*1.08); wav.write(OUT/'mezcla.wav',sr,(out*29350).astype('<i2'));wav.write(OUT/'voz.wav',sr,(voice*30000).astype('<i2'));wav.write(OUT/'ambiente.wav',sr,(np.clip(base,-1,1)*30000).astype('<i2'))
(OUT/'placement.json').write_text(json.dumps(voices))
