"""
Text-to-Speech dengan edge-tts (gratis, tanpa API key, suara Microsoft Edge Neural).
Selain menghasilkan file .mp3, kita juga mengambil event WordBoundary supaya tahu
timestamp tiap kata -> dipakai untuk membuat subtitle "kata demi kata" di build_video.py
"""
import asyncio

import edge_tts

import config


async def _synthesize(text: str, out_path: str) -> list:
    communicate = edge_tts.Communicate(text, voice=config.TTS_VOICE, rate=config.TTS_RATE)
    word_timings = []  # [{"text": "kata", "start": detik, "end": detik}, ...]

    with open(out_path, "wb") as f:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start = chunk["offset"] / 10_000_000  # 100-ns units -> detik
                dur = chunk["duration"] / 10_000_000
                word_timings.append(
                    {"text": chunk["text"], "start": start, "end": start + dur}
                )
    return word_timings


def synthesize(text: str, out_path: str) -> list:
    """Sync wrapper. Return list of word timings untuk subtitle."""
    return asyncio.run(_synthesize(text, out_path))


if __name__ == "__main__":
    import sys

    timings = synthesize("Halo, ini contoh suara dari edge-tts untuk Shorts.", "test.mp3")
    print(timings)
