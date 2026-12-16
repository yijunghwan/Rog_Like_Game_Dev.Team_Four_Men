#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "GameFramework/Actor.h"
#include "Components/ActorComponent.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "Foundation/Combat/ARDamageTypes.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Acquisition/ARAcquisitionTypes.h"
#include "Map/ARMapTypes.h"
#include "Presentation/ARHitFeedback.h"
#include "ARCombatPresentation.generated.h"

class UPaperSprite;
class UPaperSpriteComponent;
class UPaperFlipbook;
class UPaperFlipbookComponent;
class USoundBase;
class UAudioComponent;
class UARMapRuntimeComponent;
class UARMapRoomDefinition;

USTRUCT(BlueprintType)
struct FARPresentationSound
{
    GENERATED_BODY()
    UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="음원")) TObjectPtr<USoundBase> Sound;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="음량",ClampMin="0")) float Volume=.65f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="피치",ClampMin="0.1")) float Pitch=1.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="최소 재생 간격(초)",ClampMin="0")) float MinimumInterval=.045f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="반복음")) bool bLoop=false;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="단계 종료 시 끊을 소리",ToolTip="차징음처럼 반복하지 않아도 취소·격발 때 종료해야 하는 소리입니다.")) bool bRetainHandle=false;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="일시정지 중에도 재생",ToolTip="버튼·구매·골드 등 화면 조작 소리에 사용합니다. 게임 시간 정지는 유지됩니다.")) bool bPlayWhenPaused=false;
};

USTRUCT(BlueprintType)
struct FARDamageGlyphStyle
{
    GENERATED_BODY()
    UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="피해 속성")) EARDamageAttribute Attribute=EARDamageAttribute::Physical;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="일반 숫자0~9")) TArray<TObjectPtr<UPaperSprite>> Normal;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="치명타 숫자0~9")) TArray<TObjectPtr<UPaperSprite>> Critical;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="치명타 아이콘")) TObjectPtr<UPaperSprite> CriticalIcon;
};

USTRUCT(BlueprintType)
struct FARPresentationPhase
{
    GENERATED_BODY()
    UPROPERTY(EditAnywhere,BlueprintReadWrite,meta=(DisplayName="단계 애니메이션")) TObjectPtr<UPaperFlipbook> Animation;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,meta=(DisplayName="기준 위치 변수",ToolTip="Player, Origin, RoundCenter 중 실제 실행이 가진 기준을 지정합니다.")) FName Anchor=TEXT("Player");
    UPROPERTY(EditAnywhere,BlueprintReadWrite,meta=(DisplayName="플레이어 따라가기")) bool bFollow=false;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,meta=(DisplayName="화면 기준 방향")) bool bScreenAligned=false;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,meta=(DisplayName="시전 취소·종료 시 함께 제거")) bool bEndWithSource=false;
};

USTRUCT(BlueprintType)
struct FARPresentationWind
{
    GENERATED_BODY()
    UPROPERTY(EditAnywhere,BlueprintReadWrite,meta=(DisplayName="검풍 애니메이션")) TObjectPtr<UPaperFlipbook> Animation;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,meta=(DisplayName="생성 구간(초)",ClampMin="0.001",ToolTip="이 구간만 공격 속도를 따르고 이후 잔류는 독립 시간으로 사라집니다.")) float GenerationSeconds=.2f;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,meta=(DisplayName="첫 타격 전 검풍 시작 간격(초)",ClampMin="0")) float LeadSeconds=.08f;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,meta=(DisplayName="월드 배율",ClampMin="0.01")) float WorldScale=1;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,meta=(DisplayName="앞층 애니메이션(선택)",ToolTip="지정하면 '검풍 애니메이션'은 플레이어 뒤, 이 애니메이션은 플레이어 앞에 그립니다. 화면 기준 앞/뒤 자르기를 쓰지 않습니다.")) TObjectPtr<UPaperFlipbook> FrontAnimation;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,meta=(DisplayName="플레이어 따라가기",ToolTip="켜면 검풍이 시전 위치에 남지 않고 플레이어를 따라 움직입니다.")) bool bFollowPlayer=false;
};

