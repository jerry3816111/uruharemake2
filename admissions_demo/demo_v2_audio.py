"""Remix the original 99-second cut without replacing or reading its old audio."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import re
import subprocess

from PIL import Image, ImageDraw, ImageFont


@dataclass(frozen=True)
class Cue:
    start: float
    end: float
    action: str
    line: str
    voice: str = 'zh-TW-HsiaoChenNeural'
    rate: str = '-15%'


JP = 'ja-JP-NanamiNeural'
CUES = (
    Cue(.38, 5.55, '出現「腦袋停不下來」的例子', '「腦袋停不下來。」你會怎麼回？'),
    Cue(5.76, 10.90, '畫面並列「建議」和「傾聽」', '對方想要方法，還是想有人聽？'),
    Cue(11.28, 16.10, '流程圖走到「封存預測」', '先選怎麼回，再把預測存起來。'),
    Cue(16.45, 21.96, '流程圖走到「收到下一句」', '等對方開口，再對照剛才的預測。'),
    Cue(22.92, 27.80, '並排卡片：左側記憶', '左邊的記憶，是判斷的線索。'),
    Cue(28.38, 33.80, '並排卡片：右側預測', '右邊的預測，要等下一句驗證。'),
    Cue(34.24, 38.83, '送出含糊的第一句', '我送出第一句，沒說我想要什麼。'),
    Cue(39.03, 44.72, '日文先問，不直接給建議', 'いや、寝てないのか、考え事で止まんないのか、まずそこだけどっち？', JP, '+0%'),
    Cue(44.73, 46.22, '右側亮出封存預測', '預測鎖定。'),
    Cue(46.40, 50.51, '送出使用者的下一句', '我說，現在只想有人聽。'),
    Cue(50.72, 55.98, '第二輪支持先提問，日文改成傾聽', 'うん。今は方法出さないから、そのまま話して。そのくらいでいいだろ。', JP, '+26%'),
    Cue(57.00, 60.29, '輸入熱可可偏好', '先記下：我喜歡熱可可。'),
    Cue(60.53, 62.69, '角色確認記下偏好', 'ん、その好みは覚えとく。', JP, '+0%'),
    Cue(62.75, 65.65, '圖上出現熱可可節點', '圖上多了一筆記憶。'),
    Cue(65.98, 71.37, '送出飲料偏好更正', '我改口：現在喜歡路易波士茶。'),
    Cue(71.75, 75.27, '畫面標明剪去部分等待', '這一輪實際等了快十九秒。'),
    Cue(75.54, 78.61, '日文確認接受更正', 'ん、訂正の内容はそのまま覚えとく。', JP, '+0%'),
    Cue(78.67, 80.66, '新節點接回舊值，舊值留為歷史', '舊的留在歷史裡。'),
    Cue(80.92, 85.00, '英語提問，沒有提供茶名', '我改用英文問，沒說是哪種茶。'),
    Cue(85.26, 90.87, '讀回同一筆新偏好，角色用日文回答', '今の飲み物の好みはルイボスティー。前のじゃなくて、今の方ね。', JP, '+0%'),
    Cue(91.08, 93.04, '畫面核對新記憶 ID', '是同一筆記憶。'),
    Cue(93.30, 98.85, '成果總結卡', '記憶能改，預測能核對。不是預知真人。'),
)
TITLE = 'UruhaBrain｜記憶與意圖預測'
FONTS = (Path('/System/Library/Fonts/Hiragino Sans GB.ttc'),)


def run(*args, capture=False):
    return subprocess.run([str(arg) for arg in args], text=True, check=True, capture_output=capture)


def duration(path):
    return float(run('ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                     path, capture=True).stdout)


def ffmpeg(*args):
    run('ffmpeg', '-hide_banner', '-nostdin', '-loglevel', 'error', '-n', *args)


def speak(index, cue, work, edge):
    key = sha256(f'{cue.voice}:{cue.rate}:{cue.line}'.encode()).hexdigest()[:10]
    mp3, wav = work / f'{index:02d}-{key}.mp3', work / f'{index:02d}-{key}.wav'
    if not mp3.exists():
        run(edge, '--rate=' + cue.rate, '--voice', cue.voice,
            '--text', cue.line, '--write-media', mp3)
    if not wav.exists():
        # Remove trailing padding (kept by Edge beyond the last phoneme).
        # Reverse only for trimming, so natural inter-word pauses are untouched.
        ffmpeg('-i', mp3, '-af',
               'areverse,silenceremove=start_periods=1:start_duration=0.012:start_threshold=-48dB,areverse,'
               'silenceremove=start_periods=1:start_duration=0.012:start_threshold=-48dB,afade=d=0.012',
               '-ar', 48000, '-ac', 1, wav)
    measured = duration(wav)
    return wav, measured


def measure_level(path, length):
    p = subprocess.run(
        ['ffmpeg', '-hide_banner', '-nostdin', '-i', str(path), '-t', str(length),
         '-af', 'volumedetect', '-f', 'null', '-'], text=True, capture_output=True, check=True)
    return float(re.search(r'mean_volume: ([\-\d.]+) dB', p.stderr)[1])


def mix(work, takes, length, music, short=False, name='full'):
    audio = work / (name + '-mix.wav')
    args, filters, labels = [], [], []
    for wav, take_dur, cue in takes:
        if short and not 56 <= cue.start < 91:
            continue
        start = cue.start - 54 if short else cue.start
        if cue.end - cue.start + .015 < take_dur or start + take_dur > length:
            raise ValueError(f'Audio overruns cue: {take_dur:.3f}s at {cue.start:.2f}s ({cue.line})')
        i = len(labels)
        args.extend(['-i', wav])
        gain = (-20.0 if cue.voice == JP else -18.0) - measure_level(wav, take_dur)
        labels.append(f'[s{i}]')
        filters.append(f'[{i}:a]pan=stereo|c0=c0|c1=c0,'
                       f'volume={gain:.2f}dB,alimiter=limit=0.80:level=false:latency=true,'
                       f'adelay={round(1000 * start)}:all=1{labels[-1]}')
    if music:
        i = len(labels)
        args.extend(['-i', music])
        # Target -37.17 dB RMS versus the -18 dB narrated takes:
        # -19.17 dB is 11% amplitude; normalize before applying fades.
        gain = -37.17 - measure_level(music, length)
        labels.append('[bed]')
        filters.append(f'[{i}:a]atrim=duration={length},aformat=sample_rates=48000:channel_layouts=stereo,'
                       f'volume={gain:.3f}dB,afade=t=in:d=2,afade=t=out:st={length-2}:d=2[bed]')
    filters.append(''.join(labels) + f'amix=inputs={len(labels)}:normalize=0:dropout_transition=0,'
                   f'apad,atrim=duration={length},alimiter=limit=0.92:level=false:latency=true[a]')
    ffmpeg(*args, '-filter_complex', ';'.join(filters), '-map', '[a]', audio)
    return audio


def title_card(work):
    title = work / 'title.png'
    font_path = next(path for path in FONTS if path.exists())
    im = Image.new('RGB', (1920, 1080), '#111729')
    d = ImageDraw.Draw(im)
    for y in range(24, 1080, 32):
        for x in range(24, 1920, 32):
            d.point((x, y), '#49516b')
    d.rounded_rectangle((180, 255, 1740, 825), radius=40, fill='#1a2239', outline='#52597d', width=3)
    d.rounded_rectangle((899, 373, 1021, 380), radius=3, fill='#a995ed')
    for y, size, color, value in (
        (464, 79, '#f6f2ff', TITLE),
        (599, 43, '#a5e4cf', '偏好寫入  →  更正留痕  →  跨語言取回'),
        (717, 30, '#c3cde7', '本機實作精華  ·  原片 00:56–01:31'),
    ):
        d.text((960, y), value, font=ImageFont.truetype(str(font_path), size), fill=color, anchor='mt')
    im.save(title)
    return title


def tc(sec):
    return f'{int(sec)//60:02d}:{sec%60:05.2f}'


def docs(dest, takes, music):
    rows = ['# UruhaBrain｜99 秒新版逐句腳本', '',
            '每列時間對應實際聲音。日文是原片畫面台詞的標準合成配音，並非真人原聲。',
            '原片中文旁白是 macOS Meijia；Edge TTS 無同款，採台灣華語 HsiaoChen（−15%）。',
            '精華為精確 2 秒標題卡 + 原片 00:56–01:31 共 35 秒；主要展示記憶，不是完整預測案例。', '',
            '| 時間 | 畫面動作 | 旁白／角色 |', '|---|---|---|']
    for _, measured, cue in takes:
        rows.append(f'| {tc(cue.start)}–{tc(cue.start + measured)} | {cue.action} | '
                    f'{"（日文補配）" if cue.voice == JP else ""}{cue.line} |')
    rows.extend(['', f'配樂：{"見音樂授權紀錄" if music else "未混入（尚無可取得的合法來源檔）"}。', ''])
    with (dest / '旁白完整腳本.md').open('x') as f:
        f.write('\n'.join(rows))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--work', type=Path, required=True)
    p.add_argument('--edge', type=Path, required=True)
    p.add_argument('--music', type=Path)
    p.add_argument('--synth-only', action='store_true')
    args = p.parse_args()
    args.work.mkdir(exist_ok=True)
    args.output.mkdir(exist_ok=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda x: speak(*x, args.work, args.edge), enumerate(CUES)))
    takes = [(wav, d, cue) for (wav, d), cue in zip(results, CUES)]
    for _, d, c in takes:
        print(f'{c.start:6.2f} +{d:4.2f} / {c.end-c.start:4.2f}  {c.line}', flush=True)
    if args.synth_only:
        return
    v_len = float(run('ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                      'stream=duration', '-of', 'csv=p=0', args.source, capture=True).stdout)
    full = mix(args.work, takes, v_len, args.music)
    short = mix(args.work, takes, 37, args.music, short=True, name='short')
    ffmpeg('-i', args.source, '-i', full, '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'copy', '-c:a', 'aac',
           '-b:a', '192k', '-movflags', '+faststart', '-map_metadata', '-1', '-map_chapters', '-1',
           args.output / 'UruhaBrain_99秒_完整新版.mp4')
    ffmpeg('-loop', '1', '-framerate', '24', '-i', title_card(args.work),
           '-ss', '56', '-i', args.source, '-i', short,
           '-filter_complex', '[0:v]trim=duration=2,setpts=PTS-STARTPTS,setsar=1[t];'
                              '[1:v]trim=duration=35,setpts=PTS-STARTPTS,fps=24,setsar=1[v];'
                              '[t][v]concat=n=2:v=1:a=0,fps=24,trim=end_frame=888[out]',
           '-map', '[out]', '-map', '2:a:0', '-c:v', 'libx264', '-crf', '18', '-preset', 'fast',
           '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart',
           '-map_metadata', '-1', '-map_chapters', '-1', args.output / 'UruhaBrain_37秒_精華.mp4')
    docs(args.output, takes, args.music)


if __name__ == '__main__':
    main()
