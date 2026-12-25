"""Small soft-sphere physics (numpy only): equal balls poured into a glass bowl.

Used by scenes that fill something with balls (Caleb, 2026-12-23: real drops, bounces and settling instead of
things popping in). Deterministic for a given seed, so every render job gets the same motion.
Units: ball radius 1. The bowl is the lower half of a sphere of radius rc centred at the origin (rim at z = 0).
Gravity is -z. Balls that land on the rim can roll off and fall away (overflow).
"""
import numpy as np

PARK = np.array([0.0, 0.0, -1.0e4])  # where balls wait before they are dropped


def pour(n, rc, t_spawn0, t_spawn1, t_end, fps=24, seed=3, g=60.0, sub=30, drop_h=None, spread=None):
    """Drop n balls one after another (evenly between t_spawn0 and t_spawn1 seconds) into the bowl and let them
    settle until t_end. Returns an array (frames, n, 3) of positions; balls not dropped yet sit at PARK."""
    rng = np.random.default_rng(seed)
    dt = 1.0 / (fps * sub)
    kn, damp, wall_k, wall_damp = 3000.0, 14.0, 5000.0, 20.0
    drop_h = rc * 0.9 + 3.0 if drop_h is None else drop_h
    spread = max(0.5, rc * 0.45) if spread is None else spread
    spawn_t = np.linspace(t_spawn0, t_spawn1, n) if n > 1 else np.array([t_spawn0])
    pos = np.tile(PARK, (n, 1)).astype(float)
    vel = np.zeros((n, 3))
    live = np.zeros(n, bool)
    out = np.zeros((int(round(t_end * fps)), n, 3), np.float32)
    nxt = 0
    for f in range(out.shape[0]):
        t = f / fps
        while nxt < n and spawn_t[nxt] <= t:
            for _ in range(30):  # find a free spot in the stream
                a, r = rng.uniform(0, 2 * np.pi), spread * np.sqrt(rng.uniform())
                p = np.array([r * np.cos(a), r * np.sin(a), drop_h + rng.uniform(0, 2.0)])
                if not live.any() or np.min(np.linalg.norm(pos[live] - p, axis=1)) > 2.1:
                    break
                drop_h_extra = 2.2
                p[2] += drop_h_extra
            pos[nxt], vel[nxt], live[nxt] = p, (0.0, 0.0, -8.0), True
            nxt += 1
        idx = np.nonzero(live)[0]
        if len(idx):
            P, V = pos[idx], vel[idx]
            for _ in range(sub):
                A = np.zeros_like(P)
                A[:, 2] -= g
                if len(P) > 1:
                    d = P[:, None, :] - P[None, :, :]
                    dist = np.sqrt((d * d).sum(-1)) + np.eye(len(P)) * 10.0
                    i, j = np.nonzero(dist < 2.0)
                    if len(i):
                        nrm = d[i, j] / dist[i, j, None]
                        rv = ((V[i] - V[j]) * nrm).sum(-1)
                        fm = np.maximum(kn * (2.0 - dist[i, j]) - damp * rv, 0.0)
                        np.add.at(A, i, nrm * fm[:, None])
                # bowl wall: lower half-sphere, inside surface, plus the rim edge (a torus-like lip)
                rr = np.linalg.norm(P, axis=1)
                ov = rr + 1.0 - rc
                hit = (ov > 0) & (P[:, 2] < 0.0) & (rr < rc + 0.6)
                if hit.any():
                    nrm = -P[hit] / rr[hit, None]
                    rv = (V[hit] * nrm).sum(-1)
                    A[hit] += nrm * np.maximum(wall_k * ov[hit] - wall_damp * rv, 0.0)[:, None]
                rim = np.stack([P[:, 0], P[:, 1], np.zeros(len(P))], 1)
                rxy = np.linalg.norm(rim, axis=1) + 1e-9
                rim *= (rc / rxy)[:, None]
                dv = P - rim
                dd = np.linalg.norm(dv, axis=1) + 1e-9
                hit = dd < 1.0
                if hit.any():
                    nrm = dv[hit] / dd[hit, None]
                    rv = (V[hit] * nrm).sum(-1)
                    A[hit] += nrm * np.maximum(wall_k * (1.0 - dd[hit]) - wall_damp * rv, 0.0)[:, None]
                V = (V + A * dt) * 0.9993
                P = P + V * dt
            gone = P[:, 2] < -rc - 30.0  # overflowed balls that fell far away stop being simulated
            pos[idx], vel[idx] = P, V
            live[idx[gone]] = False
        out[f] = pos
    return out


def settled_inside(frame, rc):
    """How many balls sit inside the bowl (below the rim) in one frame."""
    r = np.linalg.norm(frame, axis=1)
    return int(((r < rc) & (frame[:, 2] < 0.5)).sum())


if __name__ == "__main__":
    import time
    t = time.time()
    fr = pour(49, 5.6, 0.0, 5.0, 8.0)
    print("sim s", round(time.time() - t, 1), "inside at end", settled_inside(fr[-1], 5.6),
          "max speed last frames", float(np.abs(fr[-1] - fr[-2]).max() * 24))
