#include "Relics/ARRelicCombatHub.h"
#include "Relics/ARRelicRules.h"

#include "EngineUtils.h"
#include "Acquisition/ARAcquisitionComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Foundation/Blueprint/ARCombatBlueprintLibrary.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Core/ARBodyCenter.h"
#include "Foundation/Combat/ARCombatSubsystem.h"
#include "Foundation/Interfaces/ARCombatTargetInterface.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Foundation/Items/ARLoadoutItemInstance.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Relics/ARRelicPresentation.h"
#include "Relics/ARRelicVfx.h"
#include "Relics/ARRelicFx.h"
#include "Relics/ARRelicSupport.h"
#include "Foundation/Components/ARStaggerComponent.h"
#include "Foundation/Blueprint/ARResourceBlueprintLibrary.h"
#include "Map/ARMapRuntimeComponent.h"
#include "NavigationSystem.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Foundation/Blueprint/ARCombatBlueprintLibrary.h"
#include "Components/CapsuleComponent.h"
#include "Foundation/Components/ARManaComponent.h"
#include "Foundation/Components/ARStaminaComponent.h"
#include "Foundation/Components/ARStaggerComponent.h"
#include "Foundation/Items/ARLoadoutItemInstance.h"
#include "UObject/UnrealType.h"
#include "Foundation/Components/ARStatsComponent.h"
#include "Foundation/Blueprint/ARStatsBlueprintLibrary.h"
#include "Presentation/ARHitFeedback.h"

namespace ARRelicHub
{
	// 시연 engine.js의 ease·lerp
	static double Ease(double K) { K = FMath::Clamp(K, 0.0, 1.0); return 1.0 - FMath::Pow(1.0 - K, 3.0); }
	static FVector2D Lerp(const FVector2D& A, const FVector2D& B, double K) { return A + (B - A) * K; }

	static const TCHAR* KindName(EARRelicDamageKind Kind)
	{
		switch (Kind)
		{
		case EARRelicDamageKind::Summon: return TEXT("Summon");
		case EARRelicDamageKind::Tick: return TEXT("Tick");
		case EARRelicDamageKind::Plain: return TEXT("Plain");
		default: return TEXT("Extra");
		}
	}

	/** 유물 피해 이름 "Relic.<유물 ID>.<종류>"를 풀어낸다. 유물 피해가 아니면 거짓 */
	static bool ParseDamageName(FName DamageName, FName& OutRelicId, FString& OutKind)
	{
		const FString Name = DamageName.ToString();
		if (!Name.StartsWith(TEXT("Relic."))) return false;
		FString Rest = Name.Mid(6), Id;
		if (!Rest.Split(TEXT("."), &Id, &OutKind, ESearchCase::CaseSensitive, ESearchDir::FromEnd)) { Id = Rest; OutKind.Reset(); }
		OutRelicId = FName(*Id);
		return true;
	}
}

// ---------------------------------------------------------------- 수명

bool UARRelicCombatHub::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return World && (World->WorldType == EWorldType::Game || World->WorldType == EWorldType::PIE);
}

void UARRelicCombatHub::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	if (UARCombatSubsystem* Combat = InWorld.GetSubsystem<UARCombatSubsystem>())
	{
		Combat->OnDamageHit.AddDynamic(this, &UARRelicCombatHub::HandleDamageHit);
		Combat->OnDamageReceived.AddDynamic(this, &UARRelicCombatHub::HandleDamageReceived);
		Combat->OnDamageEvaded.AddDynamic(this, &UARRelicCombatHub::HandleDamageEvaded);
		Combat->OnDamageBlocked.AddDynamic(this, &UARRelicCombatHub::HandleDamageBlocked);
		ModifyHandle = Combat->OnModifyDamageRequest.AddUObject(this, &UARRelicCombatHub::HandleModifyDamage);
		PreApplyHandle = Combat->OnPreApplyDamage.AddUObject(this, &UARRelicCombatHub::HandlePreApplyDamage);
	}
	CCHandle = UARCombatBlueprintLibrary::OnPreApplyCrowdControl.AddUObject(this, &UARRelicCombatHub::HandlePreCC);
}

void UARRelicCombatHub::Deinitialize()
{
	if (UWorld* World = GetWorld())
	{
		if (UARCombatSubsystem* Combat = World->GetSubsystem<UARCombatSubsystem>())
		{
			Combat->OnDamageHit.RemoveAll(this);
			Combat->OnModifyDamageRequest.Remove(ModifyHandle);
			Combat->OnPreApplyDamage.Remove(PreApplyHandle);
			UARCombatBlueprintLibrary::OnPreApplyCrowdControl.Remove(CCHandle);
			Combat->OnDamageReceived.RemoveAll(this);
			Combat->OnDamageEvaded.RemoveAll(this);
			Combat->OnDamageBlocked.RemoveAll(this);
		}
	}
	if (BoundHealth.IsValid())
	{
		BoundHealth->OnShieldBroken.RemoveAll(this);
		BoundHealth->OnHealthRestored.RemoveAll(this);
	}
	Super::Deinitialize();
}

TStatId UARRelicCombatHub::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UARRelicCombatHub, STATGROUP_Tickables);
}

double UARRelicCombatHub::Now() const
{
	const UWorld* World = GetWorld();
	return World && World->HasBegunPlay() ? World->GetTimeSeconds() : SimTime;
}

AARPlayerCharacter* UARRelicCombatHub::GetPlayer() const
{
	return Cast<AARPlayerCharacter>(UGameplayStatics::GetPlayerPawn(this, 0));
}

void UARRelicCombatHub::BindPlayer()
{
	AARPlayerCharacter* Player = GetPlayer();
	if (Player == BoundPlayer.Get()) return;
	if (BoundHealth.IsValid())
	{
		BoundHealth->OnShieldBroken.RemoveAll(this);
		BoundHealth->OnHealthRestored.RemoveAll(this);
	}
	if (BoundLoadout.IsValid()) { BoundLoadout->OnRegisteredSkillsChanged.RemoveAll(this); BoundLoadout->OnModifySkillCost.Remove(CostHandle); }
	if (BoundMana.IsValid()) BoundMana->OnResourceChanged.RemoveAll(this);
	if (BoundStamina.IsValid()) BoundStamina->OnResourceChanged.RemoveAll(this);
	BoundMana = Player ? Player->GetManaComponent() : nullptr;
	BoundStamina = Player ? Player->GetStaminaComponent() : nullptr;
	if (BoundMana.IsValid()) BoundMana->OnResourceChanged.AddDynamic(this, &UARRelicCombatHub::HandleManaChanged);
	if (BoundStamina.IsValid()) BoundStamina->OnResourceChanged.AddDynamic(this, &UARRelicCombatHub::HandleStaminaChanged);
	BoundPlayer = Player;
	BoundLoadout = Player ? Player->GetLoadoutComponent() : nullptr;
	if (BoundLoadout.IsValid()) { BoundLoadout->OnRegisteredSkillsChanged.AddDynamic(this, &UARRelicCombatHub::HandleSkillsChanged); CostHandle = BoundLoadout->OnModifySkillCost.AddUObject(this, &UARRelicCombatHub::HandleSkillCost); }
	SkillRemaining.Reset();
	BoundHealth = Player ? Player->FindComponentByClass<UARHealthComponent>() : nullptr;
	bWasRolling = false;
	if (BoundHealth.IsValid())
	{
		BoundHealth->OnShieldBroken.AddDynamic(this, &UARRelicCombatHub::HandleShieldBroken);
		BoundHealth->OnHealthRestored.AddDynamic(this, &UARRelicCombatHub::HandleHealthRestored);
	}
}

void UARRelicCombatHub::Tick(float DeltaTime)
{
	SimTime += DeltaTime;
	BindPlayer();
	// 구르기: 플레이어 BP 이벤트는 방송되지 않으므로 상태 변화로 감지한다
	if (AARPlayerCharacter* Player = BoundPlayer.Get())
	{
		const bool bRolling = Player->IsRolling();
		if (bRolling && !bWasRolling)
		{
			FVector Dir = Player->GetVelocity().GetSafeNormal2D();
			if (Dir.IsNearlyZero()) Dir = Player->GetActorForwardVector().GetSafeNormal2D();
			RollStartLoc = ARBody::Center(Player); RollDir = Dir;
			OnRollStarted.Broadcast(Dir);
		}
		else if (!bRolling && bWasRolling)
		{
			OnRollEnded.Broadcast();
		}
		bWasRolling = bRolling;
	}
	RefreshSetCounts();
	{
		const bool bS07 = GetSetCount(TEXT("S07")) >= 2;
		GroggyTakenMul = bS07 ? 1.5f : 1.f; GroggyTimeMul = bS07 ? 2.f : 1.f;
		Toggle(CritPrey, TEXT("S08_3"), GetSetCount(TEXT("S08")) >= 3);
	}
	UpdateGroggyWatch();
	// 쿨다운 흐름 배속(N026): 남은 쿨다운을 (배율 - 1) × dt만큼 더 줄임
	if (FlowUntil > Now() && FlowRate > 1.f && BoundLoadout.IsValid())
		for (const FARRegisteredSkillUIData& Sk : BoundLoadout->GetRegisteredSkillUIData())
			if (Sk.SkillId != TEXT("BasicAttack") && Sk.CooldownRemaining > 0) { float NewR = 0; BoundLoadout->ModifySkillCooldown(Sk.RegisteredHandle, -(FlowRate - 1.f) * DeltaTime, NewR); SkillRemaining.Add(Sk.RegisteredHandle.Id, NewR); }
	// 적 통과 끝
	if (bPassApplied && PassUntil <= Now())
	{
		if (AARPlayerCharacter* P = GetPlayer()) if (UCapsuleComponent* C = P->GetCapsuleComponent()) C->SetCollisionResponseToChannel(PassChannel, PassOld);
		bPassApplied = false;
	}
	if (!bRoomBound)
		for (TActorIterator<AActor> It(GetWorld()); It; ++It)
			if (UARMapRuntimeComponent* Map = It->FindComponentByClass<UARMapRuntimeComponent>())
			{
				Map->OnRoomEntered.AddDynamic(this, &UARRelicCombatHub::HandleRoomEntered);
				Map->OnRoomCleared.AddDynamic(this, &UARRelicCombatHub::HandleRoomCleared);
				bRoomBound = true;
				break;
			}
	const double T = Now();
	BoostAreas.RemoveAll([T](const FBoostArea& A) { return A.Until <= T; });
	for (int32 I = PendingFreezes.Num() - 1; I >= 0; --I)
	{
		if (PendingFreezes[I].At > T) continue;
		const FPendingFreeze F = PendingFreezes[I];
		PendingFreezes.RemoveAt(I);
		if (IsEnemy(F.Target.Get()) && !IsFrozen(F.Target.Get())) FreezeNow(F.Target.Get(), F.Seconds);
	}
	// 밀림(engine.js: x += vx*dt; vx *= 0.002^dt). 벽에 막히면 멈춤
	for (int32 I = Displaces.Num() - 1; I >= 0; --I)
	{
		FDisplace& D = Displaces[I];
		AActor* A = D.Target.Get();
		if (!IsEnemy(A) || D.V.Size() < 1.0) { Displaces.RemoveAt(I); continue; }
		const FVector2D Step = D.V * DeltaTime;
		FHitResult Hit;
		const FVector Delta(-Step.Y * UnitsPerPixel, Step.X * UnitsPerPixel, 0);
		A->AddActorWorldOffset(Delta, true, &Hit);
		// 캡슐이 처음부터 바닥 등에 닿아 있으면(시작 겹침) 막힘으로 보지 않고 옮긴다. 진짜 벽에 막히면 멈춤
		if (Hit.bBlockingHit && Hit.bStartPenetrating) { A->AddActorWorldOffset(Delta, false); Hit = FHitResult(); }
		D.V *= FMath::Pow(.002, (double)DeltaTime);
		if (Hit.bBlockingHit) D.V = FVector2D::ZeroVector;
	}
	AdvanceEnemyStates(DeltaTime, true);
	AdvancePlayerSide(DeltaTime);
}

// ---------------------------------------------------------------- 전투 허브

bool UARRelicCombatHub::IsEnemy(const AActor* Actor) const
{
	if (!IsValid(Actor)) return false;
	const IARCombatTargetInterface* Target = Cast<IARCombatTargetInterface>(Actor);
	return Target && Target->GetCombatTeam() == EARCombatTeam::Enemy && Target->CanBeCombatTarget();
}

FARRelicHitInfo UARRelicCombatHub::MakeHitInfo(const FARCombatDamageResult& Result) const
{
	FARRelicHitInfo Info;
	Info.Target = Result.HitContext.Target;
	Info.Location = Result.HitContext.bHasTargetSpatialSnapshot ? Result.HitContext.TargetLocationSnapshot
		: (IsValid(Info.Target) ? Info.Target->GetActorLocation() : FVector::ZeroVector);
	Info.Location += ARBody::Offset(Info.Target); // 0.10.0.1: 대상이 플레이어면 몸 중심(적은 0)
	Info.bCritical = Result.bCritical;
	Info.bKilled = Result.bKilledTarget;
	Info.Attribute = Result.HitContext.Attribute;
	Info.Result = Result;
	FString Kind;
	if (ARRelicHub::ParseDamageName(Result.HitContext.DamageNameSnapshot, Info.RelicId, Kind))
	{
		Info.bSummon = Kind == TEXT("Summon");
		Info.Depth = Kind == TEXT("Extra") ? 1 : 0;
	}
	else
	{
		Info.bWeapon = true;
	}
	return Info;
}

