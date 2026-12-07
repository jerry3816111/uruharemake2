"""Design the explainer and the trace-derived graph overlay for the film."""

from PIL import Image, ImageDraw, ImageFont, ImageOps
from functools import lru_cache
from pathlib import Path

from admissions_demo.render_frames import font as tc_font

W, H = 1920, 1080
BG, PANEL, LINE = '#11172b', '#1c243c', '#414a6b'
TEXT, SOFT, PURPLE, GREEN, WARM = '#f9f6ff', '#b7c5e1', '#debbff', '#a4f2d2', '#ffd0a0'
PALE, INK, SUBTLE = '#f6f1ea', '#22203a', '#554d68'


@lru_cache(maxsize=80)
def jp_font(size, kind):
    path = Path('/System/Library/Fonts') / ('ヒラギノ明朝 ProN.ttc' if kind=='display' else 'ヒラギノ角ゴシック W3.ttc')
    if not path.is_file():
        path = Path('/System/Library/Fonts/Hiragino Sans GB.ttc')
    return ImageFont.truetype(str(path),size,index=1 if kind=='bold' and path.name=='Hiragino Sans GB.ttc' else 0)


class Drawing:
    def __init__(self, image, lang):
        self.im, self.d = image, ImageDraw.Draw(image)
        self.lang = lang

    def f(self, size, kind):
        if self.lang == 1 and kind != 'roman':
            return jp_font(size,kind)
        return tc_font(size, kind)

    def text(self, xy, msg, size, fill=TEXT, kind='regular', anchor=None):
        self.d.text(xy,msg,font=self.f(size,kind),fill=fill,anchor=anchor)

    def para(self, x, y, msg, width, size, fill=TEXT, kind='regular', gap=9):
        f = self.f(size, kind)
        line = ''
        for c in msg:
            if c=='\n' or (line and self.d.textlength(line+c,font=f)>width and c not in '、。！？）」』，：、'):
                self.d.text((x,y),line,font=f,fill=fill)
                line='';y+=size+gap
            if c!='\n': line+=c
        if line:self.d.text((x,y),line,font=f,fill=fill)
        return y+size+gap

    def card(self,box,fill=PANEL,outline=LINE,radius=20):
        self.d.rounded_rectangle(box, radius, fill=fill, outline=outline, width=2)

    def arrow(self,x,y,b,d,color):
        self.d.line((x,y,b,d), fill=color, width=4)
        if abs(b-x)>=abs(d-y):
            self.d.polygon([(b,d),(b-13,d-7),(b-13,d+7)],fill=color)
        else:
            self.d.polygon([(b,d),(b-7,d-13),(b+7,d-13)],fill=color)


