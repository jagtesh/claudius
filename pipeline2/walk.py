# walk.py OLD_WORLD_BIN SCENE_DIR: where he can walk and how high the ground is, plus the joints of his body -> SCENE_DIR/world.bin
import json, struct, sys
b = open(sys.argv[1], 'rb').read(); n = struct.unpack('<Q', b[:8])[0]; h = json.loads(b[16:16+n]); base = 16 + n; w = h['walk']; q = h['height']
A = b[base+w['o']:base+w['o']+w['w']*w['h']]; H = b[base+q['o']:base+q['o']+q['nx']*q['ny']*4]
J = json.load(open(sys.argv[2] + '/scene.json'))['joints']; o = json.dumps(dict(walk=dict(w, o=0), height=dict(q, o=len(A)), joints=J)).encode()
open(sys.argv[2] + '/world.bin', 'wb').write(struct.pack('<QQ', len(o), 0) + o + A + H); print(h.get('joints')); print(len(o) + len(A) + len(H), 'bytes')