void UARRelicCombatHub::HandleDamageHit(AActor* Subject, const FARCombatDamageResult& Result)
{
	AARPlayerCharacter* Player = GetPlayer();
	if (!Player || Subject != Player || !Result.HitContext.Target) return;
	const IARCombatTargetInterface* Target = Cast<IARCombatTargetInterface>(Result.HitContext.Target.Get());
	if (!Target || Target->GetCombatTeam() != EARCombatTeam::Enemy) return;
	FARRelicHitInfo Info = MakeHitInfo(Result);
	Info.bWasCharged = IsCharged(Result.HitContext.Target.Get());
	if (Info.bWeapon) LastWeaponHitTime = Now();
	AActor* TargetActor = Result.HitContext.Target.Get();
	if (GetWeaponRelicOnHitScale(Result.HitContext.SourceSnapshot) > 0.0f)
	{
		// 구리 접지못: 적중으로 추가 그로기 피해를 주되 직접 그로기를 발생시키지 않는다.
		if (ChargedGroggyBonus > 0.f && Info.bWasCharged && Result.FinalGroggyDamage > 0 && !Result.bKilledTarget)
			if (UARStaggerComponent* Stagger = TargetActor->FindComponentByClass<UARStaggerComponent>())
				if (Stagger->GetCurrentGroggy() > 1.f)
					Stagger->ResetGroggyGauge(FMath::Max(1.f, Stagger->GetCurrentGroggy() - Result.FinalGroggyDamage * ChargedGroggyBonus));
		if (LeadTargets.Remove(TargetActor) > 0)
		{
			OnLeadHit.Broadcast(TargetActor, UARRelicVfxSubsystem::GetVisualCenter(TargetActor));
		}
		const bool bFrozenHit = Info.Depth == 0 && !Result.bKilledTarget && IsFrozen(TargetActor);
		if (bFrozenHit && bFrostCrackRule)
		{
			const int32 N = AddCrack(TargetActor);
			if (N >= 3) Shatter(TargetActor, CrackShatterMultiplier * N, FrostAttribute, TEXT("BaseFrost"));
		}
		OnPlayerHit.Broadcast(Info);
		if (bFrozenHit && !bFrostCrackRule && bAutoShatterOnHit && IsFrozen(TargetActor))
		{
			Shatter(TargetActor, ShatterMultiplier, FrostAttribute, TEXT("BaseFrost"));
		}
	}
	// 시연 순서: 적중 → 처치. 적중이 따라오는 피해의 처치는 여기서 보낸다
	if (Result.bKilledTarget)
	{
		const bool bWasPrey = Preys.Contains(TargetActor);
		Preys.Remove(TargetActor);
		if (bWasPrey) RecentlyDeadPreys.Add(TargetActor);
		WithOnHitDamageScale(1.0f, [&]() { OnPlayerKill.Broadcast(Info); });
		RecentlyDeadPreys.Reset();
		ForgetEnemy(TargetActor);
	}
}

float UARRelicCombatHub::GetWeaponRelicOnHitScale(const FARSourceInfo& Source)
{
	static const FName TorchNormal(TEXT("Excalibur.Torch"));
	static const FName MoonHalo(TEXT("MerlinStaff.MoonHalo"));
	static const FName StarSeeker(TEXT("MerlinStaff.StarSeeker"));
	if (Source.Category != EARModifierSourceCategory::Weapon) return 1.0f;
	if (Source.SourceId == TorchNormal || Source.SourceId == MoonHalo) return 0.0f;
	return Source.SourceId == StarSeeker ? 0.5f : 1.0f;
}

void UARRelicCombatHub::WithOnHitDamageScale(float Scale, TFunctionRef<void()> Callback)
{
	const TGuardValue<float> Scope(ActiveOnHitDamageScale, Scale);
	Callback();
}

void UARRelicCombatHub::ApplyOnHitDamageScale(FARCombatDamageRequest& Request) const
{
	if (ActiveOnHitDamageScale != 1.0f && Request.Source.Category == EARModifierSourceCategory::Relic)
	{
		Request.ExtraDamageMultiplier *= ActiveOnHitDamageScale;
	}
}

void UARRelicCombatHub::DispatchCombatHit(UARCombatSubsystem& Combat, AActor* Subject, const FARCombatDamageResult& Result)
{
	const float Scale = GetWeaponRelicOnHitScale(Result.HitContext.SourceSnapshot);
	if (Scale == 0.0f && Subject == GetPlayer())
	{
		// Legacy relic BPs subscribe directly. Weapon and presentation listeners,
		// including the relic hub's kill tracking, still receive this hit.
		FARCombatResultEventSignature NonRelicListeners = Combat.OnDamageHit;
		for (UObject* Listener : Combat.OnDamageHit.GetAllObjects())
		{
			const UARLoadoutItemInstance* Item = Cast<UARLoadoutItemInstance>(Listener);
			const UARItemDefinition* Definition = Item ? Item->GetItemDefinition() : nullptr;
			if (Definition && !Definition->IsConsumable() && Definition->GetItemKind() != EARLoadoutItemKind::Weapon)
			{
				NonRelicListeners.RemoveAll(Listener);
			}
		}
		NonRelicListeners.Broadcast(Subject, Result);
		return;
	}
	WithOnHitDamageScale(Scale > 0.0f ? Scale : 1.0f, [&]() { Combat.OnDamageHit.Broadcast(Subject, Result); });
}

void UARRelicCombatHub::HandleDamageReceived(AActor* Subject, const FARCombatDamageResult& Result)
{
	AARPlayerCharacter* Player = GetPlayer();
	if (!Player) return;
	if (Subject == Player)
	{
		LastPlayerHurt = Now();
		OnPlayerDamaged.Broadcast(Result);
		return;
	}
	// 적중 이벤트가 따라오지 않는 피해(지속 피해 등)의 처치
	if (Result.bKilledTarget && !Result.bOnHitEffectsTriggered && Result.HitContext.Attacker == Player)
	{
		AActor* TargetActor = Subject;
		const FARRelicHitInfo Info = MakeHitInfo(Result);
		const bool bWasPrey = Preys.Contains(TargetActor);
		Preys.Remove(TargetActor);
		if (bWasPrey) RecentlyDeadPreys.Add(TargetActor);
		OnPlayerKill.Broadcast(Info);
		RecentlyDeadPreys.Reset();
		ForgetEnemy(TargetActor);
	}
}

void UARRelicCombatHub::HandleDamageEvaded(AActor* Subject, const FARCombatDamageResult& Result)
{
	if (Subject && Subject == GetPlayer())
	{
		OnPlayerEvaded.Broadcast(Result);
		if (Result.HitContext.Delivery == EARDamageDelivery::Direct) OnPlayerDodged.Broadcast(Result);
	}
}

void UARRelicCombatHub::HandleDamageBlocked(AActor* Subject, const FARCombatDamageResult& Result)
{
	if (Subject && Subject == GetPlayer())
	{
		if (bSuppressBlockedDodge) { bSuppressBlockedDodge = false; return; }
		OnPlayerBlocked.Broadcast(Result);
		// 같은 이름 피해 간격으로 막힌 것은 피한 것이 아니다
		if (Result.HitContext.Delivery == EARDamageDelivery::Direct && Result.FailureReason != EARRequestResult::Cooldown) OnPlayerDodged.Broadcast(Result);
	}
}

void UARRelicCombatHub::HandleShieldBroken(AActor* Target, float PreviousShield, EARResourceChangeReason Reason)
{
	if (UWorld* W = GetWorld()) if (UARRelicVfxSubsystem* Vx = W->GetSubsystem<UARRelicVfxSubsystem>()) Vx->PlayRelicSound(TEXT("R14")); // 유물 효과음(2026-11-30)
	OnPlayerShieldBroken.Broadcast(PreviousShield);
}

void UARRelicCombatHub::HandleHealthRestored(AActor* Target, float Applied, const FARSourceInfo& Source, EARHealthRestoreCause Cause)
{
	if (Source.Category == EARModifierSourceCategory::Relic) TrackRelic(Source.SourceId, 1, Applied);
	if (Applied > 0.f && Cause != EARHealthRestoreCause::MaxHealthIncrease) OnPlayerHealed.Broadcast(Applied);
}

// ---------------------------------------------------------------- 유물 피해

FARCombatDamageResult UARRelicCombatHub::ApplyRelicDamage(AActor* Target, float Multiplier, EARDamageAttribute Attribute, FName RelicId, EARRelicDamageKind Kind, bool bCanCrit, bool bGuaranteedCritical)
{
	FARCombatDamageResult Empty;
	AARPlayerCharacter* Player = GetPlayer();
	UARCombatSubsystem* Combat = GetWorld() ? GetWorld()->GetSubsystem<UARCombatSubsystem>() : nullptr;
	if (!Player || !Combat || !IsEnemy(Target) || Multiplier <= 0.f) return Empty;
	const bool bTick = Kind == EARRelicDamageKind::Tick;
	const bool bNoHit = bTick || Kind == EARRelicDamageKind::Plain;
	FARCombatDamageRequest Request;
	Request.Attacker = Player;
	Request.Target = Target;
	Request.Delivery = EARDamageDelivery::Direct;
	Request.Attribute = Attribute;
	// 기존 유물 규칙(옛 생성기 power_amount)과 같이 공격력·주문력 중 큰 쪽에 배율을 곱한다(시연 POW 배수)
	const float Attack = UARStatsBlueprintLibrary::GetFinalStat(Player, EARStatType::AttackPower);
	const float Spell = UARStatsBlueprintLibrary::GetFinalStat(Player, EARStatType::SpellPower);
	// 0.10.0.7 5부: 계수 기준을 고른 피해(ApplyRelicDamageScaled)는 그 기준만 쓴다
	const EARRelicDamageScale UseScale = NextScale; NextScale = EARRelicDamageScale::Adaptive;
	if (UseScale == EARRelicDamageScale::AttackPower) Request.AttackPowerCoefficient = Multiplier;
	else if (UseScale == EARRelicDamageScale::SpellPower) Request.SpellPowerCoefficient = Multiplier;
	else if (Spell > Attack) Request.SpellPowerCoefficient = Multiplier; else Request.AttackPowerCoefficient = Multiplier;
	Request.bGuaranteedHit = true;
	Request.bApplyEvasion = false;
	Request.bCanCrit = !bNoHit && bCanCrit;
	Request.bGuaranteedCritical = Request.bCanCrit && bGuaranteedCritical;
	// 지속 피해는 적중이 아니다(시연: hit 옵션 없음, 그로기 0)
	Request.bApplyOnHitEffects = !bNoHit;
	Request.bApplyGroggyDamage = !bTick;
	Request.Source.Category = EARModifierSourceCategory::Relic;
	Request.Source.SourceId = RelicId;
	Request.DamageName = FName(*FString::Printf(TEXT("Relic.%s.%s"), *RelicId.ToString(), ARRelicHub::KindName(Kind)));
	Request.bIgnoreDamageNameInterval = true;
	Request.bIgnoreDefense = bNextIgnoreDefense; bNextIgnoreDefense = false;
	const FARCombatDamageResult Res = Combat->ApplyCombatDamage(Request); TrackRelic(RelicId, 0, Res.FinalDamage);
	return Res;
}

FARCombatDamageResult UARRelicCombatHub::ApplyRelicDamageScaled(AActor* Target, float Multiplier, EARRelicDamageScale Scale, EARDamageAttribute Attribute, FName RelicId, EARRelicDamageKind Kind, bool bCanCrit)
{
	NextScale = Scale;
	const FARCombatDamageResult R = ApplyRelicDamage(Target, Multiplier, Attribute, RelicId, Kind, bCanCrit);
	NextScale = EARRelicDamageScale::Adaptive;
	return R;
}

int32 UARRelicCombatHub::ApplyRelicAreaDamage(FVector Center, float RadiusPixels, float Multiplier, EARDamageAttribute Attribute, FName RelicId, const TArray<AActor*>& Exclude, EARRelicDamageKind Kind)
{
	int32 Count = 0;
	for (AActor* Enemy : GetEnemiesWithin(Center, RadiusPixels, Exclude))
	{
		ApplyRelicDamage(Enemy, Multiplier, Attribute, RelicId, Kind);
		++Count;
	}
	return Count;
}

// ---------------------------------------------------------------- 적 찾기

TArray<AActor*> UARRelicCombatHub::GetLivingEnemies() const
{
	TArray<AActor*> Out;
	if (UWorld* World = GetWorld())
	{
		for (TActorIterator<APawn> It(World); It; ++It)
		{
			if (IsEnemy(*It)) Out.Add(*It);
		}
	}
	return Out;
}

TArray<AActor*> UARRelicCombatHub::GetEnemiesWithin(FVector Center, float RadiusPixels, const TArray<AActor*>& Exclude) const
{
	TArray<AActor*> Out;
	const double R = RadiusPixels * UnitsPerPixel;
	for (AActor* Enemy : GetLivingEnemies())
	{
		if (!Exclude.Contains(Enemy) && FVector::Dist2D(UARRelicVfxSubsystem::GetVisualCenter(Enemy), Center) < R) Out.Add(Enemy);
	}
	return Out;
}

TArray<AActor*> UARRelicCombatHub::GetNearestEnemies(FVector From, int32 Count, float RangePixels, const TArray<AActor*>& Exclude) const
{
	TArray<AActor*> Out = GetEnemiesWithin(From, RangePixels > 0.f ? RangePixels : 1e9f, Exclude);
	Out.StableSort([&From](const AActor& A, const AActor& B) { return FVector::DistSquared2D(UARRelicVfxSubsystem::GetVisualCenter(&A), From) < FVector::DistSquared2D(UARRelicVfxSubsystem::GetVisualCenter(&B), From); });
	if (Count >= 0 && Out.Num() > Count) Out.SetNum(Count);
	return Out;
}

// ---------------------------------------------------------------- 적 기반 상태

FARRelicEnemyState UARRelicCombatHub::GetEnemyState(AActor* Target) const
{
	const FARRelicEnemyState* State = EnemyStates.Find(Target);
	return State ? *State : FARRelicEnemyState();
}

void UARRelicCombatHub::ForgetEnemy(AActor* Target)
{
	EnemyStates.Remove(Target);
}

EARRelicEmberResult UARRelicCombatHub::AddEmber(AActor* Target, int32 Amount, int32 MaxEmbers, float IgniteSeconds)
{
	if (!IsEnemy(Target) && !EnemyStates.Contains(Target)) return EARRelicEmberResult::None;
	// 시연 addEmber: 은그릇 범위면 2배, 기름 웅덩이 위면 또 2배
	Amount *= ElementBoost(Target);
	if (IsInEmberBoostArea(Target, 0)) Amount *= 2;
	FARRelicEnemyState& S = EnemyStates.FindOrAdd(Target);
	// 시연 addEmber: 불타는 중이면 불탐을 최소 3초로
	if (S.IgniteLeft > 0.f) { S.IgniteLeft = FMath::Max(S.IgniteLeft, IgniteSeconds); return EARRelicEmberResult::Refreshed; }
	S.Ember += Amount;
	if (S.Ember >= MaxEmbers)
	{
		S.IgniteLeft = IgniteSeconds; S.BurnTickLeft = 0.f; S.Ember = 0;
		OnIgnited.Broadcast(Target, Target ? Target->GetActorLocation() : FVector::ZeroVector);
		return EARRelicEmberResult::Ignited;
	}
	return EARRelicEmberResult::Added;
}

