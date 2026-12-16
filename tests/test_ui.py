#!/usr/bin/env python3
"""글자수 1초 — 실제 브라우저(Chromium) 동작 검증 + 스크린샷.

실행: LD_LIBRARY_PATH=/workspace/.libs/usr/lib/x86_64-linux-gnu python3 tests/test_ui.py
"""
import functools
import http.server
import json
import math
import pathlib
import re
import shutil
import socketserver
import threading

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHOTS = ROOT / "screenshots"
ATTACH = ROOT.parent.parent / "attachments" / "2026-12-16"
fails = []
passes = 0


def check(name, got, want):
    global passes
    if got == want:
        passes += 1
        print("  PASS " + name + ": " + str(got))
    else:
        fails.append(name)
        print("  FAIL " + name + ": " + str(got) + " (기대 " + str(want) + ")")


def check_true(name, cond, detail=""):
    global passes
    if cond:
        passes += 1
        print("  PASS " + name + ((" — " + detail) if detail else ""))
    else:
        fails.append(name)
        print("  FAIL " + name + ((" — " + detail) if detail else ""))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    handler = functools.partial(Quiet, directory=str(ROOT))
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


# ── 독립 레퍼런스 (파이썬) ────────────────────────────────────────────────
def ref_norm(s):
    return s.replace("\r\n", "\n").replace("\r", "\n")


def ref_graphemes(s):
    """테스트 샘플용 그래프 클러스터 수: 결합 문자·변형 선택자·피부색·ZWJ 묶음 처리."""
    s = ref_norm(s)
    n = 0
    i = 0
    while i < len(s):
        ch = s[i]
        n += 1
        i += 1
        # 피부색·변형 선택자·ZWJ 연결은 앞 글자에 붙는다
        while i < len(s):
            cp = ord(s[i])
            if cp == 0x200D:  # ZWJ → 다음 코드포인트도 붙임
                i += 1
                if i < len(s):
                    i += 1
                continue
            if 0x1F3FB <= cp <= 0x1F3FF or 0xFE00 <= cp <= 0xFE0F or 0x0300 <= cp <= 0x036F or cp == 0x20E3:
                i += 1
                continue
            break
    return n


def ref_no_space(s):
    s = ref_norm(s)
    # 공백이 아닌 클러스터만
    total = 0
    for part in s.split():
        total += ref_graphemes(part)
    return total


def ref_euckr(s):
    return sum(1 if ord(ch) <= 0x7F else 2 for ch in ref_norm(s))


def ref_utf8(s):
    return len(ref_norm(s).encode("utf-8"))


def ref_time_label(chars, per_minute):
    if chars == 0:
        return "0초"
    total = math.ceil(chars / per_minute * 60)
    if total < 60:
        return f"{total}초"
    m, sec = divmod(total, 60)
    return f"{m}분" if sec == 0 else f"{m}분 {sec}초"


def num(text):
    return int(re.sub(r"[^\d]", "", text) or 0)


SAMPLE = (
    "저는 데이터로 문제를 풀어 왔습니다. 2025년 인턴십에서 문의 기록 1,200건을 분류해 "
    "가장 많은 불만 세 가지를 찾았고, 안내 문구를 고쳐 같은 문의를 한 달 만에 30% 줄였습니다. "
    "그때 '좋은 문장은 읽는 사람의 시간을 아낀다'는 것을 배웠습니다.\n\n"
    "두 번째는 팀과 함께 일하는 법이었습니다. 팀원 5명과 협업하며 업무 시간을 하루 1시간 아꼈고, "
    "회의록을 표준 양식으로 정리해 인수인계에 드는 시간을 절반으로 줄였습니다. "
    "제가 맡은 일이 다른 사람의 일을 쉽게 만드는지 늘 확인했습니다.\n\n"
    "마지막으로 꼼꼼함입니다. 제출 전 숫자와 링크를 두 번 확인하고, 같은 실수를 반복하지 않기 위해 "
    "체크리스트를 만들어 썼습니다. 지원하는 곳에서도 이 습관으로 신뢰받는 동료가 되겠습니다. 감사합니다. 👍🏻"
)


