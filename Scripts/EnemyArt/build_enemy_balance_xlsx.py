"""Build Docs/Content/Enemies/ENEMY_BALANCE.xlsx from the read-only dumps
(Saved/EnemyAnimRun/enemy_stats.json, boss_vars.json). Yellow cells = values the designer edits.
Run with normal Python: python Scripts/EnemyArt/build_enemy_balance_xlsx.py
"""
import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'Docs/Content/Enemies/ENEMY_BALANCE.xlsx'
stats = json.loads((ROOT / 'Saved/EnemyAnimRun/enemy_stats.json').read_text(encoding='utf-8'))
bvars = json.loads((ROOT / 'Saved/EnemyAnimRun/boss_vars.json').read_text(encoding='utf-8'))
tunables = json.loads((ROOT / 'Saved/EnemyAnimRun/enemy_tunables.json').read_text(encoding='utf-8'))

FAMILIES = {  # variable groups a monster type actually uses (BP variables only, runtime state excluded)
    'melee': ['MeleeHitLifetime'],
    'combo': ['ComboLungeSpeed', 'ComboLungeTime'],
    'dash': ['DashSpeed', 'DashDistance', 'DashMaxSeconds', 'DashHitRadius', 'DashLineWidth'],
    'leap': ['LeapMaxDistance', 'LeapLandRadius', 'LeapDuration', 'LeapHeight'],
    'archer': ['AimLineWidth', 'ArrowSpeed', 'ArrowMaxDistance', 'ShotInterval'],
    'lob': ['LobRadius', 'LobFlightTime', 'LobArcHeight', 'LobZoneLifetime', 'LobSlowPercent'],
    'tornado': ['TornadoRadius', 'TornadoPullRadius', 'TornadoLifetime', 'TornadoSpawnOffset', 'TornadoMoveSpeed',
                'TornadoPullSpeed', 'TornadoDamageCoef'],
    'shaman': ['FireballSpeed', 'FireballMaxDistance', 'FireballBurnCoef', 'LightningStun'],
    'guard': ['ParryStunSeconds', 'ParryStunDuration'],
    'water': ['WaterShots', 'WaterAngleStep', 'WaterBallSpeed', 'WaterBallLifetime', 'WaterTeleLength', 'WaterTurnCount', 'WaterTurnDistance'],
}
USES = {
    'Ch1/BP_Goblin': ['melee'], 'Ch1/BP_Goblin_Archer': ['archer'], 'Ch1/BP_Blue_Slime': ['dash'],
    'Ch1/BP_Wolf': ['melee', 'leap'], 'Ch1/BP_Boss_Wolf': ['melee', 'combo', 'dash', 'leap'],
    'Ch2/BP_Ork': ['melee', 'combo'], 'Ch2/BP_Ork_Archer': ['archer'], 'Ch2/BP_Ork_Shaman': ['shaman', 'water', 'tornado'],
    'Ch2/BP_Green_Slime': ['dash'],
    'Ch3/BP_StoneGolem': ['melee'], 'Ch3/BP_Golem_Archer': ['archer'], 'Ch3/BP_purple_Slime': ['dash'],
    'Ch3/BP_GiantStoneGolem': ['melee', 'guard'],
}
FAMILY_KO = {'water': '튕기는 물', 'melee': '근접', 'combo': '연타', 'dash': '돌진', 'leap': '도약', 'archer': '활', 'lob': '물 공 투척',
             'tornado': '토네이도', 'shaman': '주술사 고유', 'guard': '가드·패링'}
VAR_KO = {
    'WaterShots': '물 투사체 수', 'WaterAngleStep': '물 투사체 사이 각도 (°)', 'WaterBallSpeed': '물 투사체 속도', 'WaterBallLifetime': '물 투사체 유지 (초, 벽에 튕김)', 'WaterTeleLength': '물 전조 선 길이',
    'WaterTurnCount': '물 구슬이 플레이어 쪽으로 꺾는 횟수', 'WaterTurnDistance': '꺾기 전까지 날아가는 거리 (cm, 꺾을 때마다)',
    'MeleeHitLifetime': '근접 판정 유지 (초)', 'ComboLungeSpeed': '연타 한 타마다 전진 속도', 'ComboLungeTime': '전진 시간 (초)',
    'DashSpeed': '돌진 속도', 'DashDistance': '돌진 거리 (cm)', 'DashMaxSeconds': '돌진 최대 시간 (초)',
    'DashHitRadius': '돌진 판정 반지름 (cm)', 'DashLineWidth': '돌진 전조 폭 (cm)',
    'LeapMaxDistance': '도약 최대 거리 (cm)', 'LeapLandRadius': '착지 피해 반지름 (cm)', 'LeapDuration': '체공 시간 (초)',
    'LeapHeight': '도약 높이 (그림, cm)', 'AimLineWidth': '조준선 폭 (cm)', 'ArrowSpeed': '화살 속도',
    'ArrowMaxDistance': '화살 사거리 (cm)', 'ShotInterval': '연사 간격 (초)', 'LobRadius': '물 공 피해·장판 반지름 (cm)',
    'LobFlightTime': '물 공 비행 시간 (초)', 'LobArcHeight': '포물선 높이 (cm, 200 미만 권장)', 'LobZoneLifetime': '둔화 장판 유지 (초)',
    'LobSlowPercent': '둔화 (%, 음수)', 'TornadoRadius': '토네이도 피해 반지름 (cm)', 'TornadoPullRadius': '끌림 반지름 (cm)',
    'TornadoLifetime': '유지 (초)', 'TornadoSpawnOffset': '생성 위치 (앞쪽 cm)', 'TornadoMoveSpeed': '이동 속도',
    'TornadoPullSpeed': '끌림 속도', 'TornadoDamageCoef': '틱 피해 계수', 'FireballSpeed': '파이어볼 속도',
    'FireballMaxDistance': '파이어볼 사거리 (cm)', 'FireballBurnCoef': '화상 계수', 'LightningStun': '번개 기절 (초)',
    'ParryStunSeconds': '패링 기절 (초)', 'ParryStunDuration': '패링 반격 기절 (초)',
}

FONT = 'Arial'
F = Font(name=FONT, size=10)
FB = Font(name=FONT, size=10, bold=True)
FH = Font(name=FONT, size=10, bold=True, color='FFFFFF')
FIN = Font(name=FONT, size=10, color='0000FF')
FILL_IN = PatternFill('solid', fgColor='FFF2CC')
FILL_H = PatternFill('solid', fgColor='44546A')
FILL_SEC = PatternFill('solid', fgColor='D9E1F2')
THIN = Side(style='thin', color='BFBFBF')
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

