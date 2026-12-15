#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "Relics/ARRelicPixelCanvas.h"
#include "Relics/ARRelicPixelLayer.h"
#include "Relics/ARRelicHudOverlay.h"
#include "ARRelicVfx.generated.h"

class UARRelicCombatHub;
class UARRelicPixelSpriteSet;
class UARRelicSoundTable;
class UAudioComponent;

/**
 * 유물 재설계 v6 구현 3단계: 연출 조립 노드.
 * 시연 HTML(v16)의 연출 단위를 같은 코드·같은 시간표로 옮겨 유물 픽셀 그림판에 그린다.
 * - 기반 상태 그림(불씨·몸 불꽃·스파크·서리 꽃·빙결 덩어리·금·독 거품·사냥감 고리·혼불·음표)은 전투 허브 상태를 읽어 매 프레임 그린다.
 * - 점화·빙결·연쇄 빙결·금·깨짐·사냥감 지정·음표 흩어짐 연출은 허브 이벤트에 맞춰 자동으로 나온다(시연 기반 B_*).
 * - 유물마다 다른 연출은 BP가 노드 하나로 부른다(위치·방향 등 시연이 넘기던 값만).
 * 좌표: 시연 px(1px = 3.125cm). 노드의 위치 입력은 월드 위치(적이면 적 액터 위치 = 시연 e.x, e.y).
 * 그리기 순서(시연 render): 바닥층 = 장판 → 적 발밑. 위층 = 적 위 → 플레이어 위 → 혼불·음표 → 날아가는 것 → 투사체 → 입자 → 효과.
 */

/** BP 알림: 대상·자리 */
DECLARE_DYNAMIC_DELEGATE_TwoParams(FARRelicFxTargetDelegate, AActor*, Target, FVector, Location);
/** BP 알림: 자리 */
DECLARE_DYNAMIC_DELEGATE_OneParam(FARRelicFxLocationDelegate, FVector, Location);
/** BP 알림: 대상·자리·몇 번째(연쇄 번개의 단계) */
DECLARE_DYNAMIC_DELEGATE_ThreeParams(FARRelicFxStepDelegate, AActor*, Target, FVector, Location, int32, Step);

/** 장판 그림 종류(시연 zone.draw) */
UENUM(BlueprintType)
enum class EARRelicZoneVisual : uint8
{
	None UMETA(DisplayName="그림 없음"),
	/** 화로 2세트: 불타던 적이 죽은 자리 흰 불 장판(v12) */
	BurningGround UMETA(DisplayName="불 장판(화로 2세트)"),
	/** 눈녹은 장식핀: 얼음 발자국(v14) */
	IceFootprints UMETA(DisplayName="얼음 발자국"),
	/** 얼음 먹물병: 잉크 웅덩이 */
	InkPool UMETA(DisplayName="잉크 웅덩이"),
	/** 터진 기름주머니: 기름 웅덩이 */
	OilPool UMETA(DisplayName="기름 웅덩이"),
	/** 혜성 핵: 패인 자리와 남은 불(v11) */
	CometCrater UMETA(DisplayName="혜성 자국"),
	/** 맹독 향로: 연기 뭉치가 부풀며 떠오르다 흐려짐(v12 gasCycle) */
	PoisonFog UMETA(DisplayName="독안개"),
	/** 수호 말뚝: 박힌 말뚝·이어진 금빛 띠·도는 문양 4개(v12) */
	GuardStake UMETA(DisplayName="수호 말뚝"),
	/** 바닥 균열(sets.js drawCrack: 6갈래, 흐려짐) */
	GroundCrack UMETA(DisplayName="바닥 균열"),
	/** 여섯 면의 램프: 내려앉은 램프와 도는 6갈래 빛줄기(vfx_v13) */
	HexLamp UMETA(DisplayName="여섯 면의 램프"),
	/** 안개 매듭: 회색 안개 뭉치(vfx_v12 gasCycle PAL_FOG) */
	Fog UMETA(DisplayName="안개"),
	/** 구름 실 고리: 구르기 경로 점선(1.2초) */
	CloudThread UMETA(DisplayName="구름 실")
};

struct FARRelicParticle
{
	FVector2D P, V;
	double G = 0, Life = .5, T = 0;
	FColor Col;
	int32 S = 2;
};

struct FARRelicFxItem
{
	double T = 0, D = .3;
	TFunction<void(FARRelicPixelBuffer&, double /*K*/, double /*T*/)> Draw;
};

struct FARRelicFlyer
{
	double T = 0, Dur = .5, H = 24;
	FVector2D Start, Cur, LastTo;
	TWeakObjectPtr<AActor> Target;
	bool bHasCur = false;
	TArray<FVector2D> Trail;
	TFunction<void(FARRelicPixelBuffer&, const FARRelicFlyer&)> Draw;
	TFunction<void(FARRelicFlyer&)> OnArrive;
	/** 있으면 매 프레임 도착점을 다시 구함(HUD 바·플레이어 몸) */
	TFunction<bool(FVector2D&)> ToFn;
	float OnHitDamageScale = 1.0f;
};

struct FARRelicProjectile
{
	FVector2D P, V;
	double Life = 1, R = 10;
	TArray<TWeakObjectPtr<AActor>> Hit;
	TArray<FVector2D> Trail;
	bool bPierce = false;
	TFunction<void(FARRelicPixelBuffer&, const FARRelicProjectile&)> Draw;
	TFunction<void(AActor*)> OnHit;
	float OnHitDamageScale = 1.0f;
};

struct FARRelicZone
{
	int32 Id = 0;
	EARRelicZoneVisual Visual = EARRelicZoneVisual::None;
	FVector2D P;
	double T = 0, D = 3, R = 30, Every = .5, Acc = 0;
	TArray<TWeakObjectPtr<AActor>> Entered;
	FARRelicFxLocationDelegate OnTick;
	FARRelicFxTargetDelegate OnEnter;
	/** C++ 안에서 쓰는 틱(장판 시간 전달) */
	TFunction<void(const FARRelicZone&)> NativeTick;
	/** 독안개 연기 뭉치(각도·거리 비율·크기) */
	TArray<FVector> Spots;
	/** 0보다 크면 안의 적 이동 속도를 이 %만큼 낮춘다(시연 slowE: 0.2초씩 계속 갱신) */
	float SlowPercent = 0.f;
	float OnHitDamageScale = 1.0f;
};

struct FARRelicIceCrack
{
	TArray<FVector2D> Pts;
	double At = 0;
};