def intro_frame(i, cue, lang, avatar):
    image=Image.new('RGB',(W,H),PALE)
    s=Drawing(image,lang)
    s.text((88,48),'UruhaBrain',36,INK,'roman')
    s.text((350,54),('可追查、可修正的個人化對話','根拠をたどり、修正できる個人化対話')[lang],24,SUBTLE,'bold')
    s.text((1832,56),('01 / 解說','01 / 解説')[lang],22,SUBTLE,anchor='ra')
    s.d.line((88,108,1832,108),fill='#dcd2df',width=2)
    s.text((88,152),f'0{i+1}  /  {cue.label[lang]}',25,'#653f8a','bold')
    if i==0:
        s.para(88,228,('同一句話，\n我想聽什麼？','同じひと言に、\n何と答えてほしい？')[lang],1110,94,INK,'display',6)
        s.card((88,476,1220,586),'#ece2f7','#e5d8ef')
        s.text((115,503),('「今晚腦子又停不下來了。」','「今夜も考えが止まらない。」')[lang],46,INK,'bold')
        for left,title,detail,bg in [(88,('給我一個方法','解決策を提案して'),('想先做點什麼。','何かできることから始めたい。'),'#e0eee7'),
                                     (664,('先聽我說','まず話を聞いて'),('現在不想被指導。','今は助言を求めていない。'),'#fdfbfa')]:
            s.card((left,642,left+556,773),bg,'#d9d0e0')
            s.text((left+25,660),title[lang],38,INK,'bold');s.text((left+25,720),detail[lang],25,SUBTLE)
        s.d.line((654,586,654,612,346,612,346,642),fill='#8964ac',width=4)
        s.d.line((654,612,956,612,956,642),fill='#8964ac',width=4)
        s.card((1280,190,1832,886),'#e8ddf5','#dfd1ee',28)
        s.text((1314,215),('案例角色｜本機渲染','人物モデル｜ローカル描画')[lang],23,SUBTLE)
        if avatar:
            pic=ImageOps.contain(avatar,(488,516),Image.Resampling.LANCZOS)
            image.paste(pic,(round(1556-pic.width/2),777-pic.height),pic)
        s.text((1314,808),'一ノ瀬うるは',35,INK,'display')
        s.text((1314,849),('公開人格案例・不代表本人','公開情報に基づく事例・本人ではない')[lang],20,SUBTLE)
    elif i==1:
        s.para(88,231,('怎麼回，\n不是字面就能決定。','どう返すかは、\n言葉だけでは決まらない。')[lang],1450,76,INK,'display',4)
        labels=[(('01 / 當下','01 / いま'),('掌握線索','手がかりを拾う'),('這句話與已知情境','発言と分かっている状況')),
                (('02 / 先留下','02 / 先に残す'),('選擇回應並預測','返し方と見立て'),('下一句出現前記錄','次の発言を見る前に記録')),
                (('03 / 之後','03 / あとで'),('下一句來驗證','次の発言で検証'),('支持、否定，或仍不明','支持、否定、または不明'))]
        for j,(tag,t,d) in enumerate(labels):
            x=88+j*600;s.card((x,554,x+544,794),'#fcfaf7','#d9cce1')
            s.text((x+26,580),tag[lang],27,'#6c4594','bold');s.text((x+26,633),t[lang],39,INK,'bold');s.para(x+26,708,d[lang],493,31,SUBTLE)
            if j<2:s.arrow(x+552,680,x+592,680,'#8d69af')
    else:
        s.para(88,225,('記憶給線索，\n下一句才給驗證。','記憶は手がかり。\n検証するのは次の発言。')[lang],1660,82,INK,'display',4)
        for x,t,d,col in [(88,('記憶：答案怎麼來？','記憶：答えの根拠は？'),('哪筆是真的？哪筆已更正？','どの情報が使われ、何が更新された？'),'#e0eee7'),
                          (970,('預測：接下來怎麼反應？','予測：次にどう反応する？'),('先記錄，再看下一句是否支持。','先に記録し、次の発言で確かめる。'),'#eee4f8')]:
            s.card((x,542,x+862,781),col,'#d9cce1');s.text((x+28,576),t[lang],43,INK,'bold');s.para(x+28,665,d[lang],806,35,SUBTLE)
        s.text((88,824),('接下來：原生 Safari 的同一次五輪實錄','ここから：Safariで行った同じ5ターンの実録')[lang],26,'#674887','bold')
    s.d.line((88,937,1832,937),fill='#dcd2df',width=2)
    s.para(88,963,cue.caption[lang],1470,33,INK,'bold')
    s.text((1832,1031),('合成旁白｜非本人聲音','合成ナレーション｜本人の声ではない')[lang],20,SUBTLE,anchor='ra')
    return image


def strip(cue,lang):
    image=Image.new('RGB',(W,168),BG);s=Drawing(image,lang)
    s.d.rectangle((0,0,W-1,3),fill='#725799')
    s.text((51,16),cue.label[lang],34,PURPLE,'bold')
    s.text((1871,26),('Safari 實錄｜節錄等待','Safari実録｜待ち時間を一部編集')[lang],21,SOFT,anchor='ra')
    s.para(51,70,cue.caption[lang],1818,33,TEXT,gap=9)
    return image


