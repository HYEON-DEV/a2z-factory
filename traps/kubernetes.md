# Kubernetes 함정

### Service의 `externalTrafficPolicy` 기본값 `Cluster`는 출발지 주소를 바꾼다
- 언제 드러나나: NodePort·LoadBalancer Service로 들어온 요청이 다른 노드의 파드로 넘어가면서 SNAT된다. 앱이 보는 원격 주소는 클라이언트가 아니라 노드 주소다. 접속 IP 기반 기능이 전원 같은 IP로 판정한다.
- 확인: `kubectl get svc -o yaml`의 `externalTrafficPolicy`. `Local`이면 주소는 보존되지만 파드 없는 노드로 온 트래픽은 버려진다. 종단에서 실제 판정 IP로 확인한다.
- 단계: architect, verify
- 근거: 일반 지식, 문서 미확인

### NetworkPolicy는 CNI가 집행할 때만 효과가 있다
- 언제 드러나나: 정책을 만들어도 CNI가 지원하지 않으면(예: flannel 단독) 아무것도 막지 않는다. 오류도 나지 않는다.
- 확인: 클러스터 CNI 종류 확인, 막혀야 할 파드에서 실제로 연결해 본다.
- 단계: architect, ship, verify
- 근거: 일반 지식, 문서 미확인

### ConfigMap·Secret을 환경 변수로 넣으면 바꿔도 재시작 전까지 반영되지 않는다
- 언제 드러나나: 설정만 바꾸고 배포가 끝났다고 생각한다. 파드마다 재시작 시점이 달라 신구 값이 섞인다.
- 확인: 설정 변경 절차에 롤링 재시작을 넣는다. 볼륨 마운트는 지연 반영되지만 앱이 다시 읽어야 한다.
- 단계: ship, operate
- 근거: 일반 지식, 문서 미확인

### liveness 프로브가 외부 의존(DB 등)을 보면 장애가 재시작 폭풍이 된다
- 언제 드러나나: DB가 잠깐 느려지면 모든 파드가 동시에 재시작되어 장애가 커진다.
- 확인: liveness는 프로세스 자체만, 의존성은 readiness로. 프로브 경로는 인그레스로 노출하지 않는다.
- 단계: architect, ship
- 근거: 일반 지식, 문서 미확인

### 파드 종료 중에도 잠깐 요청이 들어온다
- 언제 드러나나: 종료 신호와 엔드포인트 제거가 동시에 진행되어, 롤링 배포 때 일부 요청이 연결 오류로 끝난다.
- 확인: 앱의 graceful shutdown 설정, 필요하면 preStop 지연. 배포 중 부하를 걸어 오류율을 본다.
- 단계: ship, verify
- 근거: 일반 지식, 문서 미확인

### 메모리 limit을 넘으면 예외 없이 OOMKilled다
- 언제 드러나나: JVM 힙만 맞추고 비힙·스레드·네이티브 메모리를 계산하지 않아 파드가 조용히 죽고 재시작된다.
- 확인: `kubectl describe pod`의 종료 사유, JVM은 컨테이너 비율 기반 힙 설정. 부하 상태의 실제 사용량을 본다.
- 단계: ship, operate
- 근거: 일반 지식, 문서 미확인