/** Replace references in one DA; game rules never depend on presentation assets. */
UCLASS(BlueprintType)
class ACTION_ROGUELIKE_API UARCombatPresentationProfile : public UDataAsset
{
    GENERATED_BODY()
public:
    UARCombatPresentationProfile();
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="효과음", meta=(DisplayName="ID별 효과음")) TMap<FName,FARPresentationSound> Sounds;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="효과음", meta=(DisplayName="발걸음 효과음 사용",ToolTip="새 발소리 확정 전에는 꺼 둡니다. 구르기 소리는 별도입니다.")) bool bFootstepSounds=false;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="피격", meta=(DisplayName="피격 종류별 애니메이션")) TMap<FName,TObjectPtr<UPaperFlipbook>> HitEffects;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="피격", meta=(DisplayName="검흔 종류별 기본 각도(도)",ToolTip="수평 원본 검흔을 공격 방향 기준으로 회전합니다. 목록에 없는 폭발·꽂기 등은 회전 규칙을 추가하지 않습니다.")) TMap<FName,float> CutStyleAngles;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="피격", meta=(DisplayName="공격 패턴별 검흔 각도(도)",ToolTip="기본 베기0도, 찌르기·돌진90도. 검흔 종류의 기본 각도보다 우선합니다.")) TMap<int32,float> PatternCutAngles;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="피격", meta=(DisplayName="검흔 무작위 각도 범위(±도)",ClampMin="0",ClampMax="90")) float CutAngleRandomRange=30;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="타격감", meta=(DisplayName="완충 2스킬 적중 감속 사용")) bool bTorchFullImpactSlowMotion=true;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="타격감", meta=(DisplayName="완충 적중 감속 유지 시간(실제 초)",ClampMin="0",ClampMax="0.5",EditCondition="bTorchFullImpactSlowMotion",ToolTip="3초 완충 격발. 1.5초 충전 격발은 아래 '충전 격발 감속 시간'이고, 그 사이는 누른 시간에 비례합니다.")) float TorchFullImpactSeconds=.16f;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="타격감", meta=(DisplayName="충전 격발 감속 시간(1.5초, 실제 초)",ClampMin="0",ClampMax="0.5",EditCondition="bTorchFullImpactSlowMotion")) float TorchChargedImpactSeconds=.10f;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="타격감", meta=(DisplayName="완충 적중 화면 떨림 시간(실제 초)",ClampMin="0",ClampMax="0.6",ToolTip="3초 완충 격발에만 줍니다. 0이면 떨림 없음.")) float TorchFullShakeSeconds=.15f;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="타격감", meta=(DisplayName="완충 적중 화면 떨림 크기(cm)",ClampMin="0",ClampMax="30",ToolTip="7.8125cm = 2.5px")) float TorchFullShakeCentimeters=7.8125f;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="타격감", meta=(DisplayName="완충 적중 시간 배율",ClampMin="0.001",ClampMax="0.99",EditCondition="bTorchFullImpactSlowMotion",ToolTip="0.03은 정상 속도의 3%입니다. 일반 격발·빗나감에는 적용하지 않습니다.")) float TorchFullImpactRate=.03f;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="타격감", meta=(DisplayName="1스킬 적중 감속 사용",ToolTip="엑스칼리버 1S 계열(실행 패턴 11~14) 실제 피해 때 실행마다 1번")) bool bSkillOneImpactSlowMotion=true;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="타격감", meta=(DisplayName="1스킬 적중 감속 시간(실제 초)",ClampMin="0",ClampMax="0.5",EditCondition="bSkillOneImpactSlowMotion")) float SkillOneImpactSeconds=.045f;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="타격감", meta=(DisplayName="1스킬 적중 시간 배율",ClampMin="0.001",ClampMax="0.99",EditCondition="bSkillOneImpactSlowMotion")) float SkillOneImpactRate=.03f;
    UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="타격감",meta=(DisplayName="왕의 마지막 적중 감속 사용")) bool bKingsImpactSlowMotion=true;
    UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="타격감",meta=(DisplayName="왕의 마지막 적중 감속 시간(실제 초)",ClampMin="0",ClampMax="0.5")) float KingsImpactSeconds=.18f;
    UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="타격감",meta=(DisplayName="왕의 마지막 적중 시간 배율",ClampMin="0.001",ClampMax="0.99")) float KingsImpactRate=.03f;
    UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="타격감",meta=(DisplayName="왕의 마지막 적중 화면 떨림 사용")) bool bKingsImpactShake=true;
    UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="타격감",meta=(DisplayName="왕의 화면 떨림 시간(실제 초)",ClampMin="0",ClampMax="0.6")) float KingsShakeSeconds=.28f;
    UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="타격감",meta=(DisplayName="왕의 화면 떨림 크기(cm)",ClampMin="0",ClampMax="30",ToolTip="카메라만 흔듭니다. 피해 숫자는 함께 이동하지 않습니다.")) float KingsShakeCentimeters=6;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="무기 연결", meta=(DisplayName="동작 단계별 효과음",ToolTip="예: Primary.1은 실행 패턴1의 첫 타격 단계입니다.")) TMap<FName,FName> PhaseSounds;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="무기 연결", meta=(DisplayName="실행 패턴별 피격 종류")) TMap<int32,FName> PatternHitStyles;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="무기 연결", meta=(DisplayName="동작 단계별 시각 효과")) TMap<FName,FARPresentationPhase> PhaseEffects;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="검풍", meta=(DisplayName="실행 패턴별 검풍")) TMap<int32,FARPresentationWind> PatternWinds;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="검풍", meta=(DisplayName="대체할 기존 검풍 컴포넌트 변수")) TArray<FName> LegacyWindFields;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="마법검 입자", meta=(DisplayName="입자 도트")) TObjectPtr<UPaperSprite> MotePixel;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="마법검 입자", meta=(DisplayName="마나검 입자색")) TArray<FLinearColor> ManaMoteColors;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="마법검 입자", meta=(DisplayName="황금검 입자색")) TArray<FLinearColor> GoldMoteColors;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="피해 숫자", meta=(DisplayName="속성별 숫자")) TArray<FARDamageGlyphStyle> Glyphs;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="피해 숫자", meta=(DisplayName="도트당 월드 크기(cm)",ClampMin="0.1")) float CentimetersPerPixel=3.125f;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="피해 숫자", meta=(DisplayName="일반 숫자 유지 시간",ClampMin="0.1")) float NormalLifetime=.85f;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="피해 숫자", meta=(DisplayName="치명타 숫자 유지 시간",ClampMin="0.1")) float CriticalLifetime=1.05f;
};

