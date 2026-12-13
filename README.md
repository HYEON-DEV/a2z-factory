# a2z-factory

혼자서 서비스 하나를 기획부터 운영까지(A to Z) 만들고 굴리기 위한 Claude Code 플러그인입니다.

- 사람에게 오는 것은 세 가지뿐입니다: 판단이 필요한 질문, 위험한 변경, 결과와 증거.
- 모든 결정에는 이유가 붙고, 결정은 기능 스펙에 남습니다. git 이력이 곧 결정의 역사입니다.
- 단계마다 읽는 것·남기는 것·끝나는 조건(슬롯)이 정해져 있습니다. 실제로 일하는 스킬(카트리지)은 바꿔 끼울 수 있습니다.

설계: [`docs/design/2026-12-09-a2z-factory-design.md`](docs/design/2026-12-09-a2z-factory-design.md)

## 지금 있는 것

| 단계 | 상태 |
|---|---|
| architect | 0.2.0: 전제 목록, 관점 24개 점검표, 스택별 함정 목록, 방안 비교, 실측, 다른 모델의 적대적 리뷰, 계약 검사 |
| intake · spec · design · build · verify · ship · operate · next | 아직 없음 |

## 설치

```bash
# 마켓플레이스 등록 (한 번)
claude plugin marketplace add HYEON-DEV/a2z-factory

# 쓸 저장소 안에서, 그 저장소에만 설치
claude plugin install a2z-factory@a2z-factory --scope project   # 저장소에 설정이 커밋됨
claude plugin install a2z-factory@a2z-factory --scope local     # 나에게만
```

설치하지 않고 한 세션만 써 보려면:

```bash
claude --plugin-dir /path/to/a2z-factory
```

## architect 쓰기

```
/a2z-factory:architect <기능 또는 질문> [스펙 파일 경로]
```

결과는 `docs/spec/<기능>.md`의 "기술 결정" 절에 남습니다. 사람에게는 결정·이유·조건 3줄과 실측 결과만 보여 줍니다.

계약 검사는 따로 돌릴 수도 있습니다.

```bash
python3 scripts/check-architect.py docs/spec/<기능>.md   # 0 완료 · 1 미완 · 2 형식 오류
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
cd <빈 폴더> && claude -p "/a2z-factory:architect scenario.md 의 요청을 설계해 줘" \
  --plugin-dir /tmp/a2z-no-traps --setting-sources project,local --permission-mode acceptEdits
```
