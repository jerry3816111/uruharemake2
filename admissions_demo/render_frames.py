"""Make six local 1080p editorial frames from the existing demo evidence.

The recorded dialogue is replayed, not regenerated. The optional avatar is a
separately rendered appearance (PNG), not a distributed VRM or model output.
Requires Pillow and macOS CJK fonts. No networking, browser, or model calls.
"""

from __future__ import annotations

import argparse
import json
import math
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps


ROOT = Path(__file__).resolve().parents[1]
MAC_FONTS = Path("/System/Library/Fonts")
ASSETS = Path("/System/Library/AssetsV2/com_apple_MobileAsset_Font7")
W, H = 1920, 1080
PAPER, WHITE, INK = "#f7f3eb", "#fffdfa", "#26223c"
MUTED, RULE = "#5e5870", "#ded8e5"
VIOLET, PASTEL = "#6443a6", "#eee6fa"
TEAL, TEAL_BG = "#21665e", "#e2f0eb"
AMBER, AMBER_BG = "#892f20", "#fae8db"
DARK, LIGHT = "#26213d", "#f6f0ff"
USER = "今晚腦子又停不下來了。"
REQUEST = "下次我說思緒轉個不停，給我方法。"
REPLY = "最初の一個だけ決めよ。いま頭に浮かんでることをメモして、五分だけそこから離れればいい。"
CORRECTION = "不是，我現在不要方法，只要聽我說。"
REVISED = "あー、そこ読み違えた。方法は出さないから、そのまま話して。"


@lru_cache(maxsize=None)
def font(size: int, kind: str) -> ImageFont.FreeTypeFont:
    if kind == "display":
        return ImageFont.truetype(str(MAC_FONTS / "Supplemental/Songti.ttc"), size, index=2)
    if kind in {"roman", "numeral"}:
        return ImageFont.truetype(str(MAC_FONTS / "Avenir Next.ttc"), size, index=8 if kind == "numeral" else 2)
    if kind == "jp":
        return ImageFont.truetype(str(MAC_FONTS / "STHeiti Light.ttc"), size, index=0)
    candidates = sorted(ASSETS.glob("*.asset/AssetData/PingFang.ttc"))
    if candidates:
        return ImageFont.truetype(str(candidates[0]), size, index=10 if kind == "bold" else 2)
    return ImageFont.truetype(str(MAC_FONTS / ("STHeiti Medium.ttc" if kind == "bold" else "STHeiti Light.ttc")), size, index=0)


