"""Generate the Persian narration and the exact word timings for one segment.

Writes:
  <name>.mp3            audio the renderer muxes into the final video
  <name>.timings.json    word boundaries for per-line subtitle timing
"""
import asyncio
import json
import os
import sys

import edge_tts

VOICE = "fa-IR-FaridNeural"
RATE = "-4%"

OUT_DIR = r"~\Desktop\ytvideo\build"


async def synth(name: str, text: str) -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    mp3 = os.path.join(OUT_DIR, f"{name}.mp3")
    timings_path = os.path.join(OUT_DIR, f"{name}.timings.json")

    communicate = edge_tts.Communicate(text, VOICE, rate=RATE)
    boundaries = []
    with open(mp3, "wb") as audio:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                boundaries.append(
                    {
                        "text": chunk["text"],
                        "offset_ms": round(chunk["offset"] / 10_000),
                        "duration_ms": round(chunk["duration"] / 10_000),
                    }
                )

    with open(timings_path, "w", encoding="utf-8") as fh:
        json.dump(boundaries, fh, ensure_ascii=False, indent=2)

    size = os.path.getsize(mp3)
    print(f"{name}: {size:,} bytes, {len(boundaries)} word boundaries")
    if boundaries:
        print(f"  first: {boundaries[0]['text']} @ {boundaries[0]['offset_ms']}ms")
        print(f"  last : {boundaries[-1]['text']} @ {boundaries[-1]['offset_ms']}ms")


if __name__ == "__main__":
    name = sys.argv[1]
    text = sys.argv[2]
    asyncio.run(synth(name, text))
