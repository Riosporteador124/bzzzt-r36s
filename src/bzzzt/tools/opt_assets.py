"""Shader, sprite-mesh, and runtime asset optimizations for Bzzzt on Mali-G31 (R36S Max):
1. Lower GLES3 fragment shader default float precision to mediump while keeping
   TEXCOORD varyings and time/projection/ST/TexelSize uniforms highp (UV-exact FP16 ALU).
2. Eliminate dead _AlphaTex second texture fetch in _EnableExternalAlpha shaders
   (zero split-alpha ETC1 textures exist; halves texture fetches on all sprites).
3. Replace standalone (unpacked, non-atlas) tight Sprite meshes (>8 verts) with exact
   Full-Rect 4-vertex/6-index quads (slashes dynamic batching CPU & buffer uploads).
4. Tune Physics2DSettings (vel=6, pos=2) and disable VSync across QualitySettings tiers.
"""
import re
import struct
from pathlib import Path

from pmunity.unity_io import Loaded
from pmunity.shaders import blob as B, convert as C, glsl

_FRAG_HIGHP_RE = re.compile(r'^([ \t]*)precision\s+highp\s+float\s*;', re.M)
_IN_TC_RE = re.compile(r'^([ \t]*in\s+)(vec[234]|float)(\s+vs_TEXCOORD\w*\s*;)', re.M)
_UNI_HIGHP_RE = re.compile(
    r'^([ \t]*uniform\s+)(vec[234]|float)(\s+(?:_Time|_SinTime|_CosTime|_ScreenParams|_ProjectionParams|_ZBufferParams|\w+_ST|\w+_TexelSize)\s*;)',
    re.M,
)
_ALPHATEX_CALL_RE = re.compile(r'texture\(\s*_AlphaTex\s*,[^)]+\)')
_EN_EXT_ALPHA_USE_RE = re.compile(r'(?<!float\s)\b_EnableExternalAlpha\b')


def _optimize_fragment_seg(seg):
    orig = seg
    if _FRAG_HIGHP_RE.search(seg):
        seg = _FRAG_HIGHP_RE.sub(r'\1precision mediump float;', seg, count=1)
        seg = _IN_TC_RE.sub(r'\1highp \2\3', seg)
        seg = _UNI_HIGHP_RE.sub(r'\1highp \2\3', seg)
    if '_AlphaTex' in seg and '_EnableExternalAlpha' in seg and 'texture(_AlphaTex' in seg:
        lines = seg.splitlines(True)
        out_l = []
        for ln in lines:
            s = ln.lstrip()
            if not s.startswith('uniform'):
                ln = _ALPHATEX_CALL_RE.sub('vec4(0.0)', ln)
                if '_EnableExternalAlpha' in ln:
                    ln = _EN_EXT_ALPHA_USE_RE.sub('0.0', ln)
            out_l.append(ln)
        seg = ''.join(out_l)
    return seg, (seg != orig)


def optimize_frag_code(code):
    blocks = list(glsl.stage_blocks(code))
    if not blocks:
        return code, False
    changed = False
    out = []
    last = 0
    for stage, a, b in blocks:
        out.append(code[last:a])
        seg = code[a:b]
        if stage == 'FRAGMENT':
            seg2, ch = _optimize_fragment_seg(seg)
            if ch:
                changed = True
                seg = seg2
        out.append(seg)
        last = b
    out.append(code[last:])
    return ''.join(out), changed


def apply_frag_opts_tree(tree):
    if B.PLATFORM_GLES3PLUS not in tree['platforms']:
        return 0
    blobs = B.ShaderBlobs(tree)
    entries = C.platform_entries(tree, B.PLATFORM_GLES3PLUS, blobs)
    segs = blobs.segments(B.PLATFORM_GLES3PLUS)
    changed_progs = 0
    new_entries = []
    for e in entries:
        if isinstance(e, B.Entry) and e.code:
            code = e.code.decode('utf-8', 'replace')
            ncode, ch = optimize_frag_code(code)
            if ch:
                e2 = e.copy()
                e2.code = ncode.encode('utf-8')
                new_entries.append(e2)
                changed_progs += 1
                continue
        new_entries.append(e)
    if changed_progs:
        blobs.set_entries(B.PLATFORM_GLES3PLUS, new_entries, segs if blobs.nested else None)
        blobs.store()
    return changed_progs


_QUAD_IDX = struct.pack('<6H', 3, 0, 1, 2, 1, 0)
_QUAD_UV_ZERO = b'\x00' * 32


