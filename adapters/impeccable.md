# impeccable 어댑터

- 슬롯: design
- 외부 스킬: Impeccable (pbakaus/impeccable). 서비스 저장소에 프로젝트 범위로 설치한 `impeccable` 스킬. Skill 도구로 `impeccable`을 부르고 인자에 명령을 준다(예: `shape <기능>`).
- 설치 확인: 서비스 저장소에 `.claude/skills/impeccable/SKILL.md`가 있는지 본다. 없으면 아래 명령을 안내하고 멈춘다. 대신 설치하지 않는다.

  ```bash
  npx impeccable install -y --providers=claude --scope=project
  ```

  프로젝트 범위라서 스킬은 그 저장소의 `.claude/skills/impeccable`, 편집 훅은 `.claude/settings.local.json`에만 들어간다. 사용자 범위(`--user`)로 설치하지 않는다. 다른 저장소에 영향을 주지 않기 위해서다. 설치 후 Claude Code를 다시 열어야 스킬이 보인다.

## 부르는 법

기본 카트리지 절차(`cartridges/design/default/procedure.md`)를 바탕으로, 아래 단계만 Impeccable로 바꾼다.

1. **읽기**: 기본 카트리지 1단계 그대로.
2. **PRODUCT.md**: 기본 카트리지 2단계 그대로 `docs/spec.md`에서 만든다. Impeccable `init`은 부르지 않는다. 같은 내용을 사람에게 다시 묻게 되기 때문이다. 만든 파일은 Impeccable이 그대로 읽는다.
3. **화면 계획**: `impeccable` 스킬을 `shape <기능 이름>: <기능 스펙 경로>` 인자로 부른다. shape가 묻는 것 가운데 기능 스펙에 이미 답이 있으면 그 답을 쓰고, 사람에게 다시 묻지 않는다. 나온 UX 계획에서 화면 구조 후보를 뽑는다.
4. **목업 3안**: 기본 카트리지 3단계로 만든다. 세 안의 배치·흐름 차이는 3단계의 화면 구조 후보에서 고른다.
5. **고르기**: 기본 카트리지 4단계 그대로.
6. **점검**: 고른 안 파일에 대해 `impeccable` 스킬을 `critique .a2z/tmp/mockups/<기능>/<안>.html`, 이어서 `audit .a2z/tmp/mockups/<기능>/<안>.html`로 부른다.
7. **기록**: 기본 카트리지 5단계로 쓴다. 덧붙여:
   - critique·audit의 지적 가운데 서비스 전체에 해당하는 것은 `DESIGN.md`의 Do's and Don'ts에 넣는다.
   - 기능 하나에 해당하는 것은 "화면" 절에 `- 점검: <critique 점수와 주요 지적 한두 개>` 줄로 남긴다. 고칠 것은 build 단계가 구현하면서 반영한다.

## 편집 훅

Impeccable을 설치하면 편집 훅이 UI 파일을 쓸 때마다 탐지기를 돌린다.

- 고른 안과 실제 화면 코드에 대한 지적은 고친다.
- 고르기 전의 목업, 고른 뒤 버린 안에 대한 지적은 고치지 않는다. 버리는 파일이다. 3안을 만들 때 나온 지적 가운데 서비스 전체에 해당하는 것만 `DESIGN.md` Do's and Don'ts에 반영한다.

## 옮겨 적는 법

| Impeccable이 내는 것 | 계약에서 쓰는 곳 |
|---|---|
| `shape`의 UX 계획 | 목업 3안의 배치·흐름 차이. 파일로 남기지 않는다 |
| `critique` 점수·지적 | "화면" 절의 `- 점검:` 줄, 서비스 전체 지적은 DESIGN.md Do's and Don'ts |
| `audit` 지적(접근성·성능·반응형) | "화면" 절의 접근성·반응형 줄을 고치거나 `- 점검:` 줄 |
| `PRODUCT.md`·`DESIGN.md` 형식 | 계약과 같은 형식이라 그대로 쓴다 |

## 이 어댑터로 안 되는 것

- **목업 3안 생성**: Impeccable은 완성 화면 여러 안을 만드는 도구가 아니다. `generate`·`live`는 이미 있는 화면의 요소 변형이다. 그래서 3안은 기본 카트리지 단계로 만든다.
- **화면이 아직 없는 서비스의 `document`**: `document`는 코드에서 DESIGN.md를 뽑는다. 첫 기능에서는 코드가 없으므로 기본 카트리지 5단계로 DESIGN.md를 만든다. 화면 코드가 생긴 뒤에는 `document`로 DESIGN.md를 코드와 맞출 수 있다.
