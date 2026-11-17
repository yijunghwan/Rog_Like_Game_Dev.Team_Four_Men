# 가시방6묶음 배치·최신 가시 게임 반영

2026-11-14. 사용자가 승인한6묶음 배치와 최신v4 수직 가시 그림을 두 방향 가시방에 적용했다.33×19m 방·중앙 출입문·중앙 보상·층 배정·저장된 시드1은 유지한다.

## 좌우 출입형 Spikes_0

화면 셀 좌표는 외벽을 포함한 왼쪽 위(0,0)부터 오른쪽 아래(32,18)까지다. 세로11m 띠6개를 x=6,10,14,18,22,26, y=4~14에 놓았다. 띠 사이3m·좌우 문 앞5m·상하 우회로3m다. 중앙 보상(16,9)은 가시 사이에 남는다.

## 상하 출입형 Spikes_1

가로11m 띠2개씩 세 관문이다. y=4에서 x=1~11/15~25, y=9에서 x=4~14/18~28, y=14에서 x=7~17/21~31이다. 각3m 틈이 왼쪽→중앙→오른쪽으로 이동한다. 문 앞3m·관문 사이4m를 확보했다. 중앙 보상은 가운데 관문의 틈에 유지한다.

기존 회전 생성 코드가 위치 인수의 순서를 혼동해 상하형 가시를 pitch90도로 세우던 문제도 발견했다. 명시적인 yaw90도로 고쳐 그림과 피해 상자가 바닥 평면에서 함께 회전하도록 했다. 다른 방의 회전은 변경하지 않았다.

## 그림과 판정

한 묶음은 기존11×1m다. 한 방6묶음·66개1m 모듈·594개 가시로 내부527m²의 약12.5%를 차지한다. 각1×1m에는3×3 가시9개가 있다. 바닥은32×32px, 전체 프레임은 윗부분 투명 여유를 포함해32×64px이며32px/m로 표시한다. 바닥 중심 피벗은 로컬(16,48), 최대 수직 노출은16px다. 바닥 철판·반짝임·미리 노출되는 전조는 없다.

주기는3초,0~0.8초와1.2~3초는 구멍만,0.8~1.2초는 상승/유지/수납이다.20fps 프레임 순서는0×16,1×1,2×1,3×4,2×1,1×1,0×36이다. 최대체력10%·한 번 솟을 때 한 번·플레이어 대상의 기존 피해 그래프는 변경하지 않았다.

## 저장 에셋과 제작 코드

- 기존 변경: `/Game/Game/Maps/Variants/BP_Layout_Spikes_0`, `BP_Layout_Spikes_1`, `BP_FloorSpikes`.
- 새 런타임 아트: `/Game/Game/Maps/Variants/Art/Spikes3x3/`의 텍스처1·스프라이트4·플립북1. 기존 TrapCliff 아트는 보존했다.
- 좌표 원본: `Scripts/MapDelivery/room_variant_layouts.py`. 재생성기 `create_room_variants.py`도 새 그림 참조와 명시적인 yaw 회전을 사용한다.
- 적용/저장 검수: `Scripts/MapDelivery/apply_spike_placement.py`. 기본은 읽기 검수, `-ApplySpikePlacement`에서만 저장한다. 기존 모든 BP 그래프의 노드·위치·핀 연결을 보존한다.
- 실제 플레이 검증: `Scripts/MapDelivery/test_spike_placement_pie.py`. `-SpikeVariant0`은 좌우형, 기본은 상하형이다. 실제 LevelTestXY에 테스트 시드8/5를 일시 적용해 해당 방으로 이동하며 맵과 시드는 저장하지 않는다.

## 검증 결과

새 프로세스에서3BP 컴파일·6묶음 좌표·11개 그림 참조·32px/m·바닥 피벗·3초 프레임·그래프 보존을 확인했다. 실제 PIE 두 방향 모두 통과했다.6개 액터/66개 그림의 바닥 정렬, 안전 경로의 실제 캡슐 이동, 문·보상 비침범, 미니맵,6묶음 각각의10%피해와 중복 피해 차단, 일시정지, 방 퇴장 시 제거·재입장 시6개만 재생성, 플레이어 생존을 확인했다. 휴식·솟음 실제 화면도 확인했다. 최종 두 PIE 로그에서 Blueprint Runtime Error·LogScript Warning·Blueprint/Python Error는 없었다.

Content/Source/Config 기존6686개 중 대상3BP만 변경됐고 나머지6683개는 해시가 같다. 새 파일은 런타임 아트6개뿐이다. 다른 방·타일맵·맵·DA·N002·Source/Config는 보존했다. ArtSource 원본은 Git 추적0·ignore 유지. 버전 변경·커밋·푸시·패키징은 하지 않았다.

검증 근거: `Saved/SpikePlacement_20261114/{apply.json,reload.json,pie-0.json,pie-1.json,scope.json,final-summary.json}`. 실제 화면은 같은 폴더의 `Spikes_0/1_Rest.png`, `Spikes_0/1_Raised.png`다. 이전 `ArtSource/Production/20261114/SpikeRoom_PlacementPlan_v1` 자료는 승인 전 오프라인 합성 기록으로 보존했다.
