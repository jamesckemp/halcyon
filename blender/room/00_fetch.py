"""Stage 0: download CC0 source assets (Poly Haven models/textures, Cleveland Museum of Art CC0 paintings/carpet, Natural Earth coastlines).
Run: cache/venv/bin/python 00_fetch.py"""
import json, os, sys, urllib.request, concurrent.futures as cf
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'downloads')
UA = {'User-Agent': 'asset-fetch/1.0'}
def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read()
def save(u, p):
    if os.path.commonpath([os.path.realpath(p), os.path.realpath(D)]) != os.path.realpath(D): raise ValueError('outside the downloads folder: ' + p)
    if os.path.exists(p) and os.path.getsize(p) > 0: return
    os.makedirs(os.path.dirname(p), exist_ok=True)
    b = get(u); open(p + '.part', 'wb').write(b); os.replace(p + '.part', p)
MODELS = {  # id: resolution
 'seadogs_compass':'2k','vintage_pocket_watch':'2k','magnifying_glass_01':'1k','round_spectacles':'1k',
 'book_encyclopedia_set_01':'2k','ArmChair_01':'2k','GreenChair_01':'2k','gallinera_chair':'2k','vintage_grandfather_clock_01':'2k',
 'vintage_cabinet_01':'2k','fancy_picture_frame_01':'2k','fancy_picture_frame_02':'2k','hanging_picture_frame_03':'1k','ornate_mirror_01':'2k',
 'brass_candleholders':'1k','mantel_clock_01':'2k','vintage_binocular':'1k','treasure_chest':'2k','marble_bust_01':'1k',
 'chinese_console_table':'1k','Chandelier_01':'1k','lambis_shell':'1k'}
TEX = {'wood_table_001':'8k','rosewood_veneer1':'8k','lacquered_cherry_wood':'2k','wood_cabinet_worn_long':'2k','dark_wood':'2k',
 'velour_velvet':'2k','brown_leather':'2k','leather_red_02':'2k','leather_red_03':'2k','fabric_leather_01':'2k','fabric_leather_02':'2k',
 'wooden_floor_01':'2k','wood_floor_worn':'2k','old_wood_floor':'2k','worn_plaster_wall':'2k','floral_jacquard':'2k','quatrefoil_jacquard_fabric':'2k','walnut_veneer':'2k','dirty_carpet':'2k','wool_boucle':'1k'}
jobs = []
for m, r in MODELS.items():
    f = json.loads(get(f'https://api.polyhaven.com/files/{m}'))['gltf'][r]['gltf']
    jobs.append((f['url'], f'{D}/models/{m}/{m}.gltf'))
    for k, v in f['include'].items(): jobs.append((v['url'], f'{D}/models/{m}/{k}'))
for t, r in TEX.items():
    f = json.loads(get(f'https://api.polyhaven.com/files/{t}'))
    for k, n in (('Diffuse','diff'),('nor_gl','nor'),('Rough','rough'),('Displacement','disp')):
        if k in f:
            rr = r if r in f[k] else sorted(f[k])[-1]
            fm = 'jpg' if n!='disp' else 'png'
            if fm not in f[k][rr]: fm = sorted(f[k][rr])[0]
            jobs.append((f[k][rr][fm]['url'], f'{D}/tex/{t}/{n}.{fm}'))
jobs.append(('https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_land.geojson', f'{D}/ne_50m_land.geojson'))
jobs.append(('https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_rivers_lake_centerlines.geojson', f'{D}/ne_50m_rivers.geojson'))
CMA = {'warship':'1975.80','wight':'1948.461','heade':'1970.161','boston':'2004.35','berck':'1940.534','carpet':'2015.61'}  # Cleveland Museum of Art Open Access, CC0
for n, i in CMA.items(): jobs.append((f'https://openaccess-cdn.clevelandart.org/{i}/{i}_web.jpg', f'{D}/art/{n}.jpg'))
with cf.ThreadPoolExecutor(12) as ex:
    fs = {ex.submit(save, *j): j for j in jobs}
    for f in cf.as_completed(fs):
        try: f.result()
        except Exception as e: print('FAIL', fs[f], e)
print('ok', len(jobs))
