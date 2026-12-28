"""Local timing tests with an original synthetic rhythm; no external music."""
from pathlib import Path
import tempfile
import engine,beat_sync,soundbed,autopilot
with tempfile.TemporaryDirectory() as d:
    root=Path(d);wav=root/'original.wav';soundbed.make(wav,12,112)
    m=beat_sync.upload(wav.read_bytes(),root,'Original test rhythm')
    assert m['duration']>=11.99 and len(m['waveform'])>50
    g=beat_sync.grid(beat_sync.audio_path(root,m['id']),.55,10.45)
    assert 107<=g['bpm']<=117 and len(g['beats'])>=8,g
    beat_sync.update_rights(root,m['id'],'Original test',[])
    assert beat_sync.library(root)[0]['source']=='Original test'
    sources=[dict(file=str(i),duration=d,segments=[],visual=dict(quality=[60],shots=[dict(score=60,keyframe=d/2)])) for i,d in enumerate([2.633,2.117,2.767,3.402])]
    opts=dict(track=m['id'],trackStart=.55,trackEnd=10.45,seconds=15,visualMontage=True,beatSync=True,freezeBeat=True,task='Динамічний ролик')
    engine.DATA=root;raw=autopilot.short_rows(sources,opts);clips,b=beat_sync.prepare(root,raw,sources,opts)
    assert len(clips)==4 and abs(sum(z-a for f,a,z,t in clips)-9.9)<.02
    assert all(c['aligned'] for c in b['cuts'][:-1]) and len(b['freezes'])==2,b
    print('Waveform, tempo, exact range and beat cuts passed.')

