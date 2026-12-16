#include "Relics/ARRelicBehaviorsB.h"

#include "EngineUtils.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "TimerManager.h"
#include "NavigationSystem.h"
#include "PaperFlipbook.h"
#include "PaperFlipbookComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SphereComponent.h"
#include "GameFramework/Character.h"
#include "Kismet/GameplayStatics.h"
#include "Foundation/Blueprint/ARCombatBlueprintLibrary.h"
#include "Foundation/Blueprint/ARResourceBlueprintLibrary.h"
#include "Foundation/Blueprint/ARStatsBlueprintLibrary.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Combat/ARCombatSubsystem.h"
#include "Foundation/Components/ARActionComponent.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Foundation/Components/ARManaComponent.h"
#include "Foundation/Components/ARMovementControlComponent.h"
#include "Foundation/Components/ARStaminaComponent.h"
#include "Foundation/Components/ARStatusEffectComponent.h"
#include "Foundation/Core/ARBodyCenter.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Relics/ARRelicFx.h"
#include "Relics/ARRelicRules.h"
#include "Relics/ARRelicSupport.h"
#include "Relics/ARRelicVfx.h"

bool UARRelicBehaviorB::GIsEchoingHit = false;

namespace ARRelicB
{
	constexpr float CmPerPx = 3.125f;
	FARSourceInfo Src(FName Id) { FARSourceInfo S; S.Category = EARModifierSourceCategory::Relic; S.SourceId = Id; return S; }
	UARRelicCombatHub* HubOf(const UWorld* W) { return W ? W->GetSubsystem<UARRelicCombatHub>() : nullptr; }
	FVector Flat(const FVector& V) { FVector R = V; R.Z = 0; return R.GetSafeNormal(); }
	/** 직선 위 적(시작점·방향·길이 cm·폭 cm), 가까운 순서 */
	TArray<AActor*> OnLine(UARRelicCombatHub* Hub, const FVector& Origin, const FVector& Dir, float LengthCm, float WidthCm)
	{
		TArray<AActor*> Out = Hub ? Hub->GetEnemiesOnLine(Origin, Dir, LengthCm / CmPerPx, WidthCm / CmPerPx) : TArray<AActor*>();
		Out.Sort([&](const AActor& A, const AActor& B) { return FVector::DistSquared2D(A.GetActorLocation(), Origin) < FVector::DistSquared2D(B.GetActorLocation(), Origin); });
		return Out;
	}
	/** 반경(cm) 안 적 */
	TArray<AActor*> Within(UARRelicCombatHub* Hub, const FVector& Center, float RadiusCm)
	{
		TArray<AActor*> Out;
		if (!Hub) return Out;
		for (AActor* E : Hub->GetLivingEnemies())
			if (FVector::Dist2D(UARRelicVfxSubsystem::GetVisualCenter(E), Center) <= RadiusCm) Out.Add(E);
		return Out;
	}
	/** 12-15: 발밑(캡슐 아래 60cm 안)에 플레이어가 서는 바닥이 있나 */
	bool HasFloor(const AARPlayerCharacter* P, const FVector& At)
	{
		const UCapsuleComponent* C = P ? P->GetCapsuleComponent() : nullptr;
		UWorld* W = P ? P->GetWorld() : nullptr;
		if (!C || !W) return false;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(ARRelicFloor), false, P);
		FCollisionResponseParams RP; RP.CollisionResponse = C->GetCollisionResponseToChannels();
		return W->LineTraceTestByChannel(At, At - FVector(0, 0, C->GetScaledCapsuleHalfHeight() + 60.f), C->GetCollisionObjectType(), Q, RP);
	}
	/** 12-15: 플레이어 캡슐이 그 자리(높이 그대로)에 설 수 있나: 벽·물건에 막히지 않고, bFloor면 발밑에 바닥도 있어야 한다 */
	bool CanStand(const AARPlayerCharacter* P, const FVector& At, bool bFloor, const AActor* Ignore = nullptr)
	{
		const UCapsuleComponent* C = P ? P->GetCapsuleComponent() : nullptr;
		UWorld* W = P ? P->GetWorld() : nullptr;
		if (!C || !W) return false;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(ARRelicStand), false, P);
		if (Ignore) Q.AddIgnoredActor(Ignore);
		FCollisionResponseParams RP; RP.CollisionResponse = C->GetCollisionResponseToChannels();
		// 바닥에 닿은 캡슐이 바닥과 겹친다고 보지 않게 2cm 줄여 본다
		if (W->OverlapBlockingTestByChannel(At, FQuat::Identity, C->GetCollisionObjectType(), C->GetCollisionShape(-2.f), Q, RP)) return false;
		return !bFloor || HasFloor(P, At);
	}
	/** 12-15: 시작점에서 방향으로 벽(WorldStatic)까지 거리(cm, 없으면 MaxCm) */
	float WallDistance(const UWorld* W, const FVector& From, const FVector& Dir, float MaxCm, const AActor* Ignore)
	{
		FHitResult Hit;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(ARRelicWall), false, Ignore);
		return W && W->LineTraceSingleByObjectType(Hit, From, From + Dir * MaxCm, FCollisionObjectQueryParams(ECC_WorldStatic), Q) ? Hit.Distance : MaxCm;
	}
	float CapsuleRadius(const AActor* A, float Fallback = 30.f)
	{
		const ACharacter* C = Cast<ACharacter>(A);
		return C && C->GetCapsuleComponent() ? C->GetCapsuleComponent()->GetScaledCapsuleRadius() : Fallback;
	}
}
using namespace ARRelicB;

// =====================================================================================================================
// 공용 서브시스템

UARRelicBSubsystem* UARRelicBSubsystem::Get(const UObject* WorldContext)
{
	UWorld* W = GEngine ? GEngine->GetWorldFromContextObject(WorldContext, EGetWorldErrorMode::ReturnNull) : nullptr;
	return W ? W->GetSubsystem<UARRelicBSubsystem>() : nullptr;
}

bool UARRelicBSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* W = Cast<UWorld>(Outer);
	return W && (W->WorldType == EWorldType::Game || W->WorldType == EWorldType::PIE);
}

void UARRelicBSubsystem::OnWorldBeginPlay(UWorld& InWorld) { Super::OnWorldBeginPlay(InWorld); }

void UARRelicBSubsystem::Deinitialize()
{
	if (UARLoadoutComponent* L = BoundLoadout.Get()) L->OnCanExecuteSkillNative.Remove(CanExecuteHandle);
	for (const TWeakObjectPtr<AActor>& A : SlowedActors) if (A.IsValid()) A->CustomTimeDilation = 1.f;
	SlowedActors.Reset();
	Super::Deinitialize();
}

TStatId UARRelicBSubsystem::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UARRelicBSubsystem, STATGROUP_Tickables); }

double UARRelicBSubsystem::Now() const { const UWorld* W = GetWorld(); return W ? W->GetTimeSeconds() : 0.0; }

void UARRelicBSubsystem::ApplyDot(AActor* Target, FName RelicId, float Multiplier, EARRelicDamageScale Scale, EARDamageAttribute Attribute, float Interval, float Duration, FName OnPart, FName LoopPart, FName OffPart)
{
	if (!IsValid(Target) || Duration <= 0.f || Interval <= 0.f) return;
	for (FARRelicBDot& D : Dots)
		if (D.Target.Get() == Target && D.RelicId == RelicId) { D.Left = Duration; D.Multiplier = Multiplier; return; } // 겹치지 않고 시간만 갱신
	FARRelicBDot& D = Dots.AddDefaulted_GetRef();
	D.Target = Target; D.RelicId = RelicId; D.Multiplier = Multiplier; D.Scale = Scale; D.Attribute = Attribute;
	D.Interval = Interval; D.Left = Duration; D.NextTick = Interval; D.LoopPart = LoopPart; D.OffPart = OffPart;
	if (UARRelicFxDefinition* Fx = UARRelicFxLibrary::LoadRelicFxDefinition(RelicId))
	{
		if (!OnPart.IsNone()) UARRelicFxLibrary::PlayRelicFx(this, Fx, OnPart, Target, FVector::ZeroVector, FVector::ZeroVector);
		if (!LoopPart.IsNone()) D.Loop = UARRelicFxLibrary::PlayRelicFx(this, Fx, LoopPart, Target, FVector::ZeroVector, FVector::ZeroVector);
	}
}

int32 UARRelicBSubsystem::GetDotCount(FName RelicId) const
{
	int32 N = 0;
	for (const FARRelicBDot& D : Dots) if (D.RelicId == RelicId && D.Target.IsValid()) ++N;
	return N;
}

void UARRelicBSubsystem::StartWorldSlow(FName SourceId, float Rate, float Seconds)
{
	Slows.Add(SourceId, TPair<float, double>(FMath::Clamp(Rate, .001f, 1.f), Now() + Seconds));
	ApplySlowToWorld();
}

void UARRelicBSubsystem::StopWorldSlow(FName SourceId)
{
	Slows.Remove(SourceId);
	ApplySlowToWorld();
}

float UARRelicBSubsystem::GetWorldSlowRate() const
{
	float Rate = 1.f;
	for (const auto& S : Slows) Rate = FMath::Min(Rate, S.Value.Key);
	return Rate;
}

bool UARRelicBSubsystem::ShouldSlowActor(const AActor* Actor) const
{
	if (!IsValid(Actor)) return false;
	UARRelicCombatHub* Hub = HubOf(GetWorld());
	const AActor* P = Hub ? Hub->GetPlayer() : nullptr;
	if (!P || Actor == P) return false;
	// 플레이어 쪽(Q27): 플레이어가 소유·발사한 것, 유물 연출·투사체·소환물
	if (Actor->IsA<AARRelicFxPlayer>() || Actor->IsA<AARRelicProjectile>() || Actor->IsA<AARRelicSummon>() || Actor->IsA<AARRelicWanderer>()) return false;
	for (const AActor* O = Actor->GetOwner(); O; O = O->GetOwner()) if (O == P) return false;
	if (Actor->GetInstigator() == P) return false;
	// 적, 그리고 적이 소유·발사한 것(적 투사체·적 연출)만. 카메라·관리자 같은 나머지는 그대로
	if (Hub->IsEnemyActor(Actor)) return true;
	for (const AActor* O = Actor->GetOwner(); O; O = O->GetOwner()) if (Hub->IsEnemyActor(O)) return true;
	return Actor->GetInstigator() && Hub->IsEnemyActor(Actor->GetInstigator());
}

void UARRelicBSubsystem::ApplySlowToWorld()
{
	const float Rate = GetWorldSlowRate();
	if (Rate >= 1.f)
	{
		for (const TWeakObjectPtr<AActor>& A : SlowedActors) if (A.IsValid()) A->CustomTimeDilation = 1.f;
		SlowedActors.Reset();
		return;
	}
	if (UWorld* W = GetWorld())
		for (TActorIterator<AActor> It(W); It; ++It)
			if (ShouldSlowActor(*It)) { It->CustomTimeDilation = Rate; SlowedActors.Add(*It); }
}

void UARRelicBSubsystem::UnblockSkills(FName SourceId) { SkillBlocks.Remove(SourceId); SkillBlockExempt.Remove(SourceId); }

void UARRelicBSubsystem::BlockSkills(FName SourceId, float Seconds, const UARLoadoutItemInstance* Exempt)
{
	SkillBlocks.Add(SourceId, Now() + Seconds);
	if (Exempt) SkillBlockExempt.Add(SourceId, Exempt); else SkillBlockExempt.Remove(SourceId);
	UARRelicCombatHub* Hub = HubOf(GetWorld());
	AARPlayerCharacter* P = Hub ? Hub->GetPlayer() : nullptr;
	UARLoadoutComponent* L = P ? P->GetLoadoutComponent() : nullptr;
	if (L && BoundLoadout.Get() != L)
	{
		if (UARLoadoutComponent* Old = BoundLoadout.Get()) Old->OnCanExecuteSkillNative.Remove(CanExecuteHandle);
		CanExecuteHandle = L->OnCanExecuteSkillNative.AddUObject(this, &UARRelicBSubsystem::HandleCanExecute);
		BoundLoadout = L;
	}
}

bool UARRelicBSubsystem::AreSkillsBlocked() const
{
	const double T = Now();
	for (const auto& B : SkillBlocks) if (B.Value > T) return true;
	return false;
}

void UARRelicBSubsystem::HandleCanExecute(const UARLoadoutItemInstance* Instance, const FARSkillDefinition& Skill, bool& bBlock)
{
	// N193: 무기·스킬·유물 사용 불가(이동·구르기는 스킬이 아님). N195는 자기 다시 누름만 허용
	if (bBlock) return;
	const double T = Now();
	for (const auto& B : SkillBlocks)
		if (B.Value > T && SkillBlockExempt.FindRef(B.Key).Get() != Instance) { bBlock = true; return; }
}

void UARRelicBSubsystem::RefreshPrecisionRing()
{
	UARRelicCombatHub* Hub = HubOf(GetWorld());
	AARPlayerCharacter* P = Hub ? Hub->GetPlayer() : nullptr;
	const UARLoadoutComponent* L = P ? P->GetLoadoutComponent() : nullptr;
	FName Owner;
	if (L)
		for (const UARLoadoutItemInstance* I : L->GetPassiveRelics())
			if (const UARRelicB_Sweet* S = Cast<UARRelicB_Sweet>(I)) if (S->IsRegistered()) { Owner = S->RelicId(); break; }
	if (Owner.IsNone())
	{
		if (AARRelicFxPlayer* R = Ring.Get()) R->StopLoops();
		Ring.Reset();
		return;
	}
	if (Ring.IsValid()) return;
	if (UARRelicFxDefinition* Fx = UARRelicFxLibrary::LoadRelicFxDefinition(Owner))
		Ring = UARRelicFxLibrary::PlayRelicFx(this, Fx, TEXT("ring_idle"), P, FVector::ZeroVector, FVector::ZeroVector);
	// 0.11.0.1 E2: 거리 250~350cm → 200~300cm. 고리 그림(250~350 기준)을 가운데 반경 비율(250/300)로 줄인다(그림 재제작 없음)
	if (AARRelicFxPlayer* R = Ring.Get()) R->SetVisualScale(250.f / 300.f);
}

void UARRelicBSubsystem::PlayPrecisionHit(AActor* Target)
{
	if (GFrameCounter == LastPrecisionFrame || !IsValid(Target)) return;
	LastPrecisionFrame = GFrameCounter;
	UARRelicCombatHub* Hub = HubOf(GetWorld());
	AARPlayerCharacter* P = Hub ? Hub->GetPlayer() : nullptr;
	if (!P) return;
	// 8방향(화면 오른쪽 = +Y = E, 위 = +X = N)
	const FVector D = UARRelicVfxSubsystem::GetVisualCenter(Target) - ARBody::Center(P);
	const float Deg = FMath::RadiansToDegrees(FMath::Atan2(D.X, D.Y)); // 0 = E, 90 = N
	static const TCHAR* Keys[8] = { TEXT("hit_E"), TEXT("hit_NE"), TEXT("hit_N"), TEXT("hit_NW"), TEXT("hit_W"), TEXT("hit_SW"), TEXT("hit_S"), TEXT("hit_SE") };
	const int32 Idx = ((FMath::RoundToInt(Deg / 45.f) % 8) + 8) % 8;
	if (UARRelicFxDefinition* Fx = UARRelicFxLibrary::LoadRelicFxDefinition(TEXT("N164")))
		UARRelicFxLibrary::PlayRelicFx(this, Fx, Keys[Idx], P, FVector::ZeroVector, FVector::ZeroVector);
}

