"""Decode public video sources using OpenCV's bundled video backend."""
import os
import threading
import time
import cv2
from PIL import Image

# Constant public playback headers only; no cookies or account credentials.
os.environ['OPENCV_FFMPEG_CAPTURE_OPTIONS']='user_agent;Mozilla/5.0|referer;https://live.bilibili.com/|rw_timeout;8000000'

class FramePump:
    def __init__(self,url,stop):
        self.url=url;self.stop=stop;self.closed=threading.Event()
        self.condition=threading.Condition();self.latest=None;self.error=None
        self.thread=threading.Thread(target=self.run,daemon=True)

    def start(self):self.thread.start();return self

    def run(self):
        cap=None
        try:
            cap=cv2.VideoCapture(self.url,cv2.CAP_FFMPEG,[cv2.CAP_PROP_OPEN_TIMEOUT_MSEC,8000,cv2.CAP_PROP_READ_TIMEOUT_MSEC,3000])
            if not cap.isOpened():raise RuntimeError('无法打开公开直播画面，稍后重试')
            sequence=0;sampled=0
            while not self.stop.is_set() and not self.closed.is_set():
                if not cap.grab():raise RuntimeError('直播源已断开，正在重连')
                now=time.monotonic()
                if now-sampled<1:continue
                ok,frame=cap.retrieve()
                if not ok:continue
                sampled=now;sequence+=1
                h,w=frame.shape[:2];ratio=min(1280/w,720/h)
                nw,nh=max(1,round(w*ratio)),max(1,round(h*ratio))
                frame=cv2.resize(frame,(nw,nh),interpolation=cv2.INTER_AREA if ratio<1 else cv2.INTER_LINEAR)
                left=(1280-nw)//2;top=(720-nh)//2
                frame=cv2.copyMakeBorder(frame,top,720-nh-top,left,1280-nw-left,cv2.BORDER_CONSTANT,value=0)
                image=Image.fromarray(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB))
                with self.condition:self.latest=(sequence,image,time.time());self.condition.notify_all()
        except Exception:
            with self.condition:self.error='直播源暂时不可用，正在自动重连';self.condition.notify_all()
        finally:
            if cap is not None:cap.release()

    def next(self,after,timeout=1):
        with self.condition:
            self.condition.wait_for(lambda:self.error or (self.latest and self.latest[0]>after) or self.stop.is_set(),timeout)
            if self.error:raise RuntimeError(self.error)
            return self.latest if self.latest and self.latest[0]>after else None

    def close(self):
        self.closed.set()
        if self.thread.is_alive():self.thread.join(timeout=10)
