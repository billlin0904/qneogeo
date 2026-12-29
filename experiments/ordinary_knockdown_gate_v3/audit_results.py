"""Independent, data-only verification. Run python -B audit_results.py after both panels.

No FBNeo or controller imports. Refit the original, sealed LP for each training
fold, then reconstruct the evaluation, bootstrap and adaptive policy from CSVs.
A valid negative Gate is a successful audit. Inconsistent evidence raises.
"""
from collections import Counter
import csv
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
V1 = ROOT.parent / "ordinary_knockdown_gate_v1"
TOL = 1e-9
PHASES = {"first50": (0, 50), "shock10": (50, 60), "last50": (50, 100), "full": (0, 100)}


def read(path):
    return json.loads(path.read_bytes())


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bootstrap(n):
    return np.random.default_rng(980620).integers(0, n, (5000, n))


def ci(v, ix):
    return np.percentile(v[ix].mean(axis=1), [2.5, 97.5])


def same(a, b):
    if not np.allclose(a, b, atol=1e-11, rtol=0, equal_nan=False):
        raise ValueError(f"expected {a}, found {b}")


def score(r, branch, prefix=""):
    handoff = r[prefix+"handoff"]
    assert handoff == branch["handoff"]
    reason, h = r[prefix+"reason"], r[prefix+"input_sha256"]
    hp, points = json.loads(r[prefix+"hp"]), float(r[prefix+"score"])
    assert points == (1 if hp[0] > hp[1] else 0 if hp[0] < hp[1] else .5)
    if not handoff:
        assert reason == "local_terminal" and not h and int(r[prefix+"frame"]) == -1
        assert hp == json.loads(branch["hp"]) and points == float(branch["terminal"])
    else:
        assert len(bytes.fromhex(h)) == len(bytes.fromhex(handoff)) == 32
        assert reason == "TIME" or (reason == "KO" and min(hp) == 0)
    return points


def calibration(d, policy):
    gate = read(d/"mechanics_gate.json")
    examples = list(rows(d/"mechanics.csv"))
    assert len(examples) == len({x["hit_ram"] for x in examples}) == gate["n"] == 228
    counts = {k: sum(x[k] == "True" for x in examples) for k in gate["counts"]}
    support = {k: len({x["family"] for x in examples if x[k] == "True"}) for k in policy["options"]}
    assert counts == gate["counts"] and support == gate["support"]
    checks = errors = n = 0
    for x in rows(d/"check_branches.csv"):
        checks += int(x["heading_checks"])
        errors += x["heading_errors"] != "[]"
        n += 1
    assert (n, checks) == (gate["branches"], gate["checks"]) and bool(errors) == bool(gate["errors"])
    best = [set(np.flatnonzero(x >= x.max()-TOL)) for x in np.asarray(policy["matrix"]).T]
    actual = dict(correct=all(counts[k] >= .95*228 for k in support),
                  mirrors=len({(x["seat"], x["side"]) for x in examples}) == 4,
                  direction=checks > 0 and not errors, support=min(support.values()) >= 3,
                  distinct_advantages=any(a.isdisjoint(b) for a in best for b in best))
    if d.name == "normal":
        actual["low_preserved"] = counts["reference"] == counts["low"] == 228
    else:
        actual["tech"] = counts["tech_seen"] == 228
    assert actual == gate["criteria"] and all(actual.values()) == gate["passed"]
    return gate["passed"]