/** 유물 연출 실행기(게임 월드에서만). BP에서 "Get Relic Vfx Subsystem"으로 얻는다 */
UCLASS()
class ACTION_ROGUELIKE_API UARRelicVfxSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& InWorld) override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;

	// ---------------------------------------------------------------- 세트·상태 표시 설정
	/** 화로 2세트: 불이 흰빛(시연 on('S01_2')) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="유물|연출", meta=(DisplayName="흰 불")) bool bWhiteFire = false;
	/** 혼불 5세트: 혼불 5개 이상이면 커짐(시연 on('S10_5')) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="유물|연출", meta=(DisplayName="큰 혼불 세트")) bool bBigWispSet = false;
	/** 독 상한(독 거품 수·짙기 기준, 시연 psnMax) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="유물|연출", meta=(DisplayName="독 상한")) int32 PoisonMax = 5;
	/** 플레이어 위 물건 표시(시연 overPlayer). 이름: N076 = 솜 심지(0 꺼짐, 1 불 켜짐). 음수면 숨김 */
	UFUNCTION(BlueprintCallable, Category="유물|연출", meta=(DisplayName="플레이어 표시 물건"))
	void SetPlayerMarker(FName Marker, int32 State);

	// ---------------------------------------------------------------- 효과음(2026-11-30)
	/** 유물 소리 표(DA_RelicSounds)의 ID 소리를 재생한다. ID별 최소 간격·동시 재생 상한을 지킨다 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|효과음", meta=(DisplayName="유물 효과음 재생"))
	void PlayRelicSound(FName Id, float PitchMultiplier = 1.f); // 0.10.0.7 5부: N187·N188 스택 소리 반음 올림(Q47)

	// ---------------------------------------------------------------- 불
	/** 점화 불꽃 퍼짐(v9 fireBurst): 번쩍임 → 불꽃 혀 7개가 둥글게 퍼짐 → 불티 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|불", meta=(DisplayName="점화 불꽃 퍼짐"))
	void FireBurst(FVector Location, bool bWhite);
	/** 화로 2세트 점화 적 적중 폭발(번쩍임·고리) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|불", meta=(DisplayName="점화 폭발(화로 2세트)"))
	void IgnitedExplosion(FVector Location);
	/** 송풍 풀무: 죽은 자리에서 불꽃 퍼짐 + 불덩이가 대상마다 날아감. 도착하면 알림(살아 있을 때만) 후 도착 자리 불꽃 퍼짐 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|불", meta=(DisplayName="불덩이 날리기(송풍 풀무)"))
	void LaunchFireballs(FVector From, const TArray<AActor*>& Targets, FARRelicFxTargetDelegate OnArrive);
	/** 혜성 핵: 0.6초 낙하(그림자·불꼬리·쇠 혜성) → 충돌 알림 → 빛줄기·파편·패인 자리(1.6초, 0.5초마다 알림) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|불", meta=(DisplayName="혜성 낙하"))
	void CometStrike(FVector TargetLocation, FARRelicFxLocationDelegate OnImpact, FARRelicFxLocationDelegate OnCraterTick);
	/** 터진 기름주머니: 기름 웅덩이(6초) 시작 — 장판 번호 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|불", meta=(DisplayName="기름 웅덩이"))
	int32 OilPool(FVector Location, float Seconds = 6.f);
	/** 기름 폭발(웅덩이를 지우고 번쩍임·고리·파편) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|불", meta=(DisplayName="기름 폭발"))
	void OilBoom(int32 ZoneId);

	// ---------------------------------------------------------------- 서리
	/** 얼음 숨결병: 부채꼴로 얼음 조각이 솟고 냉기 입자. 방향 = 월드 방향 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|서리", meta=(DisplayName="얼음 숨결 부채꼴"))
	void IceBreathCone(FVector Origin, FVector Direction);
	/** 서리 2세트: 깨진 자리에서 얼음 파편 8개가 사방으로(맞으면 대상마다 한 번 알림) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|서리", meta=(DisplayName="얼음 파편 8개"))
	void IceShardBurst(FVector Location, AActor* Exclude, FARRelicFxTargetDelegate OnHit);
	/** 서리 2세트 강화: 바닥 얼음 가시가 방사형으로 솟았다 가라앉음(v10 iceSpikes) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|서리", meta=(DisplayName="얼음 가시"))
	void IceSpikes(FVector Location, float RadiusPixels = 64.f);

	// ---------------------------------------------------------------- 번개(5단계)
	/** sets.js zap: 번쩍임 + 고리 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|번개", meta=(DisplayName="전기 튐(zap)"))
	void Zap(FVector Location, float OffsetX = 0.f, float OffsetY = -6.f);
	/** 깜빡이는 번개 한 줄(시연 addFx: 0.04초마다 켜짐). 도착점은 대상이 움직여도 따라간다 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|번개", meta=(DisplayName="번개 줄기"))
	void BoltFx(FVector From, float FromOffsetY, AActor* ToActor, FVector ToLocation, float ToOffsetY, float Duration, int32 Segments, float Jag, bool bThick);
	/** 천둥 세트 연쇄(relics_v7 chainFrom / builds N008): 맞은 적에서 갈래(br)·단계(hops)만큼 120px 안 가장 가까운 적으로 튐, 단계마다 0.06초 늦게. 튈 때마다 알림(대상·자리·단계) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|번개", meta=(DisplayName="연쇄 번개"))
	void ChainLightning(AActor* From, int32 Branches, int32 Hops, float RangePixels, FARRelicFxStepDelegate OnHit);
	/** 번갯불 약병(relics_v7 N102): 플레이어에서 처음 240px, 다음부터 150px 안 가장 가까운 적으로 최대 수만큼 0.07초마다 튐(3번째부터 두 줄) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|번개", meta=(DisplayName="번갯불 연쇄"))
	int32 ChainBolts(int32 Count, float FirstRangePixels, float NextRangePixels, FARRelicFxStepDelegate OnHit);
	/** 폭풍 코일(vfx_v13 N009): 굵은 번개 두 줄 + 바닥에 탄 줄 1.2초 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|번개", meta=(DisplayName="벼락 광선"))
	void LightningBeam(FVector Origin, FVector Direction, float LengthPixels);
	/** 폭풍의 심장(vfx_v11 N119.tick): 머리 위에서 내리꽂는 번개 + 불티 + 탄 자국 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|번개", meta=(DisplayName="폭풍 번개 한 줄"))
	void StormStrike(AActor* Target);
	/** 천둥 3세트 번개 그물(relics_v7 S04_3.tick): 전하 적을 차례로 잇는 번개 + 각 적 전기 튐 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|번개", meta=(DisplayName="번개 그물"))
	void LightningNet(const TArray<AActor*>& Targets);

	// ---------------------------------------------------------------- 독·부식·은그릇(5b)
	/** 부식 등 적 아래 몸 물들임(시연 tintLower). 종류 이름마다 하나. 초 0 이하면 지움. 물방울 = 부식 잉크 방울 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|독", meta=(DisplayName="적 물들임"))
	void SetEnemyTint(AActor* Target, FName Kind, const FString& Color, float Alpha, float Seconds, bool bDrip);
	/** 뿌리 압착기(relics_v7 N014): 뿌리가 둥글게 솟았다 들어감 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|독", meta=(DisplayName="뿌리 솟음"))
	void RootBurst(FVector Location);
	/** 독초 2세트 강화안(buff_v8 S06_2.tick): 독 적에게서 반경 안 적으로 독 1이 옮아감(점선) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|독", meta=(DisplayName="독 번짐"))
	int32 PoisonSpread(float RadiusPixels, int32 MaxStacks);
	/** 독초 2세트(relics_v7 B_POISON.kill): 독 덩이가 날아가 도착하면 독 더하기 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|독", meta=(DisplayName="독 옮기기"))
	void LaunchPoisonTransfer(AActor* From, AActor* To, int32 Amount, int32 MaxStacks);
	/** 시연 fly 기본 그림(구슬 + 꼬리): 도착하면 알림. 대상이 없으면 위치로 날아간다 */
	UFUNCTION(BlueprintCallable, Category="유물|연출", meta=(DisplayName="구슬 날리기"))
	void LaunchOrb(FVector From, float FromOffsetY, AActor* To, FVector ToLocation, const FString& Color, float Size, float Duration, float Height, FARRelicFxTargetDelegate OnArrive);
	/** 스프라이트가 대상 쪽으로 돌아 날아감(부식의 잉크주사기 등) */
	UFUNCTION(BlueprintCallable, Category="유물|연출", meta=(DisplayName="스프라이트 날리기"))
	void LaunchSpriteFlyer(FVector From, float FromOffsetY, AActor* To, FName Sprite, float Duration, float Height, FARRelicFxTargetDelegate OnArrive);
	/** 폭풍 샘의 은그릇(vfx_v9): 은그릇 + 단계별 테두리·비. 단계 0이면 지움 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|번개", meta=(DisplayName="은그릇 표시"))
	void SetBowl(FVector Location, int32 Level);
	/** 하늘에서 내리꽂는 번개(은그릇: 적 머리 위 90px 또는 화면 위 끝에서) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|번개", meta=(DisplayName="하늘 번개"))
	void SkyBolt(AActor* Target, bool bFromScreenTop, float XJitter, float Duration, float ToOffsetY);

	// ---------------------------------------------------------------- 보호막(6단계)
	/** 스프라이트 투사체 여러 개를 사방으로(장벽 2세트 벽돌 파편: 8개, 220·160 px/초, 0.35초). 처음 맞힌 적마다 알림 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|보호막", meta=(DisplayName="스프라이트 파편 퍼뜨리기"))
	void SpriteBurst(FVector Location, float OffsetY, int32 Count, float SpeedX, float SpeedY, float Life, float RadiusPixels, FName Sprite, float SpinRate, FARRelicFxTargetDelegate OnHit);
	/** 장벽 3세트: 벽돌 8개가 둘레에서 플레이어로 모여듦(0.3초) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|보호막", meta=(DisplayName="벽돌 모여듦"))
	void BrickReturn();
	/** 판결의 종: 0.4초 낙하(그림자·종) → 충돌 알림 → 고리·흔들리는 종·타격감 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|보호막", meta=(DisplayName="종 낙하"))
	void BellDrop(AActor* Target, FARRelicFxLocationDelegate OnImpact);
	/** 갤러해드의 흰 방패: 붉은 십자 1.1초, 0.4초 뒤 4방향 성광(화면 끝까지)·불티·타격감 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|보호막", meta=(DisplayName="성광 십자"))
	void HolyBeams(FVector Location);
	/** 둥근 수호패(vfx_v14): 몸 앞에 떠올라 빛나고 녹아듦 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|보호막", meta=(DisplayName="둥근 수호패"))
	void RoundCharm();
	// ---------------------------------------------------------------- 흡혈(7단계)
	/** 플레이어 표시 값(N089 온기 = 최대 체력 %, N095 피 칸 수 등) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|흡혈", meta=(DisplayName="플레이어 표시 값"))
	void SetPlayerMarkerValue(FName Marker, float Value);
	/** 정해진 시간 동안 플레이어 표시(N039 금빛 칼 고리) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|흡혈", meta=(DisplayName="플레이어 표시 잠시"))
	void SetPlayerMarkerTimed(FName Marker, float Seconds);
	/** HUD 자원 바로 구슬(engine.js gainFrom: 0.55초 h30 크기 3 → 도착하면 바가 0.3초 밝아짐) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|흡혈", meta=(DisplayName="HUD로 구슬"))
	void LaunchOrbToHud(FVector From, float FromOffsetY, EARRelicHudBar Bar, const FString& Color, float Size, float Duration, float Height, FARRelicFxTargetDelegate OnArrive);
	/** HUD 자원 바 한 번 밝아짐(시연 V.hudPulse) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|흡혈", meta=(DisplayName="HUD 바 밝아짐"))
	void PulseHud(EARRelicHudBar Bar, float Seconds = .3f);
	/** 생명의 파동석 파동(vfx_v11: 꽃잎 24장 고리 + 피어오르는 빛, 맞은 적 불티) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|흡혈", meta=(DisplayName="생명 파동"))
	void LifeWave(const TArray<AActor*>& Hit);
	/** 검은 생명 씨앗 싹(vfx_v12) + 올라오는 초록 + HUD 체력으로 구슬 4개 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|흡혈", meta=(DisplayName="생명 씨앗 싹"))
	void SeedSprout();
	/** 온기의 심장석: 처치하면 가슴의 불씨가 불꽃 혀로 터짐(vfx_v13) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|흡혈", meta=(DisplayName="온기 터짐"))
	void WarmBurst();
	/** 붉은 유리 플라곤: 마시는 모습(기울어짐 0.4초) + 피 방울 6개가 몸으로(vfx_v13) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|흡혈", meta=(DisplayName="플라곤 마시기"))
	void FlagonDrink();
	/** 심판의 저울: 적 머리 위 저울 0.9초(기울기 = 적 체력%가 높을수록), 기울면 0.45초 뒤 판결의 검 낙하(0.25초) → 알림 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|흡혈", meta=(DisplayName="심판의 저울"))
	void ScaleJudgment(AActor* Target, float Tilt, FARRelicFxTargetDelegate OnStrike);

	// ---------------------------------------------------------------- 연타(8단계)
	/** 합창 음표 터짐(relics_v7 drawNoteBurst: 음표 3개가 0.25초 퍼짐) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|연타", meta=(DisplayName="음표 터짐"))
	void NoteBurst(FVector Location);
	/** 거친 숫돌 불꽃(vfx_v14 N043: 금빛 짧은 호 + 불티 9개) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|연타", meta=(DisplayName="숫돌 불꽃"))
	void WhetSpark(AActor* Target);
	/** 처음의 팔찌: 새 적을 때리면 손목 빛살(vfx_v14 rays) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|연타", meta=(DisplayName="팔찌 빛살"))
	void BraceRays();
	/** 발린의 검 붉은 칼날(builds.js fxSlash) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|연타", meta=(DisplayName="붉은 칼날"))
	void RedBladeSlash(AActor* Target);
	/** 발린의 검: 맞으면 몸 둘레 붉은 점 고리 두 겹(0.4초) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|연타", meta=(DisplayName="발린 피격 고리"))
	void BalinHurtRing();
	/** 마지막 군기: 발밑에 군기(6초, 최대 6개, 오래된 것부터 빠짐). 2m 안 군기 수 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|연타", meta=(DisplayName="군기 꽂기"))
	int32 PlantBanner();
	UFUNCTION(BlueprintPure, Category="유물|연출|연타", meta=(DisplayName="가까운 군기 수"))
	int32 CountBannersNear() const;
	UFUNCTION(BlueprintCallable, Category="유물|연출|연타", meta=(DisplayName="군기 모두 치우기"))
	void ClearBanners() { Banners.Reset(); }
	/** 0.11.0.1 E1: 방 범위 월드 연출 목록을 비운다(군기·입자·바닥 효과·장판·날아가는 것·줍기·얼음 금·연결선·벽 등). 플레이어 표시·돌진 같은 진행 중 상태는 남긴다 */
	void ClearRoomScoped();
	/** 쇠뇌 볼트(vfx_v16 bolt6): 쇠뇌가 그 방향으로 돌아 끝에서 발사, 반동. 적중 = 위력 × 배율(깊이 0) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|연타", meta=(DisplayName="쇠뇌 볼트"))
	void FireCrossbowBolt(float AngleOffset, AActor* AimAt, float Multiplier, bool bPierce, FName RelicId);
	/** 쇠뇌를 정한 시간 동안 들고 있음(연발 5초) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|연타", meta=(DisplayName="쇠뇌 들기"))
	void HoldCrossbow(float Seconds) { XbHoldUntil = FMath::Max(XbHoldUntil, Now() + Seconds); }

	// ---------------------------------------------------------------- 소환(9단계)
	/** 여섯 면의 램프(vfx_v13 N088): 3초, 0.5초마다 도는 6방향 빛줄기(110px, 폭 14) 위의 적에게 알림 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|소환", meta=(DisplayName="여섯 면의 램프"))
	void HexLamp(FVector Location, FARRelicFxTargetDelegate OnHit);
	/** 길 잃은 추(builds.js N059): 추에서 돌탄이 220px 안 가까운 적으로, 맞으면 다음 적으로 모두 3번(위력의 45%, 깊이 0) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|소환", meta=(DisplayName="추 돌탄"))
	void StoneChain(int32 Bounces = 3);

	// ---------------------------------------------------------------- 구르기(10단계)
	/** 줍는 것(engine.js pickup): 스프라이트가 위아래로 흔들리고, magnet px 안이면 끌려오며, 14px 안이면 주움. 수명 지나면 사라짐 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|구르기", meta=(DisplayName="줍는 것 놓기"))
	void SpawnPickup(FVector Location, float OffsetY, FName Sprite, float MagnetPixels, float LifeSeconds, FARRelicFxLocationDelegate OnTake);
	/** 구름 실(builds.js N047): 구르기 시작→끝 선, 1.2초 동안 선 가까이(14px) 적 이동 -50% */
	UFUNCTION(BlueprintCallable, Category="유물|연출|구르기", meta=(DisplayName="구름 실"))
	void CloudThread(FVector From, FVector To);
	/** 녹색 들돌(vfx_v14 N050): 구르기 시작 자리의 돌이 뒤로 굴러감 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|구르기", meta=(DisplayName="들돌 굴러감"))
	void GreenStoneRoll(FVector Location);
	/** 보온 수통 김(vfx_v12 N006): 몸 둘레로 김 10뭉치가 퍼짐 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|구르기", meta=(DisplayName="수통 김"))
	void SteamBurst();
	/** 안개 매듭(vfx_v12 N098): 발밑(+8) 안개 3초(46px, 적 이동 -30%). 장판 번호 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|구르기", meta=(DisplayName="안개 매듭"))
	int32 FogKnot(FVector Location);
	/** 불꽃 실(builds.js N097): 움직이는 동안 0.04초마다 발밑에 실(2초). 실 위(10px)의 적 목록 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|구르기", meta=(DisplayName="불꽃 실 켜기"))
	void SetFireThread(bool bOn) { bFireThread = bOn; if (!bOn) FireThread.Reset(); }
	UFUNCTION(BlueprintCallable, Category="유물|연출|구르기", meta=(DisplayName="불꽃 실 위 적"))
	TArray<AActor*> GetEnemiesOnFireThread();
	/** 묵직한 돌주머니(builds.js N092): 0.18초 돌 낙하 → 알림 → 파편·고리·타격감 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|구르기", meta=(DisplayName="돌 낙하"))
	void RockDrop(FVector Location, FARRelicFxLocationDelegate OnImpact);
	/** 루네드의 반지 잔상(vfx_v11): 그 자리 잔상·도는 룬 0.4초 → 알림 → 빛살·파편·타격감 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|구르기", meta=(DisplayName="잔상 폭발"))
	void AfterimageBurst(FVector Location, FARRelicFxLocationDelegate OnBurst);
	/** 루네드의 반지 순간이동 연출(vfx_v11 N126.tick: 원래 자리 룬 가루, 새 자리로 모이는 빛 12개) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|구르기", meta=(DisplayName="순간이동 빛"))
	void TeleportFx(FVector From, FVector To);
	/** 휘어진 풍향계: 밀려난 길에 바람 점선 3줄(0.3초) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|구르기", meta=(DisplayName="바람 밀림"))
	void WindPush(FVector From, FVector To);
	/** HUD 스태미나 표시(S03_2 초록 테두리 / N081 회색) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|구르기", meta=(DisplayName="HUD 스태미나 테두리"))
	void SetHudStaminaOutline(bool bOn);
	UFUNCTION(BlueprintCallable, Category="유물|연출|구르기", meta=(DisplayName="HUD 스태미나 회색"))
	void SetHudStaminaGrey(bool bOn);

	// ---------------------------------------------------------------- 처치 연쇄(11단계)
	/** 플레이어 돌진(시연 moveOverride: 이징 이동, 그동안 무적, 일정 간격 색 잔상). 도착하면 알림 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|처치 연쇄", meta=(DisplayName="플레이어 돌진"))
	void DashPlayerTo(FVector To, float Duration, float InvulnerableSeconds, const FString& AfterColor, float AfterInterval, FARRelicFxLocationDelegate OnArrive);
	/** 트루흐 트루이스의 면도칼(relics_v7 razor2 + vfx_v11): 죽은 적에서 260px 안 가장 가까운 적으로 돌진해 벰(1 + 0.2 × 연쇄), 상한 없음, 끝나면 칼날 파동 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|처치 연쇄", meta=(DisplayName="면도칼 연쇄"))
	void RazorFrom(AActor* Dead);
	bool IsRazorActive() const { return bRazor; }
	/** 적 둘을 이어 둠(N099 현: 점선, S 초). 같은 열쇠로 그룹(N113 사슬)도 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|처치 연쇄", meta=(DisplayName="적 잇기"))
	void AddEnemyLink(FName Key, AActor* A, AActor* B, float Seconds, bool bDraw);
	UFUNCTION(BlueprintCallable, Category="유물|연출|처치 연쇄", meta=(DisplayName="적 묶음", AutoCreateRefTerm="Targets"))
	void AddEnemyGroup(FName Key, const TArray<AActor*>& Targets, float Seconds);
	/** 죽은 적과 이어진(묶인) 살아 있는 적들을 돌려주고 그 연결은 지움 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|처치 연쇄", meta=(DisplayName="이어진 적 꺼내기"))
	TArray<AActor*> PopLinkedPartners(FName Key, AActor* Dead, bool& bFound);
	/** 적 둘레에서 플레이어 쪽으로 (RX, RY) px 떨어진 자리(시연 S08_2: o + (cos a × 16, sin a × 10)) */
	UFUNCTION(BlueprintPure, Category="유물|연출|처치 연쇄", meta=(DisplayName="다가설 자리"))
	FVector GetApproachPoint(AActor* Target, float RX, float RY) const;
	UFUNCTION(BlueprintPure, Category="유물|연출|처치 연쇄", meta=(DisplayName="돌진 중"))
	bool IsDashing() const { return Dashes.Num() > 0; }
	/** 삼면 별나침반 별똥별(vfx_v13: 긴 꼬리 + 도는 다섯 꼭지 별) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|처치 연쇄", meta=(DisplayName="별똥별"))
	void StarFall(AActor* Target, FARRelicFxTargetDelegate OnArrive);
	/** 향기 덫상자(relics_v7 N106): 날아가 1초 동안 110px 안 적을 끌어모은 뒤 터짐 알림(46px) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|처치 연쇄", meta=(DisplayName="덫상자"))
	void TrapBox(FVector Location, FARRelicFxLocationDelegate OnBurst);
	/** 뼈 호루라기 올가미(relics_v7 N021): 죽은 적에서 다음 적으로 도는 올가미가 날아감 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|처치 연쇄", meta=(DisplayName="올가미 날리기"))
	void SnareFly(FVector From, AActor* To, FARRelicFxTargetDelegate OnArrive);
	/** 포획 쇠뇌(vfx_v16 N023): 쇠뇌를 겨눔 → 0.12초 뒤 볼트(초당 600px) → 도착 알림. 사냥감이면 바닥 사슬 두 줄 2초 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|처치 연쇄", meta=(DisplayName="포획 쇠뇌"))
	void CaptureBolt(AActor* Target, bool bWasPrey, FARRelicFxTargetDelegate OnArrive);
	/** 플레이어 색 잔상(engine.js after: 0.3초, 불투명도 .5 → 0) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|처치 연쇄", meta=(DisplayName="플레이어 잔상"))
	void PlayerAfterimage(const FString& Color);
	/** 0.10.0.7 5부 Q48: 현재 플레이어 프레임을 칠해 남기는 잔상(소리 없음). N159·N184·N190 */
	void SpawnRelicGhost(FVector At, FLinearColor Color, float Seconds);

	// ---------------------------------------------------------------- 그로기(12단계)
	/** 흔들리는 쇠구슬(relics_v7 N058.hit): 0.18초 동안 몸에서 적으로 줄과 쇠구슬이 뻗음 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|그로기", meta=(DisplayName="쇠구슬 치기"))
	void IronBallSwing(AActor* Target);
	/** 맞물린 사슬잠금쇠(relics_v7 N085): 적 양옆 바닥에서 사슬 두 줄 0.5초 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|그로기", meta=(DisplayName="바닥 사슬"))
	void GroundChains(AActor* Target, float Seconds = .5f);

	// ---------------------------------------------------------------- 치명(13단계)
	/** 깨진 돋보기(vfx_v14 drawLens): 치명 맞은 적 옆에 금 간 렌즈가 떠오름 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|치명", meta=(DisplayName="금 간 렌즈"))
	void CrackLens(AActor* Target);
	/** 세 번째 시침 종(vfx_v11): 화면 위 가운데로 종이 내려와 2초 뒤 울림(바람 줄기 호) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|치명", meta=(DisplayName="시침 종"))
	void ClockBell();
	/** 세 번째 시침 터짐(vfx_v11): 그 적 발밑 시계에서 금빛 조각 6개 + 빛살 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|치명", meta=(DisplayName="시계 터짐"))
	void ClockBurst(AActor* Target);

	// ---------------------------------------------------------------- 기술(14단계)
	/** 물방울 탄(relics_v7 N091 + vfx_v12 dropShot): (P.x + OX, P.y + OY)에서 260px 안 가까운 적 쪽으로 초당 300px, 맞으면 위력 × 배율(깊이 0) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|기술", meta=(DisplayName="물방울 탄"))
	bool FireWaterDrop(float OffsetX, float OffsetY, float Multiplier, FName RelicId);
	/** 빈 구리 주전자 증기 폭발 연출(relics_v7 N074: 증기 올라옴 + 고리) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|기술", meta=(DisplayName="주전자 증기"))
	void KettleSteam(FVector Location);

	// ---------------------------------------------------------------- 공용 기능 대신(유물 쪽)
	/** HUD 유물 아이콘 숫자(아이템 인스턴스마다 하나, DA 아이콘). 꺼짐이면 흐리게, 깜빡임 초 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|HUD", meta=(DisplayName="HUD 유물 숫자", DefaultToSelf="ItemInstance"))
	void SetHudCounter(UObject* ItemInstance, int32 Count, bool bOn, float Blink = 0.f);
	UFUNCTION(BlueprintCallable, Category="유물|연출|HUD", meta=(DisplayName="HUD 유물 숫자 지우기", DefaultToSelf="ItemInstance"))
	void RemoveHudCounter(UObject* ItemInstance);
	/** 0.10.0.7 5부 N192: HUD 유물 아이콘 + 아래 게이지(0~1). 숫자 없음, 가득이면 금빛 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|HUD", meta=(DisplayName="HUD 유물 게이지", DefaultToSelf="ItemInstance"))
	void SetHudGauge(UObject* ItemInstance, float Fraction);
	/** 0.10.0.7 5부 Q49: 유물 아이콘을 액터 머리 위에 잠깐 띄운다(변환으로 얻은 결과 유물) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|HUD", meta=(DisplayName="유물 아이콘 띄우기"))
	void ShowRelicIconPop(const UARItemDefinition* Definition, AActor* Follow, float Seconds = 1.2f);
	/** 자동 시험용: HUD 아이콘 칸 상태 글 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|HUD") FString DescribeHudCountersForTest();
	/** 구슬이 그 유물의 HUD 아이콘으로 날아감(시연 hudIconPos) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|HUD", meta=(DisplayName="HUD 아이콘으로 구슬", DefaultToSelf="ItemInstance"))
	void LaunchOrbToHudIcon(FVector From, float FromOffsetY, UObject* ItemInstance, const FString& Color, float Size, float Duration, float Height);

	// ---------------------------------------------------------------- 공격 시작·순환(공용 기능 대신)
	/** 혈맹 2세트 핏빛 칼날 발사(buff_v8 S12_2.attacked) */
	void BloodBladeVolley(const TArray<AActor*>& Targets, int32 N);
	/** 붉은 흉터 인장 초승달(relics_v7 N042 + vfx_v12 3단 초승달): 바라보는 쪽으로 초당 320px, 0.7초, 관통, 위력 × 배율(깊이 0) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|흡혈", meta=(DisplayName="핏빛 초승달"))
	void FireCrescent(float Multiplier, FName RelicId);
	/** 바닥 균열(sets.js crack) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|그로기", meta=(DisplayName="바닥 균열"))
	void GroundCrack(FVector Location, float Seconds = 2.f);
	/** 시연 HUD 좌표의 한 점으로 먹 방울이 날아감(vfx_v13 N044: 꼬리 + 먹 덩이). 도착 알림 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|기술", meta=(DisplayName="먹 방울 HUD로"))
	void InkToHud(FVector From, float FromOffsetY, FARRelicFxLocationDelegate OnArrive);
	/** 순환 물줄기 HUD(0 마나 밑 / 1 스태미나 밑, 음수면 숨김) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|기술", meta=(DisplayName="HUD 물줄기"))
	void SetHudFlowLine(int32 Index, float Fraction);
	/** 물줄기가 한 바에서 다른 바로 흘러감(sets.js flowBar: 구슬 4개, 첫 구슬 도착 때 알림 + 받는 바 밝아짐) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|기술", meta=(DisplayName="바에서 바로"))
	void FlowBar(EARRelicHudBar From, EARRelicHudBar To, FARRelicFxLocationDelegate OnArrive);

	/** 스프라이트가 떠오르며 흐려짐(relics_v7 N116 TurningPage: 0.5초, 6px, 뒤집기 깜빡) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|공용", meta=(DisplayName="스프라이트 떠오름"))
	void SpriteRise(FVector Location, float OffsetX, float OffsetY, FName Sprite, float Duration, float RisePixels, bool bFlipBlink);
	// ---------------------------------------------------------------- 남은 21종 1묶음
	/** 공성종(relics_v7 N018): 그 적 머리 위로 종이 흔들리며 흐려짐(0.5초) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|그로기", meta=(DisplayName="공성종 울림"))
	void SiegeBell(AActor* Target);
	/** 공성 4세트 망치(relics_v7 N019): 0.22초 낙하 → 알림 → 균열·고리·파편·타격감 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|그로기", meta=(DisplayName="공성 망치 낙하"))
	void HammerDrop(FVector Location, FARRelicFxLocationDelegate OnImpact);

	// ---------------------------------------------------------------- 남은 21종 2묶음
	/** 접힌 성벽 문장(relics_v7 N104): 앞쪽(30·22px)에 성벽 Seconds초, 26px 안 적 투사체를 막음(파편) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|보호막", meta=(DisplayName="성벽 세우기"))
	void DeployWall(AActor* AimAt, float Seconds);
	/** 위네브그르두헤르(N123) 켜기·끄기: 조각 3개·막기·되쏘기·거대한 방패·흩어짐을 모두 처리 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|보호막", meta=(DisplayName="위네브그르두헤르"))
	void SetN123Active(bool bOn);
	/** 롱고미니아드(relics_v7 N121·vfx_v9): 던지기(박힘 4초, 100px 끌어당김) / 회수(경로 위 적 알림) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|그로기", meta=(DisplayName="성창 던지기"))
	void ThrowLance(FVector To);
	UFUNCTION(BlueprintCallable, Category="유물|연출|그로기", meta=(DisplayName="성창 회수"))
	void RecallLance(FARRelicFxTargetDelegate OnHit);
	UFUNCTION(BlueprintPure, Category="유물|연출|그로기", meta=(DisplayName="성창 박힘"))
	bool GetLance(FVector& Location) const;
	/** 은신 모습(vfx_v9 N124): 플레이어를 반투명(.35)으로 + 연기 */
	void UpdateStealthLook(float Dt);
	void N123ModifyHurt(const struct FARCombatDamageRequest& Request, struct FARCombatDamageResult& Result);

	// ---------------------------------------------------------------- 남은 21종 3묶음
	/** 공격 따라 하기(builds.js copyAttack): 근접이면 그 자리 앞쪽 54px 안 적, 원거리면 그 자리에서 탄 한 발(초당 380px). 위력 × 배율(깊이 0) */
	void CopyAttack(const FVector2D& At, double FaceAng, const FColor& Col, float Multiplier, FName RelicId);
	/** 여왕의 반사경(vfx_v11 N111): 회피 → 근처에 거울 분신 3초(90px 안 적 20px 끌어옴), 내 공격을 따라 함 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|구르기", meta=(DisplayName="거울 분신"))
	void StartMirror();
	/** 카른웨난(builds.js N122): 구르기 시작 자리에 그림자(1.5초, 최대 3), 구르기 끝에 1.5초 그림자 상태 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|구르기", meta=(DisplayName="그림자 남기기"))
	void AddShade();
	UFUNCTION(BlueprintCallable, Category="유물|연출|구르기", meta=(DisplayName="그림자 상태"))
	void StartShadowState(float Seconds) { ShadowUntil = Now() + Seconds; }
	/** 그림자 상태의 첫 적중: 적 등 뒤 단검(0.1초 뒤 위력의 250% 방어 무시). 했으면 참 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|구르기", meta=(DisplayName="그림자 단검"))
	bool ShadowDagger(AActor* Target);
	/** 공격 시작에 분신·그림자가 따라 침(쓰는 유물이 켬) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|구르기", meta=(DisplayName="분신 공격"))
	void DoublesAttack(bool bMirror);
	/** 엑스칼리버의 칼집(vfx_v11·v15 N125) 켜기: 받은 피해 절반을 3초에 나눠 받고 칼집에 피, 가득 차면 붉은 엑스칼리버 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|흡혈", meta=(DisplayName="칼집"))
	void SetN125Active(bool bOn);
	UFUNCTION(BlueprintCallable, Category="유물|연출|흡혈", meta=(DisplayName="칼집 처치"))
	void N125OnKill(AActor* Dead);
	void N125ModifyHurt(struct FARCombatDamageResult& Result);
	/** 이상한 띠의 검(builds.js N129 + t4.js): 처치 띠 조각 → 매듭(최대 10, 10이면 각성), 공격마다 유령 검이 베고 검기 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|소환", meta=(DisplayName="띠의 검"))
	void SetN129Active(bool bOn) { bN129 = bOn; if (!bOn) { Knots = 0; bAwake = false; } }
	UFUNCTION(BlueprintCallable, Category="유물|연출|소환", meta=(DisplayName="띠의 검 처치"))
	void N129OnKill(AActor* Dead);
	UFUNCTION(BlueprintCallable, Category="유물|연출|소환", meta=(DisplayName="띠의 검 공격"))
	void N129OnAttack();
	/** 피 흘리는 성창(builds.js N131 + vfx_v9·v10) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|흡혈", meta=(DisplayName="성창"))
	void SetN131Active(bool bOn) { bN131 = bOn; if (!bOn) { Spears = 0; SpearRise.Reset(); SpearIn.Reset(); CrackLines.Reset(); } }
	UFUNCTION(BlueprintCallable, Category="유물|연출|흡혈", meta=(DisplayName="성창 공격"))
	void N131OnAttack();
	UFUNCTION(BlueprintCallable, Category="유물|연출|흡혈", meta=(DisplayName="성창 적중"))
	void N131OnHit(AActor* Target, int32 Depth, float Amount);
	UFUNCTION(BlueprintCallable, Category="유물|연출|흡혈", meta=(DisplayName="성창 던지기"))
	void N131Throw();

	/** 떠오르는 글자(시연 text: 굵은 맑은 고딕을 시연 페이지에서 그대로 뜬 글자 그림 Text_*, 초당 14px 위로, 수명 70% 뒤 깜빡임) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|공용", meta=(DisplayName="떠오르는 글자"))
	void FloatText(FVector Location, float OffsetX, float OffsetY, FName Sprite, float Life = .8f);
	/** 이 모양의 장판 안에 플레이어가 있는가(시연 zones.some(z => dist(z, P) < z.r)) */
	UFUNCTION(BlueprintPure, Category="유물|연출|장판", meta=(DisplayName="플레이어가 장판 안"))
	bool IsPlayerInsideZone(EARRelicZoneVisual Visual) const;
	/** 녹슨 가시단추: 적 옆에 녹슨 가시가 솟았다 흐려짐 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|보호막", meta=(DisplayName="녹슨 가시"))
	void RustSpike(AActor* Target);

	// ---------------------------------------------------------------- 장판·날아가는 것(공용)
	/** 장판: 그림 + 일정 간격 알림 + 처음 들어온 적 알림. 장판 번호 */
	UFUNCTION(BlueprintCallable, Category="유물|연출|장판", meta=(DisplayName="장판 시작"))
	int32 StartZone(FVector Location, EARRelicZoneVisual Visual, float Seconds, float RadiusPixels, float TickEvery, FARRelicFxLocationDelegate OnTick, FARRelicFxTargetDelegate OnEnter);
	/** 장판 안 적 이동 속도 낮추기(얼음 먹물병 40%) */
	UFUNCTION(BlueprintCallable, Category="유물|연출|장판", meta=(DisplayName="장판 둔화"))
	void SetZoneSlow(int32 ZoneId, float SlowPercent);
	UFUNCTION(BlueprintCallable, Category="유물|연출|장판", meta=(DisplayName="장판 끝"))
	void EndZone(int32 ZoneId);
	UFUNCTION(BlueprintPure, Category="유물|연출|장판", meta=(DisplayName="장판 위치"))
	bool GetZoneLocation(int32 ZoneId, FVector& Location) const;
	/** 굵은 소금 주머니: 소금 결정이 다음 적에게 날아감 → 도착 알림·흰 파편 */
	UFUNCTION(BlueprintCallable, Category="유물|연출", meta=(DisplayName="소금 결정 날리기"))
	void LaunchSaltCrystal(FVector From, AActor* Target, FARRelicFxTargetDelegate OnArrive);
	/** 굵은 소금 주머니: 죽은 적의 원소 상태(불탐·불씨·전하)를 지금 기억해 소금 결정으로 옮긴다(시연 N071 그대로). 옮길 상태가 없으면 거짓 */
	UFUNCTION(BlueprintCallable, Category="유물|연출", meta=(DisplayName="소금으로 원소 옮기기"))
	bool LaunchSaltTransfer(AActor* From, AActor* To, int32 MaxEmbers = 3);
	/** 초 뒤에 알림(시연 later). 대상·자리를 그대로 돌려준다 */
	UFUNCTION(BlueprintCallable, Category="유물|연출", meta=(DisplayName="잠시 뒤 알림"))
	void After(float Seconds, AActor* Target, FVector Location, FARRelicFxTargetDelegate Then);

	// ---------------------------------------------------------------- 공용 효과(시연 engine.js 그대로)
	UFUNCTION(BlueprintCallable, Category="유물|연출|공용", meta=(DisplayName="고리 퍼짐(fxRing)"))
	void FxRing(FVector Location, float OffsetX, float OffsetY, float R0, float R1, const FString& Color, float Duration = .3f, int32 N = 12, float Flat = .8f);
	UFUNCTION(BlueprintCallable, Category="유물|연출|공용", meta=(DisplayName="번쩍임(fxFlash)"))
	void FxFlash(FVector Location, float OffsetX, float OffsetY, float RX, float RY, const FString& Color, float Duration = .2f);
	UFUNCTION(BlueprintCallable, Category="유물|연출|공용", meta=(DisplayName="파편(fxShards)"))
	void FxShards(FVector Location, float OffsetX, float OffsetY, int32 N, const FString& Color, float Speed = 80.f, float Life = .4f, int32 Size = 2, float Gravity = 0.f);
	UFUNCTION(BlueprintCallable, Category="유물|연출|공용", meta=(DisplayName="피어오름(fxRise)"))
	void FxRise(FVector Location, float OffsetX, float OffsetY, int32 N, const FString& Color, float Life = .6f, float Spread = 10.f);
	/** 3색 불티(v9 sparks). 팔레트 이름: fire, fireW, ice, blood, steel, gold, storm */
	UFUNCTION(BlueprintCallable, Category="유물|연출|공용", meta=(DisplayName="불티(sparks)"))
	void Sparks(FVector Location, float OffsetX, float OffsetY, int32 N, FName Palette, float Speed = 90.f, float Life = .3f);
	UFUNCTION(BlueprintCallable, Category="유물|연출|공용", meta=(DisplayName="빛줄기(rays)"))
	void Rays(FVector Location, float OffsetX, float OffsetY, int32 N, float Length, FName Palette, float Duration = .3f, float Flat = .6f);
	UFUNCTION(BlueprintCallable, Category="유물|연출|공용", meta=(DisplayName="점선(fxLine)"))
	void FxLine(FVector From, FVector To, float FromOffsetY, float ToOffsetY, const FString& Color, float Duration = .3f, float Step = 4.f, float Size = 2.f);

	/**
	 * 타격감(시연 punch). 흔들림·번쩍임은 시연 그대로(초가 지나며 줄어듦, 화면 ±2px, 번쩍임 최대 30%).
	 * 멈춤(히트스톱)은 게임 시간을 건드리는 공통 기능이라 담당자 요청(C8) 대기 — 값만 받아 두고 아직 적용하지 않는다.
	 */
	UFUNCTION(BlueprintCallable, Category="유물|연출", meta=(DisplayName="타격감(멈춤·흔들림·번쩍임)"))
	void Punch(float Stop, float Shake, float Flash = 0.f, const FString& FlashColor = TEXT("#ffffff"));
	bool IsShaking() const { return ShakeLeft > 0; }
	/** 이번 프레임 흔들림(시연 px, 오른쪽·아래 +) */
	FVector2D GetShakePixels() const { return ShakePx; }
	/** 이번 프레임 카메라가 흔들린 월드 거리(그림판 층이 되돌림) */
	FVector GetShakeWorldOffset() const { return FVector(ShakePx.Y * AARRelicPixelLayer::UnitsPerPixel, -ShakePx.X * AARRelicPixelLayer::UnitsPerPixel, 0); }

	/** 연출 기준점(시연 e.x, e.y): 캐릭터 그림(플립북)의 가운데. 적 위치를 연출 노드에 넘길 때 이것을 쓴다 */
	UFUNCTION(BlueprintPure, Category="유물|연출", meta=(DisplayName="연출 기준점"))
	static FVector GetVisualCenter(const AActor* Actor);

	// ---------------------------------------------------------------- 시험용
	int32 GetParticleCount() const { return Particles.Num(); }
	int32 GetFxCount() const { return Fx.Num(); }
	int32 GetZoneCount() const { return Zones.Num(); }
	int32 GetFlyerCount() const { return Flyers.Num(); }
	int32 GetProjectileCount() const { return Projectiles.Num(); }
	/** 시험용: 지금 살아 있는 연출 수(입자·효과·장판·날아가는 것·투사체) */
	UFUNCTION(BlueprintPure, Category="유물|시험")
	int32 GetActivityCount() const { return Particles.Num() + Fx.Num() + Zones.Num() + Flyers.Num() + Projectiles.Num(); }

	static FVector2D Demo(const FVector& World) { return FVector2D(World.Y / AARRelicPixelLayer::UnitsPerPixel, -World.X / AARRelicPixelLayer::UnitsPerPixel); }
	static FVector World(const FVector2D& Demo, double Z) { return FVector(-Demo.Y * AARRelicPixelLayer::UnitsPerPixel, Demo.X * AARRelicPixelLayer::UnitsPerPixel, Z); }

