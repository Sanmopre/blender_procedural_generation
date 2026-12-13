"""Download CC0 glTF models from Poly Haven (https://polyhaven.com, CC0)."""
import json, os, sys, urllib.request
opener=urllib.request.build_opener(); opener.addheaders=[('User-Agent','procedural-buildings-model-fetch/1.0')]; urllib.request.install_opener(opener)
for i in sys.argv[1:]:
    files = json.load(urllib.request.urlopen(f'https://api.polyhaven.com/files/{i}'))
    g = files['gltf']['1k']['gltf']
    d = f'models/{i}'; os.makedirs(d, exist_ok=True)
    urllib.request.urlretrieve(g['url'], f'{d}/{i}.gltf')
    for rel, f in g.get('include', {}).items():
        p = os.path.join(d, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
        urllib.request.urlretrieve(f['url'], p)
    print('ok', i)
