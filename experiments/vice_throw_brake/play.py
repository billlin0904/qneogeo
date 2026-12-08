"""Opt-in P1 Vice vs P2 contact.pt with the two experimental input rules."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "contact_shadow"))
import play_vice
from rules import ViceDefense


class TestMatch(play_vice.Match):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.mod = ViceDefense()
        self.actors = play_vice.fighters(self.client.ram())

    def step(self, human):
        previous = self.actors
        done = super().step(human)
        if not done:
            self.actors = play_vice.fighters(self.client.ram())
            state = self.bot.gi_frame.f_locals
            zoning = state.get("zoning")
            probe = (zoning is not None and zoning.probe_neutral and zoning.started is None
                     and zoning.starter is None and state.get("shot") == self.pad)
            self.pad, _ = self.mod.input(previous, self.actors, self.pad,
                                         play_vice.decision(self.bot), probe)
        return done


if __name__ == "__main__":
    play_vice.Match = TestMatch
    play_vice.ROOT = HERE
    play_vice.main()
