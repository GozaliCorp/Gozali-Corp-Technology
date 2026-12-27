"""
Mengambil video stok vertikal dari Pexels (utama) dengan fallback ke Pixabay.
Mencari berdasarkan daftar keyword yang relevan dengan topik, lalu mengunduh
beberapa klip vertikal (portrait) untuk digabung sampai >= durasi target.
"""
import os
import random

import requests

import config


def _search_pexels(query: str, per_page: int = 10) -> list:
    if not config.PEXELS_API_KEY:
        return []
    url = "https://api.pexels.com/videos/search"
    headers = {"Authorization": config.PEXELS_API_KEY}
    params = {"query": query, "orientation": "portrait", "per_page": per_page, "size": "medium"}
    r = requests.get(url, headers=headers, params=params, timeout=20)
    r.raise_for_status()
    results = []
    for video in r.json().get("videos", []):
        # Pilih file kualitas HD vertikal terbaik yang tersedia
        files = sorted(
            [f for f in video["video_files"] if f.get("width", 0) < f.get("height", 1)],
            key=lambda f: f.get("height", 0),
            reverse=True,
        )
        if files:
            results.append({"url": files[0]["link"], "duration": video.get("duration", 10)})
    return results


def _search_pixabay(query: str, per_page: int = 10) -> list:
    if not config.PIXABAY_API_KEY:
        return []
    url = "https://pixabay.com/api/videos/"
    params = {
        "key": config.PIXABAY_API_KEY,
        "q": query,
        "per_page": per_page,
        "video_type": "film",
    }
    r = requests.get(url, params=params, timeout=20)
    r.raise_for_status()
    results = []
    for hit in r.json().get("hits", []):
        videos = hit.get("videos", {})
        # Pixabay tidak selalu portrait; kita tetap ambil, nanti di-crop ke 9:16 saat render
        best = videos.get("large") or videos.get("medium") or videos.get("small")
        if best:
            results.append({"url": best["url"], "duration": hit.get("duration", 10)})
    return results


def get_clips_for_keywords(keywords: list, target_duration: float, out_dir: str) -> list:
    """
    Unduh beberapa klip sampai total durasi >= target_duration.
    Return list path file lokal.
    """
    os.makedirs(out_dir, exist_ok=True)
    random.shuffle(keywords)
    candidates = []
    for kw in keywords:
        candidates.extend(_search_pexels(kw))
        if len(candidates) < 3:
            candidates.extend(_search_pixabay(kw))
        if len(candidates) >= 6:
            break

    if not candidates:
        raise RuntimeError(
            "Tidak ada klip stok ditemukan. Cek PEXELS_API_KEY/PIXABAY_API_KEY dan keyword."
        )

    random.shuffle(candidates)
    paths = []
    total = 0.0
    for i, clip in enumerate(candidates):
        if total >= target_duration + 2:
            break
        local_path = os.path.join(out_dir, f"stock_{i}.mp4")
        try:
            r = requests.get(clip["url"], timeout=30, stream=True)
            r.raise_for_status()
            with open(local_path, "wb") as f:
                for chunk in r.iter_content(chunk_size=1 << 20):
                    f.write(chunk)
            paths.append(local_path)
            total += clip.get("duration", 10)
        except Exception:  # noqa: BLE001
            continue

    if not paths:
        raise RuntimeError("Gagal mengunduh klip stok manapun.")
    return paths
