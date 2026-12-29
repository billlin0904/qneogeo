"""One fresh P2 participant using the local Ordinary v3 / Stage3 stack.

This module belongs on the referee side only. Never serialize its arguments to
the guest. The old player needs the *previous* rendered frame as well as RAM.
"""
from contextlib import redirect_stdout
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path
import sys


class NativeIori:
    def __init__(self, workdir: Path, seed: int, qneo: Path, lab: Path):
        # play20 first installs the sealed Stage3 module from git. Loading a
        # different copy of the training package first would mix revisions.
        gate = Path(qneo).resolve() / "experiments/ordinary_knockdown_gate_v3"
        if not (gate / "live").is_dir():
            # Its initializer calls mkdir(exist_ok=True) on this directory.
            # Do not let that create a folder in a different checkout.
            raise FileNotFoundError(gate / "live")
        if not (gate / "play20.py").is_file():
            raise FileNotFoundError(gate / "play20.py")
        if Path(lab).resolve() != Path("F:/Source/KOF98-Vision-Lab").resolve():
            raise ValueError("The original play20.py pins F:/Source/KOF98-Vision-Lab")
        if "iori_live_stage3" in sys.modules and "play20" not in sys.modules:
            raise RuntimeError("Start a fresh Python process for the sealed Stage3 adapter")
        if str(gate) not in sys.path:
            sys.path.insert(0, str(gate))
        os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
        with redirect_stdout(sys.stderr):
            import play20
        if Path(play20.__file__).resolve() != gate / "play20.py":
            raise RuntimeError("Wrong play20 module loaded")
        from iori_live_v4_player import arc, p2ram, DIGEST
        from play_contact import ContactEvaluator
        from global_evaluator_v1_4 import State
        from fbneo_rollouts import fighters
        import torch

        self.seed = int(seed)
        self.inference_mode = torch.inference_mode
        self.arc, self.p2ram, self.fighters, self.State = arc, p2ram, fighters, State
        torch.set_num_threads(1)
        self.models = arc.load_frame(arc.POLICY), arc.load(arc.BLUE)
        self.runtime = rt = __import__("play_ab_c").RollCRuntime()
        # All new session files are confined to this one match. Skip the live
        # SDL window, caption, and redundant HUD/telemetry writers.
        self.directory = rt.root = Path(workdir) / "native_iori"
        rt.root.mkdir(parents=True, exist_ok=False)
        rt.rounds = 1
        policy = dict(policy="C_v4", sha256=DIGEST, stage3=True, rounds=1,
                      jump_c_link=True, cross_guard=True, jump_c_landing_guard=True,
                      naraku_landing_guard=True, roll_cross_brake=True, hop_pressure=True,
                      p1="Daimon", p2="Iori AI", global_v1=True, seed=self.seed,
                      model_sha256={name: sha256(path.read_bytes()).hexdigest()
                                    for name, path in (("guard", arc.BLUE), ("ppo", arc.POLICY))})
        (rt.root / "policy.json").write_text(json.dumps(policy), encoding="utf-8")
        self.session = play20.m.Series(rt.root, 0)
        with redirect_stdout(sys.stderr):
            self.player = rt.player(self.session)
        self.session.start(1)
        rt.evaluator = ContactEvaluator(rt.coef, rt.net, rt.scale)
        self.bot = None
        self.frame = 1
        self.pending = None
        self.picture = None
        self.done = False

    def choose(self, ram: bytes, frame: int) -> int:
        if self.done or self.pending is not None or frame != self.frame:
            raise ValueError("Expected exactly one choose/after per active game frame")
        with self.inference_mode():
            raw = self.fighters(ram)
            rt = self.runtime
            # Same order as RuntimeV14.sample, including its frame-zero update.
            # Do the model work here so that the referee times it as inference.
            state = raw if frame == 1 else self.post
            rt.reading = rt.evaluator.update(frame - 1, self.State(state[1].hp,state[0].hp,ram[0x84e2]+min(1,ram[0x83e9]/128),ram[0x82e2]+min(1,ram[0x81e9]/128),state[1].x,state[0].x,10*(ram[0xa83b]>>4)+(ram[0xa83b]&15)))
            rt.apply_mode(rt.reading.mode)
            rt.note = ""
            view = self.p2ram(ram)
            if frame == 1:
                if [p.character for p in raw] != [2, 27]:
                    raise ValueError("NativeIori requires P1 Daimon and P2 Iori")
                self.bot = self.player(raw[::-1], self.seed, self.models,
                                       self.arc.ConfirmedPunishRoutes, 1, view)
                pad = next(self.bot)
            else:
                pad = self.bot.send((raw[::-1], state[::-1], view, self.picture))
            self.pending = int(pad)
            return self.pending

    def after(self, ram: bytes, frame: int, own_pad: int, picture=None) -> None:
        """Accept only the committed step. Picture is the raw FBNeo RGB565 frame."""
        if frame != self.frame or self.pending is None or self.pending != own_pad:
            raise ValueError("Frame or applied P2 pad differs from NativeIori.choose")
        self.post = [
            replace(p, hp=self.arc.health(p.hp, ram[0xA946 + 256*k], ram[0xD946 + 256*k]))
            for k, p in enumerate(self.fighters(ram))
        ]
        if ram[0x8238]>=128 or ram[0x8438]>=128 or ram[0xA83A] == ram[0xA83B] == 0:
            self.session.finish(frame)
            self.done = True
        elif frame > 1:
            if picture is None:
                raise ValueError("Stage3 needs capture_video=True and client.video_frame()")
            # Equivalent to play_live_lex.picture without creating an SDL surface.
            import numpy as np
            pixels = np.frombuffer(picture.data, "<u2").reshape(picture.height, picture.pitch // 2)
            self.picture = replace(picture, data=pixels[:, :picture.width][:, ::-1].tobytes(),
                                   pitch=picture.width * 2)
        self.pending = None
        self.frame += 1

    def close(self) -> None:
        if self.bot is not None:
            self.bot.close()
            self.bot = None
        self.runtime.close()
        self.done = True