class Slide:
    def __init__(self, number: int, slug: str, *, night: bool = False):
        self.image = Image.new("RGB", (W, H), DARK if night else PAPER)
        self.d = ImageDraw.Draw(self.image)
        self.night = night
        self.fore = LIGHT if night else INK
        self.muted = "#d6cae6" if night else MUTED
        self.text(82, 47, "UruhaBrain", 36, "roman", self.fore)
        self.d.rounded_rectangle((321, 60, 330, 69), 3, fill="#a88deb" if night else VIOLET)
        self.text(348, 52, "可追溯的個人化對話系統", 25, "bold", self.fore)
        self.text(1838, 55, "碩士班推甄｜專題展示", 22, "bold", self.muted, anchor="ra")
        self.d.line((82, 110, 1838, 110), fill="#5d5276" if night else RULE, width=2)
        self.text(82, 145, f"{number:02d} / 06", 25, "numeral", "#d7bdff" if night else VIOLET)
        self.text(210, 149, slug, 24, "bold", self.muted)
        for n in range(6):
            self.rrect((1601+n*41, 148, 1631+n*41, 154), "#ba9eea" if n < number else ("#584c71" if night else RULE), radius=3)
        self.d.line((82, 944, 1838, 944), fill="#5d5276" if night else RULE, width=2)

    def text(self, x: float, y: float, text: str, size: int, kind: str = "regular", fill=INK, anchor="la"):
        self.d.text((x, y), text, font=font(size, kind), fill=fill, anchor=anchor)

    def rrect(self, rect, fill, outline=None, radius=25):
        self.d.rounded_rectangle(rect, radius, fill=fill, outline=outline, width=2)

    def width(self, text: str, size: int, kind: str = "regular") -> float:
        return self.d.textlength(text, font=font(size, kind))

    def lines(self, x, y, strings, size, *, kind="regular", fill=INK, step=None):
        for i, line in enumerate(strings):
            self.text(x, y+i*(step or int(size*1.45)), line, size, kind, fill)

    def pill(self, x: int, y: int, label: str, fg=VIOLET, bg=PASTEL, *, size: int = 23):
        self.rrect((x, y, x + self.width(label, size, "bold") + 36, y+size+19), bg, radius=21)
        self.text(x+18, y+7, label, size, "bold", fg)

    def arrow(self, x1: int, y1: int, x2: int, y2: int, color=VIOLET, width=4):
        self.d.line((x1, y1, x2, y2), fill=color, width=width)
        a = math.atan2(y2-y1, x2-x1)
        self.d.polygon([(x2, y2), (x2-16*math.cos(a-.5),y2-16*math.sin(a-.5)),
                        (x2-16*math.cos(a+.5),y2-16*math.sin(a+.5))], fill=color)

    def foot(self, left: str, right: str = "對話與數據均取自既有紀錄"):
        self.text(82, 958, left, 19, "bold", self.muted)
        self.text(1838, 958, right, 19, "regular", self.muted, anchor="ra")

    def avatar(self, portrait: Image.Image | None, *, proof: bool = False):
        x0, y0, x1, y1 = (1304, 194, 1838, 906)
        self.rrect((x0, y0, x1, y1), "#eae0fa" if not self.night else "#3a3053", radius=31)
        orbit = "#d7c7f1" if not self.night else "#59456d"
        self.d.ellipse((x0+38, y0+95, x1-38, y0+556), outline=orbit, width=3)
        self.d.ellipse((x0+72, y0+130, x1-72, y0+520), outline=orbit, width=2)
        self.d.ellipse((x0+55, y0+188, x0+65, y0+198), fill="#9274cd")
        self.d.ellipse((x1-90, y0+445, x1-76, y0+459), fill="#c58a61")
        self.text(x0+27, y0+24, "LOCAL AVATAR", 19, "roman", self.muted)
        self.text(x1-27, y0+24, "VRM / 3D", 19, "roman", self.muted, anchor="ra")

        # Image contains no raw avatar asset. Draw slots separately so a short
        # proof excerpt can never cover the model's face or its disclaimer.
        available_height = 416 if proof else 525
        if portrait is None:
            self.text((x0+x1)/2, y0+111, "U", 252, "numeral", orbit, anchor="ma")
            self.text((x0+x1)/2, y0+370, "尚未加入本機角色畫面", 26, "bold", self.muted, anchor="ma")
        else:
            pic = ImageOps.contain(portrait, (x1-x0-35, available_height), Image.Resampling.LANCZOS)
            self.image.paste(pic, (round((x0+x1-pic.width)/2), y0+55+available_height-pic.height), pic)
        if proof:
            p = ROOT / "analysis/m34_safari_contradiction_revision_graph_2026-08-25.jpeg"
            with Image.open(p) as raw:
                # Clip the graph only, never Safari chrome, tabs or address bar.
                excerpt = raw.crop((165, 63, 1182, 689))
                preview = ImageOps.fit(excerpt, (472, 150), Image.Resampling.LANCZOS, centering=(.52,.63))
            self.image.paste(preview, (x0+31, y1-234))
            self.text(x0+33, y1-79, "原始 Safari 圖截圖節錄", 19, "bold", self.muted)
            self.text(x0+33, y1-49, "角色為展示用，非本人", 18, "regular", self.muted)
        else:
            self.text(x0+30, y1-115, "一ノ瀬うるは", 39, "display", self.fore)
            self.text(x0+32, y1-53, "公開人格案例｜3D 角色不代表本人", 21, "bold", self.muted)


def intro(avatar) -> Slide:
    s = Slide(1, "研究問題")
    s.lines(82, 207, ["同一句話，", "你想聽到哪種回應？"], 86, kind="display", step=105)
    s.rrect((82, 457, 1234, 558), PASTEL)
    s.text(116, 478, f"「{USER}」", 49, "bold")
    # A visibly branching answer, with no unsupported interpretation chosen.
    s.d.line((657, 559, 657, 591, 339, 591, 339, 618), fill=VIOLET, width=4)
    s.arrow(339, 595, 339, 621)
    s.d.line((657, 591, 948, 591, 948, 618), fill=VIOLET, width=4)
    s.arrow(948, 595, 948, 621)
    for x, color, bg, label, detail in [(82, TEAL, TEAL_BG, "給我一個方法", "我想先做點什麼。"),
                                         (685, VIOLET, WHITE, "先聽我說", "我現在不想被指導。")]:
        s.rrect((x, 620, x+549, 767), bg, RULE)
        s.text(x+30, 647, label, 42, "bold", color)
        s.text(x+30, 711, detail, 28, "regular", MUTED)
    s.text(82, 818, "我做的系統會查已確認的經驗，猜錯也能改。", 35, "bold")
    s.avatar(avatar)
    s.foot("展示內容：研究問題、真實對話回放、實驗結果", "旁白為合成語音｜不是角色原聲")
    return s