private:
	UFUNCTION() void HandleIgnited(AActor* Target, FVector Location);
	UFUNCTION() void HandleFrozen(AActor* Target, FVector Location);
	UFUNCTION() void HandleChainFrozen(AActor* Target, FVector Location);
	UFUNCTION() void HandleCracked(AActor* Target, FVector Location);
	UFUNCTION() void HandleShattered(AActor* Target, FVector Location, float Multiplier);
	UFUNCTION() void HandleThawed(AActor* Target, FVector Location);
	UFUNCTION() void HandlePreyMarked(AActor* Target, FVector Location);
	UFUNCTION() void HandleNoteFaded(FVector Location);

	void EnsurePainting();
	void PaintGround(AARRelicPixelLayer& Layer);
	void PaintOver(AARRelicPixelLayer& Layer);
	void AddFx(double Duration, TFunction<void(FARRelicPixelBuffer&, double, double)> Draw);
	void AddParticle(const FVector2D& P, const FVector2D& V, double G, double Life, const FColor& Col, int32 S);
	void FireBurstAt(const FVector2D& P, bool bWhite);
	void IceBreakAt(const FVector2D& P, bool bBig);
	void DrawZone(FARRelicPixelBuffer& B, const FARRelicZone& Z) const;
	void DrawIceBlock(FARRelicPixelBuffer& B, AActor* Enemy, const FVector2D& E, double FrozenAt);
	FVector2D PlayerDemo() const;
	double Now() const;
	double ZOf(const FVector& Hint) const;
	int32 EnemyId(const AActor* A) const { return A ? (int32)(A->GetUniqueID() % 997) : 0; }

	UPROPERTY(Transient) TObjectPtr<UARRelicPixelSpriteSet> SpriteSet;
	UPROPERTY(Transient) TObjectPtr<UARRelicSoundTable> SoundTable;
	TMap<FName, double> SoundLastPlayed;
	TArray<TWeakObjectPtr<UAudioComponent>> ActiveSounds;
	TWeakObjectPtr<UARRelicCombatHub> Hub;
	bool bPaintHooked = false;
	TArray<FARRelicParticle> Particles;
	TArray<FARRelicFxItem> Fx;
	TArray<FARRelicFlyer> Flyers;
	TArray<FARRelicProjectile> Projectiles;
	TArray<FARRelicZone> Zones;
	void QueueFlyer(FARRelicFlyer Flyer);
	void QueueProjectile(FARRelicProjectile Projectile);
	void QueueZone(FARRelicZone Zone);
	float GetOnHitDamageScale() const;
	void RunRelicCallback(float DamageScale, TFunctionRef<void()> Callback);
	TMap<TWeakObjectPtr<AActor>, TArray<FARRelicIceCrack>> IceCracks;
	TMap<FName, int32> PlayerMarkers;
	TArray<FARRelicFxItem> GroundFx;  // 바닥층에 그리는 시간 효과(탄 자국 등)
	struct FTint { FColor Color; double Alpha = .5; double Until = 0; bool bDrip = false; };
	TMap<TPair<TWeakObjectPtr<AActor>, FName>, FTint> Tints;
	struct FTintOverlay { TWeakObjectPtr<class UPaperFlipbookComponent> Overlay; TWeakObjectPtr<class UPaperFlipbookComponent> Body; TWeakObjectPtr<UMaterialInstanceDynamic> Mid; };
	TMap<TPair<TWeakObjectPtr<AActor>, FName>, FTintOverlay> TintOverlays;
	void UpdateTintOverlays();
	void BrickRing(FARRelicPixelBuffer& B, bool bFront) const;
	void DrawHeldCrossbow(FARRelicPixelBuffer& B) const;
	void DrawNoteAt(FARRelicPixelBuffer& B, double X, double Y) const;
	void StoneHop(FVector2D From, TArray<TWeakObjectPtr<AActor>> Excl, int32 Left);
	struct FPickup { FVector2D P; double T = 0, Life = 8, Magnet = 0, Oy = 0; FName Sprite; FARRelicFxLocationDelegate OnTake; };
	TArray<FPickup> Pickups;
	struct FThreadPt { FVector2D P; double T = 0; };
	TArray<FThreadPt> FireThread; bool bFireThread = false; double ThreadAcc = 0;
	TMap<TWeakObjectPtr<AActor>, double> ThreadBurn;
	struct FGhost { TWeakObjectPtr<AActor> Actor; TWeakObjectPtr<UMaterialInstanceDynamic> Solid, Shade; double T = 0, D = .4, S0 = .4, S1 = .2, H0 = .8, H1 = .5; };
	TArray<FGhost> Ghosts;
	UPROPERTY(Transient) TObjectPtr<UMaterialInterface> GhostMaterial;
	void SpawnPlayerGhost(const FVector& At, double Duration);
	void SpawnPlayerGhostEx(const FVector& At, double Duration, const FLinearColor& SolidColor, double SolidA0, double SolidA1, const FVector2D& SolidOffset, bool bShade);
	void RazorNext(AActor* From, int32 N);
	void RazorEnd(int32 N);
	struct FDash { FVector Start, To; double T = 0, D = .3, Every = .04, Acc = 0; FLinearColor After; TFunction<void()> OnEnd; float OnHitDamageScale = 1.0f; };
	TArray<FDash> Dashes;
	bool bRazor = false;
	struct FLink { FName Key; TArray<TWeakObjectPtr<AActor>> Members; TArray<const AActor*> Raw; double Until = 0; bool bDraw = false; };
	TArray<FLink> Links;
	struct FBanner { FVector2D P; double T = 6, A = 0; };
	TArray<FBanner> Banners;
	double XbAng = 0, XbKick = 0, XbShowUntil = -100, XbHoldUntil = -100; bool bXbInit = false;
