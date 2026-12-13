from datetime import datetime, timedelta, timezone
import json
import os
import time
import requests

M3U_SOURCE_URL = "https://raw.githubusercontent.com/sm-monirulislam/Tapmad_Auto_Update_Playlist/refs/heads/main/tapmad_sm.m3u"
JSON_SOURCE_URL = "https://raw.githubusercontent.com/sm-monirulislam/Tapmad_Auto_Update_Playlist/refs/heads/main/tapmad_data.json"

M3U_OUTPUT_FILE = "Tapmad.m3u"
JSON_OUTPUT_FILE = "Tapmad_data.json"

OWNER_NAME = "Shawon"
TELEGRAM_LINK = "https://t.me/+VqDOF_-beaQyMWY1"

HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Cache-Control": "no-cache, no-store, must-revalidate",
    "Pragma": "no-cache",
}


def clean_escaped_url(val):
    if not isinstance(val, str):
        return ""
    return val.replace("\\/", "/").strip()


def normalize_json_matches(j_data):
    if not isinstance(j_data, dict):
        return j_data
    matches = j_data.get("matches")
    if isinstance(matches, list):
        for m in matches:
            if isinstance(m, dict):
                for field in ("thumbnail", "tv_image", "stream_url", "play_url", "url"):
                    if field in m and isinstance(m[field], str):
                        m[field] = clean_escaped_url(m[field])
    return j_data


def build_from_m3u(bd_time):
    bust_url = f"{M3U_SOURCE_URL}?t={int(time.time())}"
    resp = requests.get(bust_url, headers=HEADERS, timeout=25)
    resp.raise_for_status()
    lines = resp.text.splitlines()

    entries = []
    current_extinf = None

    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("#EXTINF:"):
            current_extinf = line
        elif not line.startswith("#") and current_extinf:
            entries.append((current_extinf, line))
            current_extinf = None

    if not entries:
        return None, 0

    out_lines = [
        "#EXTM3U",
        "# ==========================================",
        f"# Developed by: {OWNER_NAME}",
        f"# Telegram: {TELEGRAM_LINK}",
        f"# Last Updated: {bd_time} (BD Time)",
        f"# Channels Count: {len(entries)}",
        "# ==========================================",
        "",
    ]

    for extinf, url in entries:
        out_lines.append(extinf)
        out_lines.append(url)
        out_lines.append("")

    return "\n".join(out_lines).strip() + "\n", len(entries), entries


def update_tapmad():
    bd_now = datetime.now(timezone(timedelta(hours=6)))
    bd_time = bd_now.strftime("%Y-%m-%d %H:%M:%S")
    json_time = bd_now.strftime("%I:%M:%S %p %d-%m-%Y")

    # 1. JSON ডেটা ফেচ ও তুলনা
    try:
        bust_json_url = f"{JSON_SOURCE_URL}?t={int(time.time())}"
        j_resp = requests.get(bust_json_url, headers=HEADERS, timeout=25)
        j_resp.raise_for_status()
        j_data = normalize_json_matches(j_resp.json())

        old_matches = None
        if os.path.exists(JSON_OUTPUT_FILE):
            try:
                with open(JSON_OUTPUT_FILE, "r", encoding="utf-8") as old_f:
                    old_json = json.load(old_f)
                    if isinstance(old_json, dict):
                        old_matches = old_json.get("matches")
            except Exception:
                old_matches = None

        new_matches = j_data.get("matches") if isinstance(j_data, dict) else None

        if old_matches is not None and old_matches == new_matches and os.path.exists(JSON_OUTPUT_FILE):
            print(f"No new Tapmad JSON match changes at {bd_time}; skipping rewrite.")
        else:
            if isinstance(j_data, dict):
                j_data["owner"] = OWNER_NAME
                j_data["telegram_channel"] = TELEGRAM_LINK
                j_data["last_update_time"] = json_time
            with open(JSON_OUTPUT_FILE, "w", encoding="utf-8") as jf:
                json.dump(j_data, jf, indent=2, ensure_ascii=False)
            print(f"Updated {JSON_OUTPUT_FILE} at {bd_time}")
    except Exception as e:
        print(f"Warning while updating {JSON_OUTPUT_FILE}: {e}")

    # 2. M3U প্লেলিস্ট আপডেট
    try:
        m3u_content, count, entries = build_from_m3u(bd_time)
        if not m3u_content or count == 0:
            print(f"No Tapmad stream entries found at {bd_time}. Skipping overwrite to keep workflow clean.")
            if not os.path.exists(M3U_OUTPUT_FILE):
                header_only = [
                    "#EXTM3U",
                    "# ==========================================",
                    f"# Developed by: {OWNER_NAME}",
                    f"# Telegram: {TELEGRAM_LINK}",
                    f"# Last Updated: {bd_time} (BD Time)",
                    "# Channels Count: 0",
                    "# ==========================================",
                    "",
                ]
                with open(M3U_OUTPUT_FILE, "w", encoding="utf-8") as mf:
                    mf.write("\n".join(header_only))
            return

        # আগের M3U থেকে #EXTINF ও URL জোড়া বের করে তুলনা
        old_entries = []
        if os.path.exists(M3U_OUTPUT_FILE):
            try:
                with open(M3U_OUTPUT_FILE, "r", encoding="utf-8") as old_mf:
                    cur_ext = None
                    for raw_l in old_mf.read().splitlines():
                        l = raw_l.strip()
                        if l.startswith("#EXTINF:"):
                            cur_ext = l
                        elif l and not l.startswith("#") and cur_ext:
                            old_entries.append((cur_ext, l))
                            cur_ext = None
            except Exception:
                old_entries = []

        if old_entries and old_entries == entries:
            print(f"No new Tapmad M3U stream changes at {bd_time}; skipping rewrite.")
            return

        with open(M3U_OUTPUT_FILE, "w", encoding="utf-8") as mf:
            mf.write(m3u_content)

        print(f"Updated {M3U_OUTPUT_FILE} with {count} channels at {bd_time}")
    except Exception as e:
        print(f"Warning while updating {M3U_OUTPUT_FILE}: {e}")


if __name__ == "__main__":
    update_tapmad()
