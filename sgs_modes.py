"""Conservative visual mode detection; missing OCR never forces a downgrade."""
import time

LABELS={'unknown':'待识别','qiji':'奇技斗地主','landlord':'斗地主','identity':'军争八人'}

def infer(texts):
    joined=' '.join(''.join(str(t).split()) for t in texts)
    for word in ('奇技','奇迹斗地主','可选技能','选择额外技能'):
        if word in joined:return 'qiji','画面出现“'+word+'”','explicit'
    for word in ('军争八人','八人军争','八人场','军争'):
        if word in joined:return 'identity','画面出现“'+word+'”','explicit'
    for word in ('经典斗地主','常规斗地主','欢乐斗地主'):
        if word in joined:return 'landlord','画面出现“'+word+'”','explicit'
    if '斗地主' in joined:return 'landlord','画面出现“斗地主”','family'
    return None,'画面中暂缺明确模式文字','none'

class ModeTracker:
    def __init__(self):
        self.mode='unknown';self.evidence='等待画面中的模式提示'
        self.pending=None;self.hits=0;self.last_seen=None

    def observe(self,texts):
        candidate,evidence,strength=infer(texts)
        # Generic landlord labels also occur inside the special-skill variant.
        if self.mode=='qiji' and candidate=='landlord' and strength=='family':candidate=None
        if candidate:
            self.hits=self.hits+1 if candidate==self.pending else 1
            self.pending=candidate
            if self.hits>=2:
                self.mode=candidate;self.evidence=evidence;self.last_seen=time.monotonic()
        else:self.pending=None;self.hits=0
        return self.status()

    def status(self):
        return {'mode':self.mode,'label':LABELS[self.mode],'evidence':self.evidence,
                'pending':LABELS.get(self.pending),'confirmed':self.mode!='unknown'}
