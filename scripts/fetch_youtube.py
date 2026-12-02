import argparse
import http.cookiejar
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}


def extract_video_id(url_or_id: str) -> str:
    s = url_or_id.strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", s):
        return s
    patterns = [
        r"(?:v=|/)([A-Za-z0-9_-]{11})(?:[?&/#]|$)",
        r"youtu\.be/([A-Za-z0-9_-]{11})",
        r"youtube\.com/(?:live|shorts|embed)/([A-Za-z0-9_-]{11})",
    ]
    for pat in patterns:
        m = re.search(pat, s)
        if m:
            return m.group(1)
    raise ValueError(f"Could not extract a valid 11-char YouTube video ID from: {url_or_id}")


def build_opener():
    cj = http.cookiejar.CookieJar()
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))


def fetch_url(opener, url, data=None, headers=None):
    hdrs = dict(HEADERS)
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=data, headers=hdrs)
    with opener.open(req, timeout=25) as resp:
        return resp.read().decode("utf-8", errors="replace")


def extract_json_var(html: str, var_name: str):
    idx = html.find(var_name)
    if idx == -1:
        return None
    brace = html.find("{", idx)
    if brace == -1:
        return None
    depth = 0
    in_str = False
    esc = False
    for i in range(brace, len(html)):
        c = html[i]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
        else:
            if c == '"':
                in_str = True
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    return json.loads(html[brace : i + 1])
    return None


def fmt_ts(sec: float) -> str:
    m, s = divmod(int(sec), 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def fetch_transcript_innertube(opener, video_id: str, api_key: str):
    clients = [
        ("IOS", "20.10.4", "5"),
        ("ANDROID", "20.10.38", "3"),
        ("TVHTML5_SIMPLY_EMBEDDED_PLAYER", "2.0", "85"),
    ]
    for cname, cver, cid in clients:
        try:
            body = {
                "context": {
                    "client": {
                        "clientName": cname,
                        "clientVersion": cver,
                        "hl": "en",
                        "gl": "US",
                    }
                },
                "videoId": video_id,
            }
            if cname == "TVHTML5_SIMPLY_EMBEDDED_PLAYER":
                body["context"]["thirdParty"] = {"embedUrl": "https://www.youtube.com/"}
            raw = fetch_url(
                opener,
                f"https://www.youtube.com/youtubei/v1/player?key={api_key}",
                data=json.dumps(body).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "X-YouTube-Client-Name": cid,
                    "X-YouTube-Client-Version": cver,
                },
            )
            pdata = json.loads(raw)
            tracks = pdata.get("captions", {}).get("playerCaptionsTracklistRenderer", {}).get("captionTracks", [])
            if not tracks:
                continue
            chosen = tracks[0]
            for tr in tracks:
                if tr.get("languageCode", "").startswith("en"):
                    chosen = tr
                    if tr.get("kind") != "asr":
                        break
            txt = fetch_url(opener, chosen["baseUrl"] + "&fmt=json3")
            if len(txt) < 100 or not txt.lstrip().startswith("{"):
                continue
            j = json.loads(txt)
            lines = []
            for ev in j.get("events", []):
                segs = ev.get("segs")
                if not segs:
                    continue
                t_s = ev.get("tStartMs", 0) / 1000.0
                line = "".join(sg.get("utf8", "") for sg in segs).replace("\n", " ").strip()
                if line:
                    lines.append(f"[{fmt_ts(t_s)}] {line}")
            if lines:
                return lines, f"{cname} ({chosen.get('languageCode')}, {chosen.get('kind', 'manual')})"
        except Exception:
            continue
    return [], "none"


def main():
    parser = argparse.ArgumentParser(description="Fetch YouTube metadata, chapters, and timestamped transcript.")
    parser.add_argument("url", help="YouTube URL or 11-character video ID")
    parser.add_argument("--out", required=True, help="Output directory for video_meta.json, transcript.txt, summary_brief.txt")
    args = parser.parse_args()

    video_id = extract_video_id(args.url)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    opener = build_opener()
    html = fetch_url(opener, f"https://www.youtube.com/watch?v={video_id}")
    m_key = re.search(r'"INNERTUBE_API_KEY":"([^"]+)"', html)
    api_key = m_key.group(1) if m_key else ""

    player = extract_json_var(html, "ytInitialPlayerResponse") or {}
    vd = player.get("videoDetails", {})
    micro = player.get("microformat", {}).get("playerMicroformatRenderer", {})

    meta = {
        "videoId": video_id,
        "url": f"https://www.youtube.com/watch?v={video_id}",
        "title": vd.get("title", ""),
        "author": vd.get("author", ""),
        "channelId": vd.get("channelId", ""),
        "lengthSeconds": int(vd.get("lengthSeconds", 0) or 0),
        "viewCount": vd.get("viewCount", ""),
        "publishDate": micro.get("publishDate", ""),
        "uploadDate": micro.get("uploadDate", ""),
        "shortDescription": vd.get("shortDescription", ""),
        "keywords": vd.get("keywords", []),
    }
    (out_dir / "video_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    lines, source = fetch_transcript_innertube(opener, video_id, api_key)
    (out_dir / "transcript.txt").write_text("\n".join(lines), encoding="utf-8")

    # Build concise summary brief for fast agent consumption
    brief = [
        f"TITLE: {meta['title']}",
        f"CHANNEL: {meta['author']}",
        f"URL: {meta['url']}",
        f"PUBLISH DATE: {meta['publishDate']}",
        f"DURATION: {fmt_ts(meta['lengthSeconds'])} ({meta['lengthSeconds']}s)",
        f"TRANSCRIPT SOURCE: {source} ({len(lines)} lines)",
        "",
        "=== DESCRIPTION / CHAPTERS ===",
        meta["shortDescription"],
        "",
        "=== OPENING EXCERPT (FIRST 80 LINES) ===",
        "\n".join(lines[:80]),
        "",
        "=== CLOSING EXCERPT (LAST 60 LINES) ===",
        "\n".join(lines[-60:]) if len(lines) > 80 else "",
    ]
    (out_dir / "summary_brief.txt").write_text("\n".join(brief), encoding="utf-8")

    print(f"Video ID: {video_id}")
    print(f"Title:    {meta['title']}")
    print(f"Channel:  {meta['author']}")
    print(f"Duration: {fmt_ts(meta['lengthSeconds'])}")
    print(f"Captions: {len(lines)} lines via {source}")
    print(f"Wrote:    {out_dir / 'video_meta.json'}, transcript.txt, summary_brief.txt")
    if not lines:
        print("WARNING: No captions extracted from YouTube. Inspect description/chapters or use browser fallback.", file=sys.stderr)


if __name__ == "__main__":
    main()