void UARRelicCombatHub::Ignite(AActor* Target, float IgniteSeconds)
{
	if (!IsEnemy(Target) && !EnemyStates.Contains(Target)) return;
	FARRelicEnemyState& S = EnemyStates.FindOrAdd(Target);
	S.Ember = 0; S.IgniteLeft = IgniteSeconds; S.BurnTickLeft = 0.f;
}

bool UARRelicCombatHub::IsIgnited(AActor* Target) const
{
	const FARRelicEnemyState* S = EnemyStates.Find(Target);
	return S && S->IgniteLeft > 0.f;
}

void UARRelicCombatHub::AddCharge(AActor* Target, float Seconds)
{
	if (!IsEnemy(Target) && !EnemyStates.Contains(Target)) return;
	FARRelicEnemyState& S = EnemyStates.FindOrAdd(Target);
	S.ChargeLeft = FMath::Max(S.ChargeLeft, Seconds * ElementBoost(Target));
}

bool UARRelicCombatHub::IsCharged(AActor* Target) const
{
	const FARRelicEnemyState* S = EnemyStates.Find(Target);
	return S && S->ChargeLeft > 0.f;
}

bool UARRelicCombatHub::AddChill(AActor* Target, int32 Amount, int32 Threshold, float FreezeSeconds)
{
	if (!IsEnemy(Target) && !EnemyStates.Contains(Target)) return false;
	FARRelicEnemyState& S = EnemyStates.FindOrAdd(Target);
	if (S.FrozenLeft > 0.f) return false;
	S.Chill += Amount * ElementBoost(Target);
	if (S.Chill < Threshold) return false;
	S.Chill = 0; S.Cracks = 0; S.FrozenLeft = FreezeSeconds; S.FrozenAt = Now();
	if (IsValid(Target) && GetWorld() && GetWorld()->HasBegunPlay())
	{
		bool bOk = false; EARRequestResult Fail; float Applied = 0.f;
		FARSourceInfo Source; Source.Category = EARModifierSourceCategory::Relic; Source.SourceId = TEXT("BaseFrost");
		S.FreezeStun = UARCombatBlueprintLibrary::ApplyCrowdControl(Target, EARCrowdControlType::Stun, FreezeSeconds, false, bOk, Fail, Applied, Source);
	}
	OnFrozen.Broadcast(Target, Target ? Target->GetActorLocation() : FVector::ZeroVector);
	return true;
}

void UARRelicCombatHub::FreezeNow(AActor* Target, float FreezeSeconds)
{
	if (!IsEnemy(Target) && !EnemyStates.Contains(Target)) return;
	FARRelicEnemyState& S = EnemyStates.FindOrAdd(Target);
	S.Chill = 0; S.Cracks = 0; S.FrozenLeft = FMath::Max(S.FrozenLeft, FreezeSeconds); S.FrozenAt = Now();
	if (IsValid(Target) && GetWorld() && GetWorld()->HasBegunPlay())
	{
		if (S.FreezeStun.IsValid()) UARCombatBlueprintLibrary::RemoveStatusEffect(Target, S.FreezeStun);
		bool bOk = false; EARRequestResult Fail; float Applied = 0.f;
		FARSourceInfo Source; Source.Category = EARModifierSourceCategory::Relic; Source.SourceId = TEXT("BaseFrost");
		S.FreezeStun = UARCombatBlueprintLibrary::ApplyCrowdControl(Target, EARCrowdControlType::Stun, S.FrozenLeft, false, bOk, Fail, Applied, Source);
	}
	OnChainFrozen.Broadcast(Target, Target ? Target->GetActorLocation() : FVector::ZeroVector);
}

bool UARRelicCombatHub::IsFrozen(AActor* Target) const
{
	const FARRelicEnemyState* S = EnemyStates.Find(Target);
	return S && S->FrozenLeft > 0.f;
}

int32 UARRelicCombatHub::AddCrack(AActor* Target)
{
	FARRelicEnemyState* S = EnemyStates.Find(Target);
	if (!S || S->FrozenLeft <= 0.f) return 0;
	const int32 N = ++S->Cracks;
	OnCracked.Broadcast(Target, Target ? Target->GetActorLocation() : FVector::ZeroVector);
	return N;
}

void UARRelicCombatHub::Shatter(AActor* Target, float Multiplier, EARDamageAttribute Attribute, FName RelicId)
{
	FARRelicEnemyState* S = EnemyStates.Find(Target);
	if (!S || !IsValid(Target)) return;
	// 시연 shatter: 빙결·기절을 풀고 피해, 그다음 깨짐 알림
	S->FrozenLeft = 0.f; S->Cracks = 0;
	const FARStatusEffectHandle Stun = S->FreezeStun;
	S->FreezeStun = FARStatusEffectHandle();
	if (Stun.IsValid()) UARCombatBlueprintLibrary::RemoveStatusEffect(Target, Stun);
	const FVector Location = Target->GetActorLocation();
	ApplyRelicDamage(Target, Multiplier, Attribute, RelicId, EARRelicDamageKind::Extra);
	OnShattered.Broadcast(Target, Location, Multiplier);
}

int32 UARRelicCombatHub::AddPoison(AActor* Target, int32 Amount, int32 MaxStacks)
{
	if (!IsEnemy(Target) && !EnemyStates.Contains(Target)) return 0;
	FARRelicEnemyState& S = EnemyStates.FindOrAdd(Target);
	const int32 Before = S.Poison;
	S.Poison = FMath::Min(MaxStacks, S.Poison + Amount * ElementBoost(Target));
	const int32 Now_ = S.Poison;
	if (Now_ > Before) OnPoisonChanged.Broadcast(Target, Target ? UARRelicVfxSubsystem::GetVisualCenter(Target) : FVector::ZeroVector, Now_);
	return Now_;
}

int32 UARRelicCombatHub::AddPoisonTimed(AActor* Target, int32 Amount, int32 MaxStacks, float ExpireSeconds)
{
	const int32 Before = EnemyStates.Contains(Target) ? EnemyStates[Target].Poison : 0;
	const int32 After = AddPoison(Target, Amount, MaxStacks);
	if (ExpireSeconds > 0.f) if (FARRelicEnemyState* S = EnemyStates.Find(Target))
	{
		S->TimedPoison = FMath::Min(S->Poison, S->TimedPoison + FMath::Max(0, After - Before));
		S->TimedPoisonLeft = ExpireSeconds;
	}
	return After;
}

void UARRelicCombatHub::ClearPoison(AActor* Target)
{
	if (FARRelicEnemyState* S = EnemyStates.Find(Target)) { S->Poison = 0; S->TimedPoison = 0; S->TimedPoisonLeft = 0.f; }
}

void UARRelicCombatHub::AdvanceEnemyStates(float DeltaTime, bool bApplyEffects)
{
	const double T = Now();
	const bool bPoisonTick = T >= NextPoisonTick;
	if (bPoisonTick) NextPoisonTick = T + 1.0;
	// 피해 처리 중 상태가 지워질 수 있어 대상 목록을 먼저 복사한다
	TArray<TWeakObjectPtr<AActor>> Keys;
	EnemyStates.GetKeys(Keys);
	for (const TWeakObjectPtr<AActor>& Key : Keys)
	{
		AActor* Target = Key.Get();
		if (bApplyEffects && !IsEnemy(Target)) { EnemyStates.Remove(Key); continue; }
		FARRelicEnemyState* S = EnemyStates.Find(Key);
		if (!S) continue;
		bool bBurn = false, bThaw = false;
		int32 ThawCracks = 0;
		// 시연 N001.tick
		if (S->IgniteLeft > 0.f)
		{
			S->IgniteLeft -= DeltaTime; S->BurnTickLeft -= DeltaTime;
			if (S->BurnTickLeft <= 0.f) { S->BurnTickLeft = 1.f; bBurn = true; }
		}
		// 시연 N007.tick
		if (S->ChargeLeft > 0.f) S->ChargeLeft -= DeltaTime;
		if (S->FrozenLeft > 0.f)
		{
			S->FrozenLeft -= DeltaTime;
			if (S->FrozenLeft <= 0.f) { S->FrozenLeft = 0.f; ThawCracks = S->Cracks; S->Cracks = 0; S->FreezeStun = FARStatusEffectHandle(); bThaw = true; }
		}
		// 0.10.0.7 5부 후속: 시간이 정해진 독은 끝나면 그 스택만 빠진다(N015 10초)
		if (S->TimedPoisonLeft > 0.f)
		{
			S->TimedPoisonLeft -= DeltaTime;
			if (S->TimedPoisonLeft <= 0.f) { S->Poison = FMath::Max(0, S->Poison - S->TimedPoison); S->TimedPoison = 0; S->TimedPoisonLeft = 0.f; }
		}
		const int32 Poison = S->Poison;
		if (!bApplyEffects) continue;
		// 아래 호출은 상태를 지울 수 있으므로 S를 더 쓰지 않는다
		if (bThaw)
		{
			// 서리 강화안: 금이 있는 채로 빙결이 끝나면 금마다 60%로 깨짐(깨기는 빙결 상태가 필요해 잠깐 되살려 부른다)
			if (bFrostCrackRule && ThawCracks > 0 && IsEnemy(Target))
			{
				if (FARRelicEnemyState* St = EnemyStates.Find(Key)) St->FrozenLeft = KINDA_SMALL_NUMBER;
				Shatter(Target, CrackShatterMultiplier * ThawCracks, FrostAttribute, TEXT("BaseFrost"));
			}
			else OnThawed.Broadcast(Target, Target->GetActorLocation());
		}
		if (bBurn && IsEnemy(Target)) ApplyRelicDamage(Target, BurnTickMultiplier, EARDamageAttribute::Fire, TEXT("BaseFire"), EARRelicDamageKind::Tick);
		// 시연 B_POISON: 1초마다 스택당 배율
		if (bPoisonTick && Poison > 0 && IsEnemy(Target)) ApplyRelicDamage(Target, PoisonTickPerStack * Poison, PoisonAttribute, TEXT("BasePoison"), EARRelicDamageKind::Tick);
	}
}

// ---------------------------------------------------------------- 사냥감

bool UARRelicCombatHub::MarkPrey(AActor* Target, int32 Cap)
{
	if (!IsEnemy(Target)) return false;
	Preys.RemoveAll([this](const TWeakObjectPtr<AActor>& P) { return !IsEnemy(P.Get()); });
	if (Preys.Contains(Target)) return false;
	if (Preys.Num() >= FMath::Max(1, Cap)) Preys.RemoveAt(0);
	Preys.Add(Target);
	OnPreyMarked.Broadcast(Target, Target->GetActorLocation());
	return true;
}

bool UARRelicCombatHub::IsPrey(AActor* Target) const
{
	return Target && Preys.Contains(Target) && IsEnemy(Target);
}

bool UARRelicCombatHub::WasPrey(AActor* Target) const
{
	return Target && (Preys.Contains(Target) || RecentlyDeadPreys.Contains(Target));
}

TArray<AActor*> UARRelicCombatHub::GetPreys() const
{
	TArray<AActor*> Out;
	for (const TWeakObjectPtr<AActor>& P : Preys) if (IsEnemy(P.Get())) Out.Add(P.Get());
	return Out;
}

// ---------------------------------------------------------------- 혼불·음표(시연 px 좌표에서 계산)

FVector2D UARRelicCombatHub::PlayerDemo() const
{
	const AARPlayerCharacter* Player = GetPlayer();
	return Player ? WorldToDemo(ARBody::Center(Player)) : FallbackPlayerDemo;
}

FVector UARRelicCombatHub::DemoToWorld(const FVector2D& Demo) const
{
	const AARPlayerCharacter* Player = GetPlayer();
	return FVector(-Demo.Y * UnitsPerPixel, Demo.X * UnitsPerPixel, Player ? Player->GetActorLocation().Z : 0.0);
}

FVector2D UARRelicCombatHub::WispHome(int32 Index) const
{
	// 시연 wHome
	const FVector2D P = PlayerDemo();
	const int32 N = FMath::Max(1, Wisps.Num());
	const double A = Now() * 1.5 + (double)Index / N * PI * 2.0;
	const double R = 22.0 + (Wisps.Num() >= 4 ? 5.0 : 0.0);
	return FVector2D(P.X + FMath::Cos(A) * R, P.Y - 4.0 + FMath::Sin(A) * R * .45);
}

bool UARRelicCombatHub::AddWisp(FVector Location, int32 Cap, float LifeSeconds)
{
	if (Wisps.Num() >= Cap) return false;
	FARRelicWisp W;
	W.Id = NextWispId++;
	W.Pos = W.Start = WorldToDemo(Location);
	W.State = EARRelicWispState::Join;
	W.LifeLeft = LifeSeconds;
	W.WorldLocation = DemoToWorld(W.Pos);
	Wisps.Add(W);
	return true;
}

bool UARRelicCombatHub::ConsumeWisp(FVector& Location)
{
	if (!Wisps.Num()) return false;
	Location = DemoToWorld(Wisps.Last().Pos);
	Wisps.Pop();
	return true;
}

TArray<FVector> UARRelicCombatHub::LaunchOrbitingWisps(bool bPierce)
{
	// 시연 N030: 적을 플레이어에서 가까운 순으로, 공전 중 혼불에 차례로 배정
	TArray<FVector> Launched;
	const FVector2D P = PlayerDemo();
	TArray<AActor*> Targets = GetLivingEnemies();
	Targets.StableSort([&P](const AActor& A, const AActor& B) { return FVector2D::DistSquared(WorldToDemo(UARRelicVfxSubsystem::GetVisualCenter(&A)), P) < FVector2D::DistSquared(WorldToDemo(UARRelicVfxSubsystem::GetVisualCenter(&B)), P); });
	if (!Targets.Num()) return Launched;
	int32 K = 0;
	for (FARRelicWisp& W : Wisps)
	{
		if (W.State != EARRelicWispState::Orbit) continue;
		AActor* Target = Targets[K++ % Targets.Num()];
		W.State = EARRelicWispState::Fly; W.Target = Target; W.TargetPos = WorldToDemo(UARRelicVfxSubsystem::GetVisualCenter(Target));
		W.HitActors.Reset(); W.T = 0.f; W.bPierce = bPierce;
		Launched.Add(DemoToWorld(W.Pos));
	}
	return Launched;
}