def panel(d, kind, sample, policy, cols, lp):
    gate = read(d/f"{kind}_gate.json")
    assert gate["policy_sha256"] == digest(d/"policy.json")
    ids = sorted(x["family"] for x in sample)
    n = len(ids)
    assert n == len(set(ids)) == gate["n_families"] == (53 if kind == "dev" else 16)
    actions = ["reference"] + policy["options"]
    hit = {x["family"]: x["hit_ram"] for x in sample}
    branches = {}
    for r in rows(d/f"{kind}_branches.csv"):
        key = r["family"], r["mode"], r["reply"]
        assert key not in branches and hit[key[0]] == r["hit_ram"]
        branches[key] = r
    assert len(branches) == n*len(actions)*10
    cube = np.full((n, len(actions), 10, 8), np.nan)
    terminal = Counter()
    for r in rows(d/f"{kind}_scores.csv"):
        f, a, b, seed = r["family"], r["mode"], r["reply"], int(r["seed"])
        ix = ids.index(f), actions.index(a), cols.index(b), seed-1
        assert r["hit_ram"] == hit[f] and 1 <= seed <= 8 and np.isnan(cube[ix])
        cube[ix] = score(r, branches[f, a, b])
        terminal[r["reason"]] += 1
    assert np.isfinite(cube).all() and terminal == gate["terminals"]
    m = cube.mean(3)
    out = list(rows(d/f"{kind}_matrix.csv"))
    assert [r["action"] for r in out] == actions
    same(m.mean(0), [[float(r[col]) for col in cols] for r in out])
    if kind == "dev":
        same(m[:, 1:, :8].mean(0), policy["matrix"])
        same(lp.solve(policy["matrix"]), policy["weights"])
        w = np.stack([lp.solve(np.delete(m[:, 1:, :8], i, axis=0).mean(0)) for i in range(n)])
    else:
        w = np.tile(policy["weights"], (n, 1))
    values = {"A": m[:, 0], "B": m[:, 1:].mean(1), "C": (m[:, 1:]*w[:, :, None]).sum(1)}
    floors = {k: v[:, :8].min(1) for k, v in values.items()}
    ix = bootstrap(n)
    for key, v in values.items():
        arm = gate["arms"][key]
        same(v.mean(0), [arm["response_means"][col] for col in cols])
        same(v.mean(0)[:8].min(), arm["floor"])
        same(v.mean(0).min(), arm["floor10"])
        same(floors[key].mean(), arm["mean_family_floor"])
    by_family = list(rows(d/f"{kind}_families.csv"))
    assert len(by_family) == len(gate["per_family"]) == n
    for i, (row, family) in enumerate(zip(by_family, gate["per_family"])):
        assert row["family"] == family["family"] == ids[i]
        same(w[i], family["weights"])
        same(w[i], json.loads(row["weights"]))
        for key, v in floors.items():
            same(v[i], float(row[key]))
            same(v[i], family[key]["floor"])
        for key in "AB":
            diff = floors["C"][i] - floors[key][i]
            same(diff, float(row["C-"+key]))
            same(diff, family["C-"+key])
    verdicts = []
    for key in "AB":
        gain = floors["C"] - floors[key]
        test = gate["comparisons"]["C-"+key]
        bounds = ci(gain, ix)
        same(bounds, test["ci"])
        same(gain.mean(), test["gain"])
        same(np.median(gain), test["median"])
        wins = int((gain > TOL).sum())
        assert wins == test["improved"] and int((gain < -TOL).sum()) == test["declined"]
        passed = bool(bounds[0] > TOL and 2*wins > n and np.median(gain) > TOL)
        assert test["passed"] == passed
        verdicts.append(passed)
    assert gate["passed"] == all(verdicts)
    return {"passed": gate["passed"], "families": n, "terminal_scores": cube.size}, branches


def dynamic(d, sample, policy, branches, stamp, master):
    audit = read(d/"stage3_audit.json")
    gate = read(d/"stage3_gate.json")
    assert audit["policy_sha"] == digest(d/"policy.json") and audit["master_seed"] == master
    assert gate["schedule_sha256"] == audit["schedule_sha"] == digest(d/"schedule.json")
    data = list(rows(d/"stage3_pairs.csv"))
    assert len(data) == 3000 == len({r["seed"] for r in data})
    for name, expected in zip(("state", "reply", "u", "seed"), stamp):
        vals = np.array([float(r[name]) if name == "u" else int(r[name]) for r in data])
        assert hashlib.sha256(vals.tobytes()).hexdigest() == expected, name
    m = np.array(policy["matrix"])
    w = np.array(policy["weights"])
    labels = policy["columns"] + ["other"]
    confusion = np.zeros((2, 8, 9), int)
    scores = np.zeros((2, len(data)))
    losses = np.zeros((len(data), 8))
    for i, row in enumerate(data):
        if i % 100 == 0:
            counts, mass = np.zeros(8), 0.
        assert int(row["series"]) == i//100+1 and int(row["round"]) == i%100+1
        n = counts.sum()
        q = (counts+.5)/(n+4)
        coverage = n/mass if mass else 0.
        expected = m @ q
        br = (expected >= expected.max()-1e-12).astype(float)
        br /= br.sum()
        conf = .45*n/(n+4)*np.abs(q-.125).sum()/1.75*coverage
        lam = min(conf, .04/max(1e-12, max((w-br) @ m)))
        pi = w+lam*(br-w)
        same(q, json.loads(row["q"]))
        same(pi, json.loads(row["pi"]))
        losses[i] = np.maximum(0, (w-pi) @ m)
        same([lam, coverage, losses[i].max()], [float(row[k]) for k in ("lam", "coverage", "risk")])
        f, reply = sample[int(row["state"])]["family"], int(row["reply"])
        assert row["family"] == f and row["script"] == labels[reply]
        for j, (name, dist, col) in enumerate((("dynamic", pi, "obs"), ("static", w, "static_obs"))):
            action = int(np.searchsorted(np.cumsum(dist)[:-1], float(row["u"]), side="right"))
            assert int(row[name]) == action and row[name+"_mode"] == policy["options"][action]
            z = branches[f, policy["options"][action], labels[reply]]
            observed = labels.index(z["observed"])
            assert int(row[col]) == observed
            confusion[j, reply, observed] += 1
            scores[j, i] = score(row, z, name+"_")
        assert float(row["delta"]) == scores[0, i]-scores[1, i]
        if row["dynamic_handoff"] and row["dynamic_handoff"] == row["static_handoff"]:
            for key in ("hp", "score", "input_sha256", "frame", "reason"):
                assert row["dynamic_"+key] == row["static_"+key]
        # Update only after checking both draws against pre-decision counts.
        counts *= .85
        mass = .85*mass+1
        observed = int(row["obs"])
        assert row["observed_label"] == labels[observed]
        if observed < 8:
            counts[observed] += 1
    same(confusion, [audit["confusion"], audit["static_confusion"]])
    same(losses.max(0), audit["max_loss_by_reply"])
    assert losses.size == audit["checked_columns"] == 24000
    assert int((losses > .04+1e-12).sum()) == audit["violations"]
    ix = bootstrap(30)
    dyn, fixed = scores.reshape(2, 30, 100)
    delta = dyn-fixed
    for phase, (lo, hi) in PHASES.items():
        result = gate["phases"][phase]
        gain = delta[:, lo:hi].mean(1)
        same([dyn[:, lo:hi].mean(), fixed[:, lo:hi].mean(), gain.mean()],
             [result["dynamic"], result["static"], result["gain"]])
        same(ci(gain, ix), result["ci"])
        same(gain, result["per_series_gain"])
    recovery = [next((t for t in range(7, 51)
                      if all(row[t-j-5:t-j].sum() >= 0 for j in range(3))), None)
                for row in delta[:, 50:]]
    assert recovery == gate["recovery"]["per_series"]
    median = np.median([t or np.inf for t in recovery])
    assert (float(median) if np.isfinite(median) else None) == gate["recovery"]["median"]
    phases = gate["phases"]
    passed = (phases["first50"]["ci"][0] > 0 and phases["full"]["ci"][0] > 0
              and phases["shock10"]["gain"] >= -.04-1e-12 and median <= 15 and not audit["violations"])
    assert gate["passed"] == passed
    return {"passed": gate["passed"], "pairs": len(data), "safety_checks": losses.size,
            "max_loss": float(losses.max()), "violations": audit["violations"],
            "observer_correct": int(confusion[0].trace()), "observer_other": int(confusion[0, :, 8].sum())}