/** Copies values at impact; never dereferences the defeated target while animating. */
UCLASS(NotBlueprintable,Transient)
class ACTION_ROGUELIKE_API AARCombatSpriteEffect : public AActor
{
    GENERATED_BODY()
public:
    AARCombatSpriteEffect();
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void Tick(float DeltaSeconds) override;
    void StartNumber(UARCombatPresentationProfile* Profile,const FARCombatDamageResult& Result,int32 Sequence);
    void StartFeedback(UARHitFeedbackProfile* Profile,int32 Damage,UPaperSprite* Label,int32 Sequence);
    void StartHit(UPaperFlipbook* Animation,FVector Direction);
    void StartWind(const FARPresentationWind& Wind,AActor* Execution,FVector Direction,float Rate);
    void QueueWind(const FARPresentationWind& Wind,AActor* Execution,AActor* Player,AActor* Visual,FVector Direction);
    void FollowPlayer(AActor* Player) { FollowingPlayer=Player; }
    void StartPhase(const FARPresentationPhase& Phase,AActor* Execution,AActor* Player,FVector Direction);
    void StartMagicMotes(AActor* Sword);
    /** 1.0.3.1.1: 검풍·단계 그림 배율 = DA 월드 배율 × 이 값(무기 판정과 같은 사거리 배율). StartWind 전에 정한다. */
    void SetRangeScale(float Scale) { RangeScale=FMath::IsFinite(Scale)?FMath::Max(.01f,Scale):1.f; }
    uint64 GetNumberReadyFrame() const { return NumberReadyFrame; }
    bool IsDamageNumber() const { return bNumber; }
private:
    uint64 NumberReadyFrame=0;
    struct FMote { double Birth=0;float Life=.28f;FVector Position;FLinearColor Color;float Width=1; };
    void TickMagicMotes();
    TArray<FMote> Motes;
    double LastMoteBirth=-1;
    FVector PreviousSwordLocation=FVector::ZeroVector;
    int32 MoteSequence=0;
    bool bMagicMotes=false;
    float RangeScale=1;
    UFUNCTION() void RoomEntered(const FARMapContext& Context,UARMapRoomDefinition* Room);
    TWeakObjectPtr<UARMapRuntimeComponent> RoomRuntime;
    UPaperSpriteComponent* AddGlyph(UPaperSprite* Sprite,float Offset);
    UPROPERTY() TObjectPtr<USceneComponent> Root;
    UPROPERTY() TArray<TObjectPtr<UPaperSpriteComponent>> GlyphComponents;
    UPROPERTY() TObjectPtr<UPaperFlipbookComponent> Flipbook;
    UPROPERTY() TObjectPtr<UPaperFlipbookComponent> FrontWind;
    double StartedAt=0;
    float Lifetime=.85f;
    float Rise=50.f;
    float Drift=0;
    FVector Origin;
    bool bNumber=false;
    bool bWind=false;
    bool bTrackExecutionCancellation=true;
    float GenerationSeconds=0;
    float GenerationRate=1;
    float FrozenWindAge=-1;
    float FrozenAt=0;
    TWeakObjectPtr<AActor> SourceExecution;
    UPROPERTY() FARPresentationWind PendingWind;
    TWeakObjectPtr<AActor> PendingPlayer;
    TWeakObjectPtr<AActor> PendingVisual;
    FVector WindDirection=FVector::ForwardVector;
    bool bWindPending=false;
    TWeakObjectPtr<AActor> FollowingPlayer;
    bool bEndWithSource=false;
};