def main():
    SHOTS.mkdir(exist_ok=True)
    ATTACH.mkdir(parents=True, exist_ok=True)
    httpd = serve()
    base = "http://127.0.0.1:%d/" % httpd.server_address[1]

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])

        # ── 데스크톱 ────────────────────────────────────────────────
        ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, locale="ko-KR")
        ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=base.rstrip("/"))
        requests, external, errors = [], [], []

        def route(r):
            u = r.request.url
            if u.startswith(base) or u.startswith("data:"):
                r.continue_()
            else:
                external.append(u)
                r.abort()

        ctx.route("**/*", route)
        page = ctx.new_page()
        page.on("request", lambda req: requests.append(req.url))
        page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
        page.on("console", lambda m: errors.append("console: " + m.text) if m.type == "error" else None)
        page.goto(base, wait_until="load")
        page.wait_for_timeout(300)

        print("\n[A] 문서·SEO")
        check_true("제목에 글자수·바이트", ("글자수" in page.title()) and ("바이트" in page.title()), page.title())
        check("h1 1개", page.locator("h1").count(), 1)
        check_true("h1 문구", "글자수" in page.inner_text("h1") and "1초" in page.inner_text("h1"), page.inner_text("h1"))
        check("meta description", page.locator('meta[name="description"]').count(), 1)
        desc = page.get_attribute('meta[name="description"]', "content")
        check_true("description에 EUC-KR·UTF-8·원고지", all(k in desc for k in ("EUC-KR", "UTF-8", "원고지")))
        check("canonical", page.get_attribute('link[rel="canonical"]', "href"), "https://text.1yeol.com/")
        check("og:image", page.get_attribute('meta[property="og:image"]', "content"), "https://text.1yeol.com/og-image.png")
        check("og:image:width", page.get_attribute('meta[property="og:image:width"]', "content"), "1200")
        check("og:image:height", page.get_attribute('meta[property="og:image:height"]', "content"), "630")
        check_true("viewport meta", page.locator('meta[name="viewport"]').count() == 1)

        ld = json.loads(page.eval_on_selector('script[type="application/ld+json"]', "el => el.textContent"))
        graph = ld.get("@graph", [])
        types = {n.get("@type") for n in graph}
        check_true("JSON-LD SoftwareApplication", "SoftwareApplication" in types, str(sorted(types)))
        check_true("JSON-LD FAQPage", "FAQPage" in types, str(sorted(types)))
        app_node = next(n for n in graph if n.get("@type") == "SoftwareApplication")
        faq_node = next(n for n in graph if n.get("@type") == "FAQPage")
        check("SoftwareApplication 가격 0", app_node["offers"]["price"], "0")
        check("JSON-LD FAQ 5문항", len(faq_node["mainEntity"]), 5)
        check("화면 FAQ 5개", page.locator(".faq-item").count(), 5)
        ld_qs = [q["name"].strip() for q in faq_node["mainEntity"]]
        ui_qs = [t.strip() for t in page.locator(".faq-item summary").all_inner_texts()]
        check("FAQ 질문 화면·JSON-LD 일치", ui_qs, ld_qs)

        check_true("직답 박스에 2바이트·3바이트", "2바이트" in page.inner_text("#direct-answer") and "3바이트" in page.inner_text("#direct-answer"))
        check_true("기준표 표 2개", page.locator("#standards table").count() == 2)
        standards_txt = page.inner_text("#standards")
        check_true("기준표에 공기업·100자·2,200자·5,000자", all(k in standards_txt for k in ("공기업", "100자", "2,200자", "5,000자")))
        check("02.1yeol.com 파일다이어트 글 링크", page.locator('a[href="https://02.1yeol.com/2026/12/3mb-100kb-124-500kb-pdf.html"]').count(), 1)
        check("privacy 링크", page.get_attribute('.site-foot a[href="/privacy.html"]', "href"), "/privacy.html")

        print("\n[B] 애드센스 placeholder 3슬롯 (위치·형식 분리)")
        slots = page.locator(".ad-slot")
        check("화면 자리 박스 3개", slots.count(), 3)
        check("슬롯 ID 순서", [slots.nth(i).get_attribute("data-slot-id") for i in range(3)],
              ["0000000001", "0000000002", "0000000003"])
        check("슬롯 위치 이름", [slots.nth(i).get_attribute("data-ad-pos") for i in range(3)],
              ["top-display", "mid-inarticle", "bottom-multiplex"])
        check("실제 광고 ins 없음(placeholder)", page.locator("ins.adsbygoogle").count(), 0)
        check("광고 로더 스크립트 없음(placeholder)", page.locator('script[src*="adsbygoogle"]').count(), 0)
        html = page.request.get(base).text()
        check_true("주석 ins에 게시자 ID", "ca-pub-3132562341790872" in html)
        check_true("주석 ins 3개 존재", html.count('<ins class="adsbygoogle"') == 3)
        check_true("주석 ins 슬롯 ID 3개", all(f'data-ad-slot="{sid}"' in html for sid in ("0000000001", "0000000002", "0000000003")))
        check_true("상단 디스플레이 auto", 'data-ad-format="auto"' in html and "full-width-responsive" in html)
        check_true("중간 인아티클 layout", 'data-ad-layout="in-article"' in html and 'data-ad-format="fluid"' in html)
        check_true("하단 멀티플렉스 autorelaxed", 'data-ad-format="autorelaxed"' in html)

        print("\n[C] 정적 파일·privacy")
        for path, needle in [("robots.txt", "Sitemap: https://text.1yeol.com/sitemap.xml"),
                             ("sitemap.xml", "https://text.1yeol.com/privacy.html"),
                             ("ads.txt", "google.com, pub-3132562341790872, DIRECT, f08c47fec0942fa0"),
                             ("_headers", "X-Content-Type-Options: nosniff")]:
            r = page.request.get(base + path)
            check_true(f"{path} 200·내용", (r.status == 200) and (needle in r.text()), str(r.status))
        pv = ctx.new_page()
        pv.goto(base + "privacy.html", wait_until="load")
        check_true("privacy 제목", "개인정보처리방침" in pv.title(), pv.title())
        pv_txt = pv.inner_text("main")
        check_true("privacy에 localStorage 고지", "localStorage" in pv_txt)
        check_true("privacy에 서버 미전송 고지", "서버로 전송되지 않습니다" in pv_txt)
        pv.close()

        print("\n[D] 첫 화면 — 입력창·카운트 카드 노출")
        box = page.locator("#text-input").bounding_box()
        check_true("데스크톱 첫 화면(1000px)에 입력창 전체 노출",
                   box is not None and box["y"] < 420 and box["y"] + box["height"] < 1000,
                   "y=%.0f bottom=%.0f" % (box["y"], box["y"] + box["height"]))
        stat_box = page.locator("#stat-chars").bounding_box()
        check_true("데스크톱 첫 화면에 공백 포함 카드 노출", stat_box is not None and stat_box["y"] < 1000,
                   "y=%.0f" % stat_box["y"])
        check("초기 공백 포함 0", num(page.inner_text("#stat-chars")), 0)
        check("초기 목표 남음", page.inner_text("#goal-remaining"), "1,000자 남음")
        check("초기 목표 칩 1,000 활성", page.get_attribute('[data-goal="1000"]', "aria-pressed"), "true")
        check("기본 기준 select = chars", page.input_value("#goal-metric"), "chars")

        print("\n[E] 실시간 카운트 — 입력 즉시 반영")
        page.fill("#text-input", SAMPLE)
        page.wait_for_timeout(120)
        chars = ref_graphemes(SAMPLE)
        chars_no = ref_no_space(SAMPLE)
        lines = SAMPLE.count("\n") + 1
        words = len(SAMPLE.split())
        sheets = math.ceil(chars / 200)
        check("공백 포함 글자수", num(page.inner_text("#stat-chars")), chars)
        check("공백 제외 글자수", num(page.inner_text("#stat-chars-no")), chars_no)
        check("EUC-KR 바이트", num(page.inner_text("#stat-euckr")), ref_euckr(SAMPLE))
        check("UTF-8 바이트", num(page.inner_text("#stat-utf8")), ref_utf8(SAMPLE))
        check("단어 수", num(page.inner_text("#stat-words")), words)
        check("줄 수", num(page.inner_text("#stat-lines")), lines)
        check("200자 원고지 매수", num(page.inner_text("#stat-sheets")), sheets)
        check("읽기 시간", page.inner_text("#stat-reading"), ref_time_label(chars, 500))
        check("말하기 시간", page.inner_text("#stat-speaking"), ref_time_label(chars, 300))
        check("내역 줄바꿈 수", num(page.inner_text("#bd-newline")), SAMPLE.count("\n"))
        check("내역 이모지 수 1", num(page.inner_text("#bd-emoji")), 1)
        check("내역 합 = 공백 제외", sum(num(page.inner_text(f"#bd-{k}")) for k in ("hangul", "latin", "digit", "symbol", "emoji")), chars_no)
        check("목표 남음 계산", page.inner_text("#goal-remaining"), f"{1000 - chars:,}자 남음")

        # 붙여넣기 이벤트(insert_text)로도 반영되는지
        page.fill("#text-input", "")
        page.click("#text-input")
        page.keyboard.insert_text("가나다 123 👍")
        page.wait_for_timeout(80)
        check("직접 입력(insert_text) 반영", num(page.inner_text("#stat-chars")), 9)

        print("\n[F] 목표 글자수 제한 바")
        page.fill("#text-input", "가" * 600)
        check("기본 1000 기준 400자 남음", page.inner_text("#goal-remaining"), "400자 남음")
        check("progressbar aria-valuenow", page.get_attribute("#goal-track", "aria-valuenow"), "600")
        check("progressbar aria-valuemax", page.get_attribute("#goal-track", "aria-valuemax"), "1000")
        page.click('[data-goal="500"]')
        check("500 선택 → aria-pressed", page.get_attribute('[data-goal="500"]', "aria-pressed"), "true")
        check("500 기준 100자 초과", page.inner_text("#goal-remaining"), "100자 초과")
        check_true("초과 시 is-over 클래스", "is-over" in (page.get_attribute("#goal-box", "class") or ""))
        check("500 기준 aria-valuemax", page.get_attribute("#goal-track", "aria-valuemax"), "500")
        page.click('[data-goal="700"]')
        check("700 기준 100자 남음", page.inner_text("#goal-remaining"), "100자 남음")
        page.click('[data-goal="1000"]')
        check("1000 기준 400자 남음", page.inner_text("#goal-remaining"), "400자 남음")
        page.click('[data-goal="1500"]')
        check("1500 기준 900자 남음", page.inner_text("#goal-remaining"), "900자 남음")

        page.click('[data-goal="custom"]')
        check_true("직접입력 입력칸 노출", page.locator("#goal-custom").is_visible())
        page.fill("#goal-custom", "250")
        check("직접입력 250 → 350자 초과", page.inner_text("#goal-remaining"), "350자 초과")
        page.select_option("#goal-metric", "euckr")
        check("기준 EUC-KR → 600자=1200B, 950B 초과", page.inner_text("#goal-remaining"), "950B 초과")
        check_true("단위 B 표시", "EUC-KR 바이트 기준" in page.inner_text("#goal-detail"), page.inner_text("#goal-detail"))
        page.fill("#goal-custom", "")
        check("직접입력 비우면 목표 없음", page.inner_text("#goal-remaining"), "목표 없음")
        page.fill("#goal-custom", "450")
        page.click("#goal-clear")
        check("목표 해제 → 목표 없음", page.inner_text("#goal-remaining"), "목표 없음")
        check_true("목표 해제 버튼 숨김", page.locator("#goal-clear").is_hidden())

        print("\n[G] 규격 프리셋")
        page.fill("#text-input", "가" * 600)
        page.click('[data-preset="gonggong"]')
        check("공기업 프리셋 metric", page.input_value("#goal-metric"), "euckr")
        check("공기업 프리셋 1,000B → 200B 초과", page.inner_text("#goal-remaining"), "200B 초과")
        check_true("공기업 프리셋 설명 노출", "1,000바이트" in page.inner_text("#preset-note"), page.inner_text("#preset-note")[:40])
        check("프리셋 클릭 시 목표 칩 비활성", page.get_attribute('[data-goal="1000"]', "aria-pressed"), "false")
        page.click('[data-preset="naver"]')
        check("네이버 블로그 metric", page.input_value("#goal-metric"), "chars")
        check("네이버 100자 → 500자 초과", page.inner_text("#goal-remaining"), "500자 초과")
        check_true("네이버 설명에 100자", "100자" in page.inner_text("#preset-note"))
        page.click('[data-preset="instagram"]')
        check("인스타그램 2,200자 → 1,600자 남음", page.inner_text("#goal-remaining"), "1,600자 남음")
        check_true("인스타 설명에 2,200자", "2,200자" in page.inner_text("#preset-note"))
        page.click('[data-preset="youtube"]')
        check("유튜브 설명 5,000자 → 4,400자 남음", page.inner_text("#goal-remaining"), "4,400자 남음")
        check_true("유튜브 설명에 5,000자", "5,000자" in page.inner_text("#preset-note"))

        print("\n[H] 보조 버튼 — 줄바꿈 제거·연속 공백 정리·복사·초기화")
        page.fill("#text-input", "  가   나\t다\n\n\n라  ")
        page.click("#btn-remove-breaks")
        check("줄바꿈 제거 결과", page.input_value("#text-input"), "  가   나\t다라  ")
        check_true("줄바꿈 제거 안내", "줄바꿈" in page.inner_text("#action-note"), page.inner_text("#action-note"))
        check("줄바꿈 제거 후 글자수", num(page.inner_text("#stat-chars")), len("  가   나\t다라  "))

        page.fill("#text-input", "  가   나\t다\n\n\n\n라  마  ")
        page.click("#btn-collapse-spaces")
        check("연속 공백 정리 결과", page.input_value("#text-input"), "가 나 다\n\n라 마")
        check_true("연속 공백 정리 안내", "공백" in page.inner_text("#action-note"), page.inner_text("#action-note"))

        page.fill("#text-input", "복사 테스트 문장입니다. Copy me!")
        page.click("#btn-copy")
        page.wait_for_timeout(350)
        check("복사 버튼 피드백", page.inner_text("#btn-copy"), "복사됨 ✓")
        clip = page.evaluate("() => navigator.clipboard.readText()")
        check("클립보드 내용 일치", clip, "복사 테스트 문장입니다. Copy me!")

        page.fill("#text-input", "지울 글입니다")
        page.wait_for_timeout(320)
        page.click("#btn-clear")
        check("초기화 1차 클릭: 글 유지", page.input_value("#text-input"), "지울 글입니다")
        check("초기화 1차: 버튼 문구 변경", page.inner_text("#btn-clear"), "한 번 더 누르면 지워집니다")
        page.click("#btn-clear")
        check("초기화 2차 클릭: 글 삭제", page.input_value("#text-input"), "")
        check("초기화 후 글자수 0", num(page.inner_text("#stat-chars")), 0)
        check("초기화 후 버튼 복귀", page.inner_text("#btn-clear"), "초기화")
        check("초기화 후 localStorage 글 삭제", page.evaluate("() => localStorage.getItem('textcalc.v1.text')"), None)

        print("\n[I] localStorage 자동 저장·끄기 토글")
        page.fill("#text-input", SAMPLE)
        page.wait_for_timeout(400)
        check_true("입력 후 localStorage 저장", page.evaluate("() => localStorage.getItem('textcalc.v1.text')") == SAMPLE)
        check_true("저장 상태 문구", "저장" in page.inner_text("#save-status"), page.inner_text("#save-status"))
        page.reload(wait_until="load")
        page.wait_for_timeout(250)
        check("새로고침 후 입력 유지", page.input_value("#text-input"), SAMPLE)
        check("새로고침 후 카운트 유지", num(page.inner_text("#stat-chars")), chars)
        check("자동 저장 체크 상태 유지", page.is_checked("#autosave"), True)

        page.click("label.switch")
        page.wait_for_timeout(100)
        check("자동 저장 끄면 저장글 삭제", page.evaluate("() => localStorage.getItem('textcalc.v1.text')"), None)
        check_true("끄면 상태 문구", "꺼짐" in page.inner_text("#save-status"), page.inner_text("#save-status"))
        page.reload(wait_until="load")
        page.wait_for_timeout(250)
        check("끈 뒤 새로고침: 입력 비움", page.input_value("#text-input"), "")
        check("끈 상태 유지", page.is_checked("#autosave"), False)
        page.fill("#text-input", "저장 안 되는 글")
        page.wait_for_timeout(320)
        check("끈 상태에서는 저장 안 함", page.evaluate("() => localStorage.getItem('textcalc.v1.text')"), None)

        page.click("label.switch")
        page.wait_for_timeout(100)
        check("다시 켜면 현재 글 저장", page.evaluate("() => localStorage.getItem('textcalc.v1.text')"), "저장 안 되는 글")
        page.fill("#text-input", SAMPLE)
        page.wait_for_timeout(400)

        print("\n[J] 콘솔 오류·네트워크")
        check("콘솔·페이지 오류 0", errors, [])
        check("외부 요청 0 (로컬만)", external, [])
        check_true("모든 요청이 로컬 서버", all(u.startswith(base) for u in requests), str(len(requests)))

        print("\n[K] 반응형 — 가로 넘침 없음")
        for w, h in [(1440, 1000), (1024, 900), (768, 900), (390, 844)]:
            page.set_viewport_size({"width": w, "height": h})
            page.wait_for_timeout(150)
            sw = page.evaluate("() => document.documentElement.scrollWidth")
            iw = page.evaluate("() => window.innerWidth")
            check_true(f"{w}px 가로 넘침 없음", sw <= iw, f"scrollWidth={sw} innerWidth={iw}")
        page.set_viewport_size({"width": 1440, "height": 1000})
        page.wait_for_timeout(150)

        # ── 스크린샷 (데스크톱 — 깨끗한 새 컨텍스트에서 샘플 글 입력 상태로) ──────────
        ctx.close()
        sctx = browser.new_context(viewport={"width": 1440, "height": 1000}, locale="ko-KR")
        sctx.route("**/*", route)
        sp = sctx.new_page()
        sp.goto(base, wait_until="load")
        sp.wait_for_timeout(250)
        sp.fill("#text-input", SAMPLE)
        sp.click('[data-preset="gonggong"]')
        sp.evaluate("() => { document.getElementById('text-input').scrollTop = 0; window.scrollTo(0, 0); }")
        sp.wait_for_timeout(350)
        sp.screenshot(path=str(SHOTS / "01-desktop-first-screen.png"))
        sp.screenshot(path=str(SHOTS / "02-desktop-full.png"), full_page=True)
        sp.locator("#standards").scroll_into_view_if_needed()
        sp.wait_for_timeout(120)
        sp.screenshot(path=str(SHOTS / "03-desktop-standards.png"))
        sp.locator("#bytes").scroll_into_view_if_needed()
        sp.wait_for_timeout(120)
        sp.screenshot(path=str(SHOTS / "04-desktop-bytes.png"))
        sp.locator("#related").scroll_into_view_if_needed()
        sp.wait_for_timeout(120)
        sp.screenshot(path=str(SHOTS / "05-desktop-related.png"))
        sp.locator("#faq").scroll_into_view_if_needed()
        sp.wait_for_timeout(120)
        sp.screenshot(path=str(SHOTS / "06-desktop-faq.png"))
        # 대표 스크린샷 (첫 화면, 샘플 글 + 공기업 자소서 프리셋 상태)
        shutil.copyfile(SHOTS / "01-desktop-first-screen.png", ATTACH / "text-calc-preview.png")
        sctx.close()

        # ── 모바일 ────────────────────────────────────────────────
        print("\n[L] 모바일 (390×844)")
        mctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", device_scale_factor=2)
        mrequests, merrors = [], []
        mctx.route("**/*", route)
        mp = mctx.new_page()
        mp.on("request", lambda req: mrequests.append(req.url))
        mp.on("pageerror", lambda e: merrors.append("pageerror: " + str(e)))
        mp.on("console", lambda m: merrors.append("console: " + m.text) if m.type == "error" else None)
        mp.goto(base, wait_until="load")
        mp.wait_for_timeout(300)
        mbox = mp.locator("#text-input").bounding_box()
        check_true("모바일 첫 화면에 입력창 노출", mbox is not None and mbox["y"] < 480 and mbox["y"] + mbox["height"] < 844,
                   "y=%.0f bottom=%.0f" % (mbox["y"], mbox["y"] + mbox["height"]))
        mstat = mp.locator("#stat-chars").bounding_box()
        check_true("모바일 첫 화면에 카운트 카드 노출", mstat is not None and mstat["y"] < 844, "y=%.0f" % (mstat["y"] if mstat else -1))
        check("모바일 가로 넘침 없음", mp.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth"), True)
        mp.fill("#text-input", SAMPLE)
        mp.wait_for_timeout(150)
        check("모바일 공백 포함 글자수", num(mp.inner_text("#stat-chars")), chars)
        check("모바일 가로 넘침 없음(입력 후)", mp.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth"), True)
        check("모바일 콘솔 오류 0", merrors, [])
        check("모바일 외부 요청 0", [u for u in mrequests if not u.startswith(base)], [])
        mp.evaluate("() => { document.getElementById('text-input').scrollTop = 0; window.scrollTo(0, 0); }")
        mp.wait_for_timeout(200)
        mp.screenshot(path=str(SHOTS / "07-mobile-first-screen.png"))
        mp.screenshot(path=str(SHOTS / "08-mobile-full.png"), full_page=True)
        mctx.close()
        browser.close()

    httpd.shutdown()

    print("\n" + "=" * 60)
    if fails:
        print(f"FAILED {len(fails)}건 / PASS {passes}건: " + ", ".join(fails))
        raise SystemExit(1)
    print(f"ALL UI TESTS PASSED ✅  ({passes} checks)")


if __name__ == "__main__":
    main()
