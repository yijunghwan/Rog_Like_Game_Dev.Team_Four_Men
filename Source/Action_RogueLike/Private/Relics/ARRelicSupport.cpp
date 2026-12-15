#include "Relics/ARRelicSupport.h"

#include "Engine/World.h"
#include "TimerManager.h"
#include "Kismet/GameplayStatics.h"
#include "PaperFlipbook.h"
#include "PaperFlipbookComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Foundation/Blueprint/ARResourceBlueprintLibrary.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Foundation/Core/ARBodyCenter.h"
#include "Foundation/Items/ARLoadoutItemInstance.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Relics/ARRelicCombatHub.h"
#include "Relics/ARRelicPresentation.h"
#include "Relics/ARRelicRules.h"
#include "Relics/ARRelicVfx.h"

namespace ARRelicSupportConst { constexpr float CmPerPixel = 3.125f; }

UARRelicSupportSubsystem* UARRelicSupportSubsystem::Get(const UObject* WorldContext)
{
	UWorld* W = GEngine ? GEngine->GetWorldFromContextObject(WorldContext, EGetWorldErrorMode::ReturnNull) : nullptr;
	return W ? W->GetSubsystem<UARRelicSupportSubsystem>() : nullptr;
}

bool UARRelicSupportSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* W = Cast<UWorld>(Outer);
	return W && (W->WorldType == EWorldType::Game || W->WorldType == EWorldType::PIE);
}

void UARRelicSupportSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	if (UARRelicCombatHub* Hub = InWorld.GetSubsystem<UARRelicCombatHub>()) Hub->OnSkillUsed.AddUniqueDynamic(this, &UARRelicSupportSubsystem::HandleSkillUsed);
}

void UARRelicSupportSubsystem::Deinitialize()
{
	if (UWorld* W = GetWorld())
	{
		if (UARRelicCombatHub* Hub = W->GetSubsystem<UARRelicCombatHub>()) Hub->OnSkillUsed.RemoveAll(this);
		for (auto& H : Hots) W->GetTimerManager().ClearTimer(H.Value.Timer);
	}
	Hots.Reset();
	Super::Deinitialize();
}

// ---------------------------------------------------------------- 적중 카운터

bool UARRelicSupportSubsystem::GIgnoreHitCounting = false;

int32 UARRelicSupportSubsystem::AddHitCount(FName Key, AActor* Target)
{
	if (GIgnoreHitCounting) return 0; // 메아리 중: 세지 않고 N회째도 아님
	int32& Total = Totals.FindOrAdd(Key);
	++Total;
	if (Target) ++PerTarget.FindOrAdd(Key).FindOrAdd(Target);
	return Total;
}

bool UARRelicSupportSubsystem::AddHitCountEvery(FName Key, AActor* Target, int32 Every, int32& Count)
{
	Count = AddHitCount(Key, Target);
	return Every > 0 && Count % Every == 0;
}

int32 UARRelicSupportSubsystem::GetTargetHitCount(FName Key, AActor* Target) const
{
	const TMap<TWeakObjectPtr<AActor>, int32>* M = PerTarget.Find(Key);
	return M && Target ? M->FindRef(Target) : 0;
}

int32 UARRelicSupportSubsystem::AddConsecutiveHit(FName Key, AActor* Target)
{
	FStreak& S = Streaks.FindOrAdd(Key);
	if (GIgnoreHitCounting) return 0;
	if (S.Target.Get() != Target) { S.Target = Target; S.Count = 0; }
	return ++S.Count;
}

void UARRelicSupportSubsystem::ResetHitCount(FName Key)
{
	Totals.Remove(Key); PerTarget.Remove(Key); Streaks.Remove(Key);
}

// ---------------------------------------------------------------- 회복·보호막

void UARRelicSupportSubsystem::StartHealOverTime(FName Key, float PercentOfMaxHealth, float Interval, int32 Ticks, FName RelicId)
{
	UWorld* W = GetWorld();
	if (!W || Ticks <= 0 || Interval <= 0.f) return;
	FHot& H = Hots.FindOrAdd(Key);
	W->GetTimerManager().ClearTimer(H.Timer);
	H.Left = Ticks; H.Percent = PercentOfMaxHealth; H.RelicId = RelicId;
	W->GetTimerManager().SetTimer(H.Timer, FTimerDelegate::CreateUObject(this, &UARRelicSupportSubsystem::TickHot, Key), Interval, true);
}

