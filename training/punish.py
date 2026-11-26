"""Train a two-action KOF98 policy on deterministic FBNeo decision branches."""

import argparse
import hashlib
import json
import time
from pathlib import Path

GUARD, CROUCH_B = range(2)
DATASET_VERSION = 1


def read_dataset(path):
    data = json.loads(path.read_text())
    if data.get("version") != DATASET_VERSION or data.get("core") != "FBNeo":
        raise ValueError("Expected a version 1 FBNeo dataset")
    if not data.get("features"):
        raise ValueError("Dataset must name its observation fields")
    train = [episode for episode in data["episodes"] if episode["split"] == "train"]
    test = [episode for episode in data["episodes"] if episode["split"] == "test"]
    if len(train) + len(test) != len(data["episodes"]):
        raise ValueError("Unrecognized train/test split")
    if len({episode["id"] for episode in train + test}) != len(train) + len(test):
        raise ValueError("Duplicate episode id")
    if {episode["group"] for episode in train} & {episode["group"] for episode in test}:
        raise ValueError("A scenario group cannot be shared by train and test")
    for split in (train, test):
        if not split or any(not item["steps"] for item in split):
            raise ValueError("Both splits must contain episodes with decisions")
        for item in split:
            for step in item["steps"]:
                if len(step["observation"]) != len(data["features"]):
                    raise ValueError(f"Observation length mismatch in {item['id']}")
                if step["punish"] and not step["can_press"]:
                    raise ValueError(f"Calibration rejected a confirmed input in {item['id']}")
        if {has_punish(item) for item in split} != {False, True}:
            raise ValueError("Each split needs confirmed punishable and safe cases")
    return data, train, test


def has_punish(episode):
    return any(step["punish"] and step["can_press"] for step in episode["steps"])


def hp_reward(delta):
    # delta is [Kyo HP lost, Robert HP lost], measured over the transition.
    return float(delta[1] - delta[0])


def verified_observations(episodes):
    """Require agreement across every measured branch for the same RAM observation."""
    successful = set()
    unsuccessful = set()
    for episode in episodes:
        for step in episode["steps"]:
            if step["can_press"]:
                target = successful if step["punish"] else unsuccessful
                target.add(tuple(step["observation"]))
    return successful - unsuccessful


def evaluate(episodes, select):
    rows = []
    for episode in episodes:
        selected = None
        reward = 0.0
        for step in episode["steps"]:
            action = select(step)
            if action == CROUCH_B:
                if not step["can_press"]:
                    raise ValueError("Policy selected a masked action")
                selected = step
                reward += hp_reward(step["attack_hp"])
                break
            reward += hp_reward(step["guard_hp"])
        rows.append({
            "episode": episode["id"],
            "group": episode["group"],
            "opportunity": has_punish(episode),
            "input_frame": selected["input_frame"] if selected else None,
            "hit_frame": selected["hit_frame"] if selected else None,
            "result": selected["result"] if selected else "kept_guarding",
            "punish": selected["punish"] if selected else False,
            "hp_reward": reward,
        })
    attempts = sum(row["input_frame"] is not None for row in rows)
    hits = sum(row["punish"] for row in rows)
    opportunities = sum(row["opportunity"] for row in rows)
    safe = len(rows) - opportunities
    unsafe_attempts = sum(row["input_frame"] is not None and not row["opportunity"] for row in rows)

    def rate(numerator, denominator):
        return {
            "numerator": numerator,
            "denominator": denominator,
            "percent": round(100 * numerator / denominator, 2) if denominator else None,
        }

    return {
        "episodes": len(rows),
        "groups": len({row["group"] for row in rows}),
        "attempts": attempts,
        "mean_hp_reward": round(sum(row["hp_reward"] for row in rows) / len(rows), 3),
        "punish_hit_rate": rate(hits, opportunities),
        "wrong_attempt_rate": rate(attempts - hits, attempts),
        "attack_in_safe_scenario_rate": rate(unsafe_attempts, safe),
        "decisions": rows,
    }