def simplify_sprite_tree(t, min_verts=9):
    rd = t.get('m_RD')
    if not rd:
        return 0
    vd = rd.get('m_VertexData')
    if not vd:
        return 0
    vc = vd.get('m_VertexCount', 0)
    if vc < min_verts:
        return 0
    sraw = rd.get('settingsRaw', 0)
    if (sraw & 0x3F) != 0:
        return 0
    atlas = t.get('m_SpriteAtlas')
    if atlas and atlas.get('m_PathID', 0) != 0:
        return 0
    if rd.get('m_BindPose'):
        return 0
    subs = rd.get('m_SubMeshes')
    if not subs or len(subs) != 1 or subs[0].get('topology', 0) != 0:
        return 0
    ch = [c for c in vd.get('m_Channels', []) if c.get('dimension', 0) > 0]
    if len(ch) != 2:
        return 0
    if ch[0].get('stream') != 0 or ch[0].get('offset') != 0 or ch[0].get('format') != 0 or ch[0].get('dimension') != 3:
        return 0
    if ch[1].get('stream') != 1 or ch[1].get('offset') != 0 or ch[1].get('format') != 0 or ch[1].get('dimension') != 2:
        return 0
    buf = bytes(vd.get('m_DataSize', b''))
    s0_len = vc * 12
    if len(buf) < s0_len or any(buf[s0_len:]):
        return 0
    xs, ys = [], []
    for i in range(vc):
        x, y, z = struct.unpack_from('<3f', buf, i * 12)
        if z != 0.0:
            return 0
        xs.append(x)
        ys.append(y)
    x0, x1 = min(xs), max(xs)
    y0, y1 = min(ys), max(ys)
    uvt = rd.get('uvTransform', {})
    rect = t.get('m_Rect', {})
    if uvt and rect:
        ux0 = x0 * uvt['x'] + uvt['y']
        ux1 = x1 * uvt['x'] + uvt['y']
        uy0 = y0 * uvt['z'] + uvt['w']
        uy1 = y1 * uvt['z'] + uvt['w']
        rx0, rx1 = rect['x'] - 1.5, rect['x'] + rect['width'] + 1.5
        ry0, ry1 = rect['y'] - 1.5, rect['y'] + rect['height'] + 1.5
        if min(ux0, ux1) < rx0 or max(ux0, ux1) > rx1 or min(uy0, uy1) < ry0 or max(uy0, uy1) > ry1:
            return 0
    quad_v = struct.pack('<12f', x0, y1, 0.0, x1, y0, 0.0, x1, y1, 0.0, x0, y0, 0.0) + _QUAD_UV_ZERO
    old_idx = len(rd.get('m_IndexBuffer', b'')) // 2
    vd['m_VertexCount'] = 4
    vd['m_DataSize'] = quad_v
    rd['m_IndexBuffer'] = _QUAD_IDX
    subs[0]['indexCount'] = 6
    subs[0]['vertexCount'] = 4
    rd['settingsRaw'] = sraw & ~0x40
    return old_idx - 6


def patch_file(path, frag_opts=True, simplify_sprites=True, min_sprite_verts=9):
    path = Path(path)
    if not path.is_file():
        return []
    lf = Loaded(str(path))
    changes = []
    changed = False
    mp_shaders = 0
    mp_progs = 0
    if frag_opts:
        for pid, o in lf.objects('Shader'):
            t = o.read_typetree()
            nmp = apply_frag_opts_tree(t)
            if nmp:
                mp_shaders += 1
                mp_progs += nmp
                o.save_typetree(t)
                changed = True
    if mp_shaders:
        changes.append(f'frag-opts: {mp_shaders} shaders ({mp_progs} progs)')
    if simplify_sprites:
        sp_cnt = 0
        idx_saved = 0
        for pid, o in lf.objects('Sprite'):
            t = o.read_typetree()
            saved = simplify_sprite_tree(t, min_verts=min_sprite_verts)
            if saved > 0:
                o.save_typetree(t)
                sp_cnt += 1
                idx_saved += saved
                changed = True
        if sp_cnt:
            changes.append(f'quad-sprites: {sp_cnt} sprites (-{idx_saved} indices)')
    if changed:
        tmp = path.with_suffix(path.suffix + '.opt-tmp')
        data = lf.save()
        lf.close()
        tmp.write_bytes(data)
        tmp.replace(path)
    else:
        lf.close()
    return changes


def patch_gm(path):
    path = Path(path)
    if not path.is_file():
        return []
    lf = Loaded(str(path))
    changes = []
    changed = False
    for pid, o in lf.objects('Physics2DSettings'):
        t = o.read_typetree()
        p2d_ch = False
        if t.get('m_VelocityIterations', 8) > 6 or t.get('m_PositionIterations', 3) > 2:
            t['m_VelocityIterations'] = 6
            t['m_PositionIterations'] = 2
            p2d_ch = True
        jo = t.get('m_JobOptions')
        if isinstance(jo, dict) and not jo.get('useMultithreading', False):
            jo['useMultithreading'] = True
            p2d_ch = True
        if p2d_ch:
            o.save_typetree(t)
            changes.append('physics2d:6/2+mt')
            changed = True
    for pid, o in lf.objects('QualitySettings'):
        t = o.read_typetree()
        qch = False
        for q in t.get('m_QualitySettings', []):
            if q.get('vSyncCount', 0) != 0:
                q['vSyncCount'] = 0
                qch = True
        if qch:
            o.save_typetree(t)
            changes.append('quality:vsync0')
            changed = True
    if changed:
        tmp = path.with_suffix('.opt-tmp')
        data = lf.save()
        lf.close()
        tmp.write_bytes(data)
        tmp.replace(path)
    else:
        lf.close()
    return changes


TARGETS = (
    'resources.assets',
    'sharedassets0.assets',
    'Resources/unity_builtin_extra',
    'Resources/unity default resources',
    'unity default resources',
)


def patch_converted_dir(converted_dir, status=print):
    converted_dir = Path(converted_dir)
    total = []
    for rel in TARGETS:
        p = converted_dir / rel
        if p.is_file():
            ch = patch_file(p, frag_opts=True, simplify_sprites=(rel == 'resources.assets'))
            for c in ch:
                status(f'opt_assets {rel}: {c}')
            total.extend(ch)
    for c in patch_gm(converted_dir / 'globalgamemanagers'):
        status(f'opt_gm globalgamemanagers: {c}')
        total.append(c)
    return total
