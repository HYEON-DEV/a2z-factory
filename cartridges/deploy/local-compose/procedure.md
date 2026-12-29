# deploy 카트리지: local-compose

서비스를 이 컴퓨터의 docker compose로 띄워 운영한다. 클라우드에 올리기 전 단계의 운영이다. 공개 주소는 없다. 형식은 `<플러그인 루트>/contracts/deploy.md`.

## 0. 전제 확인

- `docker compose version`과 `docker info`가 된다. 엔진이 꺼져 있으면 사람에게 켜 달라고 하고 멈춘다.
- 저장소 루트에 `compose.yaml`(또는 `docker-compose.yml`)이 있다. 없으면 기술 결정 절의 스택대로 만든다.
  - 웹 서비스에는 상태 확인 주소(`/health`)와 compose `healthcheck`를 둔다.
  - 포트는 `127.0.0.1:<포트>:<포트>`로 이 컴퓨터에만 연다. 모든 네트워크에 열지 않는다.
  - DB 데이터는 이름 있는 볼륨에 둔다.
  - 비밀값은 커밋하지 않는 `.env`에 두고, `.env.example`에 이름만 적는다.

## 1. runbook 채우기 (처음 한 번)

`docs/runbook.md`에 아래 네 절을 쓴다. `<포트>`, `<서비스>` 같은 값은 실제 값으로 바꾼다.

```markdown
## 배포

```bash
git switch main && git pull --ff-only
docker compose up -d --build --wait
```

## 배포 후 확인

```bash
docker compose ps --status running
curl -fsS http://127.0.0.1:<포트>/health
```

## 롤백

`deploy-*` 태그는 배포 후 확인이 통과한 버전이다. `git tag --list 'deploy-*' --sort=-creatordate`의 맨 위로 되돌린다.

```bash
git checkout <맨 위 deploy 태그> && docker compose up -d --build --wait
```

DB 마이그레이션이 있었으면 되돌리기 전에 백업에서 복구할지 사람이 정한다.

## 관측

- 웹: `curl -fsS http://127.0.0.1:<포트>/health`
- 컨테이너: `test -z "$(docker compose ps --status exited -q)"`
- DB: `docker compose exec -T <db 서비스> pg_isready -U <사용자>`
- 오류 로그: `! docker compose logs --since 24h <웹 서비스> | grep -q ' ERROR '`
```

관측 명령은 종료 코드 0이 정상이 되게 쓴다. 오류 로그 줄은 지난 24시간에 ERROR가 있으면 1이 된다.

## 2. 배포

- 사람에게 "로컬 docker compose로 <서비스>를 다시 띄울까요?"라고 묻는다.
- 승인되면 runbook "배포" 절을 실행한다.

## 3. 배포 후 확인

- runbook "배포 후 확인" 절을 실행한다.
- 통과하면 계약대로 `deploy-*` 태그를 남긴다. 배포한 PR이 있으면 `gh pr comment`로 결과를 남긴다.
- 실패하면 `docker compose logs --tail 100 <웹 서비스>`를 보여 주고 롤백을 제안한다.