void UARRelicBSubsystem::Tick(float DeltaTime)
{
	UWorld* W = GetWorld();
	if (!W || W->IsPaused()) return;
	// 시간 느림 정리·새로 생긴 액터에 배속
	if (Slows.Num())
	{
		const double T = Now();
		bool bChanged = false;
		for (auto It = Slows.CreateIterator(); It; ++It) if (It->Value.Value <= T) { It.RemoveCurrent(); bChanged = true; }
		if (bChanged || Slows.Num()) ApplySlowToWorld();
	}
	// 지속 피해(Q27: 적에게 걸린 지속 피해 틱도 느려짐 → 세상 배속을 곱한다)
	if (Dots.Num())
	{
		UARRelicCombatHub* Hub = HubOf(W);
		const float Dt = DeltaTime * GetWorldSlowRate();
		for (int32 i = Dots.Num() - 1; i >= 0; --i)
		{
			FARRelicBDot& D = Dots[i];
			AActor* T = D.Target.Get();
			const bool bAlive = T && Hub && Hub->GetEnemyHealthFraction(T) > 0.f;
			D.Left -= Dt; D.NextTick -= Dt;
			if (bAlive && D.NextTick <= 0.f)
			{
				D.NextTick += D.Interval;
				Hub->ApplyRelicDamageScaled(T, D.Multiplier, D.Scale, D.Attribute, D.RelicId, EARRelicDamageKind::Tick, false);
			}
			if (!bAlive || D.Left <= 0.f)
			{
				if (AARRelicFxPlayer* L = D.Loop.Get()) L->StopLoops();
				if (bAlive && !D.OffPart.IsNone())
					if (UARRelicFxDefinition* Fx = UARRelicFxLibrary::LoadRelicFxDefinition(D.RelicId))
						UARRelicFxLibrary::PlayRelicFx(this, Fx, D.OffPart, T, FVector::ZeroVector, FVector::ZeroVector);
				Dots.RemoveAt(i);
			}
		}
	}
}

// =====================================================================================================================
// 바탕

FName UARRelicBehaviorB::RelicId() const
{
	const UARItemDefinition* D = GetItemDefinition();
	return D ? FName(*D->GetName().Replace(TEXT("DA_Relic_"), TEXT(""))) : NAME_None;
}

UARRelicCombatHub* UARRelicBehaviorB::Hub() const { return HubOf(GetWorld()); }
UARRelicRuleSubsystem* UARRelicBehaviorB::Rules() const { return GetWorld() ? GetWorld()->GetSubsystem<UARRelicRuleSubsystem>() : nullptr; }
UARRelicSupportSubsystem* UARRelicBehaviorB::Support() const { return GetWorld() ? GetWorld()->GetSubsystem<UARRelicSupportSubsystem>() : nullptr; }
UARRelicBSubsystem* UARRelicBehaviorB::BSys() const { return GetWorld() ? GetWorld()->GetSubsystem<UARRelicBSubsystem>() : nullptr; }

UARRelicFxDefinition* UARRelicBehaviorB::FxDef() const
{
	if (!CachedFx.IsValid()) CachedFx = UARRelicFxLibrary::LoadRelicFxDefinition(RelicId());
	return CachedFx.Get();
}

AARRelicFxPlayer* UARRelicBehaviorB::Play(FName PartOrGroup, AActor* Target, FVector Location, FVector Direction) const
{
	UARRelicFxDefinition* Fx = FxDef();
	if (!Fx) return nullptr;
	return UARRelicFxLibrary::PlayRelicFx(this, Fx, PartOrGroup, Target ? Target : (Location.IsZero() ? Cast<AActor>(Player()) : nullptr), Location, Direction);
}

void UARRelicBehaviorB::Aura(bool bOn, FName InKey) const
{
	if (UARRelicFxDefinition* Fx = FxDef()) UARRelicFxLibrary::SetRelicAura(this, Fx, InKey.IsNone() ? RelicId() : InKey, bOn, Player());
}

FName UARRelicBehaviorB::SkillId() const
{
	const UARItemDefinition* D = GetItemDefinition();
	return D && D->SkillDefinitions.Num() ? D->SkillDefinitions[0].SkillId : NAME_None;
}

void UARRelicBehaviorB::EndSkillAction(FARActionHandle Handle) const
{
	AARPlayerCharacter* P = Player();
	UARActionComponent* A = P ? P->GetActionComponent() : nullptr;
	if (A && A->IsActionActive(Handle)) A->EndAction(Handle);
}

void UARRelicBehaviorB::SetCooldown(float BaseSeconds)
{
	if (BaseSeconds <= 0.f) { SetItemSkillCooldown(SkillId(), 0.f); return; }
	const UARItemDefinition* D = GetItemDefinition();
	const FARSkillDefinition* S = D && D->SkillDefinitions.Num() ? &D->SkillDefinitions[0] : nullptr;
	bool bOk = false;
	const float C = UARStatsBlueprintLibrary::CalculateSkillCooldown(Player(), BaseSeconds, S ? S->MinimumCooldown : 0.f, bOk, S && S->bScaleWithAttackSpeed, !S || S->bApplyCooldownReduction);
	SetItemSkillCooldown(SkillId(), bOk ? C : BaseSeconds);
}
double UARRelicBehaviorB::Now() const { return GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0; }

FVector UARRelicBehaviorB::Aim() const
{
	const AARPlayerCharacter* P = Player();
	FVector A = P ? Flat(P->GetAimDirection()) : FVector::ZeroVector;
	return A.IsNearlyZero() ? FVector(0, 1, 0) : A;
}

FVector UARRelicBehaviorB::Center() const { return Player() ? ARBody::Center(Player()) : FVector::ZeroVector; }

float UARRelicBehaviorB::MaxHealth() const
{
	const AARPlayerCharacter* P = Player();
	const UARHealthComponent* H = P ? P->GetHealthComponent() : nullptr;
	return H ? H->GetMaxHealth() : 0.f;
}

float UARRelicBehaviorB::HealthFraction() const { return Hub() ? Hub()->GetPlayerHealthFraction() : 0.f; }

bool UARRelicBehaviorB::IsCountedHit(const FARRelicHitInfo& Hit) { return Hit.Depth == 0 && !GIsEchoingHit && IsValid(Hit.Target); }
bool UARRelicBehaviorB::IsEffectHit(const FARRelicHitInfo& Hit) { return Hit.Depth == 0 && IsValid(Hit.Target); }

void UARRelicBehaviorB::TimedStat(const TCHAR* Suffix, EARStatType Stat, EARStatModifierOperation Op, float Value, float Seconds) const
{
	if (UARRelicCombatHub* H = Hub()) H->ApplyPlayerStatTimed(Key(Suffix), Stat, Op, Value, Seconds);
}

void UARRelicBehaviorB::HeldStat(const TCHAR* Suffix, EARStatType Stat, EARStatModifierOperation Op, float Value, bool bOn) const
{
	if (UARRelicCombatHub* H = Hub()) H->SetPlayerStatEx(Key(Suffix), Stat, Op, Value, bOn);
}

void UARRelicBehaviorB::TimedGuaranteedEvasion(float Seconds) const
{
	AARPlayerCharacter* P = Player();
	if (!P || Seconds <= 0.f) return;
	const FName Id = Key(TEXT("Evade"));
	UARStatsBlueprintLibrary::RemoveStatModifiersBySource(P, EARModifierSourceCategory::Relic, Id);
	FARStatModifierSpec Spec; Spec.StatType = EARStatType::Evasion; Spec.Operation = EARStatModifierOperation::Flat; Spec.Value = 0.f;
	Spec.Duration = Seconds; Spec.bGuaranteeEvasion = true; Spec.Source = Src(Id);
	bool bOk = false; UARStatsBlueprintLibrary::ApplyStatModifier(P, Spec, bOk);
}

void UARRelicBehaviorB::TimedSuperArmor(float Seconds)
{
	FARSuperArmorSpec Spec; Spec.Duration = Seconds; Spec.Source = Src(Key(TEXT("Armor")));
	bool bOk = false; ApplyItemSuperArmor(Spec, bOk);
}

void UARRelicBehaviorB::TimedCCImmunity(float Seconds)
{
	if (UARRelicCombatHub* H = Hub()) H->ApplyPlayerCCImmunity(Seconds, Key(TEXT("Unstoppable")));
}

bool UARRelicBehaviorB::PassesStaggerCheck(AActor* Enemy, float Check)
{
	return IsValid(Enemy) && UARStatsBlueprintLibrary::GetFinalStat(Enemy, EARStatType::StaggerResistance) < Check;
}

void UARRelicBehaviorB::VoidSelfDamage(float Amount) const
{
	// KillPlayer와 같은 길: 회피·보호막·사망 방지를 거치지 않는 공허 피해(보호막 무시)
	AARPlayerCharacter* P = Player();
	UARHealthComponent* H = P ? P->GetHealthComponent() : nullptr;
	if (!H || H->IsDead() || Amount <= 0.f) return;
	FARCombatDamageResult R;
	R.Outcome = EARDamageOutcome::Applied;
	R.FailureReason = EARRequestResult::Success;
	R.ShieldDamage = 0;
	R.HealthDamage = FMath::CeilToInt(Amount);
	R.FinalDamage = R.HealthDamage;
	R.HitContext.Target = P;
	R.HitContext.Attribute = EARDamageAttribute::Void;
	R.HitContext.SourceSnapshot = Src(RelicId());
	H->ApplyResolvedDamage(R);
}

void UARRelicBehaviorB::Ghost() const
{
	const AARPlayerCharacter* P = Player();
	if (UARRelicVfxSubsystem* V = P && GetWorld() ? GetWorld()->GetSubsystem<UARRelicVfxSubsystem>() : nullptr)
		V->SpawnRelicGhost(P->GetActorLocation(), FLinearColor(.81f, .91f, 1.f), .3f); // 잔상 공용색(세 유물 같은 모양·색)
}

void UARRelicBehaviorB::NativeItemFirstAcquired() { OnFirstAcquired(); }

void UARRelicBehaviorB::NativeItemRegistered()
{
	if (UARRelicCombatHub* H = Hub())
	{
		H->OnPlayerHit.AddUniqueDynamic(this, &UARRelicBehaviorB::HandleHit);
		H->OnPlayerDamaged.AddUniqueDynamic(this, &UARRelicBehaviorB::HandleDamaged);
		H->OnPlayerDodged.AddUniqueDynamic(this, &UARRelicBehaviorB::HandleDodged);
		H->OnSkillUsed.AddUniqueDynamic(this, &UARRelicBehaviorB::HandleSkillUsed);
	}
	if (UARRelicRuleSubsystem* R = Rules())
	{
		R->OnCombatRoomEntered.AddUniqueDynamic(this, &UARRelicBehaviorB::HandleCombatEnter);
		R->OnCombatRoomCleared.AddUniqueDynamic(this, &UARRelicBehaviorB::HandleCombatClear);
		R->OnGoldChanged.AddUniqueDynamic(this, &UARRelicBehaviorB::HandleGold);
	}
	if (TickInterval > 0.f)
		if (UWorld* W = GetWorld())
		{
			LastTickAt = Now();
			W->GetTimerManager().SetTimer(TickTimer, FTimerDelegate::CreateUObject(this, &UARRelicBehaviorB::HandleTick), TickInterval, true);
		}
	OnRegistered();
}

void UARRelicBehaviorB::NativeItemUnregistered(EARItemRemovalReason Reason)
{
	if (UWorld* W = GetWorld()) W->GetTimerManager().ClearTimer(TickTimer);
	if (UARRelicCombatHub* H = Hub())
	{
		H->OnPlayerHit.RemoveAll(this); H->OnPlayerDamaged.RemoveAll(this); H->OnPlayerDodged.RemoveAll(this); H->OnSkillUsed.RemoveAll(this);
	}
	if (UARRelicRuleSubsystem* R = Rules())
	{
		R->OnCombatRoomEntered.RemoveAll(this); R->OnCombatRoomCleared.RemoveAll(this); R->OnGoldChanged.RemoveAll(this);
	}
	OnRemoved(Reason);
}

void UARRelicBehaviorB::NativeExecuteItemSkill(FName InSkillId, FARActionHandle ActionHandle) { OnSkill(ActionHandle); }
void UARRelicBehaviorB::NativeItemSkillInputReleased(FName InSkillId, FARActionHandle ActionHandle) { OnSkillReleased(ActionHandle); }
void UARRelicBehaviorB::NativeItemSkillInputCancelled(FName InSkillId, FARActionHandle ActionHandle) { OnSkillInterrupted(ActionHandle); }
void UARRelicBehaviorB::NativeItemSkillCancelled(FName InSkillId, FARActionHandle ActionHandle, EARActionCancelReason Reason) { OnSkillInterrupted(ActionHandle); }

bool UARRelicBehaviorB::CanExecuteItemSkill_Implementation(FName InSkillId, FGameplayTag& FailureTag) const
{
	return Super::CanExecuteItemSkill_Implementation(InSkillId, FailureTag) && CanUseSkill();
}

void UARRelicBehaviorB::HandleHit(const FARRelicHitInfo& Hit) { OnHit(Hit); }
void UARRelicBehaviorB::HandleDamaged(const FARCombatDamageResult& Result) { OnDamaged(Result); }
void UARRelicBehaviorB::HandleDodged(const FARCombatDamageResult& Result) { OnDodged(Result); }
void UARRelicBehaviorB::HandleCombatEnter() { OnCombatEnter(); }
void UARRelicBehaviorB::HandleCombatClear(bool bTookHealthDamage) { OnCombatClear(bTookHealthDamage); }
void UARRelicBehaviorB::HandleSkillUsed(FName InSkillId, int32 ActiveRelicSlot) { OnAnySkillUsed(InSkillId, ActiveRelicSlot); }
void UARRelicBehaviorB::HandleGold(int32 OldGold, int32 NewGold) { OnGoldChanged(OldGold, NewGold); }

void UARRelicBehaviorB::HandleTick()
{
	const UWorld* W = GetWorld();
	if (!W || W->IsPaused() || !IsRegistered()) return;
	const double T = Now();
	const float Dt = (float)(T - LastTickAt);
	LastTickAt = T;
	OnTickBehavior(Dt);
}

// =====================================================================================================================
// 패시브

void UARRelicB_N136::OnCombatClear(bool bTook)
{
	if (bTook || !Hub()) return;
	Hub()->HealPlayerPercent(15.f, RelicId());
	Play(TEXT("perfect"));
}

void UARRelicB_N142::OnFirstAcquired()
{
	AARPlayerCharacter* P = Player();
	if (!P) return;
	FARShieldSpec Spec; Spec.Amount = 100.f; Spec.Duration = -1.f; Spec.Source = Src(Key(TEXT("Shield"))); // 줄지 않음, 다른 보호막과 따로
	bool bOk = false; float Total = 0.f;
	UARResourceBlueprintLibrary::ApplyShield(P, Spec, bOk, Total);
}

