"""Paired ACT 131 switch schedules using already observed state-only labels.

The reaction driver and scorekeeper know the scripted reply. The adaptive policy
only receives prior observable reaction counts and opportunity mass. A single
pair row carries one scene, script, draw and continuation seed for both arms.
"""
import hashlib
import json

import numpy as np

SEED = 1319813
SERIES, ROUNDS, SCENES = 30, 100, 16
GAMMA, CAP, PER_RESPONSE = .85, .45, .04
LABELS = ("stand", "crouch", "jump", "jab", "dp_a", "dp_c",
          "front_roll", "back_roll", "other")
OTHER = 8


def _policy(counts, mass, matrix, base):
    """Same batch arithmetic as analyze_iori_stage3_offline.policy."""
    n = counts.sum(axis=1)
    q = (.5 + counts) / (4 + n[:, None])
    expected = q @ matrix.T
    ties = np.isclose(expected, expected.max(1)[:, None], atol=1e-12, rtol=0)
    br = ties / ties.sum(1)[:, None]
    skew = np.abs(q - .125).sum(axis=1) / 1.75
    coverage = np.divide(n, mass, out=np.zeros_like(n), where=mass > 0)
    confidence = CAP * (n / (4 + n)) * skew * coverage
    risk = np.maximum(0, (base @ matrix - br @ matrix).max(axis=1))
    lam = np.minimum(confidence, PER_RESPONSE / np.maximum(risk, 1e-12))
    pi = base + lam[:, None] * (br - base)
    return q, lam, pi, coverage


def _exogenous():
    """Generate independently seeded series and streams before any decisions."""
    replies, states, uniforms, seeds = [], [], [], []
    used = set()
    for child in np.random.SeedSequence(SEED).spawn(SERIES):
        opponent, scene, draw, seed = (np.random.default_rng(k) for k in child.spawn(4))
        first = opponent.permutation([1]*40 + [0]*10)
        last = opponent.permutation([5]*40 + [3]*10)
        replies.append(np.r_[first, last])
        states.append(scene.integers(SCENES, size=ROUNDS))
        uniforms.append(draw.random(ROUNDS))
        per_series = []
        while len(per_series) < ROUNDS:
            value = int(seed.integers(9, 2**31))
            if value not in used:
                used.add(value)
                per_series.append(value)
        seeds.append(per_series)
    return tuple(np.asarray(v) for v in (states, replies, uniforms, seeds))


def _draw(distributions, u):
    # Inverse CDF, searchsorted(..., side="right"), with exact upper endpoint.
    cdf = np.cumsum(distributions, axis=-1)
    cdf[..., -1] = 1.
    return np.sum(u[..., None] >= cdf, axis=-1)


