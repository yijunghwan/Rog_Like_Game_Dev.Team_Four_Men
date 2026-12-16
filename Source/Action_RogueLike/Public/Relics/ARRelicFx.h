// 0.10.0.7 5부 묶음 0: 공용 유물 연출 재생기.
// 4부 에셋(5부_ID별_파일_목록.json)의 파트·피벗·층·반복·tile x를 그대로 재생한다. 임포트 도구가 DA_RelicFx_N###를 만들고,
// 유물 BP는 "언제 어떤 파트(또는 묶음)"만 정한다. 1px = 3.125cm, 24fps 틱(플립북 키 프레임 길이).
#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "GameFramework/Actor.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "Subsystems/WorldSubsystem.h"
#include "Foundation/Combat/ARDamageTypes.h"
#include "Relics/ARRelicCombatHub.h"
#include "Foundation/Items/ARItemTypes.h"
#include "ARRelicFx.generated.h"

class UPaperFlipbook;
class UPaperFlipbookComponent;
class UAudioComponent;
class UARLoadoutItemInstance;

/** 층: 플레이어 뒤·앞(4부 layer back/front). */
UENUM(BlueprintType)
enum class EARRelicFxLayer : uint8
{
	None UMETA(DisplayName="없음(앞)"),
	Back UMETA(DisplayName="뒤"),
	Front UMETA(DisplayName="앞")
};

/** 붙는 곳(4부 anchor 글을 임포트 도구가 이 값으로 옮기고 원문은 메모에 남긴다). */
UENUM(BlueprintType)
enum class EARRelicFxAnchor : uint8
{
	PlayerFeet UMETA(DisplayName="플레이어 발밑"),
	PlayerCenter UMETA(DisplayName="플레이어 몸 중심"),
	PlayerHand UMETA(DisplayName="플레이어 손앞(조준)"),
	TargetPoint UMETA(DisplayName="적 적중점(위치)"),
	TargetCenter UMETA(DisplayName="적 몸 중심"),
	TargetHead UMETA(DisplayName="적 머리 위"),
	World UMETA(DisplayName="월드 고정(위치)"),
	UISlot UMETA(DisplayName="UI 유물 칸(월드에 그리지 않음)")
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRelicFxPart
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="연출", meta=(DisplayName="키")) FName Key;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="연출", meta=(DisplayName="플립북")) TObjectPtr<UPaperFlipbook> Flipbook;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="연출", meta=(DisplayName="반복")) bool bLoop = false;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="연출", meta=(DisplayName="층")) EARRelicFxLayer Layer = EARRelicFxLayer::None;
	/** 같은 묶음은 같은 시각에 함께 재생한다(예: on_back + on_front = on) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="연출", meta=(DisplayName="묶음")) FName Group;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="연출", meta=(DisplayName="붙는 곳")) EARRelicFxAnchor Anchor = EARRelicFxAnchor::PlayerCenter;
	/** 4부 manifest anchor 원문 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="연출", meta=(DisplayName="붙는 곳 메모")) FString AnchorNote;
	/** "오른쪽 = 조준·진행" 파트: 피벗을 축으로 조준 방향으로 돌린다 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="연출", meta=(DisplayName="조준 방향으로 돌림")) bool bRotateToAim = false;
	/** tile x 한 칸 길이(px). 0이면 이어 붙이지 않는다 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="연출", meta=(DisplayName="이어 붙임 한 칸(px)", ClampMin="0")) float TilePixels = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="연출", meta=(DisplayName="칸 크기(px)")) FIntPoint CellPixels = FIntPoint::ZeroValue;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="연출", meta=(DisplayName="피벗(px)")) FIntPoint PivotPixels = FIntPoint::ZeroValue;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="연출", meta=(DisplayName="프레임 수")) int32 Frames = 0;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="연출", meta=(DisplayName="길이(ms)")) int32 DurationMs = 0;
	/** 이 파트가 시작될 때 낼 소리(DA_RelicSounds ID). 비우면 소리 없음 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="연출", meta=(DisplayName="소리 ID")) FName SoundId;
	/** 켜면 소리를 파트가 끝날 때까지 반복한다(반복 파트의 유지음) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="연출", meta=(DisplayName="소리 반복")) bool bSoundLoop = false;
};

/** 유물 하나의 연출 정의(임포트 도구가 4부 JSON에서 만든다). */
UCLASS(BlueprintType)
class ACTION_ROGUELIKE_API UARRelicFxDefinition : public UPrimaryDataAsset
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="연출", meta=(DisplayName="유물 ID")) FName RelicId;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="연출", meta=(DisplayName="파트")) TArray<FARRelicFxPart> Parts;
	/** 이 유물을 "버리면"(상점·성소·범용 제거 화면) 플레이어 자리에서 재생할 파트·묶음(N135 break · 금고 vault_open). 비우면 없음 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="연출", meta=(DisplayName="버릴 때 재생")) FName DiscardPart;
	/** 4부 폴더·판(예: GPT_v01) — 재조회 대조용 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="연출", meta=(DisplayName="원본")) FString Source;

	const FARRelicFxPart* FindPart(FName Key) const;
	/** 키가 파트 이름이면 그 파트 하나, 아니면 그 묶음의 파트 전부 */
	void Resolve(FName KeyOrGroup, TArray<const FARRelicFxPart*>& Out) const;
};