void UARRelicB_N147::OnCombatClear(bool bTook)
{
	if (!Hub() || HealthFraction() > .3f) return;
	Hub()->HealPlayerPercent(15.f, RelicId());
	if (UARRelicSupportSubsystem* S = Support()) S->NotifyFirstAidHeal(RelicId()); // 구급 2세트
}

void UARRelicB_N149::OnRegistered() { if (UARRelicRuleSubsystem* R = Rules()) OnGoldChanged(0, R->GetGold()); }
void UARRelicB_N149::OnRemoved(EARItemRemovalReason R) { Aura(false); }
void UARRelicB_N149::OnGoldChanged(int32 O, int32 N) { Aura(N >= 300); }

void UARRelicB_N154::OnCombatEnter()
{
	if (UARRelicSupportSubsystem* S = Support()) S->GainShieldPercentTimed(25.f, 5.f, RelicId()); // 0.11.0.1 E3: 10초 → 5초
}

namespace ARRelicB
{
	/** 소기조성·대기만성 공통 버프: 이속 +20%, 공속 +20, 주는 피해 +10%, 방어력 3종 +30 */
	void PowerStats(const UARRelicBehaviorB* B, TFunctionRef<void(const TCHAR*, EARStatType, EARStatModifierOperation, float)> Do)
	{
		Do(TEXT("Move"), EARStatType::MoveSpeed, EARStatModifierOperation::AdditivePercent, 20.f);
		Do(TEXT("AtkSpd"), EARStatType::AttackSpeed, EARStatModifierOperation::Flat, 20.f);
		Do(TEXT("Dmg"), EARStatType::OverallDamageAmplification, EARStatModifierOperation::Flat, 10.f);
		Do(TEXT("PDef"), EARStatType::PhysicalDefense, EARStatModifierOperation::Flat, 30.f);
		Do(TEXT("FDef"), EARStatType::FireDefense, EARStatModifierOperation::Flat, 30.f);
		Do(TEXT("MDef"), EARStatType::MagicDefense, EARStatModifierOperation::Flat, 30.f);
	}
}

void UARRelicB_N155::OnCombatEnter()
{
	PowerStats(this, [&](const TCHAR* K, EARStatType S, EARStatModifierOperation O, float V) { TimedStat(K, S, O, V, 10.f); });
	if (UARRelicSupportSubsystem* S = Support()) S->GainShieldPercentTimed(20.f, 5.f, RelicId()); // 0.11.0.1 E3: 10초 → 5초
	Aura(true);
	if (UWorld* W = GetWorld()) W->GetTimerManager().SetTimer(Off, FTimerDelegate::CreateWeakLambda(this, [this]() { Aura(false); }), 10.f, false);
}

void UARRelicB_N155::OnRemoved(EARItemRemovalReason R)
{
	if (UWorld* W = GetWorld()) W->GetTimerManager().ClearTimer(Off);
	Aura(false);
}

void UARRelicB_N156::OnHit(const FARRelicHitInfo& Hit)
{
	if (!IsCountedHit(Hit) || !Hit.bWeapon) return;
	if (++Count < 4) return;
	Count = 0;
	Play(TEXT("echo"), Hit.Target);
	// 그 적중의 적중 효과를 1회 더(Q10: 적중 횟수 세기는 다시 하지 않음)
	if (UARRelicCombatHub* H = Hub())
	{
		TGuardValue<bool> Echo(GIsEchoingHit, true);
		TGuardValue<bool> EchoCount(UARRelicSupportSubsystem::GIgnoreHitCounting, true);
		H->OnPlayerHit.Broadcast(Hit);
	}
}

void UARRelicB_N157::OnCombatEnter()
{
	if (!Hub()) return;
	Hub()->HealPlayerPercent(10.f, RelicId());
	Play(TEXT("enter_heal"));
}

void UARRelicB_N158::OnHit(const FARRelicHitInfo& Hit)
{
	if (!IsEffectHit(Hit) || HealthFraction() < .7f) return;
	if (UARRelicBSubsystem* B = BSys()) B->ApplyDot(Hit.Target, RelicId(), .25f, EARRelicDamageScale::SpellPower, EARDamageAttribute::Magic, .5f, 3.f, TEXT("blue"), TEXT("blue_loop"), TEXT("blue_off"));
}

void UARRelicB_N159::OnAnySkillUsed(FName S, int32 Slot)
{
	if (Slot <= 0 || Now() < Ready) return; // 액티브 유물만
	Ready = Now() + 10.0;
	TimedStat(TEXT("Move"), EARStatType::MoveSpeed, EARStatModifierOperation::AdditivePercent, 25.f, 3.f);
	TimedSuperArmor(3.f);
	TimedCCImmunity(3.f);
	Ghost();
	Play(TEXT("dust"), nullptr, Center());
}

void UARRelicB_N162::OnTickBehavior(float Dt)
{
	const FVector C = Center();
	if (!bInit) { Anchor = C; bInit = true; }
	if (FVector::Dist2D(C, Anchor) >= 10.f) // Q18: 1.5초 동안 이동 합 10cm 미만이면 정지
	{
		Anchor = C; Still = 0.f;
		if (bOn) { bOn = false; HeldStat(TEXT("Guard"), EARStatType::OverallDamageReduction, EARStatModifierOperation::IndependentDamageReduction, 70.f, false); Aura(false); }
		return;
	}
	Still += Dt;
	if (!bOn && Still >= 1.5f)
	{
		bOn = true;
		HeldStat(TEXT("Guard"), EARStatType::OverallDamageReduction, EARStatModifierOperation::IndependentDamageReduction, 70.f, true);
		Aura(true);
	}
}

void UARRelicB_N162::OnRemoved(EARItemRemovalReason R)
{
	HeldStat(TEXT("Guard"), EARStatType::OverallDamageReduction, EARStatModifierOperation::IndependentDamageReduction, 70.f, false);
	if (bOn) Aura(false);
	bOn = false;
}

void UARRelicB_N163::SetOn(bool b)
{
	bOn = b; Count = 0;
	HeldStat(TEXT("AtkSpd"), EARStatType::AttackSpeed, EARStatModifierOperation::Flat, 100.f, b);
	Aura(b);
}

void UARRelicB_N163::OnRegistered() { SetOn(true); }

void UARRelicB_N163::OnRemoved(EARItemRemovalReason R)
{
	if (UWorld* W = GetWorld()) W->GetTimerManager().ClearTimer(Back);
	SetOn(false);
}

void UARRelicB_N163::OnHit(const FARRelicHitInfo& Hit)
{
	if (!bOn || !IsCountedHit(Hit) || ++Count < 3) return;
	SetOn(false);
	if (UWorld* W = GetWorld()) W->GetTimerManager().SetTimer(Back, FTimerDelegate::CreateWeakLambda(this, [this]() { if (IsRegistered()) SetOn(true); }), 5.f, false);
}

void UARRelicB_Sweet::OnRegistered()
{
	if (UARRelicBSubsystem* B = BSys())
		if (UWorld* W = GetWorld()) W->GetTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(B, [B]() { B->RefreshPrecisionRing(); }));
}

void UARRelicB_Sweet::OnRemoved(EARItemRemovalReason R)
{
	if (UARRelicBSubsystem* B = BSys())
		if (UWorld* W = GetWorld()) W->GetTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(B, [B]() { B->RefreshPrecisionRing(); }));
}

void UARRelicB_Sweet::OnHit(const FARRelicHitInfo& Hit)
{
	UARRelicRuleSubsystem* R = Rules();
	if (!IsEffectHit(Hit) || !R || !R->IsTargetInDistanceRange(Hit.Target, 200.f, 300.f)) return;
	if (UARRelicBSubsystem* B = BSys()) B->PlayPrecisionHit(Hit.Target);
	OnSweetHit(Hit.Target);
}

void UARRelicB_N224::OnSweetHit(AActor* Target)
{
	if (Now() < Ready) return;
	Ready = Now() + 5.0;
	if (UARRelicSupportSubsystem* S = Support()) S->GainShieldPercentTimed(5.f, 2.5f, RelicId());
}

void UARRelicB_N225::OnSweetHit(AActor* Target)
{
	TimedStat(TEXT("Move"), EARStatType::MoveSpeed, EARStatModifierOperation::AdditivePercent, 20.f, 2.f);
	TimedStat(TEXT("AtkSpd"), EARStatType::AttackSpeed, EARStatModifierOperation::Flat, 20.f, 2.f);
}

void UARRelicB_N168::OnDamaged(const FARCombatDamageResult& R)
{
	Sum += FMath::Max(0, R.HealthDamage);
	while (Sum >= 100.f && Hub()) { Sum -= 100.f; Hub()->HealPlayer(20.f, RelicId()); }
}

void UARRelicB_N173::OnHit(const FARRelicHitInfo& Hit)
{
	if (!IsEffectHit(Hit)) return;
	if (UARRelicBSubsystem* B = BSys()) B->ApplyDot(Hit.Target, RelicId(), .15f, EARRelicDamageScale::Adaptive, EARDamageAttribute::Fire, .5f, 2.f, TEXT("brand"), TEXT("brand_loop"), TEXT("brand_off"));
}

void UARRelicB_N174::OnHit(const FARRelicHitInfo& Hit)
{
	AARPlayerCharacter* P = Player();
	UARManaComponent* M = P ? P->GetManaComponent() : nullptr;
	if (!IsEffectHit(Hit) || !M || Now() < Ready || !Hub()) return;
	const float Spend = M->GetCurrent() * .1f;
	float NewMana = 0.f;
	if (Spend <= 0.f || !M->TryConsume(Spend, Src(RelicId()), NewMana)) return;
	Ready = Now() + 3.0;
	Hub()->ApplyRelicDamageScaled(Hit.Target, Spend * .1f, EARRelicDamageScale::SpellPower, EARDamageAttribute::Magic, RelicId(), EARRelicDamageKind::Extra, false);
	Play(TEXT("impact"), Hit.Target);
}

void UARRelicB_N175::OnHit(const FARRelicHitInfo& Hit)
{
	AARPlayerCharacter* P = Player();
	const UARHealthComponent* H = P ? P->GetHealthComponent() : nullptr;
	if (!IsEffectHit(Hit) || !H || Now() < Ready || !Hub()) return;
	Ready = Now() + .5;
	Hub()->ApplyRelicFlatDamage(Hit.Target, H->GetCurrentHealth() * .3f, EARDamageAttribute::Physical, RelicId(), EARRelicDamageKind::Extra);
	Play(TEXT("wave"), Hit.Target);
}

void UARRelicB_N183::Power(bool b)
{
	if (b == bOn) return;
	bOn = b;
	PowerStats(this, [&](const TCHAR* K, EARStatType S, EARStatModifierOperation O, float V) { HeldStat(K, S, O, V, b); });
	if (b) if (UARRelicSupportSubsystem* S = Support()) S->GainShieldPercentTimed(20.f, 20.f, RelicId());
	Aura(b);
}

void UARRelicB_N183::OnCombatEnter()
{
	if (UWorld* W = GetWorld())
		W->GetTimerManager().SetTimer(Wait, FTimerDelegate::CreateWeakLambda(this, [this]()
		{
			if (IsRegistered() && Rules() && Rules()->IsInCombatRoom()) Power(true);
		}), 15.f, false);
}

void UARRelicB_N183::OnCombatClear(bool bTook)
{
	if (UWorld* W = GetWorld()) W->GetTimerManager().ClearTimer(Wait);
	Power(false);
}

void UARRelicB_N183::OnRemoved(EARItemRemovalReason R) { OnCombatClear(false); }

void UARRelicB_N184::OnHit(const FARRelicHitInfo& Hit)
{
	if (!IsCountedHit(Hit) || Now() < Ready || ++Count < 3) return; // 간격 중에는 세지 않는다
	Count = 0;
	Ready = Now() + 15.0;
	TimedGuaranteedEvasion(3.f);
	TimedStat(TEXT("Move"), EARStatType::MoveSpeed, EARStatModifierOperation::AdditivePercent, 30.f, 3.f);
	TimedSuperArmor(3.f);
	TimedCCImmunity(3.f);
	Ghost();
	Play(TEXT("dust"), nullptr, Center());
}

void UARRelicB_N185::ClearMarks()
{
	for (auto& M : Marks) if (AARRelicFxPlayer* F = M.Value.Get()) F->StopLoops();
	Marks.Reset();
}

void UARRelicB_N185::OnHit(const FARRelicHitInfo& Hit)
{
	if (!IsEffectHit(Hit) || Now() < Ready || !Hub() || Hub()->GetEnemyHealthFraction(Hit.Target) > .5f) return;
	Ready = Now() + 15.0; // 모든 적 공통
	Hub()->ApplyRelicDamageScaled(Hit.Target, 5.f, EARRelicDamageScale::AttackPower, EARDamageAttribute::Physical, RelicId(), EARRelicDamageKind::Extra, true);
	Play(TEXT("cut"), Hit.Target);
	ClearMarks();
}

void UARRelicB_N185::OnTickBehavior(float Dt)
{
	// Q46 [선택] mark: 준비됐을 때 체력 50% 이하 적 머리 위
	UARRelicCombatHub* H = Hub();
	if (!H || Now() < Ready) { if (Marks.Num()) ClearMarks(); return; }
	for (auto It = Marks.CreateIterator(); It; ++It)
		if (!It->Key.IsValid() || H->GetEnemyHealthFraction(It->Key.Get()) <= 0.f || H->GetEnemyHealthFraction(It->Key.Get()) > .5f)
		{ if (AARRelicFxPlayer* F = It->Value.Get()) F->StopLoops(); It.RemoveCurrent(); }
	for (AActor* E : H->GetLivingEnemies())
		if (H->GetEnemyHealthFraction(E) <= .5f && !Marks.Contains(E))
		{
			Play(TEXT("mark"), E);
			Marks.Add(E, Play(TEXT("mark_loop"), E));
		}
}

void UARRelicB_N185::OnRemoved(EARItemRemovalReason R) { ClearMarks(); }

void UARRelicB_Stack::OnHit(const FARRelicHitInfo& Hit)
{
	if (!IsEffectHit(Hit)) return;
	Expire = Now() + 5.0; // 적중하면 시간 갱신
	if (Stacks < 6)
	{
		++Stacks;
		Apply(Stacks);
		// Q47: 칸이 찰 때마다 소리 +1반음. 0.11.0.1 E5: 머리 위 fill·max6 그림은 끄고 소리만 남긴다
		if (UARRelicVfxSubsystem* V = GetWorld() ? GetWorld()->GetSubsystem<UARRelicVfxSubsystem>() : nullptr)
			V->PlayRelicSound(Stacks >= 6 ? FName(TEXT("S-STACK-MAX")) : FName(TEXT("S-STACK-FILL")), FMath::Pow(2.f, (Stacks - 1) / 12.f));
	}
	ShowStacks(); // 남은 시간 갱신
}

void UARRelicB_Stack::OnTickBehavior(float Dt)
{
	if (Stacks > 0 && Now() >= Expire) { Stacks = 0; Apply(0); ShowStacks(); }
}

void UARRelicB_Stack::OnRemoved(EARItemRemovalReason R) { Stacks = 0; Apply(0); ShowStacks(); }