int32 UARRelicSupportSubsystem::GetHealOverTimeTicksLeft(FName Key) const
{
	const FHot* H = Hots.Find(Key);
	return H ? H->Left : 0;
}

void UARRelicSupportSubsystem::TickHot(FName Key)
{
	FHot* H = Hots.Find(Key);
	UWorld* W = GetWorld();
	if (!H || !W) return;
	if (UARRelicCombatHub* Hub = W->GetSubsystem<UARRelicCombatHub>()) Hub->HealPlayerPercent(H->Percent, H->RelicId);
	if (--H->Left <= 0) { W->GetTimerManager().ClearTimer(H->Timer); Hots.Remove(Key); }
}

float UARRelicSupportSubsystem::HealMissingPercent(float Percent, FName RelicId)
{
	UWorld* W = GetWorld();
	UARRelicCombatHub* Hub = W ? W->GetSubsystem<UARRelicCombatHub>() : nullptr;
	const AARPlayerCharacter* P = Hub ? Hub->GetPlayer() : nullptr;
	const UARHealthComponent* Health = P ? P->FindComponentByClass<UARHealthComponent>() : nullptr;
	if (!Health) return 0.f;
	const float Missing = FMath::Max(0.f, Health->GetMaxHealth() - Health->GetCurrentHealth());
	return Hub->HealPlayer(Missing * Percent / 100.f, RelicId);
}

void UARRelicSupportSubsystem::GainShieldPercentTimed(float Percent, float Seconds, FName SourceId)
{
	UWorld* W = GetWorld();
	UARRelicCombatHub* Hub = W ? W->GetSubsystem<UARRelicCombatHub>() : nullptr;
	AARPlayerCharacter* P = Hub ? Hub->GetPlayer() : nullptr;
	const UARHealthComponent* Health = P ? P->FindComponentByClass<UARHealthComponent>() : nullptr;
	if (!Health || Percent <= 0.f) return;
	FARShieldSpec Spec;
	Spec.Amount = Health->GetMaxHealth() * Percent / 100.f;
	Spec.Duration = Seconds > 0.f ? Seconds : -1.f;
	Spec.Source.Category = EARModifierSourceCategory::Relic; Spec.Source.SourceId = SourceId;
	bool bOk = false; float Total = 0.f;
	UARResourceBlueprintLibrary::ApplyShield(P, Spec, bOk, Total);
}

void UARRelicSupportSubsystem::NotifyFirstAidHeal(FName RelicId)
{
	const UARRelicRuleSubsystem* Rules = GetWorld() ? GetWorld()->GetSubsystem<UARRelicRuleSubsystem>() : nullptr;
	if (!Rules || Rules->GetSetCount(FirstAidSetId) < 2) return;
	GainShieldPercentTimed(FirstAidShieldPercent, FirstAidShieldSeconds, FName(FString(FirstAidSetId) + TEXT(".Shield")));
	++FirstAidShields;
}

void UARRelicSupportSubsystem::HandleSkillUsed(FName SkillId, int32 ActiveRelicSlot)
{
	// 액티브 구급 유물(N080 · N150 · N194 · N207)은 쓰면 바로 회복한다 → 쓸 때 구급 2세트 보호막
	if (ActiveRelicSlot <= 0) return;
	UARRelicCombatHub* Hub = GetWorld() ? GetWorld()->GetSubsystem<UARRelicCombatHub>() : nullptr;
	const AARPlayerCharacter* P = Hub ? Hub->GetPlayer() : nullptr;
	const UARLoadoutComponent* Loadout = P ? P->GetLoadoutComponent() : nullptr;
	if (!Loadout) return;
	for (const UARLoadoutItemInstance* Item : Loadout->GetActiveRelics())
	{
		const UARItemDefinition* Def = IsValid(Item) ? Item->GetItemDefinition() : nullptr;
		if (!Def || !Def->SkillDefinitions.ContainsByPredicate([&](const auto& S) { return S.SkillId == SkillId; })) continue;
		if (UARRelicPresentationLibrary::IsRelicInSet(Def, FirstAidSetId)) NotifyFirstAidHeal(SkillId);
		return;
	}
}