public:
	/** 음파 투사체(builds.js noteWave) */
	void NoteWaveFx(const TArray<FVector2D>& Notes, TFunction<void(AActor*)> OnHit);
	/** 쇠뇌 그리기(vfx_v16 drawXbow, 포획 쇠뇌도 씀) */
	static void DrawXbow(FARRelicPixelBuffer& B, double X, double Y, double Ang, double Kick, bool bLoaded);
	FVector2D XbHold(double Ang) const;
private:
	class UARRelicHudOverlay* EnsureHudOverlay();
	bool HudBarDemo(EARRelicHudBar Bar, FVector2D& Out);
	UPROPERTY(Transient) TObjectPtr<class UARRelicHudOverlay> HudOverlay;
	TMap<FName, float> MarkerValues;
	TMap<FName, double> MarkerUntil;
	double DrinkAt = -100, Edge = 0, ClockPendingUntil = -100;
	double StopUntilReal = 0; float StopOldDilation = 1.f; bool bStopping = false;
	void BeginHitStop(float Seconds);
	TArray<AActor*> EnemyProjectiles() const;
	UPROPERTY(Transient) TObjectPtr<UClass> EnemyProjectileClass;
	struct FWall { FVector2D P; double End = 0, Born = 0; };
	TArray<FWall> Walls;
	struct FFrag { double Cd = -100, Kick = 0, Flash = -100, Spin = 0; };
	bool bN123 = false; double WnRot = 0, WnAng = PI / 2, WnGiant = 0, WnAsmAt = -9, WnBurstAt = -9; int32 WnCharge = 0; FFrag Frags[3];
	FVector2D WnFragPos(int32 I, bool& bBack) const;
	void WnBlock(int32 I);
	void WnReflect(AActor* Proj, const FVector2D& From);
	void DrawFrag(FARRelicPixelBuffer& B, double X, double Y, double Spin, bool bReady, double Kick) const;
	void DrawGiantPhase(FARRelicPixelBuffer& B) const;
	void DrawN123(FARRelicPixelBuffer& B, bool bOver) const;
	void TickN123(float Dt);
	bool bLance = false; FVector2D LanceP; double LanceEnd = 0;
	struct FDouble { FVector2D P; double T = 0, Sw = -1, Face = 0; bool bMirror = false; };
	TArray<FDouble> Doubles; double ShadowUntil = -100;
	TWeakObjectPtr<class UPaperFlipbookComponent> ShadowCopy;
	bool bN125 = false, bRedSword = false; double ScabBlood = 0, DrainAcc = 0, ScabGlow = -100; struct FDelay { double A, R; }; TArray<FDelay> Delays;
	void RedExcalibur(); double PendingSum() const { double S = 0; for (const FDelay& D : Delays) S += D.A; return S; }
	bool bN129 = false, bAwake = false; int32 Knots = 0, ShardsFlying = 0; double Gs = -1, Ga = 0;
	FVector2D SwordPos() const; void GhostWave(const FVector2D& Sp);
	bool bN131 = false; int32 Spears = 0; TArray<double> SpearRise; TMap<TWeakObjectPtr<AActor>, TPair<double, double>> SpearIn;
	struct FCrackLine { FVector2D P; double Ang, Len, End; }; TArray<FCrackLine> CrackLines;
	FVector2D SpearAim(int32 I, int32 N, double& Ang) const;
	void TickRemain3(float Dt);
	void DrawRemain3(FARRelicPixelBuffer& B, bool bOver) const;
	TWeakObjectPtr<class UPaperFlipbookComponent> StealthBody, StealthCopy; bool bStealthLook = false;
public:
	/** C++ 안에서 쓰는 구슬(도착하면 함수 실행) */
	void LaunchOrbNative(FVector From, float FromOffsetY, AActor* To, const TCHAR* Color, float Size, float Duration, float Height, TFunction<void()> OnArrive);
	/** engine.js gainFrom 구슬(0.55초, h30, 크기 3) → HUD 바, 도착하면 바가 밝아지고 함수 실행 */
	void LaunchOrbToHudNative(FVector From, float FromOffsetY, EARRelicHudBar Bar, const TCHAR* Color, TFunction<void()> OnArrive);
private:
	UPROPERTY(Transient) TObjectPtr<UMaterialInterface> TintMaterial;
	FVector BowlAt = FVector::ZeroVector;
	int32 BowlLevel = 0;
	void AddGroundFx(double Duration, TFunction<void(FARRelicPixelBuffer&, double, double)> Draw);
	int32 NextZoneId = 1;
	double ShakeLeft = 0, FlashLeft = 0, StopLeft = 0;
	FColor FlashCol = FColor::White;
	FVector2D ShakePx = FVector2D::ZeroVector;
};