MONSTERS = [  # (BP path, floor, name, note)
    ('Ch1/BP_Goblin', '1층', '고블린 전사', ''), ('Ch1/BP_Goblin_Archer', '1층', '고블린 궁수', ''),
    ('Ch1/BP_Blue_Slime', '1층', '파랑 슬라임', ''), ('Ch1/BP_Wolf', '1층 엘리트', '늑대', ''),
    ('Ch1/BP_Boss_Wolf', '1층 보스', '늑대인간', '2페이즈: 보스세부 Phase2HpRatio'),
    ('Ch2/BP_Ork', '2층', '오크 전사', ''), ('Ch2/BP_Ork_Archer', '2층', '오크 궁수', ''),
    ('Ch2/BP_Ork_Shaman', '2층 엘리트', '오크 주술사', ''), ('Ch2/BP_Green_Slime', '2층', '초록 슬라임', ''),
    ('Ch2/BP_Boss_OrkLord', '2층 보스', '오크 로드', '2페이즈: 보스세부 Phase2HpRatio'),
    ('Ch2/BP_OrkTotem', '2층 소환물', '토템', 'AI 없음, 이동 안 함 (공격력 미사용)'),
    ('Final/BP_ArthurRainSword', '최종 소환물', '아서 검의 비 검', '땅에 박혀 플레이어만 막음, 부서질 때까지 남음 (최대체력 = 검 체력, 공격력 미사용)'),
    ('Ch3/BP_StoneGolem', '3층', '스톤 골렘', ''), ('Ch3/BP_Golem_Archer', '3층', '골렘 궁수', ''),
    ('Ch3/BP_purple_Slime', '3층', '보라 슬라임', ''), ('Ch3/BP_GiantStoneGolem', '3층 엘리트', '거대 스톤 골렘', ''),
    ('Ch3/BP_Boss_DungeonCore', '3층 보스', '던전 코어', '무적, 웨이브 처치 시 소멸 (이동속도 0 유지)'),
    ('Final/BP_Boss_Arthur', '최종 보스', '아서', '2페이즈: 보스세부 Phase2HpRatio'),
]
NAME = {m[0]: m[2] for m in MONSTERS}
SKILL = {  # (bp, AttackId) -> (스킬 이름, 설명)
    ('Ch1/BP_Goblin', 'Slash'): ('베기', '부채꼴 근접'), ('Ch1/BP_Goblin_Archer', 'Shoot'): ('화살', '직선 투사체'),
    ('Ch1/BP_Blue_Slime', 'Dash'): ('돌진', '몸통 돌진'), ('Ch1/BP_Wolf', 'Leap'): ('도약', '도약 + 착지 피해'),
    ('Ch1/BP_Wolf', 'Slash'): ('물기', '부채꼴 근접'),
    ('Ch1/BP_Boss_Wolf', 'ClawFrenzy'): ('발톱 난타', '제자리 20타 + 매번 발톱 참격'),
    ('Ch1/BP_Boss_Wolf', 'GroundSlam'): ('땅 내리치기', '주변 원형 피해 여러 번'),
    ('Ch1/BP_Boss_Wolf', 'Leap'): ('도약', '착지 원형 피해, 2페이즈 충격파 추가'),
    ('Ch1/BP_Boss_Wolf', 'Dash'): ('돌진', '연속 돌진, 적중 시 출혈'),
    ('Ch1/BP_Boss_Wolf', 'Bite'): ('기본 공격', '연타 (1페이즈 3 / 2페이즈 5)'),
    ('Ch2/BP_Ork', 'Combo'): ('연타', '부채꼴 근접 연타'), ('Ch2/BP_Ork_Archer', 'Shoot'): ('화살', '직선 투사체'),
    ('Ch2/BP_Ork_Shaman', 'Fire'): ('파이어볼', '직선 + 화상'), ('Ch2/BP_Ork_Shaman', 'Water'): ('물 공', '투척 + 둔화 장판'),
    ('Ch2/BP_Ork_Shaman', 'Wind'): ('토네이도', '직진 토네이도'), ('Ch2/BP_Ork_Shaman', 'Lightning'): ('번개', '부채꼴 + 기절'),
    ('Ch2/BP_Green_Slime', 'Dash'): ('돌진', '돌진 + 장판'),
    ('Ch2/BP_Boss_OrkLord', 'Totem'): ('토템', '토템 소환 (피해 없음)'),
    ('Ch2/BP_Boss_OrkLord', 'Curse'): ('저주 장판', '무작위 여러 곳, 지속 피해 + 스태미나 감소 (피해는 보스세부 CurseDamageCoef)'),
    ('Ch2/BP_Boss_OrkLord', 'Fire'): ('화염구', '원형 다발 연사 + 화상'),
    ('Ch2/BP_Boss_OrkLord', 'Wind'): ('토네이도', '무작위 지점, 무작위 방향 (피해는 보스세부 TornadoDamageCoef)'),
    ('Ch2/BP_Boss_OrkLord', 'Water'): ('물', '무작위 지점 피해 + 둔화 장판'),
    ('Ch2/BP_Boss_OrkLord', 'Lightning'): ('번개', '무작위 지점 피해 + 기절'),
    ('Ch2/BP_Boss_OrkLord', 'Earth'): ('토 속성', '무작위 방향 발사'),
    ('Ch3/BP_StoneGolem', 'Slash'): ('창 찌르기', '좁은 부채꼴 근접'), ('Ch3/BP_Golem_Archer', 'Shoot'): ('연사', '석궁 연사'),
    ('Ch3/BP_purple_Slime', 'Dash'): ('돌진', '돌진 + 독 장판'),
    ('Ch3/BP_GiantStoneGolem', 'Slash'): ('검 베기', '부채꼴 근접'),
    ('Ch3/BP_GiantStoneGolem', 'Guard'): ('가드', '방패, 막으면 반격 + 기절'),
    ('Ch3/BP_Boss_DungeonCore', 'Lasers'): ('회전 레이저', '여러 줄 회전 (피해는 보스세부 LaserCoef)'),
    ('Ch3/BP_Boss_DungeonCore', 'Spiral'): ('나선 탄막', '두 갈래 나선'),
    ('Ch3/BP_Boss_DungeonCore', 'LineLasers'): ('가로지르는 레이저', '무작위 줄 (피해는 보스세부 LaserCoef)'),
    ('Ch3/BP_Boss_DungeonCore', 'Concentric'): ('동심원 탄막', '원형 여러 겹'),
    ('Ch3/BP_Boss_DungeonCore', 'DropLasers'): ('내리꽂히는 레이저', '무작위 원 낙하'),
    ('Ch3/BP_Boss_DungeonCore', 'SplitOrb'): ('분열 구슬', '멈춘 곳에서 4방향 분열'),
    ('Ch3/BP_Boss_DungeonCore', 'Radial'): ('방사형 일제사격', '한 번에 원형 발사'),
    ('Final/BP_Boss_Arthur', 'Flurry'): ('난무', '날아들며 연속 베기 묶음'),
    ('Final/BP_Boss_Arthur', 'SlashStorm'): ('난도질', '무작위 베기 선 동시 판정 (피해는 보스세부 SlashCoef)'),
    ('Final/BP_Boss_Arthur', 'SwordVolley'): ('검 연사', '방 무작위 위치에 검이 차례로 떠오르고 떠오른 순서대로 플레이어에게 발사'),
    ('Final/BP_Boss_Arthur', 'EnergyBeam'): ('에너지 레이저 (2페 전용)', '선딜 동안 몸에 기 모음 → 아서 중심 레이저(BeamLength × BeamWidth), BeamWarn 뒤 BeamActive초 동안 플레이어 쪽으로 초당 BeamTurnRate°씩 회전, 0.3초마다 피해(BeamCoef). 시전 중 이동 없음(후딜 = BeamWarn + BeamActive + 0.2). 첫 사용 9999 = 1페 사용 안 함, 2페 시작 BeamP2Delay초 뒤부터'),
    ('Final/BP_Boss_Arthur', 'SafeBlast'): ('기 구체 폭발 (2페 전용)', '아서가 머리 위 구체를 SafeWarn초 동안 키우며 제자리 차징(후딜 = SafeWarn + 0.2) → 마지막 SafeThrowTime초에 방 가운데로 던짐 → 흰 섬광(SafeFlashTime) + 아래 피해구간. ''방 전체 폭발 × SafeRounds, 무작위 안전지대(초록 원) 안이면 피해 없음. 첫 사용 9999 = 1페 사용 안 함, 2페 시작 SafeP2Delay초 뒤부터. 폭발 뒤 피해구간이 (SafeTicks-1)×SafeTickInterval초 유지(SafeTickInterval마다 안전지대 밖이면 피해). 진행 중에도 다른 공격 사용(사용자 11-21)'),
    ('Final/BP_Boss_Arthur', 'ShadowHand'):('그림자 손길', '발동 뒤 PullDelay초 보라 선 전조 → 끌어당김 → PullStunDelay초 기절 전조 → 광역 기절(StunRadius), 피해 없음, 최소 사거리 안이면 사용 안 함. 후딜 ≥ PullDelay + PullStunDelay + 0.2'),
    ('Final/BP_Boss_Arthur', 'StunWave'): ('광역 기절', '원형 기절, 피해 없음'),
    ('Final/BP_Boss_Arthur', 'SwordRain'): ('검의 비', '평행 띠 칼날 (피해는 보스세부 RainCoef)'),
    ('Final/BP_Boss_Arthur', 'Feathers'): ('이기어검', '주변 소환 후 발사'),
    ('Final/BP_Boss_Arthur', 'Backstab'): ('회전 베기', '자기 중심 원(WhirlRadius)을 WhirlInterval마다 베면서 플레이어 쪽으로 이동, WhirlHits타. 후딜 ≥ WhirlHits×WhirlInterval (도중 다른 공격 안 함), 계수 = 1타'),
    ('Final/BP_Boss_Arthur', 'Crescent'): ('초승달 참격', '부채꼴 연발'),
    ('Final/BP_Boss_Arthur', 'Slash'): ('기본 베기', '1타 + 잔상 추가타'),
    ('Final/BP_Boss_Arthur', 'EnergyBall'): ('에너지 볼', '플레이어를 천천히 따라가다 일정 시간 뒤 멈춰 전조 후 폭발'),
    ('Final/BP_Boss_Arthur', 'SwordSpike'): ('검 솟구침', '플레이어 자리에 전조 → 검이 솟음, 3연속'),
    ('Ch3/BP_Boss_DungeonCore', 'ZoneBlast'): ('구역 폭발', '원을 이은 줄 폭발: 모양 무작위·밀어붙이기·안전지대·좁혀오기·X/십자 진행'),
    ('Ch3/BP_Boss_DungeonCore', 'Converge'): ('수렴 레이저', '플레이어 주변 여러 방향에서 모이는 레이저'),
}
RUNTIME = {'NextContactTime', 'BlinkIndex', 'Caster', 'DashSlashLeft', 'RingIndex', 'OrbIndex', 'DashRemaining', 'SlamIndex', 'FrenzyIndex', 'bHomeSet', 'HomeFloorZ', 'FireVolleyIndex', 'CurseEndTime',
           'ComboIndex', 'ComboRemaining', 'ComboLast', 'EarthIndex', 'LeapIndex', 'ScatterOffset', 'LightningIndex', 'SlashRound', 'BackstabIndex', 'ZoneVariant', 'RainVariant', 'TotemKind', 'bZoneApplied', 'GlobalPick', 'ConcIndex', 'SpiralShot', 'RadialOffset',
           'WaveIndex', 'AliveCount', 'bWaveActive', 'bDepleted', 'AfterImageIndex', 'CrescentIndex',
           'FeatherVolleyIndex', 'FeatherRingOffset', 'RainPick', 'RainWave', 'RainPattern', 'RainOrient', 'RainSafeX', 'RainSafeY', 'SpikeIndex', 'SpikeHitIndex', 'ZonePattern',
           'ZoneWave', 'ZoneOrient', 'ZoneSafeI', 'ZoneSafeJ', 'ConvergeWave', 'FlurryBurst', 'FlurryHit', 'SlashIndex',
           'FireHeight', 'EarthHeight', 'BulletHeight', 'CrescentHeight'}
