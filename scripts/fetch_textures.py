"""Download CC0 PBR textures from Poly Haven (https://polyhaven.com, CC0)."""
import json, os, sys, urllib.request
opener=urllib.request.build_opener(); opener.addheaders=[('User-Agent','procedural-buildings-texture-fetch/1.0')]; urllib.request.install_opener(opener)
IDS = sys.argv[1:]
RES = '2k'
os.makedirs('textures', exist_ok=True)
for i in IDS:
    files = json.load(urllib.request.urlopen(f'https://api.polyhaven.com/files/{i}'))
    for m, key in [('Diffuse','diff'),('nor_gl','nor'),('Rough','rough'),('Displacement','disp'),('AO','ao'),('arm','arm')]:
        if m not in files: continue
        f = files[m].get(RES, {}).get('jpg') or files[m].get(RES, {}).get('png')
        if not f: continue
        ext = f['url'].rsplit('.',1)[1]
        out = f'textures/{i}_{key}.{ext}'
        if not os.path.exists(out):
            urllib.request.urlretrieve(f['url'], out)
        print(out)