def _check(rows, table, matrix, base):
    """Recompute pairing and the per-column bound from the serialized row fields."""
    state, reply, u, seeds = _exogenous()
    n = SERIES * ROUNDS
    if len(rows) != n or len(set(seeds.ravel())) != n:
        raise ValueError("incomplete or duplicate pairs")
    for scripts in reply:
        if (np.bincount(scripts[:50], minlength=8).tolist() != [10,40,0,0,0,0,0,0] or
                np.bincount(scripts[50:], minlength=8).tolist() != [0,0,0,10,0,40,0,0]):
            raise ValueError("unexpected script schedule")
    for key, expected in (("series", np.repeat(np.arange(1, SERIES+1), ROUNDS)),
                          ("round", np.tile(np.arange(1, ROUNDS+1), SERIES)),
                          ("state", state), ("reply", reply), ("seed", seeds), ("u", u)):
        np.testing.assert_array_equal([r[key] for r in rows], expected.ravel())
    pi = np.asarray([r["pi"] for r in rows])
    if not np.isfinite(pi).all() or pi.min() < 0 or not np.allclose(pi.sum(1), 1, atol=1e-12, rtol=0):
        raise ValueError("invalid action probabilities")
    q = np.asarray([r["q"] for r in rows]).reshape(SERIES, ROUNDS, 8)
    np.testing.assert_array_equal(q[:, 0, :], np.full((SERIES, 8), .125))
    checked_loss = np.maximum(0, (base - pi) @ matrix)
    if checked_loss.max() > PER_RESPONSE + 1e-12:
        raise ArithmeticError("per-response expected loss exceeded the frozen budget")
    np.testing.assert_allclose([r["risk"] for r in rows], checked_loss.max(1), atol=1e-12, rtol=0)
    dyn = _draw(pi, u.ravel())
    static = _draw(base, u.ravel())
    audit = {}
    for key, actions, prefix in (("dynamic", dyn, ""), ("static", static, "static_")):
        np.testing.assert_array_equal([r[key] for r in rows], actions)
        seen = table[state.ravel(), actions, reply.ravel()]
        np.testing.assert_array_equal([r[prefix+"obs"] for r in rows], seen)
        confusion = np.zeros((8, 9), dtype=int)
        np.add.at(confusion, (reply.ravel(), seen), 1)
        recalls = np.divide(confusion.diagonal(), confusion.sum(1), out=np.zeros(8),
                            where=confusion.sum(1) != 0)
        audit[prefix+"confusion"] = confusion.tolist()
        audit[prefix+"accuracy"] = float(np.trace(confusion) / n)
        audit[prefix+"coverage"] = float((seen != OTHER).mean())
        audit[prefix+"recall"] = {k: float(recalls[i]) if confusion[i].sum() else None
                                  for i, k in enumerate(LABELS[:-1])}
    audit.update(master_seed=SEED, n_series=SERIES, pairs=n, unique_seeds=int(np.unique(seeds).size),
                 paired_verified=True, safety_verified=True, checked_columns=int(checked_loss.size),
                 max_loss=float(checked_loss.max()), max_loss_by_reply=checked_loss.max(0).tolist(),
                 violations=int((checked_loss > PER_RESPONSE + 1e-12).sum()),
                 same_action_pairs=int((dyn == static).sum()),
                 labels=list(LABELS), confusion_reference="assigned script vs. state-only observation",
                 scene_counts=np.bincount(state.ravel(), minlength=SCENES).tolist(),
                 gamma=GAMMA, lambda_max=CAP, per_response_budget=PER_RESPONSE, prior=.5,
                 mean_lambda=float(np.mean([r["lam"] for r in rows])),
                 mean_predecision_coverage=float(np.mean([r["coverage"] for r in rows])),
                 schedule_sha256=hashlib.sha256(json.dumps(rows, separators=(",", ":"),
                                                sort_keys=True, allow_nan=False).encode()).hexdigest())
    return audit


def plan(matrix, weights, observations):
    """Return 3,000 numeric paired job dicts and their pre-continuation audit.

    matrix contains the 4x8 frozen training payoffs. observations[state,a,b]
    is the independent state-only label recorded for the corresponding branch.
    obs and static_obs are 0..7 for known reactions, 8 for Other. The current
    observation is read only after both arms have selected their actions.
    """
    matrix, weights = np.asarray(matrix, float), np.asarray(weights, float)
    obs = np.asarray(observations)
    if (matrix.shape != (4, 8) or not np.isfinite(matrix).all()
            or matrix.min() < 0 or matrix.max() > 1):
        raise ValueError("expected a 4x8 terminal-score matrix")
    if (weights.shape != (4,) or not np.isfinite(weights).all() or weights.min() < 0
            or abs(sum(weights) - 1.) > 1e-12):
        raise ValueError("expected four frozen probabilities")
    if obs.shape != (SCENES, 4, 8) or not np.isin(obs, LABELS).all():
        raise ValueError("expected 16x4x8 observed labels")
    table = np.vectorize(LABELS.index, otypes=[int])(obs)
    states, replies, uniforms, seeds = _exogenous()
    counts = np.zeros((SERIES, 8))
    mass = np.zeros(SERIES)
    rows = [[] for _ in range(SERIES)]
    for t in range(ROUNDS):
        # The policy never receives the current script, time index, or eventual outcome.
        q, lam, pi, coverage = _policy(counts, mass, matrix, weights)
        risk = np.maximum(0, (weights-pi) @ matrix).max(axis=1)
        u = uniforms[:, t]
        dyn, sta = _draw(pi, u), _draw(weights, u)
        state, script = states[:, t], replies[:, t]
        seen = table[state, dyn, script]
        seen_static = table[state, sta, script]
        for i, series in enumerate(rows):
            series.append(dict(series=i+1, round=t+1, state=int(state[i]), reply=int(script[i]),
                               seed=int(seeds[i, t]), u=float(u[i]), dynamic=int(dyn[i]), static=int(sta[i]),
                               obs=int(seen[i]), static_obs=int(seen_static[i]),
                               q=q[i].tolist(), pi=pi[i].tolist(), lam=float(lam[i]),
                               coverage=float(coverage[i]), risk=float(risk[i])))
        counts *= GAMMA
        mass *= GAMMA
        mass += 1
        known = np.flatnonzero(seen != OTHER)
        counts[known, seen[known]] += 1
    flat = [r for series in rows for r in series]
    return flat, _check(flat, table, matrix, weights)

