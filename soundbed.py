"""Original procedural instrumental underscore; no samples, borrowed scores or external audio."""
import wave
import numpy as np
def make(path,seconds,tempo=112):
    rate=48000;n=max(1,int(rate*seconds));t=np.arange(n,dtype=np.float32)/rate
    rng=np.random.default_rng(8129);beat=60/tempo
    bass=np.zeros(n,dtype=np.float32);pad=np.zeros(n,dtype=np.float32);drums=np.zeros(n,dtype=np.float32)
    for i,start in enumerate(np.arange(0,seconds,beat)):
        p=int(start*rate);k=min(n-p,int(rate*.33))
        if k<=0:continue
        x=np.arange(k,dtype=np.float32)/rate
        drums[p:p+k]+=np.sin(2*np.pi*(45*x+6*(1-np.exp(-x*35))))*np.exp(-x*16)*.26
        if i%4 in (1,3):
            nn=rng.standard_normal(k).astype(np.float32);nn=np.concatenate(([0],np.diff(nn)))
            drums[p:p+k]+=nn*np.exp(-x*22)*.022
        freq=[55,58.27,49,43.65][(i//4)%4]
        k=min(n-p,int(rate*beat*.86));x=np.arange(k,dtype=np.float32)/rate
        env=np.minimum(1,x/.025)*np.exp(-x*3.5)*np.minimum(1,(k/rate-x)/.045)
        bass[p:p+k]+=(np.sin(2*np.pi*freq*x)+.15*np.sin(2*np.pi*freq*2*x))*env*.075
    for start in np.arange(beat/2,seconds,beat):
        p=int(start*rate);k=min(n-p,int(rate*.11));x=np.arange(k,dtype=np.float32)/rate
        noise=rng.standard_normal(k).astype(np.float32);noise=np.concatenate(([0],np.diff(noise)))
        drums[p:p+k]+=noise*np.exp(-x*54)*.015
    for i,start in enumerate(np.arange(0,seconds,beat*4)):
        p=int(start*rate);k=min(n-p,int(rate*beat*4));x=np.arange(k,dtype=np.float32)/rate;f=[110,116.54,98,87.31][i%4]
        env=np.minimum(1,x/.34)*np.minimum(1,(k/rate-x)/.48)
        pad[p:p+k]+=sum(np.sin(2*np.pi*f*m*x+.15*np.sin(2*np.pi*.35*x)) for m in (1,1.5,2,2.378))*env*.012
    fade=np.minimum(1,t/.08)*np.minimum(1,np.maximum(0,(seconds-t)/.45));mid=(bass+drums+pad)*fade
    audio=np.clip(np.stack([mid+.025*np.roll(pad,1100)*fade,mid+.025*np.roll(pad,1600)*fade],axis=1),-.85,.85)
    with wave.open(str(path),'wb') as w:
        w.setnchannels(2);w.setsampwidth(2);w.setframerate(rate);w.writeframes((audio*32767).astype('<i2').tobytes())
