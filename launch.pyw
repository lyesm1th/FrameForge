import ctypes,sys,webbrowser,http.client,time,os
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
def running():
    try:
        conn=http.client.HTTPConnection('127.0.0.1',8765,timeout=1)
        conn.request('GET','/health')
        return conn.getresponse().read(64)==b'FrameForge/12'
    except OSError:return False
def main():
    url='http://127.0.0.1:8765/'
    if running():
        webbrowser.open(url)
        return
    import studio,importlib.util
    for name in ['faster_whisper','numpy','PIL']:
        if not importlib.util.find_spec(name):raise RuntimeError('Відсутній модуль '+name)
    for name in ['ffmpeg.exe','ffprobe.exe']:
        if not (studio.BIN/name).is_file():raise RuntimeError('Не знайдено '+name+'. Перевірте FRAMEFORGE_BIN.')
    from pathlib import Path
    if not any((Path.home()/'.cache'/'huggingface'/'hub'/'models--Systran--faster-whisper-small'/'snapshots').glob('*/model.bin')):
        raise RuntimeError('Не знайдено локальну модель Faster Whisper Small.')
    try:server=studio.make_server()
    except OSError:
        time.sleep(1)
        if running():return webbrowser.open(url)
        raise RuntimeError('Порт 8765 зайнятий. Закрийте попередню версію студії.')
    studio.start()
    webbrowser.open(url)
    server.serve_forever()
if __name__=='__main__':
    try:main()
    except Exception as exc:
        ctypes.windll.user32.MessageBoxW(None,str(exc),'FrameForge Studio',16)
