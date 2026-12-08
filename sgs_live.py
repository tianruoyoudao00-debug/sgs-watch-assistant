"""Public Bilibili live source -> background frames -> latest general results."""
import re
import threading
import time
from urllib.parse import urlparse
import requests
from PIL import Image
from sgs_generals import GeneralReader
from sgs_capture import FramePump


def room_id(value):
    value=str(value).strip()
    if value.isdigit() and len(value)<13:return value
    u=urlparse(value)
    if u.scheme not in ('http','https') or u.hostname!='live.bilibili.com':
        raise ValueError('请输入 B 站直播间链接或数字房间号')
    match=re.fullmatch(r'/(?:blanc/)?(\d+)/?',u.path)
    if not match:raise ValueError('链接中没有找到直播间房间号')
    return match[1]


def resolve(room):
    r=requests.get('https://api.live.bilibili.com/xlive/web-room/v2/index/getRoomPlayInfo',params={
        'room_id':room,'protocol':'0,1','format':'0,1,2','codec':'0','qn':'10000','platform':'web','ptype':'8'
    },headers={'User-Agent':'Mozilla/5.0','Referer':'https://live.bilibili.com/'+room},timeout=(4,10))
    r.raise_for_status();response=r.json()
    if response.get('code')!=0:raise ValueError('直播平台返回：'+str(response.get('message','无法获取直播信息')))
    data=response.get('data') or {}
    if data.get('is_locked') or data.get('is_hidden') or data.get('encrypted'):
        raise ValueError('这个直播间受限，无法通过公开直播源识别')
    if data.get('live_status')!=1:raise ValueError('该直播间当前未开播')
    streams=((data.get('playurl_info') or {}).get('playurl') or {}).get('stream',[])
    candidates=[]
    for stream in streams:
        for fmt in stream.get('format',[]):
            for codec in fmt.get('codec',[]):
                if codec.get('codec_name')!='avc':continue
                for info in codec.get('url_info',[]):
                    url=info['host']+codec['base_url']+info.get('extra','')
                    host=urlparse(url).hostname or ''
                    if urlparse(url).scheme not in ('http','https') or not any(host==d or host.endswith('.'+d) for d in ('bilivideo.com','bilivideo.cn')):continue
                    candidates.append((fmt.get('format_name')!='flv',url))
    if not candidates:raise ValueError('平台没有提供可用的公开直播画面')
    return sorted(candidates,key=lambda x:x[0])[0][1]


class LiveDetector:
    def __init__(self):
        self.lock=threading.RLock();self.control=threading.Lock()
        self.event=threading.Event();self.thread=None
        self.latest={'state':'stopped','room':'','sequence':0,'generals':[],'skills':[],'frames':0,'mode':'landlord'}
        self.jpeg=None
        self.roster_reset=threading.Event()

    def status(self):
        with self.lock:
            data=dict(self.latest)
            updated=data.get('updated_at')
            data['frame_age']=round(time.time()-updated,1) if updated else None
            return data

    def update(self,**fields):
        with self.lock:self.latest.update(fields)

    def start(self,value,mode='auto'):
        room=room_id(value)
        if mode not in ('auto','landlord','qiji','identity'):raise ValueError('不支持的游戏模式')
        with self.control:
            self._stop()
            event=threading.Event();self.event=event
            with self.lock:
                self.latest={'state':'connecting','room':room,'sequence':0,'generals':[],'skills':[],'frames':0,'mode':mode,'message':'正在连接直播源'}
                self.jpeg=None
            self.thread=threading.Thread(target=self.run,args=(room,event),daemon=True);self.thread.start()
        return self.status()

    def set_mode(self,mode):
        if mode not in ('auto','landlord','qiji','identity'):raise ValueError('不支持的游戏模式')
        self.update(mode=mode,skills=[])
        return self.status()

    def clear_roster(self):
        self.roster_reset.set()
        self.update(generals=[])
        return self.status()

    def _stop(self):
        self.event.set()
        if self.thread and self.thread.is_alive():self.thread.join(timeout=12)

    def stop(self):
        with self.control:self._stop();self.update(state='stopped',message='后台检测已停止')
        return self.status()

    def run(self,room,event):
        engine=GeneralReader();frames=0
        while not event.is_set():
            pump=None
            try:
                url=resolve(room)
                if event.is_set():break
                pump=FramePump(url,event).start();last_sequence=0
                while not event.is_set():
                    sample=pump.next(last_sequence)
                    if sample is None:continue
                    last_sequence,image,received=sample
                    with self.lock:mode=self.latest.get('mode','landlord')
                    if self.roster_reset.is_set():
                        engine.clear_tracks();self.roster_reset.clear()
                    boxes,rows,elapsed,reused=engine.read(image,include_skills=mode in ('auto','qiji'),stabilize=True);frames+=1
                    import io
                    buffer=io.BytesIO();image.save(buffer,format='JPEG',quality=75)
                    with self.lock:
                        if event.is_set():break
                        if self.roster_reset.is_set():rows=[]
                        self.jpeg=buffer.getvalue()
                        self.latest.update(state='running',sequence=frames,frames=frames,updated_at=received,
                            elapsed=round(elapsed,3),reused=reused,message='本机后台持续检测中',
                            skills=engine.skill_rows if self.latest.get('mode') in ('auto','qiji') else [],
                            mode_detection=engine.mode_detection,
                            generals=[{'name':name,'confidence':confidence,'box':boxes[i],**engine.general_states.get(name,{})} for i,name,confidence in rows])
            except Exception as e:
                if event.is_set():break
                # Avoid exposing signed stream addresses through errors.
                message=str(e) if isinstance(e,ValueError) else '直播源连接失败，稍后自动重试'
                self.update(state='reconnecting',message=message)
            finally:
                if pump:pump.close()
            if event.wait(5):break


live=LiveDetector()
