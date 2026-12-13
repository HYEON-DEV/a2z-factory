# ingress-nginx 함정

### `use-forwarded-headers`를 켜면 신뢰 범위 기본값이 전체(`0.0.0.0/0`)다
- 언제 드러나나: `use-forwarded-headers`(기본 `false`)를 켜면 앞단이 보낸 X-Forwarded-*를 믿는데, 누구를 믿을지 정하는 `proxy-real-ip-cidr` 기본값이 `0.0.0.0/0`이다. 클라이언트가 직접 보낸 위조 헤더까지 믿게 된다.
- 확인: 컨트롤러 ConfigMap의 두 값. 켤 때는 `proxy-real-ip-cidr`를 실제 로드밸런서 대역으로 좁힌다. 위조 헤더를 넣은 요청으로 확인한다.
- 단계: architect, ship, verify
- 근거: 문서 확인 (ingress-nginx ConfigMap 문서, 2026-12-14)

### 요청 본문 상한 기본값은 1MB다
- 언제 드러나나: `proxy-body-size` 기본 `1m`. 파일 업로드·큰 JSON이 앱에 닿기 전에 413으로 끊긴다. 로컬에서는 인그레스가 없어 안 보인다.
- 확인: 컨트롤러 ConfigMap 또는 Ingress 어노테이션. 업로드 상한은 앱과 인그레스 양쪽에 같은 값으로 둔다.
- 단계: architect, ship
- 근거: 문서 확인 (ingress-nginx ConfigMap 문서, 2026-12-14)

### 업스트림 읽기 타임아웃 기본값은 60초다
- 언제 드러나나: `proxy-read-timeout` 기본 60초. 오래 걸리는 요청, SSE, 응답 없는 WebSocket이 60초에 끊긴다. 앱 타임아웃보다 짧으면 앱은 성공했는데 사용자는 실패를 본다.
- 확인: 긴 작업은 비동기로 바꾸거나 경로별 어노테이션으로 늘린다. 앞단 로드밸런서의 유휴 타임아웃도 같이 본다.
- 단계: architect, ship
- 근거: 문서 확인 (ingress-nginx ConfigMap 문서, 2026-12-14)
