"""Measure a blocked normal attack and branch crouch B/guard on actual FBNeo."""

import hashlib
import json
import tempfile
from dataclasses import dataclass
from pathlib import Path

from fbneo_client import FbneoClient

DOWN, LEFT, RIGHT, B = 32, 64, 128, 256
KYO_CROUCH_B = 0x014666
GUARD_CONTACT = 0x20
DECISION_FRAMES = 48
RESULT_FRAMES = 22
FEATURES = [
    "distance_x", "robert_animation", "robert_animation_ticks",
    "robert_animation_flags", "robert_animation_at_block", "distance_at_block",
    "kyo_block_contact", "kyo_hitstop",
    "kyo_reaction_counter", "frames_since_block", "kyo_hp", "robert_hp",
]
NORMALS = {"A": 1, "B": B, "C": 2, "D": 512}


@dataclass(frozen=True)
class Fighter:
    character: int
    x: int
    hp: int
    routine: int
    animation: int
    animation_ticks: int
    animation_flags: int
    contact_flags: int
    hitstop: int
    reaction_counter: int


def fighters(ram):
    def actor(base):
        # FBNeo 68K RAM stores each 16-bit word in host order.
        def u8(offset):
            return ram[(base + offset) ^ 1]

        def s8(offset):
            return int.from_bytes(bytes([u8(offset)]), signed=True)

        def word(offset, size=2, signed=False):
            data = bytes(u8(offset + index) for index in range(size))
            return int.from_bytes(data, "big", signed=signed)

        return Fighter(
            u8(0x71), word(0x18, signed=True), u8(0x139), word(0, 4),
            word(0x72), u8(0x7A), u8(0x7C), u8(0xE3), s8(0x124),
            word(0xD2, signed=True),
        )

    return actor(0x8100), actor(0x8300)


def guard(player, other):
    return DOWN | (LEFT if player.x < other.x else RIGHT)


def hp_loss(before, after):
    return [before[0].hp - after[0].hp, before[1].hp - after[1].hp]


def block_started(before, after):
    return (
        not (before.contact_flags & GUARD_CONTACT)
        and bool(after.contact_flags & GUARD_CONTACT)
        and before.hp == after.hp
    )


def observe(kyo, robert, elapsed, on_block):
    return [
        min(abs(kyo.x - robert.x), 160) / 160,
        min(robert.animation, 255) / 255,
        min(robert.animation_ticks, 32) / 32,
        robert.animation_flags / 255,
        min(on_block[1].animation, 255) / 255,
        min(abs(on_block[0].x - on_block[1].x), 160) / 160,
        float(bool(kyo.contact_flags & GUARD_CONTACT)),
        max(-1.0, min(1.0, kyo.hitstop / 24)),
        max(-1.0, min(1.0, kyo.reaction_counter / 32)),
        elapsed / DECISION_FRAMES,
        kyo.hp / 120, robert.hp / 120,
    ]


def step(client, p1, p2):
    client.step(p1, p2)
    return fighters(client.ram())


def guarded_step(client, state):
    kyo, robert = state
    return step(client, guard(kyo, robert), guard(robert, kyo))


def find_block(client, initial, approach, crouched, button):
    client.load(initial)
    state = fighters(client.ram())
    frame = 0
    for _ in range(approach):
        kyo, robert = state
        toward = RIGHT if kyo.x < robert.x else LEFT
        state = step(client, toward, RIGHT if toward == LEFT else LEFT)
        frame += 1
    # Set the chosen stance before pressing the normal, after forward movement stops.
    for _ in range(6):
        kyo, robert = state
        state = step(client, guard(kyo, robert), DOWN if crouched else 0)
        frame += 1
    spacing = abs(state[0].x - state[1].x)
    for attack_tick in range(26):
        kyo, robert = state
        # Hold the physical normal across the measured input delay before releasing
        # to guard. Dropping direction sooner can turn a standing D into crouch D.
        if attack_tick < 6:
            robert_input = button | (DOWN if crouched else 0)
        else:
            robert_input = guard(robert, kyo)
        following = step(client, guard(kyo, robert), robert_input)
        frame += 1
        if block_started(kyo, following[0]):
            return state, following, frame, spacing
        if following[0].hp < kyo.hp:
            break
        state = following
    return None


def confirm_attack(client, start, input_frame):
    state = start
    started = False
    blocked = False
    hit_frame = None
    for offset in range(RESULT_FRAMES):
        kyo, robert = state
        kyo_input = DOWN | B if offset == 0 else guard(kyo, robert)
        new = step(client, kyo_input, guard(robert, kyo))
        started |= new[0].routine == KYO_CROUCH_B
        blocked |= block_started(robert, new[1])
        if hit_frame is None and new[1].hp < robert.hp:
            hit_frame = input_frame + offset
        state = new
    return hp_loss(start, state), started, blocked, hit_frame


