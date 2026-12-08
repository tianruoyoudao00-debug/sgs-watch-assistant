from flask import Flask, request, jsonify, send_file, Response
import requests, re, html
from bs4 import BeautifulSoup
from urllib.parse import quote
from pathlib import Path
from threading import Lock
from io import BytesIO
from PIL import Image
from sgs_generals import GeneralReader
import sgs_catalog as catalog
import sgs_related as related
from sgs_live import live

app = Flask(__name__)
API = 'https://wiki.biligame.com/msgs/api.php'
from app_paths import BUNDLE_DIR
ROOT = BUNDLE_DIR
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
reader = GeneralReader()
reader_lock = Lock()

@app.get('/')
def home():
    return send_file(ROOT / 'sgs_web.html')

@app.get('/api/health')
def health():
    return jsonify({'app':'sgs-web','version':'1.0.1'})

@app.post('/api/live/start')
def live_start():
    data=request.get_json(silent=True) or {}
    try:return jsonify(live.start(data.get('room',''),data.get('mode','auto')))
    except (ValueError,OSError) as e:return jsonify({'error':str(e)}),400

@app.post('/api/live/mode')
def live_mode():
    try:return jsonify(live.set_mode((request.get_json(silent=True) or {}).get('mode')))
    except ValueError as e:return jsonify({'error':str(e)}),400

@app.post('/api/live/stop')
def live_stop():
    return jsonify(live.stop())

@app.get('/api/live/status')
def live_status():
    response=jsonify(live.status());response.headers['Cache-Control']='no-store';return response

@app.post('/api/roster/clear')
def clear_roster():
    live.clear_roster()
    with reader_lock:reader.clear_tracks()
    return jsonify({'ok':True})

@app.get('/api/live/frame')
def live_frame():
    with live.lock:data=live.jpeg
    if not data:return Response(status=204,headers={'Cache-Control':'no-store'})
    return Response(data,mimetype='image/jpeg',headers={'Cache-Control':'no-store'})

@app.get('/web.js')
def web_script():
    return send_file(ROOT / 'sgs_web.js', mimetype='text/javascript')

@app.post('/api/recognize')
def recognize():
    if not reader_lock.acquire(blocking=False):
        return jsonify({'error':'正在识别上一帧，请稍后重试'}),429
    try:
        image=Image.open(BytesIO(request.get_data()))
        if image.width*image.height>12000000:
            return jsonify({'error':'画面过大，请使用小于 1200 万像素的图片'}),400
        stable=request.args.get('continuous')=='1'
        boxes,rows,elapsed,reused=reader.read(image,include_skills=request.args.get('mode') in ('auto','qiji'),stabilize=stable)
        return jsonify({'generals':[{'name':name,'confidence':confidence,'box':boxes[i],**(reader.general_states.get(name,{}) if stable else {})} for i,name,confidence in rows], 'skills':reader.skill_rows,'mode_detection':reader.mode_detection,'elapsed':round(elapsed,3),'reused':reused})
    except Exception:
        return jsonify({'error':'无法识别画面，请使用有效且清晰的图片后重试'}),400
    finally:
        reader_lock.release()

def wiki(params):
    r = requests.get(API, params={**params, 'format':'json'}, timeout=12, headers={'User-Agent':'SGS-Skill-Lookup/1.0 (personal reference tool)'})
    r.raise_for_status()
    r.encoding = 'utf-8'
    return r.json()

@app.get('/api/search')
def search():
    q = re.sub(r'\s+', ' ', request.args.get('q','').strip())[:40]
    if not q: return jsonify({'results':[]})
    if request.args.get('kind')=='card':
        rows=related.search_cards(q)
        return jsonify({'results':rows,'query':q,'source':'local','notice':('尚未收录此牌的独立说明。' if not rows else '卡牌效果转述，具体版本请核对本局牌面。'),'search_url':'https://wiki.biligame.com/msgs/'+quote(q)})
    if request.args.get('kind')=='skill':
        results=catalog.search_skills(q)+related.search_derived(q)
        return jsonify({'results':results,'query':q,'source':'cache','notice':('未找到该技能，可能尚未收录或识别有误，请核对技能名。' if not results else '同名技能按来源武将分别列出，请核对本局版本。'),'search_url':'https://www.sanguosha.cn/hero.html'})
    try:
        rows,source=catalog.search(q,refresh=request.args.get('refresh')=='1')
        return jsonify({'results':[catalog.result(row) for row in rows],'query':q,'source':source,'notice':('未找到该名字，官网可能尚未收录。请核对识别文字与版本。' if not rows else ''),'search_url':'https://www.sanguosha.cn/hero.html'})
    except Exception as e:
        rows=catalog.local_search(q)
        return jsonify({'results':[catalog.result(row) for row in rows],'query':q,'search_url':'https://www.sanguosha.cn/hero.html','notice':'官网暂时连接失败，已使用本地资料。' if rows else '官网暂时连接失败，且本机尚未缓存该武将。请稍后重试。'})

@app.get('/api/page')
def page():
    title = request.args.get('title','').strip()[:100]
    if not title: return jsonify({'error':'缺少页面名'}),400
    try:
        if title.startswith('derived:'):return jsonify(related.derived_page(title))
        if title.startswith(('card:','missing-card:')):return jsonify(related.card_page(title.split(':',1)[1]))
        if title.startswith('skill:'):
            _,owner,index=title.split(':');return jsonify(catalog.skill_page(owner,index))
        if title.startswith('official:'):
            return jsonify(catalog.page(title.split(':',1)[1]))
        rows,_=catalog.search(title)
        exact=[row for row in rows if catalog.normalize(row['name'])==catalog.normalize(title)]
        if exact:return jsonify(catalog.page(exact[0]['id']))
        data = wiki({'action':'parse','page':title,'prop':'text'})['parse']
        soup = BeautifulSoup(data['text']['*'],'html.parser')
        for tag in soup.select('script,style,.mw-editsection,.toc,.navbox,.breadcrumb,.finished-breadcrum,.reference,.mw-collapsible-toggle'):
            tag.decompose()
        lines = [re.sub(r'\s+',' ',s).strip() for s in soup.stripped_strings]
        lines = [s for s in lines if len(s)>1 and not s.startswith(('编辑','刷新缓存','创建日期'))]
        return jsonify({'title':data['title'],'text':'\n'.join(lines)[:9000], 'url':'https://wiki.biligame.com/msgs/'+quote(data['title'])})
    except Exception as e:
        return jsonify({'error':'资料暂时无法加载，请稍后重试'}),502


@app.before_request
def local_requests_only():
    from urllib.parse import urlsplit
    if request.host.split(':',1)[0] not in ('127.0.0.1','localhost'):
        return jsonify({'error':'仅允许本机访问'}),403
    origin=request.headers.get('Origin')
    if origin and origin!=request.host_url.rstrip('/'):
        return jsonify({'error':'不允许跨站访问本机助手'}),403
    if request.headers.get('Sec-Fetch-Site')=='cross-site':
        return jsonify({'error':'不允许跨站访问本机助手'}),403

@app.after_request
def privacy_headers(response):
    if request.path.startswith('/api/'):response.headers['Cache-Control']='no-store'
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['Referrer-Policy']='no-referrer'
    response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; media-src 'self' blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    return response