AARRelicSummon* UARRelicSupportSubsystem::SpawnTurret(const UARRelicFxDefinition* Definition, float ForwardCm, float LifeSeconds, float FireInterval, float RangeCm, const TArray<FARRelicShotSpec>& Shots, FName SummonSoundId)
{
	UWorld* W = GetWorld();
	UARRelicCombatHub* Hub = W ? W->GetSubsystem<UARRelicCombatHub>() : nullptr;
	AARPlayerCharacter* P = Hub ? Hub->GetPlayer() : nullptr;
	if (!P) return nullptr;
	FVector Aim = P->GetAimDirection().GetSafeNormal2D();
	if (Aim.IsNearlyZero()) Aim = FVector(0, 1, 0);
	FVector At = ARBody::Center(P) + Aim * ForwardCm;
	FActorSpawnParameters Params; Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AARRelicSummon* S = W->SpawnActor<AARRelicSummon>(At, FRotator::ZeroRotator, Params);
	if (S) S->Setup(Definition, LifeSeconds, FireInterval, RangeCm, Shots);
	if (!SummonSoundId.IsNone()) if (UARRelicVfxSubsystem* V = W->GetSubsystem<UARRelicVfxSubsystem>()) V->PlayRelicSound(SummonSoundId);
	return S;
}

// ---------------------------------------------------------------- 소환물

AARRelicSummon::AARRelicSummon()
{
	PrimaryActorTick.bCanEverTick = true;
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
	SetActorEnableCollision(false);
}

FName AARRelicSummon::FacingKeyFor(const FVector& Direction)
{
	static const TCHAR* Keys[8] = { TEXT("body_E"), TEXT("body_NE"), TEXT("body_N"), TEXT("body_NW"), TEXT("body_W"), TEXT("body_SW"), TEXT("body_S"), TEXT("body_SE") };
	if (Direction.IsNearlyZero()) return TEXT("body_S");
	const double Deg = FMath::RadiansToDegrees(FMath::Atan2(Direction.X, Direction.Y)); // 화면 위(+X)가 북
	const int32 Octant = (FMath::RoundToInt(Deg / 45.0) % 8 + 8) % 8;
	return Keys[Octant];
}

void AARRelicSummon::Setup(const UARRelicFxDefinition* InDefinition, float InLife, float InInterval, float InRangeCm, const TArray<FARRelicShotSpec>& InShots)
{
	Definition = InDefinition; Life = InLife; Interval = FMath::Max(.05f, InInterval); RangeCm = InRangeCm; Shots = InShots;
	BodyComp = NewObject<UPaperFlipbookComponent>(this);
	BodyComp->SetupAttachment(GetRootComponent());
	BodyComp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	BodyComp->SetCastShadow(false);
	BodyComp->SetCanEverAffectNavigation(false);
	BodyComp->SetLooping(false);
	BodyComp->RegisterComponent();
	Face(FVector(-1, 0, 0));  // 처음은 남쪽(화면 아래)을 본다
	NextShot = Interval;  // 사용자 Q16: 1초마다 → 첫 발은 1초 뒤
	Place();
}

void AARRelicSummon::Face(const FVector& Direction)
{
	Facing = FacingKeyFor(Direction);
	const FARRelicFxPart* Part = Definition ? Definition->FindPart(Facing) : nullptr;
	if (BodyComp && Part && Part->Flipbook && BodyComp->GetFlipbook() != Part->Flipbook)
	{
		BodyComp->SetFlipbook(Part->Flipbook);
		BodyComp->SetNewTime(0.f);
		BodyComp->Stop();
	}
}

void AARRelicSummon::Place()
{
	const APlayerCameraManager* Camera = UGameplayStatics::GetPlayerCameraManager(this, 0);
	const FRotator CamRot = Camera ? Camera->GetCameraRotation() : FRotator(-90, 0, 0);
	const FVector Right = CamRot.RotateVector(FVector::YAxisVector), Up = CamRot.RotateVector(FVector::ZAxisVector);
	if (BodyComp) BodyComp->SetWorldLocationAndRotation(GetActorLocation() + FVector(0, 0, 4), FRotationMatrix::MakeFromXZ(Right, Up).ToQuat());
}

