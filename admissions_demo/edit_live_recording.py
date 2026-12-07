"""Initial film edit, using only chronological frames from the real Safari recording."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from PIL import Image, ImageDraw
from admissions_demo.render_frames import font


# In/out of the original recording, onscreen caption, and optional 2× speed.
# The cut from 45.8s to 55.0s only removes waiting, not an input or result.
CUTS = (
    (.7, 4.55, '01｜實際操作', '在本機 Safari 送出一句新輸入，接下來都是同一次測試。', 1),
    (4.55, 7.75, '01｜輸入進入引擎', '不先填答案。畫面上的秒數是本機真的在等。', 1),
    (7.75, 13.65, '01｜先封存，再看下一句', '回覆：「是沒睡，還是一直在想事情？先分清是哪一種。」右下的預測在第二句送出前已鎖定。', 1),
    (18.9, 23.05, '02｜給一個明確的回饋', '我認可它先提問，並說明這次只想有人聽。下一輪尚未完成前，畫面仍保留前輪預測。', 1),
    (23.05, 28.6, '02｜驗證連到原來那一筆', '回覆：「嗯，現在我不給方法，你繼續說。」畫面右側標出第 1 輪的預測收到支持。', 1),
    (29.5, 32.95, '03｜把使用者明說的偏好存入記憶', '我告訴系統：我目前喜歡熱可可。這是一句新的輸入，不是預先載入的答案。', 1),
    (32.95, 38.3, '03｜建立目前偏好', '回覆：「嗯，我記住這個偏好。」第二個節點顯示新記憶：熱可可，並帶來源 ID。', 1),
    (39.65, 45.8, '04｜使用者更正偏好', '我說：我已經不喜歡熱可可了，現在喜歡路易波士茶。', 1),
    (55, 58.75, '04｜等待節錄，未改變順序', '剪去一段等待；實際更正輪用時 18.70 秒，畫面秒數保留原值。', 1),
    (58.75, 63.15, '04｜新值生效，舊值留在歷史', '回覆：「嗯，我會記住這次更正。」熱可可沒有被刪掉，而是退為歷史。', 1),
    (63.35, 67.6, '05｜問句不包含答案', '我只問「我現在喜歡什麼飲料？」沒有在這句話再提任何品項。', 1),
    (67.6, 74, '05｜回覆使用了更正後的同一筆記憶', '回覆：「你現在喜歡路易波士茶。是新的偏好，不是舊的。」左側能核對到上一輪的新記憶 ID。', 1),
    (74, 80.3, '這次實作到哪裡？', '能在特定情境先封存對話預測、用下一句驗證，也能保留並更正偏好。還不是任意預知人的行為。', 1),
)


def call(args):
    subprocess.run(args, check=True, timeout=120)


def film(raw: Path, out: Path):
    if out.exists():
        raise ValueError('請指定新的影片路徑')
    with tempfile.TemporaryDirectory(prefix='uruha-edit-') as tmp:
        work = Path(tmp)
        for i, (begin, end, title, note, speed) in enumerate(CUTS):
            caption = Image.new('RGB', (1920, 148), '#151b31')
            d = ImageDraw.Draw(caption)
            d.rectangle((0, 0, 1919, 3), fill='#675284')
            d.text((48, 17), title, font=font(34, 'bold'), fill='#e7c9ff')
            d.text((48, 69), note, font=font(29, 'regular'), fill='#f1f3ff')
            d.text((1870, 28), '原生 Safari 實錄 · 等待有剪節', font=font(20, 'regular'), fill='#b3c0dc', anchor='ra')
            overlay = work / f'{i}.png'
            caption.save(overlay)
            filtergraph = (f'[0:v]fps=24,setpts=PTS/{speed},scale=1656:932:flags=lanczos,setsar=1,'
                           'pad=1920:1080:132:0:color=0x0e1526[stage];[stage][1:v]overlay=0:932')
            call(['ffmpeg','-v','error','-ss',str(begin),'-t',str(end-begin),'-i',str(raw),'-i',str(overlay),
                  '-filter_complex',filtergraph,'-an','-c:v','libx264','-pix_fmt','yuv420p','-preset','veryfast',
                  '-crf','18', '-t',f'{(end-begin)/speed:.6f}',str(work / f'cut{i}.mp4')])
        index = work / 'files.txt'
        index.write_text('\n'.join(f'file cut{i}.mp4' for i in range(len(CUTS)))+'\n',encoding='utf-8')
        call(['ffmpeg','-v','error','-f','concat','-safe','1','-i',str(index),'-c','copy','-movflags','+faststart',str(out)])


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('original',type=Path)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    film(args.original.resolve(strict=True),args.output.resolve())
