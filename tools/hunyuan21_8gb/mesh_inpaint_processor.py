import numpy as np
from scipy import sparse


def meshVerticeInpaint(texture, mask, vtx_pos, vtx_uv, pos_idx, uv_idx, method="smooth"):
    """Pure NumPy/SciPy implementation of mesh_inpaint_processor.cpp."""
    texture = np.ascontiguousarray(texture, dtype=np.float32)
    mask = np.ascontiguousarray(mask, dtype=np.uint8)
    vtx_pos = np.ascontiguousarray(vtx_pos, dtype=np.float32)
    vtx_uv = np.ascontiguousarray(vtx_uv, dtype=np.float32)
    pos_idx = np.ascontiguousarray(pos_idx, dtype=np.int32)
    uv_idx = np.ascontiguousarray(uv_idx, dtype=np.int32)

    H, W, C = texture.shape
    V = vtx_pos.shape[0]

    # Match C++ calculateUVCoordinates:
    # uv_v = round(u * (W - 1)), uv_u = round((1 - v) * (H - 1))
    uv_v_all = np.clip(np.rint(vtx_uv[:, 0] * (W - 1)).astype(np.int32), 0, W - 1)
    uv_u_all = np.clip(np.rint((1.0 - vtx_uv[:, 1]) * (H - 1)).astype(np.int32), 0, H - 1)

    flat_pos = pos_idx.reshape(-1)
    flat_uv = uv_idx.reshape(-1)
    cu = uv_u_all[flat_uv]
    cv = uv_v_all[flat_uv]

    vtx_mask = np.zeros(V, dtype=np.float32)
    vtx_color = np.zeros((V, C), dtype=np.float32)

    colored_corners = mask[cu, cv] > 0
    if np.any(colored_corners):
        c_pos = flat_pos[colored_corners]
        c_u = cu[colored_corners]
        c_v = cv[colored_corners]
        vtx_mask[c_pos] = 1.0
        vtx_color[c_pos] = texture[c_u, c_v]

    # Build sparse inverse-distance-squared weighted adjacency matrix
    e0 = np.concatenate([pos_idx[:, 0], pos_idx[:, 1], pos_idx[:, 2],
                         pos_idx[:, 1], pos_idx[:, 2], pos_idx[:, 0]])
    e1 = np.concatenate([pos_idx[:, 1], pos_idx[:, 2], pos_idx[:, 0],
                         pos_idx[:, 0], pos_idx[:, 1], pos_idx[:, 2]])
    diff = vtx_pos[e0] - vtx_pos[e1]
    dist = np.maximum(np.linalg.norm(diff, axis=1), 1e-4)
    weights = (1.0 / (dist * dist)).astype(np.float32)

    adj = sparse.csr_matrix((weights, (e0, e1)), shape=(V, V), dtype=np.float32)

    uncolored = vtx_mask == 0.0
    max_iters = 256
    for _ in range(max_iters):
        if not np.any(uncolored):
            break
        num = adj @ (vtx_color * vtx_mask[:, None])
        den = adj @ vtx_mask
        fillable = uncolored & (den > 0.0)
        if not np.any(fillable):
            break
        vtx_color[fillable] = num[fillable] / den[fillable, None]
        vtx_mask[fillable] = 1.0
        uncolored = vtx_mask == 0.0

    # Extra 2 smoothing passes on originally uncolored vertices (matching C++ smooth_count=2)
    orig_uncolored = np.ones(V, dtype=bool)
    if np.any(colored_corners):
        orig_uncolored[flat_pos[colored_corners]] = False
    for _ in range(2):
        num = adj @ (vtx_color * vtx_mask[:, None])
        den = adj @ vtx_mask
        upd = orig_uncolored & (den > 0.0)
        if np.any(upd):
            vtx_color[upd] = num[upd] / den[upd, None]

    new_texture = texture.copy()
    new_mask = mask.copy()

    valid_corners = vtx_mask[flat_pos] > 0.5
    if np.any(valid_corners):
        vu = cu[valid_corners]
        vv = cv[valid_corners]
        vp = flat_pos[valid_corners]
        new_texture[vu, vv] = vtx_color[vp]
        new_mask[vu, vv] = 255

    return new_texture, new_mask