def context(avatar) -> Slide:
    s = Slide(2, "對話實測｜回放")
    s.lines(82, 207, ["它為什麼先給方法？"], 72, kind="display")
    s.text(85, 318, "使用者先前說過：遇到類似情況，希望系統給方法。", 34, "regular", MUTED)
    s.rrect((84, 418, 1234, 594), WHITE, RULE)
    s.pill(109, 441, "過去 · 已確認")
    s.text(110, 511, f"「{REQUEST}」", 35, "bold")
    s.pill(1025, 511, "沒錯。", TEAL, TEAL_BG)
    s.arrow(659, 595, 659, 642)
    s.rrect((84, 644, 630, 797), PASTEL)
    s.text(113, 665, "這一次 · 相似情境", 25, "bold", VIOLET)
    s.text(113, 720, f"「{USER}」", 32, "bold")
    s.arrow(643, 719, 672, 719)
    s.rrect((685, 644, 1234, 797), TEAL_BG)
    s.text(712, 665, "暫時選擇 · 依據過去的約定", 25, "bold", TEAL)
    s.text(712, 720, "給一個可以做的步驟", 35, "bold")
    s.text(86, 839, "已確認的記憶是線索，不是永遠適用的規則。", 33, "bold")
    s.avatar(avatar)
    s.foot("實測紀錄重播｜非即時生成", "來源：M34｜2026-08-25 本機 Safari 實測")
    return s


def answer(avatar) -> Slide:
    s = Slide(3, "對話實測｜第一次回覆")
    s.text(82, 207, "它真的給了一步可以做的事", 69, "display")
    s.rrect((84, 329, 1234, 454), WHITE, RULE)
    s.text(113, 348, "使用者原話", 22, "bold", VIOLET)
    s.text(113, 384, f"「{USER}」", 37, "bold")
    s.rrect((84, 482, 1234, 791), TEAL_BG, "#cbe1d9")
    s.pill(112, 508, "給方法", "#f5fffb", TEAL)
    s.text(247, 517, "UruhaBrain · 實際日文回覆", 23, "bold", TEAL)
    displayed = ["最初の一個だけ決めよ。", "いま頭に浮かんでることをメモして、", "五分だけそこから離れればいい。"]
    assert "".join(displayed) == REPLY
    s.lines(114, 568, displayed, 39, kind="jp", step=50)
    s.text(114, 740, "譯：先決定一件事。把腦中的想法記下來，暫時離開五分鐘。", 28, "bold", TEAL)
    s.text(86, 840, "聊天只顯示回覆；為什麼這樣選，另外可以查。", 33, "bold")
    s.avatar(avatar)
    s.foot("實測紀錄重播｜非即時生成", "來源：M34｜2026-08-25 本機 Safari 實測")
    return s


def correction(avatar) -> Slide:
    s = Slide(4, "對話實測｜同一段對話", night=True)
    s.text(82, 207, "猜錯了，下一句可以改", 76, "display", LIGHT)
    s.rrect((84, 328, 1234, 437), "#3e3257")
    s.text(111, 344, "使用者實際更正", 23, "bold", "#e4c9ff")
    s.text(111, 383, f"「{CORRECTION}」", 36, "bold", LIGHT)
    s.rrect((84, 483, 520, 625), "#493849")
    s.text(113, 505, "原先選擇", 24, "bold", "#f3cfbc")
    s.text(113, 547, "給方法", 45, "bold", LIGHT)
    s.d.line((112, 581, 249, 581), fill="#eaa384", width=3)
    s.arrow(552, 553, 740, 553, "#ddc6fc", width=5)
    s.text(645, 494, "接受更正", 22, "bold", "#dec4fc", anchor="ma")
    s.rrect((769, 483, 1234, 625), "#254b49", "#659890")
    s.text(797, 505, "改成現在需要的", 24, "bold", "#b5ecd9")
    s.text(797, 547, "先聽對方說", 45, "bold", "#f4fffa")
    s.rrect((84, 657, 1234, 852), "#342b4d")
    s.text(111, 674, "UruhaBrain · 實際日文回覆", 23, "bold", "#ddc6fc")
    displayed = ["あー、そこ読み違えた。", "方法は出さないから、そのまま話して。"]
    assert "".join(displayed) == REVISED
    s.lines(111, 710, displayed, 37, kind="jp", fill=LIGHT, step=44)
    s.text(111, 805, "譯：啊，是我理解錯了。不給方法，你繼續說。", 27, "bold", "#dfc9fb")
    s.text(87, 880, "保留原本的依據，另記這次更正。", 29, "bold", LIGHT)
    s.avatar(avatar, proof=True)
    s.foot("實測紀錄重播｜非即時生成", "來源：M34｜修正可追查，但不代表知道對方的內心")
    return s