void UARRelicCombatHub::AdvanceWisps(float DeltaTime)
{
	const double Dt = DeltaTime;
	TArray<AActor*> Living;
	bool bLivingReady = false;
	for (int32 I = 0; I < Wisps.Num(); ++I)
	{
		FARRelicWisp& W = Wisps[I];
		W.T += DeltaTime;
		W.Trail.Add(W.Pos);
		if (W.Trail.Num() > (W.State == EARRelicWispState::Orbit ? 0 : 8)) W.Trail.RemoveAt(0);
		switch (W.State)
		{
		case EARRelicWispState::Join:
		{
			const FVector2D H = WispHome(I); const double K = ARRelicHub::Ease(W.T / .6);
			W.Pos = ARRelicHub::Lerp(W.Start, H, K); W.Pos.Y -= FMath::Sin(K * PI) * 14.0;
			if (W.T >= .6f) W.State = EARRelicWispState::Orbit;
			break;
		}
		case EARRelicWispState::Orbit:
		{
			const FVector2D H = WispHome(I);
			W.Pos += (H - W.Pos) * FMath::Min(1.0, Dt * 10.0);
			break;
		}
		case EARRelicWispState::Fly:
		case EARRelicWispState::Over:
		{
			AActor* Tg = W.State == EARRelicWispState::Fly && IsEnemy(W.Target.Get()) ? W.Target.Get() : nullptr;
			FVector2D To = W.TargetPos;
			if (Tg) { To = WorldToDemo(UARRelicVfxSubsystem::GetVisualCenter(Tg)); To.Y -= 8.0; }
			const FVector2D D = To - W.Pos; const double L = D.Size();
			if (W.bPierce)
			{
				if (!bLivingReady) { Living = GetLivingEnemies(); bLivingReady = true; }
				const FVector2D Probe(W.Pos.X, W.Pos.Y + 8.0);
				for (AActor* E : Living)
				{
					if (!W.HitActors.Contains(E) && IsEnemy(E) && FVector2D::Distance(WorldToDemo(UARRelicVfxSubsystem::GetVisualCenter(E)), Probe) < 12.0)
					{
						W.HitActors.Add(E);
						OnWispPassed.Broadcast(W.Id, E, DemoToWorld(W.Pos));
					}
				}
			}
			FARRelicWisp& Wr = Wisps[I]; // 이벤트 안에서 배열이 늘었을 수 있다
			if (L < 6.0)
			{
				if (Wr.State == EARRelicWispState::Fly && Tg)
				{
					// 이미 관통으로 맞은 대상이면 대상 없이(연출만) 보낸다
					const bool bFresh = !Wr.HitActors.Contains(Tg);
					const int32 Id = Wr.Id; const FVector Loc = DemoToWorld(Wr.Pos);
					OnWispArrived.Broadcast(Id, bFresh ? Tg : nullptr, Loc);
				}
				FARRelicWisp& Wa = Wisps[I];
				if (Wa.State == EARRelicWispState::Fly && Wa.bPierce) { Wa.TargetPos = Wa.Pos + D / FMath::Max(L, 1e-6) * 30.0; Wa.State = EARRelicWispState::Over; }
				else Wa.State = EARRelicWispState::Back;
			}
			else
			{
				Wr.Pos += D / L * 260.0 * Dt;
			}
			break;
		}
		case EARRelicWispState::Back:
		{
			const FVector2D H = WispHome(I); const FVector2D D = H - W.Pos; const double L = D.Size();
			if (L < 5.0) W.State = EARRelicWispState::Orbit; else W.Pos += D / L * 220.0 * Dt;
			break;
		}
		}
		if (Wisps.IsValidIndex(I)) Wisps[I].WorldLocation = DemoToWorld(Wisps[I].Pos);
	}
	for (int32 I = Wisps.Num() - 1; I >= 0; --I)
	{
		if (Wisps[I].LifeLeft > 0.f && (Wisps[I].LifeLeft -= DeltaTime) <= 0.f) Wisps.RemoveAt(I);
	}
}

int32 UARRelicCombatHub::AddNotes(int32 Amount, int32 Cap)
{
	const FVector2D P = PlayerDemo();
	for (int32 K = 0; K < Amount; ++K) if (Notes.Num() < Cap) Notes.Add(FVector2D(P.X, P.Y - 20.0));
	return Notes.Num();
}

TArray<FVector> UARRelicCombatHub::ConsumeNotes()
{
	TArray<FVector> Out;
	for (const FVector2D& N : Notes) Out.Add(DemoToWorld(N));
	Notes.Reset();
	return Out;
}

void UARRelicCombatHub::AdvancePlayerSide(float DeltaTime)
{
	AdvanceWisps(DeltaTime);
	// 시연 N033.tick: 무기 적중이 끊기면 0.5초마다 하나씩 흩어짐(성가 3세트면 4초 유지)
	const double T = Now();
	NoteHoldSeconds = GetSetCount(TEXT("S11")) >= 3 ? 4.f : 2.f;
	if (T - LastWeaponHitTime > NoteHoldSeconds && Notes.Num() && T >= NextNoteFade)
	{
		NextNoteFade = T + .5;
		const FVector Loc = DemoToWorld(Notes.Last());
		Notes.Pop();
		OnNoteFaded.Broadcast(Loc);
	}
	const FVector2D P = PlayerDemo();
	const int32 N = Notes.Num();
	for (int32 I = 0; I < N; ++I)
	{
		const double A = T * 2.0 + (double)I / N * 6.28;
		const FVector2D H(P.X + FMath::Cos(A) * 20.0, P.Y - 8.0 + FMath::Sin(A) * 9.0);
		Notes[I] += (H - Notes[I]) * FMath::Min(1.0, (double)DeltaTime * 8.0);
	}
}

// ---------------------------------------------------------------- 4단계 공용 장치

FVector2D UARRelicCombatHub::EnemyDemo(const AActor* A) const
{
	return WorldToDemo(UARRelicVfxSubsystem::GetVisualCenter(A));
}

FVector UARRelicCombatHub::OffsetByPixels(FVector Location, float DX, float DY)
{
	return Location + FVector(-DY * UnitsPerPixel, DX * UnitsPerPixel, 0);
}

int32 UARRelicCombatHub::AddEmberInArea(FVector Center, float RadiusPixels, int32 Amount, int32 MaxEmbers, AActor* Exclude)
{
	TArray<AActor*> Ex; if (Exclude) Ex.Add(Exclude);
	const TArray<AActor*> Targets = GetEnemiesWithin(Center, RadiusPixels, Ex);
	for (AActor* O : Targets) AddEmber(O, Amount, MaxEmbers, 3.f);
	return Targets.Num();
}

int32 UARRelicCombatHub::AddChillInArea(FVector Center, float RadiusPixels, int32 Amount, int32 Threshold, float FreezeSeconds, AActor* Exclude)
{
	TArray<AActor*> Ex; if (Exclude) Ex.Add(Exclude);
	const TArray<AActor*> Targets = GetEnemiesWithin(Center, RadiusPixels, Ex);
	for (AActor* O : Targets) AddChill(O, Amount, Threshold, FreezeSeconds);
	return Targets.Num();
}

int32 UARRelicCombatHub::AddEmberBoostArea(FVector Center, float RadiusPixels, float Seconds)
{
	FBoostArea A{ NextBoostId++, WorldToDemo(Center), RadiusPixels, Now() + Seconds };
	BoostAreas.Add(A);
	return A.Id;
}

void UARRelicCombatHub::RemoveEmberBoostArea(int32 AreaId)
{
	BoostAreas.RemoveAll([AreaId](const FBoostArea& A) { return A.Id == AreaId; });
}

bool UARRelicCombatHub::IsInEmberBoostArea(AActor* Target, int32 AreaId) const
{
	if (!IsValid(Target)) return false;
	const FVector2D P = EnemyDemo(Target); const double T = Now();
	for (const FBoostArea& A : BoostAreas)
		if (!A.bAllElements && (AreaId == 0 || A.Id == AreaId) && A.Until > T && FVector2D::Distance(P, A.P) < A.R) return true;
	return false;
}

int32 UARRelicCombatHub::ElementBoost(const AActor* Target) const
{
	return IsInElementBoostArea(const_cast<AActor*>(Target), 0) ? 2 : 1;
}

bool UARRelicCombatHub::IsInElementBoostArea(AActor* Target, int32 AreaId) const
{
	if (!Target || Target->HasAnyFlags(RF_BeginDestroyed | RF_FinishDestroyed)) return false;
	const FVector2D P = EnemyDemo(Target); const double T = Now();
	for (const FBoostArea& A : BoostAreas)
		if (A.bAllElements && (AreaId == 0 || A.Id == AreaId) && A.Until > T && (A.R <= 0 || FVector2D::Distance(P, A.P) < A.R)) return true;
	return false;
}

int32 UARRelicCombatHub::AddElementBoostArea(FVector Center, float RadiusPixels, float Seconds)
{
	FBoostArea A{ NextBoostId++, WorldToDemo(Center), RadiusPixels, Seconds > 0 ? Now() + Seconds : 1e18, true };
	BoostAreas.Add(A);
	return A.Id;
}

void UARRelicCombatHub::SetBoostAreaRadius(int32 AreaId, float RadiusPixels)
{
	for (FBoostArea& A : BoostAreas) if (A.Id == AreaId) A.R = RadiusPixels;
}

int32 UARRelicCombatHub::AddPoisonInArea(FVector Center, float RadiusPixels, int32 Amount, int32 MaxStacks, AActor* Exclude, float ExpireSeconds)
{
	TArray<AActor*> Ex; if (Exclude) Ex.Add(Exclude);
	const TArray<AActor*> Targets = GetEnemiesWithin(Center, RadiusPixels, Ex);
	for (AActor* O : Targets) AddPoisonTimed(O, Amount, MaxStacks, ExpireSeconds);
	return Targets.Num();
}

void UARRelicCombatHub::MarkTarget(FName Key, AActor* Target, float Seconds)
{
	if (Target) Marks.FindOrAdd(Key).Add(Target, Now() + Seconds);
}

bool UARRelicCombatHub::IsTargetMarked(FName Key, AActor* Target) const
{
	const TMap<TWeakObjectPtr<AActor>, double>* M = Marks.Find(Key);
	const double* Until = M && Target ? M->Find(Target) : nullptr;
	return Until && *Until > Now();
}

TArray<AActor*> UARRelicCombatHub::GetMarkedTargets(FName Key) const
{
	TArray<AActor*> Out;
	if (const TMap<TWeakObjectPtr<AActor>, double>* M = Marks.Find(Key))
		for (const auto& P : *M) if (P.Value > Now() && IsEnemy(P.Key.Get())) Out.Add(P.Key.Get());
	return Out;
}

bool UARRelicCombatHub::GetEmberBoostAreaCenter(int32 AreaId, FVector& Center) const
{
	for (const FBoostArea& A : BoostAreas) if (A.Id == AreaId) { Center = DemoToWorld(A.P); return true; }
	return false;
}

void UARRelicCombatHub::DoubleElementStates(AActor* Target, int32 MaxEmbers)
{
	FARRelicEnemyState* S = EnemyStates.Find(Target);
	// 시연 N115: if (ign > 0) ign *= 2; else if (emb) addEmber(emb); else addEmber(1); if (charge > 0) charge(o, 10)
	if (S && S->IgniteLeft > 0.f) S->IgniteLeft *= 2.f;
	else if (S && S->Ember > 0) AddEmber(Target, S->Ember, MaxEmbers, 3.f);
	else AddEmber(Target, 1, MaxEmbers, 3.f);
	if (const FARRelicEnemyState* S2 = EnemyStates.Find(Target); S2 && S2->ChargeLeft > 0.f) AddCharge(Target, 10.f);
}

void UARRelicCombatHub::ChainFreezeAround(FVector Center, float RadiusPixels, AActor* Exclude, float CooldownSeconds, float FreezeSeconds)
{
	const FVector2D C = WorldToDemo(Center); const double T = Now();
	TArray<AActor*> Ex; if (Exclude) Ex.Add(Exclude);
	for (AActor* O : GetEnemiesWithin(Center, RadiusPixels, Ex))
	{
		if (IsFrozen(O) || !TryTargetCooldown(TEXT("S02.ChainFreeze"), O, CooldownSeconds)) continue;
		const double D = FVector2D::Distance(EnemyDemo(O), C);
		PendingFreezes.Add({ O, T + .04 + D / RadiusPixels * .1, FreezeSeconds });
	}
}

bool UARRelicCombatHub::TryCooldown(FName Key, float Seconds)
{
	const double T = Now();
	double& Next = Cooldowns.FindOrAdd(Key, -1e9);
	if (Next > T) return false;
	Next = T + Seconds;
	return true;
}

bool UARRelicCombatHub::TryTargetCooldown(FName Key, AActor* Target, float Seconds)
{
	if (!Target) return false;
	const double T = Now();
	double& Next = TargetCooldowns.FindOrAdd(Key).FindOrAdd(Target, -1e9);
	if (Next > T) return false;
	Next = T + Seconds;
	return true;
}

void UARRelicCombatHub::StartTimerKey(FName Key, float Seconds)
{
	Cooldowns.Add(Key, Now() + Seconds);
}

bool UARRelicCombatHub::IsTimerKeyActive(FName Key) const
{
	const double* Next = Cooldowns.Find(Key);
	return Next && *Next > Now();
}

void UARRelicCombatHub::RefreshSetCounts()
{
	TMap<FName, int32> Counts;
	if (const AARPlayerCharacter* Player = GetPlayer())
	{
		if (const UARLoadoutComponent* Loadout = Player->FindComponentByClass<UARLoadoutComponent>())
		{
			for (const TArray<UARLoadoutItemInstance*>* List : { &Loadout->GetPassiveRelics(), &Loadout->GetActiveRelics() })
				for (const UARLoadoutItemInstance* Item : *List)
				{
					if (!IsValid(Item) || !Item->IsRegistered()) continue;
					// 0.10.0.7 S11: 한 유물이 여러 세트에 속할 수 있다(N148 [갑옷][골드])
					for (const FName& SetId : UARRelicPresentationLibrary::GetRelicSetIds(Item->GetItemDefinition())) Counts.FindOrAdd(SetId)++;
				}
		}
	}
	TSet<FName> Keys;
	for (const auto& P : Counts) Keys.Add(P.Key);
	for (const auto& P : SetCounts) Keys.Add(P.Key);
	const TMap<FName, int32> Old = SetCounts;
	SetCounts = Counts;
	for (const FName& K : Keys)
	{
		const int32 New = Counts.FindRef(K);
		if (Old.FindRef(K) != New) OnSetCountChanged.Broadcast(K, New);
	}
}

