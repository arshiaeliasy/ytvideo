"""Synthesize every scene's narration from the content JSON.

Writes two artifacts per scene into BUILD:
  <id>.mp3   the narration audio
  <id>.json  the sentence boundaries edge-tts reported, in ms

The boundaries matter: they are the only real timing we get. edge-tts does not emit
WordBoundary for fa-IR voices (only SentenceBoundary), so subtitles are built from these
per-sentence timings instead of being guessed from character counts.

Offsets arrive in .NET ticks (10,000 per millisecond), which is why everything is /10_000.
"""
import asyncio
import json
import os
import sys

import edge_tts

# The Windows console here is cp1252; never let a Persian print kill the run.
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"~\Desktop\ytvideo"
CONTENT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "content", "sample.json")
OUT_DIR = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "build")
VOICE = "fa-IR-FaridNeural"
RATE = "-4%"

TICKS = 10_000


async def synth(name: str, text: str) -> dict:
    mp3 = os.path.join(OUT_DIR, f"{name}.mp3")
    sentences = []
    with open(mp3, "wb") as audio:
        communicate = edge_tts.Communicate(text, VOICE, rate=RATE)
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio.write(chunk["data"])
            elif chunk["type"] == "SentenceBoundary":
                start = chunk["offset"] / TICKS
                sentences.append({
                    "text": chunk["text"],
                    "start_ms": int(round(start)),
                    "end_ms": int(round(start + chunk["duration"] / TICKS)),
                })
    meta = {"id": name, "voice": VOICE, "rate": RATE, "text": text,
            "mp3_bytes": os.path.getsize(mp3), "sentences": sentences}
    with open(os.path.join(OUT_DIR, f"{name}.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=1)
    return meta


async def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(CONTENT, encoding="utf-8") as fh:
        data = json.load(fh)

    total = 0
    for scene in data["scenes"]:
        meta = await synth(scene["id"], scene["narration"])
        s = meta["sentences"]
        total += meta["mp3_bytes"]
        print(f"{scene['id']}: {meta['mp3_bytes']:>7,} bytes | {len(s)} sentence(s) | "
              f"{scene['narration'][:36]}...")
    print(f"total audio: {total:,} bytes")


asyncio.run(main())
