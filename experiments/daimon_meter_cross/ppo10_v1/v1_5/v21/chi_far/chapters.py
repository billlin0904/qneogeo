"""From v21 run python -B chi_far/chapters.py far21-YYYYMMDD-HHMMSS."""
import argparse
import csv
import json
import re
import subprocess
import wave
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory


SHOW = Path(__file__).resolve().parents[1] / "show"
STEM = "Daimon-far21-vs-Chizuru-L8-10"
ROUNDS = 10
TAIL = 60  # The recorder appends these frames after each game's last CSV row.


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read_rounds(folder):
    games = json.loads((folder / "results.json").read_bytes())
    check(len(games) == ROUNDS, f"Expected {ROUNDS} results, got {len(games)}")
    table = []
    offset = 0
    with (folder / "frames.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = csv.DictReader(f)
        for i, game in enumerate(games, 1):
            count = game["frames"]
            check(game["game"] == i and count > 0, f"Invalid result for round {i}")
            for frame in range(1, count + 1):
                row = next(rows, None)
                check(row is not None and
                      (int(row["video_frame"]), int(row["round"]), int(row["frame"]))
                      == (offset + frame, i, frame), f"Frame mismatch in round {i} at {frame}")
            table.append(dict(round=i, first_frame=offset + 1, frames=count,
                              end_frame=offset + count))
            offset += count + TAIL
        check(next(rows, None) is None, "Unexpected rows after the last round")
    return table, offset


def probe(path):
    info = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-show_chapters", "-of", "json", str(path)]))
    video, = [s for s in info["streams"] if s["codec_type"] == "video"]
    audio, = [s for s in info["streams"] if s["codec_type"] == "audio"]
    return video, audio, info["chapters"]


def timestamps(path, video):
    # B-frames are muxed in decode order. Use presentation order and the actual time base.
    data = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
        "packet=pts", "-of", "json", str(path)]))
    unit = Fraction(video["time_base"])
    return sorted(int(p["pts"]) * unit for p in data["packets"])


def clock_fields(t):
    minutes, seconds = divmod(int(t), 60)
    return dict(time=f"{minutes:02d}:{seconds:02d}", pts_ms=round(1000 * t))


def check_sound(samples, i, source):
    pcm = memoryview(samples).cast("h")
    check(any(abs(s) > 10 for s in pcm), f"Silent or missing {source} in round {i}")


def metadata(folder, table, stamps, video_duration, audio_duration):
    starts = [stamps[row["first_frame"] - 1] for row in table] + [video_duration]
    lines = [";FFMETADATA1", "title=KOF 98｜大門 v2.1 遠切接震 vs 神樂千鶴｜Level 8 十局"]
    with wave.open(str(folder / "game.wav"), "rb") as wav:
        rate = wav.getframerate()
        check((wav.getnchannels(), wav.getsampwidth()) == (2, 2), "Expected stereo PCM16")
        check(abs(wav.getnframes() / rate - audio_duration) < .1, "WAV/AAC duration mismatch")
        for i, row in enumerate(table, 1):
            start, end = starts[i - 1:i + 1]
            wav.setpos(round(start * rate))
            check_sound(wav.readframes(int(min(15, end - start) * rate)), i, "WAV")
            row.update(clock_fields(start), end_ms=round(end * 1000))
            lines.extend(["[CHAPTER]", "TIMEBASE=1/1000", f"START={row['pts_ms']}",
                          f"END={row['end_ms']}", f"title=第 {i:02d} 局"])
    return "\n".join(lines) + "\n"


