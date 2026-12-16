# 글자수 1초 — 글자수·바이트·원고지 1초 세기 (text.1yeol.com)

서버 전송 없이 100% 브라우저에서 동작하는 글자수·바이트·원고지 계산기 프로토타입입니다.
입력한 글은 어떤 서버로도 보내지 않고, 자동 저장(기본 켜짐)을 켤 때만 이 브라우저의 `localStorage`에 남습니다.

배포 예정 주소: **https://text.1yeol.com** (GitHub `stst12345/text-calc` → Cloudflare Pages → 2차 도메인, 아직 푸시·배포하지 않음)

## 핵심 기능

- 첫 화면 상단에 넓은 입력창 + 실시간 카운트 카드
  - **공백 포함 글자수 / 공백 제외 글자수**
  - **EUC-KR 바이트(한글 2B)** 와 **UTF-8 바이트(한글 3B)** 동시 표시
  - **단어 수 · 줄 수 · 200자 원고지 매수 · 읽기/말하기 예상 시간(분/초)**
  - 내역(한글·영문·숫자·기호·이모지·공백·줄바꿈)과 세는 기준 안내
- **목표 글자수 제한 바** — 500 / 700 / 1,000 / 1,500 / 직접입력 + 기준 선택(공백 포함·공백 제외·EUC-KR B·UTF-8 B), 남은 분량·초과 경고, 진행 막대
- **보조 버튼** — 줄바꿈 제거 · 연속 공백 정리 · 복사하기 · 초기화(두 번 눌러 확인)
- **규격 프리셋** — 공기업 자소서(EUC-KR 1,000B) · 네이버 블로그(제목 100자) · 인스타그램(캡션 2,200자) · 유튜브 설명(5,000자)
- **localStorage 자동 임시저장** — 새로고침해도 입력 유지, 입력창 위 토글로 끄기 가능(끄면 저장된 글 즉시 삭제)

## 세는 기준 (엔진 `window.TextCalc`)

| 항목 | 기준 |
|---|---|
| 글자수 | 눈에 보이는 한 글자(유니코드 그래프 클러스터). 결합 문자, 👍🏻(피부색), 🇰🇷(국기), 👨‍👩‍👧‍👦(ZWJ), 1️⃣(키캡) = 1자 |
| 공백 포함 | 띄어쓰기·탭·줄바꿈 포함. **줄바꿈도 1자** |
| 공백 제외 | 모든 공백 문자(스페이스·탭·줄바꿈·전각 공백·NBSP 등) 제외 |
| EUC-KR 바이트 | ASCII(영문·숫자·기본 기호·공백·줄바꿈 `\n`) 1B, 그 외(한글·한자·기호·이모지) 2B 근사 |
| UTF-8 바이트 | 코드포인트 기준 정확값(한글 3B, 이모지 4B, 외톨이 서로게이트 3B) |
| 줄바꿈 | `\r\n`·`\r` → `\n` 정규화 후 1자·1B (`euckrBytes(text, {newline2:true})`로 2B 계산도 지원) |
| 단어 수 | 공백 문자로 나눈 어절 수 |
| 줄 수 | 빈 입력 0줄, 그 외 줄바꿈 수 + 1 |
| 200자 원고지 | `ceil(공백 포함 글자수 / 200)` |
| 읽기/말하기 시간 | 읽기 500자/분 · 말하기 300자/분, 올림(초) |

## 파일 구성

```
index.html        메인 페이지 — 입력창·실시간 카드·목표 바·프리셋 + 기준표 + EUC-KR vs UTF-8 직답 + 관련 도구 + FAQ 5개
style.css         원고지 감성 디자인(잉크 남색 + 앰버), 반응형(모바일 1열)
app.js            계산 엔진(window.TextCalc) + UI 바인딩 + localStorage + 목표 바·프리셋
privacy.html      개인정보처리방침 (서버 미전송·localStorage 저장 키·끄기/삭제 방법·AdSense 쿠키 고지)
og-image.png      1200×630 OG 이미지 (tools/make_og.py로 생성)
robots.txt / sitemap.xml / ads.txt / _headers
tests/test_calc.py  엔진 단위 테스트 (quickjs, 197개 체크)
tests/test_ui.py    Playwright UI 테스트 + 스크린샷 (125개 체크)
tools/make_og.py    og-image.png 생성 스크립트
screenshots/        PC·모바일 스크린샷 8장
```

## 테스트

```bash
python3 tests/test_calc.py
LD_LIBRARY_PATH=/workspace/.libs/usr/lib/x86_64-linux-gnu python3 tests/test_ui.py
```