DESC = {
    'BallContactRadius': '에너지 볼 접촉 피해 반지름', 'BallContactInterval': '에너지 볼 접촉 피해 간격 (초)',
    'RainLinger': '검의 비 원이 터진 뒤 남는 시간 (초, 0.5초마다 피해)', 'DropLinger': '내리꽂히는 레이저가 남는 시간 (초, 0.5초마다 피해)',
    'BlinkSlashCount': '아서 기본 순간이동 베기 횟수', 'BlinkSlashGap': '순간이동 베기 다음까지 (초)',
    'EnergyBallSpeed': '에너지 볼 속도', 'EnergyBallCount': '에너지 볼 수', 'EnergyBallSpread': '에너지 볼 사이 각도 (°)',
    'BallLife': '에너지 볼 폭발까지 (초)', 'BallWarn': '에너지 볼 폭발 전조 (초, 이때 멈춤)', 'BallRadius': '에너지 볼 폭발 반지름', 'BallTurnRate': '에너지 볼 방향 전환 빠르기',
    'ArthurSlashTele': '아서 기본 베기 순간이동 뒤 부채꼴 전조 (초)', 'SpikeArmCount': '검 솟구침 + 팔마다 원 수', 'SpikeArmStep': '검 솟구침 원 간격',
    'WaterShots': '물 투사체 수 (플레이어 쪽 부채꼴)', 'WaterAngleStep': '물 투사체 사이 각도 (°)', 'WaterBallSpeed': '물 투사체 속도',
    'WaterBallLifetime': '물 투사체 유지 시간 (초, 벽에 튕기며 이 시간 뒤 사라짐)', 'WaterTeleLength': '물 전조 선 길이',
    'EarthSpeedMinRatio': '토 속성 발마다 속도·사거리 최소 비율 (0.5 = 50~100% 무작위)',
    'RingCount': '도약 착지 고리 수 (첫 원 = 착지 피해 포함)', 'RingInterval': '도약 고리 사이 (초)', 'SlamHitRadius': '내리찍기 원 피해 반지름',
    'DashSlashCount': '돌진 한 번에 날리는 참격 수', 'DashSlashSpread': '(사용 안 함)', 'DashSlashInterval': '돌진 중 참격 간격 (초)',
    'ArthurMeleeReach': '아서 근접 판정 반지름 (cm, 기본 베기·잔상·기습 공통, 사거리와 별개)',
    'OrbRepeats': '분열 구슬 연속 발사 수', 'OrbRepeatGap': '분열 구슬 다음 발사까지 (초)', 'OrbRepeatWarn': '분열 구슬 반복 전조 (초)',
    'ComboHitsP1': '기본 공격 연타 수 (1페이즈)', 'ComboHitsP2': '기본 공격 연타 수 (2페이즈)',
    'ShockwaveCount': '2페이즈 도약 충격파 개수 (360°를 나눔)', 'DashChainCount': '연속 돌진 총 횟수',
    'SlamHits': '땅 내리치기 횟수', 'SlamInterval': '땅 내리치기 간격 (초)', 'SlamRadius': '땅 내리치기 반지름 (cm)',
    'FrenzyHits': '발톱 난타 타수', 'FrenzyInterval': '발톱 난타 간격 (초, 0.2 미만이면 같은 이름 피해가 막힐 수 있음)',
    'FrenzyLifetime': '발톱 난타 판정 유지 (초)', 'RoarMoveSpeedPercent': '포효 이동속도 버프 (%)',
    'RoarAttackSpeedPercent': '포효 공격속도 버프 (%)', 'BleedCoef': '출혈 틱 피해 계수 (공격력 ×)',
    'BleedDuration': '출혈 지속 (초)', 'BleedInterval': '출혈 틱 간격 (초)', 'DashDistance': '돌진 거리 (cm)',
    'ComboLungeSpeed': '연타 전진 속도', 'Phase2HpRatio': '2페이즈 진입 체력 비율 (0~1)',
    'Phase2GroggyTime': '2페이즈 진입 그로기 시간 (초, 아서 = 무적 변신 연출 시간)',
    'VolleyCount': '검 연사 검 수', 'VolleyInterval': '검 연사 소환·발사 간격 (초)', 'VolleyAim': '검 연사 떠오른 뒤 발사까지 (초)',
    'VolleySpeed': '검 연사 검 속도 (cm/s)', 'VolleyDistance': '검 연사 검 사거리 (cm)', 'VolleyEdgeMargin': '검 연사 검이 벽에서 떨어지는 거리 (cm)',
    'VolleySpawned': '(내부 계산값)', 'VolleyFired': '(내부 계산값)',
    'SafeRounds': '안전지대 폭발 반복 횟수', 'SafeZoneCount': '안전지대 수 (회차마다 새 무작위 위치)', 'SafeRadius': '안전지대 반지름 (cm)',
    'SafeWarn': '안전지대 표시 → 폭발까지 (초)', 'SafeGap': '폭발 뒤 다음 회차까지 (초)', 'SafeEdgeMargin': '안전지대가 벽에서 떨어지는 거리 (cm)',
    'SafeHitRadius': '폭발 피해 판정 반지름 (플레이어 위치 기준, cm)', 'SafeP2Delay': '2페 시작 뒤 첫 사용 가능까지 (초)',
    'SafeRound': '(내부 계산값)', 'SafeTick': '(내부 계산값)', 'SafeTicks': '피해구간 판정 횟수 (첫 판정 = 폭발 순간)',
    'SafeTickInterval': '피해구간 판정 간격 (초)',
    'WhirlRadius': '회전 베기 원 반지름 (cm)', 'WhirlHits': '회전 베기 타수', 'WhirlInterval': '회전 베기 타 간격 (초, 0.2 이상 권장)',
    'WhirlSpeed': '회전 베기 중 이동 속도 (cm/s)', 'WhirlStopDistance': '회전 베기 이동을 멈추는 플레이어와의 거리 (cm)',
    'WhirlMoveTick': '회전 베기 이동 갱신 간격 (초)', 'WhirlHit': '(내부 계산값)',
    'RainZoneCount': '검의 비 구역 수 (구역마다 검 여러 자루가 몰려 꽂혀 플레이어 통과 불가 벽)', 'RainZoneSwords': '구역 하나에 떨어지는 검 수 (첫 검 = 가운데, 나머지 = 둘레)',
    'RainZoneRadius': '검의 비 구역 반지름 (cm, 둘레 검은 이 값의 0.6 위치)', 'RainZoneJitter': '검 위치 무작위 흔들림 (cm)',
    'RainZoneSwordGap': '같은 구역 안 검이 꽂히는 간격 (초)', 'RainSwordBlockRadius': '검 한 자루가 플레이어를 막는 반지름 (cm)',
    'RainSwordStagger': '구역 사이 꽂히는 시간 차 (초)', 'RainSwordRadius': '(사용 안 함: 구역 피해 반지름 = 구역 반지름 + 막는 반지름)',
    'RainSwordCount': '(사용 안 함: 구역 수 × 구역 검 수)',
    'PullDelay': '그림자 손길 발동 뒤 끌어당기기까지 전조 (초)', 'PullTeleWidth': '그림자 손길 끌어당기기 전조 선 폭 (cm)',
    'SafeThrowTime': '기 구체를 방 가운데로 던지는 시간 (초, SafeWarn 안에 포함)', 'SafeOrbHeight': '기 구체 높이 (아서 위 cm)',
    'SafeOrbStartScale': '기 구체 처음 크기 배율 (1 = 1.5m)', 'SafeOrbEndScale': '기 구체 최종 크기 배율', 'SafeFlashTime': '폭발 때 화면 흰 섬광이 사라지는 시간 (초)',
    'SafeOrbTick': '기 구체 크기·위치 갱신 간격 (초)', 'SafeStart': '(내부 계산값)',
    'BeamLength': '에너지 레이저 길이 (cm)', 'BeamWidth': '에너지 레이저 폭 (cm)', 'BeamWarn': '레이저 발사 직전 전조 (초)', 'BeamActive': '레이저 유지 (초)',
    'BeamTurnRate': '레이저가 플레이어 쪽으로 도는 속도 (°/초)', 'BeamCoef': '레이저 0.3초마다 피해 계수 (공격력 ×)', 'BeamP2Delay': '2페 시작 뒤 레이저 첫 사용 가능까지 (초)',
    'FlatLayerStep':'바닥 그림 겹칠 때 높이 차 (cm, 깜빡임 방지)',
    'WaterTurnCount':'물 구슬이 플레이어 쪽으로 방향을 꺾는 횟수', 'WaterTurnDistance': '물 구슬이 방향을 꺾기 전까지 날아가는 거리 (cm, 꺾을 때마다)', 'PullStunDelay': '그림자 손길 끌어온 뒤 기절까지 전조 (초)',
    'WaveClearDamageRatio':'던전 코어: 웨이브 하나 클리어할 때마다 깎는 최대 체력 비율 (0.1001 = 10.01%, 10웨이브면 쓰러짐). 코어는 피격 충돌 없음',
    'ArenaEdgeMargin':'오크 로드 번개·토네이도·저주·토템 자리의 벽 여백 (cm, 보스방 전체에 퍼짐)',
    'RainSwordCount':'검의 비 검 수 (한 번에)', 'RainSwordWarn': '검의 비 첫 검이 꽂히기까지 (초, 빨간 원 전조)',
    'RainSwordStagger': '검의 비 검 사이 떨어지는 간격 (초)', 'RainSwordRadius': '검이 꽂힐 때 피해 반지름 (cm)',
    'RainSwordBlockRadius': '박힌 검 벽 두께 (반지름 cm, 플레이어만 막음)',
    'RainGridCols': '검 자리 나누기 가로 칸 수 (칸마다 최대 1자루, 칸 수 ≥ 검 수)', 'RainGridRows': '검 자리 나누기 세로 칸 수',
    'RainEdgeMargin': '검이 벽에서 떨어지는 최소 거리 (cm)',
    'TransformPause':'아서 변신 끝난 뒤 제자리 정지 (초, 무적 아님)',
    'FireScale': '화염구 크기 배율 (1 = 기본 투사체)', 'ComboExtraP1': '1페이즈 추가 연속 시전 수 (총 시전 = 1 + 이 값)',
    'ComboExtraP2': '2페이즈 추가 연속 시전 수', 'ComboCastDelay': '연속 시전 간격 (초, 전조 시간)',
    'DashPause': '연속 돌진 사이 멈춤 (초, 이 동안 조준선 표시)', 'DashAimWidth': '연속 돌진 조준선 폭 (cm)',
    'EarthSpread': '토 마법 샷건 퍼짐 각도 (°, 플레이어 방향 기준 ±절반)',
    'Phase2LockScale': '2페이즈 스킬 사용 후 잠금 배율 (0.7 = 30% 짧게)',
    'RainSweepInterval': '검의 비 밀어붙이기·좁히기 줄 사이 발동 시간차 (초, 전조는 한 번에)', 'RainSafeWaves': '검의 비 안전지대 패턴 반복 수',
    'SpikeCount': '검 솟구침 횟수', 'SpikeInterval': '검 솟구침 간격 (초)', 'SpikeWarn': '검 솟구침 전조 시간 (초)',
    'SpikeRadius': '검 솟구침 반지름 (cm)', 'ZoneGrid': '구역 폭발 줄 수 (가로·세로 각각)', 'ZoneDots': '(미사용, ZoneDotSpacing으로 자동 계산)', 'ZoneHalf': '(미사용, RoomHalfX·RoomHalfY 사용)',
    'ZoneRadius': '구역 폭발 원 하나 반지름 (cm)', 'ZoneWarn': '구역 폭발 전조 시간 (초)', 'ZoneWaveInterval': '구역 폭발 회차 간격 (초)',
    'ZoneWaves': '구역 폭발 반복 수 (매번 무작위 패턴)', 'ZoneSweepStep': '구역 폭발 밀어붙이기·좁히기 줄 사이 시간차 (초)',
    'ZoneMarchStep': '구역 폭발 X·십자 진행 패턴 원 하나당 시간차 (초)', 'ZoneSafeWaves': '구역 폭발 안전칸 반복 수', 'ConvergeCount': '수렴 레이저 개수',
    'ConvergeDist': '수렴 레이저 시작 거리 (cm, 플레이어 기준)', 'ConvergeWidth': '수렴 레이저 폭 (cm)', 'ConvergeWarn': '수렴 레이저 경고 시간 (초)',
    'ConvergeActive': '수렴 레이저 판정 시간 (초)', 'ConvergeWaves': '수렴 레이저 반복 수', 'ConvergeInterval': '수렴 레이저 반복 간격 (초)',
    'Floor1HpBoost': '(미사용, 코어 디테일 WaveKindHpBoost·WaveKindAtkBoost 배열로 대체)', 'Floor1AtkBoost': '(미사용, 코어 디테일 WaveKindHpBoost·WaveKindAtkBoost 배열로 대체)',
    'Floor2HpBoost': '(미사용, 코어 디테일 WaveKindHpBoost·WaveKindAtkBoost 배열로 대체)', 'Floor2AtkBoost': '(미사용, 코어 디테일 WaveKindHpBoost·WaveKindAtkBoost 배열로 대체)',
    'LightningRepeats': '번개 연속 횟수', 'LightningRepeatGap': '번개 다음 회차까지 쉬는 시간 (초)', 'LightningRepeatWarn': '번개 2회차부터 전조 시간 (초)',
    'SlashRounds': '난도질 반복 횟수', 'SlashRoundGap': '난도질 회차 사이 시간 (초)', 'BackstabCount': '순간이동 기습 연속 횟수',
    'BackstabGap': '기습 사이 시간 (초)', 'FrenzyTeleLength': '발톱 난타 직사각 전조 길이 (cm)', 'FrenzyTeleWidth': '발톱 난타 직사각 전조 폭 (cm)',
    'CrescentTeleWidth': '초승달 참격 직사각 전조 폭 (cm)',
    'EarthRepeats': '토 마법 연속 횟수', 'EarthRepeatGap': '토 마법 다음 회차까지 쉬는 시간 (초)', 'EarthRepeatWarn': '토 마법 2회차부터 전조 시간 (초)',
    'LeapRepeatsP2': '2페이즈 도약 연속 횟수', 'LeapRepeatGap': '도약 사이 쉬는 시간 (초)', 'LeapRepeatWarn': '2회차 도약 착지 전조 시간 (초)',
    'WolfChainRest': '연속 돌진·도약이 끝난 뒤 쉬는 시간 (초, 끝나면 공격 종료)',
    'ScatterJitter': '맵 살포 마법 위치 흔들림 (cm, 고른 배치에서 이만큼 무작위)',
    'GroggyStunTime': '그로기 게이지 소진 시 기절 시간 (초, 끝나면 게이지 다시 가득)',
    'ArenaRadius': '무작위 지점 최대 반경 (cm, 처음 위치 기준)', 'ArenaMinRadius': '무작위 지점 최소 반경 (cm)',
    'FireRingCount': '화염구 한 번에 원형 발 수', 'FireVolleys': '화염구 연발 횟수', 'FireVolleyInterval': '화염구 연발 간격 (초)',
    'FireVolleyAngleStep': '화염구 회차마다 회전 각도 (°)', 'FireSpeed': '화염구 속도', 'FireMaxDistance': '화염구 사거리 (cm)',
    'FireBurnCoef': '화상 계수', 'FireTelegraphRadius': '화염구 고리 전조 바깥 반지름', 'FireTeleInner': '화염구 고리 전조 안쪽 반지름',
    'WaterCount': '물 지점 수', 'WaterRadius': '물 피해 반지름 (cm)', 'WaterSlowPercent': '물 장판 둔화 (%, 음수)',
    'WaterZoneLifetime': '물 장판 유지 (초)', 'TornadoCount': '토네이도 개수', 'LightningCount': '번개 지점 수',
    'LightningRadius': '번개 반지름 (cm)', 'LightningStun': '번개 기절 (초)', 'EarthCount': '토 속성 발 수',
    'EarthSpeed': '토 속성 속도', 'EarthMaxDistance': '토 속성 사거리 (cm)', 'EarthTeleWidth': '토 속성 전조 띠 폭',
    'CurseCount': '저주 장판 개수', 'CurseRadius': '저주 장판 반지름 (cm)', 'CurseLifetime': '저주 장판 유지 (초)',
    'CurseDamageCoef': '저주 장판 틱 피해 계수 (공격력 ×)', 'CurseInterval': '저주 장판 틱 간격 (초)',
    'CurseStamina': '저주 장판 틱당 스태미나 감소', 'TotemRingRadius': '토템 배치 반경 (cm)',
    'ComboCastDelay': '2페이즈 연속 시전 지연 (초)', 'TornadoRadius': '토네이도 피해 반지름', 'TornadoPullRadius': '토네이도 끌림 반지름',
    'TornadoMoveSpeed': '토네이도 이동 속도', 'TornadoPullSpeed': '토네이도 끌림 속도', 'TornadoLifetime': '토네이도 유지 (초)',
    'TornadoDamageCoef': '토네이도 틱 피해 계수',
    'ZoneRadius': '토템 장판 반지름 (cm, 2026-11-18부터 미사용: 범위 없이 항상 적용)', 'ZonePercent': '토템 자리별 약화 (%, 음수, 살아 있는 동안 항상)', 'GlobalCooldownFlat': '토템 전역: 쿨타임 감소 스탯 (음수)',
    'GlobalManaRegenPercent': '토템 전역: 마나 회복 (%, 음수)', 'GlobalAttackSpeedPercent': '토템 전역: 공격속도 (%, 음수)',
    'BulletSpeed': '탄막 탄 속도', 'BulletMaxDistance': '탄막 사거리 (cm)', 'BulletTelegraphRadius': '탄막 고리 전조 반지름',
    'ConcCount': '동심원 한 겹 발 수', 'ConcRings': '동심원 겹 수', 'ConcInterval': '동심원 간격 (초)', 'ConcStagger': '겹마다 어긋남 (°)',
    'SpiralShots': '나선 발사 횟수', 'SpiralStep': '나선 회전 각도 (°)', 'SpiralInterval': '나선 간격 (초)',
    'RadialCount': '방사형 발 수', 'LaserCount': '회전 레이저 줄 수', 'LaserLength': '회전 레이저 길이', 'LaserWidth': '회전 레이저 폭',
    'LaserWarn': '회전 레이저 경고 (초)', 'LaserActive': '회전 레이저 발동 (초)', 'LaserRotateSpeed': '회전 속도 (°/초)',
    'LaserCoef': '레이저 피해 계수 (회전·가로지르는 공통)', 'LineLaserCount': '가로지르는 레이저 줄 수',
    'LineLaserLength': '가로지르는 레이저 길이', 'LineLaserWidth': '가로지르는 레이저 폭', 'LineLaserWarn': '가로지르는 레이저 경고 (초)',
    'LineLaserActive': '가로지르는 레이저 발동 (초)', 'DropCount': '내리꽂히는 레이저 수', 'DropRadius': '내리꽂히는 레이저 반지름',
    'OrbSpeed': '분열 구슬 속도', 'OrbTelegraphLength': '분열 구슬 전조 길이', 'WaveCount': '코어 웨이브 수 (구성은 BP 디테일 WaveLowCounts·WaveHighCounts·WaveEliteCounts)', 'WaveSize': '(미사용, 웨이브 구성 배열로 대체)',
    'WaveInterval': '웨이브 사이 (초)', 'WaveStartDelay': '첫 웨이브까지 (초)', 'WaveCheckInterval': '웨이브 확인 주기 (초)',
    'WaveBoostPercent': '(미사용, Floor1/2 Boost로 대체)',
    'AfterImageHits': '잔상 추가타 수', 'AfterImageInterval': '잔상 간격 (초)', 'MeleeLifetime': '근접 판정 유지 (초)',
    'CrescentShots': '초승달 연발 횟수', 'CrescentInterval': '초승달 간격 (초)', 'CrescentSpeed': '초승달 속도',
    'CrescentDistance': '초승달 사거리', 'CrescentCount': '한 번에 초승달 수', 'CrescentSpread': '초승달 부채꼴 각도 (°)',
    'BackstabDistance': '순보 위치 (플레이어 뒤 cm)', 'BackstabDelay': '순보 후 베기까지 (초)', 'PullRange': '그림자 손길 사거리',
    'PullStopDistance': '끌어온 위치 (아서 앞 cm)', 'StunRadius': '광역 기절 반지름', 'StunDuration': '광역 기절 (초)',
    'FeatherVolleys': '이기어검 반복 횟수', 'FeatherCount': '한 번에 소환 검 수', 'FeatherRingRadius': '검 소환 반경',
    'FeatherWarn': '조준선 후 발사까지 (초)', 'FeatherSpeed': '검 속도', 'FeatherDistance': '검 사거리', 'FeatherLineWidth': '조준선 폭',
    'FeatherVolleyInterval': '반복 간격 (초)', 'ArenaHalf': '검의 비 방 절반 크기 (cm)', 'RainLaneCount': '검의 비 줄 수',
    'RainLaneWidth': '검의 비 줄 폭', 'RainWarn': '검의 비 경고 (초)',
    'RainWaves': '검의 비 모양 패턴 반복 수 (매번 무작위 모양)', 'RainWaveInterval': '검의 비 회차 간격 (초)', 'RainActive': '검의 비 판정 (초)', 'RainCoef': '검의 비 피해 계수',
    'FlurryBursts': '난무 묶음 수', 'FlurryHits': '묶음당 타수', 'FlurryHitInterval': '타 간격 (초)', 'FlurryGap': '묶음 사이 (초)',
    'FlurryRadius': '난무 반지름', 'FlurryStopDist': '플레이어 앞 멈춤 거리', 'FlurryLungeMax': '날아드는 최대 거리', 'FlurryTele': '착지 원 전조 (초)',
    'SlashLines': '난도질 선 수', 'SlashStagger': '선 사이 간격 (초)', 'SlashFinalWarn': '마지막 선 후 판정까지 (초)',
    'SlashActive': '판정 유지 (초)', 'SlashLength': '난도질 선 최대 길이 (벽에서 벽까지 잘린 선이 이보다 길면 가운데 기준으로 줄임)', 'SlashWidth': '선 폭', 'SlashCoef': '난도질 피해 계수',
    'ReflectChance': '반사 확률 (0~1)', 'ReflectRatio': '반사 피해 계수 (아서 공격력 ×, 1 = 공격력만큼)',
    'RoomHalfX': '보스방 실내 세로 절반 (cm, 화면 위아래, 41×23m 방 = 1150). 줄 폭발·난도질 범위',
    'RoomHalfY': '보스방 실내 가로 절반 (cm, 화면 좌우, 41×23m 방 = 2050). 줄 폭발·난도질 범위',
    'ZoneDotSpacing': '줄 폭발 원 사이 간격 (cm, 줄 길이 ÷ 간격 = 원 개수, 원 지름보다 작게)',
    'ZoneDotsNow': '(내부 계산값, 이번 줄의 원 개수)',
    'LifestealRatio':'흡혈 패시브 (준 피해 × 비율만큼 회복, 0.1 = 10%, 1·2페이즈 공통)',
}


