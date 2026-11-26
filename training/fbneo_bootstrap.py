"""Start a two-player KOF98 match through physical FBNeo inputs."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from fbneo_client import FbneoClient

A = 0x001
COIN = 0x004
START = 0x008
LEFT = 0x040
RIGHT = 0x080

# Frame counts are calibrated on a cold Neo Geo MVS Japan boot, using
# the qneogeo wrapper, the original kof98 set and the pinned FBNeo core.
_START_PLAYERS = (
    (1400, 0, 0),
    (4, COIN, COIN),
    (8, 0, 0),
    (4, START, 0),
    (32, 0, 0),
    (4, 0, START),
    (60, 0, 0),
    (4, A, A),  # Skip the attract instructions.
    (70, 0, 0),
)
_SELECT_TEAMS = (
    (4, A, A),  # Both select Advanced.
    (24, 0, 0),
    (4, 0, LEFT),  # Move from Yuri to Robert. P1 starts on Kyo.
    (12, 0, 0),
    (4, A, A),
    (20, 0, 0),
    (4, RIGHT, RIGHT),
    (7, 0, 0),
    (4, A, A),
    (20, 0, 0),
    (4, RIGHT, RIGHT),
    (7, 0, 0),
    (4, A, A),
    (320, 0, 0),
)
_SELECT_ORDER = (
    (4, A, A),  # Put each first pick in the lead.
    (18, 0, 0),
    (4, A, A),
    (18, 0, 0),
    (4, A, A),
    (546, 0, 0),  # Let the scene intro and ready animation finish.
)


def _word(ram: bytes, offset: int) -> int:
    return (ram[offset ^ 1] << 8) | ram[(offset + 1) ^ 1]


def prepare_fight(client: FbneoClient) -> int:
    """Advance a freshly loaded core to neutral Kyo P1 vs. Robert P2."""
    frame = 0
    for frames, kyo, robert in (*_START_PLAYERS, *_SELECT_TEAMS, *_SELECT_ORDER):
        for _ in range(frames):
            client.step(kyo, robert)
        frame += frames

    ram = client.ram()
    bases = (0x8100, 0x8300)
    character_ids = tuple(ram[(base + 0x71) ^ 1] for base in bases)
    health = tuple(_word(ram, base + 0x138) for base in bases)
    position = tuple(_word(ram, base + 0x18) for base in bases)
    routines = tuple((_word(ram, base) << 16) | _word(ram, base + 2) for base in bases)
    if character_ids != (0, 7) or health != (103, 103) or position[0] >= position[1] or routines != (0x13AC8, 0x13AC8):
        raise RuntimeError(
            f"Cold boot did not reach neutral Kyo vs Robert at frame {frame}. "
            f"Characters {character_ids}, HP {health}, positions {position}, routines {routines}."
        )
    return frame


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", required=True, type=Path)
    parser.add_argument("--core", required=True, type=Path)
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--system", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error(f"Output already exists: {args.output}")
    args.output.parent.mkdir(parents=True, exist_ok=True)

    with TemporaryDirectory(prefix="kof98-fbneo-boot-") as save_dir:
        with FbneoClient(args.runtime, args.core, args.rom, args.system or args.rom.parent, save_dir) as core:
            frame = prepare_fight(core)
            core.save(args.output)
    print(f"Saved Kyo (P1) vs Robert (P2) at frame {frame} to {args.output}")


if __name__ == "__main__":
    main()
