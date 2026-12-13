# 교사가 만든 웹앱의 서류 초안 만들기

수업에서 쓰는 앱의 이용 방식과 학생 정보 처리 내용을 한 번 입력하면 웹 게시물, 가정통신문, 심의 자료가 함께 만들어집니다. Python 3.9 이상에서 작동하며 별도 패키지나 인터넷 연결이 필요 없습니다.

## AI 도구에 설치하기

스킬 CLI를 쓰거나 GitHub 저장소를 직접 복제해 원하는 도구에 설치할 수 있습니다.

```sh
# skills CLI로 설치
npx skills add actafoo/teacher-app-docs

# 또는 도구별 스킬 폴더에 직접 복제
git clone https://github.com/actafoo/teacher-app-docs.git ~/.claude/skills/teacher-app-docs
git clone https://github.com/actafoo/teacher-app-docs.git ~/.agents/skills/teacher-app-docs
```

직접 복사할 때는 사용하는 도구 한 곳을 골라 아래 폴더에 **teacher-app-docs 폴더 전체**를 넣으세요. 폴더가 없으면 새로 만드세요. `~`는 내 홈 폴더입니다.

| 도구 | 복사 후 파일 위치 |
|---|---|
| Claude Code | `~/.claude/skills/teacher-app-docs/SKILL.md` |
| Codex | `~/.agents/skills/teacher-app-docs/SKILL.md` |
| Antigravity | `~/.gemini/antigravity/skills/teacher-app-docs/SKILL.md` |

앱 프로젝트에서 새 대화를 열고 이렇게 요청하세요.

> teacher-app-docs로 이 앱의 코드를 먼저 확인해 줘. 코드에서 알 수 없는 앱 운영 정보(대상 학년·보유기간·학교 연락처 등)만 나한테 묻고 서류 초안을 만들어 줘.

목록에 나타나지 않으면 복사한 SKILL.md의 경로를 대화에 붙여 넣고 그 파일의 절차를 따라 달라고 하세요.

## Python으로 직접 만들기

터미널에서 이 폴더를 열고 예시로 먼저 실행해 보세요.

```sh
python3 scripts/generate_docs.py --profile examples/sample-profile.json --out 체험
```

[독서 기록장](examples/sample-profile.json)이나 [오프라인 타이머](examples/minimal-profile.json)를 복사해 `project-profile.json`으로 저장하고 실제 앱에 맞게 바꾸세요. 스타터 하네스의 같은 이름 파일을 써도 됩니다. 스크립트만 실행하면 입력 파일의 내용만 반영됩니다.

```sh
python3 scripts/generate_docs.py --profile project-profile.json --out 서류초안
```

Windows에서는 python3 대신 `py -3`을 쓸 수 있습니다. 출력 폴더를 생략하면 `generated-docs`에 저장합니다. 같은 이름의 파일은 덮어쓰므로 직접 수정한 파일이 있으면 다른 출력 폴더를 지정하세요.

## 어떤 값을 넣나요?

- 학교와 앱 정보는 `school`, `app`, 대상 학년은 `audience.users`에 적습니다. `app.login`은 참여 코드면 `code`, 로그인 없이 쓰면 `none`, 회원제면 `account`로 쓰고 회원제는 `signup`과 `withdrawal`에 절차를 적습니다.
- `data`에는 항목명만 적으세요. 실명이나 학생이 실제로 쓴 글은 넣지 마세요. 개인정보가 없음을 확인했을 때만 `personal_data`를 false, `collected`를 []로 둡니다. 보유 근거, 파기 시점과 방법, 안전조치, 권리 행사 절차는 예시를 참고하세요.
- `external_services`는 업체별로 한 줄씩 넣습니다. 위탁 여부와 국외 이전 여부를 따로 확인하세요. 해외 서버나 AI를 쓰지만 개인정보 이전이 없다고 확인했다면 `data.no_transfer_reason`에 근거를 적으세요. `ai.uses_api`가 true라면 `ai.service`, `ai.items`와 외부 서비스 상세도 채우세요.
- 제3자 제공이 없으면 `third_party_provided`를 false, `third_parties`를 []로 둡니다. 제공하면 true로 바꾸고 아래 형식으로 기관마다 하나씩 적습니다.

```json
{"recipient":"제공받는 기관","items":["항목"],"purpose":"이용 목적","retention":"보유 기간","refusal":"거부 절차","impact":"거부 시 불이익"}
```

- `school_review`에는 동의 확인 시점과 방법, 미동의 시 대체 활동, 실제 확인일과 증빙 위치를 적습니다. 모르는 값은 null로 남기세요. 빈 배열은 외부 서비스 등이 없다는 뜻입니다.

## 생성된 파일 9개

| 쓰임 | 파일 |
|---|---|
| 웹앱 하단 | `footer_snippet.html`의 내용을 웹앱 하단에 붙이고 같은 경로에 `terms.html`, `privacy.html`을 둡니다. |
| 게시 전 문안 검토 | `terms.md`, `privacy.md` |
| 가정통신문 | `학부모_개인정보_동의서.hwpx`, `학부모_개인정보_동의서.md` |
| 에듀집·학운위 | `심의_체크리스트.hwpx`, `심의_체크리스트.md` |

[독서 기록장 결과](examples/sample-output/)와 [타이머 결과](examples/minimal-output/)를 비교해 보세요. 모든 기관과 연락처는 가상입니다. `assets/layout.zip`은 한글 문단과 표를 만드는 데 필요합니다. `.hwpx` 파일은 자동 검사로 파일 구조와 표를 확인했지만, 한컴오피스 한글에서 직접 열어 본 것은 아닙니다. 배부 전에 한글에서 열어 표와 서명란, 쪽 나눔을 확인하세요.

`tests/` 폴더에는 예시 프로필로 9개 파일을 만들어 확인하는 시험 코드가 있습니다. 생성기를 고쳤다면 이 폴더에서 `python3 -m unittest discover -s tests`를 실행하세요.

게시하거나 배부하기 전에 **[확인 필요]**를 검색해 실제 학교 연락처·보유기간·증빙 위치를 채우고 실제 앱 동작과 대조하세요. [작성 기준](references/legal-rules.md)에 따라 정규 교과·개인정보 처리 여부별 심의 대상과 동의 필요 여부를 점검하고, 개인정보를 수집하지 않는 앱은 동의서 서명란을 배포하지 마세요.

## 함께 조합해서 쓰는 저장소

필요한 도구만 골라 조합해 쓸 수 있습니다.

- **스타터 하네스 (`teacher-dev-harness`)** — 새 수업 웹앱을 시작할 때 쓰는 AI 공용 지침 3종(`AGENTS.md`·`CLAUDE.md`·`GEMINI.md`), `project-profile.json` 템플릿, 공유 전 보안·개인정보 자동 점검기. → https://github.com/actafoo/teacher-dev-harness
- **현장 도우미 웹앱 (`teacher-dev-helper`)** — 학운위 심의·개인정보 보호·유출 사고 대응 안내와 포스터 8장. → https://actafoo.github.io/teacher-dev-helper/ (저장소: https://github.com/actafoo/teacher-dev-helper)
