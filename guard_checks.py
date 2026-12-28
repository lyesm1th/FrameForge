from unittest.mock import patch
import connections as c
from pathlib import Path
import tempfile
from workflow import *
with tempfile.TemporaryDirectory(dir=DATA) as root:
    with patch.object(c,'vault',Path(root)/'test'):
        c.configure('test-value-local-only')
        assert b'test-value-local-only' not in c.vault.read_bytes()
        with patch.object(c,'models',return_value=['gemma3:1b','qwen3:0.6b']),patch.object(c,'free') as price,patch.object(c,'call',side_effect=[ValueError(),dict(message=dict(content='{"ids":[0,2]}'))]):
            assert c.choose('local',dict(model='free',consent=False),1)==([0],'qwen3:0.6b')
            price.assert_not_called()
        with patch.object(c,'models',return_value=[]),patch.object(c,'call',return_value=dict(data=[dict(id='openrouter/free',pricing=dict(prompt='1',completion='0'))])) as mock:
            assert not c.choose('test',dict(model='free',consent=True),1)[0]
            assert mock.call_count==1 and mock.call_args.args[0]=='/api/v1/models'
        c.configure('')
        assert not c.vault.exists()
    import workflow,base64
    with patch.object(workflow,'DATA',Path(root)):
        brand=next(iter(defaults))
        style=dict(defaults[brand],effect='arrow',color='#123abc')
        run(Path(root),'-f','lavfi','-i','color=red:s=72x32','-frames:v','1','test.png')
        update_profile(dict(brand=brand,style=style,png=base64.b64encode((Path(root)/'test.png').read_bytes())))
        assert profiles()['brands'][brand]['color']=='#123abc' and profiles()['brands'][brand]['logo']
print('Privacy, pricing, DPAPI, fallback, PNG profile OK')
