# deploy 카트리지: none

아직 배포하지 않는다. 출시는 목표가 아니라 선택이다(설계 문서). 이 카트리지는 그 결정을 기록만 한다.

1. `.a2z/cartridges.yml`에 `deploy: none`이 있는지 확인한다. 없으면 쓴다.
2. `docs/spec.md` "여러 기능에 걸친 결정"에 "배포: 아직 하지 않음(<날짜>, 이유)"을 한 줄 남긴다.
3. 사람에게 "배포하지 않기로 기록했습니다. 배포하려면 .a2z/cartridges.yml의 deploy 줄을 바꾸고 /a2z-factory:deploy를 다시 부르세요."라고 알린다.

operate는 배포된 서비스가 없으므로 할 일이 없다.