UCLASS()
class ACTION_ROGUELIKE_API UARLegacyWindOverrideComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UARLegacyWindOverrideComponent();
    void HideFor(float Seconds,const TArray<FName>& Fields);
    void Restore();
    virtual void TickComponent(float DeltaTime,ELevelTick Type,FActorComponentTickFunction* Function) override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
private:
    void Refresh();
    TArray<TWeakObjectPtr<USceneComponent>> Hidden;
    TArray<bool> Previous;
    TArray<TWeakObjectPtr<AActor>> HiddenActors;
    TArray<bool> PreviousActors;
    TArray<FName> WatchedFields;
    double Until=0;
};

/** Enemy-side opt-in observer. Attach this to any damageable enemy, not its weapon. */
UCLASS(ClassGroup=(Presentation),meta=(BlueprintSpawnableComponent,DisplayName="피해 숫자 표시"))
class ACTION_ROGUELIKE_API UARDamageNumberComponent : public UARHitVisualComponent
{
    GENERATED_BODY()
public:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="피격 표시",meta=(DisplayName="피해 숫자 표시")) bool bShowDamageNumbers=true;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="피격 표시",meta=(DisplayName="MISS 표시")) bool bShowMiss=true;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="피격 표시",meta=(DisplayName="무적 방패 표시")) bool bShowInvulnerable=true;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="피해 숫자",meta=(DisplayName="표시 설정")) TSoftObjectPtr<UARCombatPresentationProfile> Profile;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="피해 숫자",meta=(DisplayName="화면 위쪽 표시 간격(cm)",ToolTip="카메라의 위쪽 방향으로 띄웁니다. 큰 적에서는 액터 배율만큼 간격이 커지며 글자 크기는 유지됩니다.")) float Height=55;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="피해 숫자",meta=(DisplayName="동시 숫자 상한",ClampMin="1",ClampMax="100")) int32 MaximumNumbers=32;
private:
    UFUNCTION() void DamageApplied(AActor* Target,const FARCombatDamageResult& Result);
    UFUNCTION() void EvadedFeedback(AActor* Target,const FARCombatDamageResult& Result);
    UFUNCTION() void BlockedFeedback(AActor* Target,const FARCombatDamageResult& Result);
    double LastLabel=-100;
    TArray<TWeakObjectPtr<AARCombatSpriteEffect>> ActiveNumbers;
    TArray<FGuid> RecentHits;
    int32 Sequence=0;
};

/** One owner owns each loop handle. Destruction cannot stop another owner's cue. */
UCLASS(ClassGroup=(Presentation),meta=(BlueprintSpawnableComponent,DisplayName="교체형 효과음 재생"))
class ACTION_ROGUELIKE_API UARPresentationAudioComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="효과음",meta=(DisplayName="효과음 설정")) TSoftObjectPtr<UARCombatPresentationProfile> Profile;
    UFUNCTION(BlueprintCallable,Category="효과음",meta=(DisplayName="ID 효과음 재생")) void PlayCue(FName Id);
    UFUNCTION(BlueprintCallable,Category="효과음",meta=(DisplayName="ID 반복음 종료")) void StopCue(FName Id,float FadeSeconds=.08f);
    UFUNCTION(BlueprintCallable,Category="효과음",meta=(DisplayName="모든 반복음 종료")) void StopAllCues();
