# 교사 개발자 서류 생성 스킬 (`teacher-app-docs`)

만든 수업·업무용 도구(**웹앱 · 설치형 데스크톱 프로그램 · 크롬 확장 프로그램 · Apps Script**) 폴더에서 AI에게 **말 한마디**만 하면 **이용약관 · 개인정보 처리방침 · 푸터/정보 화면 · 학부모 동의서 한글파일(`.hwpx`) · 에듀집 공식 체크리스트(`.hwpx`)** 9개 초안을 만들고 프로젝트에도 자동 반영해 주는 스킬입니다.  
선생님이 JSON 파일을 직접 쓰거나 터미널 명령을 입력할 필요가 없습니다.

## 가장 쉬운 시작법: 프롬프트 한 줄 복사해서 붙여 넣기

만든 프로젝트 폴더를 Claude Code · Codex · Antigravity로 열고 아래 한 줄을 그대로 붙여 넣으세요.

```text
https://github.com/actafoo/teacher-app-docs 스킬을 설치하고, 이 프로젝트 코드를 확인해서 이용약관·개인정보 처리방침·안내(푸터/정보 화면)를 앱에 반영하고 학부모 동의서와 에듀집 체크리스트(.hwpx)까지 만들어 줘.
```

<details>
<summary>직접 설치·복사하고 싶을 때 (skills CLI / 수동 복사)</summary>

```sh
npx skills add actafoo/teacher-app-docs
```

| 도구 | 폴더 위치 (`~`는 내 홈 폴더) |
|---|---|
| Claude Code | `~/.claude/skills/teacher-app-docs/` |
| Codex | `~/.agents/skills/teacher-app-docs/` |
| Antigravity | `~/.gemini/antigravity/skills/teacher-app-docs/` |

</details>

- **코드 분석 → 자동 생성 → 유형별 자동 반영:** AI가 코드를 읽고 도구 유형을 자동 판별한 뒤 부족한 정보만 짧게 물어 9개 파일을 만듭니다. `[확인 필요]`가 채워지면 **웹앱은 하단 푸터 + `terms/privacy.html`, 설치형 프로그램은 설정·정보 화면 + 배포 사이트, 크롬 확장은 팝업/옵션 화면 + 스토어용 처리방침 URL** 형태로 자동 연결합니다(원격 배포는 선생님 확인 후 진행).
- **한글 파일(`.hwpx`) 생성:**
  - `심의_체크리스트.hwpx`는 **에듀집 공식 「학습지원 소프트웨어 필수기준 체크리스트(공급자용)」 양식**(`assets/edzip_checklist_template.hwpx`)에 제품 개요·9항목 `☑/□` 체크·증빙·작성일·문의처를 그대로 채워 생성합니다.
  - `학부모_개인정보_동의서.hwpx`는 Node.js 20 이상 환경에서 한국 공문서 엔진인 [**kordoc**](https://github.com/chrisryugj/kordoc)(교육부 공문서 서식 프리셋)으로 생성하고, 오프라인 환경에서는 내장 Python 생성기로 자동 전환합니다.
- 완성된 `.hwpx` 파일은 배부 전 한글에서 `[확인 필요]` 표시와 서명란만 최종 확인해 쓰세요.

## 만들어지는 파일 9개

| 쓰임 | 생성 파일 |
|---|---|
| 웹앱 하단 | `footer_snippet.html` + `terms.html` + `privacy.html` |
| 문안 검토용 | `terms.md` + `privacy.md` |
| 가정통신문 | `학부모_개인정보_동의서.hwpx` + `학부모_개인정보_동의서.md` |
| 에듀집·학운위 | `심의_체크리스트.hwpx` + `심의_체크리스트.md` |

- **교사 개인 에듀집 등록 시:** 생성된 `심의_체크리스트.hwpx`를 한글에서 확인 후 `체크리스트(제품명_만든이)_작성일자.pdf`로 저장해 [교사 개인 제출 양식(구글폼)](https://forms.gle/aCa4mjvgtmovEf1eA)으로 제출합니다(문의: KERIS 교수학습지원부 `053-714-0357`, `053-714-0308`).

예시 결과물 미리보기: [독서 기록장(개인정보 수집 앱)](examples/sample-output/) · [오프라인 타이머(미수집 앱)](examples/minimal-output/)

---

## 함께 조합해서 쓰는 저장소

- **스타터 하네스 (`teacher-dev-harness`)** — 새 수업 웹앱을 시작할 때 폴더에 넣어 두는 AI 공용 지침 3종과 공유 전 안전 점검기 → https://github.com/actafoo/teacher-dev-harness
- **현장 도우미 웹앱 (`teacher-dev-helper`)** — 학운위 심의·개인정보 보호·유출 사고 대응 안내와 포스터 8장 → https://actafoo.github.io/teacher-dev-helper/

---

<details>
<summary><strong>참고 · 터미널에서 직접 실행할 때 (고급 · 평소에는 AI가 자동으로 실행합니다)</strong></summary>

Python 3.9 이상이면 외부 패키지 없이 동작하며, Node.js 20 이상이 있으면 `kordoc`으로 공문서 서식 `.hwpx`를 자동 생성합니다.

```sh
# 예시 파일로 체험해 보기 (기본 auto: kordoc 우선, 오프라인 시 내장 생성기)
python3 scripts/generate_docs.py --profile examples/sample-profile.json --out 체험

# kordoc 엔진을 강제로 지정해 HWPX 생성
python3 scripts/generate_docs.py --profile project-profile.json --out 서류초안 --hwpx-engine kordoc

# 생성된 HWPX를 PNG로 렌더링해 쪽 나눔·표 시각 검수
npx -y kordoc render 서류초안/학부모_개인정보_동의서.hwpx --format png -d 미리보기

# 단위 테스트 실행
python3 -m unittest discover -s tests
```

- `examples/sample-profile.json`, `examples/minimal-profile.json`은 구조 참고용 가상 데이터입니다.
- `examples/sample-output/`·`examples/minimal-output/`의 `.hwpx` 예시 파일은 `kordoc`(교육부 프리셋)으로 생성하고 `kordoc render` PNG 이미지로 표·쪽 나눔·서명란을 육안 검수했습니다.
- `assets/layout.zip`은 `kordoc`을 쓸 수 없는 오프라인 환경의 내장 HWPX 폴백 생성에 사용됩니다.
- 작성 기준 상세는 [references/legal-rules.md](references/legal-rules.md)에 정리되어 있습니다.

</details>