/** 재생 중인 연출 한 벌(파트 여러 개). 핸들로 BP에 돌려준다. */
UCLASS(NotBlueprintable, NotPlaceable, BlueprintType)
class ACTION_ROGUELIKE_API AARRelicFxPlayer : public AActor
{
	GENERATED_BODY()
public:
	AARRelicFxPlayer();
	void Setup(const UARRelicFxDefinition* Definition, const TArray<const FARRelicFxPart*>& InParts, AActor* InFollow, const FVector& InLocation, const FVector& InDirection);
	/** 반복 파트를 끝낸다(1회 파트는 끝까지 재생). 남은 것이 없으면 사라진다 */
	void StopLoops();
	void SetBeamLength(float Centimeters);
	void SetDirection(const FVector& InDirection) { Direction = InDirection.GetSafeNormal2D(); }
	void SetLocation(const FVector& InLocation) { Location = InLocation; }
	/** 0.10.0.7 5부 후속: 그림 전체 배율(N197 불사르기 범위 2.5배). 정수 배율이 픽셀을 지킨다 */
	void SetVisualScale(float InScale) { VisualScale = InScale; Place(); }
	bool HasLoopingParts() const;
	/** 0.11.0.1 E1: 따라가는 대상(플레이어에 붙은 오라·고리는 방을 넘어도 남긴다) */
	AActor* GetFollow() const { return Follow.Get(); }
	/** 처음부터 Seconds 뒤에 보이기 시작한다(오라 on → loop) */
	void DelayStart(float Seconds);
	/** 1.0.1.1.2(Q12): 모든 플립북의 재생 위치를 한 바퀴의 Fraction(0~1) 지점 프레임으로 옮긴다(껍질 N개를 1/N씩 어긋나게) */
	void SetPlaybackPhase(float Fraction);
	bool IsWaiting() const { return bWaiting; }
	/** 1.0.3.1: 모든 플립북 재생 속도(1 = 원래, 0.8 = 1.25배 느리게). 1회 파트의 끝 시각도 맞춘다 */
	void SetPlayRate(float Rate);
	/** 1.0.3.1: 파트의 KeyFrame번째 프레임이 시작되는 시각(초, 재생 속도 1 기준). 없으면 -1 */
	static float KeyFrameStartSeconds(const UARRelicFxDefinition* Definition, FName Part, int32 KeyFrame);
	/** 파트·묶음의 가장 긴 플립북 길이(초) */
	static float GroupDuration(const UARRelicFxDefinition* Definition, FName KeyOrGroup);
	int32 GetComponentCount() const { return Pieces.Num(); }
	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	/** 층 Z 보정(cm). 플레이어 그림 Z 기준 뒤 −, 앞 + */
	static float LayerDepth(EARRelicFxLayer Layer);
	/** tile x: 길이(cm)를 채우는 칸 수 */
	static int32 TileCount(float LengthCm, float TilePixels);
	/** 화면 평면 기준(오른쪽·위)과 방향 → 돌린 오른쪽·위 */
	static void AimBasis(const FVector& Right, const FVector& Up, const FVector& Direction, FVector& OutRight, FVector& OutUp);

private:
	struct FPiece { TObjectPtr<UPaperFlipbookComponent> Comp; int32 PartIndex = 0; int32 Tile = 0; double EndsAt = 0.0; };
	TArray<FARRelicFxPart> PartCopies;
	TArray<FPiece> Pieces;
	UPROPERTY(Transient) TArray<TObjectPtr<UPaperFlipbookComponent>> Components;
	UPROPERTY(Transient) TArray<TObjectPtr<UAudioComponent>> LoopSounds;
	TWeakObjectPtr<AActor> Follow;
	FVector Location = FVector::ZeroVector;
	FVector Direction = FVector(0, 1, 0);
	float BeamCm = 0.f;
	float VisualScale = 1.f;
	double Elapsed = 0.0;
	bool bStopped = false;
	bool bWaiting = false;
	double StartAt = 0.0;
	void Place();
	void RebuildTiles(int32 PartIndex);
	FVector AnchorPoint(const FARRelicFxPart& Part, const FVector& Right, const FVector& Up) const;
	UPaperFlipbookComponent* MakeComponent(const FARRelicFxPart& Part);
};

