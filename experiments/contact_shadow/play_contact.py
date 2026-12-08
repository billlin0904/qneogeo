"""Play ten rounds as Kyo against Stage3 v1.4 using contact.pt for mode selection."""
import csv
import hashlib
import json
from pathlib import Path
import sys

import torch

HERE = Path(__file__).resolve().parent
TRAINING = Path("F:/Source/KOF98-Vision-Lab/training")
CAP = 240

sys.path.insert(0, str(TRAINING))
from global_evaluator_v1 import DWELL_FRAMES, EPSILON, Reading, wall_distance
from global_evaluator_v1_1 import TimeoutEvaluator
from global_evaluator_v1_4 import MatchLogV14
from iori_live_stage3_global_v1_4 import HumanRuntime
import pygame


class ContactEvaluator:
    def __init__(self, coef, net, scale):
        self.reference = TimeoutEvaluator(coef)
        self.net, self.scale = net, scale
        self.last_hp = None
        self.last_loss = [-CAP, -CAP]
        self.mode = None
        self.changed = 0

    @torch.inference_mode()
    def update(self, frame, s):
        ref = self.reference.update(frame, s)
        hp = (s.iori_hp, s.kyo_hp)
        if self.last_hp is not None:
            for i in (0, 1):
                if hp[i] < self.last_hp[i]:
                    self.last_loss[i] = frame
        self.last_hp = hp
        ages = [min(frame-f, CAP)/CAP for f in self.last_loss]
        meter = (s.iori_meter, s.kyo_meter)
        x = (s.iori_x, s.kyo_x)
        views = []
        for a,b in ((0,1),(1,0)):
            views.append([hp[a],hp[b],hp[a]-hp[b],meter[a],meter[b],meter[a]-meter[b],
                          x[a],x[b],wall_distance(x[a]),wall_distance(x[b]),abs(x[a]-x[b]),
                          s.seconds,ages[b],ages[a],ages[a]-ages[b]])
        logits, future = self.net(torch.tensor([views], dtype=torch.float32))
        prob = logits.sigmoid().item()
        self.future = future.item()*self.scale
        self.ref = ref
        timeout = s.seconds <= 8 and hp[0] < hp[1]
        if timeout:
            mode, reason = "AGGRESSIVE", "timeout_deficit"
        elif ref.kill_risk >= (.43 if self.mode == "SAFE" else .52):
            mode, reason = "SAFE", "low_hp_threat"
        elif prob > (.60 if self.mode == "SAFE" else .65):
            mode, reason = "SAFE", "contact_lead"
        elif prob < (.40 if self.mode == "AGGRESSIVE" else .35):
            mode, reason = "AGGRESSIVE", "contact_deficit"
        else:
            mode, reason = "BALANCED", "even"
        if mode != self.mode:
            if self.mode is None or timeout or frame-self.changed >= DWELL_FRAMES:
                self.mode, self.changed = mode, frame
            else:
                reason = "cooldown"
        return Reading(prob, ref.corner_score, ref.kill_risk, self.mode, reason, EPSILON[self.mode])


class ContactRuntime(HumanRuntime):
    def __init__(self):
        super().__init__(root=HERE/"live", rounds=10)
        path = HERE.parent/"value_net_v2_dynamics/contact.pt"
        self.digest = hashlib.sha256(path.read_bytes()).hexdigest()
        metadata = {"source_sha256": "", "hp_scale": ""}
        self.net = torch.jit.load(str(self.root/"contact_inference.pt"), map_location="cpu",
                                  _extra_files=metadata).eval()
        if metadata["source_sha256"].decode() != self.digest:
            raise ValueError("Live inference artifact does not match contact.pt")
        self.scale = float(metadata["hp_scale"])
        self.extra = None

    def player(self, session):
        player = super().player(session)
        path = session.dir/"policy.json"
        config = json.loads(path.read_bytes())
        config.update(mode_probability="contact.pt", contact_sha256=self.digest)
        path.write_text(json.dumps(config, indent=2), encoding="utf-8")
        return player

    def start(self, series, number, ram, raw):
        self.series, self.number = series, number
        self.session.winrate_history.clear()
        self.evaluator = ContactEvaluator(self.coef, self.net, self.scale)
        self.reading, self.note = None, ""
        self.log = MatchLogV14(self.root, series.name, number)
        self.extra = (series/f"round-{number:02d}-contact.csv").open("x", newline="", encoding="utf-8")
        self.writer = csv.writer(self.extra)
        self.writer.writerow(["frame","contact_win","contact_net_hp240","mode","hp_only_win","hp_only_mode"])
        pygame.display.set_caption("KOF98 | Human Kyo vs Contact Value Net v2 Iori | 10 rounds")
        self.sample(0, ram, raw, "", False)

    def sample(self, frame, ram, fighters, pad, terminal):
        # Parent closes the match at KO, so keep the prediction stream open until it returns.
        super().sample(frame, ram, fighters, pad, terminal)
        e = self.evaluator
        self.writer.writerow([frame,self.reading.base_win_prob,e.future,self.reading.mode,
                              e.ref.base_win_prob,e.ref.mode])
        if frame % 60 == 0:
            self.extra.flush()
        if terminal:
            self.extra.close()

    def close(self, complete=False):
        super().close(complete)
        if not complete and self.extra is not None:
            self.extra.close()


def main():
    rt = ContactRuntime()
    sys.path.insert(0, str(TRAINING/"live_kyo"))
    from play_live_lex import main as play
    sys.argv[1:] = ["--v4","--stage3","--hud","--rounds","10","--output-dir",str(rt.root/"series")]
    try:
        play(global_runtime=rt)
    finally:
        rt.close()
        pygame.quit()


if __name__ == "__main__":
    main()