void AARRelicSummon::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Age += DeltaSeconds;
	if (Age >= Life) { Destroy(); return; }
	Place();
	NextShot -= DeltaSeconds;
	if (NextShot > 0.f || Shots.IsEmpty()) return;
	UARRelicCombatHub* Hub = GetWorld() ? GetWorld()->GetSubsystem<UARRelicCombatHub>() : nullptr;
	if (!Hub) return;
	const FVector From = GetActorLocation();
	const TArray<AActor*> Near = Hub->GetNearestEnemies(From, 1, RangeCm / ARRelicSupportConst::CmPerPixel, TArray<AActor*>());
	if (Near.IsEmpty()) { NextShot = 0.f; return; }  // 적이 들어오면 바로 쏜다
	NextShot += Interval;
	const FVector Target = UARRelicVfxSubsystem::GetVisualCenter(Near[0]);
	const FVector Dir = FVector(Target.X - From.X, Target.Y - From.Y, 0).GetSafeNormal();
	Face(Dir);
	if (BodyComp) BodyComp->PlayFromStart();
	FARRelicShotSpec Spec = Shots[ShotIndex(ShotsFired, Shots.Num())];
	Spec.RangeCm = RangeCm + 64.f;
	// 본체 피벗은 바닥(20,36) → 포신 끝은 화면 위로 약 14px, 조준 쪽으로 12px
	const FVector Muzzle = From + Dir * 12.f * ARRelicSupportConst::CmPerPixel + FVector(14.f * ARRelicSupportConst::CmPerPixel, 0, 2);
	if (Definition) UARRelicFxLibrary::PlayRelicFx(this, Definition, TEXT("muzzle"), nullptr, Muzzle, Dir);
	UARRelicFxLibrary::FireRelicProjectile(this, Definition, Spec, Muzzle, Dir);
	++ShotsFired;
}

// ---------------------------------------------------------------- BP 노드

bool UARRelicSupportLibrary::RelicHitEvery(const UObject* WorldContext, FName Key, AActor* Target, int32 Every, int32& Count)
{
	Count = 0;
	UARRelicSupportSubsystem* S = UARRelicSupportSubsystem::Get(WorldContext);
	return S && S->AddHitCountEvery(Key, Target, Every, Count);
}

float UARRelicSupportLibrary::RelicHealMissingPercent(const UObject* WorldContext, float Percent, FName RelicId)
{
	UARRelicSupportSubsystem* S = UARRelicSupportSubsystem::Get(WorldContext);
	return S ? S->HealMissingPercent(Percent, RelicId) : 0.f;
}

void UARRelicSupportLibrary::RelicStartHealOverTime(const UObject* WorldContext, FName Key, float PercentOfMaxHealth, float Interval, int32 Ticks, FName RelicId)
{
	if (UARRelicSupportSubsystem* S = UARRelicSupportSubsystem::Get(WorldContext)) S->StartHealOverTime(Key, PercentOfMaxHealth, Interval, Ticks, RelicId);
}

AARRelicSummon* UARRelicSupportLibrary::RelicSpawnTurret(const UObject* WorldContext, const UARRelicFxDefinition* Definition, FName RelicId, float ForwardCm, float LifeSeconds, float FireInterval, float RangeCm,
	float Multiplier, EARRelicDamageScale FirstScale, EARDamageAttribute FirstAttribute, FName FirstPart, EARRelicDamageScale SecondScale, EARDamageAttribute SecondAttribute, FName SecondPart, FName SummonSoundId)
{
	UARRelicSupportSubsystem* S = UARRelicSupportSubsystem::Get(WorldContext);
	if (!S) return nullptr;
	// 사용자 Q08: 소환물 피해는 적중이 아니다 → 일반 피해(Plain)
	TArray<FARRelicShotSpec> Shots;
	for (int32 I = 0; I < 2; ++I)
	{
		FARRelicShotSpec Spec;
		Spec.Multiplier = Multiplier; Spec.Scale = I ? SecondScale : FirstScale; Spec.Attribute = I ? SecondAttribute : FirstAttribute;
		Spec.Kind = EARRelicDamageKind::Plain; Spec.RelicId = RelicId; Spec.SpeedCm = 2400.f; Spec.BodyPart = I ? SecondPart : FirstPart;
		Shots.Add(Spec);
	}
	return S->SpawnTurret(Definition, ForwardCm, LifeSeconds, FireInterval, RangeCm, Shots, SummonSoundId);
}
