"""Cycles above, the engine below, and how much brighter the engine is, in stops, for each view. Runs inside Blender (for its picture library), without a scene."""
import OpenImageIO as oi, numpy as np, json, os, sys
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import game
G = game.current(); BUILD, _, PACK = game.folders(G); OUT = BUILD+'/compare'; W = np.array([.2126, .7152, .0722])
for v in json.load(open(PACK+'/level.json'))['views']:
    n = v['name']; a = oi.ImageBuf(f'{OUT}/{n}.exr').get_pixels(oi.FLOAT)[:, :, :3]; b = np.fromfile(f'{OUT}/{n}.bin', np.float16).reshape(1080, 1920, 4)[:, :, :3].astype(np.float32).reshape(540, 2, 960, 2, 3).mean((1, 3)); A = a.reshape(12, 45, 16, 60, 3).mean((1, 3)); B = b.reshape(12, 45, 16, 60, 3).mean((1, 3)); r = np.log2((B @ W+1e-4)/(A @ W+1e-4)); c = np.median(B/(A+1e-4), (0, 1)); c /= c @ W
    print(f'## {n:12} engine is {np.median(r):+.2f} stops brighter; nine tenths of the picture within {np.percentile(abs(r-np.median(r)), 90):.2f}; colour {c.round(2).tolist()}')
    m = np.exp(np.mean(np.log(a @ W+1e-3))); t = lambda x: (np.clip((lambda y: y/(1+y))(np.maximum(x, 0)/m*.18*1.6), 0, 1)**(1/2.2)*255).astype(np.uint8); im = np.concatenate([t(a), t(b)], 0).copy(); o = oi.ImageBuf(oi.ImageSpec(im.shape[1], im.shape[0], 3, oi.UINT8)); o.set_pixels(oi.ROI(), im); o.write(f'{OUT}/{n}.png')
print('## pictures in', OUT)