def head(ws, row, cols, widths):
    for i, (c, w) in enumerate(zip(cols, widths), 1):
        cell = ws.cell(row=row, column=i, value=c)
        cell.font, cell.fill, cell.border = FH, FILL_H, BOX
        cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = ws.cell(row=row + 1, column=1)


def put(ws, r, c, v, inp=False, fmt=None):
    cell = ws.cell(row=r, column=c, value=v)
    cell.font = FIN if inp else F
    cell.border = BOX
    if inp:
        cell.fill = FILL_IN
    if fmt:
        cell.number_format = fmt
    return cell


wb = Workbook()
# ---------------------------------------------------------------- 안내
ws = wb.active
ws.title = '안내'
lines = [
    ('적 수치표 (2026-11-14, Unreal BP에서 읽은 현재 값)', FB),
    ('', F),
    ('노란 칸(파란 글씨) = 직접 정하는 값. 흰 칸은 참고용이거나 자동 계산(수식)입니다.', F),
    ('값을 다 정하면 Claude에게 "엑셀 반영해줘"라고 하면 이 파일 그대로 BP에 넣습니다. 행·열·시트 이름은 바꾸지 마세요.', F),
    ('', F),
    ('단위: 거리·반지름 = cm (100 = 1m) / 시간 = 초 / 계수 = 공격력에 곱하는 값 / % = 퍼센트 숫자 (30 = 30%)', F),
    ('피해 = 공격력 × 계수 (방어·치명타 적용 전). 공격 시트의 "1타 피해"는 이 계산을 자동으로 보여줍니다.', F),
    ('공격 순서: 같은 몬스터 안에서 위에 있는 공격부터 고릅니다(쿨이 끝난 첫 번째). 보스는 쿨이 긴 순으로 정렬돼 있습니다.', F),
    ('공격속도 100 = 기본. 공격속도가 오르면 선딜·전조·후딜이 짧아집니다(쿨타임은 그대로).', F),
    ('', F),
    ('시트', FB),
    ('기본스탯: 몬스터별 체력·공격력·이동속도·공격속도·경직 저항·그로기(보스만 사용, 실제로 깎인 체력만큼 게이지 감소)'
     '·회피(%, 0~100 확률로 피해 무시)·물리/화염/마법 방어(받는 피해 × 100 ÷ (100 + 방어), 100이면 절반)', F),
    ('공격: 몬스터별 공격 데이터(사거리·쿨·선딜·후딜·계수·부채꼴 반각, 보스는 기본/스킬 구분·첫 사용 대기·사용 후 스킬 잠금)', F),
    ('세부변수: 몬스터 유형별 변수(돌진·도약·활·투척·토네이도 등의 폭·반지름·속도·시간)', F),
    ('보스세부: 보스 스킬의 개수·반지름·간격·전용 계수 등', F),
    ('패턴: 직접 그리는 9×9 칸 폭발 패턴. 칸에 숫자 = 몇 번째 박자에 터지는지 (빈칸·0 = 안전, 1 = 첫 박자, 2 = 둘째 ...).', F),
    ('    오른쪽에 보스·스킬 이름을 적으면 그 스킬을 쓸 때 원래 동작 대신 이 패턴이 나갑니다. 같은 스킬에 여러 패턴 = 쓸 때마다 무작위 하나.', F),
    ('    스킬 칸이 비어 있으면 사용 안 함(견본). 박자 간격 = 박자 사이 초, 전조 = 첫 박자 전 경고 시간. 방 중심 = 보스가 처음 이 패턴을 쓴 자리.', F),
    ('    예) 체크무늬: 검은 칸 1, 흰 칸 2 / 보스 늑대인간 / 스킬 땅 내리치기 / 박자 0.6 / 전조 1.0', F),
    ('    새 패턴: 마지막 칸 묶음(10줄)을 복사해 아래에 붙이고 A열 번호(#41 등)만 바꾸면 됩니다. A열의 # 표시가 패턴 시작입니다.', F),
    ('탄막: 직접 만드는 탄막. 한 줄 = 한 번의 발사 묶음. 같은 번호의 줄은 함께 나갑니다(꽃잎·이중 나선처럼 섞기).', F),
    ('    퍼짐 360 = 원형, 그보다 작으면 시작 각도를 중심으로 한 부채꼴. 조준 O = 시작 각도 0이 플레이어 방향.', F),
    ('    반복 횟수만큼 반복 간격마다 다시 쏘고, 매번 반복마다 회전만큼 돌아갑니다(나선). 피해 = 그 스킬의 계수.', F),
    ('    예) 나선: 발 수 6 / 퍼짐 360 / 속도 650 / 반복 20 / 간격 0.1 / 회전 12', F),
    ('    같은 스킬을 패턴 시트와 탄막 시트에 모두 적으면 칸 폭발과 탄막이 함께 나갑니다.', F),
]
for i, (t, f) in enumerate(lines, 1):
    c = ws.cell(row=i, column=1, value=t)
    c.font = f