void UARRelicB_Stack::ShowStacks()
{
	// 0.11.0.1 E5(Q5): 스택을 공용 버프창(ARResourceHUDWidget StatEffectIcons)에 띄운다 — 스탯은 바꾸지 않는 표시 전용 스택
	// N개(아이콘 = 유물 아이콘, 이름 = 유물 이름, 남은 시간 = 마지막 적중 후 5초). 유물 HUD 카운터는 쓰지 않는다
	AARPlayerCharacter* P = Player();
	if (!P) return;
	const FName Id = Key(TEXT("Hud"));
	UARStatsBlueprintLibrary::RemoveStatModifiersBySource(P, EARModifierSourceCategory::Relic, Id);
	if (Stacks <= 0 || !IsRegistered()) return;
	const UARItemDefinition* D = GetItemDefinition();
	const float Remain = FMath::Max(.1f, float(Expire - Now()));
	for (int32 I = 0; I < Stacks; ++I)
	{
		FARStatModifierSpec Spec; Spec.bStackOnly = true; Spec.Duration = Remain; Spec.Source = Src(Id);
		Spec.HUDDisplay = EARStatEffectDisplay::Buff;
		if (D) { Spec.HUDName = D->DisplayName; Spec.HUDIcon = D->Icon; }
		bool bOk = false; UARStatsBlueprintLibrary::ApplyStatModifier(P, Spec, bOk);
	}
}

void UARRelicB_N187::Apply(int32 N)
{
	HeldStat(TEXT("AtkSpd"), EARStatType::AttackSpeed, EARStatModifierOperation::Flat, 7.f * N, N > 0);
	HeldStat(TEXT("Range"), EARStatType::Range, EARStatModifierOperation::Flat, 10.f, N >= 6);
}

void UARRelicB_N188::Apply(int32 N)
{
	HeldStat(TEXT("AP"), EARStatType::AttackPower, EARStatModifierOperation::Flat, 3.f * N, N > 0);
	HeldStat(TEXT("SP"), EARStatType::SpellPower, EARStatModifierOperation::Flat, 3.f * N, N > 0);
	HeldStat(TEXT("Absorb"), EARStatType::Absorption, EARStatModifierOperation::Flat, 50.f, N >= 6);
}

void UARRelicB_N189::OnRegistered()
{
	LastHit = Now();
	if (UARRelicCombatHub* H = Hub()) H->SetPlayerFinalDamageMultiplier(RelicId(), .7f);
}

void UARRelicB_N189::OnRemoved(EARItemRemovalReason R)
{
	if (UARRelicCombatHub* H = Hub()) { H->SetPlayerFinalDamageMultiplier(RelicId(), 1.f); H->SetNextHitGuaranteedCrit(RelicId(), false); }
	if (AARRelicFxPlayer* F = ReadyFx.Get()) F->StopLoops();
}

void UARRelicB_N189::OnHit(const FARRelicHitInfo& Hit)
{
	if (!IsEffectHit(Hit)) return;
	LastHit = Now();
	if (Hit.bCritical)
	{
		TimedStat(TEXT("Move"), EARStatType::MoveSpeed, EARStatModifierOperation::AdditivePercent, 40.f, 2.f);
		Play(TEXT("crit"), Hit.Target);
	}
	if (Hub() && !Hub()->HasNextHitGuaranteedCrit(RelicId()))
		if (AARRelicFxPlayer* F = ReadyFx.Get()) { F->StopLoops(); ReadyFx.Reset(); }
}

void UARRelicB_N189::OnTickBehavior(float Dt)
{
	UARRelicCombatHub* H = Hub();
	if (!H || H->HasNextHitGuaranteedCrit(RelicId()) || Now() - LastHit < 5.0) return;
	H->SetNextHitGuaranteedCrit(RelicId(), true);
	ReadyFx = Play(TEXT("ready"));
}

void UARRelicB_N190::OnRegistered()
{
	if (UARRelicCombatHub* H = Hub()) { H->OnRollStarted.AddUniqueDynamic(this, &UARRelicB_N190::HandleRoll); H->OnRollEnded.AddUniqueDynamic(this, &UARRelicB_N190::HandleRollEnd); }
}

void UARRelicB_N190::OnRemoved(EARItemRemovalReason R)
{
	if (UARRelicCombatHub* H = Hub()) { H->OnRollStarted.RemoveDynamic(this, &UARRelicB_N190::HandleRoll); H->OnRollEnded.RemoveDynamic(this, &UARRelicB_N190::HandleRollEnd); }
	bRolling = false;
}

void UARRelicB_N190::HandleRoll(FVector Direction) { bRolling = true; Play(TEXT("dust"), nullptr, Center(), Direction); Ghost(); }
void UARRelicB_N190::HandleRollEnd() { bRolling = false; }
void UARRelicB_N190::OnTickBehavior(float Dt) { if (bRolling) Ghost(); }

void UARRelicB_N191::OnHit(const FARRelicHitInfo& Hit)
{
	if (!IsCountedHit(Hit) || GFrameCounter == LastFrame) return; // 한 공격(같은 프레임)은 첫 대상만
	LastFrame = GFrameCounter;
	if (Target.Get() != Hit.Target) { Target = Hit.Target; Count = 0; }
	if (++Count % 3 != 0 || !Hub()) return;
	Hub()->ApplyRelicDamageScaled(Hit.Target, .8f, EARRelicDamageScale::Adaptive, EARDamageAttribute::Physical, RelicId(), EARRelicDamageKind::Extra, false);
	Play(TEXT("duel"), Hit.Target);
}

void UARRelicB_N198::OnTickBehavior(float Dt)
{
	UARRelicRuleSubsystem* R = Rules();
	const int32 Rolls = R && R->IsInCombatRoom() ? FMath::Clamp(FMath::FloorToInt(R->GetCombatRoomSeconds()), 0, 20) : 0;
	if (Rolls > Shown) Play(TEXT("bolt"), nullptr, FVector::ZeroVector, Aim());
	Shown = Rolls;
	const int32 Want = Rolls <= 0 ? 0 : Rolls <= 6 ? 1 : Rolls <= 13 ? 2 : 3; // Q30
	if (Want == Level) return;
	if (AARRelicFxPlayer* L = Loop.Get()) L->StopLoops();
	Loop.Reset();
	Level = Want;
	if (Level > 0) Loop = Play(FName(*FString::Printf(TEXT("lv%d"), Level)));
}

void UARRelicB_N198::OnRemoved(EARItemRemovalReason R) { if (AARRelicFxPlayer* L = Loop.Get()) L->StopLoops(); }

void UARRelicB_N201::OnHit(const FARRelicHitInfo& Hit)
{
	UARRelicCombatHub* H = Hub();
	if (!IsCountedHit(Hit) || !H) return;
	if (H->AddTargetCounter(Key(TEXT("Hits")), Hit.Target, 1) % 44 != 0) return;
	// 1.0.3.1(사용자): 연출을 충분히 보여 주고 死가 베이는 순간(시안 void 8번 프레임, 원래 0.833초)에 4,444 피해. 연출은 0.8배 속도(1.25배 느리게)
	constexpr float Rate = .8f; constexpr int32 SlashFrame = 8;
	if (AARRelicFxPlayer* Fx = Play(TEXT("void"), Hit.Target)) Fx->SetPlayRate(Rate);
	float At = AARRelicFxPlayer::KeyFrameStartSeconds(FxDef(), TEXT("void"), SlashFrame);
	At = (At > 0.f ? At : 20.f / 24.f) / Rate;
	TWeakObjectPtr<AActor> Target(Hit.Target); TWeakObjectPtr<UARRelicB_N201> Self(this);
	if (UWorld* W = GetWorld())
	{
		FTimerHandle T;
		W->GetTimerManager().SetTimer(T, FTimerDelegate::CreateWeakLambda(this, [Self, Target]()
		{
			if (!Self.IsValid() || !Target.IsValid()) return;
			if (UARRelicRuleSubsystem* R = Self->Rules()) R->ApplyVoidDamage(Target.Get(), 4444.f, Self->RelicId()); // 보호막 무시
		}), At, false);
	}
}

void UARRelicB_N202::OnRemoved(EARItemRemovalReason R)
{
	if (R == EARItemRemovalReason::Discarded) VoidSelfDamage(MaxHealth() * .5f); // 100회 전에 없앰
	else if (R == EARItemRemovalReason::Transformed) Play(TEXT("transform")); // Q49 결과 유물 아이콘은 획득 배너가 보인다
}

void UARRelicB_N199::OnFirstAcquired()
{
	UARRelicRuleSubsystem* R = Rules();
	if (!R) return;
	if (!R->RequestRelicDuplicate(this, FText::FromString(TEXT("복사 · 복제할 유물을 고르세요"))))
		if (UWorld* W = GetWorld())  // 복제할 유물이 없으면 그냥 사라진다(등록 중에는 못 없애므로 다음 틱)
			W->GetTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this, [this]() { if (UARRelicRuleSubsystem* R2 = Rules()) R2->RemoveRelic(this, EARItemRemovalReason::Destroyed); }));
}

void UARRelicB_N203::OnFirstAcquired()
{
	UARRelicRuleSubsystem* R = Rules();
	if (!R) return;
	// 후보에서 N203 자신은 뺀다(12-15 사용자)
	TArray<UARLoadoutItemInstance*> Own = R->GetDiscardableRelics(true);
	Own.Remove(this);
	if (Own.Num() > 0) R->RequestRelicRemoval(Own.Num(), true, FText::FromString(TEXT("악마와의 거래 · 없앨 유물을 고르세요(0개도 가능)")), true, this);
	Play(TEXT("curse"));
}

void UARRelicB_N203::OnRemoved(EARItemRemovalReason R)
{
	if (R == EARItemRemovalReason::Discarded) VoidSelfDamage(MaxHealth() * .5f);
}

void UARRelicB_N210::OnRemoved(EARItemRemovalReason R)
{
	if (R == EARItemRemovalReason::Destroyed) Play(TEXT("revive"));
}

void UARRelicB_N217::OnRegistered() { if (UARRelicCombatHub* H = Hub()) H->SetPlayerNoCrit(RelicId(), true); }
void UARRelicB_N217::OnRemoved(EARItemRemovalReason R) { if (UARRelicCombatHub* H = Hub()) H->SetPlayerNoCrit(RelicId(), false); }

void UARRelicB_N221::OnTickBehavior(float Dt)
{
	Bonus = FMath::Min(150.f, Bonus + 5.f);
	HeldStat(TEXT("Move"), EARStatType::MoveSpeed, EARStatModifierOperation::Flat, Bonus, true);
}

void UARRelicB_N221::OnDamaged(const FARCombatDamageResult& R)
{
	if (R.HealthDamage <= 0) return;
	Bonus = 0.f;
	HeldStat(TEXT("Move"), EARStatType::MoveSpeed, EARStatModifierOperation::Flat, 0.f, false);
}

void UARRelicB_N221::OnRemoved(EARItemRemovalReason R) { Bonus = 0.f; HeldStat(TEXT("Move"), EARStatType::MoveSpeed, EARStatModifierOperation::Flat, 0.f, false); }

void UARRelicB_N223::OnCombatClear(bool bTook) { if (!bTook) Play(TEXT("perfect")); }

// =====================================================================================================================
// 액티브

bool UARRelicB_N176::CanUseSkill() const { return MaxHealth() * .975f >= 1.f; }

void UARRelicB_N176::OnSkill(FARActionHandle H)
{
	if (UARRelicRuleSubsystem* R = Rules()) R->GrantPermanentStat(EARStatType::MaxHealth, -MaxHealth() * .025f); // Q20: 쓸 때 최대 체력의 2.5%를 합으로 런 동안
	if (UWorld* W = GetWorld())
		W->GetTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this, [this]() { if (Hub()) Hub()->HealPlayerPercent(7.5f, RelicId()); }));
	Play(TEXT("cut"));
	EndSkillAction(H);
}

void UARRelicB_N178::OnSkill(FARActionHandle H)
{
	UARRelicCombatHub* Hb = Hub();
	const int32 Gold = Rules() ? Rules()->GetGold() : 0;
	Play(TEXT("blast"), nullptr, FVector::ZeroVector, Aim());
	if (Hb && Gold > 0)
		for (AActor* E : OnLine(Hb, Center(), Aim(), 800.f, 100.f))
		{
			Hb->ApplyRelicFlatDamage(E, Gold * 10.f, // 1.0.1.1.2(Q6): 골드 × 8 → × 10
				 EARDamageAttribute::Physical, RelicId(), EARRelicDamageKind::Summon);
			Play(TEXT("coin_hit"), E);
		}
	EndSkillAction(H);
}

float UARRelicB_N181::DamageForFloor(int32 Floor)
{
	// 1.0.1.1.2(Q9): 1층 500 · 2층 2,000 · 3층 4,000 · 4층 4,000(5층 이상도 4,000)
	static constexpr float Table[] = { 500.f, 2000.f, 4000.f, 4000.f };
	return Table[FMath::Clamp(Floor, 1, (int32)UE_ARRAY_COUNT(Table)) - 1];
}

void UARRelicB_N181::ClearPreview()
{
	if (PreviewActor) PreviewActor->Destroy();
	PreviewActor = nullptr; Preview = nullptr;
}

void UARRelicB_N181::OnSkill(FARActionHandle H)
{
	Held = H; bStruck = false;
	// 0.5초 동안 범위 표시: 베기 첫 프레임 그림을 반투명으로 펼쳐 둔다(공용 판정 미리보기, 새 그림 없음)
	ClearPreview();
	if (AARRelicFxPlayer* F = Play(TEXT("slash"), nullptr, FVector::ZeroVector, Aim()))
	{
		F->CustomTimeDilation = 0.f; // 첫 프레임에 멈춘 채 표시
		F->SetActorHiddenInGame(false);
		PreviewActor = F;
		TInlineComponentArray<UPaperFlipbookComponent*> Comps(F);
		for (UPaperFlipbookComponent* C : Comps) { C->SetSpriteColor(FLinearColor(.75f, .95f, 1.f, .35f)); C->SetPlaybackPositionInFrames(0, false); }
	}
	if (UWorld* W = GetWorld()) W->GetTimerManager().SetTimer(Charge, FTimerDelegate::CreateUObject(this, &UARRelicB_N181::Strike), .5f, false);
}

