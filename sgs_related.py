"""Explicit references and inline derived definitions from source descriptions."""
import re
from urllib.parse import quote

CARDS={
 '霹雳车':{'kind':'武器 · 攻击范围 9','effect':'你给其他角色造成伤害后，可以把该角色装备区里的全部牌弃置。','origin':'刘晔通过“破橹”使用的专属武器。','revision':'2024-02-15'},
 '太平要术':{'kind':'防具','effect':'锁定效果：属性伤害对你无效。你的手牌上限增加“场上势力种数减一”。此牌离开你的装备区后，先摸两张牌；随后若你的体力超过 1，再失去 1 点体力。','origin':'可由南华老仙“天书”等技能带入；请核对具体模式版本。','revision':'2024-02-15'},
 '玄剑':{'kind':'武器 · 攻击范围 3','effect':'使用普通【杀】时，可以把手中某一种花色的全部手牌一起当作这张【杀】。','origin':'友徐庶通过“侠行”获得并装备的衍生武器。','revision':'2025-09-02'},
}

def inline_entries(row):
    from sgs_catalog import skills_for,clean
    entries=[]
    for index,skill in enumerate(skills_for(row)):
        desc=clean(skill.get('desc'))
        pattern=r'(?:获得|拥有)[“"〖「]([\u4e00-\u9fff]{2,6})[”"〗」]\s*([（(])'
        for ordinal,m in enumerate(re.finditer(pattern,desc)):
            start=m.end();depth=1;end=start
            while end<len(desc) and depth:
                if desc[end] in '（(':depth+=1
                elif desc[end] in '）)':depth-=1
                end+=1
            if depth:continue
            entries.append({'key':f"derived:{row['id']}:{index}:{ordinal}",'name':m.group(1),'description':desc[start:end-1],'parent':skill['name']})
    return entries

def references(row,description=None):
    from sgs_catalog import skills_for,clean,skill_names,skill_name
    description=description if description is not None else '\n'.join(clean(s.get('desc')) for s in skills_for(row))
    own={skill_name(s.get('name')) for s in skills_for(row)}
    inline=inline_entries(row);definitions={x['name']:x for x in inline}
    vocabulary=skill_names();found=[];seen=set()
    for name in re.findall(r'[“"〖「『]([\u4e00-\u9fff]{2,6})[”"〗」』]',description):
        if name in seen or name in own:continue
        seen.add(name)
        if name in definitions:found.append({'key':definitions[name]['key'],'title':name,'kind':'衍生技能'})
        elif name in vocabulary:found.append({'query':name,'title':name,'kind':'引用技能'})
    for token in re.findall(r'【([^】]{1,15})】',description):
        name=skill_name(token)
        if name in seen:continue
        seen.add(name)
        if name in CARDS:found.append({'key':'card:'+name,'title':name,'kind':'相关牌'})
        elif len(name)>1:found.append({'key':'missing-card:'+name,'title':name,'kind':'相关牌 · 待补资料'})
    return found

def card_page(name):
    card=CARDS.get(name)
    url='https://wiki.biligame.com/msgs/'+quote(name)
    if not card:
        return {'title':name,'text':'【'+name+'】\n\n此牌的独立效果尚未收录。为避免把武将描述误当作牌的完整效果，请暂时核对原始卡牌图鉴。','source':'资料待补充','url':url,'related':[]}
    return {'title':name,'text':card['kind']+'\n\n【效果说明】\n'+card['effect']+'\n\n【关联】\n'+card['origin']+'\n\n以上为效果转述；请以本局牌面为准。', 'source':'三国杀移动版 WIKI · 效果转述','source_revision':card['revision'],'url':url,'related':[]}

def derived_page(key):
    from sgs_catalog import get
    _,owner,_,_=key.split(':');row=get(owner)
    entry=next((e for e in inline_entries(row) if e['key']==key),None)
    if not entry:raise ValueError('未找到该衍生技能的来源定义')
    return {'title':entry['name'],'text':'衍生技能 · '+row['name']+' / '+entry['parent']+'\n\n【'+entry['name']+'】\n'+entry['description'],
        'source':'三国杀移动版官网 · 从原技能括号说明拆出','fetched_at':row.get('fetched_at'),
        'url':'https://www.sanguosha.cn/hero-info.html?id='+str(row['id']),
        'related':references(row,entry['description'])}

def search_cards(q):
    return [{'key':'card:'+name,'title':name,'snippet':card['kind']+' · '+card['origin'],'url':'https://wiki.biligame.com/msgs/'+quote(name)} for name,card in CARDS.items() if q in name]

def search_derived(q):
    import json
    from app_paths import BUNDLE_DIR
    from sgs_catalog import records,lock
    with lock:rows=list(records.values())
    found={e['key']:{'key':e['key'],'title':e['name']+' · '+row['name'],'snippet':'衍生技能 · 来源：'+row['name']+' / '+e['parent'],'url':'https://www.sanguosha.cn/hero-info.html?id='+str(row['id'])} for row in rows for e in inline_entries(row) if q in e['name']}
    try:
        for e in json.loads((BUNDLE_DIR/'data'/'derived_index.json').read_text(encoding='utf-8')):
            if q in e['name'] and e['key'] not in found:
                found[e['key']]={'key':e['key'],'title':e['name']+' · '+e['owner_name'],'snippet':'衍生技能 · 来源：'+e['owner_name']+' / '+e['parent'],'url':'https://www.sanguosha.cn/hero-info.html?id='+str(e['owner'])}
    except (OSError,ValueError):pass
    return list(found.values())
