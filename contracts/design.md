# design 슬롯 계약

어떤 카트리지를 끼우든 이 계약을 채워야 끝난다.

- 읽는 것: 기능 스펙(`docs/spec/<기능>.md`, 승인된 것), 목차 `docs/spec.md`, `DESIGN.md`·`PRODUCT.md`(있으면), 기존 화면 코드(있으면), 기본 원칙 `contracts/principles.md`
- 남기는 것:
  - 기능 스펙의 "화면" 절 (아래 형식). 기능마다 다른 것을 쓴다.
  - `DESIGN.md`: 서비스 전체의 디자인 기준. 처음이면 만들고, 이번 안이 기준을 바꾸면 고친다. 형식은 Impeccable 형식이다.
  - `PRODUCT.md`: `docs/spec.md`에서 만든 파생 파일. 사람이 읽지 않는다.
  - 목업 3안: `.a2z/tmp/mockups/<기능>/`. 버리는 파일이라 커밋하지 않는다(`.gitignore`에 `.a2z/tmp/`).
- 끝나는 조건: 사람이 안을 고름, `scripts/check-design.py`가 완료(0)

## 목업 3안

- 3안은 배치나 흐름이 서로 달라야 한다. 색만 다른 안은 한 안으로 친다.
- 안마다 다른 점을 한 줄로 적는다.
- 각 안은 한 파일로 자급자족하는 HTML이고, 정상·빈 화면·로딩·오류 상태를 모두 볼 수 있다.
- 각 안은 폭 360px과 1280px에서 깨지지 않는다.
- `DESIGN.md`가 이미 있으면 3안 모두 그 기준을 따른다. 없으면 안마다 시각 방향을 달리 제안하고, 고른 안의 방향이 `DESIGN.md`가 된다.
- `.a2z/tmp/mockups/<기능>/index.html`에 세 안의 링크와 다른 점 한 줄씩을 모은다.

## 기능 스펙의 "화면" 절

`scripts/check-design.py`가 읽는다. 꼬리표는 글자 그대로 쓴다. "기술 결정" 절 앞에 둔다.

```markdown
## 화면

- 고른 안: <A/B/C와 한 줄 설명>
- 이유: <왜 이 안인가. 사람이 한 말을 그대로>
- 버린 안: <다른 두 안과 버린 이유>
- 반응형: <기준 폭, 좁은 화면에서 바뀌는 것>
- 접근성: <키보드 조작, 색 말고도 알리는 방법, 대비, 화면 낭독기가 읽는 이름>

| 상태 | 보이는 것 |
|---|---|
| 정상 | ... |
| 빈 화면 | ... |
| 로딩 | ... |
| 오류 | ... |
```

해당 없는 상태는 `해당 없음: <이유>`로 쓴다.

## DESIGN.md 최소 조건

Impeccable `document` 형식을 따른다. 검사는 아래만 본다.

- 맨 위 YAML 머리말에 `name`, `colors`, `typography`
- 본문 제목 `## Colors`, `## Typography`, `## Components`, `## Do's and Don'ts`

권장 전체 형식: 머리말에 `rounded`, `spacing`, `components` 토큰을 두고, 본문은 Overview, Colors, Typography, Layout, Elevation & Depth, Shapes, Components, Do's and Don'ts 순서.

## 사람에게 보여 주는 것

고르기 전:

```
목업: .a2z/tmp/mockups/<기능>/index.html (브라우저로 열어 둠)
A: <다른 점 한 줄>
B: <다른 점 한 줄>
C: <다른 점 한 줄>
추천: <안>와 이유 한 줄
```

이어서 고를 안과 고칠 곳을 묻는다.

고른 뒤:

```
고른 안: <안>   파일: docs/spec/<기능>.md "화면", DESIGN.md
DESIGN.md: 새로 만듦 / 바뀐 것 <한 줄> / 그대로
카트리지: <이름>
계약 검사: 완료 / 형식 오류(<이유>)
```