void UARRelicB_N181::Strike()
{
	if (bStruck || !IsRegistered()) return;
	bStruck = true;
	ClearPreview();
	// 0.5초가 차면 바로: 연출(선딜) → 판정 → 후딜 → 부서짐(Q52)
	Play(TEXT("slash"), nullptr, FVector::ZeroVector, Aim());
	const int32 Floor = Rules() ? FMath::Max(1, Rules()->GetFloorNumber()) : 1;
	UWorld* W = GetWorld();
	TWeakObjectPtr<UARRelicB_N181> Self(this);
	const FVector Dir = Aim();
	auto Hit = [Self, Floor, Dir]()
	{
		UARRelicB_N181* S = Self.Get();
		UARRelicCombatHub* Hb = S ? S->Hub() : nullptr;
		UARCombatSubsystem* Combat = S && S->GetWorld() ? S->GetWorld()->GetSubsystem<UARCombatSubsystem>() : nullptr;
		if (!Hb || !Combat || !S->Player()) return;
		const FVector O = ARBody::Center(S->Player());
		for (AActor* E : Hb->GetLivingEnemies())
		{
			if (!UARRelicFxLibrary::IsInCone(O, Dir, UARRelicVfxSubsystem::GetVisualCenter(E), 400.f, 282.f)) continue;
			FARCombatDamageRequest R;
			R.Attacker = S->Player(); R.Target = E; R.Delivery = EARDamageDelivery::Direct; R.Attribute = EARDamageAttribute::Physical;
			R.BaseDamage = UARRelicB_N181::DamageForFloor(Floor); // 1.0.1.1.2(Q9): 층별 500 · 2,000 · 4,000 · 4,000 R.bGuaranteedHit = true; R.bApplyEvasion = false; R.bCanCrit = false; R.bIgnoreDefense = true;
			R.bApplyOnHitEffects = true; R.Source = Src(S->RelicId());
			R.DamageName = FName(*FString::Printf(TEXT("Relic.%s.Summon"), *S->RelicId().ToString())); // 액티브 직접 피해 = 적중(Q08)
			R.bIgnoreDamageNameInterval = true;
			Combat->ApplyCombatDamage(R);
		}
	};
	FTimerHandle T1, T2;
	if (W)
	{
		W->GetTimerManager().SetTimer(T1, FTimerDelegate::CreateLambda(Hit), .125f, false); // N180과 같은 판정 프레임(3틱)
		W->GetTimerManager().SetTimer(T2, FTimerDelegate::CreateWeakLambda(this, [this]()
		{
			EndSkillAction(Held);
			if (UARRelicRuleSubsystem* R = Rules()) R->RemoveRelic(this, EARItemRemovalReason::Destroyed); // 1회 쓰면 부서지고 칸이 빈다
		}), .625f, false);
	}
}

void UARRelicB_N181::OnSkillReleased(FARActionHandle H)
{
	if (bStruck) return;
	// 0.5초 전에 뗌 → 취소(유물·사용 횟수 유지, 쿨 없음)
	if (UWorld* W = GetWorld()) W->GetTimerManager().ClearTimer(Charge);
	ClearPreview();
	SetCooldown(0.f);
	EndSkillAction(H);
}

void UARRelicB_N181::OnSkillInterrupted(FARActionHandle H) { OnSkillReleased(H); }
void UARRelicB_N181::OnRemoved(EARItemRemovalReason R) { if (UWorld* W = GetWorld()) W->GetTimerManager().ClearTimer(Charge); ClearPreview(); }

void UARRelicB_N192::ResetGauge()
{
	// 12-15 사용자: 게이지 = 액티브 칸 쿨타임(15초). 쿨이 다 돌면 쓸 수 있다(재사용 대기 감소는 받지 않는다)
	Gauge = 0.f;
	bPrimed = SetItemSkillCooldown(SkillId(), 15.f);
}

void UARRelicB_N192::OnTickBehavior(float Dt)
{
	if (!bPrimed) { ResetGauge(); return; } // 얻을 때 빈 게이지
	if (Gauge >= 15.f) return;
	UARRelicRuleSubsystem* R = Rules();
	if (R && R->IsInCombatRoom()) { Gauge = FMath::Min(15.f, Gauge + Dt); return; }
	// 전투방 밖에서는 게이지가 멈춘다(방을 나가도 유지, Q27): 칸 쿨타임도 그만큼 늦춘다
	float Left = 0.f;
	ModifyItemSkillCooldown(SkillId(), Dt, Left);
}

void UARRelicB_N192::OnDamaged(const FARCombatDamageResult& R) { if (Gauge < 15.f && R.FinalDamage > 0) ResetGauge(); } // 회피·무적으로 막은 공격은 피격 아님

void UARRelicB_N192::OnSkill(FARActionHandle H)
{
	ResetGauge();
	if (UARRelicBSubsystem* B = BSys()) B->StartWorldSlow(RelicId(), .5f, 7.f);
	Play(TEXT("rush"));
	Pulse = Play(TEXT("pulse"));
	if (UWorld* W = GetWorld())
		W->GetTimerManager().SetTimer(End, FTimerDelegate::CreateWeakLambda(this, [this]()
		{
			if (AARRelicFxPlayer* P = Pulse.Get()) P->StopLoops();
			Play(TEXT("off"));
		}), 7.f, false);
	EndSkillAction(H);
}

void UARRelicB_N192::OnRemoved(EARItemRemovalReason R)
{
	bPrimed = false;
	if (UWorld* W = GetWorld()) W->GetTimerManager().ClearTimer(End);
	if (AARRelicFxPlayer* P = Pulse.Get()) P->StopLoops();
	if (UARRelicBSubsystem* B = BSys()) B->StopWorldSlow(RelicId());
}

void UARRelicB_N193::OnSkill(FARActionHandle H)
{
	if (UARRelicBSubsystem* B = BSys()) { B->StartWorldSlow(RelicId(), .001f, 5.f); B->BlockSkills(RelicId(), 5.f); }
	Play(TEXT("on"));
	Loop = Play(TEXT("loop"));
	if (UWorld* W = GetWorld())
		W->GetTimerManager().SetTimer(End, FTimerDelegate::CreateWeakLambda(this, [this]()
		{
			if (AARRelicFxPlayer* P = Loop.Get()) P->StopLoops();
			Play(TEXT("off"));
		}), 5.f, false);
	EndSkillAction(H);
}

void UARRelicB_N193::OnRemoved(EARItemRemovalReason R)
{
	if (UWorld* W = GetWorld()) W->GetTimerManager().ClearTimer(End);
	if (AARRelicFxPlayer* P = Loop.Get()) P->StopLoops();
	if (UARRelicBSubsystem* B = BSys()) { B->StopWorldSlow(RelicId()); B->UnblockSkills(RelicId()); }
}

void UARRelicB_N194::OnSkill(FARActionHandle H)
{
	if (UARRelicSupportSubsystem* S = Support())
	{
		S->HealMissingPercent(35.f, RelicId());
		S->StartHealOverTime(Key(TEXT("Hot")), 1.f, 1.f, 10, RelicId());
	}
	Play(TEXT("heal"));
	EndSkillAction(H);
}

void UARRelicB_N195::OnSkill(FARActionHandle H)
{
	if (bRunning) { EndSkillAction(H); Explode(); return; } // 다시 누름(비용 0: ModifyCost)
	AARPlayerCharacter* P = Player();
	bRunning = true; StartAt = Now(); Near = 0.f; Run = H;
	EndSkillAction(H); // 다시 누를 수 있게 액션은 바로 끝내고, 이동 외 행동은 아래로 막는다
	SetCooldown(0.f); // 쿨타임은 폭발 때
	if (UARRelicBSubsystem* B = BSys()) B->BlockSkills(Key(TEXT("Lock")), 4.f, this); // 이 유물 다시 누름만 허용
	if (P) P->RollInputOverride.BindWeakLambda(this, []() { return true; }); // 구르기 막음
	if (Hub()) Hub()->SetPlayerInvulnerable(Key(TEXT("Inv")), 4.f);
	TimedStat(TEXT("Move"), EARStatType::MoveSpeed, EARStatModifierOperation::AdditivePercent, 50.f, 4.f);
	Play(TEXT("start"));
	Loop = Play(TEXT("run_loop"));
	// 12-15 사용자 2차: surface_ref(참고용 덧그림, 반복이라 끝나도 남았다)는 쓰지 않고, 플레이어 그림 색을 직접 바꾼다
	Tint(true);
}

void UARRelicB_N195::Tint(bool bOn)
{
	AARPlayerCharacter* P = Player();
	UPaperFlipbookComponent* Body = P ? P->GetSprite() : nullptr;
	if (!Body) { bTinted = false; return; }
	const FLinearColor Cur = Body->GetSpriteColor();
	if (!bOn)
	{
		// 다른 연출(회피 반투명 등)이 알파를 바꿨을 수 있어 알파는 지금 값을 둔다
		if (bTinted) Body->SetSpriteColor(FLinearColor(SavedColor.R, SavedColor.G, SavedColor.B, Cur.A));
		bTinted = false;
		return;
	}
	if (!bTinted) { SavedColor = Cur; bTinted = true; }
	// surface_ref 색(주황 225,138,65 · 밝은 255,209,111)으로 맥동
	const float T = .5f + .5f * FMath::Sin(float(Now() - StartAt) * 2.f * PI * 3.f);
	const FLinearColor A(1.f, .75f, .45f), B(1.f, .55f, .28f);
	WrittenColor = FLinearColor::LerpUsingHSV(A, B, T);
	WrittenColor.A = Cur.A;
	Body->SetSpriteColor(WrittenColor);
}

void UARRelicB_N195::OnRegistered()
{
	if (UARLoadoutComponent* L = Player() ? Player()->GetLoadoutComponent() : nullptr)
		CostHandle = L->OnModifySkillCost.AddUObject(this, &UARRelicB_N195::ModifyCost);
}

void UARRelicB_N195::ModifyCost(const UARLoadoutItemInstance* Instance, FName InSkillId, FARResourceCost& Cost)
{
	if (Instance == this && bRunning) { Cost.Stamina = 0.f; Cost.Mana = 0.f; } // 스태미나 100은 처음 쓸 때만
}

void UARRelicB_N195::OnTickBehavior(float Dt)
{
	if (!bRunning) return;
	Tint(true);
	const bool bNear = Hub() && Within(Hub(), Center(), 100.f).Num() > 0;
	Near = bNear ? Near + Dt : 0.f;
	if (bNear && !Fuse.IsValid()) Fuse = Play(TEXT("fuse"));
	if (!bNear) if (AARRelicFxPlayer* F = Fuse.Get()) { F->StopLoops(); Fuse.Reset(); }
	if (Near >= .7f || Now() - StartAt >= 4.0) Explode();
}

void UARRelicB_N195::Explode()
{
	if (!bRunning) return;
	bRunning = false;
	Tint(false);
	if (AARRelicFxPlayer* L = Loop.Get()) L->StopLoops();
	if (AARRelicFxPlayer* F = Fuse.Get()) F->StopLoops();
	EndSkillAction(Run);
	if (UARRelicBSubsystem* B = BSys()) B->UnblockSkills(Key(TEXT("Lock")));
	if (AARPlayerCharacter* P = Player())
	{
		UARStatsBlueprintLibrary::RemoveStatModifiersBySource(P, EARModifierSourceCategory::Relic, Key(TEXT("Inv")));
		if (P->RollInputOverride.IsBoundToObject(this)) P->RollInputOverride.Unbind();
	}
	Play(TEXT("explode"));
	if (UARRelicCombatHub* Hb = Hub())
		for (AActor* E : Within(Hb, Center(), 250.f))
		{
			Hb->ApplyRelicDamageScaled(E, 5.f, EARRelicDamageScale::AttackPower, EARDamageAttribute::Physical, RelicId(), EARRelicDamageKind::Summon, true);
			if (PassesStaggerCheck(E, 30.f)) Hb->ApplyEnemyStatTimed(E, Key(TEXT("Slow")), EARStatType::MoveSpeed, EARStatModifierOperation::AdditivePercent, -30.f, 3.f); // Q28
			if (PassesStaggerCheck(E, 20.f))
			{
				bool bOk = false; EARRequestResult Why; float Applied = 0.f;
				UARCombatBlueprintLibrary::ApplyCrowdControl(E, EARCrowdControlType::Stun, 3.f, false, bOk, Why, Applied, Src(RelicId()));
			}
		}
	SetCooldown(30.f);
}

void UARRelicB_N195::OnRemoved(EARItemRemovalReason R)
{
	if (UARRelicBSubsystem* B = BSys()) B->UnblockSkills(Key(TEXT("Lock")));
	if (AARPlayerCharacter* P = Player())
	{
		if (P->RollInputOverride.IsBoundToObject(this)) P->RollInputOverride.Unbind();
		if (UARLoadoutComponent* L = P->GetLoadoutComponent()) L->OnModifySkillCost.Remove(CostHandle);
	}
	bRunning = false;
	Tint(false);
	if (AARRelicFxPlayer* L = Loop.Get()) L->StopLoops();
	if (AARRelicFxPlayer* F = Fuse.Get()) F->StopLoops();
}

void UARRelicB_N196::OnSkill(FARActionHandle H)
{
	bActive = true; At = Center(); EndAt = Now() + 10.0; NextTick = Now() + .5;
	if (UARRelicSupportSubsystem* S = Support()) S->GainShieldPercentTimed(10.f, 5.f, RelicId()); // 0.11.0.1 E3: 보호막만 10초 → 5초(결계는 10초 그대로)
	Play(TEXT("cast"), nullptr, At);
	if (AARRelicFxPlayer* L = Play(TEXT("loop"), nullptr, At)) Loop = L;
	EndSkillAction(H); // 쿨타임은 결계가 끝날 때 처음부터 다시(Finish)
}

void UARRelicB_N196::OnTickBehavior(float Dt)
{
	if (!bActive) return;
	if (Now() >= EndAt) { Finish(); return; }
	const bool bIn = FVector::Dist2D(Center(), At) <= 500.f;
	if (bIn != bInside)
	{
		bInside = bIn;
		// 적응형 최종 +15%: AP·SP 둘 다 최종 ×1.15(큰 쪽이 적응형)
		HeldStat(TEXT("AP"), EARStatType::AttackPower, EARStatModifierOperation::Multiplicative, 1.15f, bIn);
		HeldStat(TEXT("SP"), EARStatType::SpellPower, EARStatModifierOperation::Multiplicative, 1.15f, bIn);
		HeldStat(TEXT("AtkSpd"), EARStatType::AttackSpeed, EARStatModifierOperation::Flat, 15.f, bIn);
	}
	if (Now() >= NextTick && Hub())
	{
		NextTick += .5;
		for (AActor* E : Within(Hub(), At, 500.f))
		{
			Hub()->ApplyRelicDamageScaled(E, .156f, EARRelicDamageScale::SpellPower, EARDamageAttribute::Magic, RelicId(), EARRelicDamageKind::Tick, false); // 1.0.1.1.2(Q6·Q7): SP 12.5% → 15.6%
			Play(TEXT("tick"), E);
		}
	}
}

void UARRelicB_N196::Finish()
{
	if (!bActive) return;
	bActive = false;
	if (bInside) { bInside = false; HeldStat(TEXT("AP"), EARStatType::AttackPower, EARStatModifierOperation::Multiplicative, 1.15f, false); HeldStat(TEXT("SP"), EARStatType::SpellPower, EARStatModifierOperation::Multiplicative, 1.15f, false); HeldStat(TEXT("AtkSpd"), EARStatType::AttackSpeed, EARStatModifierOperation::Flat, 15.f, false); }
	if (AARRelicFxPlayer* L = Loop.Get()) L->StopLoops();
	Play(TEXT("end"), nullptr, At);
	if (IsRegistered()) SetCooldown(20.f);
}

void UARRelicB_N196::OnRemoved(EARItemRemovalReason R) { Finish(); }

void UARRelicB_N197::SetOn(bool b)
{
	if (b == bOn) return;
	bOn = b; NextTick = Now() + 1.0;
	// 12-15 사용자 2차: 범위 반경 125 → 312.5cm(2.5배). 오라 그림(96px ≈ 반경 150cm)은 정수 2배로 키워 픽셀을 지킨다
	static constexpr float Scale = 2.f;
	if (b)
	{
		AARRelicFxPlayer* On = Play(TEXT("on"));
		if (On) On->SetVisualScale(Scale);
		const bool bOnPlayed = On != nullptr;
		AuraLoop = Play(TEXT("loop"));
		if (AARRelicFxPlayer* L = AuraLoop.Get()) { L->SetVisualScale(Scale); if (bOnPlayed) L->DelayStart(AARRelicFxPlayer::GroupDuration(FxDef(), TEXT("on"))); }
	}
	else
	{
		if (AARRelicFxPlayer* L = AuraLoop.Get()) { L->StopLoops(); L->Destroy(); }
		AuraLoop.Reset();
		if (AARRelicFxPlayer* Off = Play(TEXT("off"))) Off->SetVisualScale(Scale);
	}
}