def measure(client, scratch, initial, approach, crouched, button):
    found = find_block(client, initial, approach, crouched, button)
    if found is None:
        return None
    before_block, state, block_frame, spacing = found
    steps = [{
        "input_frame": block_frame,
        "observation": observe(*before_block, -1, before_block),
        "can_press": False,
        "guard_hp": hp_loss(before_block, state),
        "result": "wait_for_block",
        "punish": False,
    }]
    baseline = [state]
    for elapsed in range(DECISION_FRAMES + RESULT_FRAMES):
        if elapsed < DECISION_FRAMES:
            client.save(scratch / f"branch-{elapsed}.state")
        state = guarded_step(client, state)
        baseline.append(state)

    for elapsed in range(DECISION_FRAMES):
        branch = scratch / f"branch-{elapsed}.state"
        client.load(branch)
        state = baseline[elapsed]
        input_frame = block_frame + elapsed + 1
        attack, started, blocked, hit = trial = confirm_attack(client, state, input_frame)
        control = hp_loss(state, baseline[elapsed + RESULT_FRAMES])
        punish = started and hit is not None and attack[0] == 0 and attack[1] > 0 and control[1] == 0
        if punish:
            client.load(branch)
            if confirm_attack(client, state, input_frame) != trial:
                raise ValueError("FBNeo positive branch changed after snapshot restore")
        result = (
            "punish" if punish else "took_damage" if attack[0] > 0 else
            "blocked" if blocked else "whiff" if started else "input_not_accepted"
        )
        steps.append({
            "input_frame": input_frame,
            "observation": observe(*state, elapsed, baseline[0]),
            "can_press": True,
            "attack_hp": attack,
            "guard_hp": hp_loss(state, baseline[elapsed + 1]),
            "control_hp": control,
            "hit_frame": hit,
            "result": result,
            "punish": punish,
            "crouch_b_began": started,
        })
    return block_frame, spacing, steps


def assign_splits(episodes):
    groups = sorted({episode["group"] for episode in episodes if episode["group"].startswith("spacing-")})
    # Hold out complete spacing groups, across every normal and starting state.
    excluded = {name for index, name in enumerate(groups) if index % 3 == 1}
    excluded.update(("shift--140", "shift--20"))
    if not excluded:
        raise ValueError("Not enough independent approach groups for held-out evaluation")
    for episode in episodes:
        episode["split"] = "test" if episode["group"] in excluded else "train"


def hash_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def add_collect_arguments(parser):
    parser.add_argument("--runtime", required=True, type=Path)
    parser.add_argument("--core", required=True, type=Path)
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--bios-dir", required=True, type=Path)
    parser.add_argument("--state", required=True, type=Path, action="append")
    parser.add_argument("--approaches", type=int, nargs="+", default=list(range(14, 26)))
    parser.add_argument("--dataset", required=True, type=Path)


def collect(args):
    if any(approach < 0 for approach in args.approaches):
        raise ValueError("Approach lengths must be nonnegative")
    episodes = []
    measured = set()
    with tempfile.TemporaryDirectory(prefix="kof98-punish-") as folder:
        with FbneoClient(args.runtime, args.core, args.rom, args.bios_dir, Path(folder)) as client:
            scratch = Path(folder)
            for seed, initial in enumerate(args.state):
                client.load(initial)
                kyo, robert = fighters(client.ram())
                if (kyo.character, robert.character) != (0, 7) or not all(
                    0 < fighter.hp <= 120 for fighter in (kyo, robert)
                ):
                    raise ValueError("Expected a live FBNeo fight with P1 Kyo and P2 Robert")
                fixtures = [(initial, approach, 0) for approach in sorted(set(args.approaches))]
                # Separate center/corner branches use physical movement before the
                # attack. Each translated fixture stays entirely on one side of the split.
                for shift in (-140, -50, -20, 20):
                    client.load(initial)
                    for _ in range(26):
                        client.step(RIGHT, LEFT)
                    direction = LEFT if shift < 0 else RIGHT
                    for _ in range(abs(shift)):
                        client.step(direction, direction)
                    for _ in range(12):
                        client.step(0, 0)
                    shifted = scratch / f"seed-{seed}-shift-{shift}.state"
                    client.save(shifted)
                    fixtures.append((shifted, 0, shift))
                for initial_fixture, approach, shift in fixtures:
                    for crouched in (False, True):
                        for label, button in NORMALS.items():
                            sample = measure(client, scratch, initial_fixture, approach, crouched, button)
                            if sample is None:
                                continue
                            move = ("crouch" if crouched else "stand") + label
                            block_frame, spacing, decisions = sample
                            signature = json.dumps([
                                {key: value if key != "hit_frame" or value is None else value - block_frame
                                 for key, value in decision.items() if key != "input_frame"}
                                for decision in decisions
                            ], separators=(",", ":"))
                            if signature in measured:
                                continue
                            measured.add(signature)
                            windows = [item["input_frame"] for item in decisions if item["punish"]]
                            group = f"shift-{shift}" if shift else f"spacing-{spacing:03d}"
                            scenario = f"s{seed}-shift{shift:+d}-a{approach:02d}-{move}"
                            episodes.append({
                                "id": scenario,
                                "group": group,
                                "spacing": spacing,
                                "block_frame": block_frame,
                                "steps": decisions,
                            })
                            print(f"{scenario} spacing={spacing} block={block_frame} punish={windows}", flush=True)
    assign_splits(episodes)
    data = {
        "version": 1,
        "core": "FBNeo",
        "features": FEATURES,
        "provenance": {
            "runtime_sha256": hash_file(args.runtime),
            "core_sha256": hash_file(args.core),
            "rom_sha256": hash_file(args.rom),
            "state_sha256": [hash_file(state) for state in args.state],
            "round7_calibration": {
                "reference": "docs/kof98/replay7-m68k.md",
                "snapshot_after_frame": 2769,
                "next_input_frame": 2770,
                "first_damage_frame": 2778,
                "use": "frame numbering reference; prior startup interruption excluded from training",
                "core_state_transferred": False,
            },
            "fbneo_frame_origin": "One is the next input after loading the source state",
            "reward": "robert_hp_lost - kyo_hp_lost",
        },
        "episodes": episodes,
    }
    args.dataset.parent.mkdir(parents=True, exist_ok=True)
    args.dataset.write_text(json.dumps(data, separators=(",", ":")) + "\n")
    print(f"FBNeo dataset: {args.dataset} ({len(episodes)} episodes)", flush=True)
