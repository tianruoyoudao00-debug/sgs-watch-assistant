"""Read vertical general nameplates, without recognizing cards or skill buttons."""
import time
import re
import cv2
import numpy as np
from pathlib import Path
from rapidocr_onnxruntime import RapidOCR
from sgs_modes import ModeTracker


def create_ocr():
    import onnxruntime
    onnxruntime.disable_telemetry_events()
    model=Path(__file__).parent/'models'/'ch_PP-OCRv5_rec_mobile.onnx'
    options={'rec_model_path':str(model)} if model.exists() else {}
    return RapidOCR(intra_op_num_threads=2,inter_op_num_threads=2,**options)


class GeneralReader:
    def __init__(self):
        self.engine = None
        self.boxes = []
        self.detected_at = 0
        self.cache = {}
        self.thumbnail = None
        self.last = ([], [])
        self.shape = None
        self.include_skills=False
        self.text_boxes=[]
        self.skill_rows=[]
        self.skills_at=0
        self.skill_vocabulary=None
        self.valid_names=None
        self.tracks={}
        self.general_states={}
        self.retention_seconds=60
        self.mode_tracker=ModeTracker()
        self.mode_detection=self.mode_tracker.status()
        self.scene_texts=[]

    def read(self, image, include_skills=False, stabilize=False):
        start = time.perf_counter()
        mode_changed=self.include_skills!=include_skills
        self.include_skills=include_skills
        if not include_skills:self.skill_rows=[]
        frame = cv2.cvtColor(np.asarray(image.convert('RGB')), cv2.COLOR_RGB2BGR)
        thumbnail = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (160,90))
        delta = np.abs(thumbnail.astype(float)-self.thumbnail) if self.thumbnail is not None else np.full((90,160),255.)
        difference = delta.mean()
        shape_changed = self.shape != frame.shape or mode_changed
        self.shape = frame.shape
        if not shape_changed and difference<.35 and delta.max()<8:
            if include_skills:self.mode_detection=self.mode_tracker.observe(self.scene_texts)
            output=self.confirm(*self.last) if stabilize else self.last
            return (*output, time.perf_counter()-start, True)
        self.thumbnail = thumbnail
        if self.engine is None:
            self.engine = create_ocr()
        # Reuse nameplate locations between occasional relocation passes.
        if time.monotonic()-self.detected_at>2.5 or not self.boxes or shape_changed or difference>20:
            raw,_ = self.engine.text_det(frame)
            self.text_boxes=list(raw) if raw is not None else []
            self.boxes=[]
            for box in raw if raw is not None else []:
                w=np.ptp(box[:,0]);h=np.ptp(box[:,1])
                if h>w*1.6 and 10<w<frame.shape[1]*.05 and 24<h<frame.shape[0]*.25:
                    self.boxes.append(box)
            self.boxes.sort(key=lambda b:(round(np.mean(b[:,1])/70),np.mean(b[:,0])))
            self.detected_at=time.monotonic()
        if include_skills and (time.monotonic()-self.skills_at>2.5 or mode_changed):
            self.read_skills(frame)
        if not self.boxes:
            self.last=([],[])
            output=self.confirm([],[]) if stabilize else self.last
            return *output,time.perf_counter()-start,False
        crops=self.engine.get_crop_img_list(frame,np.array(self.boxes))
        pending=[];indices=[];values={};fingerprints={}
        for i,(box,crop) in enumerate(zip(self.boxes,crops)):
            key=tuple((np.asarray(box).mean(axis=0)/8).astype(int))
            tiny=cv2.resize(cv2.cvtColor(crop,cv2.COLOR_BGR2GRAY),(64,20))
            fingerprints[i]=(key,tiny)
            old=self.cache.get(key)
            cache_age=time.monotonic()-old[2] if old and len(old)>2 else 999
            if old and cache_age<(15 if old[1][1]>=.85 else 2) and np.abs(tiny.astype(float)-old[0]).mean()<2.5:values[i]=old[1]
            else:pending.append(crop);indices.append(i)
        if pending:
            recognized,_=self.engine.text_rec(pending)
            for i,value in zip(indices,recognized):
                values[i]=value;key,tiny=fingerprints[i];self.cache[key]=(tiny,value,time.monotonic())
        names=[];rects=[]
        for i,box in enumerate(self.boxes):
            text,confidence=values.get(i,('',0))
            text=''.join(re.findall(r'[\u4e00-\u9fff]',text))
            if text in ('救我','判定结果','结束出牌','地主强度'):continue
            validated=self.validate_name(text)
            if not validated or confidence<.85:
                retry=self.retry_vertical(frame,box)
                if retry and (not validated or retry[1]>confidence):
                    validated,confidence=retry
                    key,tiny=fingerprints[i];self.cache[key]=(tiny,(validated,confidence),time.monotonic())
            if confidence<.78 or not validated or not 2<=len(validated)<=7:continue
            if not validated:continue
            text=validated
            x,y=np.min(box,axis=0).astype(int);r,b=np.max(box,axis=0).astype(int)
            rects.append((int(x)-2,int(y)-2,int(r)+2,int(b)+2))
            names.append((len(rects)-1,text,float(confidence)))
        self.cache={k:v for k,v in self.cache.items() if k in {x[0] for x in fingerprints.values()}}
        self.last=(rects,names)
        output=self.confirm(rects,names) if stabilize else self.last
        return *output,time.perf_counter()-start,not pending

    def validate_name(self,text):
        if self.valid_names is None:
            from sgs_catalog import records,skill_name,lock
            with lock:self.valid_names={skill_name(row['name']) for row in records.values()}
        text=text.replace('夏候','夏侯')
        variants=[text]
        for _ in range(2):
            for value in list(variants):
                if len(value)>2 and (value[0] in '魏蜀吴群晋奥昊种' or (value[0] in '神魔' and value[1]==value[0])):
                    candidate=value[1:]
                    if candidate not in variants:variants.append(candidate)
        return next((value for value in variants if value in self.valid_names),None)

    def retry_vertical(self,frame,box):
        x,y=np.min(box,axis=0).astype(int);r,b=np.max(box,axis=0).astype(int)
        crop=frame[max(0,y):b,max(0,x):r]
        if crop.size==0 or crop.shape[1]<10:return None
        gray=cv2.cvtColor(crop,cv2.COLOR_BGR2GRAY)
        inner=gray[:,int(gray.shape[1]*.2):int(gray.shape[1]*.8)]
        projection=(inner>max(125,float(np.median(inner))+25)).sum(axis=1)
        groups=[];begin=None
        for i,value in enumerate(projection):
            if value>=2 and begin is None:begin=i
            if (value<2 or i==len(projection)-1) and begin is not None:
                if i-begin>=max(6,crop.shape[1]*.25):groups.append((max(0,begin-1),min(len(projection),i+1)))
                begin=None
        if not 2<=len(groups)<=7:return None
        pieces=[]
        for a,b in groups:
            glyph=cv2.resize(crop[a:b,2:-2],(32,36),interpolation=cv2.INTER_CUBIC)
            pieces.append(cv2.copyMakeBorder(glyph,3,3,2,2,cv2.BORDER_REPLICATE))
        results,_=self.engine.text_rec([np.concatenate(pieces,axis=1)])
        text,confidence=results[0];name=self.validate_name(''.join(re.findall(r'[\u4e00-\u9fff]',text)))
        return (name,float(confidence)) if name and confidence>=.78 else None

    def confirm(self,rects,rows):
        now=time.monotonic();seen=set()
        # Tentative hits must be consecutive; confirmed names survive OCR gaps.
        self.tracks={name:t for name,t in self.tracks.items()
                     if now-t['last']<(self.retention_seconds if t.get('confirmed') else 4)}
        for index,name,confidence in rows:
            if name in seen:continue
            seen.add(name);old=self.tracks.get(name)
            hits=old['hits']+1 if old and now-old['last']<4 else 1
            confirmed=bool(old and old.get('confirmed')) or hits>=2
            self.tracks[name]={'hits':hits,'confirmed':confirmed,'last':now,'box':rects[index],'confidence':confidence}
        boxes=[];names=[]
        self.general_states={}
        for name,t in sorted(self.tracks.items(),key=lambda item:item[0] not in seen):
            if not t.get('confirmed'):continue
            boxes.append(t['box']);names.append((len(boxes)-1,name,t['confidence']))
            self.general_states[name]={'remembered':name not in seen,'last_seen_seconds':round(now-t['last'],1)}
        return boxes,names

    def clear_tracks(self):
        self.tracks.clear();self.general_states.clear()

    def read_skills(self,frame):
        from sgs_catalog import skill_names,skill_name
        if self.skill_vocabulary is None:self.skill_vocabulary=skill_names()
        candidates=[]
        for box in self.text_boxes:
            w=np.ptp(box[:,0]);h=np.ptp(box[:,1])
            if 1.05<w/max(h,1)<16 and 10<h<frame.shape[0]*.10 and 20<w<frame.shape[1]*.55:
                candidates.append(box)
        rows=[];scene_texts=[]
        if candidates:
            crops=self.engine.get_crop_img_list(frame,np.array(candidates))
            results,_=self.engine.text_rec(crops)
            for box,(text,confidence) in zip(candidates,results):
                if confidence>=.7:scene_texts.append(text)
                name=skill_name(text)
                # A known nameplate OCR confusion, confirmed against the option screenshot.
                if name=='扦难':name='扞难'
                if confidence<.65 or name not in self.skill_vocabulary:continue
                x,y=np.min(box,axis=0).astype(int);r,b=np.max(box,axis=0).astype(int)
                rows.append({'name':name,'confidence':float(confidence),'box':[int(x),int(y),int(r),int(b)]})
        self.skill_rows=rows;self.skills_at=time.monotonic()
        self.scene_texts=scene_texts
        self.mode_detection=self.mode_tracker.observe(scene_texts)