int32 UARRelicCombatHub::GetSetCount(FName SetId) const
{
	return SetCounts.FindRef(SetId);
}

bool UARRelicCombatHub::IsSetEffectOwner(const UObject* Instance, FName SetId, int32 Stage) const
{
	const UARLoadoutItemInstance* Me = Cast<UARLoadoutItemInstance>(Instance);
	if (!Me || !Me->IsRegistered() || GetSetCount(SetId) < Stage) return false;
	// 0.10.0.7 5부: DA_RelicPresentation에서 지운 단계(독초 3·사냥 4·순환 4)는 복제로 개수가 넘쳐도 돌지 않는다
	if (const UARRelicPresentationSettings* Settings = UARRelicPresentationLibrary::GetSettings())
		if (const FARRelicSetInfo* Set = Settings->FindSet(SetId))
			if (!Set->Stages.ContainsByPredicate([Stage](const FARRelicSetStage& S) { return S.Count == Stage; })) return false;
	const AARPlayerCharacter* Player = GetPlayer();
	const UARLoadoutComponent* Loadout = Player ? Player->FindComponentByClass<UARLoadoutComponent>() : nullptr;
	if (!Loadout) return false;
	const UARLoadoutItemInstance* First = nullptr;
	FString FirstName;
	for (const TArray<UARLoadoutItemInstance*>* List : { &Loadout->GetPassiveRelics(), &Loadout->GetActiveRelics() })
		for (const UARLoadoutItemInstance* Item : *List)
		{
			if (!IsValid(Item) || !Item->IsRegistered() || !UARRelicPresentationLibrary::IsRelicInSet(Item->GetItemDefinition(), SetId)) continue;
			const FString Name = GetNameSafe(Item->GetItemDefinition());
			if (!First || Name < FirstName) { First = Item; FirstName = Name; }
		}
	return First == Me;
}

TArray<AActor*> UARRelicCombatHub::GetEnemiesInCone(FVector Origin, FVector Direction, float RangePixels, float HalfAngle) const
{
	TArray<AActor*> Out;
	const FVector2D P = WorldToDemo(Origin);
	const double Ang = FMath::Atan2(-Direction.X, Direction.Y);
	for (AActor* E : GetLivingEnemies())
	{
		const FVector2D EP = EnemyDemo(E);
		if (FVector2D::Distance(EP, P) > RangePixels) continue;
		double Da = FMath::Abs(FMath::Atan2(EP.Y - P.Y, EP.X - P.X) - Ang);
		if (Da > PI) Da = PI * 2 - Da;
		if (Da < HalfAngle) Out.Add(E);
	}
	return Out;
}

FVector UARRelicCombatHub::GetPlayerFacing() const
{
	const AARPlayerCharacter* Player = GetPlayer();
	if (!Player) return FVector(1, 0, 0);
	const FVector V = Player->GetVelocity().GetSafeNormal2D();
	return V.IsNearlyZero() ? Player->GetActorForwardVector().GetSafeNormal2D() : V;
}

AActor* UARRelicCombatHub::GetNearestEnemy(FVector From, float RangePixels, AActor* Exclude) const
{
	TArray<AActor*> Ex; if (Exclude) Ex.Add(Exclude);
	const TArray<AActor*> Out = GetNearestEnemies(From, 1, RangePixels, Ex);
	return Out.Num() ? Out[0] : nullptr;
}

int32 UARRelicCombatHub::ApplyRelicAreaDamageExcept(FVector Center, float RadiusPixels, float Multiplier, EARDamageAttribute Attribute, FName RelicId, AActor* Exclude, EARRelicDamageKind Kind)
{
	TArray<AActor*> Ex; if (Exclude) Ex.Add(Exclude);
	return ApplyRelicAreaDamage(Center, RadiusPixels, Multiplier, Attribute, RelicId, Ex, Kind);
}

// ---------------------------------------------------------------- 5단계 번개 묶음

TArray<AActor*> UARRelicCombatHub::GetEnemiesOnLine(FVector Origin, FVector Direction, float LengthPixels, float WidthPixels) const
{
	// engine.js onLine: px = e.x - x, py = e.y - 6 - y; al = px*c + py*s; off = |px*s - py*c|; al > -6 && al < len && off < w
	TArray<AActor*> Out;
	const FVector2D O = WorldToDemo(Origin);
	const double Ang = FMath::Atan2(-Direction.X, Direction.Y), C = FMath::Cos(Ang), S = FMath::Sin(Ang);
	for (AActor* E : GetLivingEnemies())
	{
		const FVector2D P = EnemyDemo(E);
		const double PX = P.X - O.X, PY = P.Y - 6 - O.Y, Al = PX * C + PY * S, Off = FMath::Abs(PX * S - PY * C);
		if (Al > -6 && Al < LengthPixels && Off < WidthPixels) Out.Add(E);
	}
	return Out;
}

TArray<AActor*> UARRelicCombatHub::GetChargedEnemies() const
{
	TArray<AActor*> Out;
	for (AActor* E : GetLivingEnemies()) if (IsCharged(E)) Out.Add(E);
	return Out;
}

void UARRelicCombatHub::PullEnemy(AActor* Target, FVector Toward, float DistancePixels)
{
	if (!IsEnemy(Target)) return;
	const FVector2D E = EnemyDemo(Target), To = WorldToDemo(Toward);
	const double A = FMath::Atan2(To.Y - E.Y, To.X - E.X), L = FMath::Min((double)DistancePixels, FMath::Max(0.0, FVector2D::Distance(E, To) - 12));
	FDisplace* D = Displaces.FindByPredicate([Target](const FDisplace& X) { return X.Target == Target; });
	if (!D) { Displaces.Add({ Target, FVector2D::ZeroVector }); D = &Displaces.Last(); }
	D->V += FVector2D(FMath::Cos(A), FMath::Sin(A)) * L * 7;
}

void UARRelicCombatHub::KnockEnemy(AActor* Target, FVector From, float DistancePixels)
{
	if (!IsEnemy(Target)) return;
	const FVector2D E = EnemyDemo(Target), F = WorldToDemo(From);
	const double A = FMath::Atan2(E.Y - F.Y, E.X - F.X);
	FDisplace* D = Displaces.FindByPredicate([Target](const FDisplace& X) { return X.Target == Target; });
	if (!D) { Displaces.Add({ Target, FVector2D::ZeroVector }); D = &Displaces.Last(); }
	D->V += FVector2D(FMath::Cos(A), FMath::Sin(A)) * DistancePixels * 7;
}

void UARRelicCombatHub::ExtendTimerKey(FName Key, float Seconds)
{
	if (double* Next = Cooldowns.Find(Key)) if (*Next > Now()) *Next += Seconds;
}

float UARRelicCombatHub::GetTimerKeyRemaining(FName Key) const
{
	const double* Next = Cooldowns.Find(Key);
	return Next ? (float)FMath::Max(0.0, *Next - Now()) : 0.f;
}

bool UARRelicCombatHub::AddChargeReport(AActor* Target, float Seconds)
{
	const bool bWas = IsCharged(Target);
	AddCharge(Target, Seconds);
	return bWas;
}

AActor* UARRelicCombatHub::GetRandomEnemy() const
{
	const TArray<AActor*> Es = GetLivingEnemies();
	return Es.Num() ? Es[FMath::RandRange(0, Es.Num() - 1)] : nullptr;
}

// ---------------------------------------------------------------- 6단계 보호막·플레이어

void UARRelicCombatHub::HandleRoomEntered(const FARMapContext& Context, UARMapRoomDefinition* Room)
{
	ClearRoomScopedRelicWorld();
	OnRoomEntered.Broadcast();
}

void UARRelicCombatHub::ClearRoomScopedRelicWorld()
{
	UWorld* W = GetWorld();
	if (!W) return;
	const AActor* Player = GetPlayer();
	int32 Removed = 0;
	for (TActorIterator<AARRelicFxPlayer> It(W); It; ++It)
		if (!It->IsActorBeingDestroyed() && (!Player || It->GetFollow() != Player)) { It->StopLoops(); It->Destroy(); ++Removed; }
	for (TActorIterator<AARRelicProjectile> It(W); It; ++It) if (!It->IsActorBeingDestroyed()) { It->Destroy(); ++Removed; }
	for (TActorIterator<AARRelicSummon> It(W); It; ++It) if (!It->IsActorBeingDestroyed()) { It->Destroy(); ++Removed; }
	for (TActorIterator<AARRelicFxActor> It(W); It; ++It) if (!It->IsActorBeingDestroyed()) { It->Destroy(); ++Removed; }
	// 유물 BP가 직접 만드는 투사체·장판·연출(Relics/*/Runtime의 *_Projectile · *_Area · BP_EmberFanVisual). 플레이어에 붙은 것은 남긴다
	for (TActorIterator<AActor> It(W); It; ++It)
	{
		AActor* A = *It;
		if (!A || A->IsActorBeingDestroyed() || A == Player || (Player && A->IsAttachedTo(Player))) continue;
		const FString Path = A->GetClass()->GetPathName();
		if (!Path.StartsWith(TEXT("/Game/Game/Objects/Items/Relics/"))) continue;
		const FString Name = A->GetClass()->GetName();
		if (Name.Contains(TEXT("_Projectile")) || Name.Contains(TEXT("_Area")) || Name.StartsWith(TEXT("BP_EmberFanVisual"))) { A->Destroy(); ++Removed; }
	}
	if (UARRelicVfxSubsystem* V = W->GetSubsystem<UARRelicVfxSubsystem>()) V->ClearRoomScoped(); // N117 군기(ClearBanners) 포함
	// 죽은 적을 가리키는 기록(약한 참조)도 비운다 — 방을 지날수록 쌓이지 않게
	for (auto It = EnemyStates.CreateIterator(); It; ++It) if (!It.Key().IsValid()) It.RemoveCurrent();
	for (auto& M : Marks) for (auto It = M.Value.CreateIterator(); It; ++It) if (!It.Key().IsValid()) It.RemoveCurrent();
	for (auto& M : TargetCooldowns) for (auto It = M.Value.CreateIterator(); It; ++It) if (!It.Key().IsValid()) It.RemoveCurrent();
	for (auto It = GroggyTimeBase.CreateIterator(); It; ++It) if (!It.Key().IsValid()) It.RemoveCurrent();
	for (auto It = TargetCounters.CreateIterator(); It; ++It) if (!It.Key().Value.IsValid()) It.RemoveCurrent();
	Preys.RemoveAll([](const TWeakObjectPtr<AActor>& P) { return !P.IsValid(); });
	RecentlyDeadPreys.RemoveAll([](const TWeakObjectPtr<AActor>& P) { return !P.IsValid(); });
	Displaces.Reset(); PendingFreezes.Reset();
	UE_LOG(LogTemp, Verbose, TEXT("유물 방 범위 정리: 액터 %d개"), Removed);
}

float UARRelicCombatHub::GetPlayerShieldPercent() const
{
	const AARPlayerCharacter* P = GetPlayer();
	const UARHealthComponent* H = P ? P->FindComponentByClass<UARHealthComponent>() : nullptr;
	return H && H->GetMaxHealth() > 0 ? H->GetCurrentShield() / H->GetMaxHealth() * 100.f : 0.f;
}

void UARRelicCombatHub::GainShieldPercent(float Percent, FName RelicId)
{
	if (UWorld* W = GetWorld()) if (UARRelicVfxSubsystem* Vx = W->GetSubsystem<UARRelicVfxSubsystem>()) Vx->PlayRelicSound(TEXT("R12")); // 유물 효과음(2026-11-30)
	AARPlayerCharacter* P = GetPlayer();
	const UARHealthComponent* H = P ? P->FindComponentByClass<UARHealthComponent>() : nullptr;
	if (!H) return;
	FARShieldSpec Spec; Spec.Amount = H->GetMaxHealth() * Percent / 100.f; Spec.Duration = 5.f; // 0.11.0.1 E3(Q11): A 유물 보호막 10초 → 5초(0.10.0.7 #62의 10초에서 줄임)
	Spec.Source.Category = EARModifierSourceCategory::Relic; Spec.Source.SourceId = RelicId;
	bool bOk = false; float Total = 0.f;
	TrackRelic(RelicId, 2, Percent);
	if (Percent > 0) UARResourceBlueprintLibrary::ApplyShield(P, Spec, bOk, Total);  // 시연 gainShield(0)도 고리는 보인다
	// engine.js gainShield: fxRing(P.x, P.y - 4, 8, 16, '#e6f0ff', .3, 14, 1.1)
	if (UARRelicVfxSubsystem* V = GetWorld()->GetSubsystem<UARRelicVfxSubsystem>()) V->FxRing(ARBody::Center(P), 0, -4, 8, 16, TEXT("#e6f0ff"), .3f, 14, 1.1f);
}

FARCombatDamageResult UARRelicCombatHub::ApplyRelicFlatDamage(AActor* Target, float Amount, EARDamageAttribute Attribute, FName RelicId, EARRelicDamageKind Kind)
{
	FARCombatDamageResult Empty;
	AARPlayerCharacter* Player = GetPlayer();
	UARCombatSubsystem* Combat = GetWorld() ? GetWorld()->GetSubsystem<UARCombatSubsystem>() : nullptr;
	if (!Player || !Combat || !IsEnemy(Target) || Amount <= 0.f) return Empty;
	const bool bNoHit = Kind == EARRelicDamageKind::Tick || Kind == EARRelicDamageKind::Plain;
	FARCombatDamageRequest R;
	R.Attacker = Player; R.Target = Target; R.Delivery = EARDamageDelivery::Direct; R.Attribute = Attribute;
	R.BaseDamage = Amount; R.bGuaranteedHit = true; R.bApplyEvasion = false; R.bCanCrit = false; R.bApplyAmplification = false;
	R.bApplyOnHitEffects = !bNoHit; R.bApplyGroggyDamage = Kind != EARRelicDamageKind::Tick;
	R.Source.Category = EARModifierSourceCategory::Relic; R.Source.SourceId = RelicId;
	R.DamageName = FName(*FString::Printf(TEXT("Relic.%s.%s"), *RelicId.ToString(), Kind == EARRelicDamageKind::Summon ? TEXT("Summon") : Kind == EARRelicDamageKind::Extra ? TEXT("Extra") : Kind == EARRelicDamageKind::Tick ? TEXT("Tick") : TEXT("Plain")));
	R.bIgnoreDamageNameInterval = true;
	const FARCombatDamageResult Res = Combat->ApplyCombatDamage(R); TrackRelic(RelicId, 0, Res.FinalDamage);
	return Res;
}

