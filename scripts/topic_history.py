"""
Mengelola riwayat topik di data/topic_history.json supaya video tidak pernah
mengulang topik yang sama. Setiap entri menyimpan judul topik + tanggal dipakai.
"""
import json
import os
from datetime import datetime, timezone

import config


def _ensure_file():
    os.makedirs(os.path.dirname(config.TOPIC_HISTORY_PATH), exist_ok=True)
    if not os.path.exists(config.TOPIC_HISTORY_PATH):
        with open(config.TOPIC_HISTORY_PATH, "w", encoding="utf-8") as f:
            json.dump({"used_topics": []}, f, ensure_ascii=False, indent=2)


def load_history() -> list:
    _ensure_file()
    with open(config.TOPIC_HISTORY_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data.get("used_topics", [])


def topic_used(topic: str) -> bool:
    used = {t["topic"].strip().lower() for t in load_history()}
    return topic.strip().lower() in used


def add_topic(topic: str, video_id: str = None):
    _ensure_file()
    history = load_history()
    history.append(
        {
            "topic": topic,
            "date": datetime.now(timezone.utc).isoformat(),
            "video_id": video_id,
        }
    )
    with open(config.TOPIC_HISTORY_PATH, "w", encoding="utf-8") as f:
        json.dump({"used_topics": history}, f, ensure_ascii=False, indent=2)


def recent_topics(n: int = 30) -> list:
    """Dipakai sebagai konteks ke LLM agar topik baru tidak mirip-mirip."""
    return [t["topic"] for t in load_history()[-n:]]
