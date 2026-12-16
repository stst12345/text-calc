#!/usr/bin/env python3
"""og-image.png (1200×630) 생성 — 글자수 1초.

실행: python3 tools/make_og.py
"""
import pathlib

from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
FONT = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
MONO = "/usr/share/fonts/pickle-hwp/NotoSansMonoCJKkr-Regular.ttf"
W, H = 1200, 630

BG = (244, 241, 234)
PAPER = (255, 253, 248)
INK = (27, 34, 51)
INK2 = (76, 85, 104)
INK3 = (138, 144, 160)
BRAND = (30, 58, 110)
BRAND2 = (43, 79, 146)
BRAND_SOFT = (232, 238, 248)
AMBER = (244, 201, 93)
ACCENT = (194, 101, 26)
LINE = (228, 222, 209)
GOOD = (29, 107, 79)


def font(size, mono=False):
    return ImageFont.truetype(MONO if mono else FONT, size)


def main():
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img, "RGBA")

    # 은은한 원고지 격자
    for y in range(0, H, 36):
        d.line([(0, y), (W, y)], fill=(30, 58, 110, 10), width=1)
    for x in range(0, W, 36):
        d.line([(x, 0), (x, H)], fill=(30, 58, 110, 7), width=1)

    # 장식 원
    d.ellipse([860, -220, 1420, 340], fill=(244, 201, 93, 55))
    d.ellipse([-200, 470, 340, 1010], fill=(30, 58, 110, 16))

    # 브랜드
    d.rounded_rectangle([64, 52, 118, 106], radius=14, fill=BRAND)
    d.text((72, 62), "Aa", font=font(25), fill=AMBER)
    d.text((132, 60), "글자수 1초", font=font(30), fill=INK)
    d.text((308, 68), "text.1yeol.com", font=font(20), fill=INK3)

    # 배지
    d.rounded_rectangle([64, 144, 372, 190], radius=23, fill=(29, 107, 79, 26))
    d.text((86, 153), "서버 전송 0 · 회원가입 없음 · 무료", font=font(20), fill=GOOD)

    # 제목
    d.text((64, 214), "글자수·바이트·원고지,", font=font(60), fill=INK)
    d.text((64, 292), "붙여넣으면 1초", font=font(72), fill=BRAND)
    d.rounded_rectangle([64, 384, 286, 394], radius=5, fill=AMBER)

    # 설명
    d.text((64, 420), "자소서·공기업·블로그 글을 붙여넣으면 바로 —", font=font(25), fill=INK2)
    d.text((64, 458), "공백 포함/제외 글자수 · EUC-KR 2B · UTF-8 3B", font=font(25), fill=INK2)
    d.text((64, 496), "200자 원고지 매수 · 읽기/말하기 시간", font=font(25), fill=INK2)

    # 태그 칩
    chips = ["자소서", "공기업 1,000B", "네이버 블로그", "인스타그램", "유튜브"]
    x = 64
    for c in chips:
        w = d.textlength(c, font=font(18)) + 26
        d.rounded_rectangle([x, 548, x + w, 582], radius=17, fill=PAPER, outline=(30, 58, 110, 40), width=1)
        d.text((x + 13, 554), c, font=font(18), fill=BRAND)
        x += w + 8

    # 오른쪽 카운트 카드
    cx, cy = 742, 138
    cw, ch = 396, 366
    d.rounded_rectangle([cx + 5, cy + 8, cx + cw + 5, cy + ch + 8], radius=26, fill=(27, 34, 51, 26))
    d.rounded_rectangle([cx, cy, cx + cw, cy + ch], radius=26, fill=PAPER, outline=LINE, width=2)

    d.ellipse([cx + 26, cy + 28, cx + 36, cy + 38], fill=GOOD)
    d.text((cx + 44, cy + 21), "실시간 1초 카운트", font=font(19), fill=BRAND)

    rows = [
        ("공백 포함 글자수", "1,024", "자"),
        ("EUC-KR 바이트", "1,987", "B"),
        ("UTF-8 바이트", "2,845", "B"),
    ]
    y = cy + 62
    for label, num, unit in rows:
        d.rounded_rectangle([cx + 20, y, cx + cw - 20, y + 70], radius=14, fill=(255, 255, 255), outline=LINE, width=1)
        d.text((cx + 36, y + 10), label, font=font(17), fill=INK2)
        d.text((cx + 36, y + 30), num, font=font(32, mono=True), fill=INK)
        d.text((cx + cw - 62, y + 40), unit, font=font(18), fill=INK3)
        y += 78

    # 미니 스탯 + 목표 바
    d.text((cx + 26, cy + 304), "단어 42 · 줄 6 · 원고지 6매 · 말하기 1분 41초", font=font(17), fill=INK2)
    d.rounded_rectangle([cx + 26, cy + 336, cx + cw - 26, cy + 348], radius=6, fill=(232, 225, 211))
    d.rounded_rectangle([cx + 26, cy + 336, cx + 26 + int((cw - 52) * 0.72), cy + 348], radius=6, fill=BRAND2)

    out = ROOT / "og-image.png"
    img.save(out, "PNG", optimize=True)
    print("saved", out, out.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
