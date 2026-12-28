#!/usr/bin/env python3
"""Local visual rhythm audit. Pixel candidates and reviewed events stay separate."""
import argparse
import csv
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np
from scipy.signal import find_peaks


def decode(path):
    """Use presentation timestamps, including for variable frame rate footage."""
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_frames",
        "-show_entries", "frame=best_effort_timestamp_time,duration_time,width,height",
        "-of", "json", str(path)])
    frames = json.loads(raw)["frames"]
    if not frames:
        raise ValueError("没有可解码的视频帧")
    t = np.array([float(row["best_effort_timestamp_time"]) for row in frames])
    t -= t[0]
    if not np.all(np.isfinite(t)) or np.any(np.diff(t) <= 0):
        raise ValueError("显示时间戳缺失或非递增，请先检查源文件")
    dt = float(np.median(np.diff(t))) if len(t) > 1 else 1 / 30
    last = float(frames[-1].get("duration_time", 0)) or dt
    duration = float(t[-1] + last)
    width, height = (320, 180) if frames[0]["width"] >= frames[0]["height"] else (180, 320)
    cmd = ["ffmpeg", "-v", "error", "-xerror", "-threads", "3", "-i", str(path),
           "-map", "0:v:0", "-an", "-filter_threads", "1", "-vf",
           f"scale={width}:{height}:flags=fast_bilinear", "-fps_mode", "passthrough",
           "-pix_fmt", "bgr24", "-f", "rawvideo", "-"]
    values = np.zeros((len(t), 3), dtype=np.float32)
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as proc:
        try:
            for i in range(len(t)):
                buf = proc.stdout.read(width * height * 3)
                if len(buf) != width * height * 3:
                    raise ValueError(f"视频解码提前结束，帧号 {i}")
                rgb = np.frombuffer(buf, np.uint8).reshape(height, width, 3)
                gray = cv2.cvtColor(cv2.resize(rgb, (width//2, height//2)), cv2.COLOR_BGR2GRAY)
                if i:
                    diff = cv2.absdiff(gray, prev)
                    h, w = gray.shape
                    y = int(.84 * h)
                    values[i] = (cv2.mean(diff[:y])[0],
                                 cv2.mean(diff[y:, int(.17*w):int(.83*w)])[0],
                                 np.count_nonzero(diff > 24) / diff.size)
                prev = gray
            if proc.stdout.read(1) or proc.wait():
                raise ValueError("时间戳与帧数不符，或 FFmpeg 失败")
        finally:
            if proc.poll() is None:
                proc.kill()
    return t, duration, values


def detect(t, values):
    main, bottom, area = values.T
    dt = np.median(np.diff(t)) if len(t) > 1 else 1/30

    # Recover integer fps before rounding half-frame distances on CFR exports.
    fps = 1 / dt
    if abs(fps - round(fps)) < .005:
        fps = round(fps)

    def pick(score, threshold, seconds):
        distance = max(1, round(seconds * fps))
        return find_peaks(score, height=threshold, distance=distance)[0]

    return {
        "主区": pick(main * (area > .045), 5, .55),
        "大幅": pick(main * (area > .27), 26, .35),
        "底区": pick((bottom - 1.6 * main) * (main < 6), 7, .35),
    }


def reviews(path, duration):
    if not path:
        return []
    events = []
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            at = float(row["time"])
            level = row["level"]
            action = row["action"].strip()
            cue = float(row["cue"]) if row.get("cue") else None
            if (not 0 <= at < duration or level not in ("L1", "L2", "L3") or not action
                    or (cue is not None and not 0 <= cue < duration)):
                raise ValueError(f"事件表第 {reader.line_num} 行有误")
            events.append((at, level, action, cue))
    return sorted(set(events))


def clock(sec):
    minutes, ms = divmod(round(sec * 1000), 60000)
    return f"{minutes:02}:{ms/1000:06.3f}"


def intervals(times, duration):
    # Merge overlapping dense windows with at least four peaks in two seconds.
    dense = []
    for a, b in zip(times, times[3:]):
        if b - a <= 2:
            if dense and a <= dense[-1][1]:
                dense[-1][1] = b
            else:
                dense.append([a, b])
    edges = [0, *times, duration]
    gaps = sorted(zip(edges, edges[1:]), key=lambda x: x[0]-x[1])
    return gaps, dense


def rate(times, start, end):
    n = sum(1 for t in times if start <= t < end)
    return f"{n} 次，约 {(end-start)/n:.2f} 秒/次" if n else "0 次，间隔无定义"


def report(t, duration, peaks, events, reviewed):
    times = {name: t[idx].tolist() for name, idx in peaks.items()}
    lines = ["# 视觉节奏审片单", "",
             f"时长 {clock(duration)}，共 {len(t)} 帧。时间从首帧起。间隔按区间时长除以次数计算。",
             "主区、大幅和底区是独立像素候选，不能相加或直接当作有效事件、字幕换句和真实切镜。", "",
             "| 范围 | 主区 | 大幅 | 底区独立变化 |", "|---|---|---|---|"]
    scopes = [("前 3 秒", 0, min(3, duration)), ("前 15 秒", 0, min(15, duration))]
    if duration > 23:
        scopes.append(("正文", 15, duration-8))
    scopes.append(("全片", 0, duration))
    for name, a, b in scopes:
        lines.append("| " + " | ".join([name] + [rate(v, a, b) for v in times.values()]) + " |")
    lines += ["", "前 15 秒主区候选　" +
              ("、".join(clock(x) for x in times["主区"] if x < 15) or "无"),
              "", "## 视觉停留与密集区间", ""]
    gaps, dense = intervals(times["主区"], duration)
    lines.append(f"最长主区峰间空档（含首尾）　{clock(gaps[0][0])}–{clock(gaps[0][1])}。"
                 "以下按时长列出所有 ≥2 秒空档。底区变化也可能来自手势或界面。")
    for a, b in gaps:
        if b-a < 2:
            break
        n = np.searchsorted(times["底区"], b) - np.searchsorted(times["底区"], a)
        tip = ("重点记录保留原因或重剪" if b-a >= 8 else "复核读表、试听或完整动作"
               if b-a >= 5 else "判断是否需要局部引导" if b-a >= 3 else "确认信息仍在推进")
        lines.append(f"- {clock(a)}–{clock(b)}　{b-a:.2f}s，底区 {n} 次。{tip}。")
    lines += ["", "主区 2 秒内至少 4 个峰的重叠窗口已合并。检查读字时长、按钮定位和多个动作抢焦，作品自身运动可保留。"]
    lines.extend([f"- {clock(a)}–{clock(b)}" for a, b in dense] or ["- 未检测到。"])
    lines += ["", "## 已核对的语义事件", ""]
    if reviewed:
        lines.append("仅按输入表统计。关键词偏移为画面时刻减口播时刻，负值表示画面提前。")
        for name, a, b in scopes:
            all_times = [e[0] for e in events]
            macro = [e[0] for e in events if e[1] == "L3"]
            lines.append(f"- {name}　有效事件 {rate(all_times,a,b)}，其中 L3 {rate(macro,a,b)}。")
        for at, level, action, cue in events:
            offset = f"{at-cue:+.3f}s" if cue is not None else "未标口播"
            lines.append(f"- {clock(at)}　{level}　{action}　{offset}")
    else:
        lines.append("未提供事件表。有效变化、L3、动作名称、音画同步待人工核对。")
    lines += ["", "## 看片后填写", "", "- [ ] 回看前 3 秒和前 15 秒，核对具体动作与观看理由。",
              "- [ ] 逐项确认长停留与密集区的保留理由或改法。",
              "- [ ] 对照原声确认关键词落点、试听完整度与剪接。",
              "- [ ] 480×270（竖屏 270×480）预览，记录按钮、字幕和角标是否可辨。"]
    return "\n".join(lines)+"\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("--out", type=Path, required=True, help="新报告目录")
    parser.add_argument("--events", type=Path, help="已核对的 time,level,action,cue CSV")
    args = parser.parse_args()
    try:
        t, duration, values = decode(args.video.resolve(strict=True))
        peaks = detect(t, values)
        events = reviews(args.events, duration)
        md = report(t, duration, peaks, events, args.events is not None)
        args.out.mkdir(parents=True, exist_ok=False)
        (args.out/"rhythm.md").write_text(md, encoding="utf-8")
        flags = {key: set(indices) for key, indices in peaks.items()}
        with (args.out/"frames.csv").open("w", encoding="utf-8-sig", newline="") as out:
            writer = csv.writer(out)
            writer.writerow(["帧号", "秒", "主区差", "底区差", "变化面积比例", "候选"])
            for i, sec in enumerate(t):
                writer.writerow([i, f"{sec:.6f}", *values[i],
                                 "+".join(k for k, ids in flags.items() if i in ids)])
        print(args.out/"rhythm.md")
    except (OSError, subprocess.CalledProcessError, ValueError, KeyError, TypeError, AttributeError) as err:
        parser.error(str(err))


if __name__ == "__main__":
    main()
