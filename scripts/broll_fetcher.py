#!/usr/bin/env python3
"""
Multi-source B-roll search & download CLI bundled in the 科技claude skill.
Zero third-party Python dependencies (uses stdlib + yt-dlp + ffmpeg).

Routes:
  - stock   : Pexels API (optional key), Pixabay API (optional key),
              plus zero-key fallback via YouTube stock search & Wikimedia/Archive.
  - clip    : YouTube search via yt-dlp (movies, speeches, news, interviews, demos),
              with section-based clip downloading.
  - science : Wikimedia Commons API, NASA Image & Video Library API,
              Internet Archive API (all zero-key).
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

USER_AGENT = "KejiClaudeBrollFinder/1.0 (https://github.com/YulinYang996/keji-claude-skill; contact@local)"
SKILL_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = SKILL_DIR / ".env"


def load_env_file() -> None:
    """Load KEY=VALUE pairs from skill-local .env if present (without overriding existing env)."""
    if not ENV_FILE.exists():
        return
    try:
        for raw_line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val
    except Exception:
        pass


def sanitize_url(url: str) -> str:
    return urllib.parse.quote(url, safe=":/?&=%#-+_.~")


def http_get_json(url: str, headers: Optional[Dict[str, str]] = None, timeout: int = 20) -> Any:
    req_headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(sanitize_url(url), headers=req_headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def infer_orientation(width: Optional[int], height: Optional[int]) -> str:
    if not width or not height:
        return "unknown"
    if width > height * 1.05:
        return "landscape"
    if height > width * 1.05:
        return "portrait"
    return "square"


def matches_orientation(item_orient: str, wanted: str) -> bool:
    if wanted == "any" or item_orient == "unknown":
        return True
    return item_orient == wanted


def strip_html(text: str) -> str:
    if not text:
        return ""
    return re.sub(r"<[^>]+>", "", text).strip()


# ---------------------------------------------------------------------------
# Source 1: Pexels (Stock Video - requires free PEXELS_API_KEY)
# ---------------------------------------------------------------------------
def search_pexels(query: str, orientation: str, limit: int) -> List[Dict[str, Any]]:
    api_key = os.environ.get("PEXELS_API_KEY", "").strip()
    if not api_key:
        return []
    params = {"query": query, "per_page": str(min(limit, 20))}
    if orientation in ("landscape", "portrait"):
        params["orientation"] = orientation
    url = f"https://api.pexels.com/videos/search?{urllib.parse.urlencode(params)}"
    data = http_get_json(url, headers={"Authorization": api_key})
    results: List[Dict[str, Any]] = []
    for v in data.get("videos", [])[:limit]:
        files = v.get("video_files", [])
        mp4s = [f for f in files if f.get("file_type") == "video/mp4" and f.get("link")]
        mp4s.sort(key=lambda f: abs((f.get("height") or 0) - 1080))
        best = mp4s[0] if mp4s else (files[0] if files else {})
        w = best.get("width") or v.get("width")
        h = best.get("height") or v.get("height")
        results.append({
            "id": f"pexels_{v.get('id')}",
            "source": "pexels",
            "media_type": "video",
            "title": (v.get("url") or "").rstrip("/").split("/")[-1].replace("-", " "),
            "duration": v.get("duration"),
            "width": w,
            "height": h,
            "orientation": infer_orientation(w, h),
            "thumbnail_url": v.get("image"),
            "download_url": best.get("link"),
            "page_url": v.get("url"),
            "license": "Pexels License (Free for commercial use, no attribution required)",
            "attribution": (v.get("user") or {}).get("name", "Pexels"),
        })
    return results


# ---------------------------------------------------------------------------
# Source 2: Pixabay (Stock Video - requires free PIXABAY_API_KEY)
# ---------------------------------------------------------------------------
def search_pixabay(query: str, orientation: str, limit: int) -> List[Dict[str, Any]]:
    api_key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not api_key:
        return []
    params = {
        "key": api_key,
        "q": query,
        "per_page": str(min(max(limit * 2, 5), 30)),
        "safesearch": "true",
    }
    url = f"https://pixabay.com/api/videos/?{urllib.parse.urlencode(params)}"
    data = http_get_json(url)
    results: List[Dict[str, Any]] = []
    for h_item in data.get("hits", []):
        videos = h_item.get("videos") or {}
        best = videos.get("large") or videos.get("medium") or videos.get("small") or {}
        w = best.get("width")
        h = best.get("height")
        orient = infer_orientation(w, h)
        if not matches_orientation(orient, orientation):
            continue
        results.append({
            "id": f"pixabay_{h_item.get('id')}",
            "source": "pixabay",
            "media_type": "video",
            "title": h_item.get("tags", ""),
            "duration": h_item.get("duration"),
            "width": w,
            "height": h,
            "orientation": orient,
            "thumbnail_url": best.get("thumbnail"),
            "download_url": best.get("url"),
            "page_url": h_item.get("pageURL"),
            "license": "Pixabay Content License (Free for commercial use)",
            "attribution": h_item.get("user", "Pixabay"),
        })
        if len(results) >= limit:
            break
    return results


# ---------------------------------------------------------------------------
# Source 3: Wikimedia Commons (Zero-key - Science / History / Real Photos & Videos)
# ---------------------------------------------------------------------------
def search_wikimedia(query: str, orientation: str, limit: int) -> List[Dict[str, Any]]:
    params = {
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrnamespace": "6",
        "gsrsearch": query,
        "gsrlimit": str(min(limit * 3, 25)),
        "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata",
        "iiurlwidth": "640",
    }
    url = f"https://commons.wikimedia.org/w/api.php?{urllib.parse.urlencode(params)}"
    data = http_get_json(url)
    pages = (data.get("query") or {}).get("pages") or {}
    results: List[Dict[str, Any]] = []
    for page in sorted(pages.values(), key=lambda p: p.get("index", 999)):
        infos = page.get("imageinfo") or []
        if not infos:
            continue
        info = infos[0]
        mime = info.get("mime", "")
        if not (mime.startswith("image/") or mime.startswith("video/")):
            continue
        if mime == "image/svg+xml":
            continue
        w = info.get("width")
        h = info.get("height")
        if w and h and max(w, h) < 400:
            continue
        orient = infer_orientation(w, h)
        if not matches_orientation(orient, orientation):
            continue
        meta = info.get("extmetadata") or {}
        lic = strip_html((meta.get("LicenseShortName") or {}).get("value", "Wikimedia Commons"))
        artist = strip_html((meta.get("Artist") or {}).get("value", ""))
        desc = strip_html((meta.get("ImageDescription") or {}).get("value", ""))
        title = (page.get("title") or "").replace("File:", "")
        results.append({
            "id": f"wikimedia_{page.get('pageid')}",
            "source": "wikimedia",
            "media_type": "video" if mime.startswith("video/") else "image",
            "title": title,
            "description": desc[:200],
            "duration": info.get("duration"),
            "width": w,
            "height": h,
            "orientation": orient,
            "thumbnail_url": info.get("thumburl") or info.get("url"),
            "download_url": info.get("url"),
            "page_url": info.get("descriptionurl"),
            "license": lic,
            "attribution": artist[:120],
        })
        if len(results) >= limit:
            break
    return results


# ---------------------------------------------------------------------------
# Source 4: NASA Image & Video Library (Zero-key - Science / Space / Earth)
# ---------------------------------------------------------------------------
def search_nasa(query: str, limit: int) -> List[Dict[str, Any]]:
    params = {"q": query, "media_type": "video,image"}
    url = f"https://images-api.nasa.gov/search?{urllib.parse.urlencode(params)}"
    data = http_get_json(url)
    items = ((data.get("collection") or {}).get("items")) or []
    results: List[Dict[str, Any]] = []
    for item in items[:limit]:
        meta_list = item.get("data") or []
        if not meta_list:
            continue
        meta = meta_list[0]
        links = item.get("links") or []
        thumb = next((l.get("href") for l in links if l.get("rel") == "preview"), None)
        nasa_id = meta.get("nasa_id", "")
        mtype = meta.get("media_type", "image")
        results.append({
            "id": f"nasa_{nasa_id}",
            "source": "nasa",
            "media_type": mtype,
            "title": meta.get("title", ""),
            "description": (meta.get("description") or "")[:200],
            "duration": None,
            "width": None,
            "height": None,
            "orientation": "landscape",
            "thumbnail_url": thumb,
            "download_url": item.get("href"),
            "page_url": f"https://images.nasa.gov/details/{nasa_id}",
            "license": "NASA Public Domain (No copyright, credit NASA)",
            "attribution": meta.get("center", "NASA"),
        })
    return results


# ---------------------------------------------------------------------------
# Source 5: Internet Archive (Zero-key - Historical Films / Documentaries / Stock)
# ---------------------------------------------------------------------------
def search_archive(query: str, limit: int) -> List[Dict[str, Any]]:
    q_expr = f"({query}) AND mediatype:(movies)"
    params = {
        "q": q_expr,
        "fl[]": ["identifier", "title", "description", "licenseurl", "creator", "date"],
        "rows": str(limit),
        "page": "1",
        "output": "json",
    }
    url = f"https://archive.org/advancedsearch.php?{urllib.parse.urlencode(params, doseq=True)}"
    data = http_get_json(url)
    docs = ((data.get("response") or {}).get("docs")) or []
    results: List[Dict[str, Any]] = []
    for d in docs[:limit]:
        ident = d.get("identifier", "")
        if not ident:
            continue
        desc = d.get("description", "")
        if isinstance(desc, list):
            desc = " ".join(str(x) for x in desc)
        results.append({
            "id": f"archive_{ident}",
            "source": "archive",
            "media_type": "video",
            "title": d.get("title", ident),
            "description": strip_html(str(desc))[:200],
            "duration": None,
            "width": None,
            "height": None,
            "orientation": "landscape",
            "thumbnail_url": f"https://archive.org/services/img/{ident}",
            "download_url": f"https://archive.org/details/{ident}",
            "page_url": f"https://archive.org/details/{ident}",
            "license": d.get("licenseurl") or "Internet Archive (Check item page license)",
            "attribution": str(d.get("creator") or "Internet Archive")[:120],
        })
    return results


# ---------------------------------------------------------------------------
# Source 6: YouTube via yt-dlp (Zero-key - Movie Clips / Speeches / News / Free Stock)
# ---------------------------------------------------------------------------
def search_youtube(query: str, limit: int, stock_mode: bool = False) -> List[Dict[str, Any]]:
    yt_dlp = shutil.which("yt-dlp")
    if not yt_dlp:
        raise RuntimeError("yt-dlp not found in PATH")
    effective_query = f"{query} free stock footage no copyright" if stock_mode else query
    cmd = [
        yt_dlp,
        "--dump-json",
        "--flat-playlist",
        "--no-warnings",
        f"ytsearch{limit}:{effective_query}",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=45)
    if proc.returncode != 0 and not proc.stdout.strip():
        raise RuntimeError(proc.stderr.strip() or "yt-dlp search failed")

    results: List[Dict[str, Any]] = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        vid = item.get("id", "")
        url = item.get("url") or (f"https://www.youtube.com/watch?v={vid}" if vid else "")
        thumbs = item.get("thumbnails") or []
        thumb = thumbs[-1].get("url") if thumbs else item.get("thumbnail")
        results.append({
            "id": f"yt_{vid}",
            "source": "youtube_stock" if stock_mode else "youtube",
            "media_type": "video",
            "title": item.get("title", ""),
            "duration": item.get("duration"),
            "view_count": item.get("view_count"),
            "width": None,
            "height": None,
            "orientation": "landscape",
            "thumbnail_url": thumb,
            "download_url": url,
            "page_url": url,
            "license": (
                "YouTube Free Stock (Check description for CC0/No-Copyright terms)"
                if stock_mode
                else "YouTube (注意版权，仅建议合理使用/二次创作参考)"
            ),
            "attribution": item.get("channel") or item.get("uploader") or "YouTube",
        })
    return results


# ---------------------------------------------------------------------------
# Search Router
# ---------------------------------------------------------------------------
def cmd_search(args: argparse.Namespace) -> None:
    warnings: List[str] = []
    errors: List[str] = []
    all_results: List[Dict[str, Any]] = []

    if args.sources:
        sources = [s.strip().lower() for s in args.sources.split(",") if s.strip()]
    else:
        if args.type == "stock":
            sources = []
            if os.environ.get("PEXELS_API_KEY"):
                sources.append("pexels")
            if os.environ.get("PIXABAY_API_KEY"):
                sources.append("pixabay")
            if not sources:
                warnings.append(
                    "未检测到 PEXELS_API_KEY / PIXABAY_API_KEY，已自动启用免 Key 实拍空镜方案 (youtube_stock + wikimedia)。"
                    f"后续可在 {ENV_FILE} 填入免费 Key 解锁 Pexels/Pixabay 高清无水印库。"
                )
                sources = ["youtube_stock", "wikimedia"]
        elif args.type == "clip":
            sources = ["youtube"]
        elif args.type == "science":
            sources = ["wikimedia", "nasa", "archive"]
        else:
            sources = []
            if os.environ.get("PEXELS_API_KEY"):
                sources.append("pexels")
            if os.environ.get("PIXABAY_API_KEY"):
                sources.append("pixabay")
            sources.extend(["wikimedia", "nasa", "youtube"])

    for src in sources:
        try:
            if src == "pexels":
                all_results.extend(search_pexels(args.query, args.orientation, args.limit))
            elif src == "pixabay":
                all_results.extend(search_pixabay(args.query, args.orientation, args.limit))
            elif src == "wikimedia":
                all_results.extend(search_wikimedia(args.query, args.orientation, args.limit))
            elif src == "nasa":
                all_results.extend(search_nasa(args.query, args.limit))
            elif src == "archive":
                all_results.extend(search_archive(args.query, args.limit))
            elif src == "youtube":
                all_results.extend(search_youtube(args.query, args.limit, stock_mode=False))
            elif src == "youtube_stock":
                all_results.extend(search_youtube(args.query, args.limit, stock_mode=True))
            else:
                warnings.append(f"Unknown source ignored: {src}")
        except Exception as exc:
            errors.append(f"{src}: {exc}")

    output = {
        "query": args.query,
        "type": args.type,
        "orientation": args.orientation,
        "sources_used": sources,
        "count": len(all_results),
        "warnings": warnings,
        "errors": errors,
        "results": all_results,
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))


# ---------------------------------------------------------------------------
# Download & Trim
# ---------------------------------------------------------------------------
def resolve_nasa_asset(collection_url: str) -> str:
    urls = http_get_json(collection_url)
    if not isinstance(urls, list):
        raise RuntimeError("Unexpected NASA collection.json format")
    for pattern in ("~medium.mp4", "~orig.mp4", ".mp4", "~large.jpg", "~orig.jpg", ".jpg"):
        for u in urls:
            if isinstance(u, str) and u.lower().endswith(pattern):
                return u
    raise RuntimeError("No downloadable mp4/jpg found in NASA asset collection")


def download_direct(url: str, out_path: Path, start: Optional[str], end: Optional[str]) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(sanitize_url(url), headers={"User-Agent": USER_AGENT})
    tmp_path = out_path.with_suffix(out_path.suffix + ".part") if (start or end) else out_path
    with urllib.request.urlopen(req, timeout=120) as resp, open(tmp_path, "wb") as f:
        shutil.copyfileobj(resp, f)

    if start or end:
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            shutil.move(str(tmp_path), str(out_path))
            return out_path
        cmd = [ffmpeg, "-y"]
        if start:
            cmd.extend(["-ss", start])
        cmd.extend(["-i", str(tmp_path)])
        if end:
            cmd.extend(["-to", end])
        cmd.extend(["-c:v", "libx264", "-c:a", "aac", "-movflags", "+faststart", str(out_path)])
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        tmp_path.unlink(missing_ok=True)
        if proc.returncode != 0:
            raise RuntimeError(f"ffmpeg trim failed: {proc.stderr[-300:]}")
    return out_path


def download_with_ytdlp(
    url: str,
    out_path: Path,
    start: Optional[str],
    end: Optional[str],
    max_height: int,
) -> Path:
    yt_dlp = shutil.which("yt-dlp")
    if not yt_dlp:
        raise RuntimeError("yt-dlp not found in PATH")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    stem_target = str(out_path.with_suffix("")) + ".%(ext)s"
    fmt = f"bv*[height<={max_height}][ext=mp4]+ba[ext=m4a]/b[height<={max_height}][ext=mp4]/bv*[height<={max_height}]+ba/b"
    cmd = [
        yt_dlp,
        "--no-warnings",
        "--no-playlist",
        "-f", fmt,
        "--merge-output-format", "mp4",
        "-o", stem_target,
    ]
    if start or end:
        s = start or "0"
        e = end or "inf"
        cmd.extend(["--download-sections", f"*{s}-{e}", "--force-keyframes-at-cuts"])
    cmd.append(url)

    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr[-500:] or "yt-dlp download failed")

    final_mp4 = out_path.with_suffix(".mp4")
    if final_mp4.exists():
        return final_mp4
    matches = list(out_path.parent.glob(out_path.stem + ".*"))
    if matches:
        return matches[0]
    raise RuntimeError("yt-dlp finished but output file not found")


def cmd_download(args: argparse.Namespace) -> None:
    url = args.url.strip()
    out_path = Path(args.out).expanduser().resolve()

    src = (args.source or "auto").lower()
    if src == "auto":
        if "youtube.com" in url or "youtu.be" in url or "archive.org/details/" in url:
            src = "ytdlp"
        elif "images-assets.nasa.gov" in url and url.endswith("collection.json"):
            src = "nasa"
        else:
            src = "direct"

    if src == "nasa":
        real_url = resolve_nasa_asset(url)
        ext = Path(urllib.parse.urlparse(real_url).path).suffix
        if ext and out_path.suffix.lower() != ext.lower():
            out_path = out_path.with_suffix(ext)
        saved = download_direct(real_url, out_path, args.start, args.end)
    elif src in ("youtube", "youtube_stock", "archive", "ytdlp"):
        saved = download_with_ytdlp(url, out_path, args.start, args.end, args.max_height)
    else:
        saved = download_direct(url, out_path, args.start, args.end)

    result = {
        "status": "ok",
        "path": str(saved),
        "size_bytes": saved.stat().st_size if saved.exists() else 0,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


# ---------------------------------------------------------------------------
# Environment Check
# ---------------------------------------------------------------------------
def cmd_check(_args: argparse.Namespace) -> None:
    status = {
        "python": sys.version.split()[0],
        "yt_dlp": shutil.which("yt-dlp"),
        "ffmpeg": shutil.which("ffmpeg"),
        "env_file": str(ENV_FILE),
        "env_file_exists": ENV_FILE.exists(),
        "pexels_api_key_set": bool(os.environ.get("PEXELS_API_KEY")),
        "pixabay_api_key_set": bool(os.environ.get("PIXABAY_API_KEY")),
        "zero_key_sources_ready": ["wikimedia", "nasa", "archive"] + (["youtube", "youtube_stock"] if shutil.which("yt-dlp") else []),
    }
    print(json.dumps(status, ensure_ascii=False, indent=2))


def main() -> None:
    load_env_file()
    parser = argparse.ArgumentParser(description="Multi-source B-roll finder & downloader")
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser("check", help="Check installed tools and API keys")
    p_check.set_defaults(func=cmd_check)

    p_search = sub.add_parser("search", help="Search B-roll across stock, clip, or science sources")
    p_search.add_argument("--type", choices=["stock", "clip", "science", "all"], default="all")
    p_search.add_argument("--query", required=True, help="Search query (English works best for stock/science)")
    p_search.add_argument("--orientation", choices=["landscape", "portrait", "any"], default="any")
    p_search.add_argument("--limit", type=int, default=5, help="Max results per source")
    p_search.add_argument("--sources", help="Optional comma-separated source override")
    p_search.set_defaults(func=cmd_search)

    p_dl = sub.add_parser("download", help="Download (and optionally trim) a selected B-roll asset")
    p_dl.add_argument("--url", required=True, help="Download URL or webpage URL")
    p_dl.add_argument("--out", required=True, help="Output file path")
    p_dl.add_argument("--source", default="auto", help="auto|direct|youtube|nasa|archive|ytdlp")
    p_dl.add_argument("--start", help="Optional start time, e.g. 00:00:15 or 15")
    p_dl.add_argument("--end", help="Optional end time, e.g. 00:00:25 or 25")
    p_dl.add_argument("--max-height", type=int, default=1080, help="Max video height for yt-dlp")
    p_dl.set_defaults(func=cmd_download)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
