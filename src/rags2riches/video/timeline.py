"""When each scene starts, for the YouTube chapters. Mirrors video/src/timeline.ts (keep the constants in sync)."""

import math

FPS = 30
LINE_GAP, PAD_IN, PAD_OUT, MIN_LINE = 8, 18, 24, 48     # frames
CHARS_PER_SEC = 4.2


def _round(x: float) -> int:
    return math.floor(x + 0.5)


def scene_starts(sb: dict, audio: dict | None) -> tuple[list[float], float]:
    """(start second of every scene, total seconds)."""
    cursor, starts = 0, []
    for scene in sb["scenes"]:
        starts.append(cursor / FPS)
        known = ((audio or {}).get("scenes") or {}).get(scene["id"]) or []
        t = PAD_IN
        for i, line in enumerate(scene["lines"]):
            sec = known[i].get("seconds") if i < len(known) else None
            t += max(MIN_LINE, math.ceil((sec if sec is not None else len(line["text"]) / CHARS_PER_SEC) * FPS)) + LINE_GAP
        cursor += t + PAD_OUT
    return starts, cursor / FPS


def chapters(sb: dict, audio: dict | None) -> list[tuple[str, str]]:
    """[("0:00", title), ...]. YouTube needs a first chapter at 0:00, at least three, each 10 seconds or longer."""
    starts, total = scene_starts(sb, audio)
    out: list[tuple[float, str]] = []
    for scene, start in zip(sb["scenes"], starts):
        if scene["type"] == "outro" or (out and start - out[-1][0] < 10) or total - start < 10:
            continue
        out.append((start, scene["chapter"]))
    return [(f"{int(s) // 60}:{int(s) % 60:02d}", title) for s, title in out] if len(out) >= 3 else []
