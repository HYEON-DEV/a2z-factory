# a2z-flow

혼자서 서비스 하나를 기획부터 운영까지(A to Z) 만들고 굴리기 위한 Claude Code 플러그인입니다.

- 사람에게 오는 것은 세 가지뿐입니다: 판단이 필요한 질문, 위험한 변경, 결과와 증거.
- 모든 결정에는 이유가 붙고, 결정은 기능 스펙에 남습니다. git 이력이 곧 결정의 역사입니다.
- 단계마다 읽는 것·남기는 것·끝나는 조건(슬롯)이 정해져 있습니다. 실제로 일하는 스킬(카트리지)은 바꿔 끼울 수 있습니다.

설계: [`docs/design/2026-12-09-a2z-flow-design.md`](docs/design/2026-12-09-a2z-flow-design.md)

## 지금 있는 것

| 단계 | 상태 |
|---|---|
| `/a2z-flow` | 0.13.0: 하고 싶은 일을 말하면 실제 상태를 확인해 맞는 단계로 보내고, 사람이 정할 곳까지 이어 간다 |
| start | 0.12.0: 새 서비스를 대화로 시작한다. 문제를 실제로 확인하고, 방식을 비교해 고르고, 목적·만들 기능 순서를 `docs/spec.md` 한 장에 정한다 |
| intake | 0.9.0: 이슈나 글 요청을 종류·위험·단계로 가르고, 같은 일·너무 큰 일을 걸러 브랜치·worktree·기능 스펙 뼈대를 연다. PR이 병합되면 이슈가 닫힌다 |
| spec | 0.3.0: 필요한 것만 묻는 인터뷰, 요구·결정·이유, 기대값과 경계 조건, 실행 환경·스택·비기능 전제, 승인 상태, 계약 검사 |
| architect | 0.2.0: 전제 목록, 관점 24개 점검표, 스택별 함정 목록, 방안 비교, 실측, 다른 모델의 적대적 리뷰, 계약 검사 |
| design | 0.4.0: 목업 3안을 보고 고르기, 화면 상태·반응형·접근성, DESIGN.md(Impeccable 형식). 카트리지 `default`, `impeccable` |
| build | 0.5.0: 기대값을 먼저 테스트로(번호로 추적), 실패 확인 후 구현, 테스트 약화 감시, 커밋은 제안만 |
| verify | 0.6.0: 테스트 재실행, 주장 종류별 증거(단위·통합 테스트, 화면 캡처, 로그), 다른 모델의 적대적 리뷰, PR 본문 초안 |
| ship | 0.7.0: 출시 전 보안·미리보기·성능 점검, 출시 판단 세 칸, PR 만들기(병합은 사람) |
| deploy | 0.8.0: 배포 방법을 처음 한 번 묻고 카트리지로 기록, 배포·배포 후 확인·롤백·관측을 runbook에. 카트리지 `local-compose`, `default`(직접 적은 명령), `none` |
| operate | 0.8.0: setup(알림·장애 대응·백업과 실제 복구 연습·로깅 규칙), report(정상·주의·확인 필요와 할 일 3개), incident |
| 가드레일 훅 | 0.7.0: 배포·삭제·DB 변경·강제 푸시·병합 명령은 실행 전에 확인 요청 |
| next | 0.11.0: 열린 worktree마다 스펙·계약 검사·PR을 읽어 다음 단계를 정하고, 지금 할 일을 세 개까지 고른다. 읽기만 한다 |

## 설치

```bash
# 마켓플레이스 등록 (한 번)
claude plugin marketplace add HYEON-DEV/a2z-flow

# 쓸 저장소 안에서, 그 저장소에만 설치
claude plugin install a2z-flow@a2z-flow --scope project   # 저장소에 설정이 커밋됨
claude plugin install a2z-flow@a2z-flow --scope local     # 나에게만
```

설치하지 않고 한 세션만 써 보려면:

```bash
claude --plugin-dir /path/to/a2z-flow
```

## 구조

```
skills/<슬롯>/SKILL.md         슬롯: 카트리지를 고르고 계약을 검사한다
contracts/<슬롯>.md            슬롯 계약: 읽는 것 · 남기는 것 · 끝나는 조건 · 결과 형식
cartridges/<슬롯>/<이름>/      카트리지: 실제로 일하는 절차 (default가 기본)
adapters/<이름>.md             외부 스킬을 카트리지로 끼우는 지침
scripts/check-<슬롯>.py        계약 검사 (0 완료 · 1 미완 · 2 형식 오류)
traps/                         스택별 함정 목록
```

카트리지 바꾸기: 서비스 저장소에 `.a2z/cartridges.yml`을 두고 `<슬롯>: <카트리지>`를 한 줄씩 씁니다. 없으면 `default`입니다. 한 번만 바꿀 때는 호출 인자 `--cartridge <이름>`을 씁니다.

```yaml
spec: default
design: impeccable
```

## 시작하기

단계 이름을 몰라도 됩니다. 하고 싶은 일을 그대로 말하면 상태를 확인해 맞는 단계로 보냅니다.

```
/a2z-flow 로그인 제한 구현 끝났어. 검증해서 배포하자
/a2z-flow                      # 지금 할 일 보기
```

승인, 커밋, PR 만들기, 병합, 배포에서는 멈춰서 묻습니다. 아래처럼 단계를 직접 불러도 됩니다.

새 서비스는 대화로 시작합니다. GitHub 이슈나 저장소가 없어도 됩니다.

```
/a2z-flow:start <만들고 싶은 것이나 불편한 점>
```

방식과 만들 기능 순서가 정해지면, 기능마다 작업을 하나씩 엽니다. 이미 있는 서비스는 여기서 시작합니다. 글과 이슈 번호를 모두 받습니다.

```
/a2z-flow:intake <요청 글 또는 이슈 번호>
```

그다음은 열린 worktree에서 spec → design → architect → build → verify → ship 순서입니다. 순서를 모르겠으면 `/a2z-flow:next`를 부릅니다.

## spec 쓰기

```
/a2z-flow:spec <요청 또는 이슈 번호>
```

결과는 `docs/spec/<기능>.md`에 남습니다. 승인하면 상태가 `승인 (날짜)`로 바뀝니다.

## design 쓰기

```
/a2z-flow:design docs/spec/<기능>.md
```

목업 3안이 `.a2z/tmp/mockups/<기능>/`에 생기고 브라우저로 열립니다(커밋하지 않음). 고른 안은 기능 스펙의 "화면" 절에, 서비스 디자인 기준은 `DESIGN.md`에 남습니다.

Impeccable 카트리지를 쓰려면 그 서비스 저장소에만 설치합니다.

```bash
npx impeccable install -y --providers=claude --scope=project
echo "design: impeccable" >> .a2z/cartridges.yml
```

## build 쓰기

```
/a2z-flow:build docs/spec/<기능>.md
```

스펙이 승인되고 미확인이 없어야 시작합니다. 기대값 번호(`E1`…)를 테스트에 적어 추적하고, 테스트 명령은 서비스 `CLAUDE.md`의 `- 테스트: <명령>` 줄을 씁니다. 커밋은 하지 않고 메시지만 제안합니다.

## verify 쓰기

```
/a2z-flow:verify docs/spec/<기능>.md --base <build 시작 커밋>
```

증거와 PR 본문 초안은 `.a2z/tmp/evidence/<기능>/`에 생깁니다(커밋하지 않음). 화면 증거는 Playwright MCP로 찍습니다. 그 서비스 저장소에만 붙입니다.

```bash
claude mcp add playwright --scope project -- npx -y @playwright/mcp@0.0.87 --headless --isolated --output-dir .a2z/tmp/playwright
```

없으면 화면 행은 "미실행"으로 남습니다.