def audit(root):
    if not __debug__:
        raise RuntimeError("Do not disable assertions when auditing")
    seal, frozen = read(root/"seal.json"), read(root/"frozen.json")
    assert seal["stage2_seeds"] == list(range(1, 9)) and seal["bootstrap"] == 5000
    assert digest(V1/"lp_gate.py") == seal["hashes"]["lp_gate.py"]
    spec = importlib.util.spec_from_file_location("payoff_lp", V1/"lp_gate.py")
    lp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lp)
    assert list(lp.RESPONSES) == seal["columns"]
    for key, path in (("training", "training.json"), ("calibration", "calibration.json"),
                      ("holdout", "holdout.json"), ("manifest", "fresh/manifest.csv")):
        assert digest(root/path) == seal[key]
    train, holdout = read(root/"training.json"), read(root/"holdout.json")
    for key in ("hit_ram", "family"):
        assert not ({x[key] for x in train} & {x[key] for x in holdout})
    evidence = {"data_consistent": True, "seal_sha256": digest(root/"seal.json")}
    freeze_ns = (root/"frozen.json").stat().st_mtime_ns
    results = []
    for i, arm in enumerate(("normal", "ab")):
        d = root/arm
        assert digest(d/"policy.json") == frozen[arm]
        policy = read(d/"policy.json")
        assert policy["training"] == seal["training"] and policy["protocol"] == evidence["seal_sha256"]
        assert policy["options"] == seal["plans"][arm] and policy["columns"] == seal["columns"][:8]
        # File timestamps provide corroboration only, not proof of non-disclosure.
        early = min(x.stat().st_mtime_ns for x in (d/"blind").glob("*.json"))
        time_order = (d/"policy.json").stat().st_mtime_ns <= freeze_ns <= early
        g1 = calibration(d, policy)
        dev, _ = panel(d, "dev", train, policy, seal["columns"], lp)
        blind, branches = panel(d, "blind", holdout, policy, seal["columns"], lp)
        online = dynamic(d, holdout, policy, branches, seal["exogenous"][i], seal["stage3_seeds"][i])
        evidence[arm] = dict(policy_sha256=frozen[arm], freeze_before_blind_mtime=time_order,
                             mechanics_passed=g1, lofo=dev, holdout=blind, adaptation=online)
        results.append(g1 and dev["passed"] and blind["passed"] and online["passed"])
    evidence["gate_passed"] = all(results)
    return evidence


if __name__ == "__main__":
    report = json.dumps(audit(ROOT), indent=2, allow_nan=False, sort_keys=True)+"\n"
    (ROOT/"audit_results.json").write_text(report, encoding="utf-8")
    print(report)
