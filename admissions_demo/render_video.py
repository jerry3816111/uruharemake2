#!/usr/bin/env python3
"""Assemble the UruhaBrain admissions replay into an offline, narrated video.

This is a presentation renderer. It does not invoke UruhaBrain, stage a live
chat, read experiment data, or take screenshots. The six supplied captures
must already represent the replay and experimental evidence truthfully.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unicodedata
import wave

from PIL import Image, ImageDraw, ImageFont


WIDTH, HEIGHT, FPS, SAMPLE_RATE = 1920, 1080, 30, 48000
CHAPTERS = (
    (
        "同一句話，兩種回應",
        "同一句「今晚腦子又停不下來了」，有時是想要一個方法，有時只是想有人聽。"
        "我的專題想問，電腦能不能根據情境做不同的回應，猜錯後還能改正？",
    ),
    (
        "過去：使用者確認的經驗",
        "這是先前在本機瀏覽器完成的實測回放。"
        "使用者先說，下次聽到這樣的話，請給我方法，接著明確確認。"
        "這筆已確認的經驗被保留，和系統自己猜的需求分開。",
    ),
    (
        "當下：依據經驗選擇回應",
        "現在，他又說，今晚腦子停不下來。"
        "系統找到那段已確認的經驗，所以先給方法：把腦中在想的事寫下來，再離開五分鐘。"
        "這不是知道他的心理，而是根據當時能看到的證據做選擇。",
    ),
    (
        "更正：從給方法改成傾聽",
        "但使用者說，這次不要方法，只要聽我說。"
        "系統承認理解錯了，改成傾聽。圖上可以核對，先前的選擇怎樣被後續證據推翻，最後改成了哪一種回應。",
    ),
    (
        "比較：三百題的局部優勢",
        "我也把其中一個分析部件拆開驗證。"
        "讓同一個模型作答三百道公開題，判斷對話裡的一句話到底指的是什麼。"
        "一般分析答對一百五十八題；明確分析指涉對象和上下文證據，答對兩百零六題。"
        "增加十六個百分點，但這不是整套系統的勝率。",
    ),
    (
        "界線：原型做到了什麼",
        "長對話的五個測試點，系統與看完整紀錄的模型都通過四個，而且系統較慢。"
        "現在能展示的是可追溯、能更正的對話原型。"
        "下一步，才是用公平對照檢查它能否更準確預測真人，或讓人更有被理解的感覺。",
    ),
)


def external(name: str) -> str:
    tool = shutil.which(name)
    if not tool:
        raise ValueError(f"找不到必要程式：{name}")
    return tool


def run(argv: list[str], *, capture: bool = False) -> str:
    proc = subprocess.run(argv, text=True, check=False, capture_output=True, timeout=180)
    if proc.returncode:
        raise ValueError(f"{Path(argv[0]).name} 失敗（{proc.returncode}）：{proc.stderr.strip()[-1200:]}")
    return proc.stdout if capture else ""


def read_chapters(script: Path | None) -> list[tuple[str, str]]:
    if script is None:
        return list(CHAPTERS)
    data = json.loads(script.read_text(encoding="utf-8"))
    if not isinstance(data, list) or len(data) != len(CHAPTERS):
        raise ValueError("旁白 JSON 必須包含恰好六個章節。")
    chapters = []
    for section in data:
        if not isinstance(section, dict) or set(section) != {"title", "text"}:
            raise ValueError("每個旁白章節需有 title 與 text。")
        title, text = section["title"], section["text"]
        if (
            not isinstance(title, str) or not isinstance(text, str)
            or not title.strip() or len(title) > 100 or not text.strip() or len(text) > 800
            or any(c in title for c in "\r\n") or "\x00" in text or "[[" in text or "<" in text
        ):
            raise ValueError("旁白章節文字不合法。")
        chapters.append((title.strip(), text.strip()))
    return chapters


def select_media(directory: Path, index: int) -> Path:
    choices = [directory / f"{index:02d}{suffix}" for suffix in (".mp4", ".png")]
    for media in choices:
        if media.is_file() and media.stat().st_size:
            return media
    raise ValueError(f"缺少第 {index} 章畫面：{choices[0].name} 或 {choices[1].name}")


def phrases(text: str) -> list[str]:
    # Keep closing punctuation together; explicit line breaks are also cues.
    ends = r"(?<=[。！？；])(?=[^」』”’。！？；])|\n+"
    return [part.strip() for part in re.split(ends, text) if part.strip()]


def subtitle_wrap(line: str) -> str:
    rows, row, units = [], [], 0
    for char in line:
        width = 2 if unicodedata.east_asian_width(char) in "FW" else 1
        if row and units + width > 50 and char not in "、，。！？；：」』,:":
            rows.append("".join(row).strip())
            row, units = [], 0
        row.append(char)
        units += width
    if row:
        rows.append("".join(row).strip())
    return "\n".join(rows)


def srt_time(t: float) -> str:
    seconds, ms = divmod(round(t * 1000), 1000)
    minutes, sec = divmod(seconds, 60)
    hours, minute = divmod(minutes, 60)
    return f"{hours:02d}:{minute:02d}:{sec:02d},{ms:03d}"


def metadata_escape(value: str) -> str:
    return re.sub(r"([\\=;#])", r"\\\1", value)


def predict_duration(probe: str, media: Path) -> float:
    seconds = float(run([probe, "-v", "error", "-protocol_whitelist", "file", "-show_entries", "format=duration", "-of", "csv=p=0", str(media)], capture=True).strip())
    if not math.isfinite(seconds) or not 0 < seconds <= 300:
        raise ValueError(f"畫面片段長度不合法：{media.name}")
    return seconds


def prepare_story_frames(temp, directory, asset, chapter, cues, frame_count, captions):
    """Make concat input from progressive PNGs and optional visible captions."""
    choose = {cue: directory / f'{chapter:02d}-step-{cue}.png' for cue in range(2, len(cues) + 1)}
    choose = {cue: path for cue, path in choose.items() if path.is_file()}
    if not choose and not captions:
        return None
    fonts = sorted(Path('/System/Library/AssetsV2/com_apple_MobileAsset_Font7').glob('*.asset/AssetData/PingFang.ttc'))
    font = ImageFont.truetype(str(fonts[0]), 34, index=2) if fonts else ImageFont.truetype('/System/Library/Fonts/STHeiti Medium.ttc', 34)
    starts = {0, frame_count}
    if captions:
        starts.update(round(t * FPS) for begin, end, _ in cues for t in (begin, end))
    starts.update(round(cues[cue - 1][0] * FPS) for cue in choose)
    starts = sorted(starts)
    listing = ['ffconcat version 1.0']
    for index, (start, end) in enumerate(zip(starts, starts[1:])):
        source = next((path for cue, path in sorted(choose.items())
                       if start < round(cues[cue - 1][0] * FPS)), asset)
        with Image.open(source) as raw:
            if raw.size != (WIDTH, HEIGHT):
                raise ValueError(f'逐步顯示／固定字幕需要 {WIDTH}×{HEIGHT} 的畫面：{source.name}')
            img = raw.convert('RGB')
        if captions:
            label = next((label for begin, finish, label in cues
                          if round(begin * FPS) <= start < round(finish * FPS)), '')
            if label:
                draw = ImageDraw.Draw(img)
                box = draw.multiline_textbbox((0, 0), label, font=font, spacing=3, align='center')
                width, height = box[2] - box[0], box[3] - box[1]
                x = (WIDTH - width) // 2
                top = HEIGHT - height - 25
                draw.rounded_rectangle((x-23, top-7, x+width+23, HEIGHT-14), 12, fill='#141224')
                draw.multiline_text((x-box[0], top-box[1]), label, fill='#fffbf7', font=font, align='center', spacing=3)
        frame = f'reveal-{chapter:02d}-{index:02d}.png'
        img.save(temp / frame)
        listing += [f'file {frame}', 'option framerate 30', f'duration {(end-start)/FPS:.9f}']
    listing += [f'file {frame}', 'option framerate 30']
    path = temp / f'reveal-{chapter:02d}.txt'
    path.write_text('\n'.join(listing) + '\n', encoding='utf-8')
    return path


def assemble(frames: Path, output: Path, script: Path | None, voice: str, rate: int, overwrite: bool, captions: bool = False) -> None:
    if output.suffix.lower() != ".mp4":
        raise ValueError("--output 需為 .mp4 檔案。")
    say, ffmpeg, probe = (external(n) for n in ("say", "ffmpeg", "ffprobe"))
    chapters = read_chapters(script)
    clips = [select_media(frames, i) for i in range(1, len(chapters) + 1)]
    subtitles = output.with_suffix(".srt")
    if not overwrite and (output.exists() or subtitles.exists()):
        raise ValueError("輸出檔或字幕已存在。請另選檔名；確定要覆蓋時才用 --overwrite。")
    output.parent.mkdir(parents=True, exist_ok=True)
    # Use a private directory on the destination volume for atomic delivery.
    with tempfile.TemporaryDirectory(prefix=".uruha-render-", dir=output.parent) as temp_dir:
        temp = Path(temp_dir)
        audio_path = temp / "narration.wav"
        lists, srt, metadata = [], [], [
            ";FFMETADATA1", "title=UruhaBrain：可追溯、可修正的個人化對話系統",
            "comment=研究成果展示｜既有實測證據回放｜合成旁白（臺灣華語）",
        ]
        samples_total = 0
        with wave.open(str(audio_path), "wb") as audio:
            audio.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))

            def silence(samples: int) -> None:
                audio.writeframes(b"\0" * (samples * 2))

            for i, ((title, text), asset) in enumerate(zip(chapters, clips), start=1):
                sample_mark = SAMPLE_RATE // 2
                cues = []
                silence(sample_mark)
                for j, phrase in enumerate(phrases(text), start=1):
                    voice_file = temp / f"voice-{i}-{j}.aiff"
                    wav = voice_file.with_suffix(".wav")
                    # '-f' avoids accidentally interpreting the narration as options.
                    phrase_file = voice_file.with_suffix(".txt")
                    phrase_file.write_text(phrase, encoding="utf-8")
                    run([say, "-v", voice, "-r", str(rate), "-f", str(phrase_file), "-o", str(voice_file)])
                    run([ffmpeg, "-v", "error", "-i", str(voice_file), "-ac", "1", "-ar", str(SAMPLE_RATE), "-c:a", "pcm_s16le", str(wav)])
                    with wave.open(str(wav), "rb") as speech:
                        samples = speech.getnframes()
                        if samples <= 0:
                            raise ValueError(f"合成旁白未產生音訊：第 {i} 章第 {j} 句")
                        audio.writeframes(speech.readframes(samples))
                    t0 = (samples_total + sample_mark) / SAMPLE_RATE
                    sample_mark += samples
                    t1 = (samples_total + sample_mark) / SAMPLE_RATE
                    label = subtitle_wrap(phrase)
                    srt.append(f"{len(srt) + 1}\n{srt_time(t0)} --> {srt_time(t1)}\n{label}\n")
                    cues.append((t0 - samples_total / SAMPLE_RATE, t1 - samples_total / SAMPLE_RATE, label))
                    interval = round(SAMPLE_RATE * 0.06)
                    silence(interval)
                    sample_mark += interval
                samples_per_frame = SAMPLE_RATE // FPS
                if asset.suffix == ".mp4":
                    sample_mark_with_hold = max(sample_mark + round(1.2 * SAMPLE_RATE), math.ceil(predict_duration(probe, asset) * SAMPLE_RATE))
                else:
                    sample_mark_with_hold = sample_mark + round(1.2 * SAMPLE_RATE)
                if i == len(chapters):
                    sample_mark_with_hold += SAMPLE_RATE
                frame_count = math.ceil(sample_mark_with_hold / samples_per_frame)
                sample_count = frame_count * samples_per_frame
                seconds = frame_count / FPS
                silence(sample_count - sample_mark)
                metadata.extend((
                    "[CHAPTER]", f"TIMEBASE=1/{SAMPLE_RATE}", f"START={samples_total}",
                    f"END={samples_total + sample_count}", f"title={metadata_escape(title)}",
                ))
                samples_total += sample_count
                filename = f"chapter-{i:02d}.mp4"
                lists.append(f"file {filename}")
                print(f"第 {i} 章：{title} · {seconds:.1f}s", flush=True)
                reveal = (prepare_story_frames(temp, frames, asset, i, cues, frame_count, captions)
                          if asset.suffix == '.png' else None)
                if captions and asset.suffix == '.mp4':
                    raise ValueError('固定字幕輸出使用 PNG 章節，請勿混入 MP4。')
                input_args = (["-f", "concat", "-safe", "0"] if reveal else
                              ["-loop", "1", "-framerate", str(FPS)] if asset.suffix == ".png" else [])
                hold_args = f",tpad=stop_mode=clone:stop_duration={seconds:.6f}" if asset.suffix != ".png" else ""
                run([
                    ffmpeg, "-v", "error", "-protocol_whitelist", "file", *input_args, "-i", str(reveal or asset), "-map", "0:v:0", "-an",
                    "-vf", (f"fps={FPS},scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=decrease:flags=lanczos,"
                            f"pad={WIDTH}:{HEIGHT}:(ow-iw)/2:(oh-ih)/2:color=0x111728,setsar=1{hold_args},"
                            f"fade=t=in:st=0:d=0.20:color=0x111728,fade=t=out:st={seconds - 0.24:.6f}:d=0.20:color=0x111728"),
                    "-frames:v", str(frame_count), "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p",
                    "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", str(temp / filename),
                ])
        video_index = temp / "video.txt"
        video_index.write_text("\n".join(lists) + "\n", encoding="utf-8")
        srt_path = temp / "captions.srt"
        srt_path.write_text("\n".join(srt), encoding="utf-8")
        metadata_path = temp / "chapters.txt"
        metadata_path.write_text("\n".join(metadata) + "\n", encoding="utf-8")
        finished = temp / "video.mp4"
        subtitle_stream = [] if captions else ["-map", "2:s:0", "-c:s", "mov_text", "-metadata:s:s:0", "language=zho", "-metadata:s:s:0", "handler_name=繁體中文字幕"]
        run([
            ffmpeg, "-v", "error", "-f", "concat", "-safe", "1", "-i", str(video_index),
            "-i", str(audio_path), "-f", "srt", "-i", str(srt_path), "-f", "ffmetadata", "-i", str(metadata_path),
            "-map", "0:v:0", "-map", "1:a:0", *subtitle_stream, "-map_metadata", "3", "-map_chapters", "3",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-af", "loudnorm=I=-16:TP=-1.5:LRA=8",
            "-ar", str(SAMPLE_RATE), "-metadata:s:a:0", "language=zho",
            "-movflags", "+faststart", str(finished),
        ])
        if not overwrite and (output.exists() or subtitles.exists()):
            raise ValueError("渲染期間出現同名輸出檔，未覆蓋。")
        finished.replace(output)
        srt_path.replace(subtitles)
        print(f"已完成 1080p 影片及字幕 · {samples_total / SAMPLE_RATE:.1f}s", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frames", type=Path, required=True, help="目錄包含 01.png 到 06.png；也可用 .mp4 片段。")
    parser.add_argument("--output", type=Path, required=True, help="輸出 .mp4；另產生同名 .srt。")
    parser.add_argument("--script", type=Path, help="自訂旁白 JSON：含六組 {title, text}。")
    parser.add_argument("--voice", default="Meijia", help="macOS 語音；預設美佳（zh-TW）。")
    parser.add_argument("--rate", type=int, default=189, choices=range(130, 231), metavar="[130..230]")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--burn-captions", action="store_true", help="將中文字幕直接畫入影片（另保留 SRT）。")
    args = parser.parse_args()
    try:
        assemble(args.frames, args.output, args.script, args.voice, args.rate, args.overwrite, args.burn_captions)
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        parser.exit(1, f"render_video: {exc}\n")


if __name__ == "__main__":
    main()