void UARRelicCombatHub::SetPlayerStat(FName SourceId, EARStatType StatType, float Value, bool bEnable)
{
	AARPlayerCharacter* P = GetPlayer();
	if (!P || bEnable == PlayerStats.Contains(SourceId)) return;
	if (!bEnable) { UARStatsBlueprintLibrary::RemoveStatModifiersBySource(P, EARModifierSourceCategory::Relic, SourceId); PlayerStats.Remove(SourceId); return; }
	FARStatModifierSpec Spec; Spec.StatType = StatType; Spec.Operation = EARStatModifierOperation::Flat; Spec.Value = Value; Spec.Duration = -1.f;
	Spec.Source.Category = EARModifierSourceCategory::Relic; Spec.Source.SourceId = SourceId;
	bool bOk = false; UARStatsBlueprintLibrary::ApplyStatModifier(P, Spec, bOk);
	if (bOk) PlayerStats.Add(SourceId);
}

void UARRelicCombatHub::SetPlayerSuperArmor(FName SourceId, bool bEnable)
{
	AARPlayerCharacter* P = GetPlayer();
	if (!P || bEnable == PlayerArmor.Contains(SourceId)) return;
	if (!bEnable) { UARCombatBlueprintLibrary::RemoveSuperArmor(P, PlayerArmor.FindRef(SourceId)); PlayerArmor.Remove(SourceId); return; }
	FARSuperArmorSpec Spec; Spec.Duration = -1.f; Spec.Source.Category = EARModifierSourceCategory::Relic; Spec.Source.SourceId = SourceId;
	bool bOk = false; const FARSuperArmorHandle H = UARCombatBlueprintLibrary::ApplySuperArmor(P, Spec, bOk);
	if (bOk) PlayerArmor.Add(SourceId, H);
}

bool UARRelicCombatHub::IsPlayerRolling() const
{
	const AARPlayerCharacter* P = GetPlayer();
	return P && P->IsRolling();
}

bool UARRelicCombatHub::IsPlayerInside(FVector Center, float RadiusPixels) const
{
	const AARPlayerCharacter* P = GetPlayer();
	return P && FVector::Dist2D(ARBody::Center(P), Center) < RadiusPixels * UnitsPerPixel;
}

float UARRelicCombatHub::GetPlayerMaxHealth() const
{
	const AARPlayerCharacter* P = GetPlayer();
	const UARHealthComponent* H = P ? P->FindComponentByClass<UARHealthComponent>() : nullptr;
	return H ? H->GetMaxHealth() : 0.f;
}

AActor* UARRelicCombatHub::GetDamageAttacker(const FARCombatDamageResult& Result) const
{
	AActor* A = Result.HitContext.Attacker;
	if (A && !IsValid(A)) return nullptr;
	if (A && !IsEnemy(A) && A->GetOwner() && IsEnemy(A->GetOwner())) A = A->GetOwner();  // 적이 쏜 투사체 → 쏜 적
	return IsEnemy(A) ? A : nullptr;
}

TArray<AActor*> UARRelicCombatHub::ApplyRelicDamageList(const TArray<AActor*>& Targets, float Multiplier, EARDamageAttribute Attribute, FName RelicId, EARRelicDamageKind Kind, float StunSeconds)
{
	TArray<AActor*> Hit;
	const TArray<AActor*> Copy = Targets;
	for (AActor* E : Copy)
	{
		if (!IsEnemy(E)) continue;
		const FARCombatDamageResult R = ApplyRelicDamage(E, Multiplier, Attribute, RelicId, Kind);
		if (!R.WasApplied()) continue;
		Hit.Add(E);
		if (StunSeconds > 0 && !R.bKilledTarget)
		{
			bool bOk = false; EARRequestResult Why; float Applied = 0.f;
			FARSourceInfo Src; Src.Category = EARModifierSourceCategory::Relic; Src.SourceId = RelicId;
			UARCombatBlueprintLibrary::ApplyCrowdControl(E, EARCrowdControlType::Stun, StunSeconds, false, bOk, Why, Applied, Src);
		}
	}
	return Hit;
}

// ---------------------------------------------------------------- 7단계 흡혈·회복

void UARRelicCombatHub::HandleRoomCleared(const FARMapContext& Context, UARMapRoomDefinition* Room)
{
	OnRoomCleared.Broadcast();
}

float UARRelicCombatHub::GetPlayerHealthFraction() const
{
	const AARPlayerCharacter* P = GetPlayer();
	const UARHealthComponent* H = P ? P->FindComponentByClass<UARHealthComponent>() : nullptr;
	return H && H->GetMaxHealth() > 0 ? H->GetCurrentHealth() / H->GetMaxHealth() : 0.f;
}

float UARRelicCombatHub::GetEnemyHealthFraction(AActor* Target) const
{
	const UARHealthComponent* H = Target ? Target->FindComponentByClass<UARHealthComponent>() : nullptr;
	return H && H->GetMaxHealth() > 0 ? H->GetCurrentHealth() / H->GetMaxHealth() : 0.f;
}

float UARRelicCombatHub::GetEnemyMaxHealth(AActor* Target) const
{
	const UARHealthComponent* H = Target ? Target->FindComponentByClass<UARHealthComponent>() : nullptr;
	return H ? H->GetMaxHealth() : 0.f;
}

float UARRelicCombatHub::GetPlayerPower() const
{
	AARPlayerCharacter* P = GetPlayer();
	if (!P) return 0.f;
	return FMath::Max(UARStatsBlueprintLibrary::GetFinalStat(P, EARStatType::AttackPower), UARStatsBlueprintLibrary::GetFinalStat(P, EARStatType::SpellPower));
}

float UARRelicCombatHub::HealPlayer(float Amount, FName RelicId, bool bMaxHealthIncrease)
{
	AARPlayerCharacter* P = GetPlayer();
	UARHealthComponent* H = P ? P->FindComponentByClass<UARHealthComponent>() : nullptr;
	if (!H || Amount <= 0) return 0.f;
	FARSourceInfo Src; Src.Category = EARModifierSourceCategory::Relic; Src.SourceId = RelicId;
	return H->RestoreHealthWithCause(Amount, Src, bMaxHealthIncrease ? EARHealthRestoreCause::MaxHealthIncrease : EARHealthRestoreCause::Regular);
}

float UARRelicCombatHub::HealPlayerPercent(float Percent, FName RelicId)
{
	return HealPlayer(GetPlayerMaxHealth() * Percent / 100.f, RelicId);
}

float UARRelicCombatHub::GetBloodCapFraction() const
{
	return GetSetCount(TEXT("S12")) >= 2 ? .5f : 0.f;
}

void UARRelicCombatHub::Lifesteal(AActor* Target, float Amount, FName RelicId)
{
	AARPlayerCharacter* P = GetPlayer();
	UARHealthComponent* H = P ? P->FindComponentByClass<UARHealthComponent>() : nullptr;
	UARRelicVfxSubsystem* V = GetWorld() ? GetWorld()->GetSubsystem<UARRelicVfxSubsystem>() : nullptr;
	if (!H || !V || !Target || Amount <= 0) return;
	const FVector From = UARRelicVfxSubsystem::GetVisualCenter(Target);
	TWeakObjectPtr<UARRelicCombatHub> Self(this);
	FARSourceInfo Src; Src.Category = EARModifierSourceCategory::Relic; Src.SourceId = RelicId;
	TWeakObjectPtr<UARHealthComponent> WH(H);
	if (GetBloodCapFraction() > 0)
	{
		// buff_v8 lifesteal: 흡혈로는 상한(최대 체력 50%)을 넘지 않고, 넘친 피는 칼날(2당 1개, 최대 5)
		const float Cap = H->GetMaxHealth() * GetBloodCapFraction();
		const float Room = FMath::Max(0.f, Cap - H->GetCurrentHealth() - StealPend), Hh = FMath::Min(Room, Amount), Over = Amount - Hh;
		if (Hh > 0)
		{
			StealPend += Hh;
			V->LaunchOrbNative(From, -8, P, TEXT("#e0302a"), 2, .3, 12, [Self, WH, Hh, Cap, Src]()
			{
				if (!Self.IsValid() || !WH.IsValid()) return;
				Self->StealPend -= Hh;
				const float Cur = WH->GetCurrentHealth(), Want = FMath::Min(Cur + Hh, FMath::Max(Cur, Cap));
				if (Want > Cur) WH->RestoreHealthWithCause(Want - Cur, Src, EARHealthRestoreCause::Absorption);
			});
		}
		if (Over > 0)
		{
			// 시연 수치는 최대 체력 100 기준 → 칼날 하나 = 최대 체력 2%
			const float Unit = H->GetMaxHealth() * .02f;
			BloodOver += Over;
			if (GetSetCount(TEXT("S12")) >= 3) BloodSpent += Over;
			while (BloodOver >= Unit && BloodBlades < 5) { BloodOver -= Unit; ++BloodBlades; }
			if (BloodBlades >= 5) BloodOver = FMath::Min(BloodOver, Unit);
		}
		return;
	}
	StealAcc += Amount;
	if (!TryCooldown(TEXT("Relic.StealFx"), .22f)) return;
	const float A = StealAcc; StealAcc = 0.f;
	V->LaunchOrbNative(From, -8, P, TEXT("#e0302a"), 2, .35, 14, [WH, A, Src]()
	{
		if (WH.IsValid()) WH->RestoreHealthWithCause(A, Src, EARHealthRestoreCause::Absorption);
	});
}

void UARRelicCombatHub::SetPlayerStatEx(FName SourceId, EARStatType StatType, EARStatModifierOperation Operation, float Value, bool bEnable)
{
	AARPlayerCharacter* P = GetPlayer();
	if (!P) return;
	const float* Old = PlayerStatValues.Find(SourceId);
	if (!bEnable)
	{
		if (Old) { UARStatsBlueprintLibrary::RemoveStatModifiersBySource(P, EARModifierSourceCategory::Relic, SourceId); PlayerStatValues.Remove(SourceId); }
		return;
	}
	if (Old && FMath::IsNearlyEqual(*Old, Value)) return;
	if (Old) UARStatsBlueprintLibrary::RemoveStatModifiersBySource(P, EARModifierSourceCategory::Relic, SourceId);
	FARStatModifierSpec Spec; Spec.StatType = StatType; Spec.Operation = Operation; Spec.Value = Value; Spec.Duration = -1.f;
	Spec.Source.Category = EARModifierSourceCategory::Relic; Spec.Source.SourceId = SourceId;
	bool bOk = false; UARStatsBlueprintLibrary::ApplyStatModifier(P, Spec, bOk);
	if (bOk) PlayerStatValues.Add(SourceId, Value); else PlayerStatValues.Remove(SourceId);
}

void UARRelicCombatHub::ApplyPlayerStatTimed(FName SourceId, EARStatType StatType, EARStatModifierOperation Operation, float Value, float Seconds)
{
	AARPlayerCharacter* P = GetPlayer();
	if (!P || Seconds <= 0) return;
	UARStatsBlueprintLibrary::RemoveStatModifiersBySource(P, EARModifierSourceCategory::Relic, SourceId);
	FARStatModifierSpec Spec; Spec.StatType = StatType; Spec.Operation = Operation; Spec.Value = Value; Spec.Duration = Seconds;
	Spec.Source.Category = EARModifierSourceCategory::Relic; Spec.Source.SourceId = SourceId;
	bool bOk = false; UARStatsBlueprintLibrary::ApplyStatModifier(P, Spec, bOk);
}

void UARRelicCombatHub::SetPlayerInvulnerable(FName SourceId, float Seconds)
{
	AARPlayerCharacter* P = GetPlayer();
	if (!P || Seconds <= 0) return;
	UARStatsBlueprintLibrary::RemoveStatModifiersBySource(P, EARModifierSourceCategory::Relic, SourceId);
	FARStatModifierSpec Spec; Spec.StatType = EARStatType::OverallDamageReduction; Spec.Operation = EARStatModifierOperation::Flat; Spec.Value = 0.f;
	Spec.Duration = Seconds; Spec.bGuaranteeInvulnerability = true;
	Spec.Source.Category = EARModifierSourceCategory::Relic; Spec.Source.SourceId = SourceId;
	bool bOk = false; UARStatsBlueprintLibrary::ApplyStatModifier(P, Spec, bOk);
}

void UARRelicCombatHub::HealOrb(FVector From, float FromOffsetY, float Amount, const FString& Color, float Size, float Duration, float Height, FName RelicId)
{
	UARRelicVfxSubsystem* V = GetWorld() ? GetWorld()->GetSubsystem<UARRelicVfxSubsystem>() : nullptr;
	if (!V || Amount <= 0) return;
	TWeakObjectPtr<UARRelicCombatHub> Self(this);
	V->LaunchOrbNative(From, FromOffsetY, GetPlayer(), *Color, Size, Duration, Height, [Self, Amount, RelicId]() { if (Self.IsValid()) Self->HealPlayer(Amount, RelicId); });
}

void UARRelicCombatHub::GainFromHud(FVector From, float FromOffsetY, EARRelicHudBar Bar, float Amount, const FString& Color, FName RelicId)
{
	UARRelicVfxSubsystem* V = GetWorld() ? GetWorld()->GetSubsystem<UARRelicVfxSubsystem>() : nullptr;
	if (!V) return;
	TWeakObjectPtr<UARRelicCombatHub> Self(this);
	V->LaunchOrbToHudNative(From, FromOffsetY, Bar, *Color, [Self, Bar, Amount, RelicId]()
	{
		AARPlayerCharacter* P = Self.IsValid() ? Self->GetPlayer() : nullptr;
		if (!P) return;
		FARSourceInfo Src; Src.Category = EARModifierSourceCategory::Relic; Src.SourceId = RelicId;
		if (Bar == EARRelicHudBar::Health) Self->HealPlayer(Amount, RelicId);
		else if (Bar == EARRelicHudBar::Mana) UARResourceBlueprintLibrary::RestoreMana(P, Amount, Src);
		else UARResourceBlueprintLibrary::RestoreStamina(P, Amount, Src);
	});
}