ex = ws.cell(row=3, column=3, value='예시 입력 칸')
ex.font, ex.fill, ex.border = FIN, FILL_IN, BOX
ws.column_dimensions['A'].width = 110
ws.column_dimensions['C'].width = 14

# ---------------------------------------------------------------- 기본스탯
ws = wb.create_sheet('기본스탯')
cols = ['층', '몬스터', 'BP', '최대체력', '공격력', '이동속도', '공격속도', '경직 저항', '최대 그로기', '그로기 회복 대기(초)',
        '초당 그로기 회복', '회피(%)', '물리 방어', '화염 방어', '마법 방어', '비고']
head(ws, 1, cols, [11, 15, 28, 11, 10, 10, 10, 10, 11, 12, 12, 9, 9, 9, 9, 40])
# first-time suggestion for bosses whose BP has no groggy stats yet (2026-11-14: ~20% of HP, 4 s wait, refill in 10 s)
GROGGY_INIT = {'Ch1/BP_Boss_Wolf': (500, 4, 50), 'Ch2/BP_Boss_OrkLord': (1100, 4, 110), 'Final/BP_Boss_Arthur': (1600, 4, 160)}
by_path = {s['path']: s for s in stats}
r = 2
for bp, floor, name, note in MONSTERS:
    st = by_path[bp]['stats']
    put(ws, r, 1, floor)
    put(ws, r, 2, name)
    put(ws, r, 3, bp)
    for c, key in ((4, 'MAX_HEALTH'), (5, 'ATTACK_POWER'), (6, 'MOVE_SPEED'), (7, 'ATTACK_SPEED'), (8, 'STAGGER_RESISTANCE')):
        put(ws, r, c, float(st.get(key, 0)), inp=True, fmt='#,##0.##')
    for i, key in enumerate(('MAX_GROGGY', 'GROGGY_RECOVERY_DELAY', 'GROGGY_RECOVERY_PER_SECOND')):
        v = st.get(key)
        if v is None:
            v = GROGGY_INIT.get(bp, (0, 0, 0))[i]
        put(ws, r, 9 + i, float(v), inp=True, fmt='#,##0.##')
    # 2026-11-19 user: evasion (%, 0~100) + defenses (damage x 100 / (100 + defense))
    for c, key in ((12, 'EVASION'), (13, 'PHYSICAL_DEFENSE'), (14, 'FIRE_DEFENSE'), (15, 'MAGIC_DEFENSE')):
        put(ws, r, c, float(st.get(key, 0)), inp=True, fmt='0.##')
    put(ws, r, 16, note)
    r += 1
