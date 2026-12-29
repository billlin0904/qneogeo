"""Paired statistics for ordinary and AB-recovery panels.

Keep v1's LP, whole-family and whole-series bootstraps, policy, RNG streams,
inverse-CDF draw and post-decision checks. Only the candidate count and the
master seed change between panels. The observer table contains actual state
labels from the emulator, with 'other' for an unclassified response.
"""
from importlib.util import module_from_spec, spec_from_file_location
from operator import index
from pathlib import Path

import numpy as np


V1 = Path(__file__).resolve().parent.parent / "ordinary_knockdown_gate_v1"
NORMAL_SEED, AB_SEED = 4319813, 5319813


def _v1(name):
    # A private module keeps the AB and ordinary schedule seeds independent
    # even when callers plan both panels concurrently in a single process.
    spec = spec_from_file_location(f"_ordinary_v1_{name}", V1 / f"{name}.py")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_lp = _v1("lp_gate")
solve, stage3 = _lp.solve, _lp.stage3
K, RESPONSES = _lp.K, _lp.RESPONSES
LABELS = RESPONSES[:K] + ("other",)


def stage2(cube, reference, families, weights=None):
    """Aggregate snapshots before fitting LOFO or evaluating frozen weights.

    Provide the actual score for every candidate, including failed attempts
    and predefined fallbacks. For an all-fallback family every row equals A.
    A zero-payoff row is valid and is retained for B and the oracle.
    """
    return _lp.stage2(cube, reference, families, weights=weights)


def _schedule(seed):
    s = _v1("schedule")
    s.SEED = index(seed)
    if s.LABELS != LABELS or s.OTHER != K:
        raise ValueError("inconsistent v1 response order")
    return s


def exogenous(seed):
    """Return state, reply, paired uniform and continuation seed arrays."""
    return _schedule(seed)._exogenous()


def plan(matrix, weights, obs, seed):
    """Create 30 x 100 pairs for a single independently trained panel.

    Accept [N,8] development scores, N frozen probabilities and [16,N,8]
    observable labels. Dynamic and static use the same draw and input state.
    Each panel starts with its own empty history. Never pool the two runs.
    """
    s = _schedule(seed)
    m, w = np.asarray(matrix, float), np.asarray(weights, float)
    obs = np.asarray(obs)
    if (m.ndim != 2 or m.shape[1] != K or not len(m) or
            not np.isfinite(m).all() or m.min() < 0 or m.max() > 1):
        raise ValueError("expected finite terminal scores of shape [N,8] in [0,1]")
    if (w.shape != (len(m),) or not np.isfinite(w).all() or
            w.min() < 0 or abs(w.sum() - 1.) > 1e-12):
        raise ValueError("expected N frozen action probabilities")
    if obs.shape != (s.SCENES, len(m), K) or not np.isin(obs, LABELS).all():
        raise ValueError("expected state-only labels of shape [16,N,8]")
    table = np.vectorize(LABELS.index, otypes=[int])(obs)
    states, replies, uniforms, seeds = s._exogenous()
    counts = np.zeros((s.SERIES, K))
    mass = np.zeros(s.SERIES)
    rows = [[] for _ in range(s.SERIES)]
    for t in range(s.ROUNDS):
        q, lam, pi, coverage = s._policy(counts, mass, m, w)
        risk = np.maximum(0, (w - pi) @ m).max(axis=1)
        u = uniforms[:, t]
        dynamic, static = s._draw(pi, u), s._draw(w, u)
        # Neither choice has access to this round's response.
        state, script = states[:, t], replies[:, t]
        seen = table[state, dynamic, script]
        seen_static = table[state, static, script]
        for i, series in enumerate(rows):
            series.append(dict(
                series=i+1, round=t+1, state=int(state[i]), reply=int(script[i]),
                seed=int(seeds[i, t]), u=float(u[i]), dynamic=int(dynamic[i]),
                static=int(static[i]), obs=int(seen[i]), static_obs=int(seen_static[i]),
                q=q[i].tolist(), pi=pi[i].tolist(), lam=float(lam[i]),
                coverage=float(coverage[i]), risk=float(risk[i])))
        counts *= s.GAMMA
        mass *= s.GAMMA
        mass += 1
        known = np.flatnonzero(seen != s.OTHER)
        counts[known, seen[known]] += 1
    flat = [row for series in rows for row in series]
    return flat, s._check(flat, table, m, w)
