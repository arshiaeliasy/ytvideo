"""List the Persian voices edge-tts offers, offline against the live voice list."""
import asyncio

import edge_tts


async def main() -> None:
    voices = await edge_tts.list_voices()
    persian = [v for v in voices if str(v.get("Locale", "")).lower().startswith("fa")]
    print("persian voices:", len(persian))
    for v in persian:
        print(f"  {v['ShortName']:<28} {v['Gender']:<7} {v.get('FriendlyName', '')}")


asyncio.run(main())