def results() -> Slide:
    s = Slide(5, "受控實驗｜公開題庫")
    s.text(82, 207, "拆開線索，能答對更多嗎？", 76, "display")
    s.text(86, 318, "同一個模型、同一批 300 題：問「這裡」「那個」到底指什麼？", 35, "regular", MUTED)
    x, yy, ww = 112, 448, 1124
    s.rrect((83, 405, 1264, 832), WHITE, RULE)
    for idx, (label, frac, score, pct, bar) in enumerate([
        ("一般分析", 158/300, "158 / 300", "52.7%", "#6c6680"),
        ("把指涉、證據與可能解讀分開", 206/300, "206 / 300", "68.7%", VIOLET),
    ]):
        y = yy+idx*145
        s.text(x, y, label, 33, "bold", INK)
        s.text(x+ww, y+2, score, 31, "roman", MUTED, anchor="ra")
        s.rrect((x, y+63, x+ww, y+114), "#f0ecf3", radius=15)
        s.rrect((x, y+63, int(x+ww*frac), y+114), bar, radius=15)
        s.text(int(x+ww*frac)-15, y+68, pct, 32, "numeral", WHITE, anchor="ra")
    for value, label, anchor in [(0, "0%", "la"),(.5,"50%","ma"),(1,"100%","ra")]:
        s.text(int(x+ww*value), 771, label, 21, "roman", MUTED, anchor=anchor)

    s.rrect((1302, 405, 1838, 832), PASTEL)
    s.text(1345, 441, "差距", 28, "bold", VIOLET)
    s.text(1344, 475, "+16", 148, "numeral", INK)
    s.text(1676, 572, "百分點", 32, "bold", INK)
    s.text(1345, 674, "95% 信賴區間：+7～+25 百分點", 24, "bold", VIOLET)
    s.text(1345, 721, "用量 +9.0%｜總耗時 +4.8%", 27, "bold", INK)
    s.text(1345, 774, "同一個 Qwen 3.5 9B", 23, "regular", MUTED)
    s.text(86, 867, "只證明這個方法在這類選擇題有用，不等於整套聊天系統更好。", 31, "bold")
    s.foot("來源：M15｜ACL 2024 PUB T13 指示語題組", "300 題與前期開發題組不重疊｜同模型配對比較")
    return s


def limits() -> Slide:
    s = Slide(6, "目前結論｜成果與邊界")
    s.text(82, 207, "可查、可改，但還未全面勝出", 77, "display")
    s.text(86, 320, "把「好像懂我」變成能測、能比較、也能被推翻的問題。", 35, "regular", MUTED)
    for x, title, bg, color, lines in [
        (84, "已做到", TEAL_BG, TEAL, ["會查舊記憶，", "也會接受更正。"]),
        (681, "沒有勝出", PASTEL, VIOLET, ["完整對話對照", "4 / 5       4 / 5"]),
        (1278, "還沒證明", AMBER_BG, AMBER, ["能預測真人，", "或讓人更有被理解感。"]),
    ]:
        s.rrect((x, 415, x+560, 674), bg)
        s.text(x+30, 446, title, 24, "bold", color)
        s.text(x+30, 489, lines[0], 42, "display", INK)
        if title == "沒有勝出":
            s.text(x+32, 545, "4/5", 59, "numeral")
            s.text(x+230, 559, "＝", 36, "bold", color)
            s.text(x+351, 545, "4/5", 59, "numeral")
            s.text(x+32, 620, "UruhaBrain", 23, "roman", color)
            s.text(x+351, 620, "完整歷史 LLM", 23, "bold", color)
        else:
            s.text(x+30, 553, lines[1], 39, "display", INK)
    s.text(85, 708, "50 輪腳本中，只在 5 個點生成回覆。較新的收據測試等了 37.24 秒，仍沒給第一步。", 29, "bold")
    s.rrect((84, 785, 1838, 898), DARK)
    s.text(113, 817, "接下來", 32, "bold", "#dcc4ff")
    s.text(300, 817, "先封存預測，再比對之後真正發生的事。", 36, "bold", LIGHT)
    s.foot("來源：V2.22 長對話測試；P4 2026-10-28 Safari 反例", "研究原型｜不宣稱已解出人類反應方程式")
    return s


