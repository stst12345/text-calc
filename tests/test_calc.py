#!/usr/bin/env python3
"""글자수·바이트·원고지 계산 엔진 단위 테스트 — app.js를 quickjs로 실제 실행한다.

기대값은 파이썬에서 독립적으로 다시 계산해 대조한다(바이트는 ord/encode, 글자수는 파이썬 문자열).
실행: python3 tests/test_calc.py
"""
import json
import math
import pathlib
import sys

import quickjs

ROOT = pathlib.Path(__file__).resolve().parent.parent
APP_JS = ROOT / "app.js"

fails = []


def check(name, got, want):
    ok = got == want
    print(("  PASS " if ok else "  FAIL ") + f"{name}: {got!r}" + ("" if ok else f" (기대 {want!r})"))
    if not ok:
        fails.append(name)


def check_true(name, cond, detail=""):
    print(("  PASS " if cond else "  FAIL ") + name + ("" if cond else f" ({detail})"))
    if not cond:
        fails.append(name)


def load_engine():
    ctx = quickjs.Context()
    ctx.eval("var window = {};")
    ctx.eval(APP_JS.read_text(encoding="utf-8"))
    return ctx


def js(ctx, expr):
    return json.loads(ctx.eval("JSON.stringify(" + expr + ")"))


def L(text):
    """파이썬 문자열을 JS 문자열 리터럴로 안전하게 넘긴다."""
    return json.dumps(text, ensure_ascii=False)


def analyze(ctx, text):
    return js(ctx, f"window.TextCalc.analyze({L(text)})")


# ── 독립 레퍼런스 (파이썬) ────────────────────────────────────────────────

def ref_norm(s):
    return s.replace("\r\n", "\n").replace("\r", "\n")


def ref_euckr(s):
    return sum(1 if ord(ch) <= 0x7F else 2 for ch in ref_norm(s))


def ref_utf8(s):
    return sum(len(ch.encode("utf-8")) for ch in ref_norm(s))


def ref_words(s):
    t = ref_norm(s).strip()
    return len(t.split()) if t else 0


def ref_lines(s):
    t = ref_norm(s)
    return 0 if t == "" else t.count("\n") + 1


def ref_sheets(chars):
    return 0 if chars <= 0 else math.ceil(chars / 200)


def ref_secs(chars, per_minute):
    return 0 if chars == 0 else math.ceil(chars / per_minute * 60)