def verify(path, video, audio, table, stamps):
    v, a, chapters = probe(path)
    check(len(chapters) == len(table), "Chapter count mismatch")
    for row, chapter in zip(table, chapters):
        i = row["round"]
        check(chapter["tags"]["title"] == f"第 {i:02d} 局" and
              abs(float(chapter["start_time"]) * 1000 - row["pts_ms"]) < 3 and
              abs(float(chapter["end_time"]) * 1000 - row["end_ms"]) < 3,
              f"Incorrect chapter {i}")
    for src, dst in ((video, v), (audio, a)):
        check(all(src.get(k) == dst.get(k) for k in
                  ("codec_name", "nb_frames", "width", "height", "channels", "sample_rate")) and
              abs(float(src["duration"]) - float(dst["duration"])) < .005,
              f"Changed {src['codec_type']} stream")
    check(timestamps(path, v) == stamps, "Video timestamps changed during remux")

    # Decode all frames. Keep a small stereo PCM copy to check the actual AAC track.
    rate = 8000
    decoded = subprocess.run([
        "ffmpeg", "-nostdin", "-xerror", "-v", "error", "-i", str(path),
        "-map", "0:v:0", "-fps_mode:v", "passthrough", "-enc_time_base:v", "1:90000",
        "-f", "null", "-", "-map", "0:a:0", "-ar", str(rate), "-f", "s16le", "pipe:1"],
        capture_output=True, check=True)
    check(not decoded.stderr, f"Decode error: {decoded.stderr[:200]}")
    check(abs(len(decoded.stdout) / (4 * rate) - float(a["duration"])) < .1,
          "Decoded audio duration mismatch")
    for row in table:
        start = row["pts_ms"]
        end = min(start + 15000, row["end_ms"])
        check_sound(decoded.stdout[start * rate // 1000 * 4:end * rate // 1000 * 4],
                    row["round"], "AAC")


def write_csv(path, columns, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def process(folder):
    table, count = read_rounds(folder)
    raw = folder / f"{STEM}.mp4"
    v, a, _ = probe(raw)
    check((v["codec_name"], v["width"], v["height"], int(v["nb_frames"])) ==
          ("h264", 1326, 776, count), f"Expected {count} H.264 frames at 1326x776")
    duration = Fraction(v["duration"])
    audio_duration = float(a["duration"])
    check((a["codec_name"], a["channels"]) == ("aac", 2), "Expected stereo AAC")
    check(abs(duration - audio_duration) < .1 and abs(float(a["start_time"])) < .1,
          "Audio/video timing mismatch")
    stamps = timestamps(raw, v)
    check(len(stamps) == count and 0 <= stamps[0] < stamps[-1] < duration and
          all(x < y for x, y in zip(stamps, stamps[1:])), "Invalid video packet timestamps")
    check(all(abs(t - i * audio_duration / count) < .1 for i, t in enumerate(stamps)),
          "Video frame timing differs from recorded audio by 100ms or more")
    text = metadata(folder, table, stamps, duration, audio_duration)

    # Never publish an incomplete movie or reuse an older file after a failed run.
    with TemporaryDirectory(dir=folder) as tmp:
        stage = Path(tmp)
        meta = stage / "chapters.ffmeta"
        meta.write_text(text, encoding="utf-8")
        movie = stage / f"{STEM}-chapters.mp4"
        subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-i", str(raw), "-f", "ffmetadata",
            "-i", str(meta), "-map", "0:v:0", "-map", "0:a:0", "-map_chapters", "1",
            "-map_metadata", "1", "-c", "copy", "-movflags", "+faststart", str(movie)],
            check=True)
        verify(movie, v, a, table, stamps)
        write_csv(stage / "chapters.csv", table[0].keys(), table)
        write_csv(stage / "frame_pts.csv", ["video_frame", "time", "pts_ms"],
                  (dict(video_frame=i, **clock_fields(t)) for i, t in enumerate(stamps, 1)))
        for name in (movie.name, meta.name, "chapters.csv", "frame_pts.csv"):
            (stage / name).replace(folder / name)
    print(f"Verified {len(table)} chapters, {count} frames, {float(duration):.3f}s, stereo AAC")
    print(folder / movie.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("series")
    args = parser.parse_args()
    folder = (SHOW / args.series).resolve()
    if not re.fullmatch(r"far21-[0-9]{8}-[0-9]{6}", args.series) or folder != SHOW / args.series:
        parser.error("Expected a direct show/far21-YYYYMMDD-HHMMSS folder")
    if not folder.is_dir():
        parser.error(f"Recording not found: {folder}")
    process(folder)
