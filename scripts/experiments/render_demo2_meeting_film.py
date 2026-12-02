"""Cut a captioned workbench recording using recorded UI events, not staged frames."""
import argparse
import json
import subprocess
from pathlib import Path


def stamp(seconds):
    ms = round(seconds * 1000)
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def run(src, out, edit=None):
    raw = src / "session.webm"
    report = json.loads((src / "report.json").read_bytes())
    runs, split, starts = report["runs"], report["split"], report["accepted"]
    if report["errors"] or len(runs) != 2 or len(starts) != 2 or split["beforeConfirm"] or not all(
        r["status"] == "completed" and r["allExpectedAnchored"] for r in runs
    ) or not all(s["readonly"] and not s["simulated"] for s in starts):
        raise ValueError("This short film requires two confirmed, completed real read-only tasks")
    ref, = (r for r in runs if len(r["needed"]) == 2)
    if ref["mode"] != "single_controller" or ref["delegated"] != 0:
        raise ValueError("This edit explains a single-controller cross-file task, not another route")
    duration = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                              "-of", "csv=p=0", raw]))
    m = report["marks"]
    # The browser context is closed immediately after the end marker.
    offset = duration - m["end"]
    if abs(offset) > 1.2 and not edit:
        raise ValueError(f"Recording and event clocks drifted by {offset:.2f}s; align visually before editing")
    sections = [
        (.15, m["minutes"] + 4.5, "01   会议纪要", "一份交接纪要要交两份材料。先拆待办，不启动执行。"),
        (m["candidates"] - .35, m["confirm"], "02   候选与原句", "每项都能回看纪要原句。此时还没有创建任务。"),
        (m["confirm"], m["accepted"] + 3.0, "03   确认执行", "点击确认后才受理两个只读任务；每项独立选择执行方式。"),
        (m["settled"] - .30, m["reason"] - .65, "04   查看交付", "中间等待已剪短。两项都已完成，人数以各自运行回执为准。"),
        (m["reason"] - .65, m["end"] - .15, "05   为什么不委派", "参考页用了两份资料，仍是一个工作单元。本次没有派子 Agent。"),
    ]
    if edit:
        cut = json.loads(edit.read_bytes())
        if cut["source"] != src.name or len(cut["intervals"]) != len(sections):
            raise ValueError("Visual alignment must match this recording and all chapters")
        sections = [(a, b, title, line) for (a, b), (_, _, title, line) in zip(cut["intervals"], sections, strict=True)]
    out.mkdir(parents=True, exist_ok=False)
    timeline, captions, filters, clock = [], [], [], 0.0
    for i, (begin, end, title, line) in enumerate(sections):
        if not edit:
            begin, end = max(0, begin + offset), min(duration, end + offset)
        if begin < 0 or end > duration:
            raise ValueError("Edit extends beyond the source video")
        if end <= begin or (i and begin < timeline[-1]["source_end"] - .001):
            raise ValueError("Overlapping or empty screen recording interval")
        captions.append(f"{i+1}\n{stamp(clock)} --> {stamp(clock+end-begin)}\n{title}\n{line}\n")
        filters.append(f"[0:v]trim=start={begin:.4f}:end={end:.4f},setpts=PTS-STARTPTS[v{i}]")
        timeline.append(dict(title=title, source_begin=begin, source_end=end, film_begin=clock))
        clock += end - begin
    (out / "字幕.srt").write_text("\n".join(captions), encoding="utf-8-sig")
    filters.append("".join(f"[v{i}]" for i in range(len(sections))) + f"concat=n={len(sections)}:v=1:a=0,"
        "pad=iw:ih+100:0:0:color=0x172227,subtitles=字幕.srt:force_style='FontName=Microsoft YaHei,"
        "FontSize=8.5,Outline=0,Shadow=0,MarginV=3,PrimaryColour=&H00FFFFFF'[vout]")
    target = "Demo2-纪要到逐项执行.mp4"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-n", "-i", str(raw.resolve()),
                    "-filter_complex", ";".join(filters), "-map", "[vout]", "-an", "-c:v", "libx264",
                    "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", target],
                   cwd=out, check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", target, "-f", "null", "-"], cwd=out, check=True)
    (out / "剪辑记录.json").write_text(json.dumps(dict(source=src.name, source_seconds=duration,
        clock_offset_seconds=offset, alignment="visually inspected source frames" if edit else "browser event times",
        film_seconds_planned=clock, intervals=timeline,
        playback="original speed, waiting cut, silent with burned-in captions"), ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", type=Path)
    parser.add_argument("new_output", type=Path)
    parser.add_argument("--edit", type=Path, help="Source-specific frame-reviewed time ranges")
    args = parser.parse_args()
    run(args.recording, args.new_output, args.edit)
