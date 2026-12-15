---
name: operate
description: 배포된 서비스를 운영한다. setup은 알림, 장애 대응, 백업·복구(실제 복구 연습 포함), 로깅 규칙을 갖추고, report는 관측을 모아 정상·주의·확인 필요와 오늘 할 일 3개를 내고, incident는 장애를 나누고 재현하고 로그로 좁힌다. "운영 보고", "서버 괜찮아?", "장애", "백업", "/loop 24h" 같은 요청에 쓴다.
argument-hint: setup | report | incident <증상>
---

# operate 슬롯

이 스킬은 슬롯이다. 일은 카트리지가 하고, 슬롯은 카트리지를 고르고 계약을 검사한다.

플러그인 루트는 이 스킬 폴더(로드할 때 보이는 Base directory)의 두 단계 위다. 아래에서 `<플러그인 루트>`는 그 경로다.

## 1. 카트리지 고르기

서비스 저장소 루트에서 실행한다.

```bash
python3 <플러그인 루트>/scripts/cartridge.py operate --repo . [--cartridge <이름>]
```

- `kind`가 `builtin`이나 `private`면 `path`의 절차 파일을 읽고 모드(setup / report / incident) 절을 따른다. `adapter`면 어댑터를 따른다.
- 종료 코드가 2면 출력된 오류를 보여 주고 멈춘다.

## 2. 계약

`<플러그인 루트>/contracts/operate.md`를 읽는다.

## 3. 계약 검사 (setup 뒤)

```bash
python3 <플러그인 루트>/scripts/check-operate.py --repo .
```

- `형식 오류`(2): 카트리지 setup 절로 돌아가 채운다.
- `미완`(1): 복구 연습이 실패했거나 오래됐다. 그대로 알리고, 다시 연습할지 묻는다.
- `완료`(0): setup이 끝났다고 말한다.

report와 incident는 계약 검사 대신, 검사가 미완이나 형식 오류면 보고 맨 앞에 한 줄로 알린다.

## 4. 사람에게 보여 주기

계약의 모드별 "사람에게 보여 주는 것" 형식만 보여 준다. 사람에게 하는 말은 사용자가 쓰는 언어로 한다.