- **단위 테스트**: `tests/test_calc.py` — 197개 체크 통과. 기대값은 파이썬에서 독립 재계산(글자수는 파이썬 문자열, 바이트는 `ord`/`encode('utf-8')`)해 대조하고, 이모지 예시(`최고예요 👍🏻👍🏻 🇰🇷 파이팅!` = 14자/11자/UTF-8 49B/EUC-KR 30B, `👨‍👩‍👧‍👦` = 1자/UTF-8 25B/EUC-KR 14B), 줄바꿈 `\n`·`\r\n`·`\r`, 원고지 경계(200/201), 시간, 내역 합 불변식까지 확인합니다.
- **UI 테스트**: `tests/test_ui.py` — 125개 체크 통과(Chromium).
  - 문서·SEO: JSON-LD(`SoftwareApplication` + `FAQPage` 5문항 + `BreadcrumbList`), FAQ 화면·JSON-LD 일치, 기준표 2개, 02.1yeol.com 파일다이어트 글 링크, 정적 파일 4종 200 확인
  - 애드센스 placeholder 3슬롯: 화면 자리 박스 3개(`0000000001`/`0000000002`/`0000000003`, top-display/mid-inarticle/bottom-multiplex), 주석 `<ins>` 3개, 실제 광고 요청 0
  - 실시간 카운트(샘플 글을 파이썬 독립 계산값과 대조), 목표 바(칩·직접입력·기준 변경·초과·해제), 프리셋 4종, 줄바꿈 제거·연속 공백 정리·클립보드 복사·초기화 2단계
  - localStorage 저장→새로고침 유지→토글 끄면 삭제→끈 상태 유지·저장 안 함→다시 켜기
  - 1440/1024/768/390px 가로 넘침 없음, 데스크톱·모바일 첫 화면에 입력창 노출, 콘솔 오류 0, 외부 요청 0
- 대표 스크린샷: `attachments/2026-12-16/text-calc-preview.png` (1440×1000 첫 화면, 샘플 글 + 공기업 자소서 프리셋 상태)

## 애드센스 — 위치·형식별 3슬롯 분리 구조 (placeholder)

실제 슬롯 ID는 아직 발급하지 않았습니다. 그래서 광고 스크립트를 요청하지 않고, **주석 처리된 `<ins class="adsbygoogle">`** 과 **화면용 자리 박스(`aside.ad-slot`)** 로 위치만 잡아 두었습니다.
게시자 ID는 `ca-pub-3132562341790872` / `ads.txt`는 `google.com, pub-3132562341790872, DIRECT, f08c47fec0942fa0`.

| 위치 | `data-slot-id` | 형식 | 배치 |
|---|---|---|---|
| `top-display` | `0000000001` | 디스플레이(반응형) — `data-ad-format="auto"` + `data-full-width-responsive="true"` | 글자수 계산기 카드 직후 |
| `mid-inarticle` | `0000000002` | 인아티클 — `data-ad-layout="in-article"` + `data-ad-format="fluid"` | 기준표 섹션과 EUC-KR vs UTF-8 섹션 사이 |
| `bottom-multiplex` | `0000000003` | 멀티플렉스 — `data-ad-format="autorelaxed"` | FAQ 뒤 |

**활성화 방법(슬롯 발급 후)**
1. `index.html` `<head>`의 `adsbygoogle.js` 로더 주석을 해제합니다.
2. 각 자리 박스 위의 주석 처리된 `<ins>`·`<script>` 3곳을 주석 해제하고, `data-ad-slot`의 `0000000001~0000000003`을 실제 발급 ID로 바꿉니다.
3. 화면용 `aside.ad-slot` 자리 박스 3개를 지웁니다.

## 배포 전에 사람이 정할 것

1. **도메인** — `https://text.1yeol.com/` 로 가정해 canonical·og:url·sitemap을 넣었습니다. 실제 주소가 다르면 `index.html`, `privacy.html`, `sitemap.xml`, `robots.txt`의 주소를 바꿔 주세요.
2. **애드센스** — 위 표의 placeholder 슬롯을 실제 발급 슬롯으로 교체하고 로더를 켭니다.
3. **배포** — 정적 파일만 있으므로 Cloudflare Pages에 그대로 올리면 됩니다(`_headers`는 Cloudflare Pages 형식). 이번 작업에서는 GitHub 푸시·배포를 하지 않았습니다.

## 기준·출처

- 네이버 블로그 제목 100자: 네이버 블로그 고객센터 <https://help.naver.com/service/5593/contents/15514>
- 인스타그램 캡션 2,200자: Meta 게시 API 문서
- 유튜브 제목 100자·설명 5,000자(영문 기준): YouTube 고객센터
- 채용 사이트(사람인·잡코리아 한글 2B·줄바꿈 1B, 인크루트 줄바꿈 2B, NEIS 한글 3B·줄바꿈 2B): 각 사이트 글자수 세기·교육부 기재요령 안내 기준(2026-12). 공고·입력창 표시가 항상 우선입니다.

## 알려진 한계

- EUC-KR 바이트는 실제 CP949 인코딩을 그대로 재현하지 않고 "ASCII 1B, 그 외 2B" 규칙(이모지 2B 근사)으로 셉니다. 국내 글자수 세기 도구들이 흔히 쓰는 방식이며, 실제 EUC-KR로 저장되지 않는 이모지는 어차피 입력창에서 거부·치환될 수 있습니다.
- 채용 사이트마다 줄바꿈(1B/2B), 이모지(1자/2자), 공백 포함 글자수에서 줄바꿈을 세는지가 달라 숫자가 조금씩 다를 수 있습니다. FAQ·본문에 차이와 맞추는 법을 적었습니다.
- 읽기 500자/분·말하기 300자/분은 일반적인 성인 기준의 어림값입니다.

## 배포 완료 (2026-12-16)
- 라이브: https://text.1yeol.com (GitHub `stst12345/text-calc` → Cloudflare Pages `text-calc`)
- 애드센스 슬롯 3개 반영: 상단 디스플레이 `3290568118` / 중간 인아티클 `7749842822` / 하단 멀티플렉스 `5123679483` (`adsbygoogle.js` 로더 활성화, placeholder 박스 제거)
