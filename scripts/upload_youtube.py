"""
Upload video ke YouTube sebagai Shorts menggunakan YouTube Data API v3,
berjalan tanpa login manual (headless) lewat OAuth2 refresh token yang
sudah dibuat sekali di awal (lihat README untuk cara generate refresh token).

CATATAN PENTING soal "pinned comment":
YouTube Data API v3 TIDAK memiliki endpoint resmi untuk "pin comment".
Script ini memposting komentar sebagai pemilik channel via commentThreads().insert,
yang BIASANYA tampil otomatis di urutan atas saat sorting "Top comments" karena
diposting oleh channel owner + mendapat interaksi awal, TAPI ini bukan jaminan
dan bukan "pin" sungguhan (ikon pin tetap butuh klik manual "Pin" di YouTube
Studio/app). Kalau pin manual itu wajib buat Anda, sisihkan waktu untuk
pin manual lewat Studio setelah upload, atau terima keterbatasan ini.
"""
import os

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

import config

SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.force-ssl"]


def _get_service():
    creds = Credentials(
        token=None,
        refresh_token=config.YT_REFRESH_TOKEN,
        client_id=config.YT_CLIENT_ID,
        client_secret=config.YT_CLIENT_SECRET,
        token_uri="https://oauth2.googleapis.com/token",
        scopes=SCOPES,
    )
    return build("youtube", "v3", credentials=creds)


def upload_video(
    video_path: str,
    title: str,
    description: str,
    tags: list,
) -> str:
    service = _get_service()

    body = {
        "snippet": {
            "title": title[:100],
            "description": description[:5000],
            "tags": tags[:500],
            "categoryId": config.YT_CATEGORY_ID,
        },
        "status": {
            "privacyStatus": config.YT_PRIVACY_STATUS,
            "selfDeclaredMadeForKids": config.YT_MADE_FOR_KIDS,
        },
    }

    media = MediaFileUpload(video_path, chunksize=-1, resumable=True, mimetype="video/mp4")
    request = service.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"Upload progress: {int(status.progress() * 100)}%")

    video_id = response["id"]
    print(f"Video terupload: https://youtube.com/shorts/{video_id}")
    return video_id


def post_pinned_style_comment(video_id: str, comment_text: str):
    """Posting komentar pertama dari channel owner (lihat catatan di atas soal pin)."""
    service = _get_service()
    body = {
        "snippet": {
            "videoId": video_id,
            "topLevelComment": {"snippet": {"textOriginal": comment_text}},
        }
    }
    try:
        service.commentThreads().insert(part="snippet", body=body).execute()
    except Exception as e:  # noqa: BLE001
        # Komentar bisa gagal kalau video masih diproses YouTube; jangan sampai
        # menggagalkan keseluruhan run hanya karena ini.
        print(f"Gagal posting komentar (video tetap terupload): {e}")


if __name__ == "__main__":
    import sys

    vid = upload_video(sys.argv[1], "Test upload #Shorts", "Deskripsi test", ["test"])
    post_pinned_style_comment(vid, f"Mau sistem otomasi seperti ini? Cek {config.WEBSITE_URL} 🚀")
