# Spring Boot 함정

### Kubernetes 위에서는 forwarded 헤더 처리가 자동으로 켜진다
- 언제 드러나나: 클라우드 플랫폼(Kubernetes 포함)에서 돌면 forwarded 헤더 전략 기본값이 `none`이 아니라 웹 서버 처리로 바뀐다. Tomcat이면 RemoteIpValve가 앱 코드보다 먼저 원격 주소·scheme을 바꾼다. 로컬에서는 꺼져 있어 차이가 안 보인다. 접속 IP 판정, 리다이렉트 URL, https 판정이 운영에서만 달라진다.
- 확인: 버전마다 속성 이름이 다르다. Boot 3.x는 `server.forward-headers-strategy`, 최신 문서는 `server.request.header.forwarded.strategy`. 쓰는 버전의 문서로 이름을 확인하고 값을 명시한다. 로컬 통합 테스트에서 `KUBERNETES_SERVICE_HOST`·`KUBERNETES_SERVICE_PORT` 환경 변수를 넣으면 같은 감지가 일어난다.
- 단계: architect, build, verify
- 근거: 문서 확인 (Spring Boot "Running Behind a Front-end Proxy Server", 2026-12-14). xff-k8s 시나리오 적대적 리뷰에서 처음 발견

### Tomcat이 신뢰하는 내부 프록시의 기본값은 사설 대역 전체다
- 언제 드러나나: `server.tomcat.remoteip.internal-proxies` 기본 정규식이 사설 대역을 신뢰한다. 사내망·VPN 사용자처럼 클라이언트도 사설 주소면 체인 전체가 신뢰되어 XFF 맨 왼쪽(위조 가능한 값)이 클라이언트 IP가 된다. 빈 값으로 두면 모든 프록시를 신뢰한다.
- 확인: 값은 CIDR이 아니라 정규식이다. 실제 프록시 주소만 맞도록 좁히고, 위조 XFF를 넣은 요청으로 판정 IP를 확인한다.
- 단계: architect, build
- 근거: 문서 확인 (Spring Boot "Customize Tomcat's Proxy Configuration", 2026-12-14). 기본 정규식의 정확한 범위는 버전별 appendix에서 확인

### `spring.jpa.open-in-view`가 기본으로 켜져 있다
- 언제 드러나나: 요청이 끝날 때까지 영속성 컨텍스트와 DB 연결을 붙잡는다. 화면·직렬화 중 지연 로딩 쿼리가 몰래 나가고, 느린 응답이 커넥션 풀을 고갈시킨다.
- 확인: 기동 로그의 open-in-view 경고. 필요 없으면 `false`로 끄고, 필요한 연관은 조회 시점에 가져온다.
- 단계: architect, build
- 근거: 일반 지식, 문서 미확인

### `@Transactional`은 같은 클래스 안의 호출에는 걸리지 않는다
- 언제 드러나나: 프록시 방식이라 같은 객체의 메서드가 자기 메서드를 부르면 트랜잭션·재시도·캐시 애노테이션이 무시된다. 테스트는 통과하고 운영에서 부분 커밋이 남는다.
- 확인: 트랜잭션 경계가 되는 메서드를 다른 빈에서 부르는지 본다. 롤백 테스트로 확인한다.
- 단계: build, verify
- 근거: 일반 지식, 문서 미확인

### Jackson은 모르는 필드를 기본으로 무시한다
- 언제 드러나나: Spring Boot가 `FAIL_ON_UNKNOWN_PROPERTIES`를 끈다. 오타 난 필드가 조용히 버려지고, 엔티티를 요청 본문에 바로 바인딩하면 보내지 말아야 할 필드(권한, 소유자)까지 채워질 수 있다.
- 확인: 요청 DTO를 엔티티와 분리하고, 계약 테스트에 모르는 필드를 넣어 본다.
- 단계: architect, build
- 근거: 일반 지식, 문서 미확인

### 컨테이너 시간대는 보통 UTC다
- 언제 드러나나: 로컬(KST)에서 맞던 날짜 경계·예약 작업이 운영에서 9시간 어긋난다.
- 확인: 저장은 UTC 시각(`Instant`, `timestamptz`), 표시할 때만 변환. 예약 작업의 zone을 명시한다.
- 단계: architect, build, operate
- 근거: 일반 지식, 문서 미확인
