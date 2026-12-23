"""Probe: does this edge-tts build emit WordBoundary events with usable offsets?"""
import asyncio
import json
import sys

import edge_tts

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

TEXT = "زمین زیر پای تو با هزار و ششصد و هفتاد کیلومتر بر ساعت می‌چرخد."


async def main() -> None:
    kinds = {}
    words = []
    audio = 0
    c = edge_tts.Communicate(TEXT, "fa-IR-FaridNeural", rate="-4%")
    async for chunk in c.stream():
        kinds[chunk["type"]] = kinds.get(chunk["type"], 0) + 1
        if chunk["type"] == "audio":
            audio += len(chunk["data"])
        elif chunk["type"] in ("WordBoundary", "SentenceBoundary"):
            words.append(chunk)
    print("chunk types:", json.dumps(kinds))
    print("audio bytes:", audio)
    print("word count:", len(words))
    for w in words[:6]:
        print("  ", json.dumps(w, ensure_ascii=False))
    if words:
        last = words[-1]
        print("last offset+duration:", last["offset"], last["duration"])
        print("=> ms if ticks/10000:", (last["offset"] + last["duration"]) / 10_000)


asyncio.run(main())