STAT_LAST = r - 1

# ---------------------------------------------------------------- 공격
ws = wb.create_sheet('공격')
cols = ['몬스터', 'BP', 'AttackId', '스킬', '최소 사거리', '최대 사거리', '쿨타임', '선딜', '후딜', '계수', '부채꼴 반각(°)',
        '속성', '1타 피해 (자동)', '구분 (보스)', '전투 시작 후 사용 가능(초)', '사용 후 다른 스킬 잠금(초)', '설명']
head(ws, 1, cols, [15, 28, 13, 15, 11, 11, 9, 8, 8, 8, 12, 10, 13, 11, 14, 14, 52])
dv_kind = DataValidation(type='list', formula1='"기본,스킬"', allow_blank=False)
ws.add_data_validation(dv_kind)
# first-time suggestion when the boss BP has no gate arrays yet (2026-11-14): AttackId -> (first use s, lock after use s); absent = 기본
GATE_INIT = {
    'Ch1/BP_Boss_Wolf': {'Dash': (0, 1.5), 'Leap': (5, 1.5), 'GroundSlam': (15, 3), 'ClawFrenzy': (20, 3)},
    'Ch2/BP_Boss_OrkLord': {'Water': (0, 1.5), 'Lightning': (0, 1.5), 'Fire': (5, 2), 'Wind': (5, 2), 'Curse': (15, 3),
                            'Totem': (20, 3)},
    'Ch3/BP_Boss_DungeonCore': {'SplitOrb': (0, 1.5), 'Concentric': (8, 2), 'DropLasers': (8, 2), 'Spiral': (12, 2.5),
                                'LineLasers': (12, 2.5), 'Lasers': (20, 3)},
    'Final/BP_Boss_Arthur': {'SwordSpike': (5, 2), 'Crescent': (0, 1.5), 'Backstab': (5, 1.5), 'ShadowHand': (10, 2), 'StunWave': (10, 2),
                             'Feathers': (12, 2.5), 'SwordRain': (18, 3), 'SlashStorm': (20, 3), 'Flurry': (25, 3)},
}
dv = DataValidation(type='list', formula1='"Physical,Magic"', allow_blank=False)
ws.add_data_validation(dv)
r = 2
for bp, *_ in MONSTERS:
    for a in by_path[bp]['attacks']:
        aid = a['AttackId']
        nm, desc = SKILL.get((bp, aid), (aid, ''))
        put(ws, r, 1, NAME[bp])
        put(ws, r, 2, bp)
        put(ws, r, 3, aid)
        put(ws, r, 4, nm)
        for c, key in ((5, 'MinRange'), (6, 'MaxRange'), (7, 'Cooldown'), (8, 'WindupSeconds'), (9, 'RecoverySeconds'),
                       (10, 'AttackPowerCoef'), (11, 'HalfAngle')):
            put(ws, r, c, float(a[key]), inp=True, fmt='0.###')
        attr = 'Magic' if 'MAGIC' in a.get('DamageAttribute', '') else 'Physical'
        dv.add(put(ws, r, 12, attr, inp=True))
        f = put(ws, r, 13, f"=J{r}*IFERROR(INDEX('기본스탯'!$E$2:$E${STAT_LAST},MATCH(B{r},'기본스탯'!$C$2:$C${STAT_LAST},0)),0)",
                fmt='0.0')
        if 'Boss_' in bp:
            gt = by_path[bp].get('gates')
            gates = dict(zip(gt['SkillIds'], zip(gt['SkillFirstDelays'], gt['SkillLocks']))) if gt else GATE_INIT.get(bp, {})
            fd, lk = gates.get(aid, (0, 0))
            dv_kind.add(put(ws, r, 14, '스킬' if aid in gates else '기본', inp=True))
            put(ws, r, 15, float(fd), inp=True, fmt='0.##')
            put(ws, r, 16, float(lk), inp=True, fmt='0.##')
        put(ws, r, 17, desc)
        r += 1