def train(args):
    import gymnasium as gym
    import numpy as np
    import torch
    from sb3_contrib import MaskablePPO

    if args.steps < 1:
        raise ValueError("--steps must be positive")
    if args.device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA is unavailable in this PyTorch environment")
    if args.device == "mps" and not torch.backends.mps.is_available():
        raise RuntimeError("MPS is unavailable in this PyTorch environment")

    torch.set_num_threads(1)
    dataset, train_episodes, test_episodes = read_dataset(args.dataset)
    train_with_window = [episode for episode in train_episodes if has_punish(episode)]
    train_without_window = [episode for episode in train_episodes if not has_punish(episode)]

    class PunishEnv(gym.Env):
        def __init__(self):
            super().__init__()
            self.action_space = gym.spaces.Discrete(2)
            self.observation_space = gym.spaces.Box(
                -1.0, 1.0, shape=(len(dataset["features"]),), dtype=np.float32,
            )

        def reset(self, *, seed=None, options=None):
            super().reset(seed=seed)
            pool = train_with_window if self.np_random.random() < 0.5 else train_without_window
            self.episode = pool[int(self.np_random.integers(len(pool)))]
            # Sample measured snapshots during training; evaluate full sequences.
            self.index = (
                int(self.np_random.integers(len(self.episode["steps"])))
                if self.np_random.random() < 0.85 else 0
            )
            return self.observation(), {}

        def observation(self):
            return np.asarray(self.episode["steps"][self.index]["observation"], dtype=np.float32)

        def action_masks(self):
            return [True, self.episode["steps"][self.index]["can_press"]]

        def step(self, action):
            transitions = self.episode["steps"]
            current = transitions[self.index]
            if action == CROUCH_B:
                if not current["can_press"]:
                    raise ValueError("Training selected a masked action")
                return self.observation(), hp_reward(current["attack_hp"]), True, False, {}
            reward = hp_reward(current["guard_hp"])
            if self.index + 1 == len(transitions):
                return self.observation(), reward, True, False, {}
            self.index += 1
            return self.observation(), reward, False, False, {}

    environment = PunishEnv()
    start = time.perf_counter()
    policy = MaskablePPO(
        "MlpPolicy", environment, device=args.device, seed=args.seed, verbose=0,
        n_steps=256, batch_size=64, n_epochs=4, gamma=0.995,
        learning_rate=0.0005, ent_coef=0.0, policy_kwargs={"net_arch": [64, 64]},
    )
    # Guard is the default at initialization when the two options earn the same HP.
    with torch.no_grad():
        policy.policy.action_net.bias[GUARD] = 1.5
    policy.learn(total_timesteps=args.steps)
    training_seconds = time.perf_counter() - start

    def select(step):
        action, _ = policy.predict(
            np.asarray(step["observation"], dtype=np.float32),
            deterministic=True, action_masks=np.asarray([True, step["can_press"]]),
        )
        return int(action.item())

    verified = verified_observations(train_episodes)

    def select_verified(step):
        if step["can_press"] and tuple(step["observation"]) in verified:
            return select(step)
        return GUARD

    args.output.mkdir(parents=True, exist_ok=True)
    policy.save(args.output / "maskable-ppo.zip")
    (args.output / "verified-input-mask.json").write_text(json.dumps({
        "features": dataset["features"],
        "allowed_observations": sorted(verified),
    }, indent=2) + "\n")
    report = {
        "device": str(policy.device),
        "seed": args.seed,
        "actual_training_steps": policy.num_timesteps,
        "training_seconds": round(training_seconds, 3),
        "training_reset": "balanced cases with/without a window; 85% random measured frame",
        "dataset_sha256": hashlib.sha256(args.dataset.read_bytes()).hexdigest(),
        "dataset_provenance": dataset.get("provenance", {}),
        "train": evaluate(train_episodes, select),
        "test": evaluate(test_episodes, select),
        "test_verified_mask": evaluate(test_episodes, select_verified),
        "test_first_legal": evaluate(test_episodes, lambda step: int(step["can_press"])),
        "test_always_guard": evaluate(test_episodes, lambda step: GUARD),
    }
    (args.output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    summary = {name: {k: v for k, v in value.items() if k != "decisions"}
               for name, value in report.items() if name.startswith("test")}
    print(json.dumps({
        "device": report["device"],
        "training_seconds": report["training_seconds"],
        "actual_training_steps": report["actual_training_steps"],
        **summary,
    }, indent=2))


def main():
    from fbneo_rollouts import add_collect_arguments, collect

    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    add_collect_arguments(commands.add_parser("collect"))
    training = commands.add_parser("train")
    training.add_argument("--dataset", required=True, type=Path)
    training.add_argument("--output", required=True, type=Path)
    training.add_argument("--device", choices=["cpu", "mps", "cuda"], default="cpu")
    training.add_argument("--steps", type=int, default=10000)
    training.add_argument("--seed", type=int, default=98)

    args = parser.parse_args()
    try:
        (collect if args.command == "collect" else train)(args)
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