/** 직선으로 날아가 첫 적(또는 관통)에게 피해를 주는 유물 투사체(N151 화살 · N152 터렛 탄). 그림은 연출 정의 파트. */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRelicShotSpec
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="탄", meta=(DisplayName="배율")) float Multiplier = 1.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="탄", meta=(DisplayName="계수 기준")) EARRelicDamageScale Scale = EARRelicDamageScale::Adaptive;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="탄", meta=(DisplayName="속성")) EARDamageAttribute Attribute = EARDamageAttribute::Physical;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="탄", meta=(DisplayName="피해 종류")) EARRelicDamageKind Kind = EARRelicDamageKind::Summon;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="탄", meta=(DisplayName="유물 ID")) FName RelicId;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="탄", meta=(DisplayName="사거리(cm)")) float RangeCm = 1000.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="탄", meta=(DisplayName="속도(cm/초)")) float SpeedCm = 3000.f;
	/** 적과 닿았다고 보는 반경(px) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="탄", meta=(DisplayName="닿는 반경(px)")) float HitRadiusPixels = 10.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="탄", meta=(DisplayName="관통")) bool bPierce = false;
	/** 날아가는 그림 파트(조준 방향으로 돌림) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="탄", meta=(DisplayName="탄 파트")) FName BodyPart;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="탄", meta=(DisplayName="적중 파트")) FName ImpactPart;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="탄", meta=(DisplayName="적중 소리 ID")) FName ImpactSoundId;
};

UCLASS(NotBlueprintable, NotPlaceable)
class ACTION_ROGUELIKE_API AARRelicProjectile : public AActor
{
	GENERATED_BODY()
public:
	AARRelicProjectile();
	void Launch(const UARRelicFxDefinition* InDefinition, const FARRelicShotSpec& InSpec, const FVector& From, const FVector& InDirection);
	virtual void Tick(float DeltaSeconds) override;
	int32 GetHitCount() const { return HitCount; }
	float GetTravelled() const { return Travelled; }
private:
	UPROPERTY(Transient) TObjectPtr<const UARRelicFxDefinition> Definition;
	UPROPERTY(Transient) TObjectPtr<AARRelicFxPlayer> Body;
	FARRelicShotSpec Spec;
	FVector Direction = FVector(0, 1, 0);
	float Travelled = 0.f;
	int32 HitCount = 0;
	TSet<TWeakObjectPtr<AActor>> AlreadyHit;
	void Finish();
};

/** 연출 상태(공용 껍질 표시·조건 오라)를 들고 있는 월드 서브시스템. */
UCLASS()
class ACTION_ROGUELIKE_API UARRelicFxSubsystem : public UWorldSubsystem
{
	GENERATED_BODY()
public:
	/** 껍질 4종은 같은 그림을 쓴다. 1.0.1.1.2(Q12): 스택 수만큼 orbit1을 겹쳐 띄우고 재생 위치를 1/N씩 어긋나게(최대 5개). 정의는 첫 껍질 유물 N143의 것을 쓴다 */
	static constexpr const TCHAR* ShellDefinitionPath = TEXT("/Game/Game/Objects/Items/Relics/Passive/N143/Data/DA_RelicFx_N143.DA_RelicFx_N143");
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& InWorld) override;
	virtual void Deinitialize() override;

	void SetAura(const UARRelicFxDefinition* Definition, FName Key, bool bOn, AActor* Follow);
	bool IsAuraOn(FName Key) const { return Auras.Contains(Key); }
	void RefreshShell(int32 Stacks, int32 OldStacks);
	int32 GetShownShellStacks() const { return ShownShell; }
	static constexpr int32 MaxShownShells = 5;
	/** 지금 떠 있는 껍질 공전 연출 수(검사용) */
	int32 GetShellLoopCount() const;

private:
	UFUNCTION() void HandleShellChanged(int32 Stacks);
	UFUNCTION() void HandleRelicRemoved(const UARItemDefinition* Definition, EARItemRemovalReason Reason);
	struct FAura { TWeakObjectPtr<AARRelicFxPlayer> Loop; TWeakObjectPtr<const UARRelicFxDefinition> Definition; TWeakObjectPtr<AActor> Follow; };
	TMap<FName, FAura> Auras;
	TArray<TWeakObjectPtr<AARRelicFxPlayer>> ShellLoops;
	int32 ShownShell = 0;
};

