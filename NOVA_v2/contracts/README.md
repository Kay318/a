# NOVA contract v2

현재 구현용 HTTP/SSE와 Named Pipe 계약이다. 모든 예시는 합성 데이터이며 실제 NOVA 함수·DB·기존 .rpt schema를 나타내지 않는다. 07 예시 스크립트는 실행용 테스트가 아니라 hash 검증용 fixture이다.

1. JSON Schema 2020-12 validator에서 상대 $ref를 schema 디렉터리 기준으로 resolve한다.
2. manifests.json의 schema와 예시를 검증한다. 성공 IPC 응답은 response_action에 해당하는 domain-payloads result schema도 검증한다.
3. device.command arguments와 configuration changes는 실제 catalog schema로 추가 검증한다. 예시 command는 demo 전용이다.
4. 소유권, run/report 결합, SHA-256, revision, 보호 코드의 의미, retry 상한, 시간과 deadline, native 상태 대조는 애플리케이션 검사이다. Schema 통과만으로 실행하지 않는다.
5. 실제 RST·DB schema와 .rpt mapping은 별도 조사·버전 고정한다.

현재 범위에는 WSS Connector 구현 및 TC Excel ingestion이 없다.