void UARRelicB_N197::OnSkill(FARActionHandle H) { SetOn(!bOn); EndSkillAction(H); }

void UARRelicB_N197::OnTickBehavior(float Dt)
{
	if (!bOn) return;
	AARPlayerCharacter* P = Player();
	const UARHealthComponent* Hp = P ? P->GetHealthComponent() : nullptr;
	const UARStatusEffectComponent* St = P ? P->GetStatusEffectComponent() : nullptr;
	if (!P || (Hp && Hp->IsDead()) || (St && St->BlocksSkillGroups())) { SetOn(false); return; } // 기절·사망
	if (Now() < NextTick) return;
	NextTick += 1.0;
	UARManaComponent* M = P->GetManaComponent();
	const float Cost = M ? M->GetMax() * .03f : 0.f;
	float NewMana = 0.f;
	if (!M || M->GetCurrent() < Cost || !M->TryConsume(Cost, Src(RelicId()), NewMana)) { SetOn(false); return; }
	if (UARRelicCombatHub* Hb = Hub())
		for (AActor* E : Within(Hb, Center(), 312.5f))
			Hb->ApplyRelicDamageScaled(E, .375f, EARRelicDamageScale::SpellPower, EARDamageAttribute::Fire, RelicId(), EARRelicDamageKind::Tick, false); // 1.0.1.1.2(Q6): SP 30% → 37.5%
}

void UARRelicB_N197::OnRemoved(EARItemRemovalReason R) { SetOn(false); }

void UARRelicB_N204::OnSkill(FARActionHandle H)
{
	// 12-15 사용자: 선딜레이(charge: 뒤 마법진의 빨·초·파 빛이 프리즘으로 모임) → 누르는 동안 계속 쏨
	bOn = true; bFiring = false; Held = H; FireAt = Now() + .583; BeamLen = -1.f;
	HeldStat(TEXT("Slow"), EARStatType::MoveSpeed, EARStatModifierOperation::AdditivePercent, -50.f, true);
	Rig = Play(TEXT("charge"), nullptr, FVector::ZeroVector, Aim());
}

void UARRelicB_N204::Fire()
{
	bFiring = true; NextTick = Now();
	if (AARRelicFxPlayer* R = Rig.Get()) R->Destroy();
	Rig = Play(TEXT("rig_loop"), nullptr, FVector::ZeroVector, Aim());
	BeamBody = Play(TEXT("beam_body"), nullptr, Center() + Aim() * 52.f * CmPerPx, Aim());
	BeamTip = Play(TEXT("beam_tip"), nullptr, Center() + Aim() * 52.f * CmPerPx, Aim());
	PlaceBeam();
}

void UARRelicB_N204::PlaceBeam()
{
	// 레이저는 프리즘 끝(피벗 52px 앞, 원화 rig 노트)에서 시작해 2,400cm 또는 벽까지. 끝머리(beam_tip 36px)까지 합쳐 벽에서 끝난다
	const FVector Dir = Aim(), C = Center();
	const float Nose = 52.f * CmPerPx, TipCm = 36.f * CmPerPx;
	BeamFrom = C + Dir * Nose;
	const float Len = FMath::Max(0.f, WallDistance(GetWorld(), C, Dir, Nose + RangeCm, Player()) - Nose);
	const float Body = FMath::Max(0.f, Len - TipCm);
	if (AARRelicFxPlayer* B = BeamBody.Get())
	{
		B->SetLocation(BeamFrom); B->SetDirection(Dir);
		if (FMath::Abs(Body - BeamLen) > 2.f) UARRelicFxLibrary::SetRelicFxBeamLength(B, Body);
	}
	if (AARRelicFxPlayer* T = BeamTip.Get()) { T->SetLocation(BeamFrom + Dir * Body); T->SetDirection(Dir); }
	BeamLen = Body;
}

void UARRelicB_N204::OnTickBehavior(float Dt)
{
	if (!bOn) return;
	AARPlayerCharacter* P = Player();
	UARManaComponent* M = P ? P->GetManaComponent() : nullptr;
	float NewMana = 0.f;
	if (!M || !M->TryConsume(40.f * Dt, Src(RelicId()), NewMana)) { Stop(); return; } // 12-15 사용자 2차: 초당 마나 40(모으는 동안도)
	if (AARRelicFxPlayer* R = Rig.Get()) R->SetDirection(Aim()); // 프리즘이 조준 방향으로 돈다
	if (!bFiring) { if (Now() >= FireAt) Fire(); return; }
	PlaceBeam();
	if (Now() < NextTick) return;
	NextTick += .25;
	if (UARRelicCombatHub* Hb = Hub())
		for (AActor* E : OnLine(Hb, BeamFrom, Aim(), BeamLen + 36.f * CmPerPx, 64.f)) // Q34: 폭 64cm·관통, 벽 뒤는 맞지 않음
		{
			Hb->ApplyRelicDamageScaled(E, 1.5f, EARRelicDamageScale::SpellPower, EARDamageAttribute::Magic, RelicId(), EARRelicDamageKind::Summon, true); // 12-15 사용자 2차: 0.25초마다 SP 125% → 1.0.1.1.2(Q11) 150%
			Play(TEXT("tick"), E);
		}
}

void UARRelicB_N204::Stop()
{
	if (!bOn) return;
	bOn = false;
	if (AARRelicFxPlayer* R = Rig.Get()) { R->StopLoops(); if (!bFiring) R->Destroy(); }
	if (AARRelicFxPlayer* B = BeamBody.Get()) B->Destroy();
	if (AARRelicFxPlayer* T = BeamTip.Get()) T->Destroy();
	if (bFiring)
	{
		Play(TEXT("rig_end"), nullptr, FVector::ZeroVector, Aim());
		if (AARRelicFxPlayer* E = Play(TEXT("beam_end"), nullptr, BeamFrom, Aim())) UARRelicFxLibrary::SetRelicFxBeamLength(E, BeamLen);
	}
	bFiring = false;
	HeldStat(TEXT("Slow"), EARStatType::MoveSpeed, EARStatModifierOperation::AdditivePercent, -50.f, false);
	EndSkillAction(Held);
	if (IsRegistered()) SetCooldown(15.f); // 키를 떼면 쿨타임
}

void UARRelicB_N204::OnSkillReleased(FARActionHandle H) { Stop(); }
void UARRelicB_N204::OnSkillInterrupted(FARActionHandle H) { Stop(); } // 구르기·다른 스킬
void UARRelicB_N204::OnRemoved(EARItemRemovalReason R) { Stop(); }

bool UARRelicB_N205::CanUseSkill() const
{
	// 12-15 사용자: 주변(1,000cm)에 적이 없으면 못 쓴다
	UARRelicCombatHub* Hb = Hub();
	return Hb && Hb->GetNearestEnemies(Center(), 1, RangeCm / CmPerPx, TArray<AActor*>()).Num() > 0;
}

void UARRelicB_N205::OnSkill(FARActionHandle H)
{
	bOn = true; Held = H; Side = 0; NextCut = Now();
	Evade = Play(TEXT("evade_loop"));
}

bool UARRelicB_N205::Cut()
{
	AARPlayerCharacter* P = Player();
	UARRelicCombatHub* Hb = Hub();
	if (!P || !Hb) return false;
	TArray<AActor*> Near = Hb->GetNearestEnemies(Center(), 1, RangeCm / CmPerPx, TArray<AActor*>());
	if (!Near.Num()) return false;
	AActor* T = Near[0];
	// 12-15 사용자: 적의 동 → 남 → 서 → 북 → 동 자리로 차례로(화면 오른쪽 = +Y = 동, 위 = +X = 북). 그 자리가 벽이면 적 위로
	static const FVector Sides[4] = { FVector(0, 1, 0), FVector(-1, 0, 0), FVector(0, -1, 0), FVector(1, 0, 0) };
	const FVector S = Sides[Side++ % 4];
	const float Z = P->GetActorLocation().Z;
	FVector E = T->GetActorLocation(); E.Z = Z;
	const float Gap = CapsuleRadius(T) + P->GetCapsuleComponent()->GetScaledCapsuleRadius() + 10.f;
	FVector To = E + S * Gap;
	if (!CanStand(P, To, HasFloor(P, P->GetActorLocation()), T) || WallDistance(GetWorld(), E, S, Gap, T) < Gap) To = E;
	const FVector From = Center();
	Play(TEXT("vanish"), nullptr, From, Flat(To - From).IsNearlyZero() ? -S : Flat(To - From));
	P->SetActorLocation(To, false, nullptr, ETeleportType::TeleportPhysics);
	const FVector Spot = Center();
	const FVector Face = Flat(UARRelicVfxSubsystem::GetVisualCenter(T) - Spot).IsNearlyZero() ? -S : Flat(UARRelicVfxSubsystem::GetVisualCenter(T) - Spot);
	Play(TEXT("appear"), nullptr, Spot, Face);
	Play(TEXT("slash"), nullptr, FVector::ZeroVector, Face);
	for (AActor* En : Within(Hb, Spot, 120.f)) // Q35: 검풍 반경 약 120cm
	{
		Hb->ApplyRelicDamageScaled(En, 1.5f, EARRelicDamageScale::AttackPower, EARDamageAttribute::Physical, RelicId(), EARRelicDamageKind::Summon, true);
		Play(TEXT("hit"), En);
	}
	return true;
}

void UARRelicB_N205::OnTickBehavior(float Dt)
{
	if (!bOn) return;
	TimedGuaranteedEvasion(.2f); // 누르는 동안 확정 회피
	AARPlayerCharacter* P = Player();
	UARStaminaComponent* St = P ? P->GetStaminaComponent() : nullptr;
	float NewSt = 0.f;
	if (!St || !St->TryConsume(25.f * Dt, Src(RelicId()), NewSt)) { Stop(); return; } // 초당 스태미나 20 → 1.0.1.1.2(Q5) 25
	if (Now() >= NextCut) { NextCut = Now() + .25; if (!Cut()) { Stop(); return; } } // 12-15 사용자 2차: 0.25초마다 AP 100% → 1.0.1.1.2(Q5) 150%
	else if (!CanUseSkill()) Stop(); // 주변에 더 이상 적이 없으면 끝나고 쿨
}

void UARRelicB_N205::Stop()
{
	if (!bOn) return;
	bOn = false;
	if (AARRelicFxPlayer* E = Evade.Get()) E->StopLoops();
	EndSkillAction(Held);
	if (IsRegistered()) SetCooldown(30.f);
}

void UARRelicB_N205::OnSkillReleased(FARActionHandle H) { Stop(); }
void UARRelicB_N205::OnSkillInterrupted(FARActionHandle H) { Stop(); }
void UARRelicB_N205::OnRemoved(EARItemRemovalReason R) { Stop(); }

void UARRelicB_N206::ShowStacks()
{
	// 12-15 사용자 2차: HUD 아이콘 숫자 대신 액티브 칸 게이지(아드레날린처럼). 게이지는 GetSlotGauge(스택/10)를 HUD가 읽는다
	if (UARRelicVfxSubsystem* V = GetWorld() ? GetWorld()->GetSubsystem<UARRelicVfxSubsystem>() : nullptr) V->RemoveHudCounter(this);
}

void UARRelicB_N206::SetOn(bool b)
{
	if (b == bOn) return;
	bOn = b;
	AARPlayerCharacter* P = Player();
	HeldStat(TEXT("Move"), EARStatType::MoveSpeed, EARStatModifierOperation::AdditivePercent, 10.f, b);
	if (!P) return;
	if (b)
	{
		P->RollInputOverride.BindWeakLambda(this, [this]() { Parry(); return true; }); // 구르기 막힘, 구르기 키 = 패링
		Play(TEXT("toggle_on"), nullptr, FVector::ZeroVector, Aim());
		Parry(); // 켜는 순간에도 패링
	}
	else if (P->RollInputOverride.IsBoundToObject(this)) P->RollInputOverride.Unbind();
	ShowStacks();
}

bool UARRelicB_N206::Parry()
{
	AARPlayerCharacter* P = Player();
	UARStaminaComponent* St = P ? P->GetStaminaComponent() : nullptr;
	float NewSt = 0.f;
	if (!St || Now() < ParryReady || !St->TryConsume(20.f, Src(RelicId()), NewSt)) return false; // 패링 스태미나 20 · 쿨 0.7초
	// 1.0.1.1.2(Q2·Q3): 0.4초 확정 회피 → 이어서 0.3초 받는 피해 50% 감소(총 0.7초). 성공 판정은 앞 0.4초(확정 회피 구간)만
	ParryReady = Now() + ParryCooldown; ParryUntil = Now() + EvadeSeconds; bParrySucceeded = false;
	TimedGuaranteedEvasion(EvadeSeconds);
	if (UWorld* W = GetWorld())
		W->GetTimerManager().SetTimer(GuardDelay, FTimerDelegate::CreateWeakLambda(this, [this]()
		{
			if (IsRegistered()) TimedStat(TEXT("Guard"), EARStatType::OverallDamageReduction, EARStatModifierOperation::IndependentDamageReduction, 50.f, GuardSeconds);
		}), EvadeSeconds, false);
	Play(TEXT("parry"));
	return true;
}

void UARRelicB_N206::ParrySuccess()
{
	if (Now() > ParryUntil || bParrySucceeded) return;
	bParrySucceeded = true;
	ParryReady = Now(); // 패링 쿨타임 초기화
	if (Hub()) Hub()->RestorePlayerStamina(20.f, RelicId());
	++Stacks;
	ShowStacks();
	Play(TEXT("success"), nullptr, FVector::ZeroVector, Aim());
}

void UARRelicB_N206::OnDodged(const FARCombatDamageResult& R) { if (bOn) ParrySuccess(); } // 확정 회피로 피한 공격(지속 피해 제외)
void UARRelicB_N206::OnDamaged(const FARCombatDamageResult& R) { if (bOn && R.HitContext.Delivery == EARDamageDelivery::Direct) ParrySuccess(); }

void UARRelicB_N206::OnSkill(FARActionHandle H)
{
	if (bOn && Stacks >= 10) { Dash(H); return; } // 끄는 대신 돌진
	SetOn(!bOn);
	EndSkillAction(H);
}