private:
    UPROPERTY(Transient) TMap<FName,TObjectPtr<UAudioComponent>> Loops;
    TMap<FName,double> LastPlayed;
};

/** Presentation only: observes existing health/combat/acquisition APIs. */
UCLASS(ClassGroup=(Presentation),meta=(BlueprintSpawnableComponent,DisplayName="플레이어 전투·획득 효과음"))
class ACTION_ROGUELIKE_API UARPlayerFeedbackComponent : public UARPresentationAudioComponent
{
    GENERATED_BODY()
public:
    UARPlayerFeedbackComponent();
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void TickComponent(float DeltaTime,ELevelTick TickType,FActorComponentTickFunction* TickFunction) override;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="발소리",meta=(DisplayName="발소리 간격(cm)",ClampMin="20")) float FootstepDistance=110;
private:
    UFUNCTION() void Received(AActor* Target,const FARCombatDamageResult& Result);
    UFUNCTION() void Hit(AActor* Subject,const FARCombatDamageResult& Result);
    UFUNCTION() void Evaded(AActor* Target,const FARCombatDamageResult& Result);
    /** P07 for actual HP recovery. Absorption (lifesteal) is excluded, matching the healing vignette. */
    UFUNCTION() void HealthRestored(AActor* Target,float Applied,const FARSourceInfo& Source,EARHealthRestoreCause Cause);
    UFUNCTION() void ShieldChanged(AActor* Target,float Current,float Delta,FARShieldHandle Handle,EARResourceChangeReason Reason);
    UFUNCTION() void Died(AActor* Target,const FARCombatDamageResult& Result);
    UFUNCTION() void MoneyChanged(AActor* Target,EARStatType Stat,float Before,float After);
    UFUNCTION() void Acquired(const FARAcquisitionResult& Result);
    void PublishMoneyChange(bool bConfirmedReward = false);
    FVector PreviousLocation;
    float Walked=0;
    double LastMoney=0;
    bool bRolling=false;
    int32 Step=0;
};

UCLASS()
class ACTION_ROGUELIKE_API UARCombatPresentationLibrary : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable,Category="전투 연출",meta=(DisplayName="무기 효과음 재생")) static void PlayWeaponCue(AActor* EffectOwner,FName CueId);
    UFUNCTION(BlueprintCallable,Category="전투 연출",meta=(DisplayName="직접 피해일 때 기존 적 피격 점멸"))
    static void FlashLegacyEnemyOnDirectDamage(AActor* Enemy,const FARCombatDamageResult& DamageResult);
    UFUNCTION(BlueprintCallable,Category="전투 연출",meta=(DisplayName="마법검 세계 잔류 입자 시작")) static void StartMagicSwordMotes(AActor* Sword);
    UFUNCTION(BlueprintCallable,Category="전투 연출",meta=(DisplayName="무기 반복음 종료")) static void StopWeaponCue(AActor* EffectOwner,FName CueId);
    UFUNCTION(BlueprintCallable,Category="전투 연출",meta=(DisplayName="무기 반복음 전부 종료")) static void StopWeaponCues(AActor* EffectOwner);
    UFUNCTION(BlueprintCallable,Category="전투 연출",meta=(DisplayName="실제 적중 효과 표시")) static void ShowWeaponHit(AActor* EffectOwner,const FARCombatDamageResult& Result,FName Style,FVector Direction);
    UFUNCTION(BlueprintCallable,Category="전투 연출",meta=(DisplayName="실행 패턴 단계 효과음")) static void PlayAttackPhase(AActor* EffectOwner,int32 PatternKind,FName Phase);
    UFUNCTION(BlueprintCallable,Category="전투 연출",meta=(DisplayName="실행 패턴 실제 적중 표시")) static void ShowAttackHit(AActor* EffectOwner,const FARCombatDamageResult& Result,int32 PatternKind,FVector Direction);
    UFUNCTION(BlueprintCallable,Category="전투 연출",meta=(DisplayName="실행 패턴 검풍 시작",AdvancedDisplay="bPrepareOnly")) static void StartAttackWind(AActor* Execution,AActor* Player,AActor* Visual,int32 PatternKind,FVector Direction,float Rate=1,bool bPrepareOnly=false);
    UFUNCTION(BlueprintPure,Category="전투 연출",meta=(DisplayName="신규 검풍 사용 중")) static bool UsesReplacementWind(AActor* Execution);
};