ws.cell(row=1, column=13).comment = Comment('계수 × 기본스탯 시트의 공격력. 방어·치명타·버프 적용 전 값.', 'Claude')
ws.cell(row=1, column=11).comment = Comment('0 = 부채꼴이 아님(원·직선·투사체 등).', 'Claude')
ws.cell(row=1, column=14).comment = Comment('보스만. 기본 = 제한 없음. 스킬 = 아래 두 칸 적용.', 'Claude')
ws.cell(row=1, column=15).comment = Comment('플레이어를 처음 발견한 때부터 이 시간이 지나야 사용. 0 = 바로.', 'Claude')
ws.cell(row=1, column=16).comment = Comment('이 스킬이 끝난(후딜 끝) 뒤 이 시간 동안 다른 스킬 금지. 기본 공격은 사용 가능. 각 스킬 쿨타임은 따로 적용.', 'Claude')

# ---------------------------------------------------------------- 보스세부
ws = wb.create_sheet('보스세부')
cols = ['보스', 'BP', '변수', '값', '설명']
head(ws, 1, cols, [15, 28, 26, 12, 56])
r = 2
for v in bvars:
    if v['var'] in RUNTIME or isinstance(v['value'], bool):
        continue
    bp = v['bp']
    put(ws, r, 1, NAME.get(bp, bp))
    put(ws, r, 2, bp)
    put(ws, r, 3, v['var'])
    put(ws, r, 4, v['value'], inp=True, fmt='0' if v['type'] == 'int' else '0.###')
    put(ws, r, 5, DESC.get(v['var'], ''))
    r += 1

# ---------------------------------------------------------------- 세부변수 (all monsters, BP variables only)
ws = wb.create_sheet('세부변수', 3)
cols = ['몬스터', 'BP', '분류', '변수', '값', '설명']
head(ws, 1, cols, [15, 28, 12, 22, 12, 40])
in_boss_sheet = {(v['bp'], v['var']) for v in bvars}
r = 2
for bp, *_ in MONSTERS:
    vals = {v['var']: v for v in tunables.get(bp, {}).get('vars', [])}
    for fam in USES.get(bp, []):
        for var in FAMILIES[fam]:
            if var not in vals or (bp, var) in in_boss_sheet:
                continue
            v = vals[var]
            put(ws, r, 1, NAME[bp])
            put(ws, r, 2, bp)
            put(ws, r, 3, FAMILY_KO[fam])
            put(ws, r, 4, var)
            put(ws, r, 5, v['value'], inp=True, fmt='0' if v['type'] == 'int' else '0.###')
            put(ws, r, 6, VAR_KO.get(var, ''))
            r += 1
print('detail vars', r - 2)

# ---------------------------------------------------------------- 패턴 / 탄막 (user-made boss patterns, 2026-11-15)
import sys  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
from openpyxl.formatting.rule import CellIsRule  # noqa: E402
import boss_pattern_sheets as PS  # noqa: E402
import boss_pattern_templates as PT  # noqa: E402
from xlsx_values import read_xlsx  # noqa: E402

old = {}
if OUT.exists():
    try:
        old = read_xlsx(OUT)
    except Exception as ex:  # unreadable old file: start from templates
        print('old xlsx not readable:', ex)
if '패턴' in old:
    g_old = PS.parse_grid(old['패턴'])
    patterns, arena = g_old['patterns'], g_old['arena']
else:
    patterns = [{'name': n, 'boss': '', 'skill': '', 'beat': 0.5, 'warn': 1.0, 'memo': '견본', 'cells': cells}
                for n, cells in PT.GRID]
    arena = {}
if '탄막' in old:
    b_old = PS.parse_bullet(old['탄막'])
    bullets, brange = b_old['rows'], b_old['range']
else:
    bullets = [dict(zip(('no', 'name', 'time', 'count', 'start', 'spread', 'speed', 'aim', 'repeat', 'gap', 'rotate'), t),
                    boss='', skill='', memo='견본') for t in PT.BULLET]
    brange = {}
boss_skills = []  # (boss name, skill name, AttackId)
for bp, bname in PS.BOSSES:
    for a in by_path[bp]['attacks']:
        boss_skills.append((bname, SKILL.get((bp, a['AttackId']), (a['AttackId'],))[0], a['AttackId']))