UCLASS()
class ACTION_ROGUELIKE_API UARRelicFxLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()
public:
	/** 파트(키) 또는 묶음을 재생한다. 대상이 있으면 따라간다. 방향은 "오른쪽 = 조준" 파트와 손앞 위치에 쓴다(비우면 플레이어 조준) */
	UFUNCTION(BlueprintCallable, Category="유물 연출", meta=(WorldContext="WorldContext", DisplayName="유물 연출 재생"))
	static AARRelicFxPlayer* PlayRelicFx(const UObject* WorldContext, const UARRelicFxDefinition* Definition, FName PartOrGroup, AActor* Target, FVector Location, FVector Direction);
	/** 반복 파트를 끝낸다(1회 파트는 끝까지) */
	UFUNCTION(BlueprintCallable, Category="유물 연출", meta=(DisplayName="유물 연출 멈춤"))
	static void StopRelicFx(AARRelicFxPlayer* Handle);
	/** tile x 파트(레이저 몸통)의 길이(cm) */
	UFUNCTION(BlueprintCallable, Category="유물 연출", meta=(DisplayName="빔 길이 바꾸기"))
	static void SetRelicFxBeamLength(AARRelicFxPlayer* Handle, float Centimeters);
	/** 공용 껍질 표시를 지금 스택으로 맞춘다(껍질 스택이 바뀌면 자동으로 불린다) */
	UFUNCTION(BlueprintCallable, Category="유물 연출", meta=(WorldContext="WorldContext", DisplayName="껍질 표시 갱신"))
	static void UpdateShellDisplay(const UObject* WorldContext, int32 Stacks);
	/** 조건 오라: 꺼짐 → 켜짐이면 on 다음 loop, 켜짐 → 꺼짐이면 loop를 끝내고 off. 같은 상태면 아무것도 하지 않는다. 키는 유물마다 하나 */
	UFUNCTION(BlueprintCallable, Category="유물 연출", meta=(WorldContext="WorldContext", DisplayName="유물 오라 켜기"))
	static void SetRelicAura(const UObject* WorldContext, const UARRelicFxDefinition* Definition, FName Key, bool bOn, AActor* Follow);
	/** 유물 투사체 발사(첫 적에서 멈춤 또는 관통). 방향을 비우면 플레이어 조준 */
	UFUNCTION(BlueprintCallable, Category="유물 연출", meta=(WorldContext="WorldContext", DisplayName="유물 투사체 발사"))
	static AARRelicProjectile* FireRelicProjectile(const UObject* WorldContext, const UARRelicFxDefinition* Definition, const FARRelicShotSpec& Spec, FVector From, FVector Direction);
	/** 유물 탄 한 발(간단): 플레이어 손앞에서 조준 방향으로. 발사 파트(release 등)는 손앞에서 재생 */
	UFUNCTION(BlueprintCallable, Category="유물 연출", meta=(WorldContext="WorldContext", DisplayName="유물 탄 발사(간단)"))
	static AARRelicProjectile* FireRelicShotSimple(const UObject* WorldContext, const UARRelicFxDefinition* Definition, FName RelicId, float Multiplier, EARRelicDamageScale Scale, EARDamageAttribute Attribute, EARRelicDamageKind Kind, float RangeCm, float SpeedCm, FName BodyPart, FName ImpactPart, FName LaunchPart);
	/** 부채꼴 피해: 지연(초) 뒤 그때의 플레이어 몸 중심에서, 쓸 때의 조준 방향으로 반경(cm)·전체 각도(도) 안의 적 모두. 연출 판정 프레임에 맞춘다 */
	UFUNCTION(BlueprintCallable, Category="유물 연출", meta=(WorldContext="WorldContext", DisplayName="유물 부채꼴 피해"))
	static void ApplyRelicConeDamage(const UObject* WorldContext, FName RelicId, float RangeCm, float AngleDegrees, float Multiplier, EARRelicDamageScale Scale, EARDamageAttribute Attribute, EARRelicDamageKind Kind, float DelaySeconds);
	/** 부채꼴 안(반경 cm · 전체 각도 도)인가: 평면 거리·각도(자동 테스트용) */
	static bool IsInCone(const FVector& Origin, const FVector& Direction, const FVector& Point, float RangeCm, float AngleDegrees);
	/** DA_RelicFx_N### 찾기(유물 ID: N135 등) */
	UFUNCTION(BlueprintPure, Category="유물 연출", meta=(DisplayName="유물 연출 정의"))
	static UARRelicFxDefinition* LoadRelicFxDefinition(FName RelicId);
	/** 4부 anchor 글 → 붙는 곳(임포트 도구와 같은 규칙. 자동 테스트용) */
	static EARRelicFxAnchor AnchorFromNote(const FString& Note);
};