void UARRelicB_N206::Dash(FARActionHandle H)
{
	AARPlayerCharacter* P = Player();
	UARRelicCombatHub* Hb = Hub();
	if (!P || !Hb) { EndSkillAction(H); return; }
	Stacks = 0;
	ShowStacks();
	const FVector Dir = Aim(), From = Center();
	TimedGuaranteedEvasion(.5f);
	Play(TEXT("dash"), nullptr, From, Dir);
	// 12-15 사용자 2차: 돌진 275 → 550cm(2배, Claude 제안값)·폭 100cm·조준 방향, 피해 AP 300% → 1000% → 1.0.1.1.2(Q4) 1500%
	static constexpr float DashCm = 550.f;
	for (AActor* E : OnLine(Hb, From, Dir, DashCm, 100.f))
	{
		Hb->ApplyRelicDamageScaled(E, DashAttackPower, EARRelicDamageScale::AttackPower, EARDamageAttribute::Physical, RelicId(), EARRelicDamageKind::Summon, true);
		Play(TEXT("hit"), E);
		if (UARRelicBSubsystem* B = BSys()) B->ApplyDot(E, RelicId(), .1f, EARRelicDamageScale::AttackPower, EARDamageAttribute::Physical, .5f, 10.f, NAME_None, NAME_None, NAME_None);
	}
	if (UARMovementControlComponent* M = P->GetMovementControlComponent()) M->RequestActionDisplacement(H, Dir, DashCm, .35f);
	if (UWorld* W = GetWorld())
	{
		FTimerHandle T;
		W->GetTimerManager().SetTimer(T, FTimerDelegate::CreateWeakLambda(this, [this, H]() { EndSkillAction(H); }), .4f, false);
	}
}

void UARRelicB_N206::OnRemoved(EARItemRemovalReason R) { if (UWorld* W = GetWorld()) W->GetTimerManager().ClearTimer(GuardDelay); SetOn(false); Stacks = 0; if (UARRelicVfxSubsystem* V = GetWorld() ? GetWorld()->GetSubsystem<UARRelicVfxSubsystem>() : nullptr) V->RemoveHudCounter(this); } // 스택은 유물 인스턴스와 함께(없애면 사라짐)

void UARRelicB_N207::OnSkill(FARActionHandle H)
{
	if (UARRelicSupportSubsystem* S = Support()) S->HealMissingPercent(50.f, RelicId());
	if (UARRelicRuleSubsystem* R = Rules()) R->GrantPermanentStat(EARStatType::RecoveryPower, 5.f); // Q37: 쓰면 DA +5가 영구 +5로 바뀐다
	Play(TEXT("heal"));
	EndSkillAction(H);
}

void UARRelicB_N208::OnSkill(FARActionHandle H)
{
	if (Hub()) Hub()->SetPlayerInvulnerable(Key(TEXT("Inv")), 7.f); // 1.0.1.1.2(Q10): 15초 → 7초
	Play(TEXT("on"));
	Loop = Play(TEXT("loop"));
	if (UWorld* W = GetWorld())
	{
		W->GetTimerManager().SetTimer(Warn, FTimerDelegate::CreateWeakLambda(this, [this]() { if (AARRelicFxPlayer* L = Loop.Get()) L->StopLoops(); WarnLoop = Play(TEXT("warn")); }), 4.f, false); // Q38: 끝 3초 전(1.0.1.1.2: 7초 중 4초에)
		W->GetTimerManager().SetTimer(End, FTimerDelegate::CreateWeakLambda(this, [this]() { if (AARRelicFxPlayer* L = WarnLoop.Get()) L->StopLoops(); Play(TEXT("off")); }), 7.f, false);
	}
	EndSkillAction(H);
}

void UARRelicB_N208::OnRemoved(EARItemRemovalReason R)
{
	if (UWorld* W = GetWorld()) { W->GetTimerManager().ClearTimer(Warn); W->GetTimerManager().ClearTimer(End); }
	if (AARRelicFxPlayer* L = Loop.Get()) L->StopLoops();
	if (AARRelicFxPlayer* L = WarnLoop.Get()) L->StopLoops();
	if (AARPlayerCharacter* P = Player()) UARStatsBlueprintLibrary::RemoveStatModifiersBySource(P, EARModifierSourceCategory::Relic, Key(TEXT("Inv"))); // 없애면 무적도 끝
}

void UARRelicB_N209::OnSkill(FARActionHandle H)
{
	Play(TEXT("muzzle"), nullptr, Center() + Aim() * 40.f, Aim());
	Play(TEXT("casing"), nullptr, FVector::ZeroVector, Aim());
	TArray<AActor*> Line = OnLine(Hub(), Center(), Aim(), 1500.f, 40.f);
	const FVector End = Line.Num() ? UARRelicVfxSubsystem::GetVisualCenter(Line[0]) : Center() + Aim() * 1500.f;
	if (AARRelicFxPlayer* B = Play(TEXT("bullet"), nullptr, (Center() + End) * .5f, Aim())) B->SetLifeSpan(.17f);
	if (Line.Num())
	{
		if (UARRelicRuleSubsystem* R = Rules()) R->ApplyVoidDamage(Line[0], 9999.f, RelicId()); // Q39: 첫 적만, 치명 없음
		Play(TEXT("hit"), Line[0]);
	}
	EndSkillAction(H);
}

void UARRelicB_N219::OnSkill(FARActionHandle H)
{
	bCharging = true;
	ChargeFx = Play(TEXT("charge"), nullptr, FVector::ZeroVector, Aim());
	Loop = Play(TEXT("charge_loop"), nullptr, FVector::ZeroVector, Aim());
	if (UWorld* W = GetWorld()) W->GetTimerManager().SetTimer(Charge, FTimerDelegate::CreateWeakLambda(this, [this, H]() { Dash(H); }), 1.f, false);
}

void UARRelicB_N219::OnTickBehavior(float Dt)
{
	if (bCharging)
	{
		// 모으는 동안 창이 조준 방향을 따라 돈다
		if (AARRelicFxPlayer* C = ChargeFx.Get()) C->SetDirection(Aim());
		if (AARRelicFxPlayer* L = Loop.Get()) L->SetDirection(Aim());
	}
	if (!bDashing) return;
	const FVector At = Center();
	HitAlong(LastAt, At);
	LastAt = At;
	if (Now() >= DashEnd) bDashing = false;
}

void UARRelicB_N219::HitAlong(const FVector& From, const FVector& To)
{
	// 12-15 사용자 "피격이 되지 않아": 돌진 시작에 한 번 맞히던 것을, 실제로 지나간 길 + 창끝(몸 중심 앞 34px)에 닿는 적을 한 번씩 맞히게
	UARRelicCombatHub* Hb = Hub();
	if (!Hb) return;
	const float Len = FVector::Dist2D(From, To) + 34.f * CmPerPx;
	for (AActor* E : OnLine(Hb, From, DashDir, Len, 100.f))
	{
		if (Struck.Contains(E)) continue;
		Struck.Add(E);
		Hb->ApplyRelicDamageScaled(E, 3.75f, EARRelicDamageScale::AttackPower, EARDamageAttribute::Physical, RelicId(), EARRelicDamageKind::Summon, true); // 1.0.1.1.2(Q6·Q7): AP 300% → 375%
		Hb->ApplyEnemyStatTimed(E, Key(TEXT("PDef")), EARStatType::PhysicalDefense, EARStatModifierOperation::AdditivePercent, -50.f, 15.f);
		Hb->ApplyEnemyStatTimed(E, Key(TEXT("MDef")), EARStatType::MagicDefense, EARStatModifierOperation::AdditivePercent, -50.f, 15.f);
		Play(TEXT("armor_down"), E);
	}
}

void UARRelicB_N219::Dash(FARActionHandle H)
{
	bCharging = false;
	if (AARRelicFxPlayer* L = Loop.Get()) L->StopLoops();
	AARPlayerCharacter* P = Player();
	UARRelicCombatHub* Hb = Hub();
	if (!P || !Hb || !IsRegistered()) { EndSkillAction(H); return; }
	const FVector Dir = Aim(), From = Center(); // Q41: 모으기가 끝나는 순간의 조준 방향
	const float Dist = Hb->GetPlayerRollDistancePixels() * CmPerPx * 3.f;
	const float Dur = .35f;
	TimedGuaranteedEvasion(Dur + .1f);
	Play(TEXT("dash"), nullptr, FVector::ZeroVector, Dir);
	Struck.Reset(); DashDir = Dir; LastAt = From; bDashing = true; DashEnd = Now() + Dur + .05;
	HitAlong(From, From);
	if (UARMovementControlComponent* M = P->GetMovementControlComponent()) M->RequestActionDisplacement(H, Dir, Dist, Dur);
	if (UWorld* W = GetWorld()) { FTimerHandle T; W->GetTimerManager().SetTimer(T, FTimerDelegate::CreateWeakLambda(this, [this, H]() { HitAlong(LastAt, Center()); bDashing = false; Struck.Reset(); EndSkillAction(H); }), Dur, false); }
}

void UARRelicB_N219::OnRemoved(EARItemRemovalReason R)
{
	bCharging = bDashing = false; Struck.Reset();
	if (UWorld* W = GetWorld()) W->GetTimerManager().ClearTimer(Charge);
	if (AARRelicFxPlayer* L = Loop.Get()) L->StopLoops();
}

void UARRelicB_N220::OnSkill(FARActionHandle H)
{
	AARPlayerCharacter* P = Player();
	if (!P) { EndSkillAction(H); return; }
	const FVector From = P->GetActorLocation();
	FVector Want = P->HasAimWorldLocation() ? P->GetAimWorldLocation() : From + Aim() * 300.f;
	Want.Z = From.Z;
	// 12-15 사용자 "땅에서 벗어나": 엔진 순간이동(TeleportTo)이 벽·물건 속 자리를 위로 밀어 올리던 것을 없앤다.
	// 높이는 그대로 두고, 벽 속·바닥 밖이면 플레이어 쪽으로 25cm씩 당겨 처음으로 설 수 있는 곳
	const bool bFloor = HasFloor(P, From);
	const FVector Back = (From - Want).GetSafeNormal2D();
	const float D = FVector::Dist2D(From, Want);
	FVector To = From;
	for (float T = 0.f; T < D; T += 25.f)
	{
		const FVector L = Want + Back * T;
		if (CanStand(P, L, bFloor)) { To = L; break; }
	}
	Play(TEXT("out"), nullptr, From);
	P->SetActorLocation(To, false, nullptr, ETeleportType::TeleportPhysics);
	Play(TEXT("in"), nullptr, P->GetActorLocation());
	EndSkillAction(H);
}

void UARRelicB_N222::OnRegistered() { if (UARRelicCombatHub* H = Hub()) H->OnManaSpent.AddUniqueDynamic(this, &UARRelicB_N222::HandleMana); }
void UARRelicB_N222::OnRemoved(EARItemRemovalReason R) { bCharging = false; if (AARRelicFxPlayer* C = ChargeFx.Get()) C->Destroy(); if (UARRelicCombatHub* H = Hub()) H->OnManaSpent.RemoveDynamic(this, &UARRelicB_N222::HandleMana); }
void UARRelicB_N222::HandleMana(float Amount) { LastSpent = Amount; LastSpentAt = Now(); }

bool UARRelicB_N222::CanUseSkill() const
{
	const AARPlayerCharacter* P = Player();
	const UARManaComponent* M = P ? P->GetManaComponent() : nullptr;
	return M && M->GetCurrent() >= 1.f; // Q43
}

void UARRelicB_N222::OnSkill(FARActionHandle H)
{
	AARPlayerCharacter* P = Player();
	UARRelicCombatHub* Hb = Hub();
	// 쓴 마나 = 방금 낸 비용(현재 마나 33%, DA 비용)
	const float Spent = Now() - LastSpentAt < .2 ? LastSpent : 0.f;
	// (쓴 마나 × 0.15 × SP), 최대 적응형 600% → 1.0.1.1.2(Q6) × 0.1875, 최대 750%
	const float Sp = P ? UARStatsBlueprintLibrary::GetFinalStat(P, EARStatType::SpellPower) : 0.f;
	const float Power = Hb ? Hb->GetPlayerPower() : Sp;
	Mult = Sp > 0.f ? FMath::Min(Spent * .1875f, 7.5f * Power / Sp) : 0.f;
	// 12-15 사용자: 응축(charge 0.667초) → 선딜레이 뒤 그 순간의 조준(마우스) 방향으로 발사
	Held = H; bCharging = true; FireAt = Now() + .667;
	ChargeFx = Play(TEXT("charge"), nullptr, FVector::ZeroVector, Aim());
}

void UARRelicB_N222::OnTickBehavior(float Dt)
{
	if (!bCharging) return;
	if (AARRelicFxPlayer* C = ChargeFx.Get()) C->SetDirection(Aim());
	if (Now() >= FireAt) Fire();
}

void UARRelicB_N222::Fire()
{
	bCharging = false;
	if (AARRelicFxPlayer* C = ChargeFx.Get()) C->Destroy();
	AARPlayerCharacter* P = Player();
	UARRelicCombatHub* Hb = Hub();
	if (!P || !IsRegistered()) { EndSkillAction(Held); return; }
	const FVector Dir = Aim();
	const float Range = UARStatsBlueprintLibrary::GetFinalStat(P, EARStatType::Range) * 13.5f; // 12-15 사용자 2차: 사거리 상향(×9 → ×13.5, 1.5배 · Claude 제안값)
	// 포: 손앞(몸 중심 앞 12px)에서 beam_start(40px) → 몸통(이어 붙임) → 끝머리(26px)
	const FVector Hand = Center() + Dir * 12.f * CmPerPx;
	const FVector BodyFrom = Hand + Dir * 40.f * CmPerPx;
	const float Body = FMath::Max(0.f, Range - (12.f + 40.f + 26.f) * CmPerPx);
	if (AARRelicFxPlayer* B = Play(TEXT("beam_start"), nullptr, Center(), Dir)) B->SetLifeSpan(.5f); // 12-15 사용자 2차: 쏜 자리에 고정(위치를 주면 플레이어를 따라가지 않는다)
	if (AARRelicFxPlayer* B = Play(TEXT("beam_body"), nullptr, BodyFrom, Dir)) { UARRelicFxLibrary::SetRelicFxBeamLength(B, Body); B->SetLifeSpan(.5f); }
	if (AARRelicFxPlayer* B = Play(TEXT("beam_end"), nullptr, BodyFrom + Dir * Body, Dir)) B->SetLifeSpan(.5f);
	if (UWorld* W = GetWorld())
	{
		FTimerHandle T;
		const float OffLen = Range - 12.f * CmPerPx;
		W->GetTimerManager().SetTimer(T, FTimerDelegate::CreateWeakLambda(this, [this, Hand, Dir, OffLen]()
		{
			if (AARRelicFxPlayer* B = Play(TEXT("beam_off"), nullptr, Hand, Dir)) UARRelicFxLibrary::SetRelicFxBeamLength(B, OffLen);
		}), .5f, false);
	}
	if (Hb && Mult > 0.f)
		for (AActor* E : OnLine(Hb, Center(), Dir, Range, 200.f))
		{
			const FARCombatDamageResult R = Hb->ApplyRelicDamageScaled(E, Mult, EARRelicDamageScale::SpellPower, EARDamageAttribute::Magic, RelicId(), EARRelicDamageKind::Summon, true);
			Hb->ApplyEnemyStatTimed(E, Key(TEXT("PDef")), EARStatType::PhysicalDefense, EARStatModifierOperation::AdditivePercent, -33.f, 7.f);
			Hb->ApplyEnemyStatTimed(E, Key(TEXT("FDef")), EARStatType::FireDefense, EARStatModifierOperation::AdditivePercent, -33.f, 7.f);
			Hb->ApplyEnemyStatTimed(E, Key(TEXT("MDef")), EARStatType::MagicDefense, EARStatModifierOperation::AdditivePercent, -33.f, 7.f);
			const FARStaggerResult S = UARCombatBlueprintLibrary::ApplyStaggerAndGroggyDamageFromResult(R, 30.f, 1.f, Src(RelicId()), RelicId());
			if (S.bStaggered) Hb->ApplyEnemyStatTimed(E, Key(TEXT("Slow")), EARStatType::MoveSpeed, EARStatModifierOperation::AdditivePercent, -33.f, 7.f);
		}
	EndSkillAction(Held);
}