TArray<AActor*> UARRelicCombatHub::ApplyRelicFlatDamageList(const TArray<AActor*>& Targets, float Amount, EARDamageAttribute Attribute, FName RelicId, EARRelicDamageKind Kind)
{
	TArray<AActor*> Hit;
	const TArray<AActor*> Copy = Targets;
	for (AActor* E : Copy) if (IsEnemy(E) && ApplyRelicFlatDamage(E, Amount, Attribute, RelicId, Kind).WasApplied()) Hit.Add(E);
	return Hit;
}

// ---------------------------------------------------------------- 8단계 성가

int32 UARRelicCombatHub::GetNoteCap() const
{
	return GetSetCount(TEXT("S11")) >= 3 ? 6 : 4;
}

int32 UARRelicCombatHub::AddSongNotes(int32 Amount)
{
	const int32 Cap = GetNoteCap();
	AddNotes(Amount, Cap);
	UARRelicVfxSubsystem* V = GetWorld() ? GetWorld()->GetSubsystem<UARRelicVfxSubsystem>() : nullptr;
	AARPlayerCharacter* P = GetPlayer();
	if (GetSetCount(TEXT("S11")) >= 5 && Notes.Num() >= 6 && !IsChorusActive() && TryCooldown(TEXT("S11.Chorus"), 8))
	{
		ChorusUntil = Now() + 5;
		if (V && P) { V->FxRing(ARBody::Center(P), 0, 6, 8, 60, TEXT("#f2e6b8"), .5f, 24, .45f); V->Punch(.05f, .15f, .08f, TEXT("#f2e6b8")); }
	}
	if (GetSetCount(TEXT("S11")) >= 2 && Notes.Num() >= Cap && TryCooldown(TEXT("S11.AutoWave"), .25f)) NoteWave();
	return Notes.Num();
}

void UARRelicCombatHub::NoteWave()
{
	UARRelicVfxSubsystem* V = GetWorld() ? GetWorld()->GetSubsystem<UARRelicVfxSubsystem>() : nullptr;
	if (!V || !Notes.Num()) return;
	const TArray<FVector2D> From = Notes;
	Notes.Reset();
	TWeakObjectPtr<UARRelicCombatHub> Self(this);
	V->NoteWaveFx(From, [Self](AActor* E) { if (Self.IsValid()) Self->ApplyRelicDamage(E, .4f, EARDamageAttribute::Magic, TEXT("S11"), EARRelicDamageKind::Extra); });
}

void UARRelicCombatHub::UseNotes()
{
	if (!Notes.Num()) return;
	if (bNoteWaveOnUse) { NoteWave(); return; }
	if (UARRelicVfxSubsystem* V = GetWorld() ? GetWorld()->GetSubsystem<UARRelicVfxSubsystem>() : nullptr)
		for (const FVector2D& N : Notes) V->FxRise(DemoToWorld(N), 0, 0, 3, TEXT("#f2e6b8"), .4f, 2);
	Notes.Reset();
}

// ---------------------------------------------------------------- 9단계 소환

void UARRelicCombatHub::WispBigBurst(FVector Location)
{
	UARRelicVfxSubsystem* V = GetWorld() ? GetWorld()->GetSubsystem<UARRelicVfxSubsystem>() : nullptr;
	if (V) V->FxRing(Location, 0, 6, 10, 38, TEXT("#e0d0ff"), .35f, 18, .45f);
	const TArray<AActor*> Near = GetEnemiesWithin(Location, 38, TArray<AActor*>());
	for (AActor* O : Near)
	{
		if (!IsEnemy(O)) continue;
		const FVector At = UARRelicVfxSubsystem::GetVisualCenter(O);
		const FARCombatDamageResult R = ApplyRelicDamage(O, .6f, EARDamageAttribute::Magic, TEXT("S10"), EARRelicDamageKind::Plain);
		if (R.bKilledTarget) { AddWisp(At, GetWispCap()); AddWisp(At, GetWispCap()); }
	}
}

// ---------------------------------------------------------------- 10단계 구르기

float UARRelicCombatHub::GetPlayerStaminaFraction() const
{
	AARPlayerCharacter* P = GetPlayer();
	float Cur = 0, Max = 0, Ratio = 0;
	return P && UARResourceBlueprintLibrary::GetCurrentResource(P, EARResourceType::Stamina, Cur, Max, Ratio) ? Ratio : 0.f;
}

float UARRelicCombatHub::GetPlayerRollCost() const
{
	AARPlayerCharacter* P = GetPlayer();
	return P ? UARStatsBlueprintLibrary::GetFinalStat(P, EARStatType::RollStaminaCost) : 0.f;
}

float UARRelicCombatHub::GetPlayerRollDistancePixels() const
{
	AARPlayerCharacter* P = GetPlayer();
	return P ? UARStatsBlueprintLibrary::GetFinalStat(P, EARStatType::RollDistance) / UnitsPerPixel : 0.f;
}

float UARRelicCombatHub::RestorePlayerStamina(float Amount, FName RelicId)
{
	AARPlayerCharacter* P = GetPlayer();
	if (!P || Amount <= 0) return 0.f;
	FARSourceInfo Src; Src.Category = EARModifierSourceCategory::Relic; Src.SourceId = RelicId;
	return UARResourceBlueprintLibrary::RestoreStamina(P, Amount, Src);
}

void UARRelicCombatHub::FillPlayerStamina(FName RelicId)
{
	AARPlayerCharacter* P = GetPlayer();
	float Cur = 0, Max = 0, Ratio = 0;
	if (P && UARResourceBlueprintLibrary::GetCurrentResource(P, EARResourceType::Stamina, Cur, Max, Ratio)) RestorePlayerStamina(Max - Cur, RelicId);
}

FVector UARRelicCombatHub::PushPlayerAway(FVector From, float DistancePixels)
{
	AARPlayerCharacter* P = GetPlayer();
	if (!P) return FVector::ZeroVector;
	FVector D = (P->GetActorLocation() - From).GetSafeNormal2D();
	if (D.IsNearlyZero()) D = -P->GetActorForwardVector().GetSafeNormal2D();
	FHitResult Hit;
	P->SetActorLocation(P->GetActorLocation() + D * DistancePixels * UnitsPerPixel, true, &Hit);
	return P->GetActorLocation();
}

bool UARRelicCombatHub::TeleportAwayFromEnemies(FVector& NewLocation)
{
	AARPlayerCharacter* P = GetPlayer();
	UNavigationSystemV1* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld());
	if (!P || !Nav) return false;
	const TArray<AActor*> Es = GetLivingEnemies();
	if (!Es.Num()) return false;
	double Best = -1; FVector BestLoc = FVector::ZeroVector;
	for (int32 K = 0; K < 16; ++K)
	{
		FNavLocation L;
		// 시연은 화면 안 아무 곳(rnd(60, W - 60)): 화면 반 너비쯤(250px) 안의 갈 수 있는 곳
		if (!Nav->GetRandomReachablePointInRadius(P->GetActorLocation(), 250 * UnitsPerPixel, L)) continue;
		double M = 1e18;
		for (AActor* E : Es) M = FMath::Min(M, FVector::Dist2D(E->GetActorLocation(), L.Location));
		if (M > Best) { Best = M; BestLoc = L.Location; }
	}
	if (Best < 0) return false;
	BestLoc.Z = P->GetActorLocation().Z;
	P->TeleportTo(BestLoc, P->GetActorRotation(), false, true);
	NewLocation = P->GetActorLocation();
	return true;
}

bool UARRelicCombatHub::IsPlayerMoving() const
{
	const AARPlayerCharacter* P = GetPlayer();
	return P && (P->IsRolling() || P->GetVelocity().Size2D() > 10.f);
}

int32 UARRelicCombatHub::AddRelicCounter(FName Key, int32 Delta, int32 Max)
{
	int32& V = Counters.FindOrAdd(Key);
	V = FMath::Max(0, V + Delta);
	if (Max > 0) V = FMath::Min(V, Max);
	return V;
}

// ---------------------------------------------------------------- 11단계 처치 연쇄

void UARRelicCombatHub::ApplyEnemyStatTimed(AActor* Target, FName SourceId, EARStatType StatType, EARStatModifierOperation Operation, float Value, float Seconds)
{
	if (!IsEnemy(Target) || Seconds <= 0) return;
	UARStatsBlueprintLibrary::RemoveStatModifiersBySource(Target, EARModifierSourceCategory::Relic, SourceId);
	FARStatModifierSpec Spec; Spec.StatType = StatType; Spec.Operation = Operation; Spec.Value = Value; Spec.Duration = Seconds;
	Spec.Source.Category = EARModifierSourceCategory::Relic; Spec.Source.SourceId = SourceId;
	bool bOk = false; UARStatsBlueprintLibrary::ApplyStatModifier(Target, Spec, bOk);
}

void UARRelicCombatHub::GrantGold(int32 Amount)
{
	AARPlayerCharacter* P = GetPlayer();
	UARStatsComponent* St = P ? P->FindComponentByClass<UARStatsComponent>() : nullptr;
	if (!St || Amount <= 0) return;
	const float Before = St->GetBaseStat(EARStatType::Money);
	if (!St->ApplyPermanentFlat(EARStatType::Money, float(Amount)) || St->GetBaseStat(EARStatType::Money) <= Before) return;
	// An enclosing transaction will announce its committed net amount.
	const auto* Acquisition = P->FindComponentByClass<UARAcquisitionComponent>();
	if (!Acquisition || !Acquisition->IsProcessing())
	{
		if (auto* Feedback = P->FindComponentByClass<UARPlayerHitFeedbackComponent>()) Feedback->NotifyGoldGained();
	}
}

bool UARRelicCombatHub::IsRazorActive() const
{
	const UARRelicVfxSubsystem* V = GetWorld() ? GetWorld()->GetSubsystem<UARRelicVfxSubsystem>() : nullptr;
	return V && V->IsRazorActive();
}

int32 UARRelicCombatHub::AddTargetCounter(FName Key, AActor* Target, int32 Delta)
{
	if (!Target) return 0;
	for (auto It = TargetCounters.CreateIterator(); It; ++It) if (!It.Key().Value.IsValid()) It.RemoveCurrent();
	int32& V = TargetCounters.FindOrAdd(TPair<FName, TWeakObjectPtr<AActor>>(Key, Target));
	V += Delta;
	return V;
}

TArray<AActor*> UARRelicCombatHub::GetEnemiesWithTargetCounter(FName Key) const
{
	TArray<AActor*> Out;
	for (const auto& P : TargetCounters) if (P.Key.Key == Key && P.Value > 0 && IsEnemy(P.Key.Value.Get())) Out.Add(P.Key.Value.Get());
	return Out;
}

TArray<AActor*> UARRelicCombatHub::ConsumeTargetCounters(FName Key)
{
	const TArray<AActor*> Out = GetEnemiesWithTargetCounter(Key);
	for (auto It = TargetCounters.CreateIterator(); It; ++It) if (It.Key().Key == Key) It.RemoveCurrent();
	return Out;
}

float UARRelicCombatHub::GetPlayerManaFraction() const
{
	AARPlayerCharacter* P = GetPlayer();
	float Cur = 0, Max = 0, Ratio = 0;
	return P && UARResourceBlueprintLibrary::GetCurrentResource(P, EARResourceType::Mana, Cur, Max, Ratio) ? Ratio : 0.f;
}

// ---------------------------------------------------------------- 공용 기능 대신(유물 쪽)

void UARRelicCombatHub::HandleSkillsChanged()
{
	// 스킬이 실행되면 그 쿨다운이 새로 시작된다(ARLoadoutComponent: CooldownEndsAt = now + total). 남은 시간이 늘어난 스킬 = 방금 쓴 스킬
	UARLoadoutComponent* L = BoundLoadout.Get();
	if (!L) return;
	TArray<TPair<FName, int32>> Used; bool bAttack = false;
	TSet<FGuid> Seen;
	for (const FARRegisteredSkillUIData& Sk : L->GetRegisteredSkillUIData())
	{
		Seen.Add(Sk.RegisteredHandle.Id);
		const float* Old = SkillRemaining.Find(Sk.RegisteredHandle.Id);
		if (Old && Sk.CooldownRemaining > *Old + .02f)
		{
			if (Sk.SkillId == TEXT("BasicAttack") && Sk.ActiveRelicSlot == 0) bAttack = true;
			else Used.Add(TPair<FName, int32>(Sk.SkillId, Sk.ActiveRelicSlot));
		}
		SkillRemaining.Add(Sk.RegisteredHandle.Id, Sk.CooldownRemaining);
	}
	for (auto It = SkillRemaining.CreateIterator(); It; ++It) if (!Seen.Contains(It.Key())) It.RemoveCurrent();
	if (bAttack)
	{
		// buff_v8 S12_2.attacked: 넘친 피 칼날이 다음 공격과 함께 200px 안 가까운 적 3명에게(칼날당 위력의 40%)
		if (BloodBlades > 0 && GetBloodCapFraction() > 0)
			if (UARRelicVfxSubsystem* V = GetWorld()->GetSubsystem<UARRelicVfxSubsystem>())
			{
				AARPlayerCharacter* P = GetPlayer();
				const TArray<AActor*> Tg = P ? GetNearestEnemies(ARBody::Center(P), 3, 200, TArray<AActor*>()) : TArray<AActor*>();
				if (Tg.Num()) { const int32 N = BloodBlades; BloodBlades = 0; V->BloodBladeVolley(Tg, N); }
			}
		OnPlayerAttack.Broadcast(GetPlayerFacing());
	}
	for (const auto& U : Used) OnSkillUsed.Broadcast(U.Key, U.Value);
}

void UARRelicCombatHub::ReduceSkillCooldowns(float Seconds, FGuid ExcludeItemInstance)
{
	UARLoadoutComponent* L = BoundLoadout.Get();
	if (!L || Seconds <= 0) return;
	TArray<FARRegisteredSkillHandle> Targets;
	for (const FARRegisteredSkillUIData& Sk : L->GetRegisteredSkillUIData())
		if (Sk.SkillId != TEXT("BasicAttack") && Sk.ItemInstanceId != ExcludeItemInstance && Sk.CooldownRemaining > 0) Targets.Add(Sk.RegisteredHandle);
	for (const FARRegisteredSkillHandle& Hd : Targets) { float NewR = 0; if (L->ModifySkillCooldown(Hd, -Seconds, NewR)) SkillRemaining.Add(Hd.Id, NewR); }
}