## ship 쓰기

```
/a2z-flow:ship docs/spec/<기능>.md
```

병합은 사람이 합니다. push와 PR 만들기는 하기 전에 묻습니다.

## deploy 쓰기

```
/a2z-flow:deploy [PR 번호]
```

처음 부르면 배포 방법을 묻고 `.a2z/cartridges.yml`에 `deploy: <카트리지>`로 남깁니다. 이후에는 묻지 않고 그대로 배포합니다. 회사·개인 환경에 묶인 배포 방법은 공개 플러그인에 두지 않고 비공개 카트리지 폴더(`~/.a2z/cartridges/deploy/<이름>/procedure.md`)에 둡니다.

## operate 쓰기

```
/a2z-flow:operate setup              # 처음 한 번
/loop 24h /a2z-flow:operate report   # 매일 보고 (세션 안)
/a2z-flow:operate incident <증상>
```

AI API 키 없이 돕니다. 사람이 없을 때의 알림은 AI 없는 스크립트(`ops-collect.py`)와 GitHub Actions 예약 실행이 맡고, 판단과 할 일 3개는 세션에서 냅니다.

## next 쓰기

```
/a2z-flow:next
```

열린 작업이 여럿일 때 무엇부터 할지 알려 줍니다. 표만 보려면 스크립트를 바로 돌립니다(AI 없음).

```bash
python3 scripts/next.py --repo <서비스 저장소>          # --json, --no-github
```

## 가드레일 훅

플러그인을 켠 저장소에서는 배포(`fly deploy`, `vercel --prod` 등), 삭제(`rm -r`, `kubectl delete` 등), DB 변경, 강제 푸시, `gh pr merge` 같은 명령을 실행하기 전에 확인을 요청합니다(`scripts/guard.py`). 사람이 없는 실행(`claude -p`)에서는 막힙니다.

## architect 쓰기

```
/a2z-flow:architect <기능 또는 질문> [스펙 파일 경로]
```

결과는 `docs/spec/<기능>.md`의 "기술 결정" 절에 남습니다. 사람에게는 결정·이유·조건 3줄과 실측 결과만 보여 줍니다.

계약 검사는 따로 돌릴 수도 있습니다.

```bash
python3 scripts/check-start.py docs/spec.md
python3 scripts/check-intake.py docs/spec/<기능>.md      # 0 완료 · 1 미완 · 2 형식 오류 (worktree 안에서)
python3 scripts/check-spec.py docs/spec/<기능>.md
python3 scripts/check-design.py docs/spec/<기능>.md
python3 scripts/check-architect.py docs/spec/<기능>.md
python3 scripts/check-build.py docs/spec/<기능>.md --base <시작 커밋|EMPTY>
python3 scripts/check-verify.py docs/spec/<기능>.md
python3 scripts/check-ship.py docs/spec/<기능>.md
python3 scripts/check-deploy.py
python3 scripts/check-operate.py
```

## 개발

```bash
python3 -m unittest discover -s tests   # 계약 검사 테스트
claude plugin validate .
```

`tests/scenarios/`에는 architect 검증 시나리오가 있습니다. 시나리오 파일과 정답 목록(`*.expected.md`)이 짝을 이룹니다.

시나리오는 두 번 돌립니다. 함정 목록(`traps/`)을 쓴 실행과, 목록을 뺀 복사본으로 돌린 실행입니다. 목록과 정답이 겹칠 수 있어서, 뺀 실행에서 architect가 전제를 스스로 꺼내는지 따로 봅니다.

```bash
rsync -a --exclude traps --exclude .git ./ /tmp/a2z-no-traps/ && mkdir /tmp/a2z-no-traps/traps
cd <빈 폴더> && claude -p "/a2z-flow:architect scenario.md 의 요청을 설계해 줘" \
  --plugin-dir /tmp/a2z-no-traps --setting-sources project,local --permission-mode acceptEdits
```