// =====================================================================================================================
// N179 우왕-좌왕

AARRelicWanderer::AARRelicWanderer()
{
	PrimaryActorTick.bCanEverTick = true;
	// 0.11.0.1 E4(Q26): 작은 몸 충돌. 벽(WorldStatic·ARWorldObstacle·물리 몸)만 막히고 적·플레이어·공격 판정과는 상관없다.
	// 물체 종류는 낮은 장애물과 같은 PhysicsBody — 플레이어 공격 추적은 이 종류를 찾지 않는다(ARMapRoomArt 낮은 장애물 참고)
	USphereComponent* Collider = CreateDefaultSubobject<USphereComponent>(TEXT("Root"));
	Collider->InitSphereRadius(12.f);
	Collider->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Collider->SetCollisionObjectType(ECC_PhysicsBody);
	Collider->SetCollisionResponseToAllChannels(ECR_Ignore);
	Collider->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
	Collider->SetCollisionResponseToChannel(ECC_GameTraceChannel7, ECR_Block); // ARWorldObstacle
	Collider->SetGenerateOverlapEvents(false);
	Collider->SetCanEverAffectNavigation(false);
	SetRootComponent(Collider);
	Body = CreateDefaultSubobject<UPaperFlipbookComponent>(TEXT("Body"));
	Body->SetupAttachment(GetRootComponent());
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision); // Q23: 맞지 않음
	Body->SetRelativeRotation(FRotator(0.f, 0.f, -90.f));
	Body->SetRelativeLocation(FVector(0.f, 0.f, 2.f));
	Body->CastShadow = false;
}

void AARRelicWanderer::Setup(UARRelicB_N179* InOwner)
{
	OwnerRelic = InOwner;
	State = EState::Idle; NextAuto = 5.f;
	Face(FVector(-1, 0, 0), false, false);
}

FName AARRelicWanderer::FacingKey(const FVector& Direction)
{
	// 화면 오른쪽 = +Y = E, 위 = +X = N
	const float Deg = FMath::RadiansToDegrees(FMath::Atan2(Direction.X, Direction.Y));
	static const TCHAR* Keys[8] = { TEXT("E"), TEXT("NE"), TEXT("N"), TEXT("NW"), TEXT("W"), TEXT("SW"), TEXT("S"), TEXT("SE") };
	return Keys[((FMath::RoundToInt(Deg / 45.f) % 8) + 8) % 8];
}

void AARRelicWanderer::SetBody(FName Key, bool bLoop)
{
	UARRelicB_N179* O = OwnerRelic.Get();
	if (!O || Key == Facing) return;
	Facing = Key;
	if (UPaperFlipbook* F = O->BodyFlipbook(Key)) { Body->SetFlipbook(F); Body->SetLooping(bLoop); Body->PlayFromStart(); }
}

void AARRelicWanderer::Face(const FVector& Direction, bool bDash, bool bMoving)
{
	const FString Dir = FacingKey(Direction).ToString();
	if (bDash) SetBody(FName(*(TEXT("wang_dash_") + Dir)), false);
	else if (bMoving) SetBody(FName(*(TEXT("wang_walk_") + Dir)), true);
	else SetBody(TEXT("wang_idle"), true);
}

FVector AARRelicWanderer::FollowPoint() const
{
	const UARRelicB_N179* O = OwnerRelic.Get();
	const AARPlayerCharacter* P = O ? O->GetItemOwner() : nullptr;
	return P ? P->GetActorLocation() + FVector(0.f, 60.f, 0.f) : GetActorLocation(); // 적이 없으면 플레이어 옆에서 대기(Q23)
}

void AARRelicWanderer::PickRoam()
{
	// 12-15 사용자 "플레이어보다 조금 더 주변에 돌아다니게": 플레이어 둘레 120~280cm 아무 자리로 걸어가 0.6~1.6초 서 있다
	const UARRelicB_N179* O = OwnerRelic.Get();
	const AARPlayerCharacter* P = O ? O->GetItemOwner() : nullptr;
	if (!P) return;
	const float A = FMath::FRandRange(0.f, 2.f * PI), R = FMath::FRandRange(120.f, 280.f);
	RoamTarget = FVector(FMath::Cos(A) * R, FMath::Sin(A) * R, 0.f); // 플레이어 기준
	RoamWait = FMath::FRandRange(.6f, 1.6f);
	bRoamSet = true;
}

void AARRelicWanderer::StartDash(const FVector& Direction)
{
	State = EState::Dash; Travelled = 0.f;
	Velocity = Direction.GetSafeNormal2D() * 1200.f;
	Face(Direction, true, true);
	if (UARRelicVfxSubsystem* V = GetWorld()->GetSubsystem<UARRelicVfxSubsystem>()) V->PlayRelicSound(TEXT("N179-a"));
}

bool AARRelicWanderer::DashNow()
{
	UARRelicB_N179* O = OwnerRelic.Get();
	const AARPlayerCharacter* P = O ? O->GetItemOwner() : nullptr;
	if (State != EState::Idle || !P) return false;
	FVector A = P->GetAimDirection().GetSafeNormal2D();
	if (A.IsNearlyZero()) A = FVector(0, 1, 0);
	StartDash(A); // Q23: 눌렀을 때는 조준 방향
	NextAuto = 5.f;
	return true;
}

void AARRelicWanderer::Fall(AActor* HitEnemy)
{
	State = EState::Dazed; Velocity = FVector::ZeroVector; Timer = 0.f;
	if (UARRelicB_N179* O = OwnerRelic.Get())
	{
		if (HitEnemy) O->NotifyDashHit(HitEnemy);
		SetBody(TEXT("jwa_drop"), false); // 좌왕이 떨어짐 → 끝나면 jwa_idle(Tick)
		if (UARRelicVfxSubsystem* V = GetWorld()->GetSubsystem<UARRelicVfxSubsystem>()) V->PlayRelicSound(TEXT("N179-c"));
		DazedFx = O->NotifyFell(this);
		PickupFx = O->NotifyPickupReady(this); // 1.0.3.1: 줍기 전에 발밑 고리
	}
}

void AARRelicWanderer::ClearDazedFx()
{
	if (AARRelicFxPlayer* F = DazedFx.Get()) { F->StopLoops(); F->Destroy(); }
	if (AARRelicFxPlayer* F = PickupFx.Get()) { F->StopLoops(); F->Destroy(); }
	DazedFx.Reset(); PickupFx.Reset();
}

void AARRelicWanderer::EndPlay(const EEndPlayReason::Type Reason)
{
	ClearDazedFx();
	Super::EndPlay(Reason);
}

void AARRelicWanderer::ReturnToPlayer()
{
	ClearDazedFx();
	State = EState::Idle; NextAuto = 5.f; Velocity = FVector::ZeroVector;
	TeleportToPlayer();
	Face(FVector(-1, 0, 0), false, false);
}

void AARRelicWanderer::TeleportToPlayer()
{
	// 플레이어 자리(벽 안이 아님)로 옮긴 뒤 옆자리까지 쓸어 이동 — 옆자리가 벽 속이어도 벽 앞에서 멈춘다
	const UARRelicB_N179* O = OwnerRelic.Get();
	if (const AARPlayerCharacter* P = O ? O->GetItemOwner() : nullptr)
	{
		SetActorLocation(P->GetActorLocation(), false, nullptr, ETeleportType::TeleportPhysics);
		SetActorLocation(FollowPoint(), true, nullptr, ETeleportType::TeleportPhysics);
	}
	StuckTime = 0.f; bRoamSet = false;
}

void AARRelicWanderer::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	UARRelicB_N179* O = OwnerRelic.Get();
	AARPlayerCharacter* P = O ? O->GetItemOwner() : nullptr;
	UARRelicCombatHub* Hub = HubOf(GetWorld());
	if (!O || !P || !Hub) { Destroy(); return; }
	// 12-15 사용자 2차: 그림이 돌아가 보였다 → 플레이어 그림과 똑같은 월드 회전으로 맞춘다
	if (const UPaperFlipbookComponent* PS = P->GetSprite()) Body->SetWorldRotation(PS->GetComponentRotation());
	switch (State)
	{
	case EState::Idle:
	case EState::Cooldown:
	{
		if (!bRoamSet) PickRoam();
		const FVector PL = P->GetActorLocation();
		const FVector To = PL + RoamTarget;
		FVector D = To - GetActorLocation(); D.Z = 0.f;
		const bool bMoving = D.Size2D() > 8.f;
		// 플레이어에서 멀어지면(400cm 넘게) 빨리 따라가고, 둘레에서는 천천히 걷는다
		const float Away = FVector::Dist2D(PL, GetActorLocation());
		const float Speed = Away > 400.f ? 600.f : 220.f;
		// 0.11.0.1 E4(Q26): 플레이어와 600cm 넘게 떨어지거나 1초 넘게 벽에 끼이면 플레이어 옆으로 순간이동
		if (Away > 600.f || StuckTime > 1.f) { TeleportToPlayer(); break; }
		if (bMoving)
		{
			FHitResult Block;
			SetActorLocation(GetActorLocation() + D.GetClampedToMaxSize(Speed * DeltaSeconds), true, &Block); // 벽에 막히는 이동
			if (Block.bBlockingHit) { StuckTime += DeltaSeconds; bRoamSet = false; } // 막히면 다른 자리를 고른다
			else StuckTime = 0.f;
		}
		else { StuckTime = 0.f; if ((RoamWait -= DeltaSeconds) <= 0.f) PickRoam(); }
		Face(bMoving ? D : FVector(-1, 0, 0), false, bMoving);
		if (State == EState::Cooldown) { Timer -= DeltaSeconds; if (Timer <= 0.f) { State = EState::Idle; NextAuto = 0.f; } break; }
		NextAuto -= DeltaSeconds;
		if (NextAuto <= 0.f)
		{
			// 약 5초마다 800cm 안 가장 가까운 적에게(Q23 600cm → 12-15 사용자 "돌진 사거리 더 크게")
			TArray<AActor*> Near = Hub->GetNearestEnemies(GetActorLocation(), 1, 800.f / CmPerPx, TArray<AActor*>());
			if (Near.Num()) StartDash(UARRelicVfxSubsystem::GetVisualCenter(Near[0]) - GetActorLocation());
			NextAuto = 5.f;
		}
		break;
	}
	case EState::Dash:
	{
		const FVector Step = Velocity * DeltaSeconds;
		FHitResult Wall;
		SetActorLocation(GetActorLocation() + Step, true, &Wall);
		Travelled += Step.Size2D();
		for (AActor* E : Hub->GetLivingEnemies())
			if (FVector::Dist2D(E->GetActorLocation(), GetActorLocation()) <= 40.f) { Fall(E); return; }
		if (Wall.bBlockingHit) { Fall(nullptr); return; } // 벽에 부딪힘
		if (Travelled >= 800.f) { State = EState::Idle; NextAuto = 5.f; bRoamSet = false; } // 돌진 거리 800cm(Q23 400cm → 12-15 사용자)
		break;
	}
	case EState::Dazed:
		if (!Body->IsPlaying() && Facing == FName(TEXT("jwa_drop"))) SetBody(TEXT("jwa_idle"), true);
		if (FVector::Dist2D(P->GetActorLocation(), GetActorLocation()) <= 50.f)
		{
			ClearDazedFx();
			O->NotifyPickedUp(GetActorLocation());
			State = EState::Cooldown; Timer = 4.f; // 주우면 4초 뒤 다시 돌진
		}
		break;
	}
}

UPaperFlipbook* UARRelicB_N179::BodyFlipbook(FName InKey) const
{
	const FString Path = FString::Printf(TEXT("/Game/Game/Art/Items/Relics/Active/N179/Body/FB_RelicBody_N179_%s.FB_RelicBody_N179_%s"), *InKey.ToString(), *InKey.ToString()); // plan.json bodies N179
	return LoadObject<UPaperFlipbook>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
}

void UARRelicB_N179::OnRegistered()
{
	AARPlayerCharacter* P = Player();
	UWorld* W = GetWorld();
	if (!P || !W) return;
	FActorSpawnParameters Params; Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn; Params.Owner = P;
	AARRelicWanderer* A = W->SpawnActor<AARRelicWanderer>(P->GetActorLocation() + FVector(0, 60, 0), FRotator::ZeroRotator, Params);
	if (A) { A->Setup(this); Wanderer = A; }
	if (UARRelicCombatHub* H = Hub()) H->OnRoomEntered.AddUniqueDynamic(this, &UARRelicB_N179::HandleRoomEntered);
}

void UARRelicB_N179::OnRemoved(EARItemRemovalReason R)
{
	if (UARRelicCombatHub* H = Hub()) H->OnRoomEntered.RemoveDynamic(this, &UARRelicB_N179::HandleRoomEntered);
	if (AARRelicWanderer* A = Wanderer.Get()) A->Destroy();
	Wanderer.Reset();
}

void UARRelicB_N179::HandleRoomEntered()
{
	if (AARRelicWanderer* A = Wanderer.Get()) A->ReturnToPlayer(); // 좌왕이 상태로 방을 나가면 우왕이로
}

void UARRelicB_N179::OnSkill(FARActionHandle H)
{
	if (AARRelicWanderer* A = Wanderer.Get()) A->DashNow();
	EndSkillAction(H);
}

void UARRelicB_N179::NotifyDashHit(AActor* Enemy)
{
	if (UARRelicCombatHub* H = Hub())
		H->ApplyRelicDamageScaled(Enemy, 1.f, EARRelicDamageScale::AttackPower, EARDamageAttribute::Physical, RelicId(), EARRelicDamageKind::Plain, true); // Q08: 소환물 피해는 적중 아님
	Play(TEXT("hit"), Enemy);
}

AARRelicFxPlayer* UARRelicB_N179::NotifyFell(AActor* InBody) { return Play(TEXT("dazed"), InBody); }
AARRelicFxPlayer* UARRelicB_N179::NotifyPickupReady(AActor* InBody) { return Play(TEXT("pickup"), InBody); }

void UARRelicB_N179::NotifyPickedUp(const FVector& At)
{
	if (UARRelicSupportSubsystem* S = Support()) S->GainShieldPercentTimed(15.f, 4.f, RelicId());
	// 1.0.3.1: 노란 고리(pickup)는 줍기 전에 좌왕이 발밑에 켜 두고, 주우면 끈다(예전엔 주운 뒤 여기서 틀었다)
	UARRelicRuleSubsystem* R = Rules();
	UARRelicCombatHub* H = Hub();
	if (!R || !H || !R->TryOncePerRoom(Key(TEXT("Reward")))) return; // 보상은 방마다 1회
	const float Roll = FMath::FRand();
	if (Roll < .2f) H->HealPlayerPercent(5.f, RelicId());
	else if (Roll < .4f) R->ChangeGold(15);
	else
	{
		H->RestorePlayerStamina(50.f, RelicId());
		if (AARPlayerCharacter* P = Player()) if (UARManaComponent* M = P->GetManaComponent()) M->Restore(25.f, Src(RelicId()));
	}
}
