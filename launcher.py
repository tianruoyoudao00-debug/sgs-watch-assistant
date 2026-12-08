"""Windows portable entry point: local web server plus a small tray control."""
import argparse
import atexit
import ctypes
import json
import os
from pathlib import Path
import sys
import threading
import time
import urllib.request
import webbrowser

VERSION='1.0.0'
DEFAULT_PORT=18767

def arguments():
    parser=argparse.ArgumentParser(description='SGS Watch Assistant')
    parser.add_argument('--port',type=int,default=DEFAULT_PORT)
    parser.add_argument('--data-dir',type=Path)
    parser.add_argument('--no-browser',action='store_true')
    parser.add_argument('--no-tray',action='store_true')
    parser.add_argument('--exit-after',type=float,default=0)
    parser.add_argument('--self-test',action='store_true')
    parser.add_argument('--report',type=Path)
    return parser.parse_args()

def icon_image():
    from PIL import Image,ImageDraw
    image=Image.new('RGBA',(64,64),(0,0,0,0));draw=ImageDraw.Draw(image)
    draw.rounded_rectangle((2,2,62,62),radius=15,fill='#34775e')
    for y in (17,31,45):draw.rounded_rectangle((17,y,47,y+5),radius=2,fill='#edf6ef')
    return image

def self_test():
    from app_paths import BUNDLE_DIR,ensure_data_dir
    from sgs_generals import GeneralReader,create_ocr
    from PIL import Image,ImageDraw,ImageFont
    import cv2
    root=ensure_data_dir()
    assert (BUNDLE_DIR/'sgs_web.html').is_file()
    assert (BUNDLE_DIR/'models'/'ch_PP-OCRv5_rec_mobile.onnx').stat().st_size>10000000
    import sgs_catalog as catalog
    assert len(catalog.records)>=500
    engine=create_ocr();assert '麹' in engine.text_rec.postprocess_op.character
    font_file=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'/'msyh.ttc'
    recognized=[]
    if font_file.exists():
        image=Image.new('RGB',(1280,720),'#bd8c66');draw=ImageDraw.Draw(image)
        draw.rectangle((50,35,91,220),fill='#216b49')
        font=ImageFont.truetype(str(font_file),25)
        for i,char in enumerate('神司马懿'):draw.text((55,45+i*34),char,font=font,fill='white')
        reader=GeneralReader();reader.engine=engine
        _,rows,_,_=reader.read(image);recognized=[row[1] for row in rows]
        assert '神司马懿' in recognized,recognized
    return {'ok':True,'version':VERSION,'roster_entries':len(catalog.records),'rare_char_supported':True,'recognized':recognized,'video_backend':bool(cv2.getBuildInformation().find('FFMPEG:')>=0)}

def main():
    args=arguments()
    if not 1024<=args.port<=65535:raise ValueError('Invalid local port')
    if args.data_dir:os.environ['SGS_DATA_DIR']=str(args.data_dir.resolve())
    # A bundled GUI app has no console streams. Libraries can safely write here.
    if sys.stdout is None:sys.stdout=open(os.devnull,'w')
    if sys.stderr is None:sys.stderr=open(os.devnull,'w')
    if args.self_test:
        result=self_test()
        if args.report:args.report.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(result,ensure_ascii=False));return
    url=f'http://127.0.0.1:{args.port}'
    try:
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(url+'/api/health',timeout=1) as response:existing=json.load(response)
        if existing.get('app')=='sgs-web' and existing.get('version')==VERSION:
            if not args.no_browser:webbrowser.open(url)
            return
    except Exception:pass
    from sgs_skill_lookup import app
    from sgs_live import live
    from waitress import create_server
    server=create_server(app,host='127.0.0.1',port=args.port,threads=6)
    finished=threading.Event();closing=threading.Lock();tray_icon=None
    def stop(icon=None,item=None):
        if not closing.acquire(blocking=False):return
        try:
            live.stop();server.close();finished.set()
            active_icon=icon or tray_icon
            if active_icon:active_icon.stop()
        finally:closing.release()
    atexit.register(stop)
    threading.Thread(target=server.run,daemon=True).start()
    if not args.no_browser:webbrowser.open(url)
    if args.exit_after:threading.Timer(args.exit_after,stop).start()
    if args.no_tray:
        try:finished.wait()
        except KeyboardInterrupt:stop()
    else:
        import pystray
        icon=pystray.Icon('sgs-watch-assistant',icon_image(),'三国杀观战助手',menu=pystray.Menu(
            pystray.MenuItem('打开观战助手',lambda icon,item:webbrowser.open(url),default=True),
            pystray.MenuItem('退出',stop)))
        tray_icon=icon
        icon.run()

if __name__=='__main__':
    try:main()
    except Exception:
        if '--self-test' in sys.argv:raise
        if os.name=='nt':ctypes.windll.user32.MessageBoxW(None,'程序未能启动。请确认本机端口未被占用，或重新解压发布包后重试。','三国杀观战助手',0x10)
        raise SystemExit(1)
