"""40-round local recording session. Keep one SDL target for video and game audio."""
from pathlib import Path
import sys
import play20 as core
from play_live_lex import main as play

TITLE="KOF98 | P1 Kyo vs P2 Iori | Ordinary v3 | 40 rounds"

def main():
    runtime=core.TestRuntime()
    runtime.rounds=40
    caption=core.pygame.display.set_caption
    core.pygame.display.set_caption=lambda *args: caption(TITLE)
    sys.argv[1:]=["--v4","--stage3","--hud","--rounds",str(runtime.rounds),
                  "--output-dir",str(runtime.root/"series")]
    try:
        play(global_runtime=runtime)
    finally:
        runtime.close()
        core.pygame.quit()
        if hasattr(runtime, "session") and getattr(runtime.session,"dir",None):
            (Path(runtime.session.dir)/"closed.flag").write_text("closed",encoding="ascii")

if __name__=="__main__":
    main()