BOSS_LIST = '"' + ','.join(n for _, n in PS.BOSSES) + '"'
BEAT_COLORS = ['C00000', 'E46C0A', 'D4A017', '70AD47', '2E9E9E', '4472C4', '7030A0', 'C55A9E', '7F7F7F']


def skill_table(ws, col):
    for i, t in enumerate(('보스', '스킬 이름', 'AttackId'), 0):
        c = ws.cell(row=1, column=col + i, value=t)
        c.font, c.fill, c.border = FH, FILL_H, BOX
        ws.column_dimensions[get_column_letter(col + i)].width = 14
    for i, (bn, sn, aid) in enumerate(boss_skills, 2):
        put(ws, i, col, bn)
        put(ws, i, col + 1, sn)
        put(ws, i, col + 2, aid)
    L = get_column_letter(col + 1)
    return f'${L}$2:${L}${len(boss_skills) + 1}'


ws = wb.create_sheet('패턴')
ws.sheet_properties.tabColor = 'C00000'
ws['A1'] = '9×9 칸 패턴 (위쪽 = 방의 한쪽 벽 기준, 실제 방향은 플레이 화면에서 확인)'
ws['A1'].font = FB
for i, t in enumerate(('칸 숫자 = 몇 번째 박자에 터짐 (빈칸 = 안전). 노란 칸만 고치세요.',
                       '보스·스킬을 적은 패턴만 사용. 스킬 칸 비우면 견본(사용 안 함). 자세한 설명은 안내 시트.',
                       '새 패턴은 10줄 묶음을 복사해 아래에 붙이고 A열 번호를 바꾸세요.'), 2):
    ws.cell(row=i, column=1, value=t).font = F
for i, t in enumerate(('보스', '방 절반 크기(cm)'), 12):
    c = ws.cell(row=1, column=i, value=t)
    c.font, c.fill, c.border = FH, FILL_H, BOX
for i, (bp, bn) in enumerate(PS.BOSSES, 2):
    put(ws, i, 12, bn)
    put(ws, i, 13, float(arena.get(bn, 1200)), inp=True, fmt='0')
ws.cell(row=1, column=13).comment = Comment('방 한 변의 절반. 칸 하나 = 이 값 × 2 / 9. 기본 1200 (방 24m, 칸 약 2.7m).', 'Claude')
heads = {1: '번호'}
heads.update({c: str(c - 1) for c in range(2, 11)})
heads.update({12: '이름', 13: '보스', 14: '스킬', 15: '박자 간격(초)', 16: '전조(초)', 17: '메모'})
for c, t in heads.items():
    cell = ws.cell(row=PS.GRID_HEAD, column=c, value=t)
    cell.font, cell.fill, cell.border = FH, FILL_H, BOX
    cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
ws.column_dimensions['A'].width = 7
for c in range(2, 11):
    ws.column_dimensions[get_column_letter(c)].width = 4.3
ws.column_dimensions['K'].width = 2
for c, w in ((12, 26), (13, 14), (14, 16), (15, 11), (16, 9), (17, 24)):
    ws.column_dimensions[get_column_letter(c)].width = w
ws.freeze_panes = ws.cell(row=PS.GRID_HEAD + 1, column=2)
dv_boss = DataValidation(type='list', formula1=BOSS_LIST, allow_blank=True)
dv_digit = DataValidation(type='whole', operator='between', formula1='0', formula2='9', allow_blank=True,
                          error='0~9 숫자만 (0·빈칸 = 안전)', showErrorMessage=True)
ws.add_data_validation(dv_boss)
ws.add_data_validation(dv_digit)
sk_range = skill_table(ws, 20)
dv_skill = DataValidation(type='list', formula1=sk_range, allow_blank=True)
ws.add_data_validation(dv_skill)
h = PS.GRID_FIRST
for i, p in enumerate(patterns, 1):
    put(ws, h, 1, f'#{i}').font = FB
    for k in range(81):
        d = int(p['cells'][k])
        cell = put(ws, h + k // 9, 2 + k % 9, d if d else None, inp=True, fmt='0')
        cell.alignment = Alignment(horizontal='center')
    dv_digit.add(f'B{h}:J{h + 8}')
    put(ws, h, 12, p['name'], inp=True)
    dv_boss.add(put(ws, h, 13, p['boss'] or None, inp=True))
    dv_skill.add(put(ws, h, 14, p['skill'] or None, inp=True))
    put(ws, h, 15, float(p['beat']), inp=True, fmt='0.0#')
    put(ws, h, 16, float(p['warn']), inp=True, fmt='0.0#')
    put(ws, h, 17, p.get('memo') or None)
    h += PS.GRID_STEP
last_grid = h + 200  # room for blocks the user pastes below
for d, col in enumerate(BEAT_COLORS, 1):
    ws.conditional_formatting.add(f'B{PS.GRID_FIRST}:J{last_grid}', CellIsRule(
        operator='equal', formula=[str(d)], fill=PatternFill('solid', fgColor=col), font=Font(name=FONT, size=10, bold=True, color='FFFFFF')))
print('grid patterns', len(patterns))

ws = wb.create_sheet('탄막')
ws.sheet_properties.tabColor = '4472C4'
head(ws, 1, PS.BUL_COLS, [6, 26, 11, 15, 10, 7, 10, 8, 8, 9, 9, 10, 12, 24])
for i, t in enumerate(('보스', '탄 최대 거리'), 16):
    c = ws.cell(row=1, column=i, value=t)
    c.font, c.fill, c.border = FH, FILL_H, BOX
    ws.column_dimensions[get_column_letter(i)].width = 12
for i, (bp, bn) in enumerate(PS.BOSSES, 2):
    put(ws, i, 16, bn)
    put(ws, i, 17, float(brange.get(bn, 2000)), inp=True, fmt='0')
dv_boss2 = DataValidation(type='list', formula1=BOSS_LIST, allow_blank=True)
dv_aim = DataValidation(type='list', formula1='"O,X"', allow_blank=True)
ws.add_data_validation(dv_boss2)
ws.add_data_validation(dv_aim)
sk_range = skill_table(ws, 19)
dv_skill2 = DataValidation(type='list', formula1=sk_range, allow_blank=True)
ws.add_data_validation(dv_skill2)
r = 2
for b in bullets:
    put(ws, r, 1, int(b['no']), inp=True, fmt='0')
    put(ws, r, 2, b['name'], inp=True)
    dv_boss2.add(put(ws, r, 3, b['boss'] or None, inp=True))
    dv_skill2.add(put(ws, r, 4, b['skill'] or None, inp=True))
    for c, k, fmt in ((5, 'time', '0.0#'), (6, 'count', '0'), (7, 'start', '0.##'), (8, 'spread', '0.##'), (9, 'speed', '0'),
                      (11, 'repeat', '0'), (12, 'gap', '0.0#'), (13, 'rotate', '0.##')):
        put(ws, r, c, float(b[k]), inp=True, fmt=fmt)
    dv_aim.add(put(ws, r, 10, 'O' if b['aim'] else 'X', inp=True))
    put(ws, r, 14, b.get('memo') or None)
    r += 1
for rr in range(r, r + 60):  # empty input rows below, with dropdowns
    for c in range(1, 14):
        put(ws, rr, c, None, inp=True)
    dv_boss2.add(f'C{rr}')
    dv_skill2.add(f'D{rr}')
    dv_aim.add(f'J{rr}')
for c, t in ((1, '같은 번호의 줄 = 함께 발사되는 한 패턴. 한 스킬에 번호가 여러 개면 쓸 때마다 무작위 하나.'),
             (5, '스킬 시작(전조 끝) 후 이 시간 뒤 첫 발사.'), (7, '조준 X: 0° = 방의 +X 방향. 조준 O: 0° = 플레이어 방향.'),
             (8, '360 = 원형(발 수만큼 고르게). 그보다 작으면 시작 각도 중심 부채꼴. 1발이면 0.'),
             (9, '보스 기존 탄 속도 참고: 오크 화염 840, 코어 탄 630, 아서 초승달 1120.'),
             (13, '반복할 때마다 시작 각도에 더하는 값. 나선 = 12 정도, 반대 방향 = 음수.')):
    ws.cell(row=1, column=c).comment = Comment(t, 'Claude')
print('bullet rows', len(bullets))

OUT.parent.mkdir(parents=True, exist_ok=True)
wb.save(OUT)
print('saved', OUT)
