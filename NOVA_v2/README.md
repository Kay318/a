# NOVA AI Agent 설계 패키지 v2.0

2026년 11월 30일 인터뷰 반영본.

- 01 요구사항 정의서: 범위, 수용기준, 시험과 WBS
- 02 시스템 아키텍처: 로컬 구성, 모듈과 정책, 실제 연동 조사 항목
- 03 다이어그램: 구성·시퀀스·상태·보호 경계 12개
- 04 통신 상태 상세명세: HTTP/SSE·Pipe·JSON·상태·오류
- contracts: JSON Schema 7개, 합성 예시 33개, 전체 상태 edge와 guard, 설정 예시
- diagrams: 수정 가능한 Mermaid 원문 12개

각 문서의 DOCX와 Markdown은 같은 내용이다. DOCX 그림은 가독성을 위한 렌더이며 수정 가능한 도형 원문은 Mermaid 파일이다.

확정 범위는 로컬 Agent 우선, 초기 추가 승인 없음, 선택 테스트 스크립트 하나만 수정, IBD 검증과 합격 기준 불변, 최초 실행 후 재시험 최대 3회이다. RST와 SQLite 2종만 개발 지식으로 사용하고 TC Excel은 구현하지 않는다. 중앙 서버용 Connector 등은 현재 구현하지 않는다.

계약의 command와 DTO는 제안된 신규 애플리케이션 구조이며 실제 NOVA 함수·DB 테이블·기존 rpt 필드는 TBD mapping으로 연결한다. v1 통합본 대신 이 v2 패키지를 구현 기준으로 사용한다.
