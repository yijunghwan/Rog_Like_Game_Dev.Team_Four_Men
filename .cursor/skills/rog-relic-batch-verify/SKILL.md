---
name: rog-relic-batch-verify
description: Resumes and verifies approved Unreal relic content batches in the Rog project. Use for interrupted relic implementation, saved BP/DA validation, PIE effect checks, and verification-document updates.
disable-model-invocation: true
---

# 유물 묶음 재개·검증

1. 기존 유물 담당자의 루트 `유물_작업검증.md`와 프로젝트의 `Docs/History/작업_기록_검증.md`를 실제로 읽고 현재 작업·금지 범위를 확인한다. `Docs/Content/Relics`는 보조 참고 자료다. 이후 **각** 쉘·스크립트·빌드·테스트·Unreal·Git 호출 전에 작업 기록을 다시 읽는다. 파일 읽기 자체는 예외다.
2. `Docs/AI/AI전용.md`, `TEAM_DEVELOPMENT_RULES.md`, 해당 `Docs/Guides`와 `Scripts/Relics/README.md`를 참고한다. 현재 실행 가능한 노드는 공개 헤더와 구현에서 확인한다.
3. Git 변경을 확인하고 기존 사용자 맵·캐릭터 에셋을 보존한다. 캐릭터·공통 시스템·C++를 유물 작업에 섞지 않는다. 필요한 공통 기능은 담당자 요청 사항으로 기록한다.
4. `Scripts/Relics/relic_manifest.json`의 N번호·예약 Item Id·T1~T4·승인 효과와 생성기 대상을 맞춘다. 미확정 수치나 게임 규칙은 질문하고, 무관한 확정 작업은 진행한다.
5. 에셋 생성 뒤 별도 Unreal 프로세스에서 해당 생성기의 `--check`를 실행한다. BP 컴파일, DA·아이콘·픽업 참조와 전체 카탈로그 결과를 읽는다. 종료 코드와 성공 보고서를 함께 확인한다.
6. 동작 변경은 저장하지 않는 임시 PIE 월드에서 공개 AR API로 검증한다. 피해·비용·발동 간격·세트 조건·추가 피해 연쇄·범위/장애물·시간 만료와 해제를 확인한다. 시간 효과에는 Pause 검사를 포함한다. 시험 액터와 벽의 실제 XY/Z 위치부터 확인한다.
7. `Saved/Relics` 보고서의 `success`, 실패 내용과 실제 체크를 읽는다. 컴파일·파일 생성·PIE 수치 검증·사람의 화면/입력 검증·VFX 제작을 구분해 기록한다. 통과한 검사는 변경이나 새 실패가 없으면 반복하지 않는다.
8. 실행 전에 검증 문서를 읽고, 현재 상태·검증 근거·대기 항목·다음 묶음을 갱신한다. 승인 효과 변경은 기획 원본·manifest·DA 설명·엑셀에서 해당 항목만 동기화한다.
9. `ArtSource`의 실제 추적 파일이 없는지와 ignore 규칙을 확인한다. 원본을 Git·외부 업로드에 포함하지 않는다. 사용자 공유 요청이 있을 때만 사용자가 지정한 작업 브랜치에서 update 대상 PR을 준비하고 팀 버전 규칙을 따른다.

최종 보고: 구현한 N번호와 세트 단계, 실제 통과한 검증, 남은 VFX/수동 확인, 배치 경로, 다음 작업을 간결히 알린다. 중단 이후에는 검증 문서와 최신 보고서에서 이어가며 처음부터 재생성하지 않는다.