def main():
    ctx = load_engine()
    T = "window.TextCalc"

    print("\n[1] 그래프 클러스터(눈에 보이는 한 글자) 세기")
    cases = [
        ("", 0),
        ("한글", 2),
        ("a b", 3),
        ("e\u0301", 1),                 # 결합 문자: e + acute = 1자
        ("👍", 1),
        ("👍🏻", 1),                     # 피부색 이모지
        ("👨‍👩‍👧‍👦", 1),               # ZWJ 가족 이모지
        ("🇰🇷", 1),                     # 국기(RI 2개)
        ("1️⃣", 1),                      # 키캡(1 + FE0F + 20E3)
        ("가👍나🇰🇷", 4),
        ("ㅋㅋㅋ", 3),
        ("ＡＢ", 2),
        ("\u1100\u1161", 1),           # 분해된 한글 L+V = 1자
        ("가\r\n나", 3),
        ("a\rb", 3),
    ]
    for text, want in cases:
        check(f"countGraphemes({text!r})", js(ctx, f"{T}.countGraphemes({L(text)})"), want)

    print("\n[2] 기본 문장 — 공백 포함·제외, EUC-KR·UTF-8, 단어·줄·원고지·시간")
    samples = [
        "",
        "저는 2024년에 IT 동아리를 만들었습니다.",
        "첫 줄입니다.\n둘째 줄입니다. ",
        "안녕하세요, 반갑습니다!\n\n오늘도 좋은 하루 보내세요.",
        "   \n  ",
        "abc 123 !@#",
        "가",
        "가\n나\n다\n",
    ]
    for text in samples:
        a = analyze(ctx, text)
        norm = ref_norm(text)
        chars_all = len(norm)  # 이 샘플들은 모두 1 코드포인트 = 1 그리프 클러스터
        chars_no = len([c for c in norm if not c.isspace()])
        check(f"charsWithSpaces {text!r}", a["charsWithSpaces"], chars_all)
        check(f"charsNoSpaces  {text!r}", a["charsNoSpaces"], chars_no)
        check(f"bytesEuckr     {text!r}", a["bytesEuckr"], ref_euckr(text))
        check(f"bytesUtf8      {text!r}", a["bytesUtf8"], ref_utf8(text))
        check(f"words          {text!r}", a["words"], ref_words(text))
        check(f"lines          {text!r}", a["lines"], ref_lines(text))
        check(f"sheets         {text!r}", a["sheets"], ref_sheets(chars_all))
        check(f"reading.totalSeconds {text!r}", a["reading"]["totalSeconds"], ref_secs(chars_all, 500))
        check(f"speaking.totalSeconds {text!r}", a["speaking"]["totalSeconds"], ref_secs(chars_all, 300))

    print("\n[3] 알려진 예시 — 이모지 문장 (최고예요 👍🏻👍🏻 🇰🇷 파이팅!)")
    emo = "최고예요 👍🏻👍🏻 🇰🇷 파이팅!"
    a = analyze(ctx, emo)
    check("공백 포함 14자", a["charsWithSpaces"], 14)
    check("공백 제외 11자", a["charsNoSpaces"], 11)
    check("UTF-8 49B", a["bytesUtf8"], 49)
    check("EUC-KR 30B(근사)", a["bytesEuckr"], 30)
    check("내역 한글 7", a["breakdown"]["hangul"], 7)
    check("내역 기호 1(!)", a["breakdown"]["symbol"], 1)
    check("내역 공백 3", a["breakdown"]["space"], 3)
    check("내역 이모지 3", a["breakdown"]["emoji"], 3)

    print("\n[4] 이모지 1개 바이트")
    fam = analyze(ctx, "👨‍👩‍👧‍👦")
    check("가족 이모지 글자수 1", fam["charsWithSpaces"], 1)
    check("가족 이모지 UTF-8 25B", fam["bytesUtf8"], 25)
    check("가족 이모지 EUC-KR 14B", fam["bytesEuckr"], 14)
    check("😀 U+1F600 글자수 1", analyze(ctx, "😀")["charsWithSpaces"], 1)
    check("😀 EUC-KR 2B", analyze(ctx, "😀")["bytesEuckr"], 2)
    check("😀 UTF-8 4B", analyze(ctx, "😀")["bytesUtf8"], 4)

    print("\n[5] 문자 종류별 바이트")
    table = [
        ("A", 1, 1), ("7", 1, 1), (" ", 1, 1), (".", 1, 1), ("\t", 1, 1),
        ("가", 2, 3), ("ㅋ", 2, 3), ("漢", 2, 3), ("·", 2, 2),
        ("“", 2, 3), ("”", 2, 3), ("※", 2, 3), ("…", 2, 3),
        ("é", 2, 2), ("\u3000", 2, 3), ("\u00A0", 2, 2),
    ]
    for ch, euckr_b, utf8_b in table:
        check(f"EUC-KR {ch!r}", js(ctx, f"{T}.euckrBytes({L(ch)})"), euckr_b)
        check(f"UTF-8  {ch!r}", js(ctx, f"{T}.utf8Bytes({L(ch)})"), utf8_b)

    print("\n[6] 줄바꿈 처리 (\\n, \\r\\n, \\r)")
    for text in ["가\n나", "가\r\n나", "가\r나"]:
        a = analyze(ctx, text)
        check(f"{text!r} 글자수 3", a["charsWithSpaces"], 3)
        check(f"{text!r} EUC-KR 5B", a["bytesEuckr"], 5)
        check(f"{text!r} UTF-8 7B", a["bytesUtf8"], 7)
        check(f"{text!r} 줄 2", a["lines"], 2)
        check(f"{text!r} 줄바꿈 내역 1", a["breakdown"]["newline"], 1)
    check("줄바꿈 2B 옵션", js(ctx, f"{T}.euckrBytes({L('가\\n나')}, {{newline2: true}})"), 6)
    check("빈 줄 포함 줄 수", analyze(ctx, "가\n\n나")["lines"], 3)
    check("끝 줄바꿈 뒤 빈 줄", analyze(ctx, "가\n")["lines"], 2)

    print("\n[7] 단어·줄·원고지·시간")
    check("단어 3개", analyze(ctx, "  안녕하세요   반갑습니다\n오늘 ")["words"], 3)
    check("공백만 있으면 단어 0", analyze(ctx, " \n\t ")["words"], 0)
    for chars, want in [(0, 0), (1, 1), (199, 1), (200, 1), (201, 2), (400, 2), (401, 3)]:
        check(f"manuscriptSheets({chars})", js(ctx, f"{T}.manuscriptSheets({chars})"), want)
    check("200자 원고지 1매", analyze(ctx, "가" * 200)["sheets"], 1)
    check("201자 원고지 2매", analyze(ctx, "가" * 201)["sheets"], 2)
    for chars, per, want in [(0, 500, 0), (1, 500, 1), (500, 500, 60), (1000, 500, 120),
                             (300, 300, 60), (1000, 300, 200), (14, 500, 2), (14, 300, 3)]:
        r = js(ctx, f"{T}.timeFor({chars}, {per})")
        check(f"timeFor({chars},{per}).totalSeconds", r["totalSeconds"], want)
    check("timeLabel 0", js(ctx, f"{T}.timeLabel({T}.timeFor(0, 500))"), "0초")
    check("timeLabel 1분", js(ctx, f"{T}.timeLabel({T}.timeFor(500, 500))"), "1분")
    check("timeLabel 1분 5초", js(ctx, f"{T}.timeLabel({{totalSeconds: 65, minutes: 1, seconds: 5}})"), "1분 5초")
    check("timeLabel 59초", js(ctx, f"{T}.timeLabel({{totalSeconds: 59, minutes: 0, seconds: 59}})"), "59초")
    check("timeLabel 3분 20초", js(ctx, f"{T}.timeLabel({T}.timeFor(1000, 300))"), "3분 20초")

    print("\n[8] 텍스트 보조 도구")
    check("줄바꿈 제거", js(ctx, f"{T}.removeLineBreaks({L('가\n\n나\n다')})"), "가나다")
    check("줄바꿈 제거 CRLF", js(ctx, f"{T}.removeLineBreaks({L('가\r\n나')})"), "가나")
    src = "  가   나\t다\n\n\n\n라  마  "
    check("연속 공백 정리", js(ctx, f"{T}.collapseSpaces({L(src)})"), "가 나 다\n\n라 마")
    check("전각·NBSP 공백 정리", js(ctx, f"{T}.collapseSpaces({L('가\u00A0\u00A0나\u3000\u3000다')})"), "가 나 다")
    check("정리할 공백 없으면 동일", js(ctx, f"{T}.collapseSpaces({L('가 나')})"), "가 나")

    print("\n[9] 종합 불변식 — 다양한 혼합 글")
    mixed = ("자기소개서 예시: 저는 데이터로 문제를 풀어 왔습니다!\r\n"
             "2025년 인턴십에서 문의 1,200건을 분류해 30% 줄였어요.\n\n"
             "팀원 5명과 협업하며 IT 도구로 하루 1시간을 아꼈습니다. 👍🏻\n"
             "첫 줄\n둘째 줄\n셋째 줄\n")
    a = analyze(ctx, mixed)
    b = a["breakdown"]
    check("내역 합 = 공백 제외 글자수", sum(b[k] for k in ("hangul", "hanja", "latin", "digit", "symbol", "emoji")), a["charsNoSpaces"])
    check("공백+줄바꿈+공백제외 = 공백 포함", a["charsNoSpaces"] + b["space"] + b["newline"], a["charsWithSpaces"])
    check("EUC-KR = 파이썬 독립 계산", a["bytesEuckr"], ref_euckr(mixed))
    check("UTF-8 = 파이썬 독립 계산", a["bytesUtf8"], ref_utf8(mixed))
    check("단어 = 파이썬 독립 계산", a["words"], ref_words(mixed))
    check("줄 = 파이썬 독립 계산", a["lines"], ref_lines(mixed))
    check("원고지 = 파이썬 독립 계산", a["sheets"], ref_sheets(a["charsWithSpaces"]))
    check_true("UTF-8 > EUC-KR (한글 포함)", a["bytesUtf8"] > a["bytesEuckr"])
    check("analysis hasText", a["hasText"], True)
    check("빈 입력 hasText", analyze(ctx, "")["hasText"], False)

    print("\n[10] 상수·프리셋·목표 기준")
    presets = js(ctx, f"{T}.PRESETS.map(function(p){{return [p.id, p.metric, p.target];}})")
    check("프리셋 4개", presets, [
        ["gonggong", "euckr", 1000],
        ["naver", "chars", 100],
        ["instagram", "chars", 2200],
        ["youtube", "chars", 5000],
    ])
    check("읽기 속도 500자/분", js(ctx, f"{T}.SPEED.reading"), 500)
    check("말하기 속도 300자/분", js(ctx, f"{T}.SPEED.speaking"), 300)
    stat = analyze(ctx, "가나 다")
    check("metricValue chars", js(ctx, f"{T}.metricValue({{charsWithSpaces:3,charsNoSpaces:2,bytesEuckr:5,bytesUtf8:8}}, 'chars')"), 3)
    check("metricValue euckr", js(ctx, f"{T}.metricValue({{charsWithSpaces:3,charsNoSpaces:2,bytesEuckr:5,bytesUtf8:8}}, 'euckr')"), 5)
    check("metricUnit euckr", js(ctx, f"{T}.metricUnit('euckr')"), "B")
    check("metricUnit chars", js(ctx, f"{T}.metricUnit('chars')"), "자")

    print("\n" + ("=" * 60))
    if fails:
        print(f"FAILED {len(fails)}건: " + ", ".join(fails[:10]))
        sys.exit(1)
    print("ALL UNIT TESTS PASSED ✅")


if __name__ == "__main__":
    main()