def diagram(kind,lang,ev):
    image=Image.new('RGB',(756,808),BG);s=Drawing(image,lang)
    s.d.line((1,30,1,780),fill=LINE,width=2)
    pred=kind in {'prediction','verified'}
    s.text((39,29),(('下一句預測','次の反応の見立て') if pred else ('記憶節點網','記憶ノードのつながり'))[lang],39,TEXT,'bold')
    s.text((39,87),('依真實流程紀錄重繪｜不是推理動畫','実際の実行記録から再構成｜推論の再現ではない')[lang],21,SOFT)
    old, new = ev['old'][:8],ev['new'][:8]
    def card(y,header,value,sub='',color=GREEN,x=40,w=667):
        s.card((x,y,x+w,y+131),'#232944', '#4f5a77')
        s.text((x+18,y+11),header,21,color,'bold')
        s.para(x+18,y+42,value,w-36,32,TEXT,'bold',4)
        if sub:s.text((x+18,y+100),sub,20,SOFT)
    if pred:
        card(142,('第 1 輪・先封存','第1ターン・先に記録')[lang],('先釐清，不直接給方法','助言せず、まず確認')[lang],ev['pred'][:23],PURPLE)
        s.arrow(367,275,367,312,PURPLE)
        card(313,('預測的範圍','見立ての範囲')[lang],('對方可能明說需求，也可能仍不明確','希望を明示するか、まだ判断できない')[lang],color=PURPLE)
        if kind=='verified':
            s.arrow(367,446,367,484,GREEN);card(487,('第 2 輪・同一個預測 ID','第2ターン・同じ予測 ID')[lang],('支持「先問」；現在只想有人聽','先に確認したことを支持・聞いてほしい')[lang],ev['pred'][:23])
        s.para(42,676,('測到的是先封存、後驗證。沒有預測到下一句的原文。','先に記録し、あとで検証した。次の発言そのものを当てたわけではない。')[lang],667,28,WARM,'bold')
        return image
    new_current=kind in {'update','query','recall','end'}
    card(142,('來源・使用者的偏好陳述','出典・ユーザーの好みの申告')[lang],
         (('第 4 輪：「現在喜歡路易波士茶」','第4ターン：「今はルイボスティーが好き」') if new_current else ('第 3 輪：「我喜歡熱可可」','第3ターン：「ホットココアが好き」'))[lang],
         ('辨識為飲料偏好｜scope: drink','飲み物の好みとして記録｜scope: drink')[lang],PURPLE)
    s.arrow(372,276,372,313,GREEN)
    if not new_current:
        card(315,('目前偏好','現在の好み')[lang],('熱可可','ホットココア')[lang],f'ID: {old}')
        s.para(43,510,('等到下一輪實際更正，才會換掉目前值。','次に実際の訂正が届いてから、現在値を更新する。')[lang],665,28,SOFT)
        return image
    card(315,('目前偏好・新','現在の好み・新')[lang],('路易波士茶','ルイボスティー')[lang],f'ID: {new}',GREEN,39,322)
    card(315,('保留為歷史・舊','履歴として保持・旧')[lang],('熱可可','ホットココア')[lang],f'ID: {old}',WARM,400,307)
    s.arrow(365,385,395,385,WARM)
    s.text((40,465),('新紀錄的「前一個目前值」指向舊 ID','新しい記憶は「前の現在値」の ID を参照')[lang],24,SOFT)
    if kind in {'recall','end'}:
        s.arrow(197,467,197,523,GREEN)
        card(528,('第 5 輪・只沿著目前偏好讀取','第5ターン・現在値だけを読み出す')[lang],('新 ID → 實際日文回覆','新 ID → 実際の日本語の返答')[lang],f'{new}   /   utterance')
        s.para(43,702,('答案沒有讀取舊值。','返答に古い値は使っていない。')[lang],655,27,SOFT)
    else:s.para(42,550,('偏好更新不是預測；它提供下次可以追查的線索。','好みの更新は予測ではない。次に使える根拠を残す操作だ。')[lang],662,29,WARM,'bold')
    return image
