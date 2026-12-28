from wan_free import generated_path,supported_image,BASE
from PIL import Image
import io
b=io.BytesIO();Image.new('RGB',(100,100),'#22bb99').save(b,'PNG')
assert supported_image(b.getvalue()).startswith(b'\x89PNG')
assert generated_path(BASE+'/gradio_api/file=/tmp/gradio/'+'a'*64+'/output.mp4').endswith('output.mp4')
for path in ('http://127.0.0.1/a.mp4','https://example.com/gradio_api/file=/tmp/gradio/'+'a'*64+'/o.mp4',BASE+'/gradio_api/file=/tmp/gradio/'+'a'*64+'/a.mp4?wrong=1'):
    try:generated_path(path)
    except ValueError:pass
    else:raise AssertionError('untrusted path')
print('wan guard checks OK')