void UARRelicCombatHub::SetCooldownFlowRate(float Rate, float Seconds)
{
	FlowRate = Rate; FlowUntil = Now() + Seconds;
}

void UARRelicCombatHub::SetPlayerPassEnemies(float Seconds)
{
	AARPlayerCharacter* P = GetPlayer();
	UCapsuleComponent* C = P ? P->GetCapsuleComponent() : nullptr;
	if (!C || Seconds <= 0) return;
	PassUntil = FMath::Max(PassUntil, Now() + Seconds);
	if (bPassApplied) return;
	// 적 몸의 충돌 채널(첫 살아 있는 적의 뿌리 충돌체)에 대해서만 겹침
	for (AActor* E : GetLivingEnemies())
		if (const UPrimitiveComponent* R = Cast<UPrimitiveComponent>(E->GetRootComponent())) { PassChannel = R->GetCollisionObjectType(); break; }
	PassOld = C->GetCollisionResponseToChannel(PassChannel);
	C->SetCollisionResponseToChannel(PassChannel, ECR_Overlap);
	bPassApplied = true;
}

void UARRelicCombatHub::ApplyPlayerCCImmunity(float Seconds, FName RelicId)
{
	AARPlayerCharacter* P = GetPlayer();
	if (!P || Seconds <= 0) return;
	FARCCImmunitySpec Spec; Spec.Duration = Seconds; Spec.Source.Category = EARModifierSourceCategory::Relic; Spec.Source.SourceId = RelicId;
	bool bOk = false; UARCombatBlueprintLibrary::ApplyCCImmunity(P, Spec, bOk);
}

float UARRelicCombatHub::SpendPlayerHealth(float Amount, float MinRemain)
{
	AARPlayerCharacter* P = GetPlayer();
	UARHealthComponent* H = P ? P->FindComponentByClass<UARHealthComponent>() : nullptr;
	if (!H || Amount <= 0 || !H->CanAcceptResolvedDamage()) return 0.f;
	const float A = FMath::FloorToFloat(FMath::Min(Amount, H->GetCurrentHealth() - MinRemain));
	if (A < 1.f) return 0.f;
	// 체력 컴포넌트의 공개 C++ 진입점: 보호막 0·체력 A만(전투 파이프라인을 거치지 않아 피격 이벤트가 돌지 않음)
	FARCombatDamageResult R; R.Outcome = EARDamageOutcome::Applied; R.FinalDamage = (int32)A; R.ShieldDamage = 0; R.HealthDamage = (int32)A;
	R.HitContext.Attacker = P; R.HitContext.Target = P;
	R.HitContext.SourceSnapshot.Category = EARModifierSourceCategory::Relic;
	return H->ApplyResolvedDamage(R) ? (float)R.HealthDamage : 0.f;
}

void UARRelicCombatHub::HandleManaChanged(AActor* Target, float Current, float Maximum, float Delta, EARResourceChangeReason Reason, const FARSourceInfo& Source)
{
	if (Reason == EARResourceChangeReason::Consume && Delta < 0) OnManaSpent.Broadcast(-Delta);
}

void UARRelicCombatHub::HandleStaminaChanged(AActor* Target, float Current, float Maximum, float Delta, EARResourceChangeReason Reason, const FARSourceInfo& Source)
{
	if (Reason == EARResourceChangeReason::Consume && Delta < 0) OnStaminaSpent.Broadcast(-Delta);
}

// ---------------------------------------------------------------- 공용 훅으로 하는 것(사용자 허락 2026-11-29)

void UARRelicCombatHub::SetPlayerStealth(float Seconds)
{
	StealthUntil = FMath::Max(StealthUntil, Now() + Seconds);
}

bool UARRelicCombatHub::ApplyGroggy(AActor* Target, float Amount)
{
	UARStaggerComponent* S = IsEnemy(Target) ? Target->FindComponentByClass<UARStaggerComponent>() : nullptr;
	return S && S->ApplyFixedGroggyDamage(Amount);
}

bool UARRelicCombatHub::ForceGroggy(AActor* Target)
{
	UARStaggerComponent* S = IsEnemy(Target) ? Target->FindComponentByClass<UARStaggerComponent>() : nullptr;
	return S && S->ForceGroggyDeplete();
}

bool UARRelicCombatHub::IsGroggy(AActor* Target) const
{
	const UARStaggerComponent* S = Target ? Target->FindComponentByClass<UARStaggerComponent>() : nullptr;
	return S && S->IsGroggyDepleted();
}

void UARRelicCombatHub::SetGroggyRule(float TakenMultiplier, float DurationMultiplier)
{
	GroggyTakenMul = TakenMultiplier; GroggyTimeMul = DurationMultiplier;
}

void UARRelicCombatHub::SetManaCostMultiplier(FName SourceId, float Multiplier, float Seconds)
{
	if (Seconds <= 0) { ManaCostMul.Remove(SourceId); return; }
	ManaCostMul.Add(SourceId, TPair<float, double>(Multiplier, Now() + Seconds));
}

static void SetFloatProp(UObject* O, FName Name, float V)
{
	if (FProperty* P = O ? O->GetClass()->FindPropertyByName(Name) : nullptr)
	{
		if (FDoubleProperty* D = CastField<FDoubleProperty>(P)) D->SetPropertyValue_InContainer(O, V);
		else if (FFloatProperty* F = CastField<FFloatProperty>(P)) F->SetPropertyValue_InContainer(O, V);
	}
}

static bool GetFloatProp(UObject* O, FName Name, float& Out)
{
	if (FProperty* P = O ? O->GetClass()->FindPropertyByName(Name) : nullptr)
	{
		if (FDoubleProperty* D = CastField<FDoubleProperty>(P)) { Out = (float)D->GetPropertyValue_InContainer(O); return true; }
		if (FFloatProperty* F = CastField<FFloatProperty>(P)) { Out = F->GetPropertyValue_InContainer(O); return true; }
	}
	return false;
}

void UARRelicCombatHub::UpdateGroggyWatch()
{
	// 적 그로기 돌입 방송 + 공성 2세트 그로기 시간 배율(보스 BP 변수 GroggyStunTime·Phase2GroggyTime을 배율만큼, 끝나면 원래대로)
	for (AActor* E : GetLivingEnemies())
	{
		float A = 0, Bv = 0;
		if (!GroggyTimeBase.Contains(E) && GetFloatProp(E, TEXT("GroggyStunTime"), A)) { GetFloatProp(E, TEXT("Phase2GroggyTime"), Bv); GroggyTimeBase.Add(E, TPair<float, float>(A, Bv)); }
		if (const TPair<float, float>* Base = GroggyTimeBase.Find(E))
		{
			SetFloatProp(E, TEXT("GroggyStunTime"), Base->Key * GroggyTimeMul);
			if (Base->Value > 0) SetFloatProp(E, TEXT("Phase2GroggyTime"), Base->Value * GroggyTimeMul);
		}
		const bool bNow = IsGroggy(E);
		if (bNow && !GroggySeen.Contains(E)) { GroggySeen.Add(E); OnEnemyGroggy.Broadcast(E, UARRelicVfxSubsystem::GetVisualCenter(E)); }
		else if (!bNow) GroggySeen.Remove(E);
	}
	for (auto It = GroggyTimeBase.CreateIterator(); It; ++It) if (!It.Key().IsValid()) It.RemoveCurrent();
}

void UARRelicCombatHub::HandleModifyDamage(FARCombatDamageRequest& Request)
{
	AARPlayerCharacter* P = GetPlayer();
	if (!P) return;
	AActor* T = Request.Target;
	// 플레이어가 적에게 주는 피해
	if (Request.Attacker == P && IsEnemy(T))
	{
		const bool bRelic = Request.Source.Category == EARModifierSourceCategory::Relic;
		// 확정 치명
		if (Request.bCanCrit)
		{
			bool bForce = IsPlayerStealthed();
			if (!bForce && CritFullHp.Num()) bForce = GetEnemyHealthFraction(T) >= .999f;
			if (!bForce && CritPrey.Num()) bForce = IsPrey(T);
			for (const FName& K : CritMarks) if (!bForce && IsTargetMarked(K, T)) bForce = true;
			if (bForce) Request.bGuaranteedCritical = true;
			// 0.10.0.7 5부 N189: 다음 적중 확정 치명(유물 추가 피해 제외, 액티브 직접 피해 포함)
			const bool bHitLike = !bRelic || Request.DamageName.ToString().EndsWith(TEXT("Summon"));
			if (NextHitCrit.Num() && bHitLike && Request.Delivery == EARDamageDelivery::Direct) { Request.bGuaranteedCritical = true; NextHitCrit.Reset(); }
		}
		// 0.10.0.7 5부 N217: 치명타 금지가 이긴다(사용자 Q40)
		if (NoCritSources.Num()) { Request.bCanCrit = false; Request.bGuaranteedCritical = false; }
		// 0.10.0.7 5부 N189: 주는 피해 최종 배율
		for (const TPair<FName, float>& M : FinalDamageMuls) Request.ExtraDamageMultiplier *= M.Value;
		// 그로기 적 받는 피해(공성 2세트)
		if (GroggyTakenMul != 1.f && IsGroggy(T)) Request.ExtraDamageMultiplier *= GroggyTakenMul;
		if (!bRelic && Request.Delivery == EARDamageDelivery::Direct)
		{
			const bool bApplyRelicHitEffects = GetWeaponRelicOnHitScale(Request.Source) > 0.0f;
			// 쐐기(N016): 같은 적이면 +25% × 쌓인 수, 그 뒤 쌓임 갱신(시연 poiseMul → hit 순서)
			if (bApplyRelicHitEffects && bWedge)
			{
				if (WedgeTarget.Get() == T) Request.ExtraGroggyAmplification += 25.f * WedgeCount;
				if (WedgeTarget.Get() == T) WedgeCount = FMath::Min(5, WedgeCount + 1); else { WedgeTarget = T; WedgeCount = 1; }
			}
			// 납탄(N053): 1.5초 이상 무기 적중이 없다가 친 한 방 피해 ×1.6, 그로기 ×2
			if (bApplyRelicHitEffects && bLeadHit && Now() - LastWeaponHitTime >= 1.5) { Request.ExtraDamageMultiplier *= 1.6f; Request.ExtraGroggyAmplification += 100.f; LeadTargets.Add(T); }
			// 마나 스킬 피해(N107): 마나 스킬을 쓴 뒤 2초 안
			if (ManaSkillDmgUntil > Now() && Now() - LastManaSkillAt <= 2.0) Request.ExtraDamageMultiplier *= ManaSkillDmgMul;
		}
	}
}

void UARRelicCombatHub::HandlePreApplyDamage(const FARCombatDamageRequest& Request, FARCombatDamageResult& Result)
{
	AARPlayerCharacter* P = GetPlayer();
	if (!P || Request.Target != P || Result.FinalDamage <= 0) return;
	if (UARRelicVfxSubsystem* V = GetWorld()->GetSubsystem<UARRelicVfxSubsystem>()) { V->N123ModifyHurt(Request, Result); V->N125ModifyHurt(Result); }
	if (Result.FinalDamage <= 0) return;
	// 정적(N094): 마지막 피격 뒤 QuietNeed초가 지났으면 이 피격을 무효로
	if (bQuietNullify && Now() - LastPlayerHurt >= QuietNeed && Request.Delivery == EARDamageDelivery::Direct)
	{
		const float Amount = (float)Result.FinalDamage;
		LastPlayerHurt = Now();
		Result.FinalDamage = 0; Result.ShieldDamage = 0; Result.HealthDamage = 0;
		bSuppressBlockedDodge = true;
		OnPlayerNullified.Broadcast(Amount);
	}
}

void UARRelicCombatHub::HandlePreCC(AActor* Target, EARCrowdControlType Type, float Duration, bool& bBlock)
{
	if (bBlock || CCBlockCharges <= 0 || !Target || Target != GetPlayer()) return;
	bBlock = true;
	--CCBlockCharges;
	OnPlayerCCBlocked.Broadcast((float)CCBlockCharges);
}

void UARRelicCombatHub::HandleSkillCost(const UARLoadoutItemInstance* Item, FName SkillId, FARResourceCost& Cost)
{
	// 0.10.0.7 1-C(사용자 결정 12-13): 현재 마나 비율 비용을 먼저 정한다. 비율 비용 스킬(N222)은 무료 마나(N064)를 받지 않고,
	// 무료 상태는 소모되지 않은 채 다음 고정 비용 스킬을 기다린다. 마나 비용 배율은 비율 비용에도 그대로 곱한다.
	const bool bFractionCost = UARRelicRuleSubsystem::ApplyCurrentManaFractionCost(Item, SkillId, Cost);
	if (Cost.Mana <= 0) return;
	LastManaSkillAt = Now();
	if (FreeMana.Num() && !bFractionCost)
	{
		const float Orig = Cost.Mana;
		Cost.Mana = 0;
		FreeMana.Reset();
		OnFreeManaSkill.Broadcast(Orig);
		return;
	}
	float Mul = 1.f;
	for (auto It = ManaCostMul.CreateIterator(); It; ++It) { if (It.Value().Value <= Now()) It.RemoveCurrent(); else Mul *= It.Value().Key; }
	Cost.Mana *= Mul;
}

FARCombatDamageResult UARRelicCombatHub::ApplyRelicDamageIgnoreDefense(AActor* Target, float Multiplier, EARDamageAttribute Attribute, FName RelicId, EARRelicDamageKind Kind)
{
	bNextIgnoreDefense = true;
	const FARCombatDamageResult R = ApplyRelicDamage(Target, Multiplier, Attribute, RelicId, Kind);
	bNextIgnoreDefense = false;
	return R;
}

bool UARRelicCombatHub::IsRangedWeapon() const
{
	if (!BoundLoadout.IsValid()) return false;
	for (const FARRegisteredSkillUIData& Sk : BoundLoadout->GetRegisteredSkillUIData())
		if (Sk.ActiveRelicSlot == 0 && Sk.SourceDefinition) return Sk.SourceDefinition->GetName().Contains(TEXT("Staff"));
	return false;
}
