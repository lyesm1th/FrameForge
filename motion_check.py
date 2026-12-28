"""Compare motion on a known static pattern with injected translation."""
import engine as e,numpy as np,tempfile,time
from pathlib import Path
def measure(root):
    e.run(root,'-f','lavfi','-i','testsrc2=size=672x392:rate=30:duration=2','-vf',
          'loop=loop=59:size=1:start=0,crop=640:360:x=16+6*sin(n*2):y=16+4*cos(n*1.7)','-frames:v','60','-c:v','libx264','jitter.mp4')
    for effect in ('null','deshake=rx=16:ry=16:edge=blank'):
        t=time.monotonic()
        raw=e.run(root,'-i','jitter.mp4','-vf',effect+',format=gray','-f','rawvideo','-')
        frames=np.frombuffer(raw,np.uint8).reshape(-1,360,640).astype(np.float32)
        diff=np.abs(np.diff(frames[:,32:-32,32:-32],axis=0)).mean()
        print(effect,'mean absolute temporal difference',round(float(diff),3),'seconds',round(time.monotonic()-t,2))
if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=e.DATA) as tmp:measure(Path(tmp))
