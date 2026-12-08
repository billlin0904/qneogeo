"""At each recorded third hit, branch into the new wake policy for 110 frames."""
import csv
import os
from pathlib import Path
from tempfile import TemporaryDirectory

os.environ["SDL_VIDEODRIVER"] = "dummy"
from play_rekka_wake import HERE, GroundCoverMatch, RekkaRuntime, RekkaWake, WakeV14, play_vice as game

SOURCE = HERE / "ground_cover_playtest/series/20261208-234136-572865"


@game.torch.inference_mode()
def run():
    game.pg.display.init()
    game.pg.display.set_mode((1, 1))
    game.torch.set_num_threads(1)
    models = game.arc.load_frame(game.arc.POLICY), game.arc.load(game.arc.BLUE)
    output = []
    with TemporaryDirectory() as tmp, game.open_client(tmp, True) as client:
        work = Path(tmp)
        for file in sorted(SOURCE.glob("round-??.csv")):
            with file.open() as stream:
                rows = list(csv.DictReader(stream))
            anchors = [n for n in range(1, len(rows)) if rows[n]["iori_animation"] == "150"
                       and 0 < int(rows[n]["vice_hp"]) < int(rows[n-1]["vice_hp"])
                       and rows[n]["vice_animation"] == "288"]
            for anchor in anchors:
                (work/"policy.json").write_bytes((SOURCE/"policy.json").read_bytes())
                rt = RekkaRuntime()
                series = game.PanelSeries(work, 0)
                m = GroundCoverMatch(client, rt, series, rt.player(series), models, int(file.stem[-2:]), None)
                wake = m.bot.gi_frame.f_locals["oki"]
                assert isinstance(wake, RekkaWake)
                wake.__class__ = WakeV14
                result = dict(round=int(file.stem[-2:]), hit=anchor+1, wall="", rise="", gap_at_rise="", chase_frames=0, poke="", contact="")
                for n, r in enumerate(rows[:anchor+111]):
                    if n == anchor:
                        wake.__class__ = RekkaWake
                    sent = m.pad
                    old_hp = m.hp
                    state = m.bot.gi_frame.f_locals
                    if n > anchor and wake.rekka_hit is not None and state.get("wake") is not None and sent in (64,128) and sent == (128 if m.actors[1].x<m.actors[0].x else 64):
                        result["chase_frames"] += 1
                    if n > anchor and state.get("wake") == 288 and sent == 288 and wake.starter == "crouchB":
                        result["poke"] = n+1
                    done = m.step(int(r["vice_pad"]))
                    if n <= anchor:
                        assert sent == int(r["iori_pad"]) and m.hp == (int(r["vice_hp"]),int(r["iori_hp"]))
                        assert (m.actors[0].x,m.actors[1].x) == (int(r["vice_x"]),int(r["iori_x"]))
                    if n == anchor:
                        assert wake.rekka_hit is not None
                        result["wall"] = int(min(m.actors[0].x,768-m.actors[0].x) <= 40)
                    if done:
                        break
                    v, i = m.actors
                    if n > anchor and v.animation == 72 and not result["rise"]:
                        result["rise"] = n+1
                        result["gap_at_rise"] = abs(i.x-v.x)
                    if result["poke"] and n+1-result["poke"] <= 20 and i.animation == 97 and not result["contact"]:
                        if m.hp[0] < old_hp[0]:
                            result["contact"] = f"hit@{n+1}"
                        elif v.routine in (0x01D130,0x01D154) and v.hitstop > 0:
                            result["contact"] = f"block@{n+1}"
                output.append(result)
                print(result, flush=True)
    with (HERE/"rekka_wake_checks.csv").open("w",newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(output[0]))
        writer.writeheader()
        writer.writerows(output)


if __name__ == "__main__":
    run()
