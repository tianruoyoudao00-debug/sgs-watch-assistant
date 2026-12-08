"""Mobile edition official general API with persistent local cache."""
from pathlib import Path
from datetime import datetime, timezone, timedelta
from threading import RLock
import json
import requests
from bs4 import BeautifulSoup

from app_paths import BUNDLE_DIR,DATA_DIR
CACHE=DATA_DIR/'generals.json'
SEED=BUNDLE_DIR/'data'/'roster.json'
API='https://www.sanguosha.cn/api/generals'
lock=RLock()

def load():
    try:seed=json.loads(SEED.read_text(encoding='utf-8'))
    except (OSError,ValueError):seed={}
    try:seed.update(json.loads(CACHE.read_text(encoding='utf-8')))
    except (OSError,ValueError):pass
    return seed

records=load()

def normalize(name):
    import re
    return ''.join(re.findall(r'[\u4e00-\u9fffA-Za-z0-9]',name))

def save_rows(rows):
    now=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    with lock:
        for row in rows:
            if isinstance(row,dict) and row.get('id') and row.get('name'):
                records[str(row['id'])]={**{k:row.get(k) for k in ('id','name','nation','life','skills')},'fetched_at':now}
        CACHE.parent.mkdir(parents=True,exist_ok=True)
        temporary=CACHE.with_suffix('.tmp')
        temporary.write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8');temporary.replace(CACHE)

def local_search(q):
    q=normalize(q)
    with lock:rows=[dict(x) for x in records.values() if q in normalize(x['name'])]
    return sorted(rows,key=lambda x:(normalize(x['name'])!=q,len(x['name'])))[:12]

def search(q,refresh=False):
    cached=local_search(q)
    if cached and not refresh:return cached,'cache'
    term=q
    if len(q)>=3 and q[0] in '界谋星族友' and '·' not in q:term=q[0]+'·'+q[1:]
    r=requests.get(API+'/search',params={'search':term,'perPage':12,'page':1},timeout=(4,10))
    r.raise_for_status();rows=r.json()['data']
    if not isinstance(rows,list):raise ValueError('官网返回了无法读取的数据')
    save_rows(rows)
    return local_search(q),'official'

def get(key):
    key=str(int(key))
    with lock:record=records.get(key)
    if record and not record.get('needs_details'):return dict(record)
    if not record:raise ValueError('本地姓名索引尚未收录该武将')
    response=requests.get(API+'/search',params={'search':record['name'],'perPage':30,'page':1},timeout=(4,12))
    response.raise_for_status();save_rows(response.json()['data'])
    with lock:record=records.get(key)
    if not record or record.get('needs_details'):raise ValueError('官网暂时未返回这个版本的技能资料')
    return dict(record)

def clean(text):return BeautifulSoup(str(text or ''),'html.parser').get_text('\n',strip=True)

def skills_for(row):
    skills=row.get('skills') or []
    # Search and detail APIs use different skill representations.
    if isinstance(skills,dict):
        skills=skills.get('sf',[])
        return [dict(name=x.split('|',1)[0],desc=x.split('|',1)[1] if '|' in x else '') if isinstance(x,str) else x for x in skills]
    return skills

def result(row):
    skills=skills_for(row)
    return {'key':'official:'+str(row['id']),'title':row['name'],'snippet':f"{row.get('nation') or ''} · {row.get('life') or '?'} 体力 · "+' / '.join(clean(s.get('name')) for s in skills), 'url':'https://www.sanguosha.cn/hero-info.html?id='+str(row['id'])}

def page(key):
    from sgs_related import references
    row=get(key);skills=skills_for(row)
    text=f"{row.get('nation') or ''} · {row.get('life') or '?'} 体力\n\n"
    text+='\n\n'.join('【'+clean(s.get('name'))+'】\n'+clean(s.get('desc')) for s in skills)
    if not skills:text+='官网暂未提供该武将的身份模式技能说明。'
    return {**result(row),'text':text,'source':'三国杀移动版官网','fetched_at':row.get('fetched_at'),'cached':True,'related':references(row)}

def skill_name(text):
    import re
    return ''.join(re.findall(r'[\u4e00-\u9fff]',clean(text)))

def skill_names():
    from sgs_related import inline_entries
    with lock:
        names={skill_name(s.get('name')) for row in records.values() for s in skills_for(row) if s.get('name')}
        names.update(e['name'] for row in records.values() for e in inline_entries(row))
        try:names.update(e['name'] for e in json.loads((BUNDLE_DIR/'data'/'derived_index.json').read_text(encoding='utf-8')))
        except (OSError,ValueError):pass
        return names

def search_skills(q):
    q=skill_name(q);found=[]
    if not q:return []
    with lock:rows=list(records.values())
    for row in rows:
        for i,s in enumerate(skills_for(row)):
            name=skill_name(s.get('name'))
            if q not in name:continue
            found.append({'key':f"skill:{row['id']}:{i}",'title':name+' · '+row['name'],
                'snippet':'独立技能 · 来源武将：'+row['name']+' · '+clean(s.get('desc'))[:90],
                'url':'https://www.sanguosha.cn/hero-info.html?id='+str(row['id']), 'exact':name==q})
    return sorted(found,key=lambda x:(not x['exact'],len(x['title'])))[:30]

def skill_page(owner,index):
    from sgs_related import references
    row=get(owner);skill=skills_for(row)[int(index)];name=skill_name(skill.get('name'))
    return {'title':name,'text':'独立技能 · 来源武将：'+row['name']+'\n\n【'+name+'】\n'+clean(skill.get('desc'))+'\n\n奇技斗地主的附加技能可独立于当前武将存在。请核对本局技能描述与对应版本。',
        'url':'https://www.sanguosha.cn/hero-info.html?id='+str(row['id']),
        'source':'三国杀移动版官网','fetched_at':row.get('fetched_at'),'related':references(row,clean(skill.get('desc')))}
