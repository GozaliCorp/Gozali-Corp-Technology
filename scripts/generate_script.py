"""
Generator topik + naskah high-retention menggunakan Gemini (free tier) dengan
fallback otomatis ke Groq (Llama 3.3, free tier) kalau Gemini gagal/limit.

Output berupa dict JSON terstruktur:
{
  "topic": str,
  "title": str,            # judul YouTube, mengandung #Shorts
  "description": str,      # deskripsi + CTA + tags di akhir
  "tags": [str, ...],
  "script": str,           # naskah utuh untuk dinarasikan (tanpa stage direction)
}
"""
import json
import re

import config
from scripts import topic_history

SYSTEM_BRIEF = f"""
Kamu adalah scriptwriter YouTube Shorts berbahasa Indonesia untuk brand "{config.BRAND_NAME}",
yang menyediakan {config.CHANNEL_NICHE}. Website: {config.WEBSITE_URL}

Tugas: buat SATU naskah video Shorts (vertikal, 30-55 detik bila dinarasikan dengan kecepatan
normal, sekitar 90-140 kata) dengan struktur:
1. HOOK (3 detik pertama) — kalimat pembuka yang bikin orang berhenti scroll. Boleh berupa
   pertanyaan tajam, klaim mengejutkan, atau masalah yang relatable.
2. ISI — 2-4 poin padat, actionable, bahasa santai tapi kredibel. Hindari basa-basi.
3. CTA halus — arahkan penonton ke {config.WEBSITE_URL} untuk solusi/konsultasi, jangan
   terdengar seperti iklan keras (contoh: "kalau mau dibikinin sistemnya, link-nya ada di bio
   dan {config.WEBSITE_URL}").

ATURAN:
- Topik HARUS baru, belum pernah dipakai (daftar topik yang sudah pernah dipakai akan diberikan).
- Topik seputar: digital marketing, otomasi bisnis, AI tools, produktivitas solopreneur/UMKM,
  tren teknologi digital, tips branding/konten, studi kasus singkat (hipotetis, tanpa klaim
  data nyata yang tidak bisa diverifikasi).
- Jangan reproduksi kutipan dari sumber manapun; semua naskah original.
- Jangan membuat klaim finansial/investasi yang menyesatkan atau janji penghasilan pasti.

Balas HANYA dengan JSON valid (tanpa markdown code fence) dengan field persis:
topic, title, description, tags (array of string, 8-12 tag), script
"""


def _extract_json(text: str) -> dict:
    text = text.strip()
    text = re.sub(r"^```(json)?", "", text).strip()
    text = re.sub(r"```$", "", text).strip()
    # Ambil blok {...} terluar kalau model menambahkan teks ekstra
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        text = match.group(0)
    return json.loads(text)


def _build_prompt() -> str:
    used = topic_history.recent_topics(40)
    used_block = "\n".join(f"- {t}" for t in used) if used else "(belum ada)"
    return (
        SYSTEM_BRIEF
        + "\n\nTopik yang SUDAH pernah dipakai (jangan diulang / jangan terlalu mirip):\n"
        + used_block
    )


def _generate_with_gemini(prompt: str) -> dict:
    import google.generativeai as genai

    genai.configure(api_key=config.GEMINI_API_KEY)
    model = genai.GenerativeModel(config.GEMINI_MODEL)
    resp = model.generate_content(
        prompt,
        generation_config={"temperature": 0.9, "response_mime_type": "application/json"},
    )
    return _extract_json(resp.text)


def _generate_with_groq(prompt: str) -> dict:
    from groq import Groq

    client = Groq(api_key=config.GROQ_API_KEY)
    resp = client.chat.completions.create(
        model=config.GROQ_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.9,
        response_format={"type": "json_object"},
    )
    return _extract_json(resp.choices[0].message.content)


def generate(max_retries: int = 4) -> dict:
    prompt = _build_prompt()
    last_err = None
    providers = (
        [_generate_with_gemini, _generate_with_groq]
        if config.LLM_PROVIDER == "gemini"
        else [_generate_with_groq, _generate_with_gemini]
    )

    for attempt in range(max_retries):
        for provider in providers:
            try:
                data = provider(prompt)
                required = {"topic", "title", "description", "tags", "script"}
                if not required.issubset(data.keys()):
                    raise ValueError(f"Field hilang dari LLM: {data.keys()}")
                if topic_history.topic_used(data["topic"]):
                    raise ValueError(f"Topik duplikat: {data['topic']}")
                # Pastikan #Shorts ada di title
                if "#shorts" not in data["title"].lower():
                    data["title"] = data["title"].strip() + " #Shorts"
                return data
            except Exception as e:  # noqa: BLE001
                last_err = e
                continue
    raise RuntimeError(f"Gagal generate naskah setelah {max_retries} percobaan: {last_err}")


if __name__ == "__main__":
    result = generate()
    print(json.dumps(result, ensure_ascii=False, indent=2))