def verify_evidence() -> None:
    for name, facts in {
        "m34_counterfactual_pragmatic_branch_acceptance_2026-08-25.md": (REQUEST, USER, REPLY, CORRECTION, REVISED),
        "m15_deixis_confirmation_report_2026-08-17.md": ("52.7%", "68.7%", "[+0.070, +0.250]", "+9.0%", "+4.8%"),
        "v2_22_memory_remediation_comparison_acceptance_2026-08-14.md": ("| strict task | 4/5 | 1/5 | 4/5 |",),
        "p4_reviewer_japanese_counterfactual_result_2026-10-28.md": ("37.2387 s", "TimeoutError"),
    }.items():
        content = (ROOT / "analysis" / name).read_text(encoding="utf-8")
        if not all(fact in content for fact in facts):
            raise ValueError(f"Evidence mismatch: {name}")

    primary = json.loads((ROOT / "analysis/m15_deixis_confirmation_result.json").read_text(encoding="utf-8"))
    for key, expected in (("B1_GENERIC_DELIBERATION", 158), ("OURS_PRAGMATIC_LOOP", 206)):
        metric = primary["summary"][key]
        if metric["count"] != 300 or round(metric["accuracy"] * metric["count"]) != expected:
            raise ValueError(f"Published M15 count mismatch: {key}")


def reveal_steps(number: int, slide: Slide, path: Path) -> None:
    """Render earlier visual states; `step-N` ends when narration cue N starts."""
    # y bands intentionally stop before the provenance footer. The benchmark
    # keeps the same axes while its observed bars and effect are revealed.
    steps = {
        1: [(2, [(77, 801, 1240, 910)], PAPER)],
        2: [(2, [(77, 401, 1241, 902)], PAPER), (3, [(76, 594, 1242, 902)], PAPER)],
        3: [(2, [(77, 474, 1241, 902)], PAPER), (3, [(77, 815, 1241, 902)], PAPER)],
        4: [(2, [(77, 478, 1241, 923)], DARK)],
        5: [(3, [(77, 402, 1845, 919)], PAPER),
            (4, [(99, 584, 1251, 741), (1297, 399, 1845, 917), (76, 859, 1285, 914)], PAPER),
            (5, [(1297, 399, 1845, 917), (76, 859, 1285, 914)], PAPER)],
        6: [(3, [(77, 778, 1845, 916)], PAPER)],
    }
    for cue, rects, color in steps.get(number, []):
        frame = slide.image.copy()
        draw = ImageDraw.Draw(frame)
        for rect in rects:
            draw.rectangle(rect, fill=WHITE if (number, cue, rect[0]) == (5, 4, 99) else color)
        frame.save(path / f'{number:02d}-step-{cue}.png', optimize=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--avatar", type=Path, help="local PNG rendering of the model appearance")
    args = parser.parse_args()
    verify_evidence()
    portrait = None
    if args.avatar:
        with Image.open(args.avatar) as src:
            if src.format != "PNG":
                raise ValueError("Avatar rendering must be PNG")
            portrait = src.convert("RGBA")
            extent = portrait.getbbox(alpha_only=True)
            if extent is None:
                raise ValueError("Avatar rendering is transparent")
            portrait = portrait.crop(extent)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for i, factory in enumerate((intro, context, answer, correction, results, limits), start=1):
        slide = factory(portrait) if i <= 4 else factory()
        path = args.output_dir / f"{i:02d}.png"
        slide.image.save(path, optimize=True)
        reveal_steps(i, slide, args.output_dir)
        print(path)


if __name__ == "__main__":
    main()
