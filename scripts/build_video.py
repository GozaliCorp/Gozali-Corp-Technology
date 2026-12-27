"""
Merakit video Shorts final:
- Gabungkan klip stok (crop ke 9:16, 1080x1920) sampai menutupi durasi audio
- Tempel audio narasi (+ musik latar opsional, volume rendah)
- Overlay subtitle besar di tengah layar, MUNCUL KATA PER KATA mengikuti timing edge-tts
Output: file mp4 siap upload.
"""
import os

from moviepy.editor import (
    AudioFileClip,
    CompositeAudioClip,
    CompositeVideoClip,
    ImageClip,
    VideoFileClip,
    concatenate_videoclips,
    vfx,
)
from PIL import Image, ImageDraw, ImageFont
import numpy as np

import config


def _find_font(size: int) -> ImageFont.FreeTypeFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "DejaVuSans-Bold.ttf",
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except Exception:  # noqa: BLE001
            continue
    return ImageFont.load_default()


def _crop_to_vertical(clip: VideoFileClip) -> VideoFileClip:
    target_ratio = config.VIDEO_WIDTH / config.VIDEO_HEIGHT
    w, h = clip.size
    current_ratio = w / h
    if current_ratio > target_ratio:
        # terlalu lebar -> crop kiri-kanan
        new_w = int(h * target_ratio)
        x1 = (w - new_w) // 2
        clip = clip.crop(x1=x1, x2=x1 + new_w)
    else:
        # terlalu tinggi/sempit -> crop atas-bawah
        new_h = int(w / target_ratio)
        y1 = (h - new_h) // 2
        clip = clip.crop(y1=y1, y2=y1 + new_h)
    return clip.resize((config.VIDEO_WIDTH, config.VIDEO_HEIGHT))


def _build_background(stock_paths: list, duration: float):
    clips = []
    acc = 0.0
    for path in stock_paths:
        if acc >= duration:
            break
        try:
            c = VideoFileClip(path, audio=False)
        except Exception:  # noqa: BLE001
            continue
        c = _crop_to_vertical(c)
        remaining = duration - acc
        if c.duration > remaining:
            c = c.subclip(0, remaining)
        clips.append(c)
        acc += c.duration

    if not clips:
        raise RuntimeError("Tidak ada klip background valid untuk dirangkai.")

    bg = concatenate_videoclips(clips, method="compose")
    if bg.duration < duration:
        # loop klip terakhir untuk menutupi sisa durasi
        bg = bg.fx(vfx.loop, duration=duration)
    return bg.subclip(0, duration)


def _group_words_into_phrases(word_timings: list, max_words: int = 3) -> list:
    """
    Gabungkan kata jadi grup kecil (1-3 kata) biar subtitle tidak terlalu
    'kedip-kedip' tapi tetap terasa muncul kata-per-kata/frasa pendek.
    """
    groups = []
    buf = []
    for w in word_timings:
        buf.append(w)
        if len(buf) >= max_words:
            groups.append(
                {
                    "text": " ".join(x["text"] for x in buf),
                    "start": buf[0]["start"],
                    "end": buf[-1]["end"],
                }
            )
            buf = []
    if buf:
        groups.append(
            {
                "text": " ".join(x["text"] for x in buf),
                "start": buf[0]["start"],
                "end": buf[-1]["end"],
            }
        )
    return groups


def _caption_image(text: str) -> np.ndarray:
    font = _find_font(90)
    pad = 40
    # Hitung ukuran teks
    dummy = Image.new("RGBA", (10, 10))
    d = ImageDraw.Draw(dummy)
    bbox = d.textbbox((0, 0), text.upper(), font=font, stroke_width=8)
    w = bbox[2] - bbox[0] + pad * 2
    h = bbox[3] - bbox[1] + pad * 2
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.text(
        (pad - bbox[0], pad - bbox[1]),
        text.upper(),
        font=font,
        fill=(255, 221, 0, 255),       # kuning khas Shorts
        stroke_width=8,
        stroke_fill=(0, 0, 0, 255),
    )
    return np.array(img)


def _build_caption_clips(groups: list):
    clips = []
    for g in groups:
        arr = _caption_image(g["text"])
        img_clip = (
            ImageClip(arr)
            .set_start(g["start"])
            .set_duration(max(g["end"] - g["start"], 0.35))
            .set_position(("center", 0.68), relative=True)
        )
        clips.append(img_clip)
    return clips


def build(
    stock_paths: list,
    narration_path: str,
    word_timings: list,
    out_path: str,
):
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)

    narration = AudioFileClip(narration_path)
    duration = narration.duration

    bg = _build_background(stock_paths, duration)

    audio_tracks = [narration]
    if config.BG_MUSIC_PATH and os.path.exists(config.BG_MUSIC_PATH):
        try:
            music = AudioFileClip(config.BG_MUSIC_PATH).fx(vfx.loop, duration=duration)
            music = music.volumex(config.BG_MUSIC_VOLUME)
            audio_tracks.append(music)
        except Exception:  # noqa: BLE001
            pass
    final_audio = CompositeAudioClip(audio_tracks).set_duration(duration)

    caption_groups = _group_words_into_phrases(word_timings, max_words=3)
    caption_clips = _build_caption_clips(caption_groups)

    final = CompositeVideoClip([bg, *caption_clips], size=(config.VIDEO_WIDTH, config.VIDEO_HEIGHT))
    final = final.set_audio(final_audio).set_duration(duration)

    final.write_videofile(
        out_path,
        fps=config.FPS,
        codec="libx264",
        audio_codec="aac",
        preset="veryfast",
        threads=2,
        ffmpeg_params=["-pix_fmt", "yuv420p"],
    )

    narration.close()
    bg.close()
    final.close()
    return out_path
