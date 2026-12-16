#include "Relics/ARRelicVfx.h"

#include "Kismet/GameplayStatics.h"
#include "PaperFlipbookComponent.h"
#include "PaperFlipbook.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Relics/ARRelicCombatHub.h"
#include "Foundation/Blueprint/ARCombatBlueprintLibrary.h"
#include "Foundation/Combat/ARStaggerTypes.h"
#include "Foundation/Core/ARBodyCenter.h"
#include "Relics/ARRelicPixelSprites.h"
#include "Relics/ARRelicPunchShake.h"
#include "Foundation/Blueprint/ARResourceBlueprintLibrary.h"
#include "Foundation/Blueprint/ARStatsBlueprintLibrary.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Foundation/Components/ARStatsComponent.h"
#include "Blueprint/UserWidget.h"
#include "Containers/Ticker.h"
#include "EngineUtils.h"
#include "Foundation/Items/ARLoadoutItemInstance.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Engine/Texture2D.h"
#include "Components/AudioComponent.h"
#include "Sound/SoundBase.h"
#include "Relics/ARRelicSounds.h"

// 이 파일의 연출은 유물 연출 시연 HTML(EffectDemo_v16/src)의 같은 이름 함수를 옮긴 것이다(괄호 안 = 시연 파일·함수).
// 시연의 Math.random은 FMath::FRand로 바꿨다(모양·시간표·색은 같고, 흩어지는 방향만 매번 다르다 — 시연도 매번 다르다).

namespace ARRelicFx
{
	using FPB = FARRelicPixelBuffer;
	static FColor H(const TCHAR* Hex) { return FPB::Hex(Hex); }
	static double Rnd(double A, double B) { return A + FMath::FRand() * (B - A); }
	static bool Chance(double P) { return FMath::FRand() < P; }
	static double Lerp(double A, double B, double K) { return A + (B - A) * K; }
	static double Ease(double K) { K = FMath::Clamp(K, 0.0, 1.0); return 1.0 - FMath::Pow(1.0 - K, 3.0); }
	static double JsMod(double A, double B) { return FMath::Fmod(A, B); }

	struct FPal { FColor C[3]; };
	// vfx_v9.js PAL
	static FPal Pal(FName Name)
	{
		static const TMap<FName, TArray<const TCHAR*>> Table = {
			{ TEXT("fire"), { TEXT("#b8401a"), TEXT("#ff8a2a"), TEXT("#ffd77a") } },
			{ TEXT("fireW"), { TEXT("#ffb03a"), TEXT("#fff3c8"), TEXT("#ffffff") } },
			{ TEXT("ice"), { TEXT("#4a78b8"), TEXT("#9cc8f0"), TEXT("#e6f4ff") } },
			{ TEXT("blood"), { TEXT("#5a1010"), TEXT("#c0302a"), TEXT("#ff8a7a") } },
			{ TEXT("steel"), { TEXT("#3a4a6a"), TEXT("#9fb4d8"), TEXT("#e6f0ff") } },
			{ TEXT("gold"), { TEXT("#8a5a18"), TEXT("#e8b55e"), TEXT("#fff3c8") } },
			{ TEXT("storm"), { TEXT("#2a3a7a"), TEXT("#6f9cf0"), TEXT("#cfe2ff") } },
			{ TEXT("poison"), { TEXT("#2a5a2a"), TEXT("#5a9a3a"), TEXT("#a8e070") } },
			// vfx_v11 PAL_LIFE·PAL_LEAF
			{ TEXT("life"), { TEXT("#6a1a2a"), TEXT("#d84a5a"), TEXT("#ffb0b8") } },
			{ TEXT("earth"), { TEXT("#5a4a3a"), TEXT("#8a7a6a"), TEXT("#c8b898") } },  // vfx_v12 N019 빛살
			{ TEXT("leaf"), { TEXT("#2a6a2a"), TEXT("#6ac04a"), TEXT("#c8f0a0") } },
		};
		const TArray<const TCHAR*>* Row = Table.Find(Name);
		if (!Row) Row = Table.Find(TEXT("fire"));
		FPal P; for (int32 I = 0; I < 3; ++I) P.C[I] = H((*Row)[I]);
		return P;
	}
	static FPal FirePal(bool bWhite) { return Pal(bWhite ? TEXT("fireW") : TEXT("fire")); }

	// vfx_v10.js ICE_SHARDS(적 몸 중심 기준, 발은 y+14)
	static const TArray<TArray<FVector2D>>& IceShards()
	{
		static const TArray<TArray<FVector2D>> S = {
			{ {-12, 14}, {-13, 2}, {-9, -5}, {-5, 3}, {-4, 14} },
			{ {-5, 14}, {-6, 1}, {-3, -13}, {2, -6}, {3, 14} },
			{ {2, 14}, {3, -1}, {8, -9}, {12, 0}, {12, 14} },
			{ {-10, -3}, {-8, -13}, {-4, -9}, {-5, 0} },
			{ {3, -4}, {6, -19}, {10, -8} },
			{ {-3, -11}, {-1, -24}, {2, -13} },
			{ {-13, 6}, {-17, -4}, {-11, 0} },
		};
		return S;
	}

	// sets.js drawCrack
	static void DrawCrack(FPB& B, double X, double Y, double A, double R)
	{
		const float Saved = B.Alpha; B.Alpha = (float)A;
		const FColor C = H(TEXT("#2c2923"));
		for (int32 I = 0; I < 6; ++I)
		{
			const double Ang = I / 6.0 * 6.28 + .4;
			for (double Q = 4; Q < R; Q += 3) B.Rect(X + FMath::Cos(Ang + FMath::Sin(Q) * .2) * Q, Y + FMath::Sin(Ang) * Q * .4, 2, 1, C);
		}
		B.Alpha = Saved;
	}
}

using namespace ARRelicFx;

// ---------------------------------------------------------------- 수명

bool UARRelicVfxSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* W = Cast<UWorld>(Outer);
	return W && (W->WorldType == EWorldType::Game || W->WorldType == EWorldType::PIE);
}

TStatId UARRelicVfxSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UARRelicVfxSubsystem, STATGROUP_Tickables);
}

void UARRelicVfxSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	SpriteSet = LoadObject<UARRelicPixelSpriteSet>(nullptr, UARRelicPixelSpriteSet::DefaultPath);
	SoundTable = LoadObject<UARRelicSoundTable>(nullptr, UARRelicSoundTable::DefaultPath);
	TintMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Game/Objects/Items/Relics/Presentation/PixelCanvas/M_RelicSilhouetteTint.M_RelicSilhouetteTint"));
	EnemyProjectileClass = LoadObject<UClass>(nullptr, TEXT("/Game/Game/Objects/Characters/Enemies/Blueprints/Base/BP_EnemyProjectile.BP_EnemyProjectile_C"));
	GhostMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Game/Objects/Items/Relics/Presentation/PixelCanvas/M_RelicGhostTint.M_RelicGhostTint"));
	if (UARRelicCombatHub* Hb = InWorld.GetSubsystem<UARRelicCombatHub>())
	{
		Hub = Hb;
		Hb->OnIgnited.AddDynamic(this, &UARRelicVfxSubsystem::HandleIgnited);
		Hb->OnFrozen.AddDynamic(this, &UARRelicVfxSubsystem::HandleFrozen);
		Hb->OnChainFrozen.AddDynamic(this, &UARRelicVfxSubsystem::HandleChainFrozen);
		Hb->OnCracked.AddDynamic(this, &UARRelicVfxSubsystem::HandleCracked);
		Hb->OnShattered.AddDynamic(this, &UARRelicVfxSubsystem::HandleShattered);
		Hb->OnThawed.AddDynamic(this, &UARRelicVfxSubsystem::HandleThawed);
		Hb->OnPreyMarked.AddDynamic(this, &UARRelicVfxSubsystem::HandlePreyMarked);
		Hb->OnNoteFaded.AddDynamic(this, &UARRelicVfxSubsystem::HandleNoteFaded);
	}
}

FVector UARRelicVfxSubsystem::GetVisualCenter(const AActor* Actor)
{
	// 처치 이벤트 안에서는 적이 이미 파괴 처리 중이라 IsValid가 거짓이다. 같은 프레임에는 위치·그림이 남아 있으므로 그대로 읽는다
	if (!Actor || Actor->HasAnyFlags(RF_BeginDestroyed | RF_FinishDestroyed)) return FVector::ZeroVector;
	// 캐릭터 몸 그림(보이는 첫 플립북)의 가운데. 상태 표시용 겹침 층보다 먼저 붙은 몸 그림을 쓴다
	TInlineComponentArray<UPaperFlipbookComponent*> Books(Actor);
	for (UPaperFlipbookComponent* B : Books)
	{
		if (B && B->IsVisible() && B->GetFlipbook())
		{
			const FVector C = B->Bounds.Origin;
			return FVector(C.X, C.Y, Actor->GetActorLocation().Z);
		}
	}
	return Actor->GetActorLocation();
}

void UARRelicVfxSubsystem::PlayRelicSound(FName Id, float PitchMultiplier)
{
	// 유물 효과음(2026-11-30): 2D 재생. 같은 ID는 최소 간격, 전체는 동시 재생 상한을 지킨다
	if (!SoundTable) SoundTable = LoadObject<UARRelicSoundTable>(nullptr, UARRelicSoundTable::DefaultPath);
	if (!SoundTable || !GetWorld()) return;
	const FARRelicSound* S = SoundTable->Sounds.Find(Id);
	if (!S || !S->Sound) return;
	const double T = FPlatformTime::Seconds();
	if (const double* Last = SoundLastPlayed.Find(Id); Last && T - *Last < S->MinimumInterval) return;
	ActiveSounds.RemoveAll([](const TWeakObjectPtr<UAudioComponent>& A) { return !A.IsValid() || !A->IsPlaying(); });
	if (ActiveSounds.Num() >= FMath::Max(1, SoundTable->MaxConcurrent)) return;
	SoundLastPlayed.Add(Id, T);
	const float Pitch = S->Pitch * PitchMultiplier * (PitchMultiplier != 1.f ? 1.f : 1.f + FMath::FRandRange(-S->PitchJitter, S->PitchJitter));
	if (UAudioComponent* A = UGameplayStatics::SpawnSound2D(this, S->Sound, S->Volume * SoundTable->MasterVolume, Pitch)) ActiveSounds.Add(A);
}

double UARRelicVfxSubsystem::Now() const
{
	const UWorld* W = GetWorld();
	return W ? W->GetTimeSeconds() : 0.0;
}

FVector2D UARRelicVfxSubsystem::PlayerDemo() const
{
	const APawn* P = UGameplayStatics::GetPlayerPawn(this, 0);
	return P ? Demo(ARBody::Center(P)) /* 0.10.0.1: 몸 중심 */ : FVector2D::ZeroVector;
}

double UARRelicVfxSubsystem::ZOf(const FVector& Hint) const
{
	const APawn* P = UGameplayStatics::GetPlayerPawn(this, 0);
	return P ? P->GetActorLocation().Z : Hint.Z;
}

void UARRelicVfxSubsystem::EnsurePainting()
{
	if (bPaintHooked) return;
	UARRelicPixelSubsystem* Pixel = GetWorld() ? GetWorld()->GetSubsystem<UARRelicPixelSubsystem>() : nullptr;
	AARRelicPixelLayer* G = Pixel ? Pixel->GetLayer(EARRelicPixelLayerKind::Ground) : nullptr;
	AARRelicPixelLayer* O = Pixel ? Pixel->GetLayer(EARRelicPixelLayerKind::Over) : nullptr;
	if (!G || !O) return;
	G->OnPaint.AddUObject(this, &UARRelicVfxSubsystem::PaintGround);
	O->OnPaint.AddUObject(this, &UARRelicVfxSubsystem::PaintOver);
	bPaintHooked = true;
}

void UARRelicVfxSubsystem::AddFx(double Duration, TFunction<void(FARRelicPixelBuffer&, double, double)> Draw)
{
	FARRelicFxItem I; I.D = Duration; I.Draw = MoveTemp(Draw);
	Fx.Add(MoveTemp(I));
}

void UARRelicVfxSubsystem::AddParticle(const FVector2D& P, const FVector2D& V, double G, double Life, const FColor& Col, int32 S)
{
	FARRelicParticle Q; Q.P = P; Q.V = V; Q.G = G; Q.Life = Life; Q.Col = Col; Q.S = S;
	Particles.Add(Q);
}

// ---------------------------------------------------------------- 갱신(engine.js update 순서)

float UARRelicVfxSubsystem::GetOnHitDamageScale() const
{
	const UARRelicCombatHub* RelicHub = Hub.Get();
	return RelicHub ? RelicHub->GetActiveOnHitDamageScale() : 1.0f;
}

void UARRelicVfxSubsystem::RunRelicCallback(float DamageScale, TFunctionRef<void()> Callback)
{
	if (UARRelicCombatHub* RelicHub = Hub.Get()) RelicHub->WithOnHitDamageScale(DamageScale, Callback);
	else Callback();
}

void UARRelicVfxSubsystem::QueueFlyer(FARRelicFlyer Flyer)
{
	Flyer.OnHitDamageScale = GetOnHitDamageScale();
	Flyers.Add(MoveTemp(Flyer));
}

void UARRelicVfxSubsystem::QueueProjectile(FARRelicProjectile Projectile)
{
	Projectile.OnHitDamageScale = GetOnHitDamageScale();
	Projectiles.Add(MoveTemp(Projectile));
}

void UARRelicVfxSubsystem::QueueZone(FARRelicZone Zone)
{
	Zone.OnHitDamageScale = GetOnHitDamageScale();
	Zones.Add(MoveTemp(Zone));
}

void UARRelicVfxSubsystem::Tick(float DeltaTime)
{
	EnsurePainting();
	const double Dt = DeltaTime;
	// 타격감(engine.js 루프: shake -= dt; flash -= dt / render: translate(round(rnd(-2,2) * (shake > .2 ? 1.5 : 1)), round(rnd(-2,2))))
	ShakeLeft -= Dt; FlashLeft -= Dt; StopLeft -= Dt;
	ShakePx = ShakeLeft > 0 ? FVector2D((double)FPB::JsRound(Rnd(-2, 2) * (ShakeLeft > .2 ? 1.5 : 1)), (double)FPB::JsRound(Rnd(-2, 2))) : FVector2D::ZeroVector;
	UARRelicCombatHub* Hb = Hub.Get();
	Edge -= Dt * 1.5;
	if (Hb && Hb->GetBloodCapFraction() > 0 && Hb->GetPlayerHealthFraction() <= .5) Edge = FMath::Max(Edge, .5 + FMath::Sin(Now() * 5) * .3);
	if (Hb && (Hb->GetBloodCapFraction() > 0 || HudOverlay)) if (UARRelicHudOverlay* Ov = EnsureHudOverlay()) Ov->SetHealthMark(Hb->GetBloodCapFraction());
	// 장판(zones)
	for (int32 I = 0; I < Zones.Num(); ++I)
	{
		FARRelicZone& Z = Zones[I];
		Z.T += Dt; Z.Acc += Dt;
		if ((Z.OnTick.IsBound() || Z.NativeTick) && Z.Acc >= Z.Every)
		{
			Z.Acc -= Z.Every;
			const FARRelicFxLocationDelegate Cb = Z.OnTick; const FVector Loc = World(Z.P, ZOf(FVector::ZeroVector));
			RunRelicCallback(Z.OnHitDamageScale, [&]()
			{
				Cb.ExecuteIfBound(Loc);
				if (Zones.IsValidIndex(I) && Zones[I].NativeTick)
				{
					const FARRelicZone Copy = Zones[I];
					Copy.NativeTick(Copy);
				}
			});
		}
		if (!Zones.IsValidIndex(I)) break;
		FARRelicZone& Zr = Zones[I];
		if (Zr.OnEnter.IsBound() && Hb)
		{
			// 시연 N057 update: 반경 안에 처음 들어온 적
			for (AActor* E : Hb->GetLivingEnemies())
			{
				if (Zones[I].Entered.Contains(E) || FVector2D::Distance(Demo(GetVisualCenter(E)), Zones[I].P) >= Zones[I].R) continue;
				Zones[I].Entered.Add(E);
				if (Zones[I].Visual == EARRelicZoneVisual::IceFootprints)
				{
					Sparks(GetVisualCenter(E), 0, 10, 4, TEXT("ice"), 40, .25f);
				}
				const FARRelicFxTargetDelegate Cb = Zones[I].OnEnter;
				RunRelicCallback(Zones[I].OnHitDamageScale, [&]() { Cb.ExecuteIfBound(E, E->GetActorLocation()); });
				if (!Zones.IsValidIndex(I)) break;
			}
		}
	}
	if (Hb) bBigWispSet = Hb->GetSetCount(TEXT("S10")) >= 5;
	// 혼불 랜턴(builds.js N028.enemySpd): 혼불 3개 이상이면 70px 안 적 이동 -20%
	if (Hb && PlayerMarkers.FindRef(TEXT("N032")) > 0 && Hb->GetWispCount() >= 3)
	{
		const FVector2D Pd = PlayerDemo(); const FName Src(TEXT("RelicN032Slow"));
		for (AActor* E : Hb->GetLivingEnemies())
		{
			if (FVector2D::Distance(Demo(GetVisualCenter(E)), Pd) >= 70) continue;
			UARStatsBlueprintLibrary::RemoveStatModifiersBySource(E, EARModifierSourceCategory::Relic, Src);
			FARStatModifierSpec Spec; Spec.StatType = EARStatType::MoveSpeed; Spec.Operation = EARStatModifierOperation::AdditivePercent;
			Spec.Value = -20; Spec.Duration = .2f; Spec.Source.Category = EARModifierSourceCategory::Relic; Spec.Source.SourceId = Src;
			bool bOk = false; UARStatsBlueprintLibrary::ApplyStatModifier(E, Spec, bOk);
		}
	}
	// 장판 둔화(시연 N079 update: slowE(o, .6, .2))
	if (Hb)
	{
		for (const FARRelicZone& Z : Zones)
		{
			if (Z.SlowPercent <= 0.f || Z.T >= Z.D) continue;
			const FName SourceId(*FString::Printf(TEXT("RelicZoneSlow.%d"), Z.Id));
			for (AActor* E : Hb->GetLivingEnemies())
			{
				if (FVector2D::Distance(Demo(GetVisualCenter(E)), Z.P) >= Z.R) continue;
				UARStatsBlueprintLibrary::RemoveStatModifiersBySource(E, EARModifierSourceCategory::Relic, SourceId);
				FARStatModifierSpec Spec; Spec.StatType = EARStatType::MoveSpeed; Spec.Operation = EARStatModifierOperation::AdditivePercent;
				Spec.Value = -Z.SlowPercent; Spec.Duration = .2f; Spec.Source.Category = EARModifierSourceCategory::Relic; Spec.Source.SourceId = SourceId;
				bool bOk = false; UARStatsBlueprintLibrary::ApplyStatModifier(E, Spec, bOk);
			}
		}
	}
	Zones.RemoveAll([](const FARRelicZone& Z) { return Z.T >= Z.D; });

	// 날아가는 것(flyers)
	for (int32 I = 0; I < Flyers.Num(); ++I)
	{
		FARRelicFlyer& F = Flyers[I];
		F.T += Dt;
		if (F.T < 0) continue;
		const double K = FMath::Min(1.0, F.T / F.Dur), E2 = Ease(K);
		if (AActor* Tg = F.Target.Get()) { F.LastTo = Demo(GetVisualCenter(Tg)); F.LastTo.Y -= 8; }
		if (F.ToFn) { FVector2D To; if (F.ToFn(To)) F.LastTo = To; }
		F.Cur = FVector2D(Lerp(F.Start.X, F.LastTo.X, E2), Lerp(F.Start.Y, F.LastTo.Y, E2) - FMath::Sin(K * PI) * F.H);
		F.bHasCur = true;
		F.Trail.Add(F.Cur); if (F.Trail.Num() > 8) F.Trail.RemoveAt(0);
		if (K >= 1)
		{
			FARRelicFlyer Done = MoveTemp(Flyers[I]);
			Flyers.RemoveAt(I--);
			if (Done.OnArrive) RunRelicCallback(Done.OnHitDamageScale, [&]() { Done.OnArrive(Done); });
		}
	}

	// 줍는 것(engine.js: magnet이면 초당 160px로 끌려옴, 14px 안이면 주움)
	{
		const FVector2D Pd = PlayerDemo();
		for (int32 I = 0; I < Pickups.Num(); ++I)
		{
			FPickup& Pk = Pickups[I]; Pk.T += Dt;
			const double D = FVector2D::Distance(Pk.P, Pd);
			if (Pk.Magnet > 0 && D < Pk.Magnet && D > 0) { Pk.P.X += (Pd.X - Pk.P.X) / D * 160 * Dt; Pk.P.Y += (Pd.Y + 6 - Pk.P.Y) / D * 160 * Dt; }
			if (D < 14)
			{
				const FARRelicFxLocationDelegate Cb = Pk.OnTake; const FVector At = World(Pk.P, 0);
				Pickups.RemoveAt(I--);
				Cb.ExecuteIfBound(At);
				continue;
			}
			if (Pk.T >= Pk.Life) Pickups.RemoveAt(I--);
		}
	}
	// 불꽃 실(builds.js N097.tick: 움직이면 0.04초마다 발밑 +12에 점, 2초)
	if (bFireThread && Hb)
	{
		ThreadAcc += Dt;
		if (Hb->IsPlayerMoving() && ThreadAcc >= .04) { ThreadAcc = 0; const FVector2D Pd = PlayerDemo(); FThreadPt Tp; Tp.P = FVector2D(Pd.X, Pd.Y + 12); FireThread.Add(Tp); }
		for (FThreadPt& Tp : FireThread) Tp.T += Dt;
		FireThread.RemoveAll([](const FThreadPt& Tp) { return Tp.T >= 2; });
	}
	for (auto It = ThreadBurn.CreateIterator(); It; ++It) if (!It.Key().IsValid() || (It.Value() -= Dt) <= 0) It.RemoveCurrent();
	// 잔상(시연 silhouette·shade: 0.4초 동안 흐려짐)
	for (int32 I = 0; I < Ghosts.Num(); ++I)
	{
		FGhost& G = Ghosts[I]; G.T += Dt; const double K = FMath::Min(1.0, G.T / G.D);
		if (UMaterialInstanceDynamic* M = G.Solid.Get()) M->SetScalarParameterValue(TEXT("TintAlpha"), FMath::Pow((float)FMath::Max(0.0, FMath::Lerp(G.S0, G.S1, K)), 1.5f));
		if (UMaterialInstanceDynamic* M = G.Shade.Get()) M->SetScalarParameterValue(TEXT("TintAlpha"), FMath::Pow((float)FMath::Max(0.0, FMath::Lerp(G.H0, G.H1, K)), 1.5f));
		if (G.T >= G.D) { if (AActor* A = G.Actor.Get()) A->Destroy(); Ghosts.RemoveAt(I--); }
	}
	// 성벽(N104): 26px 안 적 투사체 막기
	Walls.RemoveAll([this](const FWall& W) { return W.End <= Now(); });
	if (Walls.Num())
		for (AActor* Pj : EnemyProjectiles())
		{
			const FVector2D Pp = Demo(Pj->GetActorLocation());
			for (const FWall& W : Walls) if (FVector2D::Distance(Pp, W.P) <= 26) { FxShards(Pj->GetActorLocation(), 0, 0, 6, TEXT("#c8b898"), 50, .25f); Pj->Destroy(); break; }
		}
	TickN123(Dt);
	TickRemain3(Dt);
	UpdateStealthLook(Dt);
	// 롱고미니아드: 박힌 동안 100px 안 적을 초당 30px로 끌어모음 + 흙먼지
	if (bLance && LanceEnd <= Now()) bLance = false;
	if (bLance && Hb)
		for (AActor* E : Hb->GetLivingEnemies())
		{
			const FVector2D Ed = Demo(E->GetActorLocation()); const double D = FVector2D::Distance(Ed, LanceP);
			if (D >= 100 || D <= 14) continue;
			FVector W = World(Ed + (LanceP - Ed) / D * 30 * Dt, 0); W.Z = E->GetActorLocation().Z; E->SetActorLocation(W, true);
			if (Chance(.15)) AddParticle(FVector2D(Ed.X + Rnd(-4, 4), Ed.Y + 12), FVector2D((Ed.X - LanceP.X) * .3, 0), 0, .35, H(TEXT("#a89878")), 2);
		}
	// 돌진(시연 moveOverride)
	if (APawn* Pl = UGameplayStatics::GetPlayerPawn(this, 0))
		for (int32 I = 0; I < Dashes.Num(); ++I)
		{
			FDash& D = Dashes[I]; D.T += Dt; D.Acc += Dt;
			const double K = Ease(FMath::Min(1.0, D.T / D.D));
			FVector L = FMath::Lerp(D.Start, D.To, K); L.Z = Pl->GetActorLocation().Z;
			Pl->SetActorLocation(L, false, nullptr, ETeleportType::TeleportPhysics);
			if (D.Acc >= D.Every) { D.Acc = 0; SpawnPlayerGhostEx(Pl->GetActorLocation(), .3, D.After, .5, 0, FVector2D::ZeroVector, false); }
			if (D.T >= D.D)
			{
				const float DamageScale = D.OnHitDamageScale;
				TFunction<void()> Cb = MoveTemp(D.OnEnd);
				Dashes.RemoveAt(I--);
				if (Cb) RunRelicCallback(DamageScale, Cb);
			}
		}
	Links.RemoveAll([this](const FLink& L) { return L.Until <= Now(); });
	// 군기(builds.js N117.tick)·쇠뇌(vfx_v16 N101.tick)
	for (FBanner& Bn : Banners) { Bn.T -= Dt; Bn.A += Dt; }
	Banners.RemoveAll([](const FBanner& Bn) { return Bn.T <= 0; });
	if (Hb)
	{
		const FVector F = Hb->GetPlayerFacing(); const double FaceA = FMath::Atan2(-F.X, F.Y);
		if (!bXbInit) { XbAng = FaceA; bXbInit = true; }
		XbKick = FMath::Max(0.0, XbKick - Dt * 25);
		if (!(XbKick > 0)) { double D = FaceA - XbAng; while (D > PI) D -= 6.283; while (D < -PI) D += 6.283; XbAng += D * FMath::Min(1.0, Dt * 12); }
	}
	// 투사체(projs)
	const TArray<AActor*> Living = Hb ? Hb->GetLivingEnemies() : TArray<AActor*>();
	for (int32 I = 0; I < Projectiles.Num(); ++I)
	{
		FARRelicProjectile& P = Projectiles[I];
		P.Life -= Dt;
		P.Trail.Add(P.P); if (P.Trail.Num() > 6) P.Trail.RemoveAt(0);
		P.P += P.V * Dt;
		for (AActor* E : Living)
		{
			if (Projectiles[I].Hit.Contains(E) || !IsValid(E)) continue;
			const FVector2D EP = Demo(GetVisualCenter(E));
			if (FMath::Sqrt(FMath::Square(EP.X - Projectiles[I].P.X) + FMath::Square(EP.Y - 6 - Projectiles[I].P.Y)) < Projectiles[I].R)
			{
				Projectiles[I].Hit.Add(E);
				TFunction<void(AActor*)> Cb = Projectiles[I].OnHit;
				if (Cb) RunRelicCallback(Projectiles[I].OnHitDamageScale, [&]() { Cb(E); });
				// 관통하지 않으면 한 대상에 맞고 끝(시연 pierce 기본 false)
				if (Projectiles.IsValidIndex(I) && !Projectiles[I].bPierce) { Projectiles[I].Life = 0; break; }
				if (!Projectiles.IsValidIndex(I)) break;
			}
		}
	}
	Projectiles.RemoveAll([](const FARRelicProjectile& P) { return P.Life <= 0; });

	// 입자(parts)
	for (FARRelicParticle& Q : Particles) { Q.T += Dt; Q.P += Q.V * Dt; Q.V.Y += Q.G * Dt; }
	Particles.RemoveAll([](const FARRelicParticle& Q) { return Q.T >= Q.Life; });
	// 효과(fx)
	for (FARRelicFxItem& F : GroundFx) F.T += Dt;
	GroundFx.RemoveAll([](const FARRelicFxItem& F) { return F.T >= F.D; });
	for (FARRelicFxItem& F : Fx) F.T += Dt;
	Fx.RemoveAll([](const FARRelicFxItem& F) { return F.T >= F.D; });
	// 죽은 적의 금 정리
	for (auto It = IceCracks.CreateIterator(); It; ++It) if (!It.Key().IsValid()) It.RemoveCurrent();
	UpdateTintOverlays();
}

// ---------------------------------------------------------------- 그리기

namespace
{
	struct FPaintScope
	{
		FARRelicPixelBuffer& B;
		FPaintScope(FARRelicPixelBuffer& InB, const FIntPoint& Off) : B(InB) { B.OffsetX = Off.X; B.OffsetY = Off.Y; B.Alpha = 1.f; B.ClearClip(); }
		~FPaintScope() { B.OffsetX = 0; B.OffsetY = 0; B.Alpha = 1.f; B.ClearClip(); }
	};
}

void UARRelicVfxSubsystem::PaintGround(AARRelicPixelLayer& Layer)
{
	FARRelicPixelBuffer& B = Layer.GetBuffer();
	FPaintScope Scope(B, Layer.GetDemoOffset());
	// 장판(시연 zones → under). 기름 웅덩이는 시연에서 under에 그려 장판 뒤
	for (const FARRelicZone& Z : Zones) if (Z.Visual != EARRelicZoneVisual::OilPool) DrawZone(B, Z);
	for (const FARRelicZone& Z : Zones) if (Z.Visual == EARRelicZoneVisual::OilPool) DrawZone(B, Z);
	for (const FARRelicFxItem& F : GroundFx) { if (F.Draw) F.Draw(B, F.T / F.D, F.T); B.Alpha = 1.f; }
	if (BowlLevel > 0)
	{
		const FVector2D Bw = Demo(BowlAt); const double T0 = B.Time; const double R = BowlLevel == 1 ? 70 : BowlLevel == 2 ? 120 : 140;
		const FPal St = Pal(TEXT("storm"));
		B.SwordRing(Bw.X, Bw.Y, R, H(TEXT("#6f9cf0")), .2, .38, 26, T0 * .25);
		const int32 N = BowlLevel * 12;
		for (int32 I = 0; I < N; ++I)
		{
			const double U = JsMod(I * 0.618, 1) * 6.283, RR = R * FMath::Sqrt(JsMod(I * 0.37, 1)), Q = JsMod(T0 * 1.6 + I * .13, 1);
			const double X = Bw.X + FMath::Cos(U) * RR, Y = Bw.Y + FMath::Sin(U) * RR * .38 - 30 + Q * 30;
			B.Rect(X, Y, 1, 4, St.C[2]); if (Q > .9) B.Rect(X - 1, Bw.Y + FMath::Sin(U) * RR * .38, 3, 1, St.C[1]);
		}
		if (const UARRelicPixelSpriteSet::FDecoded* S = SpriteSet ? SpriteSet->Find(TEXT("SilverBowl")) : nullptr)
			B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, Bw.X, Bw.Y - 2);
	}
	if (PlayerMarkers.FindRef(TEXT("N010")) > 0) BrickRing(B, false);
	{
		const FVector2D Pu = PlayerDemo();
		if (const float* Cn = MarkerValues.Find(TEXT("N049")))
		{
			const int32 N = (int32)*Cn; const FPal Go = Pal(TEXT("gold"));
			for (int32 I = 0; I < N; ++I)
			{
				const double A = B.Time * 1.8 + (double)I / FMath::Max(1, N) * 6.283, Sn = FMath::Sin(A); if (Sn >= 0) continue;
				const double X = Pu.X + FMath::Cos(A) * 13, Y = Pu.Y + 4 + Sn * 5; const int32 W = FMath::Abs(FMath::Cos(B.Time * 6 + I)) > .5 ? 3 : 1;
				B.Rect(X - (W - 1) / 2.0, Y - 1, W, 3, Go.C[1]); B.Rect(X - (W - 1) / 2.0, Y - 1, 1, 1, Go.C[2]);
			}
		}
		if (bLance)
		{
			// vfx_v9 N121.under: 화면 위에서 박힌 자리까지 금빛 기둥 3단 + 올라가는 빛 + 칼 고리 + 박힌 성창
			const FPal Go = Pal(TEXT("gold")); const double T0 = -B.OffsetY, X = LanceP.X, Y = LanceP.Y;
			B.Rect(X - 6, T0, 12, Y + 4 - T0, Go.C[0]); B.Rect(X - 4, T0, 8, Y + 4 - T0, Go.C[1]); B.Rect(X - 1, T0, 3, Y + 4 - T0, Go.C[2]);
			for (int32 K = 0; K < 6; ++K) { const double Q = JsMod(B.Time * .9 + K / 6.0, 1); B.Rect(X - 10 + (K * 7) % 20, Y - Q * 120, 2, 2, Q < .5 ? Go.C[2] : Go.C[1]); }
			B.SwordRing(X, Y + 6, 50, H(TEXT("#ffe27a")), .15, .38, 22, B.Time * .5);
			if (const UARRelicPixelSpriteSet::FDecoded* S = SpriteSet ? SpriteSet->Find(TEXT("LancePlanted")) : nullptr) B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, X, Y + 8, 0, -1, .5, 1);
		}
		DrawN123(B, false);
		DrawRemain3(B, false);
		// vfx_v14 N072.underPlayer: 분필 원이 그려지고(0.3초) 다 그려지면 십자 4개
		if (const double Until = MarkerUntil.FindRef(TEXT("N072")); Until > Now())
		{
			const double K = FMath::Min(1.0, (Now() - (Until - 3)) / .3), R = 16, A0 = -PI / 2, Span = 6.283 * K; const int32 N = (int32)FMath::CeilToDouble(Span * R);
			for (int32 I = 0; I <= N; ++I) { const double U = N ? (double)I / N : 0, A = A0 + Span * U; const int32 Th = U < .2 || U > .85 ? 1 : 2; B.Rect(Pu.X + FMath::Cos(A) * R, Pu.Y + 12 + FMath::Sin(A) * R * .4, Th, 1, U > .6 ? H(TEXT("#ffffff")) : H(TEXT("#d8d8e0"))); }
			if (K >= 1) for (int32 I = 0; I < 4; ++I) { const double A = I / 4.0 * 6.283 + .4, X = Pu.X + FMath::Cos(A) * 11, Y = Pu.Y + 12 + FMath::Sin(A) * 4; B.Rect(X - 1, Y, 3, 1, H(TEXT("#e8e8f0"))); B.Rect(X, Y - 1, 1, 3, H(TEXT("#e8e8f0"))); }
		}
		// relics_v7 N082.underPlayer: 박차 불꽃
		if (MarkerUntil.FindRef(TEXT("N082")) > Now())
			for (int32 K = 0; K < 2; ++K) B.Rect(Pu.X - 4 + K * 8, Pu.Y + 12, 2, 2, ((int32)FMath::FloorToDouble(B.Time * 12) + K) % 2 ? H(TEXT("#ffcf5a")) : H(TEXT("#b8783a")));
		// builds.js N097.under: 불꽃 실
		for (const FThreadPt& Tp : FireThread)
		{
			B.Alpha = (float)(1 - Tp.T / 2);
			B.Rect(Tp.P.X - 1, Tp.P.Y, 3, 1, ((int32)FMath::FloorToDouble(B.Time * 12 + Tp.P.X)) % 2 ? H(TEXT("#ff9a3a")) : H(TEXT("#ffd77a")));
			if ((int32)FMath::FloorToDouble(Tp.P.X) % 3 == 0) B.Rect(Tp.P.X, Tp.P.Y - 2 - JsMod(B.Time * 10 + Tp.P.X, 3), 1, 2, H(TEXT("#ffcf5a")));
			B.Alpha = 1.f;
		}
		// relics_v7 N068.underPlayer: 스태미나 25% 이하면 땀방울
		if (PlayerMarkers.FindRef(TEXT("N068")) > 0 && Hub.IsValid() && Hub->GetPlayerStaminaFraction() <= .25)
			for (int32 K = 0; K < 2; ++K) B.Rect(Pu.X - 6 + K * 12, Pu.Y - 6 + JsMod(B.Time * 20 + K * 5, 10), 1, 2, H(TEXT("#9cd8ff")));
		// vfx_v12 N032.under: 혼불 3개 이상이면 70px 띠와 떨어지는 빛 가루
		if (PlayerMarkers.FindRef(TEXT("N032")) > 0 && Hub.IsValid() && Hub->GetWispCount() >= 3)
		{
			B.SwordRing(Pu.X, Pu.Y + 8, 70, H(TEXT("#a58cf0")), .25, .4, 24, B.Time * .3);
			for (int32 K = 0; K < 8; ++K) { const double Q = JsMod(B.Time * .5 + K / 8.0, 1), A = K * 2.4; B.Rect(Pu.X + FMath::Cos(A) * 50 * (K % 3 + 1) / 3, Pu.Y + 8 + FMath::Sin(A) * 20 - 20 + Q * 20, 1, 2, H(TEXT("#cdb8ff"))); }
		}
		// relics_v7 S11_5.underPlayer: 합창 중 발밑 금빛 칼 고리
		if (Hub.IsValid() && Hub->IsChorusActive()) B.SwordRing(Pu.X, Pu.Y + 12, 18, H(TEXT("#f2e6b8")), .2, .4, 12, B.Time * 2);
		// builds.js N117.under: 2m 안 군기 → 플레이어 점선
		for (const FBanner& Bn : Banners)
			if (FVector2D::Distance(Bn.P, Pu) < 64)
			{
				B.Alpha = .5f;
				const FVector2D A(Bn.P.X, Bn.P.Y - 18), Bb(Pu.X, Pu.Y - 4); const double L = FVector2D::Distance(A, Bb); const int32 N = FMath::Max(1, (int32)FMath::FloorToDouble(L / 4));
				for (int32 I = 0; I <= N; ++I) B.Rect(FMath::Lerp(A.X, Bb.X, (double)I / N) - .5, FMath::Lerp(A.Y, Bb.Y, (double)I / N) - .5, 1, 1, H(TEXT("#ffd77a")));
				B.Alpha = 1.f;
			}
		if ((XbHoldUntil > Now() || XbShowUntil > Now()) && FMath::Sin(XbAng) < -.3) DrawHeldCrossbow(B);
	}
	if (PlayerMarkers.FindRef(TEXT("N119")) > 0)
	{
		// vfx_v11 N119.under(최종): 비 26줄 + 끊기지 않는 바람 줄기 5개
		const FVector2D Pl = PlayerDemo(); const double T0 = B.Time, R = 64; const FPal St = Pal(TEXT("storm"));
		for (int32 I = 0; I < 26; ++I)
		{
			const double U = JsMod(I * 0.618, 1) * 6.283, RR = R * FMath::Sqrt(JsMod(I * 0.37, 1)), Q = JsMod(T0 * 2.2 + I * .13, 1);
			const double X = Pl.X + FMath::Cos(U) * RR, GY = Pl.Y + 8 + FMath::Sin(U) * RR * .38, YY = GY - 36 + Q * 36;
			B.Rect(X, YY, 1, 4, St.C[2]); if (Q > .9) B.Rect(X - 1, GY, 3, 1, St.C[1]);
		}
		for (int32 I = 0; I < 5; ++I) B.WindStreak(Pl.X, Pl.Y + 4, 40 + (I % 3) * 9, T0 * 2.6 + I * 1.256, .8, St.C);
	}
	UARRelicCombatHub* Hb = Hub.Get();
	if (!Hb) return;
	const double T = B.Time;
	// 적 발밑(underEnemy): 서리 꽃(relics_v7 B_FROST), 사냥감 고리(B_PREY)
	for (AActor* E : Hb->GetLivingEnemies())
	{
		const FVector2D P = Demo(GetVisualCenter(E));
		if (const FARRelicEnemyState* S = Hb->GetEnemyStatesNative().Find(E))
		{
			const int32 N = S->Chill;
			if (N > 0)
			{
				const double R = 3 + N * 2;
				for (int32 K = 0; K < 6; ++K)
				{
					const double A = K / 6.0 * 6.28 + .3;
					B.Rect(P.X + FMath::Cos(A) * R - 1, P.Y + 12 + FMath::Sin(A) * R * .4 - 1, 2, 2, K % 2 ? H(TEXT("#cfe8ff")) : H(TEXT("#8ab8e8")));
				}
				B.Rect(P.X - 1, P.Y + 11, 3, 2, H(TEXT("#ffffff")));
			}
		}
		if (PlayerMarkers.FindRef(TEXT("N110")) > 0)
			if (const int32 N = Hb->GetTargetCounter(TEXT("N110"), E))
			{
				// vfx_v11 clockFace(e.x, e.y + 12, n, 종이 울리기 전이면 깜빡)
				const bool bGlow = ClockPendingUntil > Now() && (int32)FMath::FloorToDouble(T * 8) % 2; const FPal Go = Pal(TEXT("gold")); const double X = P.X, Y = P.Y + 12, R = 10;
				for (int32 I = 0; I < 12; ++I) { const double A = I / 12.0 * 6.283; B.Rect(X + FMath::Cos(A) * R - (I % 3 ? 0 : 1), Y + FMath::Sin(A) * R * .45, I % 3 ? 1 : 2, 1, bGlow ? Go.C[2] : (I % 3 ? Go.C[0] : Go.C[1])); }
				const double A = -PI / 2 + FMath::Min(N, 3) / 3.0 * 6.283 + (bGlow ? FMath::Sin(T * 30) * .05 : 0);
				for (int32 Q = 0; Q < 8; ++Q) B.Rect(X + FMath::Cos(A) * Q, Y + FMath::Sin(A) * Q * .45, 1, 1, Q > 5 ? Go.C[2] : Go.C[1]);
				B.Rect(X - 1, Y - 1, 2, 2, Go.C[2]);
			}
		if (Hb->IsPrey(E))
		{
			B.SwordRing(P.X, P.Y + 11, 11, H(TEXT("#c8a878")), .15, .4, 10, T);
			B.Rect(P.X - 1, P.Y + 9, 3, 3, H(TEXT("#e0302a")));
		}
	}
}

void UARRelicVfxSubsystem::DrawZone(FARRelicPixelBuffer& B, const FARRelicZone& Z) const
{
	const double T = B.Time, X = Z.P.X, Y = Z.P.Y;
	switch (Z.Visual)
	{
	case EARRelicZoneVisual::BurningGround:
	{
		// vfx_v12 S01_2.kill
		const FPal W = Pal(TEXT("fireW"));
		const double Fade = FMath::Min(1.0, (Z.D - Z.T) / .4);
		B.Alpha = (float)(.55 * Fade); B.Ellipse(X, Y + 6, 24, 6, H(TEXT("#2a1a10"))); B.Alpha = 1.f;
		for (int32 I = 0; I < 5; ++I) { const double A = I / 5.0 * 6.283 + .4; B.Flame(X + FMath::Cos(A) * 15, Y + 7 + FMath::Sin(A) * 5, 9 * Fade + 2, 4, W.C, I * 1.7); }
		B.Flame(X, Y + 8, 12 * Fade + 2, 5, W.C, 9);
		break;
	}
	case EARRelicZoneVisual::IceFootprints:
	{
		// vfx_v14 N057.dodge
		const FPal I = Pal(TEXT("ice"));
		B.Alpha = (float)(Z.T < 1.6 ? 1.0 : (Z.D - Z.T) / .4);
		const double Feet[2][2] = { { -4, 1 }, { 4, -1 } };
		for (const auto& D : Feet)
		{
			const double FX = X + D[0], FY = Y + D[1];
			B.Rect(FX - 1, FY - 2, 3, 4, I.C[1]); B.Rect(FX - 2, FY - 3, 1, 1, I.C[1]); B.Rect(FX, FY - 4, 1, 1, I.C[1]); B.Rect(FX + 2, FY - 3, 1, 1, I.C[1]);
			B.Rect(FX - 1, FY + 2, 3, 1, I.C[0]); B.Rect(FX - 1, FY - 2, 1, 1, I.C[2]);
		}
		if ((int32)FMath::FloorToDouble(Z.T * 6) % 2) B.Rect(X + 4, Y - 3, 1, 1, H(TEXT("#ffffff")));
		B.Alpha = 1.f;
		break;
	}
	case EARRelicZoneVisual::InkPool:
	{
		// relics_v7 N079
		if (const UARRelicPixelSpriteSet::FDecoded* S = SpriteSet ? SpriteSet->Find(TEXT("InkPool")) : nullptr)
			B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, X, Y, 0, FMath::Min(1.0, (Z.D - Z.T) * 2));
		for (int32 K = 0; K < 3; ++K) B.Rect(X - 14 + K * 12, Y - 2 - JsMod(Z.T * 6 + K, 4), 2, 2, H(TEXT("#cfe8ff")));
		break;
	}
	case EARRelicZoneVisual::OilPool:
	{
		// relics_v7 N083.under
		if (const UARRelicPixelSpriteSet::FDecoded* S = SpriteSet ? SpriteSet->Find(TEXT("OilPool")) : nullptr)
			B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, X, Y, 0, FMath::Min(1.0, (Z.D - Z.T) * 2));
		break;
	}
	case EARRelicZoneVisual::CometCrater:
	{
		// vfx_v11 N115 zone
		const double A = FMath::Min(1.0, (Z.D - Z.T) * 2);
		B.Alpha = (float)(.6 * A); B.Ellipse(X, Y + 4, 22, 7, H(TEXT("#2a1a10"))); B.Alpha = 1.f;
		DrawCrack(B, X, Y + 4, A, 30);
		if (Z.T < 1.3)
		{
			const FPal Fi = Pal(TEXT("fire"));
			for (int32 I = 0; I < 5; ++I) { const double Aa = I / 5.0 * 6.283 + .5; B.Flame(X + FMath::Cos(Aa) * 14, Y + 6 + FMath::Sin(Aa) * 5, 7 * (1 - Z.T / 1.6) + 2, 3, Fi.C, I * 1.3); }
		}
		break;
	}
	case EARRelicZoneVisual::Fog:
	{
		// vfx_v12 N098.draw: 8뭉치 gasCycle(PAL_FOG), 시작 0.2초·끝 0.6초 서서히
		const double Fade = FMath::Min3(1.0, (Z.D - Z.T) / .6, Z.T / .2);
		static const FColor FogPal[3] = { H(TEXT("#7a7e8a")), H(TEXT("#a8acb8")), H(TEXT("#d8dce6")) };
		for (int32 I = 0; I < Z.Spots.Num(); ++I)
		{
			const FVector& Sp = Z.Spots[I];
			const double Cx = X + FMath::Cos(Sp.X) * Sp.Y * Z.R, Cy = Y + FMath::Sin(Sp.X) * Sp.Y * Z.R * .4;
			const double Q = JsMod(T * .55 + I * .37, 1), Rr = Sp.Z * (.45 + Q * .7);
			B.Alpha = (float)(.6 * Fade * (Q < .2 ? Q / .2 : Q > .7 ? (1 - Q) / .3 : 1));
			B.Puff(Cx + FMath::Sin(I * 3 + T) * 2, Cy - Q * 10, Rr, FogPal, I);
			B.Alpha = 1.f;
		}
		break;
	}
	case EARRelicZoneVisual::CloudThread:
	{
		// builds.js N047.draw: lineDots(a, b, '#e8e8f0', 4, 2), 1 - t/d
		if (Z.Spots.Num() < 1) break;
		const FVector2D A(X, Y), Bb(Z.Spots[0].X, Z.Spots[0].Y); const double L = FVector2D::Distance(A, Bb); const int32 N = FMath::Max(1, (int32)FMath::FloorToDouble(L / 4));
		B.Alpha = (float)(1 - Z.T / Z.D);
		for (int32 I = 0; I <= N; ++I) B.Rect(FMath::Lerp(A.X, Bb.X, (double)I / N) - 1, FMath::Lerp(A.Y, Bb.Y, (double)I / N) - 1, 2, 2, H(TEXT("#e8e8f0")));
		B.Alpha = 1.f;
		break;
	}
	case EARRelicZoneVisual::GroundCrack:
	{
		B.Alpha = (float)(1 - Z.T / Z.D);
		for (int32 I = 0; I < 6; ++I) { const double Ang = I / 6.0 * 6.28 + .4; for (double Q = 4; Q < 50; Q += 3) B.Rect(X + FMath::Cos(Ang + FMath::Sin(Q) * .2) * Q, Y + FMath::Sin(Ang) * Q * .4, 2, 1, H(TEXT("#2c2923"))); }
		B.Alpha = 1.f;
		break;
	}
	case EARRelicZoneVisual::HexLamp:
	{
		// vfx_v13 N088.draw + lampBeam
		const double Drop = FMath::Min(1.0, Z.T / .2), Len = 110 * FMath::Clamp((Z.T - .1) / .2, 0.0, 1.0) * FMath::Min(1.0, (Z.D - Z.T) / .3);
		if (Len > 0)
			for (int32 I = 0; I < 6; ++I)
			{
				const double A = I / 6.0 * 6.28 + Z.T * 1.2, C = FMath::Cos(A), S = FMath::Sin(A) * .8, Bx = X, By = Y - 6;
				for (double D = 6; D < Len; D += 1)
				{
					const int32 W = FMath::Max(0, (int32)FPB::JsRound(2.6 * (1 - D / Len))); const double Px = Bx + C * D, Py = By + S * D;
					B.Rect(Px - S * (W + 1), Py + C * (W + 1) * .5, 1, 1, H(TEXT("#c8a050"))); B.Rect(Px + S * (W + 1), Py - C * (W + 1) * .5, 1, 1, H(TEXT("#c8a050")));
					for (int32 Q = -W; Q <= W; ++Q) B.Rect(Px - S * Q, Py + C * Q * .5, 1, 1, Q == 0 ? H(TEXT("#fff8e0")) : H(TEXT("#ffe9b0")));
				}
				if ((int32)FMath::FloorToDouble(T * 12) % 2) B.Rect(Bx + C * Len - 1, By + S * Len - 1, 3, 3, H(TEXT("#fff8e0")));
			}
		if (const UARRelicPixelSpriteSet::FDecoded* Sp = SpriteSet ? SpriteSet->Find(TEXT("HexLamp")) : nullptr)
			B.Sprite(Sp->Pixels, Sp->SheetWidth, Sp->FrameWidth, Sp->Height, Sp->Frames, 0, X, Y - 6 - (1 - Drop) * 30);
		break;
	}
	case EARRelicZoneVisual::GuardStake:
	{
		const double A = FMath::Min(1.0, (Z.D - Z.T) * 2); const FPal Go = Pal(TEXT("gold"));
		B.SwordRing(X, Y, Z.R, H(TEXT("#e8b55e")), .2, .4, 24, T * .3);
		for (int32 I = 0; I < 4; ++I)
		{
			const double Q = T * .6 + I * 1.571, PX = X + FMath::Cos(Q) * Z.R, PY = Y + FMath::Sin(Q) * Z.R * .4;
			B.Rect(PX - 2, PY - 1, 5, 3, Go.C[0]); B.Rect(PX - 1, PY - 1, 3, 2, Go.C[2]);
		}
		if (const UARRelicPixelSpriteSet::FDecoded* S = SpriteSet ? SpriteSet->Find(TEXT("GuardStake")) : nullptr)
			B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, X, Y + 6 - (1 - FMath::Min(1.0, Z.T / .15)) * 30, 0, A, .5, 1);
		break;
	}
	case EARRelicZoneVisual::PoisonFog:
	{
		// vfx_v12 N015(3차 검수) gasCycle
		const FPal Po = Pal(TEXT("poison"));
		const double Fade = FMath::Min3(1.0, (Z.D - Z.T) / .5, Z.T / .3);
		for (int32 I = 0; I < Z.Spots.Num(); ++I)
		{
			const FVector& Sp = Z.Spots[I];
			const double SX = X + FMath::Cos(Sp.X) * Sp.Y * Z.R, SY = Y + FMath::Sin(Sp.X) * Sp.Y * Z.R * .42;
			const double Q = JsMod(T * .55 + I * .37, 1), RR = Sp.Z * (.45 + Q * .7);
			B.Alpha = (float)(.55 * Fade * (Q < .2 ? Q / .2 : Q > .7 ? (1 - Q) / .3 : 1));
			B.Puff(SX + FMath::Sin(I * 3 + T) * 2, SY - Q * 10, RR, Po.C, I);
			B.Alpha = 1.f;
		}
		break;
	}
	default: break;
	}
	(void)T;
}

void UARRelicVfxSubsystem::DrawIceBlock(FARRelicPixelBuffer& B, AActor* Enemy, const FVector2D& E, double FrozenAt)
{
	// vfx_v10 drawIceBlock
	const double T = B.Time;
	const FPal I = Pal(TEXT("ice"));
	const double X = (double)FPB::JsRound(E.X), Y = (double)FPB::JsRound(E.Y);
	const double K = FMath::Min(1.0, (T - FrozenAt) / .22), Cut = Y + 14 - K * 40;
	for (int32 Q = 0; Q < 9; ++Q)
	{
		const double A = Q / 9.0 * 6.28 + .4, R = 11 + (Q % 3) * 3, PX = X + FMath::Cos(A) * R, PY = Y + 14 + FMath::Sin(A) * R * .35;
		B.Rect(PX - 1, PY, 3, 1, I.C[1]); B.Rect(PX, PY - 1, 1, 3, I.C[1]); B.Rect(PX, PY, 1, 1, I.C[2]);
	}
	B.SetClipRect(X - 20, Cut, 40, 60);
	for (const TArray<FVector2D>& S : IceShards())
	{
		TArray<FVector2D> Pts; for (const FVector2D& P : S) Pts.Add(FVector2D(X + P.X, Y + P.Y));
		B.DrawShard(Pts, I.C, .8);
	}
	const double G = JsMod((T - FrozenAt) * .9, 1.4) - .2;
	if (K >= 1 && G > 0 && G < 1) { const double GX = X - 14 + G * 28; for (int32 Q = 0; Q < 22; ++Q) B.Rect(GX + Q * .4, Y - 16 + Q, 1, 1, H(TEXT("#ffffff"))); }
	B.ClearClip();
	if (K < 1) for (int32 Q = -11; Q < 12; Q += 2) B.Rect(X + Q, Cut + (Q % 4 == 0 ? -1 : 0), 2, 1, I.C[2]);
	if (K >= 1 && Chance(.08)) AddParticle(FVector2D(X + Rnd(-8, 8), Y - 18), FVector2D(Rnd(-4, 4), Rnd(-14, -8)), 0, .7, Chance(.5) ? I.C[2] : I.C[1], 1);
	if (const TArray<FARRelicIceCrack>* Cracks = IceCracks.Find(Enemy))
	{
		for (const FARRelicIceCrack& C : *Cracks)
		{
			const double KK = FMath::Min(1.0, (T - C.At) / .12);
			const int32 N = (int32)FMath::CeilToDouble(C.Pts.Num() * KK);
			for (int32 Q = 1; Q < N; ++Q) B.EdgeLine(C.Pts[Q - 1] + FVector2D(X, Y), C.Pts[Q] + FVector2D(X, Y), H(TEXT("#ffffff")));
		}
	}
}

void UARRelicVfxSubsystem::PaintOver(AARRelicPixelLayer& Layer)
{
	FARRelicPixelBuffer& B = Layer.GetBuffer();
	FPaintScope Scope(B, Layer.GetDemoOffset());
	const double T = B.Time;
	UARRelicCombatHub* Hb = Hub.Get();
	if (Hb)
	{
		// 적 위(overEnemy): 화면 위쪽 적부터(시연 y 정렬)
		TArray<AActor*> Enemies = Hb->GetLivingEnemies();
		Enemies.StableSort([](const AActor& A, const AActor& Bb) { return Demo(GetVisualCenter(&A)).Y < Demo(GetVisualCenter(&Bb)).Y; });
		const FPal Fire = FirePal(bWhiteFire);
		for (AActor* E : Enemies)
		{
			const FARRelicEnemyState* S = Hb->GetEnemyStatesNative().Find(E);
			if (!S) continue;
			const FVector2D P = Demo(GetVisualCenter(E));
			const int32 Id = EnemyId(E);
			// 불(B_FIRE, v9 drawBurning / drawEmbers)
			if (S->IgniteLeft > 0)
			{
				const double Fl[6][5] = { {-8, 12, 9, 4, 0}, {8, 12, 10, 4, 1.3}, {-3, 12, 14, 5, 2.4}, {4, 2, 11, 4, 3.1}, {-5, -2, 8, 3, 4.2}, {1, -8, 9, 3, 5.3} };
				for (const auto& L : Fl) B.Flame(P.X + L[0], P.Y + L[1], L[2], L[3], Fire.C, L[4] + Id * 7);
				if (Chance(.12)) AddParticle(FVector2D(P.X + Rnd(-8, 8), P.Y - 10), FVector2D(Rnd(-8, 8), Rnd(-45, -25)), 0, .5, Fire.C[2], 1);
			}
			else if (S->Ember > 0)
			{
				const int32 N = S->Ember;
				for (int32 I = 0; I < N; ++I) B.Flame(P.X - (N - 1) * 2.5 + I * 5, P.Y + 12, 4 + N * 1.5, 3, Fire.C, I * 2.1 + Id * 9);
			}
			// 전하(B_BOLT, sets.js drawSparks)
			if (S->ChargeLeft > 0)
			{
				for (int32 I = 0; I < 3; ++I)
				{
					if (((int32)FMath::FloorToDouble(T * 14) + I) % 3 == 0) continue;
					const double A = Rnd(0, 6.28), R = Rnd(6, 11), X = P.X + FMath::Cos(A) * R, Y = P.Y - 4 + FMath::Sin(A) * R * 1.2;
					B.Rect(X, Y, 2, 1, H(TEXT("#e6f0ff"))); B.Rect(X + 1, Y + 1, 1, 2, H(TEXT("#9cc8ff"))); B.Rect(X + 2, Y + 3, 2, 1, H(TEXT("#e6f0ff")));
				}
			}
			// 독(B_POISON, v9): 거품. 아래 몸 물들임(tintLower)은 적 그림 실루엣이 필요해 독 단계에서 붙인다
			if (S->Poison > 0)
			{
				for (int32 K = 0; K < FMath::Min(S->Poison, 5); ++K)
				{
					const double Q = JsMod(T * 1.1 + K / 5.0, 1), X = P.X - 8 + K * 4, Y = P.Y + 6 - Q * 18, Sz = Q < .7 ? 2 : 3;
					B.Rect(X, Y, Sz, Sz, Q < .5 ? H(TEXT("#a8e070")) : H(TEXT("#5a9a3a")));
					if (Q > .7) B.Rect(X + 1, Y + 1, 1, 1, H(TEXT("#d8f0b0")));
				}
			}
			// 빙결(B_FROST, v10)
			if (S->FrozenLeft > 0) DrawIceBlock(B, E, P, S->FrozenAt);
			if (PlayerMarkers.FindRef(TEXT("N016")) > 0 && Hb->GetWedgeTarget() == E)
				for (int32 K = 0; K < Hb->GetWedgeCount(); ++K)
				{
					// relics_v7 N016.overEnemy: 쌓일수록 길어지는 금
					B.Rect(P.X - 6 + K * 3, P.Y - 12 + (K % 2) * 3, 1, 5 + K, H(TEXT("#2c2923"))); B.Rect(P.X - 5 + K * 3, P.Y - 12 + (K % 2) * 3, 1, 2, H(TEXT("#e8e2cf")));
				}
			if (PlayerMarkers.FindRef(TEXT("N065")) > 0 && Hb->IsTargetMarked(TEXT("N065.Weak"), E))
			{
				// vfx_v14 N065.overEnemy: 꽂힌 바늘과 붉은 점
				const double X = P.X + 3, Y = P.Y - 10;
				for (int32 Q = 0; Q < 8; ++Q) B.Rect(X + Q, Y - Q, 1, 1, Q < 2 ? H(TEXT("#ffffff")) : H(TEXT("#c8c8d8")));
				B.Rect(X + 7, Y - 9, 2, 2, H(TEXT("#e0302a"))); if ((int32)FMath::FloorToDouble(T * 5) % 2) B.Rect(X + 8, Y - 9, 1, 1, H(TEXT("#ffd0c8")));
			}
			if (PlayerMarkers.FindRef(TEXT("N093")) > 0 && Hb->IsTargetMarked(TEXT("N093.Armor"), E))
			{
				// relics_v7 N093.overEnemy: 깨진 갑옷 조각
				B.Rect(P.X - 8, P.Y - 6, 4, 2, H(TEXT("#5a5a66"))); B.Rect(P.X + 4, P.Y - 2, 4, 2, H(TEXT("#5a5a66"))); B.Rect(P.X - 2, P.Y + 2, 1, 5, H(TEXT("#2c2923")));
			}
			if (PlayerMarkers.FindRef(TEXT("N022")) > 0 && Hb->IsPrey(E) && (int32)FMath::FloorToDouble(T * 3) % 2)
			{
				// relics_v7 N022.overEnemy: 사냥감 옆 렌즈 반짝임
				B.Rect(P.X + 8, P.Y - 12, 3, 3, H(TEXT("#e6f0ff"))); B.Rect(P.X + 9, P.Y - 11, 1, 1, H(TEXT("#2c2923")));
			}
			if (PlayerMarkers.FindRef(TEXT("N105")) > 0 && Hb->IsTargetMarked(TEXT("N105.Star"), E))
			{
				// vfx_v13 star5(e.x, e.y + 12, 6, t * 2, PAL.gold)
				const FPal Go = Pal(TEXT("gold")); TArray<FVector2D> Pts;
				for (int32 I = 0; I < 10; ++I) { const double A = T * 2 + I / 10.0 * 6.283 - PI / 2, Rr = I % 2 ? 6 * .45 : 6; Pts.Add(FVector2D(P.X + FMath::Cos(A) * Rr, P.Y + 12 + FMath::Sin(A) * Rr * .6)); }
				B.DrawShard(Pts, Go.C);
			}
			if (PlayerMarkers.FindRef(TEXT("N056")) > 0 && Hb->IsTargetMarked(TEXT("N056.Bleed"), E))
			{
				for (int32 Q = 0; Q < 3; ++Q)
				{
					const double K = JsMod(T * 1.6 + Q / 3.0, 1), X = P.X - 5 + Q * 5, Y = P.Y - 4 + K * 16;
					B.Rect(X, Y, 1, 2, H(TEXT("#c0302a"))); if (K > .1) B.Rect(X, Y - 1, 1, 1, H(TEXT("#ff6a5a")));
				}
				B.Ellipse(P.X, P.Y + 13, 5, 2, H(TEXT("#7a1d1d"))); B.Rect(P.X - 2, P.Y + 12, 2, 1, H(TEXT("#c0302a")));
			}
		}
		// 물들임 물방울(vfx_v9 N103.overEnemy: 부식 잉크 방울 2개)
		for (const auto& Tn : Tints)
		{
			AActor* E = Tn.Key.Key.Get();
			if (!E || !Tn.Value.bDrip || Tn.Value.Until <= Now()) continue;
			const FVector2D P = Demo(GetVisualCenter(E));
			for (int32 K = 0; K < 2; ++K) { const double Q = JsMod(T * 1.5 + K * .5, 1); B.Rect(P.X - 4 + K * 7, P.Y + 2 + Q * 10, 1, 2 + (double)FPB::JsRound(Q * 2), H(TEXT("#6a3a8a"))); }
		}
	}
	// 플레이어 위(overPlayer)
	const FVector2D Pl = PlayerDemo();
	if (const int32* Wick = PlayerMarkers.Find(TEXT("N076")))
	{
		// vfx_v12 N076.overPlayer: 솜 심지 초
		const double X = Pl.X + 11, Y = Pl.Y + 2;
		B.Rect(X - 1, Y - 5, 3, 7, H(TEXT("#e8e2cf"))); B.Rect(X - 1, Y - 5, 1, 7, H(TEXT("#fff8e8"))); B.Rect(X - 2, Y + 2, 5, 1, H(TEXT("#8a6a40")));
		if (*Wick > 0) B.Flame(X, Y - 6, 6, 3, Pal(TEXT("fire")).C, 2);
	}
	if (PlayerMarkers.FindRef(TEXT("N010")) > 0) BrickRing(B, true);
	if (Hb)
	{
		const double Hp = Hb->GetPlayerHealthFraction();
		if (PlayerMarkers.FindRef(TEXT("N038")) > 0 && 1 - Hp >= .1)
		{
			// vfx_v13 N038.overPlayer: 잃은 체력만큼 붉은 끈이 몸을 감으며 나부낌
			const double Lost = 1 - Hp; const int32 N = (int32)FPB::JsRound(6 + Lost * 22);
			for (int32 I = 0; I < N; ++I)
			{
				const double U = (double)I / N, A = T * 2.2 + U * 5.5, R = 9 + U * 4, X = Pl.X + FMath::Cos(A) * R, Y = Pl.Y + 2 + FMath::Sin(A) * R * .45 - U * 6 + FMath::Sin(T * 7 + U * 9) * 1.2;
				if (FMath::Sin(A) < -.1 && U > .1) continue;
				B.Rect(X, Y, 2, 1, U > .8 ? H(TEXT("#ff8a7a")) : U > .4 ? H(TEXT("#c0302a")) : H(TEXT("#7a1d1d")));
			}
		}
		if (PlayerMarkers.FindRef(TEXT("N062")) > 0 && Hp <= .5)
		{
			// vfx_v14 N062.overPlayer: 발 양옆 앞쪽 갈대 5개
			const int32 Dx[5] = { -12, -9, 9, 12, 14 };
			for (int32 I = 0; I < 5; ++I)
			{
				const double Bx = Pl.X + Dx[I], Base = Pl.Y + 16, Hh = 7 + (I % 2) * 3, Sw = FMath::Sin(T * 6 + I) * 2;
				for (int32 Q = 0; Q < Hh; ++Q) B.Rect(Bx + Sw * Q / Hh, Base - Q, 1, 1, Q > Hh - 3 ? H(TEXT("#c8a878")) : H(TEXT("#6a8a3a")));
				B.Rect(Bx + Sw - 1, Base - Hh - 1, 2, 2, H(TEXT("#a88858")));
			}
		}
		// buff_v8 S12_2.overPlayer: 핏빛 칼날이 몸 주위를 돎
		for (int32 K = 0, N = Hb->GetBloodBlades(); K < N; ++K)
		{
			const double A = T * 3 + (double)K / N * 6.28, X = Pl.X + FMath::Cos(A) * 14, Y = Pl.Y - 6 + FMath::Sin(A) * 7;
			B.Rect(X - 1, Y - 3, 2, 6, H(TEXT("#c0302a"))); B.Rect(X - 1, Y - 3, 2, 2, H(TEXT("#ff8a7a")));
		}
	}
	for (const FLink& L : Links)
	{
		// relics_v7 N099.over: 이어진 두 적 사이 점선
		if (!L.bDraw || L.Members.Num() < 2 || !L.Members[0].IsValid() || !L.Members[1].IsValid()) continue;
		const FVector2D A = Demo(GetVisualCenter(L.Members[0].Get())) + FVector2D(0, -6), Bb = Demo(GetVisualCenter(L.Members[1].Get())) + FVector2D(0, -6);
		const int32 N = FMath::Max(1, (int32)FMath::FloorToDouble(FVector2D::Distance(A, Bb) / 3));
		B.Alpha = .8f;
		for (int32 I = 0; I <= N; ++I) B.Rect(FMath::Lerp(A.X, Bb.X, (double)I / N) - .5, FMath::Lerp(A.Y, Bb.Y, (double)I / N) - .5, 1, 1, H(TEXT("#f2e6b8")));
		B.Alpha = 1.f;
	}
	if (const float* Cn = MarkerValues.Find(TEXT("N049")))
	{
		// vfx_v12 coinRing(front)
		const int32 N = (int32)*Cn; const FPal Go = Pal(TEXT("gold"));
		for (int32 I = 0; I < N; ++I)
		{
			const double A = T * 1.8 + (double)I / FMath::Max(1, N) * 6.283, Sn = FMath::Sin(A); if (Sn < 0) continue;
			const double X = Pl.X + FMath::Cos(A) * 13, Y = Pl.Y + 4 + Sn * 5; const int32 W = FMath::Abs(FMath::Cos(T * 6 + I)) > .5 ? 3 : 1;
			B.Rect(X - (W - 1) / 2.0, Y - 1, W, 3, Go.C[1]); B.Rect(X - (W - 1) / 2.0, Y - 1, 1, 1, Go.C[2]);
		}
	}
	for (const FWall& W : Walls)
		if (const UARRelicPixelSpriteSet::FDecoded* S = SpriteSet ? SpriteSet->Find(Now() - W.Born < .15 ? TEXT("DeployWallFolded") : TEXT("DeployWall")) : nullptr)
			B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, W.P.X, W.P.Y + 6, 0, FMath::Min(1.0, (W.End - Now()) * 3), .5, 1);
	DrawN123(B, true);
	DrawRemain3(B, true);
	if (Hb && Hb->IsPlayerStealthed())
		for (AActor* E : Hb->GetLivingEnemies())
		{
			// relics_v7 N124.overEnemy: 플레이어를 놓친 적 머리 위 물음표
			const FVector2D Ep = Demo(GetVisualCenter(E));
			B.Rect(Ep.X - 1, Ep.Y - 30, 3, 2, H(TEXT("#d8d4c8"))); B.Rect(Ep.X + 1, Ep.Y - 28, 1, 2, H(TEXT("#d8d4c8"))); B.Rect(Ep.X, Ep.Y - 25, 1, 1, H(TEXT("#d8d4c8")));
		}
	for (const FPickup& Pk : Pickups)
		if (const UARRelicPixelSpriteSet::FDecoded* S = SpriteSet ? SpriteSet->Find(Pk.Sprite) : nullptr)
			B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, Pk.P.X, Pk.P.Y + Pk.Oy + FPB::JsRound(FMath::Sin(Pk.T * 5)));
	if (Hb)
		for (const auto& Bn : ThreadBurn)
			if (AActor* E = Bn.Key.Get())
			{
				// builds.js N097.overEnemy: 실에 탄 적 발밑 불티
				const FVector2D P = Demo(GetVisualCenter(E));
				B.Rect(P.X - 3, P.Y + 4 - JsMod(T * 20, 8), 2, 3, H(TEXT("#ff9a3a"))); B.Rect(P.X + 3, P.Y + 2 - JsMod(T * 24, 8), 2, 3, H(TEXT("#ffd77a")));
			}
	for (const FBanner& Bn : Banners)
		if (const UARRelicPixelSpriteSet::FDecoded* S = SpriteSet ? SpriteSet->Find(TEXT("WarBanner")) : nullptr)
			B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, Bn.P.X + 4, Bn.P.Y + 2 - (1 - FMath::Min(1.0, Bn.A / .12)) * 20, 0, FMath::Min(1.0, Bn.T), .5, 1);
	if (PlayerMarkers.FindRef(TEXT("N032")) > 0)
	{
		// vfx_v12 drawLantern(P.x - 14, P.y - 22 + round(sin(t * 2) * 1.5))
		const double X = Pl.X - 14, Y = Pl.Y - 22 + FPB::JsRound(FMath::Sin(T * 2) * 1.5); const int32 Fl = (int32)FMath::FloorToDouble(T * 8) % 2; const FColor Fr = H(TEXT("#3a3040"));
		B.Rect(X - 3, Y - 6, 7, 1, Fr); B.Rect(X - 1, Y - 8, 3, 2, Fr); B.Rect(X - 3, Y + 4, 7, 1, Fr); B.Rect(X - 3, Y - 5, 1, 9, Fr); B.Rect(X + 3, Y - 5, 1, 9, Fr);
		B.Rect(X - 2, Y - 5, 5, 9, H(TEXT("#4a2f78"))); B.Rect(X - 1, Y - 3 + Fl, 3, 5 - Fl, H(TEXT("#a58cf0"))); B.Rect(X, Y - 2 + Fl, 1, 2, H(TEXT("#ffffff")));
	}
	if (PlayerMarkers.FindRef(TEXT("N059")) > 0)
	{
		// builds.js N059.overPlayer: 줄에 매달린 추
		const double X = Pl.X + FMath::Cos(T) * 18, Y = Pl.Y - 14 + FMath::Sin(T * 2) * 2; const FVector2D A(Pl.X, Pl.Y - 20);
		const double L = FVector2D::Distance(A, FVector2D(X, Y)); const int32 N = FMath::Max(1, (int32)FMath::FloorToDouble(L / 3));
		for (int32 I = 0; I <= N; ++I) B.Rect(FMath::Lerp(A.X, X, (double)I / N) - .5, FMath::Lerp(A.Y, Y, (double)I / N) - .5, 1, 1, H(TEXT("#8a8a96")));
		B.Rect(X - 3, Y - 3, 6, 6, H(TEXT("#2c2923"))); B.Rect(X - 2, Y - 2, 4, 4, H(TEXT("#6a6a76"))); B.Rect(X - 1, Y - 1, 2, 2, H(TEXT("#ffffff")));
	}
	if (MarkerUntil.FindRef(TEXT("N046")) > Now() && Hb)
	{
		// vfx_v14 N046.overPlayer: 발밑에서 뒤로 흐르는 바람 두 줄, 끝 0.4초 동안 짧아짐
		const FVector F = Hb->GetPlayerFacing(); const double WFx = -F.Y != 0 ? -F.Y : -1, WFy = F.X * .5, Left = FMath::Min(1.0, (MarkerUntil.FindRef(TEXT("N046")) - Now()) / .4);
		for (int32 Sg = 0; Sg < 2; ++Sg)
		{
			const double Bx = Pl.X - 3 + Sg * 6, By = Pl.Y + 11;
			for (int32 Q = 1; Q < (int32)FPB::JsRound(16 * Left); ++Q)
			{
				const double Wv = FMath::Sin(T * 16 - Q * .7 + Sg * 2) * (1 + Q * .15);
				B.Rect(Bx + WFx * Q * 1.2 - WFy * Wv, By + WFy * Q * 1.2 + Wv * .6 - Sg, 1, 1, Q < 5 ? H(TEXT("#ffffff")) : Q < 10 ? H(TEXT("#cfe8ff")) : H(TEXT("#8ab8e8")));
			}
		}
	}
	if (PlayerMarkers.FindRef(TEXT("N053")) > 0 && Hb && Hb->GetSecondsSinceWeaponHit() >= 1.5f)
	{
		// relics_v7 N053.overPlayer: 쉬었다 칠 준비 — 앞에 묵직한 납 조각
		const FVector F = Hb->GetPlayerFacing(); const double X = Pl.X + F.Y * 10, Y = Pl.Y - 2 - F.X * 6;
		B.Rect(X - 2, Y - 2, 4, 4, H(TEXT("#5a5a66"))); B.Rect(X - 1, Y - 2, 2, 1, H(TEXT("#c8c8d8")));
	}
	if (const float* Bl = MarkerValues.Find(TEXT("N064")); Bl && *Bl > 0)
	{
		// vfx_v12 N064.overPlayer: 흔들리는 금빛 방울
		const double X = Pl.X + 12, Y = Pl.Y - 14, Sw = FPB::JsRound(FMath::Sin(T * 9) * 1); const FPal Go = Pal(TEXT("gold"));
		B.Rect(X - 1, Y - 4, 3, 1, Go.C[0]); B.Rect(X - 2, Y - 3, 5, 4, Go.C[1]); B.Rect(X - 3, Y + 1, 7, 1, Go.C[0]); B.Rect(X - 1, Y - 3, 1, 3, Go.C[2]); B.Rect(X + Sw, Y + 2, 1, 1, H(TEXT("#5a3a1a")));
	}
	if (MarkerUntil.FindRef(TEXT("N107")) > Now())
	{
		// vfx_v12 N107.overPlayer: 쇠 도가니 속 푸른 액체가 끓음
		const double X = Pl.X - 15, Y = Pl.Y + 3;
		B.Rect(X - 4, Y - 3, 9, 5, H(TEXT("#3a3a44"))); B.Rect(X - 5, Y - 4, 11, 1, H(TEXT("#5a5a66"))); B.Rect(X - 3, Y - 3, 7, 2, H(TEXT("#6fb0f0"))); B.Rect(X - 2, Y - 3, 3, 1, H(TEXT("#cfe2ff")));
		for (int32 I = 0; I < 2; ++I) { const double Q = JsMod(T * 2 + I * .5, 1); B.Rect(X - 2 + I * 3, Y - 4 - Q * 6, 2, 2, Q < .5 ? H(TEXT("#9cc8ff")) : H(TEXT("#6fb0f0"))); }
	}
	if (PlayerMarkers.FindRef(TEXT("N116")) > 0)
	{
		// vfx_v13 drawBook(P.x - 16, P.y + 2, 넘기는 중이면 0~1): 책장이 넘어감(0.35초)
		const double X = Pl.X - 16, Y = Pl.Y + 2, Until = MarkerUntil.FindRef(TEXT("N116P")), Flip = Until > Now() ? 1 - (Until - Now()) / .35 : -1;
		B.Rect(X - 6, Y, 13, 2, H(TEXT("#5a2a1a"))); B.Rect(X - 6, Y - 5, 6, 5, H(TEXT("#e8e2cf"))); B.Rect(X + 1, Y - 5, 6, 5, H(TEXT("#e8e2cf"))); B.Rect(X, Y - 6, 1, 7, H(TEXT("#8a6a40")));
		for (int32 Q = 0; Q < 3; ++Q) { B.Rect(X - 5, Y - 4 + Q * 2, 4, 1, H(TEXT("#a8a090"))); B.Rect(X + 2, Y - 4 + Q * 2, 4, 1, H(TEXT("#a8a090"))); }
		if (Flip >= 0) { const int32 W = (int32)FPB::JsRound(FMath::Cos(Flip * PI) * 6); B.Rect(X + FMath::Min(0, W), Y - 6 - FPB::JsRound(FMath::Sin(Flip * PI) * 2), FMath::Abs(W) + 1, 5, H(TEXT("#fff8e8"))); }
	}
	if (PlayerMarkers.FindRef(TEXT("N026")) > 0)
	{
		// vfx_v12 N026.overPlayer: 바퀴살 4개 물레(빠를 때 물이 튐)
		const bool bFast = MarkerUntil.FindRef(TEXT("N026")) > Now(); const double X = Pl.X + 15, Y = Pl.Y - 4, A = T * (bFast ? 10 : 1.2);
		for (int32 I = 0; I < 16; ++I) { const double Q = I / 16.0 * 6.283; B.Rect(X + FMath::Cos(Q) * 6, Y + FMath::Sin(Q) * 6, 1, 1, I % 4 ? H(TEXT("#7a5230")) : H(TEXT("#4a78b8"))); }
		for (int32 I = 0; I < 4; ++I) { const double Q = A + I * 1.571; for (int32 R = 1; R < 6; ++R) B.Rect(X + FMath::Cos(Q) * R, Y + FMath::Sin(Q) * R, 1, 1, H(TEXT("#a87a48"))); }
		B.Rect(X - 1, Y - 1, 2, 2, H(TEXT("#e6f0ff")));
		if (bFast && Chance(.3)) AddParticle(FVector2D(X + Rnd(-5, 5), Y + 5), FVector2D(Rnd(-20, 20), Rnd(-10, 10)), 200, .3, H(TEXT("#9cd8ff")), 1);
	}
	if (PlayerMarkers.FindRef(TEXT("N091")) > 0 && Hb)
	{
		// vfx_v12 drawBottle(P.x + 12, P.y - 18, 마나 비율), 가득 차면 반짝임
		const double X = Pl.X + 12, Y = Pl.Y - 18, Fill = Hb->GetPlayerManaFraction(); const FColor Rim = H(TEXT("#4a78b8"));
		B.Rect(X - 1, Y - 7, 3, 2, H(TEXT("#8a5a30"))); B.Rect(X - 3, Y - 5, 7, 1, Rim); B.Rect(X - 3, Y - 4, 1, 8, Rim); B.Rect(X + 3, Y - 4, 1, 8, Rim); B.Rect(X - 3, Y + 4, 7, 1, Rim);
		B.Rect(X - 2, Y - 4, 5, 8, H(TEXT("#c8dcf0"))); const int32 Hh = (int32)FPB::JsRound(8 * Fill);
		if (Hh) { B.Rect(X - 2, Y + 4 - Hh, 5, Hh, H(TEXT("#6fb0f0"))); B.Rect(X - 2, Y + 4 - Hh, 5, 1, H(TEXT("#e6f4ff"))); }
		B.Rect(X - 2, Y - 3, 1, 3, H(TEXT("#ffffff")));
		if (Fill >= .995 && (int32)FMath::FloorToDouble(T * 6) % 2) B.Rect(X, Y - 2 - ((int32)FMath::FloorToDouble(T * 12) % 4), 1, 1, H(TEXT("#ffffff")));
	}
	if (const float* Kt = MarkerValues.Find(TEXT("N074")); Kt && *Kt >= 0)
	{
		// vfx_v12 N074.overPlayer: 옆의 구리 주전자, 끓으면 김 두 뭉치
		const double X = Pl.X - 15, Y = Pl.Y; static const FColor Steam[3] = { H(TEXT("#9aa0aa")), H(TEXT("#d0d4dc")), H(TEXT("#ffffff")) };
		B.Rect(X - 4, Y - 3, 8, 5, H(TEXT("#b8783a"))); B.Rect(X - 3, Y - 4, 6, 1, H(TEXT("#d89a5a"))); B.Rect(X - 4, Y - 3, 1, 5, H(TEXT("#7a4a20"))); B.Rect(X + 4, Y - 2, 3, 1, H(TEXT("#b8783a")));
		B.Rect(X + 6, Y - 3, 1, 1, H(TEXT("#b8783a"))); B.Rect(X - 1, Y - 6, 2, 2, H(TEXT("#7a4a20"))); B.Rect(X - 2, Y - 2, 2, 1, H(TEXT("#ffd8a8")));
		if (*Kt > 0) for (int32 I = 0; I < 2; ++I) { const double Q = JsMod(T * 1.5 + I * .5, 1); B.Alpha = (float)(1 - Q); B.Puff(X + 7 + Q * 3, Y - 5 - Q * 10, 2 + Q * 2, Steam, I); B.Alpha = 1.f; }
	}
	if (MarkerUntil.FindRef(TEXT("N037")) > Now())
	{
		// vfx_v12 N037.overPlayer: 옆의 휴대 오르간(파이프 5개가 들썩임)
		const double X = Pl.X - 18, Y = Pl.Y + 2; const FPal Go = Pal(TEXT("gold"));
		B.Rect(X - 1, Y, 13, 3, H(TEXT("#5a3a1a"))); B.Rect(X - 1, Y, 13, 1, H(TEXT("#8a6a40")));
		for (int32 I = 0; I < 5; ++I) { const double Hh = 6 + I * 2 - (((int32)FMath::FloorToDouble(T * 6 + I)) % 3 == 0 ? 1 : 0); B.Rect(X + I * 2.5, Y - Hh, 2, Hh, Go.C[1]); B.Rect(X + I * 2.5, Y - Hh, 1, Hh, Go.C[2]); B.Rect(X + I * 2.5, Y - Hh, 2, 1, Go.C[0]); }
	}
	if (MarkerUntil.FindRef(TEXT("N066")) > Now() && Hb)
	{
		// vfx_v14 N066.overPlayer: 손목의 금빛 팔찌와 뒤로 끌리는 빛
		const FVector F = Hb->GetPlayerFacing(); const FVector2D Fc(F.Y, -F.X); const double X = Pl.X + Fc.X * 8, Y = Pl.Y - 1 + Fc.Y * 4; const FPal Go = Pal(TEXT("gold"));
		B.Rect(X - 2, Y, 5, 2, Go.C[1]); B.Rect(X - 2, Y, 2, 1, Go.C[2]); B.Rect(X + 2, Y + 1, 1, 1, Go.C[0]);
		for (int32 Q = 1; Q < 6; ++Q) B.Rect(X - Fc.X * Q * 2, Y + 1 - Fc.Y * Q, 1, 1, Q < 3 ? Go.C[2] : Go.C[1]);
	}
	if ((XbHoldUntil > Now() || XbShowUntil > Now()) && FMath::Sin(XbAng) >= -.3) DrawHeldCrossbow(B);
	if (MarkerUntil.FindRef(TEXT("N108S")) > Now())
		if (const UARRelicPixelSpriteSet::FDecoded* S = SpriteSet ? SpriteSet->Find(TEXT("RedPendulum")) : nullptr)
		{
			// relics_v7 N108.overPlayer: 빠를 때 크게·빨리, 느려지는 2초는 흐리게·천천히
			const bool bFast = MarkerUntil.FindRef(TEXT("N108")) > Now();
			B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, Pl.X + 13, Pl.Y - 18, FMath::Sin(T * (bFast ? 14 : 3)) * .6, bFast ? 1 : .5, .5, 0);
		}
	if (MarkerUntil.FindRef(TEXT("N073")) > Now() && Hb)
	{
		// vfx_v14 N073.overPlayer: 이마띠 + 뒤로 나부끼는 띠 두 줄
		const double FcX = Hb->GetPlayerFacing().Y, Bx = Pl.X - FcX * 5;
		B.Rect(Pl.X - 5, Pl.Y - 12, 10, 2, H(TEXT("#c84a2a"))); B.Rect(Pl.X - 5, Pl.Y - 12, 10, 1, H(TEXT("#e86a4a")));
		for (int32 Sg = 0; Sg < 2; ++Sg) for (int32 Q = 1; Q < 7; ++Q) B.Rect(Bx - FcX * Q, Pl.Y - 11 + Sg * 2 + FPB::JsRound(FMath::Sin(T * 16 + Q + Sg) * 1), 1, 1, Q > 4 ? H(TEXT("#e86a4a")) : H(TEXT("#c84a2a")));
	}
	if (MarkerUntil.FindRef(TEXT("N039")) > Now())
		B.SwordRing(Pl.X, Pl.Y - 2, 15, H(TEXT("#f2c04a")), .3, 1.1, 12, T * 3);  // relics_v7 N039.overPlayer
	if (const float* W = MarkerValues.Find(TEXT("N089")); W && *W >= .5f)
	{
		// vfx_v13 N089.overPlayer: 가슴의 주황 불씨 덩이(온기만큼 커지며 맥동)
		const double R = FMath::Min(4.0, 1 + *W / 6), Pp = .5 + .5 * FMath::Sin(T * 6), X = Pl.X, Y = Pl.Y - 2;
		B.Ellipse(X, Y, R + Pp * .8, R + Pp * .8, H(TEXT("#b8401a"))); B.Ellipse(X, Y, R * .7, R * .7, H(TEXT("#ff8a2a"))); B.Rect(X - 1, Y - 1, 2, 2, H(TEXT("#ffd77a")));
		if (Chance(.15)) AddParticle(FVector2D(X + Rnd(-2, 2), Y - 2), FVector2D(Rnd(-5, 5), Rnd(-25, -12)), 0, .35, H(TEXT("#ffd77a")), 1);
	}
	if (const float* Fl = MarkerValues.Find(TEXT("N095")); Fl && *Fl >= 0)
	{
		// vfx_v13 drawFlagon(P.x + 11, P.y + 3, 칸 수, 마시는 중이면 기울어짐)
		const double X = Pl.X + 11, Y = Pl.Y + 3; const int32 N = (int32)*Fl, Tilt = Now() - DrinkAt < .4 ? 1 : 0; const FColor G = H(TEXT("#7a1d1d"));
		B.Rect(X - 1, Y - 8, 3, 2, H(TEXT("#8a5a30")));
		for (int32 R = 0; R < 9; ++R) { const int32 Hw = R < 2 ? 1 : 3; B.Rect(X - Hw + Tilt * (R < 4 ? 1 : 0), Y - 6 + R, Hw * 2 + 1, 1, H(TEXT("#e8c8c8"))); B.Rect(X - Hw - 1, Y - 6 + R, 1, 1, G); B.Rect(X + Hw + 1, Y - 6 + R, 1, 1, G); }
		for (int32 I = 0; I < N; ++I) B.Rect(X - 2, Y + 1 - I * 2, 5, 2, I == N - 1 ? H(TEXT("#ff6a5a")) : H(TEXT("#c0302a")));
		B.Rect(X - 2, Y - 3, 1, 3, H(TEXT("#ffffff")));
	}
	if (PlayerMarkers.FindRef(TEXT("N011")) > 0 && Hub.IsValid() && Hub->GetPlayerShieldPercent() <= 0)
	{
		// builds.js N011.overPlayer: 보호막이 없을 때 붉은 금(대가 표시)
		const FColor C = H(TEXT("#ff6a5a"));
		B.Rect(Pl.X - 4, Pl.Y - 6, 1, 4, C); B.Rect(Pl.X - 3, Pl.Y - 2, 2, 1, C); B.Rect(Pl.X + 3, Pl.Y - 8, 1, 3, C); B.Rect(Pl.X + 4, Pl.Y - 5, 1, 3, C);
	}
	if (PlayerMarkers.FindRef(TEXT("N090")) > 0 && Hub.IsValid())
		if (const UARRelicPixelSpriteSet::FDecoded* S = SpriteSet ? SpriteSet->Find(TEXT("ReserveShield")) : nullptr)
		{
			// builds.js N090.overPlayer: 구르는 중이면 앞, 아니면 옆에 예비 방패
			const FVector F = Hub->GetPlayerFacing(); const FVector2D Fc(F.Y, -F.X); const bool bRoll = Hub->IsPlayerRolling();
			B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, Pl.X + (bRoll ? Fc.X * 12 : -8), Pl.Y + (bRoll ? Fc.Y * 8 - 4 : -2));
		}
	if (const int32* Prism = PlayerMarkers.Find(TEXT("N096")); Prism && *Prism > 0)
	{
		// relics_v7 N096.overPlayer
		const FColor C = *Prism == 1 ? H(TEXT("#ff9a3a")) : H(TEXT("#a9c4ff")); const double X = Pl.X + 11, Y = Pl.Y - 12;
		B.Rect(X - 2, Y, 5, 2, C); B.Rect(X - 1, Y - 2, 3, 2, C); B.Rect(X, Y - 4, 1, 2, H(TEXT("#ffffff")));
	}
	if (PlayerMarkers.FindRef(TEXT("N119")) > 0)
		if (const UARRelicPixelSpriteSet::FDecoded* S = SpriteSet ? SpriteSet->Find(TEXT("StormCloudLarge")) : nullptr)
			B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, Pl.X, Pl.Y - 72);
	if (Hb)
	{
		// 혼불(B_WISP over, sets.js drawWisp)
		const bool bBig = bBigWispSet && Hb->GetWispCount() >= 5;
		for (const FARRelicWisp& W : Hb->GetWispsNative())
		{
			for (int32 I = 0; I < W.Trail.Num(); ++I) { B.Alpha = (float)(.15 + I * .07); B.Rect(W.Trail[I].X - 1, W.Trail[I].Y - 1, 3, 3, H(TEXT("#a58cf0"))); }
			B.Alpha = 1.f;
			const double X = (double)FPB::JsRound(W.Pos.X), Y = (double)FPB::JsRound(W.Pos.Y);
			const int32 Fr = (int32)FMath::FloorToDouble(T * 9 + X) % 2, S = bBig ? 1 : 0;
			B.Rect(X - 3 - S, Y - 2 - S, 7 + S * 2, 6 + S * 2, H(TEXT("#4a2f78"))); B.Rect(X - 2 - S, Y - 2 - S, 5 + S * 2, 5 + S * 2, H(TEXT("#a58cf0")));
			B.Rect(X - 1, Y - 1, 2 + S, 2 + S, H(TEXT("#ffffff"))); B.Rect(X - 1, Y - 5 - S - FMath::Abs(Fr), 2, 3 + FMath::Abs(Fr), H(TEXT("#cdb8ff")));
			if (bBig) B.Rect(X, Y - 9 - FMath::Abs(Fr), 1, 3, H(TEXT("#e8dcff")));
		}
		// 음표(B_NOTES over, sets.js drawNote: 스프라이트가 있으면 스프라이트)
		const UARRelicPixelSpriteSet::FDecoded* NoteSprite = SpriteSet ? SpriteSet->Find(TEXT("Note")) : nullptr;
		for (const FVector2D& N : Hb->GetNotePositions())
		{
			if (NoteSprite) { B.Sprite(NoteSprite->Pixels, NoteSprite->SheetWidth, NoteSprite->FrameWidth, NoteSprite->Height, NoteSprite->Frames, 0, N.X, N.Y - 2); continue; }
			const double X = (double)FPB::JsRound(N.X), Y = (double)FPB::JsRound(N.Y); const FColor Col = H(TEXT("#f2e6b8"));
			B.Rect(X - 2, Y + 1, 3, 3, H(TEXT("#2c2923"))); B.Rect(X - 1, Y + 1, 2, 2, Col); B.Rect(X + 1, Y - 5, 1, 7, Col); B.Rect(X + 2, Y - 5, 2, 1, Col); B.Rect(X + 3, Y - 4, 1, 1, Col);
		}
	}
	// 날아가는 것 → 투사체 → 입자 → 효과(시연 render 순서)
	for (const FARRelicFlyer& Fl : Flyers) if (Fl.bHasCur && Fl.T >= 0 && Fl.Draw) Fl.Draw(B, Fl);
	for (const FARRelicProjectile& P : Projectiles) if (P.Draw) P.Draw(B, P);
	for (const FARRelicParticle& Q : Particles) { B.Alpha = (float)(1 - Q.T / Q.Life); B.Rect(Q.P.X, Q.P.Y, Q.S, Q.S, Q.Col); }
	B.Alpha = 1.f;
	for (const FARRelicFxItem& F : Fx) { if (F.Draw) F.Draw(B, F.T / F.D, F.T); B.Alpha = 1.f; B.ClearClip(); }
	if (Edge > 0)
	{
		// engine.js: 화면 가장자리 10px 띠, 불투명도 .35 × min(1, edge)
		B.OffsetX = 0; B.OffsetY = 0;
		B.Alpha = (float)(.35 * FMath::Min(1.0, Edge)); const FColor Ec = H(TEXT("#c0302a"));
		B.FillRectInt(0, 0, B.Width, 10, Ec); B.FillRectInt(0, B.Height - 10, B.Width, 10, Ec); B.FillRectInt(0, 0, 10, B.Height, Ec); B.FillRectInt(B.Width - 10, 0, 10, B.Height, Ec);
		B.Alpha = 1.f;
	}
	if (FlashLeft > 0)
	{
		B.OffsetX = 0; B.OffsetY = 0;
		B.Alpha = (float)FMath::Min(.3, FlashLeft * 2);
		B.FillRectInt(0, 0, B.Width, B.Height, FlashCol);
		B.Alpha = 1.f;
	}
}

// ---------------------------------------------------------------- 허브 이벤트 → 기반 연출

void UARRelicVfxSubsystem::HandleIgnited(AActor* Target, FVector Location)
{
	PlayRelicSound(TEXT("R01")); // 유물 효과음(2026-11-30)
	// builds.js addEmber: 점화 → fireBurst(흰 불 세트면 흰 불)
	FireBurstAt(Demo(Target && !Target->HasAnyFlags(RF_BeginDestroyed | RF_FinishDestroyed) ? GetVisualCenter(Target) : Location), bWhiteFire);
	Punch(.03f, 0);  // builds.js addEmber 점화
}

void UARRelicVfxSubsystem::HandleFrozen(AActor* Target, FVector Location)
{
	PlayRelicSound(TEXT("R06")); // 유물 효과음(2026-11-30)
	// 서리 강화안(결정 v4)의 최종 시연: 냉기 5 → freezeNow(v10: 냉기 불티, 얼음은 drawIceBlock이 발밑부터 차오름)
	IceCracks.Remove(Target);
	if (Target && !Target->HasAnyFlags(RF_BeginDestroyed | RF_FinishDestroyed)) Location = GetVisualCenter(Target);
	Sparks(Location, 0, 10, 6, TEXT("ice"), 40, .3f);
	Punch(.03f, 0);  // vfx_v10 freezeNow
}

void UARRelicVfxSubsystem::HandleChainFrozen(AActor* Target, FVector Location)
{
	// vfx_v10 freezeNow: 냉기 불티
	IceCracks.Remove(Target);
	if (Target && !Target->HasAnyFlags(RF_BeginDestroyed | RF_FinishDestroyed)) Location = GetVisualCenter(Target);
	Sparks(Location, 0, 10, 6, TEXT("ice"), 40, .3f);
	Punch(.03f, 0);  // vfx_v10 freezeNow
}

void UARRelicVfxSubsystem::HandleCracked(AActor* Target, FVector Location)
{
	// buff_v8 B_FROST.hit: 얼음 부스러기 + vfx_v10 addCrack: 맞은 자리부터 아래로 자라는 금
	FxShards(Target && !Target->HasAnyFlags(RF_BeginDestroyed | RF_FinishDestroyed) ? GetVisualCenter(Target) : Location, 0, -6, 3, TEXT("#e6f4ff"), 40, .2f);
	FARRelicIceCrack C; C.At = Now();
	C.Pts.Add(FVector2D(Rnd(-6, 6), Rnd(-14, -4)));
	for (int32 I = 0; I < 6; ++I) { const FVector2D P = C.Pts.Last(); C.Pts.Add(FVector2D(P.X + Rnd(-4, 4), P.Y + Rnd(2, 5))); }
	IceCracks.FindOrAdd(Target).Add(C);
}

void UARRelicVfxSubsystem::HandleShattered(AActor* Target, FVector Location, float Multiplier)
{
	IceCracks.Remove(Target);
	if (Target && !Target->HasAnyFlags(RF_BeginDestroyed | RF_FinishDestroyed)) Location = GetVisualCenter(Target);
	IceBreakAt(Demo(Location), Multiplier > 1.f);
}

void UARRelicVfxSubsystem::HandleThawed(AActor* Target, FVector Location)
{
	IceCracks.Remove(Target);
}

void UARRelicVfxSubsystem::HandlePreyMarked(AActor* Target, FVector Location)
{
	// relics_v7 preyAdd
	if (Target && !Target->HasAnyFlags(RF_BeginDestroyed | RF_FinishDestroyed)) Location = GetVisualCenter(Target);
	FxRing(Location, 0, 8, 18, 8, TEXT("#c8a878"), .3f, 12, .45f);
}

void UARRelicVfxSubsystem::HandleNoteFaded(FVector Location)
{
	// builds.js N033.tick: 흩어진 음표가 피어오름
	FxRise(Location, 0, 0, 3, TEXT("#f2e6b8"), .4f, 2);
}

void UARRelicVfxSubsystem::SetPlayerMarker(FName Marker, int32 State)
{
	if (State < 0) PlayerMarkers.Remove(Marker); else PlayerMarkers.Add(Marker, State);
}

// ---------------------------------------------------------------- 불

void UARRelicVfxSubsystem::FireBurstAt(const FVector2D& P, bool bWhite)
{
	// vfx_v9 fireBurst(끝점 터짐 스프라이트는 시연 기본값 꺼짐)
	const FPal Pa = FirePal(bWhite);
	const double X = P.X, Y = P.Y;
	{
		FColor L, M, D; FPB::Tones(Pa.C[1], L, M, D);
		AddFx(.14, [X, Y, L, M](FPB& B, double K, double) { if (K > .6) return; const double Fq = 1 - K / .6; B.Ellipse(X, Y - 4, 12 * Fq, 14 * Fq, M); B.Ellipse(X, Y - 4, 12 * Fq * .6, 14 * Fq * .6, L); });
	}
	AddFx(.4, [X, Y, Pa](FPB& B, double K, double)
	{
		for (int32 I = 0; I < 7; ++I)
		{
			const double A = I / 7.0 * 6.28 + .3, R = 5 + Ease(K) * 18;
			B.Flame(X + FMath::Cos(A) * R, Y + 6 + FMath::Sin(A) * R * .5, (1 - K) * 12 + 2, 4 - (double)FPB::JsRound(K * 2), Pa.C, I * 1.7);
		}
	});
	for (int32 I = 0; I < 6; ++I) AddParticle(FVector2D(X + Rnd(-6, 6), Y - 4), FVector2D(Rnd(-20, 20), Rnd(-70, -40)), 40, .6, Pa.C[2], 1);
}

void UARRelicVfxSubsystem::FireBurst(FVector Location, bool bWhite)
{
	PlayRelicSound(TEXT("R01")); // 유물 효과음(2026-11-30)
	FireBurstAt(Demo(Location), bWhite);
}

void UARRelicVfxSubsystem::IgnitedExplosion(FVector Location)
{
	PlayRelicSound(TEXT("R02")); // 유물 효과음(2026-11-30)
	// builds.js S01_2.hit
	FxFlash(Location, 0, -6, 16, 14, TEXT("#fff3c8"), .15f);
	FxRing(Location, 0, -4, 4, 40, TEXT("#ffd77a"), .3f, 16, .7f);
}

void UARRelicVfxSubsystem::LaunchFireballs(FVector From, const TArray<AActor*>& Targets, FARRelicFxTargetDelegate OnArrive)
{
	PlayRelicSound(TEXT("R03")); // 유물 효과음(2026-11-30)
	// builds.js N002.kill
	const FVector2D E = Demo(From);
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	for (AActor* O : Targets)
	{
		if (!IsValid(O)) continue;
		FARRelicFlyer Fl;
		Fl.Start = FVector2D(E.X, E.Y - 10); Fl.Dur = .45; Fl.H = 26; Fl.Target = O;
		Fl.LastTo = Demo(GetVisualCenter(O)); Fl.LastTo.Y -= 8;
		Fl.Draw = [Self](FPB& B, const FARRelicFlyer& F)
		{
			const UARRelicPixelSpriteSet::FDecoded* S = Self.IsValid() && Self->SpriteSet ? Self->SpriteSet->Find(TEXT("Fireball")) : nullptr;
			if (!S) return;
			const FVector2D Ov(F.LastTo.X, F.LastTo.Y + 8);
			const double Rot = FMath::Atan2(Ov.Y - F.Start.Y, Ov.X - F.Start.X);
			B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, (int32)FMath::FloorToDouble(F.T * 14), F.Cur.X, F.Cur.Y, Rot);
		};
		Fl.OnArrive = [Self, OnArrive](FARRelicFlyer& F)
		{
			AActor* Tg = F.Target.Get();
			UARRelicCombatHub* Hb = Self.IsValid() ? Self->Hub.Get() : nullptr;
			if (!Self.IsValid() || !Tg || !Hb || !Hb->IsEnemyActor(Tg)) return;
			OnArrive.ExecuteIfBound(Tg, Tg->GetActorLocation());
			if (Self.IsValid()) Self->FireBurstAt(Demo(GetVisualCenter(Tg)), Self->bWhiteFire);
		};
		QueueFlyer(MoveTemp(Fl));
	}
	FireBurstAt(E, bWhiteFire);
	Punch(.04f, .1f);  // builds.js N002
}

void UARRelicVfxSubsystem::CometStrike(FVector TargetLocation, FARRelicFxLocationDelegate OnImpact, FARRelicFxLocationDelegate OnCraterTick)
{
	PlayRelicSound(TEXT("R30")); // 유물 효과음(2026-11-30)
	// vfx_v11 N115.tick
	const FVector2D E = Demo(TargetLocation);
	// 시연: sx = x + 150, sy = -20(캔버스 위 끝, 시작 플레이어 y = H/2 + 40 = 248에서 268px 위). 게임 화면도 플레이어 기준으로 같은 거리
	const double X = E.X, Y = E.Y + 6, SX = X + 150, SY = PlayerDemo().Y - 268;
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	const FPal Fi = Pal(TEXT("fire"));
	AddFx(.6, [Self, X, Y, SX, SY, Fi](FPB& B, double K, double)
	{
		const double KK = K * K, CX = Lerp(SX, X, KK), CY = Lerp(SY, Y - 6, KK);
		B.Alpha = (float)(.25 + .5 * K); B.Ellipse(X, Y + 6, 4 + K * 12, 2 + K * 4, H(TEXT("#000000"))); B.Alpha = 1.f;
		for (int32 Q = 1; Q < 9; ++Q)
		{
			const double U = Q / 9.0, TX = CX + (SX - X) * .12 * U, TY = CY + (SY - Y) * .12 * U;
			const double RR = FMath::Max(1.0, (double)FPB::JsRound(6 * (1 - U)));
			B.Ellipse(TX, TY, RR, RR, U < .3 ? Fi.C[2] : U < .6 ? Fi.C[1] : Fi.C[0]);
		}
		if (const UARRelicPixelSpriteSet::FDecoded* S = Self.IsValid() && Self->SpriteSet ? Self->SpriteSet->Find(TEXT("IronCometHead")) : nullptr)
			B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, CX, CY);
	});
	// 0.6초 뒤 충돌: 시연 later(.6)
	FARRelicFlyer Timer; Timer.Dur = .6; Timer.H = 0; Timer.Start = Timer.LastTo = FVector2D(X, Y);
	const double Z = ZOf(TargetLocation);
	Timer.OnArrive = [Self, X, Y, Z, OnImpact, OnCraterTick](FARRelicFlyer&)
	{
		if (!Self.IsValid()) return;
		const FVector Loc = World(FVector2D(X, Y), Z);
		OnImpact.ExecuteIfBound(Loc);
		if (!Self.IsValid()) return;
		Self->Punch(.09f, .32f);  // vfx_v11 N115
		Self->Rays(World(FVector2D(X, Y), Z), 0, 0, 10, 26, TEXT("fire"), .3f, .45f);
		for (int32 Q = 0; Q < 14; ++Q)
		{
			const double A = Rnd(-PI, 0), V = Rnd(60, 130);
			Self->AddParticle(FVector2D(X + Rnd(-6, 6), Y), FVector2D(FMath::Cos(A) * V, FMath::Sin(A) * V), 300, .55, Q % 3 ? H(TEXT("#6a5a4a")) : H(TEXT("#8a7a6a")), Q % 2 ? 2 : 3);
		}
		FARRelicZone Zn; Zn.Id = Self->NextZoneId++; Zn.Visual = EARRelicZoneVisual::CometCrater; Zn.P = FVector2D(X, Y); Zn.D = 1.6; Zn.R = 30; Zn.Every = .5; Zn.OnTick = OnCraterTick;
		Self->QueueZone(MoveTemp(Zn));
	};
	QueueFlyer(MoveTemp(Timer));
}

int32 UARRelicVfxSubsystem::OilPool(FVector Location, float Seconds)
{
	PlayRelicSound(TEXT("R04")); // 유물 효과음(2026-11-30)
	// relics_v7 N083.q: 웅덩이 + 검은 기름 튐
	const FVector2D E = Demo(Location);
	FARRelicZone Z; Z.Id = NextZoneId++; Z.Visual = EARRelicZoneVisual::OilPool; Z.P = FVector2D(E.X, E.Y + 8); Z.D = Seconds; Z.R = 44; Z.Every = 1e9;
	FxShards(World(Z.P, ZOf(Location)), 0, -4, 10, TEXT("#3a2a18"), 60, .3f);
	QueueZone(Z);
	return Z.Id;
}

void UARRelicVfxSubsystem::OilBoom(int32 ZoneId)
{
	PlayRelicSound(TEXT("R02")); // 유물 효과음(2026-11-30)
	// relics_v7 oilBoom
	const int32 Idx = Zones.IndexOfByPredicate([ZoneId](const FARRelicZone& Z) { return Z.Id == ZoneId; });
	if (Idx == INDEX_NONE) return;
	const FVector Loc = World(Zones[Idx].P, ZOf(FVector::ZeroVector));
	Zones.RemoveAt(Idx);
	FxFlash(Loc, 0, -6, 40, 16, TEXT("#ffcf5a"), .25f);
	FxRing(Loc, 0, 0, 8, 56, TEXT("#ff9a3a"), .45f, 24, .45f);
	FxShards(Loc, 0, -4, 16, TEXT("#ff9a3a"), 100, .45f, 2, 120);
	Punch(.08f, .3f, .12f, TEXT("#ff9a3a"));  // relics_v7 oilBoom
}

// ---------------------------------------------------------------- 서리

void UARRelicVfxSubsystem::IceBreakAt(const FVector2D& P, bool bBig)
{
	// vfx_v10 iceBreak: 덩어리가 자기 조각으로 갈라져 돌며 날고, 떨어져 한 번 튐. 첫 순간 하얗게
	Punch(.05f, bBig ? .2f : .1f);
	const double X = P.X, Y = P.Y;
	const FPal I = Pal(TEXT("ice"));
	for (const TArray<FVector2D>& S : IceShards())
	{
		double CX = 0, CY = 0; for (const FVector2D& Q : S) { CX += Q.X; CY += Q.Y; } CX /= S.Num(); CY /= S.Num();
		TArray<FVector2D> Rel; for (const FVector2D& Q : S) Rel.Add(FVector2D(Q.X - CX, Q.Y - CY));
		const double A = FMath::Atan2(CY - 2, CX), Sp = Rnd(50, bBig ? 110 : 85), VX = FMath::Cos(A) * Sp + Rnd(-15, 15), VY = -Rnd(60, 120), W = Rnd(-9, 9), Ground = Y + 14 + Rnd(-2, 3);
		AddFx(.75, [=](FPB& B, double K, double Tt)
		{
			double PX = X + CX + VX * Tt, PY = Y + CY + VY * Tt + 260 * Tt * Tt;
			if (PY > Ground) { const double Over = PY - Ground; PY = Ground - FMath::Min(6.0, Over * .25); }
			const double Rot = W * Tt, C = FMath::Cos(Rot), Sn = FMath::Sin(Rot);
			TArray<FVector2D> Pts; for (const FVector2D& Q : Rel) Pts.Add(FVector2D(PX + Q.X * C - Q.Y * Sn, PY + Q.X * Sn + Q.Y * C));
			FColor White[3] = { H(TEXT("#ffffff")), H(TEXT("#e6f4ff")), H(TEXT("#ffffff")) };
			B.DrawShard(Pts, Tt < .05 ? White : I.C, K < .7 ? 1 : (1 - K) / .3);
		});
	}
	for (int32 Q = 0; Q < (bBig ? 18 : 12); ++Q) { const double A = Rnd(-PI, 0), V = Rnd(40, 120); AddParticle(FVector2D(X + Rnd(-6, 6), Y + Rnd(-10, 6)), FVector2D(FMath::Cos(A) * V, FMath::Sin(A) * V), 280, Rnd(.3, .55), I.C[Q % 3], 1); }
	for (int32 Q = 0; Q < 8; ++Q) AddParticle(FVector2D(X + Rnd(-10, 10), Y + Rnd(0, 12)), FVector2D(Rnd(-12, 12), Rnd(-26, -10)), 0, .8, Q % 2 ? I.C[2] : H(TEXT("#c8dcf0")), 2);
}

void UARRelicVfxSubsystem::IceBreathCone(FVector Origin, FVector Direction)
{
	PlayRelicSound(TEXT("R05")); // 유물 효과음(2026-11-30)
	// vfx_v13 N004.q: 부채꼴로 얼음 결정 조각이 바닥에서 솟으며 뻗어 나감
	const FVector2D P = Demo(Origin);
	const double Ang = FMath::Atan2(-Direction.X, Direction.Y), X0 = P.X, Y0 = P.Y + 6;
	const FPal I = Pal(TEXT("ice"));
	for (int32 Q = 0; Q < 14; ++Q)
	{
		const double A = Ang + Rnd(-.5, .5), D = Rnd(18, 105), PX = X0 + FMath::Cos(A) * D, PY = Y0 + FMath::Sin(A) * D * .6, Hh = Rnd(5, 10), Delay = D / 105 * .15;
		AddFx(.55 + Delay, [=](FPB& B, double, double Ft)
		{
			const double Tt = Ft - Delay; if (Tt < 0) return;
			const double Up = Tt < .06 ? Tt / .06 : Tt < .35 ? 1 : FMath::Max(0.0, 1 - (Tt - .35) / .2);
			const double HH = (double)FPB::JsRound(Hh * Up); if (HH < 1) return;
			B.DrawShard({ FVector2D(PX - 2, PY), FVector2D(PX, PY - HH), FVector2D(PX + 2, PY) }, I.C);
		});
	}
	for (int32 Q = 0; Q < 10; ++Q) { const double A = Ang + Rnd(-.45, .45), V = Rnd(90, 160); AddParticle(FVector2D(X0, Y0 - 10), FVector2D(FMath::Cos(A) * V, FMath::Sin(A) * V * .6), 0, .4, I.C[Q % 3], 2); }
	Punch(.04f, .1f);  // relics_v7 N004.q
}

void UARRelicVfxSubsystem::IceShardBurst(FVector Location, AActor* Exclude, FARRelicFxTargetDelegate OnHit)
{
	PlayRelicSound(TEXT("R06")); // 유물 효과음(2026-11-30)
	// relics_v7 S02_2.shatter: 파편 8개
	const FVector2D S = Demo(Location);
	for (int32 K = 0; K < 8; ++K)
	{
		const double A = K / 8.0 * 6.28;
		FARRelicProjectile P; P.P = FVector2D(S.X, S.Y - 6); P.V = FVector2D(FMath::Cos(A) * 210, FMath::Sin(A) * 150); P.Life = .4; P.R = 10;
		if (Exclude) P.Hit.Add(Exclude);
		P.Draw = [](FPB& B, const FARRelicProjectile& Q) { B.Rect(Q.P.X - 2, Q.P.Y - 1, 4, 2, H(TEXT("#8ab8e8"))); B.Rect(Q.P.X - 1, Q.P.Y - 2, 2, 4, H(TEXT("#e6f4ff"))); };
		P.OnHit = [OnHit](AActor* O) { OnHit.ExecuteIfBound(O, O ? O->GetActorLocation() : FVector::ZeroVector); };
		QueueProjectile(MoveTemp(P));
	}
}

void UARRelicVfxSubsystem::IceSpikes(FVector Location, float RadiusPixels)
{
	PlayRelicSound(TEXT("R06")); // 유물 효과음(2026-11-30)
	// vfx_v10 iceSpikes
	const FVector2D S = Demo(Location);
	const FPal I = Pal(TEXT("ice"));
	const double R = RadiusPixels;
	for (int32 Q = 0; Q < 10; ++Q)
	{
		const double A = Q / 10.0 * 6.28 + Rnd(-.15, .15), D = Rnd(.55, 1) * R, PX = S.X + FMath::Cos(A) * D, PY = S.Y + 12 + FMath::Sin(A) * D * .4, Hh = Rnd(7, 12), Delay = D / R * .1;
		AddFx(.5 + Delay, [=](FPB& B, double, double Ft)
		{
			const double Tt = Ft - Delay; if (Tt < 0) return;
			const double Up = Tt < .08 ? Tt / .08 : Tt < .3 ? 1 : FMath::Max(0.0, 1 - (Tt - .3) / .2);
			const double HH = (double)FPB::JsRound(Hh * Up); if (HH < 1) return;
			B.DrawShard({ FVector2D(PX - 3, PY), FVector2D(PX, PY - HH), FVector2D(PX + 3, PY) }, I.C);
			B.Rect(PX - 1, PY - HH + 1, 1, FMath::Max(1.0, HH - 3), I.C[2]);
		});
	}
}

// ---------------------------------------------------------------- 장판·날아가는 것

int32 UARRelicVfxSubsystem::StartZone(FVector Location, EARRelicZoneVisual Visual, float Seconds, float RadiusPixels, float TickEvery, FARRelicFxLocationDelegate OnTick, FARRelicFxTargetDelegate OnEnter)
{
	FARRelicZone Z; Z.Id = NextZoneId++; Z.Visual = Visual; Z.P = Demo(Location); Z.D = Seconds; Z.R = RadiusPixels; Z.Every = TickEvery > 0 ? TickEvery : 1e9;
	if (Visual == EARRelicZoneVisual::GuardStake)
	{
		const FVector2D ZP = Z.P; TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
		FARRelicFlyer Timer; Timer.Dur = .15; Timer.H = 0;
		Timer.OnArrive = [Self, ZP](FARRelicFlyer&) { if (Self.IsValid()) for (int32 I = 0; I < 10; ++I) Self->AddParticle(FVector2D(ZP.X + Rnd(-6, 6), ZP.Y + 6), FVector2D(Rnd(-50, 50), Rnd(-30, -5)), 120, .4, I % 2 ? H(TEXT("#a89878")) : H(TEXT("#c8b898")), 2); };
		QueueFlyer(MoveTemp(Timer));
	}
	if (Visual == EARRelicZoneVisual::PoisonFog)
		for (int32 I = 0; I < 10; ++I) Z.Spots.Add(FVector(I / 10.0 * 6.283 + Rnd(-.3, .3), Rnd(.15, .85), Rnd(6, 9)));
	Z.OnTick = OnTick; Z.OnEnter = OnEnter;
	QueueZone(Z);
	return Z.Id;
}

void UARRelicVfxSubsystem::EndZone(int32 ZoneId)
{
	Zones.RemoveAll([ZoneId](const FARRelicZone& Z) { return Z.Id == ZoneId; });
}

bool UARRelicVfxSubsystem::GetZoneLocation(int32 ZoneId, FVector& Location) const
{
	for (const FARRelicZone& Z : Zones) if (Z.Id == ZoneId) { Location = World(Z.P, ZOf(FVector::ZeroVector)); return true; }
	return false;
}

void UARRelicVfxSubsystem::LaunchSaltCrystal(FVector From, AActor* Target, FARRelicFxTargetDelegate OnArrive)
{
	// builds.js N071.kill
	if (!IsValid(Target)) return;
	const FVector2D E = Demo(From);
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	FARRelicFlyer Fl; Fl.Start = FVector2D(E.X, E.Y - 8); Fl.Dur = .4; Fl.H = 18; Fl.Target = Target;
	Fl.LastTo = Demo(GetVisualCenter(Target)); Fl.LastTo.Y -= 8;
	Fl.Draw = [](FPB& B, const FARRelicFlyer& F) { B.Rect(F.Cur.X - 2, F.Cur.Y - 2, 4, 4, H(TEXT("#e8e8f0"))); B.Rect(F.Cur.X - 1, F.Cur.Y - 3, 2, 1, H(TEXT("#ffffff"))); };
	Fl.OnArrive = [Self, OnArrive](FARRelicFlyer& F)
	{
		AActor* Tg = F.Target.Get();
		UARRelicCombatHub* Hb = Self.IsValid() ? Self->Hub.Get() : nullptr;
		if (!Tg || !Hb || !Hb->IsEnemyActor(Tg)) return;
		OnArrive.ExecuteIfBound(Tg, Tg->GetActorLocation());
		if (Self.IsValid()) Self->FxShards(GetVisualCenter(Tg), 0, -8, 6, TEXT("#ffffff"), 40, .25f);
	};
	QueueFlyer(MoveTemp(Fl));
}

// ---------------------------------------------------------------- 공용 효과(engine.js)

void UARRelicVfxSubsystem::FxRing(FVector Location, float OffsetX, float OffsetY, float R0, float R1, const FString& Color, float Duration, int32 N, float Flat)
{
	const FVector2D P = Demo(Location) + FVector2D(OffsetX, OffsetY);
	const FColor C = FPB::Hex(*Color); const double Rot = Rnd(0, 6.28);
	AddFx(Duration, [P, R0, R1, C, N, Flat, Rot](FPB& B, double K, double) { B.SwordRing(P.X, P.Y, Lerp(R0, R1, Ease(K)), C, K, Flat, N, Rot); });
}

void UARRelicVfxSubsystem::FxFlash(FVector Location, float OffsetX, float OffsetY, float RX, float RY, const FString& Color, float Duration)
{
	const FVector2D P = Demo(Location) + FVector2D(OffsetX, OffsetY);
	FColor L, M, D; FPB::Tones(FPB::Hex(*Color), L, M, D);
	AddFx(Duration, [P, RX, RY, L, M](FPB& B, double K, double) { if (K > .6) return; const double Fq = 1 - K / .6; B.Ellipse(P.X, P.Y, RX * Fq, RY * Fq, M); B.Ellipse(P.X, P.Y, RX * Fq * .6, RY * Fq * .6, L); });
}

void UARRelicVfxSubsystem::FxShards(FVector Location, float OffsetX, float OffsetY, int32 N, const FString& Color, float Speed, float Life, int32 Size, float Gravity)
{
	const FVector2D P = Demo(Location) + FVector2D(OffsetX, OffsetY);
	const FColor C = FPB::Hex(*Color);
	for (int32 I = 0; I < N; ++I) { const double A = (double)I / N * PI * 2 + Rnd(-.2, .2), V = Speed * Rnd(.6, 1.1); AddParticle(P, FVector2D(FMath::Cos(A) * V, FMath::Sin(A) * V * .7), Gravity, Life, C, Size); }
}

void UARRelicVfxSubsystem::FxRise(FVector Location, float OffsetX, float OffsetY, int32 N, const FString& Color, float Life, float Spread)
{
	const FVector2D P = Demo(Location) + FVector2D(OffsetX, OffsetY);
	const FColor C = FPB::Hex(*Color);
	for (int32 I = 0; I < N; ++I) AddParticle(FVector2D(P.X + Rnd(-Spread, Spread), P.Y + Rnd(-3, 3)), FVector2D(Rnd(-6, 6), Rnd(-40, -20)), 0, Life, C, 2);
}

void UARRelicVfxSubsystem::Sparks(FVector Location, float OffsetX, float OffsetY, int32 N, FName Palette, float Speed, float Life)
{
	const FVector2D P = Demo(Location) + FVector2D(OffsetX, OffsetY);
	const FPal Pa = Pal(Palette);
	for (int32 I = 0; I < N; ++I) { const double A = Rnd(0, 6.28), V = Speed * Rnd(.5, 1.1); AddParticle(P, FVector2D(FMath::Cos(A) * V, FMath::Sin(A) * V * .7), 120, Life, Pa.C[I % 3], I % 3 == 2 ? 1 : 2); }
}

void UARRelicVfxSubsystem::Rays(FVector Location, float OffsetX, float OffsetY, int32 N, float Length, FName Palette, float Duration, float Flat)
{
	const FVector2D P = Demo(Location) + FVector2D(OffsetX, OffsetY);
	const FPal Pa = Pal(Palette);
	AddFx(Duration, [P, N, Length, Pa, Flat](FPB& B, double K, double) { B.RaysFrame(P.X, P.Y, N, Length, Pa.C, K, Flat, 0); });
}

void UARRelicVfxSubsystem::FxLine(FVector From, FVector To, float FromOffsetY, float ToOffsetY, const FString& Color, float Duration, float Step, float Size)
{
	const FVector2D A = Demo(From) + FVector2D(0, FromOffsetY), Bp = Demo(To) + FVector2D(0, ToOffsetY);
	const FColor C = FPB::Hex(*Color);
	AddFx(Duration, [A, Bp, C, Step, Size](FPB& B, double K, double)
	{
		B.Alpha = (float)(1 - K);
		const double L = FVector2D::Distance(A, Bp); const int32 N = FMath::Max(1, (int32)FMath::FloorToDouble(L / Step));
		for (int32 I = 0; I <= N; ++I) B.Rect(Lerp(A.X, Bp.X, (double)I / N) - Size / 2, Lerp(A.Y, Bp.Y, (double)I / N) - Size / 2, Size, Size, C);
		B.Alpha = 1.f;
	});
}

// ---------------------------------------------------------------- 4단계 보조

void UARRelicVfxSubsystem::SetZoneSlow(int32 ZoneId, float SlowPercent)
{
	for (FARRelicZone& Z : Zones) if (Z.Id == ZoneId) Z.SlowPercent = SlowPercent;
}

bool UARRelicVfxSubsystem::LaunchSaltTransfer(AActor* From, AActor* To, int32 MaxEmbers)
{
	// builds.js N071.kill: 죽는 순간의 상태를 기억 → 날아가 도착하면 옮김(불탐이면 불탐 3초, 아니면 불씨 그만큼, 전하는 함께)
	UARRelicCombatHub* Hb = Hub.Get();
	if (!Hb || !From || From->HasAnyFlags(RF_BeginDestroyed | RF_FinishDestroyed) || !IsValid(To)) return false;
	const FARRelicEnemyState S = Hb->GetEnemyState(From);
	const bool bIgn = S.IgniteLeft > 0.f, bCharge = S.ChargeLeft > 0.f; const int32 Emb = S.Ember;
	if (!bIgn && !bCharge && !Emb) return false;
	const FVector2D E = Demo(GetVisualCenter(From));
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	FARRelicFlyer Fl; Fl.Start = FVector2D(E.X, E.Y - 8); Fl.Dur = .4; Fl.H = 18; Fl.Target = To;
	Fl.LastTo = Demo(GetVisualCenter(To)); Fl.LastTo.Y -= 8;
	Fl.Draw = [](FPB& B, const FARRelicFlyer& F) { B.Rect(F.Cur.X - 2, F.Cur.Y - 2, 4, 4, H(TEXT("#e8e8f0"))); B.Rect(F.Cur.X - 1, F.Cur.Y - 3, 2, 1, H(TEXT("#ffffff"))); };
	Fl.OnArrive = [Self, bIgn, bCharge, Emb, MaxEmbers](FARRelicFlyer& F)
	{
		AActor* Tg = F.Target.Get();
		UARRelicCombatHub* Hc = Self.IsValid() ? Self->Hub.Get() : nullptr;
		if (!Tg || !Hc || !Hc->IsEnemyActor(Tg)) return;
		if (bIgn) Hc->Ignite(Tg, 3.f); else if (Emb) Hc->AddEmber(Tg, Emb, MaxEmbers, 3.f);
		if (bCharge) Hc->AddCharge(Tg, 5.f);
		if (Self.IsValid()) Self->FxShards(GetVisualCenter(Tg), 0, -8, 6, TEXT("#ffffff"), 40, .25f);
	};
	QueueFlyer(MoveTemp(Fl));
	return true;
}

void UARRelicVfxSubsystem::After(float Seconds, AActor* Target, FVector Location, FARRelicFxTargetDelegate Then)
{
	FARRelicFlyer Timer; Timer.Dur = FMath::Max(.0001f, Seconds); Timer.H = 0;
	TWeakObjectPtr<AActor> WeakTarget(Target);
	Timer.OnArrive = [WeakTarget, Location, Then](FARRelicFlyer&) { Then.ExecuteIfBound(WeakTarget.Get(), Location); };
	QueueFlyer(MoveTemp(Timer));
}

// ---------------------------------------------------------------- 타격감(engine.js punch)

void UARRelicVfxSubsystem::Punch(float Stop, float Shake, float Flash, const FString& FlashColor)
{
	StopLeft = FMath::Max(StopLeft, (double)Stop);
	if (Stop > 0) BeginHitStop(Stop);
	const bool bWasShaking = ShakeLeft > 0;
	ShakeLeft = FMath::Max(ShakeLeft, (double)Shake);
	if (Flash > 0) { FlashLeft = FMath::Max(FlashLeft, (double)Flash); FlashCol = FPB::Hex(*FlashColor); }
	if (ShakeLeft > 0 && !bWasShaking)
		if (APlayerController* PC = UGameplayStatics::GetPlayerController(this, 0))
			PC->ClientStartCameraShake(UARRelicPunchShake::StaticClass(), 1.f);
}

// ---------------------------------------------------------------- 5단계 번개

void UARRelicVfxSubsystem::BrickRing(FARRelicPixelBuffer& B, bool bFront) const
{
	// vfx_v9 brickRing: 보호막 양만큼 벽돌 12개가 허리를 돎(뒤 = 바닥층, 앞 = 위층). 시연 보호막 30 = 최대 체력 30%
	const UARRelicCombatHub* Hb = Hub.Get();
	const float Sh = Hb ? Hb->GetPlayerShieldPercent() : 0.f;
	if (Sh <= 0) return;
	const UARRelicPixelSpriteSet::FDecoded* S = SpriteSet ? SpriteSet->Find(TEXT("BrickChunk")) : nullptr;
	if (!S) return;
	const FVector2D P = PlayerDemo(); const double K = Sh / 30.0; const int32 N = 12;
	for (int32 I = 0; I < N; ++I)
	{
		if ((double)I / N > FMath::Max(.35, K)) continue;
		const double A = B.Time * .8 + (double)I / N * 6.28, Sn = FMath::Sin(A);
		if ((Sn >= 0) != bFront) continue;
		B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, P.X + FMath::Cos(A) * 16, P.Y + 5 + Sn * 7);
	}
}

void UARRelicVfxSubsystem::AddGroundFx(double Duration, TFunction<void(FARRelicPixelBuffer&, double, double)> Draw)
{
	FARRelicFxItem I; I.D = Duration; I.Draw = MoveTemp(Draw);
	GroundFx.Add(MoveTemp(I));
}

void UARRelicVfxSubsystem::Zap(FVector Location, float OffsetX, float OffsetY)
{
	PlayRelicSound(TEXT("R07")); // 유물 효과음(2026-11-30)
	// sets.js zap(끝점 터짐 스프라이트는 시연 기본값 꺼짐)
	FxFlash(Location, OffsetX, OffsetY, 10, 12, TEXT("#e6f0ff"), .1f);
	FxRing(Location, OffsetX, OffsetY, 5, 19, TEXT("#bfe0ff"), .25f, 10, .9f);
}

namespace
{
	FVector2D BoltEnd(AActor* A, const FVector2D& Fixed, double OffsetY)
	{
		if (A && !A->HasAnyFlags(RF_BeginDestroyed | RF_FinishDestroyed)) { FVector2D P = UARRelicVfxSubsystem::Demo(UARRelicVfxSubsystem::GetVisualCenter(A)); P.Y += OffsetY; return P; }
		return Fixed;
	}
}

void UARRelicVfxSubsystem::BoltFx(FVector From, float FromOffsetY, AActor* ToActor, FVector ToLocation, float ToOffsetY, float Duration, int32 Segments, float Jag, bool bThick)
{
	PlayRelicSound(TEXT("R07")); // 유물 효과음(2026-11-30)
	const FVector2D A = Demo(From) + FVector2D(0, FromOffsetY);
	TWeakObjectPtr<AActor> To(ToActor);
	const FVector2D Fixed = Demo(ToLocation) + FVector2D(0, ToOffsetY);
	const double Oy = ToOffsetY;
	AddFx(Duration, [A, To, Fixed, Oy, Segments, Jag, bThick](FPB& B, double, double Ft)
	{
		if ((int32)FMath::FloorToDouble(Ft / .04) % 2 != 0) return;
		FVector2D E = To.IsValid() ? BoltEnd(To.Get(), Fixed, Oy) : Fixed;
		B.Bolt(A.X, A.Y, E.X, E.Y, H(TEXT("#ffffff")), true, Segments, Jag, bThick, [] { return FMath::FRand(); });
	});
}

void UARRelicVfxSubsystem::ChainLightning(AActor* From, int32 Branches, int32 Hops, float RangePixels, FARRelicFxStepDelegate OnHit)
{
	PlayRelicSound(TEXT("R08")); // 유물 효과음(2026-11-30)
	// relics_v7 chainFrom: 대상 고르기는 지금, 번개·피해는 단계마다 0.06초 늦게
	UARRelicCombatHub* Hb = Hub.Get();
	if (!Hb || !From) return;
	TArray<AActor*> Vis{ From };
	TArray<AActor*> Front{ From };
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	for (int32 Hop = 0; Hop < Hops; ++Hop)
	{
		TArray<AActor*> Next;
		for (AActor* F : Front)
			for (int32 Br = 0; Br < Branches; ++Br)
			{
				AActor* O = Hb->GetNearestEnemy(GetVisualCenter(F), RangePixels, nullptr);
				// 가장 가까운 적 중 이미 맞은 적 제외(시연 nearest(f, 120, vis))
				TArray<AActor*> Cands = Hb->GetNearestEnemies(GetVisualCenter(F), -1, RangePixels, Vis);
				O = Cands.Num() ? Cands[0] : nullptr;
				if (!O) break;
				Vis.Add(O); Next.Add(O);
				const FVector2D A = Demo(GetVisualCenter(F)) + FVector2D(0, -8);
				TWeakObjectPtr<AActor> WO(O);
				const int32 Step = Hop;
				FARRelicFlyer Timer; Timer.Dur = FMath::Max(.0001, Hop * .06); Timer.H = 0;
				Timer.OnArrive = [Self, A, WO, Step, OnHit](FARRelicFlyer&)
				{
					AActor* Tg = WO.Get();
					if (!Self.IsValid() || !Tg) return;
					const FVector2D Fixed = Demo(GetVisualCenter(Tg)) + FVector2D(0, -8);
					Self->AddFx(.28, [A, WO, Fixed](FPB& B, double, double Ft)
					{
						if ((int32)FMath::FloorToDouble(Ft / .04) % 2 != 0) return;
						const FVector2D E = BoltEnd(WO.Get(), Fixed, -8);
						B.Bolt(A.X, A.Y, E.X, E.Y, H(TEXT("#ffffff")), true, 10, 5, true, [] { return FMath::FRand(); });
					});
					Self->Zap(GetVisualCenter(Tg), 0, -6);
					OnHit.ExecuteIfBound(Tg, GetVisualCenter(Tg), Step);
				};
				QueueFlyer(MoveTemp(Timer));
			}
		Front = Next;
		if (!Next.Num()) break;
	}
}

int32 UARRelicVfxSubsystem::ChainBolts(int32 Count, float FirstRangePixels, float NextRangePixels, FARRelicFxStepDelegate OnHit)
{
	PlayRelicSound(TEXT("R08")); // 유물 효과음(2026-11-30)
	// relics_v7 N102.q
	UARRelicCombatHub* Hb = Hub.Get();
	const APawn* P = UGameplayStatics::GetPlayerPawn(this, 0);
	if (!Hb || !P) return 0;
	TArray<AActor*> Vis;
	FVector Cur = ARBody::Center(P);
	FVector2D From = Demo(Cur) + FVector2D(0, -8);
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	int32 N = 0;
	for (int32 K = 0; K < Count; ++K)
	{
		TArray<AActor*> Cands = Hb->GetNearestEnemies(Cur, -1, K ? NextRangePixels : FirstRangePixels, Vis);
		AActor* O = Cands.Num() ? Cands[0] : nullptr;
		if (!O) break;
		Vis.Add(O); ++N;
		const FVector2D A = From; TWeakObjectPtr<AActor> WO(O); const int32 W = K;
		FARRelicFlyer Timer; Timer.Dur = FMath::Max(.0001, K * .07); Timer.H = 0;
		Timer.OnArrive = [Self, A, WO, W, OnHit](FARRelicFlyer&)
		{
			AActor* Tg = WO.Get();
			if (!Self.IsValid() || !Tg) return;
			const FVector2D Fixed = Demo(GetVisualCenter(Tg)) + FVector2D(0, -8);
			Self->AddFx(.3, [A, WO, Fixed, W](FPB& B, double, double Ft)
			{
				if ((int32)FMath::FloorToDouble(Ft / .04) % 2 != 0) return;
				const FVector2D E = BoltEnd(WO.Get(), Fixed, -8);
				B.Bolt(A.X, A.Y, E.X, E.Y, H(TEXT("#ffffff")), true, 10, 5, true, [] { return FMath::FRand(); });
				if (W >= 2) B.Bolt(A.X + 2, A.Y + 1, E.X + 2, E.Y + 1, H(TEXT("#9cc8ff")), false, 10, 5, false, [] { return FMath::FRand(); });
			});
			Self->Zap(GetVisualCenter(Tg), 0, -6);
			OnHit.ExecuteIfBound(Tg, GetVisualCenter(Tg), W);
		};
		QueueFlyer(MoveTemp(Timer));
		Cur = GetVisualCenter(O);
		From = Demo(Cur) + FVector2D(0, -8);
	}
	if (N) Punch(.05f, .1f, .08f, TEXT("#cfe2ff"));
	return N;
}

void UARRelicVfxSubsystem::LightningBeam(FVector Origin, FVector Direction, float LengthPixels)
{
	PlayRelicSound(TEXT("R09")); // 유물 효과음(2026-11-30)
	// vfx_v13 N009.q: sx, sy = P.x, P.y - 8
	const FVector2D P = Demo(Origin);
	const double Ang = FMath::Atan2(-Direction.X, Direction.Y), SX = P.X, SY = P.Y - 8, L = LengthPixels;
	const double EX = SX + FMath::Cos(Ang) * L, EY = SY + FMath::Sin(Ang) * L;
	AddFx(.32, [SX, SY, EX, EY](FPB& B, double K, double Ft)
	{
		if ((int32)FMath::FloorToDouble(Ft / .035) % 2 != 0) return;
		B.Bolt(SX, SY, EX, EY, H(TEXT("#ffffff")), true, 16, 6, true, [] { return FMath::FRand(); });
		if (K < .6) B.Bolt(SX, SY, EX, EY, H(TEXT("#9cc8ff")), false, 16, 9, false, [] { return FMath::FRand(); });
	});
	// 바닥 탄 줄(시연은 캔버스 밖에서 멈춤 — 게임은 길이까지)
	AddGroundFx(1.2, [SX, SY, Ang, L](FPB& B, double K, double)
	{
		const double A = 1 - K;
		for (double D = 10; D < L; D += 2) { B.Alpha = (float)(.6 * A); B.Rect(SX + FMath::Cos(Ang) * D, SY + 14 + FMath::Sin(Ang) * D, 2, 1, H(TEXT("#1a1a22"))); }
		B.Alpha = 1.f;
	});
	Punch(.06f, .2f);
}

void UARRelicVfxSubsystem::StormStrike(AActor* Target)
{
	PlayRelicSound(TEXT("R08")); // 유물 효과음(2026-11-30)
	// vfx_v11 N119.tick
	if (!Target) return;
	const FVector2D E = Demo(GetVisualCenter(Target)), Pl = PlayerDemo();
	const double EX = E.X, EY = E.Y, SX = EX + Rnd(-6, 6), SY = Pl.Y - 64;
	AddFx(.22, [EX, EY, SX, SY](FPB& B, double, double Ft)
	{
		if ((int32)FMath::FloorToDouble(Ft / .04) % 2 != 0) return;
		B.Bolt(SX, SY, EX, EY - 6, H(TEXT("#ffffff")), true, 9, 5, true, [] { return FMath::FRand(); });
	});
	Sparks(GetVisualCenter(Target), 0, -6, 6, TEXT("storm"), 70, .25f);
	AddGroundFx(.8, [EX, EY](FPB& B, double K, double)
	{
		B.Alpha = (float)(.7 * (1 - K)); B.Ellipse(EX, EY + 12, 6, 2, H(TEXT("#1a1a22"))); B.Alpha = 1.f;
	});
}

void UARRelicVfxSubsystem::LightningNet(const TArray<AActor*>& Targets)
{
	PlayRelicSound(TEXT("R08")); // 유물 효과음(2026-11-30)
	// relics_v7 S04_3.tick: ch[k] → ch[k+1] 0.35초, 각 적 zap
	const int32 N = Targets.Num();
	for (int32 K = 0; K < N; ++K)
	{
		AActor* A = Targets[K]; AActor* Bt = Targets[(K + 1) % N];
		if (!A || !Bt) continue;
		TWeakObjectPtr<AActor> WA(A), WB(Bt);
		const FVector2D FA = Demo(GetVisualCenter(A)) + FVector2D(0, -8), FB = Demo(GetVisualCenter(Bt)) + FVector2D(0, -8);
		AddFx(.35, [WA, WB, FA, FB](FPB& B, double, double Ft)
		{
			if ((int32)FMath::FloorToDouble(Ft / .04) % 2 != 0) return;
			const FVector2D P1 = BoltEnd(WA.Get(), FA, -8), P2 = BoltEnd(WB.Get(), FB, -8);
			B.Bolt(P1.X, P1.Y, P2.X, P2.Y, H(TEXT("#ffffff")), true, 10, 5, true, [] { return FMath::FRand(); });
		});
		Zap(GetVisualCenter(A), 0, -6);
	}
	if (N) Punch(.05f, .15f, .1f, TEXT("#cfe2ff"));
}

// ---------------------------------------------------------------- 5b 독·부식·은그릇

void UARRelicVfxSubsystem::SetEnemyTint(AActor* Target, FName Kind, const FString& Color, float Alpha, float Seconds, bool bDrip)
{
	if (!Target) return;
	const TPair<TWeakObjectPtr<AActor>, FName> Key(Target, Kind);
	if (Seconds <= 0) { Tints.Remove(Key); return; }
	FTint& T = Tints.FindOrAdd(Key);
	T.Color = FPB::Hex(*Color); T.Alpha = Alpha; T.Until = Now() + Seconds; T.bDrip = bDrip;
}

void UARRelicVfxSubsystem::UpdateTintOverlays()
{
	// 바라는 물들임: 독(허브 독 중첩, vfx_v9 B_POISON: #3a8a2a, 0.25 + 0.45 × 중첩/상한) + 표식 물들임(부식 등)
	TMap<TPair<TWeakObjectPtr<AActor>, FName>, FTint> Want;
	if (UARRelicCombatHub* Hb = Hub.Get())
		for (const auto& P : Hb->GetEnemyStatesNative())
			if (P.Value.Poison > 0 && Hb->IsEnemyActor(P.Key.Get()))
			{
				FTint T; T.Color = FPB::Hex(TEXT("#3a8a2a")); T.Alpha = .25 + .45 * P.Value.Poison / FMath::Max(1, PoisonMax); T.Until = 1e18;
				Want.Add(TPair<TWeakObjectPtr<AActor>, FName>(P.Key, TEXT("Poison")), T);
			}
	for (auto It = Tints.CreateIterator(); It; ++It)
	{
		if (!It.Key().Key.IsValid() || It.Value().Until <= Now()) { It.RemoveCurrent(); continue; }
		Want.Add(It.Key(), It.Value());
	}
	// 없어진 것 지우기
	for (auto It = TintOverlays.CreateIterator(); It; ++It)
		if (!Want.Contains(It.Key()) || !It.Key().Key.IsValid() || !It.Value().Overlay.IsValid())
		{
			if (UPaperFlipbookComponent* O = It.Value().Overlay.Get()) O->DestroyComponent();
			It.RemoveCurrent();
		}
	if (!TintMaterial) return;
	for (const auto& W : Want)
	{
		AActor* E = W.Key.Key.Get();
		if (!E) continue;
		FTintOverlay* Ov = TintOverlays.Find(W.Key);
		if (!Ov)
		{
			// 몸 그림 = 보이는 첫 플립북(연출 기준점과 같음)
			UPaperFlipbookComponent* Body = nullptr;
			TInlineComponentArray<UPaperFlipbookComponent*> Books(E);
			for (UPaperFlipbookComponent* Bk : Books) if (Bk && Bk->IsVisible() && Bk->GetFlipbook()) { Body = Bk; break; }
			if (!Body) continue;
			UPaperFlipbookComponent* O = NewObject<UPaperFlipbookComponent>(E, NAME_None, RF_Transient);
			O->SetupAttachment(Body);
			O->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			O->SetCastShadow(false);
			O->RegisterComponent();
			UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(TintMaterial, O);
			O->SetMaterial(0, Mid);
			O->SetTranslucentSortPriority(Body->TranslucencySortPriority + 10);
			FTintOverlay New; New.Overlay = O; New.Body = Body; New.Mid = Mid;
			Ov = &TintOverlays.Add(W.Key, New);
		}
		UPaperFlipbookComponent* O = Ov->Overlay.Get(); UPaperFlipbookComponent* Body = Ov->Body.Get(); UMaterialInstanceDynamic* Mid = Ov->Mid.Get();
		if (!O || !Body || !Mid) continue;
		// 몸 그림과 같은 프레임·같은 자리(카메라 쪽으로 0.5cm)
		if (O->GetFlipbook() != Body->GetFlipbook()) O->SetFlipbook(Body->GetFlipbook());
		O->SetPlayRate(0.f);
		O->SetPlaybackPositionInFrames(Body->GetPlaybackPositionInFrames(), false);
		O->SetRelativeLocation(FVector::ZeroVector);
		O->SetWorldLocation(Body->GetComponentLocation() + FVector(0, 0, .5f));
		O->SetVisibility(Body->IsVisible());
		// 시연 tintLower: 그림 높이의 45% 아래부터. 화면 아래 = 월드 -X
		const FBoxSphereBounds Bn = Body->Bounds;
		const double TopX = Bn.Origin.X + Bn.BoxExtent.X, HeightX = Bn.BoxExtent.X * 2;
		Mid->SetScalarParameterValue(TEXT("MaskX"), (float)(TopX - .45 * HeightX));
		// 브라우저 캔버스는 sRGB 값끼리 섞고 엔진 반투명은 선형으로 섞어, 어두운 몸 위에서 같은 불투명도면 색이 더 진하게 나온다.
		// 고블린 아래 몸(어두운 옷) 기준으로 HTML과 맞는 값: 불투명도^1.5
		Mid->SetScalarParameterValue(TEXT("TintAlpha"), (float)FMath::Pow(W.Value.Alpha, 1.5));
		Mid->SetVectorParameterValue(TEXT("TintColor"), FLinearColor::FromSRGBColor(W.Value.Color));
	}
}

void UARRelicVfxSubsystem::RootBurst(FVector Location)
{
	PlayRelicSound(TEXT("R11")); // 유물 효과음(2026-11-30)
	// relics_v7 N014.kill
	const FVector2D P = Demo(Location); const double X = P.X, Y = P.Y;
	AddFx(.6, [X, Y](FPB& B, double K, double)
	{
		for (int32 Q = 0; Q < 6; ++Q)
		{
			const double A = Q / 6.0 * 6.28, R = 10 + K * 30, Hh = (double)FPB::JsRound(10 * FMath::Sin(FMath::Min(1.0, K * 2) * PI));
			B.Rect(X + FMath::Cos(A) * R, Y + 10 + FMath::Sin(A) * R * .4 - Hh, 2, Hh + 1, H(TEXT("#6a4a2a")));
			B.Rect(X + FMath::Cos(A) * R, Y + 10 + FMath::Sin(A) * R * .4 - Hh, 2, 2, H(TEXT("#a8e070")));
		}
	});
}

int32 UARRelicVfxSubsystem::PoisonSpread(float RadiusPixels, int32 MaxStacks)
{
	PlayRelicSound(TEXT("R10")); // 유물 효과음(2026-11-30)
	// buff_v8 S06_2.tick: 독 적 목록은 먼저 정하고, 독이 가득 차지 않은 적마다 반경 안 독 적에게서 1
	UARRelicCombatHub* Hb = Hub.Get();
	if (!Hb) return 0;
	TArray<AActor*> Src;
	for (AActor* E : Hb->GetLivingEnemies()) if (Hb->GetEnemyState(E).Poison > 0) Src.Add(E);
	int32 N = 0;
	for (AActor* O : Hb->GetLivingEnemies())
	{
		const int32 Cur = Hb->GetEnemyState(O).Poison;
		if (Cur > 0 && Cur >= MaxStacks) continue;
		const FVector2D OP = Demo(GetVisualCenter(O));
		AActor* From = nullptr;
		for (AActor* E : Src) if (E != O && FVector2D::Distance(Demo(GetVisualCenter(E)), OP) < RadiusPixels) { From = E; break; }
		if (!From) continue;
		Hb->AddPoison(O, 1, MaxStacks); ++N;
		const FVector2D A = Demo(GetVisualCenter(From)) + FVector2D(0, -4), Bp = OP;
		AddFx(.35, [A, Bp](FPB& B, double K, double)
		{
			B.Alpha = (float)(1 - K);
			const FVector2D E2(FMath::Lerp(A.X, Bp.X, FMath::Min(1.0, K * 2.5)), FMath::Lerp(A.Y, Bp.Y - 4, FMath::Min(1.0, K * 2.5)));
			const double L = FVector2D::Distance(A, E2); const int32 Cnt = FMath::Max(1, (int32)FMath::FloorToDouble(L / 3));
			for (int32 I = 0; I <= Cnt; ++I) B.Rect(FMath::Lerp(A.X, E2.X, (double)I / Cnt) - 1, FMath::Lerp(A.Y, E2.Y, (double)I / Cnt) - 1, 2, 2, H(TEXT("#7ac04a")));
			B.Alpha = 1.f;
		});
	}
	return N;
}

namespace
{
	void DrawOrbFlyer(FPB& B, const FARRelicFlyer& F, const FColor& Col, double Size)
	{
		// engine.js render: 꼬리(투명도 0.15 + i × 0.09) + orb(cx, cy, size, '#2c2923', col)
		for (int32 I = 0; I < F.Trail.Num(); ++I) { B.Alpha = (float)(.15 + I * .09); B.Rect(F.Trail[I].X - 1, F.Trail[I].Y - 1, 2, 2, Col); }
		B.Alpha = 1.f;
		B.Orb(F.Cur.X, F.Cur.Y, Size, H(TEXT("#2c2923")), Col, H(TEXT("#ffffff")));
	}
}

void UARRelicVfxSubsystem::LaunchPoisonTransfer(AActor* From, AActor* To, int32 Amount, int32 MaxStacks)
{
	PlayRelicSound(TEXT("R10")); // 유물 효과음(2026-11-30)
	if (!From || !To) return;
	const FVector2D E = Demo(GetVisualCenter(From));
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	FARRelicFlyer Fl; Fl.Start = FVector2D(E.X, E.Y - 8); Fl.Dur = .4; Fl.H = 18; Fl.Target = To;
	Fl.LastTo = Demo(GetVisualCenter(To)); Fl.LastTo.Y -= 8;
	const FColor Col = H(TEXT("#a8e070"));
	Fl.Draw = [Col](FPB& B, const FARRelicFlyer& F) { DrawOrbFlyer(B, F, Col, 2); };
	Fl.OnArrive = [Self, Amount, MaxStacks](FARRelicFlyer& F)
	{
		AActor* Tg = F.Target.Get();
		UARRelicCombatHub* Hc = Self.IsValid() ? Self->Hub.Get() : nullptr;
		if (Tg && Hc && Hc->IsEnemyActor(Tg)) Hc->AddPoison(Tg, Amount, MaxStacks);
	};
	QueueFlyer(MoveTemp(Fl));
}

void UARRelicVfxSubsystem::LaunchOrb(FVector From, float FromOffsetY, AActor* To, FVector ToLocation, const FString& Color, float Size, float Duration, float Height, FARRelicFxTargetDelegate OnArrive)
{
	PlayRelicSound(TEXT("R18")); // 유물 효과음(2026-11-30)
	FARRelicFlyer Fl; Fl.Start = Demo(From) + FVector2D(0, FromOffsetY); Fl.Dur = Duration; Fl.H = Height; Fl.Target = To;
	if (To) { Fl.LastTo = Demo(GetVisualCenter(To)); Fl.LastTo.Y -= 8; }
	else { Fl.LastTo = Demo(ToLocation); Fl.LastTo.Y -= 4; }  // 시연 은그릇: to { b.x, b.y - 4 }
	const FColor Col = FPB::Hex(*Color); const double Sz = Size;
	Fl.Draw = [Col, Sz](FPB& B, const FARRelicFlyer& F) { DrawOrbFlyer(B, F, Col, Sz); };
	Fl.OnArrive = [OnArrive](FARRelicFlyer& F) { AActor* Tg = F.Target.Get(); OnArrive.ExecuteIfBound(Tg, Tg ? GetVisualCenter(Tg) : World(F.LastTo, 0)); };
	QueueFlyer(MoveTemp(Fl));
}

void UARRelicVfxSubsystem::LaunchSpriteFlyer(FVector From, float FromOffsetY, AActor* To, FName Sprite, float Duration, float Height, FARRelicFxTargetDelegate OnArrive)
{
	PlayRelicSound(TEXT("R24")); // 유물 효과음(2026-11-30)
	if (!To) return;
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	FARRelicFlyer Fl; Fl.Start = Demo(From) + FVector2D(0, FromOffsetY); Fl.Dur = Duration; Fl.H = Height; Fl.Target = To;
	Fl.LastTo = Demo(GetVisualCenter(To)); Fl.LastTo.Y -= 8;
	Fl.Draw = [Self, Sprite](FPB& B, const FARRelicFlyer& F)
	{
		const UARRelicPixelSpriteSet::FDecoded* S = Self.IsValid() && Self->SpriteSet ? Self->SpriteSet->Find(Sprite) : nullptr;
		if (!S) return;
		const FVector2D Ov(F.LastTo.X, F.LastTo.Y + 8);
		B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, F.Cur.X, F.Cur.Y, FMath::Atan2(Ov.Y - F.Start.Y, Ov.X - F.Start.X));
	};
	Fl.OnArrive = [OnArrive](FARRelicFlyer& F) { AActor* Tg = F.Target.Get(); if (Tg) OnArrive.ExecuteIfBound(Tg, GetVisualCenter(Tg)); };
	QueueFlyer(MoveTemp(Fl));
}

void UARRelicVfxSubsystem::SetBowl(FVector Location, int32 Level)
{
	BowlAt = Location; BowlLevel = FMath::Clamp(Level, 0, 3);
}

void UARRelicVfxSubsystem::SkyBolt(AActor* Target, bool bFromScreenTop, float XJitter, float Duration, float ToOffsetY)
{
	PlayRelicSound(TEXT("R08")); // 유물 효과음(2026-11-30)
	// builds.js N127.tick: 섞임 번개 = 적 머리 위 90px, 3단계 폭풍 = 화면 위 끝(시연 y 0 = 플레이어에서 248px 위)
	if (!Target) return;
	const FVector2D E = Demo(GetVisualCenter(Target));
	const double SX = E.X + Rnd(-XJitter, XJitter), SY = bFromScreenTop ? PlayerDemo().Y - 248 : E.Y - 90, EX = E.X, EY = E.Y + ToOffsetY;
	const int32 Seg = bFromScreenTop ? 10 : 8;
	AddFx(Duration, [SX, SY, EX, EY, Seg](FPB& B, double, double Ft)
	{
		if ((int32)FMath::FloorToDouble(Ft / .04) % 2 != 0) return;
		B.Bolt(SX, SY, EX, EY, H(TEXT("#ffffff")), true, Seg, 5, true, [] { return FMath::FRand(); });
	});
}

// ---------------------------------------------------------------- 6단계 보호막

void UARRelicVfxSubsystem::SpriteBurst(FVector Location, float OffsetY, int32 Count, float SpeedX, float SpeedY, float Life, float RadiusPixels, FName Sprite, float SpinRate, FARRelicFxTargetDelegate OnHit)
{
	// builds.js S05_2: proj({ vx: cos(a) * 220, vy: sin(a) * 160, life: .35, r: 10, draw: spr('BrickChunk', p.x, p.y, { rot: t * 10 }) })
	const FVector2D S0 = Demo(Location) + FVector2D(0, OffsetY);
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	for (int32 K = 0; K < Count; ++K)
	{
		const double A = (double)K / Count * 6.28;
		FARRelicProjectile P; P.P = S0; P.V = FVector2D(FMath::Cos(A) * SpeedX, FMath::Sin(A) * SpeedY); P.Life = Life; P.R = RadiusPixels;
		P.Draw = [Self, Sprite, SpinRate](FPB& B, const FARRelicProjectile& Q)
		{
			const UARRelicPixelSpriteSet::FDecoded* S = Self.IsValid() && Self->SpriteSet ? Self->SpriteSet->Find(Sprite) : nullptr;
			if (S) B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, Q.P.X, Q.P.Y, B.Time * SpinRate);
		};
		P.OnHit = [OnHit](AActor* O) { OnHit.ExecuteIfBound(O, O ? GetVisualCenter(O) : FVector::ZeroVector); };
		QueueProjectile(MoveTemp(P));
	}
}

void UARRelicVfxSubsystem::BrickReturn()
{
	PlayRelicSound(TEXT("R15")); // 유물 효과음(2026-11-30)
	// builds.js S05_3: 8개가 (P.x + cos·50, P.y + sin·30)에서 플레이어로, 0.3초 h6
	const APawn* Pl = UGameplayStatics::GetPlayerPawn(this, 0);
	if (!Pl) return;
	const FVector2D P = Demo(ARBody::Center(Pl));
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	for (int32 I = 0; I < 8; ++I)
	{
		const double A = I / 8.0 * 6.28;
		FARRelicFlyer F; F.Start = FVector2D(P.X + FMath::Cos(A) * 50, P.Y + FMath::Sin(A) * 30); F.Dur = .3; F.H = 6; F.LastTo = P;
		F.Draw = [Self](FPB& B, const FARRelicFlyer& Fy)
		{
			const UARRelicPixelSpriteSet::FDecoded* S = Self.IsValid() && Self->SpriteSet ? Self->SpriteSet->Find(TEXT("BrickChunk")) : nullptr;
			if (S) B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, Fy.Cur.X, Fy.Cur.Y);
		};
		QueueFlyer(MoveTemp(F));
	}
}

void UARRelicVfxSubsystem::BellDrop(AActor* Target, FARRelicFxLocationDelegate OnImpact)
{
	PlayRelicSound(TEXT("R16")); // 유물 효과음(2026-11-30)
	// builds.js N112.shieldBreak
	if (!Target) return;
	const FVector2D E = Demo(GetVisualCenter(Target)); const double X = E.X, Y = E.Y, Top = PlayerDemo().Y - 248 - 30;
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	AddFx(.4, [Self, X, Y, Top](FPB& B, double K, double)
	{
		B.Alpha = (float)(.3 + K * .4); B.Ellipse(X, Y + 10, 8 + K * 6, 3 + K * 2, H(TEXT("#000000"))); B.Alpha = 1.f;
		if (const UARRelicPixelSpriteSet::FDecoded* S = Self.IsValid() && Self->SpriteSet ? Self->SpriteSet->Find(TEXT("FallingBell")) : nullptr)
			B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, X, FMath::Lerp(Top, Y - 10, K * K) + 2, 0, -1, .5, 1);
	});
	const double Z = ZOf(FVector::ZeroVector);
	FARRelicFlyer Timer; Timer.Dur = .4; Timer.H = 0;
	Timer.OnArrive = [Self, X, Y, Z, OnImpact](FARRelicFlyer&)
	{
		if (!Self.IsValid()) return;
		OnImpact.ExecuteIfBound(World(FVector2D(X, Y), Z));
		if (!Self.IsValid()) return;
		Self->FxRing(World(FVector2D(X, Y), Z), 0, 6, 6, 50, TEXT("#f2c04a"), .5f, 20, .5f);
		Self->AddFx(.6, [Self, X, Y](FPB& B, double K, double)
		{
			if (const UARRelicPixelSpriteSet::FDecoded* S = Self.IsValid() && Self->SpriteSet ? Self->SpriteSet->Find(TEXT("FallingBell")) : nullptr)
				B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, X + FMath::Sin(K * 30) * (1 - K) * 2, Y - 8, 0, -1, .5, 1);
		});
		Self->Punch(.09f, .3f, .12f, TEXT("#f2c04a"));
	};
	QueueFlyer(MoveTemp(Timer));
}

void UARRelicVfxSubsystem::HolyBeams(FVector Location)
{
	PlayRelicSound(TEXT("R17")); // 유물 효과음(2026-11-30)
	// vfx_v13 N128.shieldBreak: x = P.x, y = P.y + 8. 십자는 y - 10, 광선은 y - 6에서 화면 끝까지
	const FVector2D P = Demo(Location); const double X = P.X, Y = P.Y + 8;
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	AddFx(1.1, [Self, X, Y](FPB& B, double K, double)
	{
		if (K <= .05) return;
		if (const UARRelicPixelSpriteSet::FDecoded* S = Self.IsValid() && Self->SpriteSet ? Self->SpriteSet->Find(TEXT("RedCross")) : nullptr)
			B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, X, Y - 10 - FMath::Min(1.0, K * 4) * 6, 0, K > .8 ? (1 - K) * 5 : 1);
	});
	FARRelicFlyer Timer; Timer.Dur = .4; Timer.H = 0;
	Timer.OnArrive = [Self, X, Y](FARRelicFlyer&)
	{
		if (!Self.IsValid()) return;
		const int32 Dirs[4][2] = { {1, 0}, {-1, 0}, {0, 1}, {0, -1} };
		for (const auto& Dd : Dirs)
		{
			const int32 DX = Dd[0], DY = Dd[1]; const double BY = Y - 6;
			Self->AddFx(.45, [X, BY, DX, DY](FPB& B, double K, double)
			{
				// holyBeam: 길이 = 화면 끝까지(버퍼 가장자리), 흰 심·금빛·붉은 가장자리, 끝으로 가늘어짐
				const double L0 = -B.OffsetX, R0 = L0 + B.Width, T0 = -B.OffsetY, B0 = T0 + B.Height;
				const double Len = DX ? (DX > 0 ? R0 - X : X - L0) : (DY > 0 ? B0 - BY : BY - T0);
				const double Grow = FMath::Min(1.0, K / .15) * Len; const int32 W = FMath::Max(0, (int32)FPB::JsRound(5 * (1 - K)));
				for (double D = 4; D < Grow; D += 1)
				{
					const double PX = X + DX * D, PY = BY + DY * D; const int32 Taper = FMath::Max(0, W - (int32)FMath::FloorToDouble(D / Len * 3));
					const double Sh = (double)FPB::JsRound(FMath::Sin(D * .3 + B.Time * 30) * .6);
					if (DX) { B.Rect(PX, PY - Taper - 1 + Sh, 1, 1, H(TEXT("#c0302a"))); B.Rect(PX, PY + Taper + 1 + Sh, 1, 1, H(TEXT("#c0302a"))); for (int32 Q = -Taper; Q <= Taper; ++Q) B.Rect(PX, PY + Q + Sh, 1, 1, FMath::Abs(Q) <= FMath::Max(0, Taper - 2) ? H(TEXT("#fff8e8")) : H(TEXT("#f2c04a"))); }
					else { B.Rect(PX - Taper - 1 + Sh, PY, 1, 1, H(TEXT("#c0302a"))); B.Rect(PX + Taper + 1 + Sh, PY, 1, 1, H(TEXT("#c0302a"))); for (int32 Q = -Taper; Q <= Taper; ++Q) B.Rect(PX + Q + Sh, PY, 1, 1, FMath::Abs(Q) <= FMath::Max(0, Taper - 2) ? H(TEXT("#fff8e8")) : H(TEXT("#f2c04a"))); }
				}
			});
			for (int32 Q = 0; Q < 6; ++Q) { const double D = Rnd(20, 200); Self->AddParticle(FVector2D(X + DX * D, BY + DY * D), FVector2D(Rnd(-20, 20), Rnd(-40, -10)), 60, .4, Q % 2 ? H(TEXT("#fff8e8")) : H(TEXT("#f2c04a")), 1); }
		}
		Self->Punch(.1f, .35f);
	};
	QueueFlyer(MoveTemp(Timer));
}

void UARRelicVfxSubsystem::RoundCharm()
{
	PlayRelicSound(TEXT("R12")); // 유물 효과음(2026-11-30)
	// vfx_v14 N067
	UARRelicCombatHub* Hb = Hub.Get();
	const FVector F = Hb ? Hb->GetPlayerFacing() : FVector(1, 0, 0); const FVector2D Fc(F.Y, -F.X);
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	AddFx(.45, [Self, Fc](FPB& B, double K, double)
	{
		if (!Self.IsValid()) return;
		const FVector2D P = Self->PlayerDemo(); const double X = P.X + Fc.X * 6, Y = P.Y - 6 - K * 4; const int32 R = 4;
		B.Alpha = (float)(K < .7 ? 1 : (1 - K) / .3);
		for (int32 YY = -R; YY <= R; ++YY) { const int32 Hw = (int32)FPB::JsRound(FMath::Sqrt((double)R * R - YY * YY)); B.Rect(X - Hw, Y + YY, Hw * 2 + 1, 1, YY < 0 ? H(TEXT("#e8b55e")) : H(TEXT("#b8783a"))); }
		B.Rect(X - 1, Y - 1, 3, 3, H(TEXT("#fff3c8"))); B.Rect(X - R, Y, 1, 1, H(TEXT("#7a4a10"))); B.Rect(X + R, Y, 1, 1, H(TEXT("#7a4a10")));
		B.Alpha = 1.f;
	});
}

void UARRelicVfxSubsystem::RustSpike(AActor* Target)
{
	PlayRelicSound(TEXT("R34")); // 유물 효과음(2026-11-30)
	// relics_v7 N070.hurted: spr('RustSpike', x - 6, y - 4 - k * 4, { a: 1 - k })
	if (!Target) return;
	const FVector2D E = Demo(GetVisualCenter(Target));
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	AddFx(.3, [Self, E](FPB& B, double K, double)
	{
		if (const UARRelicPixelSpriteSet::FDecoded* S = Self.IsValid() && Self->SpriteSet ? Self->SpriteSet->Find(TEXT("RustSpike")) : nullptr)
			B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, E.X - 6, E.Y - 4 - K * 4, 0, 1 - K);
	});
}

void UARRelicVfxSubsystem::FloatText(FVector Location, float OffsetX, float OffsetY, FName Sprite, float Life)
{
	// engine.js text: tx = round(x - tw / 2), ty = round(y - t * 14), t > life * .7이면 0.05초마다 깜빡
	const FVector2D P = Demo(Location) + FVector2D(OffsetX, OffsetY);
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	AddFx(Life, [Self, P, Sprite, Life](FPB& B, double K, double)
	{
		const double T = K * Life;
		if (T > Life * .7 && (int32)FMath::FloorToDouble(T / .05) % 2) return;
		if (const UARRelicPixelSpriteSet::FDecoded* S = Self.IsValid() && Self->SpriteSet ? Self->SpriteSet->Find(Sprite) : nullptr)
			B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, P.X, FPB::JsRound(P.Y - T * 14));
	});
}

bool UARRelicVfxSubsystem::IsPlayerInsideZone(EARRelicZoneVisual Visual) const
{
	const FVector2D P = PlayerDemo();
	for (const FARRelicZone& Z : Zones)
		if (Z.Visual == Visual && FVector2D::Distance(Z.P, P) < Z.R) return true;
	return false;
}

// ---------------------------------------------------------------- 7단계 흡혈

void UARRelicVfxSubsystem::SetPlayerMarkerValue(FName Marker, float Value) { MarkerValues.Add(Marker, Value); }

void UARRelicVfxSubsystem::SetPlayerMarkerTimed(FName Marker, float Seconds) { MarkerUntil.Add(Marker, Now() + Seconds); }

UARRelicHudOverlay* UARRelicVfxSubsystem::EnsureHudOverlay()
{
	if (HudOverlay) return HudOverlay;
	APlayerController* PC = UGameplayStatics::GetPlayerController(this, 0);
	if (!PC || !PC->IsLocalController()) return nullptr;
	HudOverlay = CreateWidget<UARRelicHudOverlay>(PC, UARRelicHudOverlay::StaticClass());
	// 2026-12-12: 자원 HUD(10) 바로 위. 예전 1000이면 방 전환 페이드(50)·런 화면(60)·시설 화면(100)·엔딩(150)보다 위라 그때도 보였다.
	if (HudOverlay) { HudOverlay->SetVisibility(ESlateVisibility::HitTestInvisible); HudOverlay->AddToViewport(11); }
	return HudOverlay;
}

bool UARRelicVfxSubsystem::HudBarDemo(EARRelicHudBar Bar, FVector2D& Out)
{
	UARRelicHudOverlay* Ov = EnsureHudOverlay();
	APlayerController* PC = UGameplayStatics::GetPlayerController(this, 0);
	FVector2D Px;
	if (!Ov || !PC || !Ov->GetBarFillEnd(Bar, Px)) return false;
	FVector W, Dir;
	if (!PC->DeprojectScreenPositionToWorld(Px.X, Px.Y, W, Dir)) return false;
	Out = Demo(W);
	return true;
}

void UARRelicVfxSubsystem::PulseHud(EARRelicHudBar Bar, float Seconds)
{
	if (UARRelicHudOverlay* Ov = EnsureHudOverlay()) Ov->Pulse(Bar, Seconds);
}

void UARRelicVfxSubsystem::LaunchOrbNative(FVector From, float FromOffsetY, AActor* To, const TCHAR* Color, float Size, float Duration, float Height, TFunction<void()> OnArrive)
{
	// builds.js lifesteal: fly({ x: e.x, y: e.y - 8, to: () => ({ x: P.x, y: P.y - 6 }), ... })
	FARRelicFlyer Fl; Fl.Start = Demo(From) + FVector2D(0, FromOffsetY); Fl.Dur = Duration; Fl.H = Height;
	TWeakObjectPtr<AActor> WT(To); TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	Fl.ToFn = [Self, WT](FVector2D& O) { if (!Self.IsValid()) return false; O = WT.IsValid() ? Demo(WT->GetActorLocation()) + FVector2D(0, -6) : Self->PlayerDemo() + FVector2D(0, -6); return true; };
	Fl.ToFn(Fl.LastTo);
	const FColor Col = FPB::Hex(Color); const double Sz = Size;
	Fl.Draw = [Col, Sz](FPB& B, const FARRelicFlyer& F) { DrawOrbFlyer(B, F, Col, Sz); };
	Fl.OnArrive = [OnArrive](FARRelicFlyer&) { if (OnArrive) OnArrive(); };
	QueueFlyer(MoveTemp(Fl));
}

void UARRelicVfxSubsystem::LaunchOrbToHud(FVector From, float FromOffsetY, EARRelicHudBar Bar, const FString& Color, float Size, float Duration, float Height, FARRelicFxTargetDelegate OnArrive)
{
	PlayRelicSound(TEXT("R18")); // 유물 효과음(2026-11-30)
	FARRelicFlyer Fl; Fl.Start = Demo(From) + FVector2D(0, FromOffsetY); Fl.Dur = Duration; Fl.H = Height;
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	Fl.ToFn = [Self, Bar](FVector2D& O) { return Self.IsValid() && Self->HudBarDemo(Bar, O); };
	if (!Fl.ToFn(Fl.LastTo)) Fl.LastTo = Fl.Start;
	const FColor Col = FPB::Hex(*Color); const double Sz = Size;
	Fl.Draw = [Col, Sz](FPB& B, const FARRelicFlyer& F) { DrawOrbFlyer(B, F, Col, Sz); };
	Fl.OnArrive = [Self, Bar, OnArrive](FARRelicFlyer& F)
	{
		if (Self.IsValid()) Self->PulseHud(Bar, .3f);
		OnArrive.ExecuteIfBound(nullptr, World(F.LastTo, 0));
	};
	QueueFlyer(MoveTemp(Fl));
}

void UARRelicVfxSubsystem::LifeWave(const TArray<AActor*>& Hit)
{
	PlayRelicSound(TEXT("R19")); // 유물 효과음(2026-11-30)
	// vfx_v11 N118.tick(나중 판): x = P.x, y = P.y + 8
	const FVector2D P = PlayerDemo(); const double X = P.X, Y = P.Y + 8;
	for (AActor* O : Hit) if (IsValid(O)) Sparks(GetVisualCenter(O), 0, -6, 4, TEXT("life"), 50, .25f);
	AddFx(.42, [X, Y](FPB& B, double K, double)
	{
		const double R = 6 + Ease(K) * 64, Al = K < .65 ? 1 : (1 - K) / .35; const int32 N = 24;
		const FPal Life = Pal(TEXT("life")), Leaf = Pal(TEXT("leaf"));
		B.Alpha = (float)Al;
		for (int32 I = 0; I < N; ++I)
		{
			const double Ang = (double)I / N * 6.283 + K * .6, Px = X + FMath::Cos(Ang) * R, Py = Y + FMath::Sin(Ang) * R * .42, C = FMath::Cos(Ang + 1.2) * 3, S = FMath::Sin(Ang + 1.2) * 1.4;
			B.DrawShard({ FVector2D(Px - C, Py - S), FVector2D(Px - S, Py + C * .4 - 1), FVector2D(Px + C, Py + S), FVector2D(Px + S, Py - C * .4 + 1) }, I % 3 == 2 ? Leaf.C : Life.C);
		}
		B.Alpha = 1.f;
	});
	const FPal Leaf = Pal(TEXT("leaf"));
	for (int32 I = 0; I < 6; ++I) AddParticle(FVector2D(X + Rnd(-6, 6), Y - 6), FVector2D(Rnd(-4, 4), Rnd(-30, -15)), 0, .5, I % 2 ? Leaf.C[2] : Leaf.C[1], 2);
}

void UARRelicVfxSubsystem::SeedSprout()
{
	PlayRelicSound(TEXT("R11")); // 유물 효과음(2026-11-30)
	// relics_v7 N114.clear: fxRise(P.x, P.y + 6, 10, '#5a9a3a', .7, 10) + HUD 체력으로 구슬 4개 / vfx_v12: 발 옆 싹(1.1초)
	const FVector2D P = PlayerDemo();
	FxRise(World(P, 0), 0, 6, 10, TEXT("#5a9a3a"), .7f, 10);
	for (int32 K = 0; K < 4; ++K)
	{
		FARRelicFlyer Fl; Fl.Start = FVector2D(P.X, P.Y - 6); Fl.Dur = .5 + K * .05; Fl.H = 20;
		TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
		Fl.ToFn = [Self](FVector2D& O) { return Self.IsValid() && Self->HudBarDemo(EARRelicHudBar::Health, O); };
		if (!Fl.ToFn(Fl.LastTo)) Fl.LastTo = Fl.Start;
		const FColor Col = H(TEXT("#8ee08a"));
		Fl.Draw = [Col](FPB& B, const FARRelicFlyer& F) { DrawOrbFlyer(B, F, Col, 2); };
		QueueFlyer(MoveTemp(Fl));
	}
	const double X = P.X + 8, Y = P.Y + 13;
	AddFx(1.1, [X, Y](FPB& B, double K, double)
	{
		const FPal Leaf = Pal(TEXT("leaf")); const double Hh = (double)FPB::JsRound(FMath::Min(1.0, K / .4) * 8);
		B.Rect(X, Y - Hh, 1, Hh, H(TEXT("#3a7a2a")));
		if (K > .35) { B.Rect(X - 3, Y - Hh + 1, 3, 2, Leaf.C[1]); B.Rect(X + 1, Y - Hh + 2, 3, 2, Leaf.C[1]); B.Rect(X - 3, Y - Hh + 1, 1, 1, Leaf.C[2]); }
		if (K > .6) B.Rect(X - 1, Y - Hh - 1, 3, 2, H(TEXT("#2a2a2a")));
	});
}

void UARRelicVfxSubsystem::WarmBurst()
{
	PlayRelicSound(TEXT("R19")); // 유물 효과음(2026-11-30)
	// vfx_v13 N089.kill: 몸 둘레로 불꽃 혀 5개가 퍼짐(0.35초)
	const FVector2D P = PlayerDemo(); const double X = P.X, Y = P.Y;
	AddFx(.35, [X, Y](FPB& B, double K, double)
	{
		const FPal F = Pal(TEXT("fire"));
		for (int32 I = 0; I < 5; ++I) { const double A = I / 5.0 * 6.283; B.Flame(X + FMath::Cos(A) * (4 + K * 8), Y + 4 + FMath::Sin(A) * 3, (1 - K) * 8 + 2, 3, F.C, I); }
	});
}

void UARRelicVfxSubsystem::FlagonDrink()
{
	PlayRelicSound(TEXT("R19")); // 유물 효과음(2026-11-30)
	// vfx_v13 N095.tick: 마신 순간 기울어짐 + 피 방울 6개(플라곤 → 몸)
	DrinkAt = Now();
	const FVector2D P = PlayerDemo(); TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	FxRise(World(P, 0), 0, -4, 8, TEXT("#e0302a"), .5f, 6);  // relics_v7 N095.tick
	for (int32 Q = 0; Q < 6; ++Q)
	{
		FARRelicFlyer Fl; Fl.Start = FVector2D(P.X + 11, P.Y - 4); Fl.Dur = .25 + Q * .03; Fl.H = 6;
		Fl.ToFn = [Self](FVector2D& O) { if (!Self.IsValid()) return false; O = Self->PlayerDemo() + FVector2D(0, -6); return true; };
		Fl.ToFn(Fl.LastTo);
		const FColor Col = H(TEXT("#e0302a"));
		Fl.Draw = [Col](FPB& B, const FARRelicFlyer& F) { DrawOrbFlyer(B, F, Col, 1); };
		QueueFlyer(MoveTemp(Fl));
	}
}

void UARRelicVfxSubsystem::ScaleJudgment(AActor* Target, float Tilt, FARRelicFxTargetDelegate OnStrike)
{
	PlayRelicSound(TEXT("RU10")); // 유물 효과음(2026-11-30)
	// relics_v7 N120.q
	if (!Target) return;
	const FVector2D E = Demo(GetVisualCenter(Target)); const double X = E.X, Y = E.Y, Tl = Tilt;
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	AddFx(.9, [Self, X, Y, Tl](FPB& B, double K, double)
	{
		if (!Self.IsValid() || !Self->SpriteSet) return;
		const double A = 1 - FMath::Max(0.0, K - .7) * 3;
		if (const UARRelicPixelSpriteSet::FDecoded* L = Self->SpriteSet->Find(TEXT("ScaleLeft"))) B.Sprite(L->Pixels, L->SheetWidth, L->FrameWidth, L->Height, L->Frames, 0, X - 10, Y - 34 + Tl * K, 0, A);
		if (const UARRelicPixelSpriteSet::FDecoded* R = Self->SpriteSet->Find(TEXT("ScaleRight"))) B.Sprite(R->Pixels, R->SheetWidth, R->FrameWidth, R->Height, R->Frames, 0, X + 10, Y - 34 - Tl * K, 0, A);
	});
	TWeakObjectPtr<AActor> WT(Target);
	const double Z = ZOf(FVector::ZeroVector);
	if (Tl <= 0)
	{
		FARRelicFlyer Timer; Timer.Dur = .4; Timer.H = 0;
		Timer.OnArrive = [Self, X, Y, Z](FARRelicFlyer&) { if (Self.IsValid()) Self->FloatText(World(FVector2D(X, Y), Z), 0, -40, TEXT("Text_ScaleIdle"), .9f); };
		QueueFlyer(MoveTemp(Timer));
		return;
	}
	const double Top = PlayerDemo().Y - 248 - 30;
	FARRelicFlyer Timer; Timer.Dur = .45; Timer.H = 0;
	Timer.OnArrive = [Self, X, Y, Z, Top, WT, OnStrike](FARRelicFlyer&)
	{
		if (!Self.IsValid()) return;
		Self->AddFx(.25, [Self, X, Y, Top](FPB& B, double K, double)
		{
			if (const UARRelicPixelSpriteSet::FDecoded* S = Self.IsValid() && Self->SpriteSet ? Self->SpriteSet->Find(TEXT("VerdictSword")) : nullptr)
				B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, X, FMath::Lerp(Top, Y - 8, K * K), 0, -1, .5, 1);
		});
		FARRelicFlyer T2; T2.Dur = .25; T2.H = 0;
		T2.OnArrive = [Self, X, Y, Z, WT, OnStrike](FARRelicFlyer&)
		{
			if (WT.IsValid()) OnStrike.ExecuteIfBound(WT.Get(), World(FVector2D(X, Y), Z));
			if (!Self.IsValid()) return;
			Self->FxFlash(World(FVector2D(X, Y), Z), 0, -6, 16, 18, TEXT("#f2c04a"), .2f);
			Self->Punch(.1f, .3f, .15f, TEXT("#f2c04a"));
		};
		Self->QueueFlyer(MoveTemp(T2));
	};
	QueueFlyer(MoveTemp(Timer));
}

void UARRelicVfxSubsystem::LaunchOrbToHudNative(FVector From, float FromOffsetY, EARRelicHudBar Bar, const TCHAR* Color, TFunction<void()> OnArrive)
{
	FARRelicFlyer Fl; Fl.Start = Demo(From) + FVector2D(0, FromOffsetY); Fl.Dur = .55; Fl.H = 30;
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	Fl.ToFn = [Self, Bar](FVector2D& O) { return Self.IsValid() && Self->HudBarDemo(Bar, O); };
	if (!Fl.ToFn(Fl.LastTo)) Fl.LastTo = Fl.Start;
	const FColor Col = FPB::Hex(Color);
	Fl.Draw = [Col](FPB& B, const FARRelicFlyer& F) { DrawOrbFlyer(B, F, Col, 3); };
	Fl.OnArrive = [Self, Bar, OnArrive](FARRelicFlyer&) { if (Self.IsValid()) Self->PulseHud(Bar, .3f); if (OnArrive) OnArrive(); };
	QueueFlyer(MoveTemp(Fl));
}

// ---------------------------------------------------------------- 8단계 연타

void UARRelicVfxSubsystem::NoteWaveFx(const TArray<FVector2D>& Notes, TFunction<void(AActor*)> OnHit)
{
	// builds.js noteWave
	const int32 N = Notes.Num();
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	for (int32 I = 0; I < N; ++I)
	{
		const double A = (double)I / N * 6.28;
		FARRelicProjectile P; P.P = Notes[I]; P.V = FVector2D(FMath::Cos(A) * 200, FMath::Sin(A) * 130); P.Life = .45; P.R = 12; P.bPierce = true;
		P.Draw = [Self](FPB& B, const FARRelicProjectile& Q) { if (Self.IsValid()) Self->DrawNoteAt(B, Q.P.X, Q.P.Y); };
		P.OnHit = OnHit;
		QueueProjectile(MoveTemp(P));
	}
	const FVector2D Pl = PlayerDemo();
	FxRing(World(Pl, 0), 0, -4, 8, 58, TEXT("#f2e6b8"), .35f, 24, .7f);
	Punch(.03f, .08f);
}

void UARRelicVfxSubsystem::DrawNoteAt(FARRelicPixelBuffer& B, double X, double Y) const
{
	// sets.js drawNote: 스프라이트가 있으면 스프라이트
	if (const UARRelicPixelSpriteSet::FDecoded* S = SpriteSet ? SpriteSet->Find(TEXT("Note")) : nullptr) { B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, X, Y - 2); return; }
	X = (double)FPB::JsRound(X); Y = (double)FPB::JsRound(Y); const FColor Col = H(TEXT("#f2e6b8"));
	B.Rect(X - 2, Y + 1, 3, 3, H(TEXT("#2c2923"))); B.Rect(X - 1, Y + 1, 2, 2, Col); B.Rect(X + 1, Y - 5, 1, 7, Col); B.Rect(X + 2, Y - 5, 2, 1, Col); B.Rect(X + 3, Y - 4, 1, 1, Col);
}

void UARRelicVfxSubsystem::NoteBurst(FVector Location)
{
	PlayRelicSound(TEXT("R21")); // 유물 효과음(2026-11-30)
	const FVector2D E = Demo(Location);
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	for (int32 K = 0; K < 3; ++K)
	{
		const double A = K / 3.0 * 6.28;
		FARRelicFlyer Fl; Fl.Start = FVector2D(E.X, E.Y - 6); Fl.LastTo = FVector2D(E.X + FMath::Cos(A) * 18, E.Y - 6 + FMath::Sin(A) * 10); Fl.Dur = .25; Fl.H = 4;
		Fl.Draw = [Self](FPB& B, const FARRelicFlyer& F) { if (Self.IsValid()) Self->DrawNoteAt(B, F.Cur.X, F.Cur.Y); };
		QueueFlyer(MoveTemp(Fl));
	}
}

void UARRelicVfxSubsystem::WhetSpark(AActor* Target)
{
	PlayRelicSound(TEXT("R22")); // 유물 효과음(2026-11-30)
	if (!Target) return;
	const FVector2D E = Demo(GetVisualCenter(Target)), P = PlayerDemo(); const double A = FMath::Atan2(E.Y - P.Y, E.X - P.X);
	AddFx(.2, [E, A](FPB& B, double K, double) { const FPal Go = Pal(TEXT("gold")); B.ArcSlashFrame(E.X, E.Y - 6, A + 1.4, 10, Go.C, K, 1.6); });
	for (int32 Q = 0; Q < 9; ++Q)
	{
		const double Aa = A + PI + Rnd(-.8, .8), V = Rnd(70, 130);
		AddParticle(FVector2D(E.X - FMath::Cos(A) * 6, E.Y - 8), FVector2D(FMath::Cos(Aa) * V, FMath::Sin(Aa) * V - 30), 260, .35, Q % 3 ? H(TEXT("#ffd77a")) : H(TEXT("#ffffff")), 1);
	}
}

void UARRelicVfxSubsystem::BraceRays()
{
	PlayRelicSound(TEXT("R12")); // 유물 효과음(2026-11-30)
	const UARRelicCombatHub* Hb = Hub.Get();
	const FVector F = Hb ? Hb->GetPlayerFacing() : FVector(1, 0, 0); const FVector2D Fc(F.Y, -F.X), P = PlayerDemo();
	Rays(World(FVector2D(P.X + Fc.X * 8, P.Y - 1), 0), 0, 0, 6, 7, TEXT("gold"), .2f, 1.f);
	SetPlayerMarkerTimed(TEXT("N066"), 2);
}

void UARRelicVfxSubsystem::RedBladeSlash(AActor* Target)
{
	PlayRelicSound(TEXT("R20")); // 유물 효과음(2026-11-30)
	// vfx_v9 N130.hit: arcSlash(e.x, e.y - 6, rnd(-.6, .6) + (반반 0 또는 PI), 15, PAL.blood, .26) + sparks(피 5개)
	if (!Target) return;
	const FVector2D E = Demo(GetVisualCenter(Target)); const double Ang = Rnd(-.6, .6) + (Chance(.5) ? 0 : PI);
	AddFx(.26, [E, Ang](FPB& B, double K, double) { const FPal Bl = Pal(TEXT("blood")); B.ArcSlashFrame(E.X, E.Y - 6, Ang, 15, Bl.C, K); });
	Sparks(GetVisualCenter(Target), 0, -6, 5, TEXT("blood"), 70, .22f);
}

void UARRelicVfxSubsystem::BalinHurtRing()
{
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	AddFx(.4, [Self](FPB& B, double K, double)
	{
		if (!Self.IsValid()) return;
		const FVector2D P = Self->PlayerDemo(); const double T = B.Time;
		B.DotRing(P.X, P.Y - 2, 16 - K * 4, 14, H(TEXT("#7a1d1d")), 3, 1.2, T * 4);
		B.DotRing(P.X, P.Y - 2, 16 - K * 4, 14, H(TEXT("#ff5a4a")), 2, 1.2, T * 4 + .2);
	});
}

int32 UARRelicVfxSubsystem::PlantBanner()
{
	PlayRelicSound(TEXT("R23")); // 유물 효과음(2026-11-30)
	const FVector2D P = PlayerDemo();
	FBanner Bn; Bn.P = FVector2D(P.X + Rnd(-6, 6), P.Y + 10);
	Banners.Add(Bn);
	if (Banners.Num() > 6) Banners.RemoveAt(0);
	return CountBannersNear();
}

void UARRelicVfxSubsystem::ClearRoomScoped()
{
	// 0.11.0.1 E1(Q16): 방을 넘어가면 N117 군기와 방 안 월드 연출을 비운다. 군기가 없으면 다음 갱신에서 공격 속도 판정도 0이 된다
	Banners.Reset();
	Particles.Reset(); Fx.Reset(); Flyers.Reset(); Projectiles.Reset(); Zones.Reset(); GroundFx.Reset();
	Pickups.Reset(); IceCracks.Reset(); Links.Reset(); Walls.Reset(); CrackLines.Reset();
	FireThread.Reset(); ThreadBurn.Reset(); SpearIn.Reset();
}

int32 UARRelicVfxSubsystem::CountBannersNear() const
{
	const FVector2D P = PlayerDemo(); int32 N = 0;
	for (const FBanner& Bn : Banners) if (FVector2D::Distance(Bn.P, P) < 64) ++N;
	return N;
}

FVector2D UARRelicVfxSubsystem::XbHold(double Ang) const
{
	const FVector2D P = PlayerDemo();
	return FVector2D(P.X + FMath::Cos(Ang) * 9, P.Y - 3 + FMath::Sin(Ang) * 5);
}

void UARRelicVfxSubsystem::DrawXbow(FARRelicPixelBuffer& B, double X, double Y, double Ang, double Kick, bool bLoaded)
{
	// vfx_v16 drawXbow
	static const FColor Wood[3] = { H(TEXT("#4a2e18")), H(TEXT("#7a5230")), H(TEXT("#a87a48")) };
	static const FColor Steel[3] = { H(TEXT("#3a4a5a")), H(TEXT("#8a9aaa")), H(TEXT("#d8e0e8")) };
	const double C = FMath::Cos(Ang), S = FMath::Sin(Ang); X -= C * Kick; Y -= S * Kick;
	for (int32 Q = -8; Q <= 6; ++Q)
	{
		const double Px = X + C * Q, Py = Y + S * Q;
		B.Rect(Px, Py, 1, 1, Q > 3 ? Wood[2] : Wood[1]); B.Rect(Px - S, Py + C, 1, 1, Wood[0]);
		if (Q < -4) { B.Rect(Px + S, Py - C, 1, 1, Wood[1]); B.Rect(Px - S * 2, Py + C * 2, 1, 1, Wood[0]); }
	}
	const double Fx = X + C * 5, Fy = Y + S * 5; FVector2D Tips[2];
	for (int32 G = 0; G < 2; ++G)
	{
		const int32 Sg = G == 0 ? -1 : 1; double Lx = Fx, Ly = Fy;
		for (int32 K = 1; K <= 7; ++K)
		{
			const double Bx = Fx - S * Sg * K - C * (K * K / 14.0), By = Fy + C * Sg * K - S * (K * K / 14.0);
			B.Rect(Bx, By, 1, 1, K < 3 ? Steel[2] : Steel[1]); B.Rect(Bx - C, By - S, 1, 1, Steel[0]); Lx = Bx; Ly = By;
		}
		Tips[G] = FVector2D(Lx, Ly);
	}
	const double Nk = bLoaded ? -3 : 4; const FVector2D Nn(X + C * Nk, Y + S * Nk);
	B.EdgeLine(Tips[0], Nn, H(TEXT("#e8e2cf"))); B.EdgeLine(Tips[1], Nn, H(TEXT("#e8e2cf")));
	if (bLoaded) for (int32 Q = (int32)Nk; Q <= 10; ++Q) B.Rect(X + C * Q + S, Y + S * Q - C, 1, 1, Q > 8 ? H(TEXT("#ffffff")) : H(TEXT("#c8c8d8")));
}

void UARRelicVfxSubsystem::DrawHeldCrossbow(FARRelicPixelBuffer& B) const
{
	const FVector2D Hd = XbHold(XbAng);
	DrawXbow(B, Hd.X, Hd.Y, XbAng, XbKick, !(XbKick > .5));
}

void UARRelicVfxSubsystem::FireCrossbowBolt(float AngleOffset, AActor* AimAt, float Multiplier, bool bPierce, FName RelicId)
{
	PlayRelicSound(TEXT("R25")); // 유물 효과음(2026-11-30)
	// vfx_v16 bolt6: 겨눈 방향(없으면 바라보는 방향) + 퍼짐
	UARRelicCombatHub* Hb = Hub.Get();
	if (!Hb) return;
	const FVector2D P = PlayerDemo();
	double Base;
	if (AimAt) { const FVector2D E = Demo(GetVisualCenter(AimAt)); Base = FMath::Atan2(E.Y - 6 - (P.Y - 6), E.X - P.X); }
	else { const FVector F = Hb->GetPlayerFacing(); Base = FMath::Atan2(-F.X, F.Y); }
	const double Ang = Base + AngleOffset;
	XbAng = Ang; XbKick = 3; XbShowUntil = Now() + .6; bXbInit = true;
	const FVector2D Hd = XbHold(Ang), Tp(Hd.X + FMath::Cos(Ang) * 11, Hd.Y + FMath::Sin(Ang) * 11);
	Sparks(World(Tp, 0), 0, 0, 4, TEXT("steel"), 70, .15f);
	FARRelicProjectile Pr; Pr.P = Tp; Pr.V = FVector2D(FMath::Cos(Ang) * 420, FMath::Sin(Ang) * 420); Pr.Life = .8; Pr.R = 10; Pr.bPierce = bPierce;
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	Pr.Draw = [Self](FPB& B, const FARRelicProjectile& Q)
	{
		// drawBoltShot: 짧은 꼬리 + 볼트
		for (int32 I = 0; I < Q.Trail.Num(); ++I) { B.Alpha = (float)(.15 + I * .1); B.Rect(Q.Trail[I].X, Q.Trail[I].Y, 1, 1, H(TEXT("#e8e2cf"))); }
		B.Alpha = 1.f;
		if (const UARRelicPixelSpriteSet::FDecoded* S = Self.IsValid() && Self->SpriteSet ? Self->SpriteSet->Find(TEXT("Quarrel")) : nullptr)
			B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, Q.P.X, Q.P.Y, FMath::Atan2(Q.V.Y, Q.V.X));
	};
	TWeakObjectPtr<UARRelicCombatHub> WH(Hb);
	Pr.OnHit = [WH, Multiplier, RelicId](AActor* E) { if (WH.IsValid()) WH->ApplyRelicDamage(E, Multiplier, EARDamageAttribute::Physical, RelicId, EARRelicDamageKind::Summon); };
	QueueProjectile(MoveTemp(Pr));
}

// ---------------------------------------------------------------- 9단계 소환

void UARRelicVfxSubsystem::HexLamp(FVector Location, FARRelicFxTargetDelegate OnHit)
{
	PlayRelicSound(TEXT("R24")); // 유물 효과음(2026-11-30)
	FARRelicZone Z; Z.Id = NextZoneId++; Z.Visual = EARRelicZoneVisual::HexLamp; Z.P = Demo(Location); Z.D = 3; Z.R = 0; Z.Every = .5;
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	Z.NativeTick = [Self, OnHit](const FARRelicZone& Zn)
	{
		UARRelicCombatHub* Hb = Self.IsValid() ? Self->Hub.Get() : nullptr;
		if (!Hb) return;
		const FVector Origin = World(Zn.P, 0);
		for (int32 I = 0; I < 6; ++I)
		{
			const double A = I / 6.0 * 6.28 + Zn.T * 1.2;  // 시연 각도(화면 x 오른쪽, y 아래)
			const FVector Dir(-FMath::Sin(A), FMath::Cos(A), 0);
			for (AActor* E : Hb->GetEnemiesOnLine(Origin, Dir, 110, 14)) OnHit.ExecuteIfBound(E, GetVisualCenter(E));
		}
	};
	QueueZone(MoveTemp(Z));
	Punch(.04f, .1f);
}

void UARRelicVfxSubsystem::StoneChain(int32 Bounces)
{
	PlayRelicSound(TEXT("R31")); // 유물 효과음(2026-11-30)
	const FVector2D P = PlayerDemo();
	StoneHop(FVector2D(P.X + FMath::Cos(Now()) * 18, P.Y - 14), {}, Bounces);
}

void UARRelicVfxSubsystem::StoneHop(FVector2D From, TArray<TWeakObjectPtr<AActor>> Excl, int32 Left)
{
	UARRelicCombatHub* Hb = Hub.Get();
	if (!Hb || Left <= 0) return;
	AActor* Best = nullptr; double Bd = 220;
	for (AActor* E : Hb->GetLivingEnemies())
	{
		if (Excl.Contains(E)) continue;
		const double D = FVector2D::Distance(Demo(GetVisualCenter(E)), From);
		if (D < Bd) { Bd = D; Best = E; }
	}
	if (!Best) return;
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	FARRelicFlyer Fl; Fl.Start = From; Fl.Dur = .35; Fl.H = 14; Fl.Target = Best; Fl.LastTo = Demo(GetVisualCenter(Best)); Fl.LastTo.Y -= 8;
	Fl.Draw = [Self](FPB& B, const FARRelicFlyer& F)
	{
		if (const UARRelicPixelSpriteSet::FDecoded* S = Self.IsValid() && Self->SpriteSet ? Self->SpriteSet->Find(TEXT("RockRound")) : nullptr)
			B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, F.Cur.X, F.Cur.Y);
	};
	Excl.Add(Best);
	Fl.OnArrive = [Self, Excl, Left](FARRelicFlyer& F)
	{
		AActor* E = F.Target.Get();
		UARRelicCombatHub* Hb2 = Self.IsValid() ? Self->Hub.Get() : nullptr;
		if (!E || !Hb2 || !Hb2->IsEnemyActor(E)) return;
		const FVector2D Ep = Demo(GetVisualCenter(E));
		Hb2->ApplyRelicDamage(E, .45f, EARDamageAttribute::Physical, TEXT("N059"), EARRelicDamageKind::Summon);
		if (!Self.IsValid()) return;
		Self->FxShards(World(Ep, 0), 0, -6, 4, TEXT("#8a8078"), 40, .25f);
		Self->StoneHop(FVector2D(Ep.X, Ep.Y - 8), Excl, Left - 1);
	};
	QueueFlyer(MoveTemp(Fl));
}

// ---------------------------------------------------------------- 10단계 구르기

void UARRelicVfxSubsystem::SpawnPickup(FVector Location, float OffsetY, FName Sprite, float MagnetPixels, float LifeSeconds, FARRelicFxLocationDelegate OnTake)
{
	FPickup Pk; Pk.P = Demo(Location) + FVector2D(0, OffsetY); Pk.Sprite = Sprite; Pk.Magnet = MagnetPixels; Pk.Life = LifeSeconds; Pk.OnTake = OnTake;
	Pickups.Add(MoveTemp(Pk));
}

void UARRelicVfxSubsystem::CloudThread(FVector From, FVector To)
{
	PlayRelicSound(TEXT("R29")); // 유물 효과음(2026-11-30)
	constexpr float ThreadDuration = 2.f;
	FARRelicZone Z; Z.Id = NextZoneId++; Z.Visual = EARRelicZoneVisual::CloudThread; Z.P = Demo(From) + FVector2D(0, 12); Z.D = ThreadDuration; Z.R = 0; Z.Every = 1.0 / 60.0;
	const FVector2D Bp = Demo(To) + FVector2D(0, 12);
	Z.Spots.Add(FVector(Bp.X, Bp.Y, 0));
	const FVector2D A = Z.P;
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	Z.NativeTick = [Self, A, Bp](const FARRelicZone&)
	{
		UARRelicCombatHub* Hb = Self.IsValid() ? Self->Hub.Get() : nullptr;
		if (!Hb) return;
		for (AActor* E : Hb->GetLivingEnemies())
		{
			const FVector2D Ep = Demo(GetVisualCenter(E)) + FVector2D(0, 12);
			const FVector2D Ab = Bp - A; const double L2 = FMath::Max(1e-6, Ab.SizeSquared()), U = FMath::Clamp(FVector2D::DotProduct(Ep - A, Ab) / L2, 0.0, 1.0);
			if (FVector2D::Distance(Ep, A + Ab * U) >= 14) continue;
			if (UARStatsBlueprintLibrary::GetFinalStat(E, EARStatType::StaggerResistance) >= 30.f) continue;
			const FName Src(TEXT("RelicN047Slow"));
			UARStatsBlueprintLibrary::RemoveStatModifiersBySource(E, EARModifierSourceCategory::Relic, Src);
			FARStatModifierSpec Spec; Spec.StatType = EARStatType::MoveSpeed; Spec.Operation = EARStatModifierOperation::AdditivePercent;
			Spec.Value = -40; Spec.Duration = 1.f; Spec.Source.Category = EARModifierSourceCategory::Relic; Spec.Source.SourceId = Src;
			bool bOk = false; UARStatsBlueprintLibrary::ApplyStatModifier(E, Spec, bOk);
		}
	};
	QueueZone(MoveTemp(Z));
}

void UARRelicVfxSubsystem::GreenStoneRoll(FVector Location)
{
	PlayRelicSound(TEXT("R33")); // 유물 효과음(2026-11-30)
	// vfx_v14 N050.rollStart: x = 시작 자리, y + 12, 바라보는 반대쪽으로 10px 굴러감(0.45초)
	const FVector2D P = Demo(Location); const double X = P.X, Y = P.Y + 12;
	const UARRelicCombatHub* Hb = Hub.Get(); const FVector F = Hb ? Hb->GetPlayerFacing() : FVector(1, 0, 0); const double FaceX = F.Y;
	AddFx(.45, [X, Y, FaceX](FPB& B, double K, double)
	{
		const double Px = X - FaceX * K * 10;
		B.Ellipse(Px, Y, 4, 3, H(TEXT("#4a6a3a"))); B.Ellipse(Px - 1, Y - 1, 3, 2, H(TEXT("#7ac04a"))); B.Rect(Px - 2, Y - 2, 1, 1, H(TEXT("#c8f0a0")));
	});
	FxRise(Location, 0, 10, 6, TEXT("#7ac04a"), .4f, 10);  // builds.js N050
}

void UARRelicVfxSubsystem::SteamBurst()
{
	PlayRelicSound(TEXT("R26")); // 유물 효과음(2026-11-30)
	// vfx_v12 N006.hurt
	const FVector2D P = PlayerDemo(); const double Ox = P.X, Oy = P.Y - 2;
	static const FColor Steam[3] = { H(TEXT("#9aa0aa")), H(TEXT("#d0d4dc")), H(TEXT("#ffffff")) };
	for (int32 I = 0; I < 10; ++I)
	{
		const double A = I / 10.0 * 6.283; const int32 Ph = I;
		AddFx(.55, [Ox, Oy, A, Ph](FPB& B, double K, double)
		{
			const double R = 6 + Ease(K) * 28; B.Alpha = (float)(1 - K);
			B.Puff(Ox + FMath::Cos(A) * R, Oy + FMath::Sin(A) * R * .5 - K * 6, 3 + K * 4, Steam, Ph);
			B.Alpha = 1.f;
		});
	}
}

int32 UARRelicVfxSubsystem::FogKnot(FVector Location)
{
	PlayRelicSound(TEXT("R29")); // 유물 효과음(2026-11-30)
	FARRelicZone Z; Z.Id = NextZoneId++; Z.Visual = EARRelicZoneVisual::Fog; Z.P = Demo(Location) + FVector2D(0, 8); Z.D = 3; Z.R = 46; Z.Every = 1e9; Z.SlowPercent = 30;
	for (int32 I = 0; I < 8; ++I) Z.Spots.Add(FVector(I / 8.0 * 6.283, Rnd(.15, .8), Rnd(6, 8)));
	const int32 Id = Z.Id;
	QueueZone(MoveTemp(Z));
	return Id;
}

TArray<AActor*> UARRelicVfxSubsystem::GetEnemiesOnFireThread()
{
	// builds.js N097: hypot(p.x - e.x, p.y - e.y - 12) < 10 — 걸린 적은 0.5초 불티
	TArray<AActor*> Out;
	UARRelicCombatHub* Hb = Hub.Get();
	if (!Hb) return Out;
	for (AActor* E : Hb->GetLivingEnemies())
	{
		const FVector2D Ep = Demo(GetVisualCenter(E));
		for (const FThreadPt& Tp : FireThread)
			if (FMath::Sqrt(FMath::Square(Tp.P.X - Ep.X) + FMath::Square(Tp.P.Y - Ep.Y - 12)) < 10) { Out.Add(E); ThreadBurn.Add(E, .5); break; }
	}
	return Out;
}

void UARRelicVfxSubsystem::RockDrop(FVector Location, FARRelicFxLocationDelegate OnImpact)
{
	PlayRelicSound(TEXT("R33")); // 유물 효과음(2026-11-30)
	const FVector2D P = Demo(Location); const double X = P.X, Y = P.Y;
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	AddFx(.18, [Self, X, Y](FPB& B, double K, double)
	{
		if (const UARRelicPixelSpriteSet::FDecoded* S = Self.IsValid() && Self->SpriteSet ? Self->SpriteSet->Find(TEXT("RockHeavy")) : nullptr)
			B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, X, FMath::Lerp(Y - 70, Y - 4, K * K));
	});
	FARRelicFlyer Timer; Timer.Dur = .18; Timer.H = 0;
	Timer.OnArrive = [Self, X, Y, OnImpact](FARRelicFlyer&)
	{
		OnImpact.ExecuteIfBound(World(FVector2D(X, Y), 0));
		if (!Self.IsValid()) return;
		Self->FxShards(World(FVector2D(X, Y), 0), 0, 4, 12, TEXT("#8a8078"), 70, .4f, 2, 140);
		Self->FxRing(World(FVector2D(X, Y), 0), 0, 6, 4, 30, TEXT("#c8b898"), .3f, 12, .4f);
		Self->Punch(.04f, .12f);
	};
	QueueFlyer(MoveTemp(Timer));
}

void UARRelicVfxSubsystem::SpawnPlayerGhost(const FVector& At, double Duration)
{
	SpawnPlayerGhostEx(At, Duration, FLinearColor(FColor::FromHex(TEXT("#d8ecff"))), .4, .2, FVector2D(-1, -1), true);
}

void UARRelicVfxSubsystem::SpawnPlayerGhostEx(const FVector& At, double Duration, const FLinearColor& SolidColor, double SolidA0, double SolidA1, const FVector2D& SolidOffset, bool bShade)
{
	// vfx_v11 silhouette(x - 1, y - 1, 룬 흰빛, .4 → .2) + shade(룬 파랑 60%, .8 → .5): 플레이어 몸 그림 그 순간 프레임을 그 자리에
	APawn* Pl = UGameplayStatics::GetPlayerPawn(this, 0);
	if (!Pl || !GhostMaterial || !TintMaterial) return;
	UPaperFlipbookComponent* Body = nullptr;
	TInlineComponentArray<UPaperFlipbookComponent*> Books(Pl);
	for (UPaperFlipbookComponent* Bk : Books) if (Bk && Bk->IsVisible() && Bk->GetFlipbook()) { Body = Bk; break; }
	if (!Body) return;
	FActorSpawnParameters Sp; Sp.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn; Sp.ObjectFlags |= RF_Transient;
	AActor* G = GetWorld()->SpawnActor<AActor>(AActor::StaticClass(), FTransform(At), Sp);
	if (!G) return;
	USceneComponent* Root = NewObject<USceneComponent>(G); G->SetRootComponent(Root); Root->RegisterComponent(); G->SetActorLocation(At);
	const FTransform Rel = Body->GetComponentTransform().GetRelativeTransform(Pl->GetActorTransform());
	auto Make = [&](UMaterialInterface* M, const FVector2D& PxOff, const FLinearColor& C, float TintAmt) -> UMaterialInstanceDynamic*
	{
		UPaperFlipbookComponent* O = NewObject<UPaperFlipbookComponent>(G);
		O->SetupAttachment(Root); O->SetCollisionEnabled(ECollisionEnabled::NoCollision); O->SetCastShadow(false);
		O->SetFlipbook(Body->GetFlipbook()); O->SetPlaybackPositionInFrames(Body->GetPlaybackPositionInFrames(), false); O->Stop();
		O->RegisterComponent();
		FTransform T = Rel; T.AddToTranslation(FVector(-PxOff.Y * AARRelicPixelLayer::UnitsPerPixel, PxOff.X * AARRelicPixelLayer::UnitsPerPixel, 0));
		O->SetRelativeTransform(T);
		UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(M, O);
		Mid->SetVectorParameterValue(TEXT("TintColor"), C); Mid->SetScalarParameterValue(TEXT("TintAmount"), TintAmt); Mid->SetScalarParameterValue(TEXT("MaskX"), 1.0e7f);
		O->SetMaterial(0, Mid); O->SetTranslucentSortPriority(Body->TranslucencySortPriority - 1);
		return Mid;
	};
	FGhost Gh; Gh.Actor = G; Gh.D = Duration; Gh.S0 = SolidA0; Gh.S1 = SolidA1;
	Gh.Solid = Make(TintMaterial, SolidOffset, SolidColor, 1);
	if (bShade) Gh.Shade = Make(GhostMaterial, FVector2D(0, 0), FLinearColor(FColor::FromHex(TEXT("#6fa0e8"))), .6f);
	Ghosts.Add(Gh);
}

void UARRelicVfxSubsystem::AfterimageBurst(FVector Location, FARRelicFxLocationDelegate OnBurst)
{
	PlayRelicSound(TEXT("R27")); // 유물 효과음(2026-11-30)
	// vfx_v11 N126.dodge(나중 판)
	const FVector2D P = Demo(Location); const double X = P.X, Y = P.Y;
	SpawnPlayerGhost(Location, .4);
	static const FColor Rune[3] = { H(TEXT("#2a4a8a")), H(TEXT("#6fa0e8")), H(TEXT("#d8ecff")) };
	AddFx(.4, [X, Y](FPB& B, double K, double)
	{
		const double R = FMath::Lerp(20.0, 5.0, Ease(K));
		for (int32 I = 0; I < 6; ++I)
		{
			const double A = I / 6.0 * 6.283 + K * 5, Rx = X + FMath::Cos(A) * R, Ry = Y - 4 + FMath::Sin(A) * R * .5; const int32 S = (I + (int32)FMath::FloorToDouble(K * 12)) % 2;
			B.Rect(Rx - 1, Ry - 2, 3, 5, Rune[0]); B.Rect(Rx, Ry - 2, 1, 5, S ? Rune[2] : Rune[1]); B.Rect(Rx - 1, Ry, 3, 1, Rune[1]);
		}
	});
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	FARRelicFlyer Timer; Timer.Dur = .4; Timer.H = 0;
	Timer.OnArrive = [Self, X, Y, OnBurst](FARRelicFlyer&)
	{
		OnBurst.ExecuteIfBound(World(FVector2D(X, Y), 0));
		if (!Self.IsValid()) return;
		Self->AddFx(.35, [X, Y, Rot = Rnd(0, 1)](FPB& B, double K, double) { B.RaysFrame(X, Y - 4, 12, 30, Rune, K, .55, Rot); });
		for (int32 I = 0; I < 8; ++I)
		{
			const double A = I / 8.0 * 6.283, V = Rnd(60, 100), Ox = X, Oy = Y - 4;
			Self->AddFx(.45, [A, V, Ox, Oy](FPB& B, double K, double Tt)
			{
				const double Px = Ox + FMath::Cos(A) * V * Tt, Py = Oy + FMath::Sin(A) * V * Tt * .55 + 80 * Tt * Tt;
				B.DrawShard({ FVector2D(Px - 2, Py), FVector2D(Px, Py - 3), FVector2D(Px + 2, Py), FVector2D(Px, Py + 2) }, Rune, K < .7 ? 1 : (1 - K) / .3);
			});
		}
		Self->Punch(.05f, .15f);
	};
	QueueFlyer(MoveTemp(Timer));
}

void UARRelicVfxSubsystem::TeleportFx(FVector From, FVector To)
{
	PlayRelicSound(TEXT("R28")); // 유물 효과음(2026-11-30)
	static const FColor Rune[3] = { H(TEXT("#2a4a8a")), H(TEXT("#6fa0e8")), H(TEXT("#d8ecff")) };
	const FVector2D O = Demo(From), N = Demo(To);
	for (int32 I = 0; I < 14; ++I) AddParticle(FVector2D(O.X + Rnd(-8, 8), O.Y + Rnd(-14, 10)), FVector2D(Rnd(-20, 20), Rnd(-50, -20)), 0, .4, Rune[I % 3], 2);
	for (int32 I = 0; I < 12; ++I)
	{
		const double A = I / 12.0 * 6.283;
		FARRelicFlyer Fl; Fl.Start = FVector2D(N.X + FMath::Cos(A) * 22, N.Y - 4 + FMath::Sin(A) * 22 * .55); Fl.LastTo = FVector2D(N.X, N.Y - 4); Fl.Dur = .2; Fl.H = 0;
		const FColor C = Rune[I % 3];
		Fl.Draw = [C](FPB& B, const FARRelicFlyer& F) { DrawOrbFlyer(B, F, C, 1); };
		QueueFlyer(MoveTemp(Fl));
	}
}

void UARRelicVfxSubsystem::WindPush(FVector From, FVector To)
{
	PlayRelicSound(TEXT("R29")); // 유물 효과음(2026-11-30)
	// builds.js N060.dodge: 3줄 lineDots(5, 1), 0.3초 흐려짐
	const FVector2D A = Demo(From), Bb = Demo(To);
	AddFx(.3, [A, Bb](FPB& B, double K, double)
	{
		B.Alpha = (float)(1 - K);
		for (int32 I = 0; I < 3; ++I)
		{
			const FVector2D S(A.X, A.Y - 6 + I * 6), E(Bb.X, Bb.Y - 6 + I * 6); const int32 N = FMath::Max(1, (int32)FMath::FloorToDouble(FVector2D::Distance(S, E) / 5));
			for (int32 Q = 0; Q <= N; ++Q) B.Rect(FMath::Lerp(S.X, E.X, (double)Q / N) - .5, FMath::Lerp(S.Y, E.Y, (double)Q / N) - .5, 1, 1, H(TEXT("#e8e8f0")));
		}
		B.Alpha = 1.f;
	});
}

void UARRelicVfxSubsystem::SetHudStaminaOutline(bool bOn)
{
	if (UARRelicHudOverlay* Ov = EnsureHudOverlay()) Ov->SetStaminaOutline(bOn);
}

void UARRelicVfxSubsystem::SetHudStaminaGrey(bool bOn)
{
	if (UARRelicHudOverlay* Ov = EnsureHudOverlay()) Ov->SetStaminaGrey(bOn);
}

// ---------------------------------------------------------------- 11단계 처치 연쇄

void UARRelicVfxSubsystem::PlayerAfterimage(const FString& Color)
{
	PlayRelicSound(TEXT("R27")); // 유물 효과음(2026-11-30)
	if (APawn* Pl = UGameplayStatics::GetPlayerPawn(this, 0)) SpawnPlayerGhostEx(Pl->GetActorLocation(), .3, FLinearColor(FPB::Hex(*Color)), .5, 0, FVector2D::ZeroVector, false);
}

void UARRelicVfxSubsystem::SpawnRelicGhost(FVector At, FLinearColor Color, float Seconds)
{
	SpawnPlayerGhostEx(At, Seconds, Color, .5, 0, FVector2D::ZeroVector, false);
}

void UARRelicVfxSubsystem::DashPlayerTo(FVector To, float Duration, float InvulnerableSeconds, const FString& AfterColor, float AfterInterval, FARRelicFxLocationDelegate OnArrive)
{
	PlayRelicSound(TEXT("R28")); // 유물 효과음(2026-11-30)
	APawn* Pl = UGameplayStatics::GetPlayerPawn(this, 0);
	if (!Pl) return;
	if (UARRelicCombatHub* Hb = Hub.Get()) Hb->SetPlayerInvulnerable(TEXT("RelicDash"), FMath::Max(InvulnerableSeconds, Duration));
	FDash D; D.Start = Pl->GetActorLocation(); D.To = To - ARBody::Offset(Pl); /* 0.10.0.1 Q7: 몸 기준 목표 → 액터(발) 목표 */ D.D = FMath::Max(.01f, Duration); D.Every = AfterInterval; D.After = FLinearColor(FPB::Hex(*AfterColor));
	D.OnEnd = [OnArrive, To]() { OnArrive.ExecuteIfBound(To); };
	D.OnHitDamageScale = GetOnHitDamageScale();
	Dashes.Add(MoveTemp(D));
}

void UARRelicVfxSubsystem::RazorFrom(AActor* Dead)
{
	PlayRelicSound(TEXT("R32")); // 유물 효과음(2026-11-30)
	if (bRazor || !Dead) return;
	RazorNext(Dead, 0);
}

void UARRelicVfxSubsystem::RazorNext(AActor* From, int32 N)
{
	constexpr int32 MaxChain = 10;
	if (N >= MaxChain)
	{
		bRazor = false;
		RazorEnd(N);
		return;
	}
	UARRelicCombatHub* Hb = Hub.Get(); APawn* Pl = UGameplayStatics::GetPlayerPawn(this, 0);
	if (!Hb || !Pl) { bRazor = false; return; }
	const FVector2D F = Demo(GetVisualCenter(From)); AActor* O = nullptr; double Bd = 600.0 / AARRelicPixelLayer::UnitsPerPixel;
	for (AActor* E : Hb->GetLivingEnemies()) { if (E == From) continue; const double D = FVector2D::Distance(Demo(GetVisualCenter(E)), F); if (D < Bd) { Bd = D; O = E; } }
	if (!O) { bRazor = false; if (N > 0) RazorEnd(N); return; }
	bRazor = true;
	const FVector2D Od = Demo(GetVisualCenter(O)), P = PlayerDemo(); const double A = FMath::Atan2(P.Y - Od.Y, P.X - Od.X);
	const FVector To = World(FVector2D(Od.X + FMath::Cos(A) * 14, Od.Y + FMath::Sin(A) * 8), 0);
	if (N > 0) FloatText(ARBody::Center(Pl), 0, -34, FName(*FString::Printf(TEXT("Text_Chain%d"), N + 1)), .8f);
	Hb->SetPlayerInvulnerable(TEXT("RelicRazor"), .12f + .1f);
	FDash D; D.Start = Pl->GetActorLocation(); D.To = To - ARBody::Offset(Pl); /* 0.10.0.1 Q7 */ D.D = .12; D.Every = .025; D.After = FLinearColor(FColor::FromHex(TEXT("#ffe9b0")));
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this); TWeakObjectPtr<AActor> WO(O);
	D.OnEnd = [Self, WO, N]()
	{
		if (!Self.IsValid()) return;
		UARRelicCombatHub* H2 = Self->Hub.Get(); AActor* Tg = WO.Get();
		bool bKilled = false;
		if (Tg && H2 && H2->IsEnemyActor(Tg))
		{
			const FVector2D Td = Demo(GetVisualCenter(Tg)), Pd = Self->PlayerDemo(); const double Ang = FMath::Atan2(Td.Y - Pd.Y, Td.X - Pd.X);
			Self->AddFx(.26, [Td, Ang](FPB& B, double K, double) { const FPal Go = Pal(TEXT("gold")); B.ArcSlashFrame(Td.X, Td.Y - 6, Ang, 15, Go.C, K, 2.4); });
			Self->Sparks(GetVisualCenter(Tg), 0, -6, 6, TEXT("gold"), 80, .25f);
			bKilled = H2->ApplyRelicDamage(Tg, .8f + .15f * N, EARDamageAttribute::Physical, TEXT("N132"), EARRelicDamageKind::Extra).bKilledTarget;
		}
		// 벤 적이 죽으면 처치 이벤트에서 다음 연쇄(시연 kill → razor2). 죽지 않으면 연쇄 끝
		if (Self.IsValid() && Self->bRazor)
		{
			if (bKilled && Tg) Self->RazorNext(Tg, N + 1);
			else { Self->bRazor = false; Self->RazorEnd(N + 1); }
		}
	};
	D.OnHitDamageScale = GetOnHitDamageScale();
	Dashes.Add(MoveTemp(D));
}

void UARRelicVfxSubsystem::RazorEnd(int32 N)
{
	// vfx_v11 razorEnd2: 8방향 짧은 호 + 흙먼지 + 64px 안 적 40px 밀쳐냄 + 무적 0.5초 + 타격감
	if (N < 1) return;
	UARRelicCombatHub* Hb = Hub.Get();
	const FVector2D P = PlayerDemo(); const double X = P.X, Y = P.Y;
	for (int32 I = 0; I < 8; ++I)
	{
		const double A = I / 8.0 * 6.283;
		AddFx(.3, [X, Y, A](FPB& B, double K, double) { const FPal Go = Pal(TEXT("gold")); B.ArcSlashFrame(X + FMath::Cos(A) * 20, Y - 4 + FMath::Sin(A) * 12, A + PI / 2, 11, Go.C, K, 1.5); });
	}
	for (int32 I = 0; I < 12; ++I) AddParticle(FVector2D(X + Rnd(-6, 6), Y + 12), FVector2D(Rnd(-60, 60), Rnd(-10, 4)), 0, .4, I % 2 ? H(TEXT("#a89878")) : H(TEXT("#c8b898")), 2);
	if (Hb)
	{
		const FVector Pw = World(P, 0);
		// 1.0.3.1(사용자): 칼날 파동은 경직 피해 30을 넣고, 경직이 걸린 적만 밀쳐낸다(슈퍼아머·경직 면역·경직 저항 30 이상이면 밀리지 않음)
		APawn* Pl = UGameplayStatics::GetPlayerPawn(this, 0);
		const UARStatsComponent* PlStats = Pl ? Pl->FindComponentByClass<UARStatsComponent>() : nullptr;
		for (AActor* E : Hb->GetEnemiesWithin(Pw, 64, TArray<AActor*>()))
		{
			FARStaggerRequest Req;
			Req.HitContext.HitId = FGuid::NewGuid(); Req.HitContext.Attacker = Pl; Req.HitContext.Target = E; Req.HitContext.bValidHit = true;
			Req.HitContext.StaggerPowerSnapshot = PlStats ? PlStats->GetFinalStat(EARStatType::StaggerPower) : 0.f;
			Req.Template.BaseStaggerDamage = 30.f; Req.Template.EffectName = TEXT("N132"); Req.Template.Source.Category = EARModifierSourceCategory::Relic; Req.Template.Source.SourceId = TEXT("N132");
			if (UARCombatBlueprintLibrary::ApplyStaggerAndGroggyDamage(Req).bStaggered) Hb->KnockEnemy(E, Pw, 40);
		}
		Hb->SetPlayerInvulnerable(TEXT("RelicRazorEnd"), .5f);
	}
	Punch(.06f, .2f);
}

void UARRelicVfxSubsystem::AddEnemyLink(FName Key, AActor* A, AActor* B, float Seconds, bool bDraw)
{
	if (!A || !B) return;
	FLink L; L.Key = Key; L.Members = { A, B }; L.Raw = { A, B }; L.Until = Now() + Seconds; L.bDraw = bDraw;
	Links.Add(MoveTemp(L));
}

void UARRelicVfxSubsystem::AddEnemyGroup(FName Key, const TArray<AActor*>& Targets, float Seconds)
{
	FLink L; L.Key = Key; L.Until = Now() + Seconds;
	for (AActor* T : Targets) if (T) { L.Members.Add(T); L.Raw.Add(T); }
	if (L.Members.Num() >= 1) Links.Add(MoveTemp(L));
}

TArray<AActor*> UARRelicVfxSubsystem::PopLinkedPartners(FName Key, AActor* Dead, bool& bFound)
{
	TArray<AActor*> Out; bFound = false;
	UARRelicCombatHub* Hb = Hub.Get();
	for (int32 I = 0; I < Links.Num(); ++I)
	{
		FLink& L = Links[I];
		if (L.Key != Key || !L.Raw.Contains(Dead) || L.Until <= Now()) continue;
		bFound = true;
		for (const TWeakObjectPtr<AActor>& M : L.Members) if (AActor* A = M.Get()) if (A != Dead && Hb && Hb->IsEnemyActor(A)) Out.AddUnique(A);
		Links.RemoveAt(I--);
	}
	return Out;
}

void UARRelicVfxSubsystem::StarFall(AActor* Target, FARRelicFxTargetDelegate OnArrive)
{
	PlayRelicSound(TEXT("R30")); // 유물 효과음(2026-11-30)
	// relics_v7 N105.kill: fly({ x: o.x + 40, y: -10, to: o, dur: .35, h: 0 }) + vfx_v13 꼬리·별
	if (!Target) return;
	const FVector2D E = Demo(GetVisualCenter(Target)); const double Top = PlayerDemo().Y - 248 - 10;
	FARRelicFlyer Fl; Fl.Start = FVector2D(E.X + 40, Top); Fl.Dur = .35; Fl.H = 0; Fl.Target = Target; Fl.LastTo = FVector2D(E.X, E.Y - 8);
	Fl.Draw = [](FPB& B, const FARRelicFlyer& F)
	{
		const FPal Go = Pal(TEXT("gold"));
		for (int32 Q = 0; Q < 14; ++Q) B.Rect(F.Cur.X + Q * 1.5, F.Cur.Y - Q * 3, 2, 2, Q < 3 ? H(TEXT("#ffffff")) : Q < 8 ? Go.C[2] : Go.C[1]);
		TArray<FVector2D> Pts;
		for (int32 I = 0; I < 10; ++I) { const double A = B.Time * 8 + I / 10.0 * 6.283 - PI / 2, Rr = I % 2 ? 4 * .45 : 4; Pts.Add(FVector2D(F.Cur.X + FMath::Cos(A) * Rr, F.Cur.Y + FMath::Sin(A) * Rr * .6)); }
		B.DrawShard(Pts, Go.C);
	};
	Fl.OnArrive = [OnArrive](FARRelicFlyer& F) { AActor* Tg = F.Target.Get(); if (Tg) OnArrive.ExecuteIfBound(Tg, GetVisualCenter(Tg)); };
	QueueFlyer(MoveTemp(Fl));
}

void UARRelicVfxSubsystem::TrapBox(FVector Location, FARRelicFxLocationDelegate OnBurst)
{
	PlayRelicSound(TEXT("R36")); // 유물 효과음(2026-11-30)
	static constexpr double RadiusPixels = 300.0 / AARRelicPixelLayer::UnitsPerPixel;
	const FVector2D Z = Demo(Location), P = PlayerDemo();
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	FARRelicFlyer Fl; Fl.Start = FVector2D(P.X, P.Y - 6); Fl.LastTo = Z; Fl.Dur = .3; Fl.H = 20;
	Fl.Draw = [Self](FPB& B, const FARRelicFlyer& F)
	{
		if (const UARRelicPixelSpriteSet::FDecoded* S = Self.IsValid() && Self->SpriteSet ? Self->SpriteSet->Find(TEXT("TrapBox")) : nullptr)
			B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, F.Cur.X, F.Cur.Y);
	};
	Fl.OnArrive = [Self, Z, OnBurst](FARRelicFlyer&)
	{
		if (!Self.IsValid()) return;
		// 상자가 1초 동안 주변 적을 끌어모은다.
		Self->AddFx(1, [Self, Z](FPB& B, double K, double Tt)
		{
			if (const UARRelicPixelSpriteSet::FDecoded* S = Self.IsValid() && Self->SpriteSet ? Self->SpriteSet->Find(TEXT("TrapBox")) : nullptr)
				B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, Z.X, Z.Y - 4 + ((int32)FMath::FloorToDouble(Tt * 20) % 2));
			B.SwordRing(Z.X, Z.Y, RadiusPixels * (1 - K), H(TEXT("#c8a878")), .2, .4, 16, Tt * 4);
		});
		FARRelicFlyer Pull; Pull.Dur = 1; Pull.H = 0;
		Pull.Draw = [Self, Z](FPB& B, const FARRelicFlyer&)
		{
			UARRelicCombatHub* Hb = Self.IsValid() ? Self->Hub.Get() : nullptr;
			if (!Hb) return;
			const double Dt = FMath::Min(.05, (double)Self->GetWorld()->GetDeltaSeconds());
			for (AActor* E : Hb->GetLivingEnemies())
			{
				const FVector2D Ed = Demo(E->GetActorLocation()); const double D = FVector2D::Distance(Ed, Z);
				if (D >= RadiusPixels || D <= 10) continue;
				const FVector2D Nd = Ed + (Z - Ed) / D * 90 * Dt;
				FVector W = World(Nd, 0); W.Z = E->GetActorLocation().Z;
				E->SetActorLocation(W, true);
			}
		};
		Pull.OnArrive = [Self, Z, OnBurst](FARRelicFlyer&)
		{
			const FVector W = World(Z, 0);
			OnBurst.ExecuteIfBound(W);
			if (!Self.IsValid()) return;
			Self->FxFlash(W, 0, -4, 20, 14, TEXT("#ffcf8a"), .2f);
			Self->FxRing(W, 0, 0, 6, RadiusPixels, TEXT("#c8a878"), .35f, 18, .5f);
			Self->Punch(.06f, .2f);
		};
		Self->QueueFlyer(MoveTemp(Pull));
	};
	QueueFlyer(MoveTemp(Fl));
}

void UARRelicVfxSubsystem::SnareFly(FVector From, AActor* To, FARRelicFxTargetDelegate OnArrive)
{
	PlayRelicSound(TEXT("R31")); // 유물 효과음(2026-11-30)
	// relics_v7 N021.kill: fly({ x: e.x, y: e.y - 4, to: o, dur: .4, h: 20, draw: swordRing(f.cx, f.cy, 5, '#c8a878', .2, .5, 6, t * 6) })
	if (!To) return;
	const FVector2D F = Demo(From);
	FARRelicFlyer Fl; Fl.Start = FVector2D(F.X, F.Y - 4); Fl.Dur = .4; Fl.H = 20; Fl.Target = To; Fl.LastTo = Demo(GetVisualCenter(To)) + FVector2D(0, -8);
	Fl.Draw = [](FPB& B, const FARRelicFlyer& Q) { B.SwordRing(Q.Cur.X, Q.Cur.Y, 5, H(TEXT("#c8a878")), .2, .5, 6, B.Time * 6); };
	Fl.OnArrive = [OnArrive](FARRelicFlyer& Q) { AActor* Tg = Q.Target.Get(); if (Tg) OnArrive.ExecuteIfBound(Tg, GetVisualCenter(Tg)); };
	QueueFlyer(MoveTemp(Fl));
}

void UARRelicVfxSubsystem::CaptureBolt(AActor* Target, bool bWasPrey, FARRelicFxTargetDelegate OnArrive)
{
	PlayRelicSound(TEXT("R32")); // 유물 효과음(2026-11-30)
	// vfx_v16 N023.q
	if (!Target) return;
	const FVector2D E = Demo(GetVisualCenter(Target)), P = PlayerDemo(); const double A0 = FMath::Atan2(E.Y - 6 - (P.Y - 6), E.X - P.X);
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	AddFx(.4, [Self, A0](FPB& B, double K, double Tt)
	{
		if (!Self.IsValid()) return;
		const double Kick = Tt > .12 && Tt < .2 ? 3 * (1 - (Tt - .12) / .08) : 0; const FVector2D Hd = Self->XbHold(A0);
		B.Alpha = (float)(K < .8 ? 1 : (1 - K) * 5); DrawXbow(B, Hd.X, Hd.Y, A0, Kick, Tt < .12); B.Alpha = 1.f;
	});
	TWeakObjectPtr<AActor> WT(Target);
	FARRelicFlyer Timer; Timer.Dur = .12; Timer.H = 0;
	Timer.OnArrive = [Self, WT, A0, bWasPrey, OnArrive](FARRelicFlyer&)
	{
		AActor* Tg = WT.Get();
		if (!Self.IsValid() || !Tg) return;
		const FVector2D Hd = Self->XbHold(A0), Tp(Hd.X + FMath::Cos(A0) * 11, Hd.Y + FMath::Sin(A0) * 11);
		Self->Sparks(World(Tp, 0), 0, 0, 5, TEXT("steel"), 70, .15f);
		FARRelicFlyer Fl; Fl.Start = Tp; Fl.H = 0; Fl.Target = Tg; Fl.LastTo = Demo(GetVisualCenter(Tg)) + FVector2D(0, -8);
		Fl.Dur = FMath::Max(.08, FVector2D::Distance(Tp, Fl.LastTo) / 600);
		Fl.Draw = [Self, A0](FPB& B, const FARRelicFlyer& F)
		{
			for (int32 I = 0; I < F.Trail.Num(); ++I) { B.Alpha = (float)(.2 + I * .1); B.Rect(F.Trail[I].X, F.Trail[I].Y, 1, 1, H(TEXT("#e8e2cf"))); }
			B.Alpha = 1.f;
			const int32 N = F.Trail.Num(); double G = A0;
			if (N >= 2 && FVector2D::Distance(F.Trail[N - 2], F.Trail[N - 1]) >= .01) G = FMath::Atan2(F.Trail[N - 1].Y - F.Trail[N - 2].Y, F.Trail[N - 1].X - F.Trail[N - 2].X);
			if (const UARRelicPixelSpriteSet::FDecoded* S = Self.IsValid() && Self->SpriteSet ? Self->SpriteSet->Find(TEXT("Quarrel")) : nullptr)
				B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, F.Cur.X, F.Cur.Y, G);
		};
		Fl.OnArrive = [Self, bWasPrey, OnArrive](FARRelicFlyer& F)
		{
			AActor* T2 = F.Target.Get();
			if (!Self.IsValid() || !T2) return;
			Self->Sparks(GetVisualCenter(T2), 0, -6, 6, TEXT("steel"), 70, .25f);
			if (bWasPrey)
			{
				const FVector2D Ed = Demo(GetVisualCenter(T2));
				Self->AddFx(2, [Ed](FPB& B, double, double)
				{
					for (const double Dx : { -11.0, 11.0 })
					{
						const FVector2D A(Ed.X + Dx, Ed.Y + 13), Bb(Ed.X + Dx * .3, Ed.Y - 4); const int32 N = FMath::Max(1, (int32)FMath::FloorToDouble(FVector2D::Distance(A, Bb) / 5));
						for (int32 I = 0; I <= N; ++I) { const double X = FMath::Lerp(A.X, Bb.X, (double)I / N), Y = FMath::Lerp(A.Y, Bb.Y, (double)I / N); B.Rect(X - 2, Y - 1, 4, 3, I % 2 ? H(TEXT("#6a6a76")) : H(TEXT("#b8b8c8"))); }
					}
				});
				Self->Punch(.05f, .15f);
			}
			OnArrive.ExecuteIfBound(T2, GetVisualCenter(T2));
		};
		Self->QueueFlyer(MoveTemp(Fl));
	};
	QueueFlyer(MoveTemp(Timer));
}

FVector UARRelicVfxSubsystem::GetApproachPoint(AActor* Target, float RX, float RY) const
{
	if (!Target) return FVector::ZeroVector;
	const FVector2D O = Demo(Target->GetActorLocation()), P = PlayerDemo(); const double A = FMath::Atan2(P.Y - O.Y, P.X - O.X);
	return World(FVector2D(O.X + FMath::Cos(A) * RX, O.Y + FMath::Sin(A) * RY), 0);
}

// ---------------------------------------------------------------- 12단계 그로기

void UARRelicVfxSubsystem::IronBallSwing(AActor* Target)
{
	PlayRelicSound(TEXT("R33")); // 유물 효과음(2026-11-30)
	if (!Target) return;
	const FVector2D Pd = PlayerDemo(), E = Demo(GetVisualCenter(Target)); const FVector2D A(Pd.X, Pd.Y - 6), Bb(E.X, E.Y - 6);
	AddFx(.18, [A, Bb](FPB& B, double K, double)
	{
		const double U = FMath::Min(1.0, K * 2); const FVector2D P(FMath::Lerp(A.X, Bb.X, U), FMath::Lerp(A.Y, Bb.Y, U));
		const int32 N = FMath::Max(1, (int32)FMath::FloorToDouble(FVector2D::Distance(A, P) / 3));
		for (int32 I = 0; I <= N; ++I) B.Rect(FMath::Lerp(A.X, P.X, (double)I / N) - .5, FMath::Lerp(A.Y, P.Y, (double)I / N) - .5, 1, 1, H(TEXT("#6a6a76")));
		B.Rect(P.X - 3, P.Y - 3, 6, 6, H(TEXT("#2c2923"))); B.Rect(P.X - 2, P.Y - 2, 4, 4, H(TEXT("#8a8a96"))); B.Rect(P.X - 1, P.Y - 1, 2, 2, H(TEXT("#ffffff")));
	});
	Punch(.02f, 0);
}

void UARRelicVfxSubsystem::GroundChains(AActor* Target, float Seconds)
{
	PlayRelicSound(TEXT("R31")); // 유물 효과음(2026-11-30)
	if (!Target) return;
	const FVector2D E = Demo(GetVisualCenter(Target));
	AddFx(Seconds, [E](FPB& B, double K, double)
	{
		for (const double Dx : { -12.0, 12.0 })
		{
			const FVector2D A(E.X + Dx, E.Y + 14), Bb(E.X + Dx * .3, E.Y - 6 + K * 2); const int32 N = FMath::Max(1, (int32)FMath::FloorToDouble(FVector2D::Distance(A, Bb) / 5));
			for (int32 I = 0; I <= N; ++I) { const double X = FMath::Lerp(A.X, Bb.X, (double)I / N), Y = FMath::Lerp(A.Y, Bb.Y, (double)I / N); B.Rect(X - 2, Y - 1, 4, 3, I % 2 ? H(TEXT("#6a6a76")) : H(TEXT("#b8b8c8"))); }
		}
	});
}

// ---------------------------------------------------------------- 13단계 치명

void UARRelicVfxSubsystem::CrackLens(AActor* Target)
{
	PlayRelicSound(TEXT("R34")); // 유물 효과음(2026-11-30)
	if (!Target) return;
	const FVector2D E = Demo(GetVisualCenter(Target)); const double X = E.X + 8, Y0 = E.Y - 18;
	AddFx(.35, [X, Y0](FPB& B, double K, double)
	{
		if (K >= .85) return;
		const double Y = Y0 - K * 4; const int32 R = 5;
		for (int32 I = 0; I < 20; ++I) { const double A = I / 20.0 * 6.283; B.Rect(X + FMath::Cos(A) * R, Y + FMath::Sin(A) * R, 1, 1, I % 5 ? H(TEXT("#b8783a")) : H(TEXT("#ffd8a8"))); }
		for (int32 Yy = -R + 1; Yy < R; ++Yy) { const int32 Hw = (int32)FMath::FloorToDouble(FMath::Sqrt(FMath::Max(0.0, (double)(R - 1) * (R - 1) - Yy * Yy))); B.Rect(X - Hw, Y + Yy, Hw * 2 + 1, 1, H(TEXT("#a8d8ff"))); }
		B.Rect(X - 2, Y - 3, 2, 1, H(TEXT("#ffffff"))); B.Rect(X - 3, Y - 2, 1, 2, H(TEXT("#ffffff")));
		B.EdgeLine(FVector2D(X + 1, Y - 4), FVector2D(X - 1, Y + 3), H(TEXT("#4a78b8")));
		for (int32 Q = 0; Q < 4; ++Q) B.Rect(X + 4 + Q, Y + 4 + Q, 2, 2, H(TEXT("#7a4a20")));
	});
}

void UARRelicVfxSubsystem::ClockBell()
{
	PlayRelicSound(TEXT("R16")); // 유물 효과음(2026-11-30)
	// vfx_v11 N110.hit: 종 = 화면 위 가운데(W / 2), y -30 → 34(0.3초 이징), 2초 뒤 흔들리며 금빛 바람 줄기 호 3겹
	ClockPendingUntil = Now() + 2;
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	AddFx(2.6, [Self](FPB& B, double K, double Tt)
	{
		if (!Self.IsValid()) return;
		const double L0 = -B.OffsetX, T0 = -B.OffsetY, Bx = L0 + B.Width / 2.0;
		const double Drop = FMath::Min(1.0, Tt / .3), Sw = Tt > 2 ? FMath::Sin((Tt - 2) * 30) * (2.6 - Tt) * 6 : FMath::Sin(Tt * 3) * 1;
		B.Alpha = (float)(Tt > 2.3 ? (2.6 - Tt) / .3 : 1);
		if (const UARRelicPixelSpriteSet::FDecoded* S = Self->SpriteSet ? Self->SpriteSet->Find(TEXT("FallingBell")) : nullptr)
			B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, Bx + Sw, T0 + FMath::Lerp(-30.0, 34.0, Ease(Drop)), 0, -1, .5, 1);
		B.Alpha = 1.f;
		if (Tt > 2)
		{
			const double Kk = (Tt - 2) / .6; const FPal Go = Pal(TEXT("gold"));
			for (int32 R = 0; R < 3; ++R)
			{
				// windStreak(bx, 30, 20 + kk * 60 + r * 12, .35, PI - .7, [0, r ? gold1 : gold2, gold2], .5)
				const double Rr = 20 + Kk * 60 + R * 12, A0 = .35, Span = PI - .7; const int32 N = (int32)FMath::CeilToDouble(Span * Rr);
				const FColor C1 = R ? Go.C[1] : Go.C[2], C2 = Go.C[2];
				for (int32 I = 0; I <= N; ++I) { const double U = (double)I / N, A = A0 + Span * U; const int32 Th = U < .2 || U > .85 ? 1 : 2; B.Rect(Bx + FMath::Cos(A) * Rr, T0 + 30 + FMath::Sin(A) * Rr * .5, Th, 1, U > .6 ? C2 : C1); }
			}
		}
	});
	FARRelicFlyer Timer; Timer.Dur = 2; Timer.H = 0;
	Timer.OnArrive = [Self](FARRelicFlyer&) { if (Self.IsValid()) Self->Punch(.08f, .25f); };
	QueueFlyer(MoveTemp(Timer));
}

void UARRelicVfxSubsystem::ClockBurst(AActor* Target)
{
	PlayRelicSound(TEXT("R36")); // 유물 효과음(2026-11-30)
	if (!Target) return;
	const FVector2D E = Demo(GetVisualCenter(Target)); const double X = E.X, Y = E.Y + 12;
	for (int32 Q = 0; Q < 6; ++Q)
	{
		const double A = Q / 6.0 * 6.283, V = Rnd(30, 60);
		AddFx(.5, [X, Y, A, V](FPB& B, double K, double Tt)
		{
			const FPal Go = Pal(TEXT("gold")); const double Px = X + FMath::Cos(A) * V * Tt, Py = Y + FMath::Sin(A) * V * Tt * .45 - 40 * Tt + 120 * Tt * Tt;
			B.DrawShard({ FVector2D(Px - 2, Py - 1), FVector2D(Px + 2, Py - 2), FVector2D(Px + 1, Py + 2) }, Go.C, 1 - K);
		});
	}
	Rays(GetVisualCenter(Target), 0, -4, 8, 16, TEXT("gold"), .3f, .6f);
}

// ---------------------------------------------------------------- 14단계 기술

bool UARRelicVfxSubsystem::FireWaterDrop(float OffsetX, float OffsetY, float Multiplier, FName RelicId)
{
	PlayRelicSound(TEXT("R26")); // 유물 효과음(2026-11-30)
	UARRelicCombatHub* Hb = Hub.Get();
	if (!Hb) return false;
	const FVector2D P = PlayerDemo(), S(P.X + OffsetX, P.Y + OffsetY);
	AActor* Best = nullptr; double Bd = 260;
	for (AActor* E : Hb->GetLivingEnemies()) { const double D = FVector2D::Distance(Demo(GetVisualCenter(E)), P); if (D < Bd) { Bd = D; Best = E; } }
	if (!Best) return false;
	const FVector2D E = Demo(GetVisualCenter(Best)); const double A = FMath::Atan2(E.Y - P.Y, E.X - P.X);
	FARRelicProjectile Pr; Pr.P = S; Pr.V = FVector2D(FMath::Cos(A) * 300, FMath::Sin(A) * 300); Pr.Life = .9; Pr.R = 10;
	Pr.Draw = [](FPB& B, const FARRelicProjectile& Q)
	{
		for (int32 I = 0; I < Q.Trail.Num(); ++I) { if (I % 2) continue; B.Alpha = (float)(.2 + I * .1); B.Rect(Q.Trail[I].X, Q.Trail[I].Y, 1, 1, H(TEXT("#9cd8ff"))); }
		B.Alpha = 1.f;
		const double X = Q.P.X, Y = Q.P.Y;
		B.Rect(X - 1, Y - 2, 3, 4, H(TEXT("#6fb0f0"))); B.Rect(X, Y - 3, 1, 1, H(TEXT("#6fb0f0"))); B.Rect(X - 1, Y + 1, 3, 1, H(TEXT("#2a5a9a"))); B.Rect(X - 1, Y - 1, 1, 1, H(TEXT("#ffffff")));
	};
	TWeakObjectPtr<UARRelicCombatHub> WH(Hb);
	Pr.OnHit = [WH, Multiplier, RelicId](AActor* O) { if (WH.IsValid()) WH->ApplyRelicDamage(O, Multiplier, EARDamageAttribute::Magic, RelicId, EARRelicDamageKind::Summon); };
	QueueProjectile(MoveTemp(Pr));
	return true;
}

void UARRelicVfxSubsystem::KettleSteam(FVector Location)
{
	PlayRelicSound(TEXT("R26")); // 유물 효과음(2026-11-30)
	FxRise(Location, 0, -6, 14, TEXT("#e8e8f0"), .6f, 14);
	FxRing(Location, 0, -4, 4, 34, TEXT("#c8ccd8"), .35f, 16, .7f);
}

// ---------------------------------------------------------------- 공용 기능 대신(유물 쪽)

void UARRelicVfxSubsystem::BeginHitStop(float Seconds)
{
	// engine.js: hitstop 동안 update를 멈춤(그리기는 계속). 게임 시간 배율을 거의 0으로 두고 실제 시간으로 풀어 줌
	UWorld* W = GetWorld();
	if (!W) return;
	const double Until = FPlatformTime::Seconds() + Seconds;
	StopUntilReal = FMath::Max(StopUntilReal, Until);
	if (bStopping) return;
	bStopping = true;
	StopOldDilation = UGameplayStatics::GetGlobalTimeDilation(this);
	UGameplayStatics::SetGlobalTimeDilation(this, .0001f);
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Self](float)
	{
		if (!Self.IsValid()) return false;
		if (FPlatformTime::Seconds() < Self->StopUntilReal) return true;
		UGameplayStatics::SetGlobalTimeDilation(Self.Get(), Self->StopOldDilation);
		Self->bStopping = false;
		return false;
	}));
}

static FGuid RelicCounterId(UObject* Item)
{
	const UARLoadoutItemInstance* I = Cast<UARLoadoutItemInstance>(Item);
	return I ? I->GetInstanceId() : FGuid();
}

void UARRelicVfxSubsystem::SetHudCounter(UObject* ItemInstance, int32 Count, bool bOn, float Blink)
{
	const UARLoadoutItemInstance* I = Cast<UARLoadoutItemInstance>(ItemInstance);
	UARRelicHudOverlay* Ov = EnsureHudOverlay();
	if (!I || !Ov) return;
	UTexture2D* Icon = I->GetItemDefinition() ? I->GetItemDefinition()->Icon.LoadSynchronous() : nullptr;
	Ov->SetCounter(I->GetInstanceId(), Icon, Count, bOn, Blink);
}

void UARRelicVfxSubsystem::RemoveHudCounter(UObject* ItemInstance)
{
	if (UARRelicHudOverlay* Ov = EnsureHudOverlay()) Ov->RemoveCounter(RelicCounterId(ItemInstance));
}

void UARRelicVfxSubsystem::SetHudGauge(UObject* ItemInstance, float Fraction)
{
	const UARLoadoutItemInstance* I = Cast<UARLoadoutItemInstance>(ItemInstance);
	UARRelicHudOverlay* Ov = EnsureHudOverlay();
	if (!I || !Ov) return;
	UTexture2D* Icon = I->GetItemDefinition() ? I->GetItemDefinition()->Icon.LoadSynchronous() : nullptr;
	Ov->SetCounter(I->GetInstanceId(), Icon, -1, Fraction >= 1.f, 0.f);
	Ov->SetCounterFill(I->GetInstanceId(), Fraction);
}

FString UARRelicVfxSubsystem::DescribeHudCountersForTest()
{
	UARRelicHudOverlay* Ov = EnsureHudOverlay();
	return Ov ? Ov->DescribeCountersForTest() : FString(TEXT("no overlay"));
}

void UARRelicVfxSubsystem::ShowRelicIconPop(const UARItemDefinition* Definition, AActor* Follow, float Seconds)
{
	UARRelicHudOverlay* Ov = Definition ? EnsureHudOverlay() : nullptr;
	if (Ov) Ov->AddIconPop(Definition->Icon.LoadSynchronous(), Follow, Seconds);
}

void UARRelicVfxSubsystem::LaunchOrbToHudIcon(FVector From, float FromOffsetY, UObject* ItemInstance, const FString& Color, float Size, float Duration, float Height)
{
	PlayRelicSound(TEXT("R18")); // 유물 효과음(2026-11-30)
	const FGuid Id = RelicCounterId(ItemInstance);
	FARRelicFlyer Fl; Fl.Start = Demo(From) + FVector2D(0, FromOffsetY); Fl.Dur = Duration; Fl.H = Height;
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	Fl.ToFn = [Self, Id](FVector2D& O)
	{
		UARRelicHudOverlay* Ov = Self.IsValid() ? Self->EnsureHudOverlay() : nullptr; APlayerController* PC = Self.IsValid() ? UGameplayStatics::GetPlayerController(Self.Get(), 0) : nullptr;
		FVector2D Px; FVector Wl, Dir;
		if (!Ov || !PC || !Ov->GetCounterIconCenter(Id, Px) || !PC->DeprojectScreenPositionToWorld(Px.X, Px.Y, Wl, Dir)) return false;
		O = Demo(Wl); return true;
	};
	if (!Fl.ToFn(Fl.LastTo)) Fl.LastTo = Fl.Start;
	const FColor Col = FPB::Hex(*Color); const double Sz = Size;
	Fl.Draw = [Col, Sz](FPB& B, const FARRelicFlyer& F) { DrawOrbFlyer(B, F, Col, Sz); };
	QueueFlyer(MoveTemp(Fl));
}

// ---------------------------------------------------------------- 공격 시작·순환

void UARRelicVfxSubsystem::BloodBladeVolley(const TArray<AActor*>& Targets, int32 N)
{
	PlayRelicSound(TEXT("R20")); // 유물 효과음(2026-11-30)
	const FVector2D P = PlayerDemo(); const double T0 = Now();
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	for (int32 K = 0; K < N; ++K)
	{
		AActor* E = Targets[K % Targets.Num()];
		const double A0 = T0 * 3 + (double)K / N * 6.28;
		FARRelicFlyer Fl; Fl.Start = FVector2D(P.X + FMath::Cos(A0) * 14, P.Y - 6 + FMath::Sin(A0) * 7); Fl.Dur = .18 + K * .03; Fl.H = 4; Fl.Target = E;
		Fl.LastTo = Demo(GetVisualCenter(E)) + FVector2D(0, -8);
		Fl.Draw = [](FPB& B, const FARRelicFlyer& F)
		{
			const FVector2D Tg(F.LastTo.X, F.LastTo.Y + 8); const double G = FMath::Atan2(Tg.Y - F.Start.Y, Tg.X - F.Start.X);
			for (int32 Q = 0; Q < 6; ++Q) B.Rect(F.Cur.X - FMath::Cos(G) * Q, F.Cur.Y - FMath::Sin(G) * Q, 2, 2, Q < 2 ? H(TEXT("#ff8a7a")) : H(TEXT("#c0302a")));
		};
		Fl.OnArrive = [Self](FARRelicFlyer& F)
		{
			AActor* Tg = F.Target.Get(); UARRelicCombatHub* Hb = Self.IsValid() ? Self->Hub.Get() : nullptr;
			if (!Tg || !Hb || !Hb->IsEnemyActor(Tg)) return;
			Hb->ApplyRelicDamage(Tg, .4f, EARDamageAttribute::Physical, TEXT("S12"), EARRelicDamageKind::Extra);
			if (Self.IsValid()) Self->FxShards(GetVisualCenter(Tg), 0, -6, 4, TEXT("#c0302a"), 40, .2f);
		};
		QueueFlyer(MoveTemp(Fl));
	}
}

void UARRelicVfxSubsystem::FireCrescent(float Multiplier, FName RelicId)
{
	PlayRelicSound(TEXT("R20")); // 유물 효과음(2026-11-30)
	UARRelicCombatHub* Hb = Hub.Get();
	if (!Hb) return;
	const FVector F = Hb->GetPlayerFacing(); const double A = FMath::Atan2(-F.X, F.Y); const FVector2D P = PlayerDemo();
	FARRelicProjectile Pr; Pr.P = FVector2D(P.X, P.Y - 6); Pr.V = FVector2D(FMath::Cos(A) * 320, FMath::Sin(A) * 320); Pr.Life = .7; Pr.R = 14; Pr.bPierce = true;
	Pr.Draw = [A](FPB& B, const FARRelicProjectile& Q)
	{
		const FPal Bl = Pal(TEXT("blood"));
		for (int32 K = 0; K <= 14; ++K)
		{
			const double U = K / 14.0, Aa = A - 1 + U * 2; const int32 Th = FMath::Max(1, (int32)FPB::JsRound(3.5 * FMath::Sin(PI * U)));
			for (int32 Qq = 0; Qq < Th; ++Qq) B.Rect(Q.P.X + FMath::Cos(Aa) * (10 - Qq), Q.P.Y + FMath::Sin(Aa) * (10 - Qq), 1, 1, Qq == 0 ? Bl.C[0] : Qq == Th - 1 ? Bl.C[2] : Bl.C[1]);
		}
	};
	TWeakObjectPtr<UARRelicCombatHub> WH(Hb);
	Pr.OnHit = [WH, Multiplier, RelicId](AActor* O) { if (WH.IsValid()) WH->ApplyRelicDamage(O, Multiplier, EARDamageAttribute::Physical, RelicId, EARRelicDamageKind::Summon); };
	QueueProjectile(MoveTemp(Pr));
}

void UARRelicVfxSubsystem::GroundCrack(FVector Location, float Seconds)
{
	PlayRelicSound(TEXT("R34")); // 유물 효과음(2026-11-30)
	FARRelicZone Z; Z.Id = NextZoneId++; Z.Visual = EARRelicZoneVisual::GroundCrack; Z.P = Demo(Location) + FVector2D(0, 10); Z.D = Seconds; Z.R = 0; Z.Every = 1e9;
	QueueZone(MoveTemp(Z));
}

void UARRelicVfxSubsystem::InkToHud(FVector From, float FromOffsetY, FARRelicFxLocationDelegate OnArrive)
{
	PlayRelicSound(TEXT("R35")); // 유물 효과음(2026-11-30)
	// relics_v7 N044: to (12 + 160 + 40, H - 30) = 체력 바 왼쪽(x + 8 = 20)에서 +192, 바 위(H - 42)에서 +12
	FARRelicFlyer Fl; Fl.Start = Demo(From) + FVector2D(0, FromOffsetY); Fl.Dur = .4; Fl.H = 16;
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	Fl.ToFn = [Self](FVector2D& O)
	{
		UARRelicHudOverlay* Ov = Self.IsValid() ? Self->EnsureHudOverlay() : nullptr; APlayerController* PC = Self.IsValid() ? UGameplayStatics::GetPlayerController(Self.Get(), 0) : nullptr;
		FVector2D Px; FVector Wl, Dir;
		if (!Ov || !PC || !Ov->GetHudPoint(192, 12, Px) || !PC->DeprojectScreenPositionToWorld(Px.X, Px.Y, Wl, Dir)) return false;
		O = Demo(Wl); return true;
	};
	if (!Fl.ToFn(Fl.LastTo)) Fl.LastTo = Fl.Start;
	Fl.Draw = [](FPB& B, const FARRelicFlyer& F)
	{
		for (int32 J = 0; J < F.Trail.Num(); ++J) { B.Alpha = (float)(.2 + J * .1); B.Rect(F.Trail[J].X, F.Trail[J].Y, 2, 2, H(TEXT("#3a3a5a"))); }
		B.Alpha = 1.f; B.Rect(F.Cur.X - 2, F.Cur.Y - 2, 4, 4, H(TEXT("#1a1a2a"))); B.Rect(F.Cur.X - 1, F.Cur.Y - 2, 2, 1, H(TEXT("#6a6a9a")));
	};
	Fl.OnArrive = [OnArrive](FARRelicFlyer& F) { OnArrive.ExecuteIfBound(World(F.LastTo, 0)); };
	QueueFlyer(MoveTemp(Fl));
}

void UARRelicVfxSubsystem::SetHudFlowLine(int32 Index, float Fraction)
{
	if (UARRelicHudOverlay* Ov = EnsureHudOverlay()) Ov->SetFlowLine(Index, Fraction);
}

void UARRelicVfxSubsystem::FlowBar(EARRelicHudBar From, EARRelicHudBar To, FARRelicFxLocationDelegate OnArrive)
{
	PlayRelicSound(TEXT("R35")); // 유물 효과음(2026-11-30)
	FVector2D A;
	if (!HudBarDemo(From, A)) return;
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	for (int32 I = 0; I < 4; ++I)
	{
		FARRelicFlyer Fl; Fl.Start = FVector2D(A.X - I * 6, A.Y); Fl.Dur = .45 + I * .05; Fl.H = 10;
		Fl.ToFn = [Self, To](FVector2D& O) { return Self.IsValid() && Self->HudBarDemo(To, O); };
		if (!Fl.ToFn(Fl.LastTo)) Fl.LastTo = Fl.Start;
		const FColor Col = H(TEXT("#9cd8ff"));
		Fl.Draw = [Col](FPB& B, const FARRelicFlyer& F) { DrawOrbFlyer(B, F, Col, 2); };
		if (I == 0) Fl.OnArrive = [Self, To, OnArrive](FARRelicFlyer& F) { if (Self.IsValid()) Self->PulseHud(To, .3f); OnArrive.ExecuteIfBound(World(F.LastTo, 0)); };
		QueueFlyer(MoveTemp(Fl));
	}
}

void UARRelicVfxSubsystem::SpriteRise(FVector Location, float OffsetX, float OffsetY, FName Sprite, float Duration, float RisePixels, bool bFlipBlink)
{
	const FVector2D P = Demo(Location) + FVector2D(OffsetX, OffsetY); const double Rise = RisePixels;
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	AddFx(Duration, [Self, P, Sprite, Rise, bFlipBlink](FPB& B, double K, double)
	{
		if (const UARRelicPixelSpriteSet::FDecoded* S = Self.IsValid() && Self->SpriteSet ? Self->SpriteSet->Find(Sprite) : nullptr)
			B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, P.X, P.Y - K * Rise, 0, 1 - K, .5, .5, bFlipBlink && (int32)FMath::FloorToDouble(K * 6) % 2 == 1);
	});
}

// ---------------------------------------------------------------- 남은 21종 1묶음

void UARRelicVfxSubsystem::SiegeBell(AActor* Target)
{
	PlayRelicSound(TEXT("R16")); // 유물 효과음(2026-11-30)
	if (!Target) return;
	const FVector2D E = Demo(GetVisualCenter(Target)); const double X = E.X, Y = E.Y;
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	AddFx(.5, [Self, X, Y](FPB& B, double K, double)
	{
		if (const UARRelicPixelSpriteSet::FDecoded* S = Self.IsValid() && Self->SpriteSet ? Self->SpriteSet->Find(TEXT("FallingBell")) : nullptr)
			B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, X, Y - 26 + FMath::Sin(K * 40) * (1 - K) * 2, 0, 1 - K, .5, 1);
	});
	FxRing(GetVisualCenter(Target), 0, -10, 6, 70, TEXT("#e8b55e"), .45f, 22, .6f);
}

void UARRelicVfxSubsystem::HammerDrop(FVector Location, FARRelicFxLocationDelegate OnImpact)
{
	PlayRelicSound(TEXT("R33")); // 유물 효과음(2026-11-30)
	const FVector2D P = Demo(Location); const double X = P.X, Y = P.Y;
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	AddFx(.22, [Self, X, Y](FPB& B, double K, double)
	{
		if (const UARRelicPixelSpriteSet::FDecoded* S = Self.IsValid() && Self->SpriteSet ? Self->SpriteSet->Find(TEXT("SiegeHammer")) : nullptr)
			B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, X, FMath::Lerp(Y - 90, Y - 6, K * K), 0, -1, .5, 1);
	});
	FARRelicFlyer Timer; Timer.Dur = .22; Timer.H = 0;
	Timer.OnArrive = [Self, X, Y, OnImpact](FARRelicFlyer&)
	{
		const FVector W = World(FVector2D(X, Y), 0);
		OnImpact.ExecuteIfBound(W);
		if (!Self.IsValid()) return;
		Self->GroundCrack(World(FVector2D(X, Y - 6), 0), 2);
		Self->FxRing(W, 0, 4, 6, 46, TEXT("#e8b55e"), .4f, 20, .45f);
		Self->FxShards(W, 0, 0, 14, TEXT("#a89878"), 90, .45f, 2, 140);
		Self->Punch(.08f, .3f, .1f, TEXT("#e8b55e"));
	};
	QueueFlyer(MoveTemp(Timer));
}

// ---------------------------------------------------------------- 남은 21종 2묶음

TArray<AActor*> UARRelicVfxSubsystem::EnemyProjectiles() const
{
	TArray<AActor*> Out;
	if (!EnemyProjectileClass || !GetWorld()) return Out;
	for (TActorIterator<AActor> It(GetWorld(), EnemyProjectileClass); It; ++It) if (IsValid(*It) && !It->IsActorBeingDestroyed()) Out.Add(*It);
	return Out;
}

void UARRelicVfxSubsystem::DeployWall(AActor* AimAt, float Seconds)
{
	PlayRelicSound(TEXT("RU06")); // 유물 효과음(2026-11-30)
	UARRelicCombatHub* Hb = Hub.Get();
	const FVector2D P = PlayerDemo(); double A;
	if (AimAt) { const FVector2D E = Demo(GetVisualCenter(AimAt)); A = FMath::Atan2(E.Y - P.Y, E.X - P.X); }
	else { const FVector F = Hb ? Hb->GetPlayerFacing() : FVector(1, 0, 0); A = FMath::Atan2(-F.X, F.Y); }
	FWall W; W.P = FVector2D(P.X + FMath::Cos(A) * 30, P.Y + FMath::Sin(A) * 22); W.End = Now() + Seconds; W.Born = Now();
	Walls.Add(W);
}

// ---------------------------------------------------------------- 위네브그르두헤르(vfx_v15)
static const FColor& ShGold(int32 I) { static const FColor C[3] = { H(TEXT("#7a4a10")), H(TEXT("#d89a3a")), H(TEXT("#ffe9a8")) }; return C[I]; }
static const FColor& ShBlue(int32 I) { static const FColor C[3] = { H(TEXT("#1a2458")), H(TEXT("#2e4596")), H(TEXT("#5f86d8")) }; return C[I]; }
static const FColor& ShWood(int32 I) { static const FColor C[3] = { H(TEXT("#4a2e18")), H(TEXT("#7a5230")), H(TEXT("#a87a48")) }; return C[I]; }

void UARRelicVfxSubsystem::SetN123Active(bool bOn)
{
	if (bOn) PlayRelicSound(TEXT("RU04")); // 유물 효과음(2026-11-30)
	bN123 = bOn;
	if (bOn) { WnRot = 0; WnCharge = 0; WnGiant = 0; WnAsmAt = -9; WnBurstAt = -9; for (FFrag& F : Frags) { F = FFrag(); F.Spin = Rnd(0, 6); } }
}

FVector2D UARRelicVfxSubsystem::WnFragPos(int32 I, bool& bBack) const
{
	const FVector2D P = PlayerDemo(); const double A = WnRot + 2.0 * PI * I / UE_ARRAY_COUNT(Frags);
	bBack = FMath::Sin(A) < 0;
	return FVector2D(P.X + FMath::Cos(A) * 21, P.Y - 2 + FMath::Sin(A) * 10 + FMath::Sin(Now() * 3 + I) * 1.5);
}

void UARRelicVfxSubsystem::WnBlock(int32 I)
{
	const double Time = Now();
	double LastRecovery = Time;
	for (const FFrag& Frag : Frags) LastRecovery = FMath::Max(LastRecovery, Frag.Cd);
	Frags[I].Cd = LastRecovery + 4; Frags[I].Kick = 4; Frags[I].Flash = Time + .12; ++WnCharge;
	if (WnCharge >= 12 && !(WnGiant > Now()))
	{
		WnGiant = Now() + 3; WnCharge = 0; WnAsmAt = Now(); Punch(.08f, .25f);
		FxRing(World(PlayerDemo(), 0), 0, 4, 8, 40, TEXT("#e8b55e"), .35f, 20, .5f);
	}
}

static UObject* ReadObjectProp(UObject* O, FName Name)
{
	if (FObjectPropertyBase* P = O ? CastField<FObjectPropertyBase>(O->GetClass()->FindPropertyByName(Name)) : nullptr) return P->GetObjectPropertyValue_InContainer(O);
	return nullptr;
}

void UARRelicVfxSubsystem::WnReflect(AActor* Proj, const FVector2D& From)
{
	// wnReflect: 쏜 적(없으면 400px 안 가까운 적) 쪽으로 초당 420px, 맞으면 위력의 100%(깊이 0) + 보호막 3% 구슬
	UARRelicCombatHub* Hb = Hub.Get();
	if (!Hb) return;
	AActor* Src = Cast<AActor>(ReadObjectProp(Proj, TEXT("Source")));
	if (!Hb->IsEnemyActor(Src)) Src = Hb->GetNearestEnemy(World(PlayerDemo(), 0), 400, nullptr);
	const FVector2D Pp = Proj ? Demo(Proj->GetActorLocation()) : PlayerDemo();
	double Ang;
	if (Src) { const FVector2D S = Demo(GetVisualCenter(Src)); Ang = FMath::Atan2(S.Y - 6 - From.Y, S.X - From.X); }
	else { const FVector2D P = PlayerDemo(); Ang = FMath::Atan2(Pp.Y - P.Y, Pp.X - P.X); }
	if (Proj) Proj->Destroy();
	static const FName Steel(TEXT("steel"));
	Sparks(World(From, 0), 0, 0, 8, Steel, 100, .28f);
	FARRelicProjectile Pr; Pr.P = From; Pr.V = FVector2D(FMath::Cos(Ang) * 420, FMath::Sin(Ang) * 420); Pr.Life = 1.4; Pr.R = 10;
	Pr.Draw = [](FPB& B, const FARRelicProjectile& Q)
	{
		const FPal St = Pal(TEXT("steel"));
		for (int32 I = 0; I < Q.Trail.Num(); ++I) { B.Alpha = (float)(.2 + I * .12); B.Rect(Q.Trail[I].X - 1, Q.Trail[I].Y - 1, 2, 2, St.C[1]); }
		B.Alpha = 1.f; const double G = FMath::Atan2(Q.V.Y, Q.V.X);
		for (int32 K = 0; K < 9; ++K) B.Rect(Q.P.X - FMath::Cos(G) * K, Q.P.Y - FMath::Sin(G) * K, 2, 2, K < 2 ? H(TEXT("#ffffff")) : K < 5 ? St.C[2] : St.C[1]);
	};
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this); TWeakObjectPtr<UARRelicCombatHub> WH(Hb);
	Pr.OnHit = [Self, WH](AActor* E)
	{
		if (!WH.IsValid() || !Self.IsValid()) return;
		WH->ApplyRelicDamage(E, 1.f, EARDamageAttribute::Physical, TEXT("N123"), EARRelicDamageKind::Summon);
		Self->Sparks(GetVisualCenter(E), 0, -6, 8, TEXT("steel"), 80, .25f);
		APawn* Pl = UGameplayStatics::GetPlayerPawn(Self.Get(), 0);
		Self->LaunchOrbNative(GetVisualCenter(E), -6, Pl, TEXT("#e6f0ff"), 2, .3f, 8,
			[Player = TWeakObjectPtr<APawn>(Pl), Self, WH]()
			{
				if (!Player.IsValid() || !WH.IsValid() || !Self.IsValid() || !Self->bN123) return;
				FARShieldSpec Shield;
				Shield.Amount = WH->GetPlayerMaxHealth() * .03f;
				Shield.Duration = 5.f; // 0.11.0.1 E3: 10초 → 5초
				Shield.Source.Category = EARModifierSourceCategory::Relic;
				Shield.Source.SourceId = TEXT("N123");
				Shield.bReplaceTimedShieldsFromSameSource = true;
				bool bApplied = false;
				float Total = 0.f;
				UARResourceBlueprintLibrary::ApplyShield(Player.Get(), Shield, bApplied, Total);
			});
	};
	QueueProjectile(MoveTemp(Pr));
}

void UARRelicVfxSubsystem::TickN123(float Dt)
{
	UARRelicCombatHub* Hb = Hub.Get();
	if (!bN123 || !Hb) return;
	const double T = Now(); const FVector2D P = PlayerDemo();
	WnRot += Dt * (Hb->GetPlayerShieldPercent() > 0 ? 2.6 : 1.8);
	for (FFrag& F : Frags) { F.Kick = FMath::Max(0.0, F.Kick - Dt * 30); F.Spin += Dt * (F.Cd > T ? 9 : 2); }
	// 위협 방향: 가장 가까운 적 투사체, 없으면 300px 안 가까운 적, 없으면 바라보는 쪽
	const TArray<AActor*> Ps = EnemyProjectiles();
	double Th; AActor* Best = nullptr; double Bd = 1e18;
	for (AActor* Pj : Ps) { const double D = FVector2D::Distance(Demo(Pj->GetActorLocation()), P); if (D < Bd) { Bd = D; Best = Pj; } }
	if (!Best) Best = Hb->GetNearestEnemy(World(P, 0), 300, nullptr);
	if (Best) { const FVector2D Bp = Demo(Best->GetActorLocation()); Th = FMath::Atan2(Bp.Y - P.Y, Bp.X - P.X); }
	else { const FVector F = Hb->GetPlayerFacing(); Th = FMath::Atan2(-F.X, F.Y); }
	double D = Th - WnAng; while (D > PI) D -= 6.283; while (D < -PI) D += 6.283; WnAng += D * FMath::Min(1.0, Dt * 10.0);
	if (WnGiant > 0 && WnGiant <= T)
	{
		// 거대한 방패가 끝날 때 앞쪽으로 흩어지는 연출.
		WnGiant = 0; WnBurstAt = T;
		const FVector2D S(P.X + FMath::Cos(WnAng) * 22, P.Y - 4 + FMath::Sin(WnAng) * 12);
		TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
		for (int32 I = 0; I < 6; ++I)
		{
			const double A = WnAng + (I - 2.5) * .5;
			FARRelicProjectile Pr; Pr.P = S; Pr.V = FVector2D(FMath::Cos(A) * 260, FMath::Sin(A) * 260); Pr.Life = .45; Pr.R = 11;
			const double Spin0 = Rnd(0, 6);
			Pr.Draw = [Self, Spin0](FPB& B, const FARRelicProjectile& Q) { if (Self.IsValid()) Self->DrawFrag(B, Q.P.X, Q.P.Y, Spin0 + (.45 - Q.Life) * 24, true, 0); };
			QueueProjectile(MoveTemp(Pr));
		}
		Punch(.06f, .2f);
	}
	// 투사체 막기·되쏘기
	for (AActor* Pj : Ps)
	{
		if (!IsValid(Pj)) continue;
		const FVector2D Pp = Demo(Pj->GetActorLocation());
		if (WnGiant > T)
		{
			if (FVector2D::Distance(Pp, P) > 40) continue;
			double Da = FMath::Abs(FMath::Atan2(Pp.Y - P.Y, Pp.X - P.X) - WnAng); if (Da > PI) Da = 6.283 - Da;
			if (Da > 1.1) continue;
			WnReflect(Pj, FVector2D(P.X + FMath::Cos(WnAng) * 22, P.Y - 4 + FMath::Sin(WnAng) * 12));
			continue;
		}
		int32 Bi = -1; double Bdd = 16;
		for (int32 I = 0; I < UE_ARRAY_COUNT(Frags); ++I) { if (Frags[I].Cd > T) continue; bool bB; const FVector2D Fp = WnFragPos(I, bB); const double Dd = FVector2D::Distance(Fp, Pp); if (Dd < Bdd) { Bdd = Dd; Bi = I; } }
		if (Bi < 0)
		{
			if (FVector2D::Distance(Pp, P) > 14) continue;
			for (int32 I = 0; I < UE_ARRAY_COUNT(Frags); ++I) if (Frags[I].Cd <= T) { Bi = I; break; }
			if (Bi < 0) continue;
		}
		bool bB; const FVector2D Fp = WnFragPos(Bi, bB);
		WnReflect(Pj, Fp); WnBlock(Bi);
	}
}

void UARRelicVfxSubsystem::N123ModifyHurt(const FARCombatDamageRequest& Request, FARCombatDamageResult& Result)
{
	// 거대한 방패는 모든 피해를 막고, 개별 조각은 근접 피해를 절반으로 줄인다.
	if (!bN123) return;
	const double T = Now();
	if (WnGiant > T) { Result.FinalDamage = 0; return; }
	if (!Request.Attacker || FVector2D::Distance(Demo(Request.Attacker->GetActorLocation()), PlayerDemo()) > 40) return;
	for (int32 I = 0; I < UE_ARRAY_COUNT(Frags); ++I)
		if (Frags[I].Cd <= T)
		{
			bool bB; const FVector2D Fp = WnFragPos(I, bB);
			Sparks(World(Fp, 0), 0, 0, 6, TEXT("steel"), 70, .25f);
			WnBlock(I);
			Result.FinalDamage = FMath::RoundToInt(Result.FinalDamage * .5f);
			return;
		}
}

void UARRelicVfxSubsystem::DrawFrag(FARRelicPixelBuffer& B, double X, double Y, double Spin, bool bReady, double Kick) const
{
	const double C = FMath::Cos(Spin), S = FMath::Sin(Spin) * .6;
	const double Px[5] = { -4, 4, 4, 0, -4 }, Py[5] = { -4, -4, 1, 5, 1 };
	TArray<FVector2D> Pts;
	for (int32 I = 0; I < 5; ++I) Pts.Add(FVector2D(X + Px[I] * (.55 + .45 * FMath::Abs(C)) - Kick, Y + Py[I] + Px[I] * S * .3));
	const float Old = B.Alpha; B.Alpha = bReady ? 1.f : .45f;
	B.FillPoly(Pts, ShBlue(1));
	for (int32 I = 0; I < Pts.Num(); ++I) B.EdgeLine(Pts[I], Pts[(I + 1) % Pts.Num()], I == 0 ? ShGold(2) : ShGold(0));
	B.Rect(X - 1, Y - 2, 1, 3, ShBlue(2));
	B.Alpha = Old;
	if (bReady && ((int32)FMath::FloorToDouble(Now() * 4 + X)) % 7 == 0) B.Rect(X + 2, Y - 3, 1, 1, H(TEXT("#ffffff")));
}

void UARRelicVfxSubsystem::DrawGiantPhase(FARRelicPixelBuffer& B) const
{
	const FVector2D P = PlayerDemo(); const double T = Now(), K = FMath::Min(1.0, (T - WnAsmAt) / .25), A = WnAng;
	const double Gx = P.X + FMath::Cos(A) * 22, Gy = P.Y - 4 + FMath::Sin(A) * (FMath::Sin(A) < 0 ? 18 : 12);
	if (K < 1)
	{
		for (int32 I = 0; I < UE_ARRAY_COUNT(Frags); ++I) { bool bB; const FVector2D Fp = WnFragPos(I, bB); const double Tx = Gx + ((I % 2) - .5) * 12, Ty = Gy - 12 + (I / 2) * 12; DrawFrag(B, FMath::Lerp(Fp.X, Tx, Ease(K)), FMath::Lerp(Fp.Y, Ty, Ease(K)), Frags[I].Spin, true, 0); }
		return;
	}
	const double Cy = P.Y - 2;
	B.ArcDots(P.X, Cy, 36, A - .9, A + .9, 30, ShGold(0), 3, .6); B.ArcDots(P.X, Cy, 35, A - .8, A + .8, 28, ShGold(1), 2, .6); B.ArcDots(P.X, Cy, 34, A - .5, A + .5, 16, ShGold(2), 1, .6);
	// drawGiantShield(gx, gy, a, k)
	const int32 Hh = 40; const int32 Top = (int32)FPB::JsRound(Gy - Hh / 2.0); const double W = .55 + .45 * FMath::Abs(FMath::Sin(A)); const bool bBack = FMath::Sin(A) < -.25;
	for (int32 R = 0; R < Hh; ++R)
	{
		const int32 Base = R < 3 ? 12 + R : R < 22 ? 15 : FMath::Max(1, (int32)FPB::JsRound(15 * (1 - FMath::Pow((R - 22) / 18.0, 1.5))));
		const int32 Hw = FMath::Max(1, (int32)FPB::JsRound(Base * W));
		for (int32 Dx = -Hw; Dx < Hw; ++Dx)
		{
			const bool bEdge = Dx <= -Hw + 1 || Dx >= Hw - 2 || R < 2 || R == Hh - 1; const double U = (Dx + Hw) / (2.0 * Hw);
			FColor Cc = bEdge ? ((Dx < 0 || R < 2) ? ShGold(2) : ShGold(1)) : bBack ? ShWood(1) : (U > .2 && U < .34 && R < 30 ? ShBlue(2) : U > .74 || R > 30 ? ShBlue(0) : ShBlue(1));
			if (!bEdge && (R == 13 || R == 26 || Dx == 0)) Cc = ShGold(0);
			if (!bEdge && !bBack && FMath::Abs(Dx + R * .6 - (FMath::Fmod(T * .9, 1.6) * 60 - 38)) < 1) Cc = H(TEXT("#ffffff"));
			if (Dx == -Hw || Dx == Hw - 1) Cc = ShGold(0);
			B.Rect(Gx + Dx, Top + R, 1, 1, Cc);
		}
	}
	if (!bBack && W > .6)
	{
		const double Cx = Gx, Cy2 = Top + 15;
		B.Rect(Cx - 2, Cy2 - 8, 4, 16, ShGold(0)); B.Rect(Cx - FPB::JsRound(7 * W), Cy2 - 3, FPB::JsRound(14 * W), 4, ShGold(0));
		B.Rect(Cx - 1, Cy2 - 7, 2, 14, ShGold(2)); B.Rect(Cx - FPB::JsRound(6 * W), Cy2 - 2, FPB::JsRound(12 * W), 2, ShGold(1)); B.Rect(Cx - 1, Cy2 - 2, 2, 2, H(TEXT("#ffffff")));
	}
	for (int32 I = 0; I < 6; ++I) { const double Q = T * 2.5 + I * 1.047, Mx = Gx + FMath::Cos(Q) * 22, My = Gy + FMath::Sin(Q) * 10; B.Rect(Mx, My, 2, 2, FMath::Sin(Q) > 0 ? ShGold(2) : ShGold(1)); }
}

void UARRelicVfxSubsystem::DrawN123(FARRelicPixelBuffer& B, bool bOver) const
{
	if (!bN123) return;
	const double T = Now(); const FVector2D P = PlayerDemo();
	if (WnGiant > T) { if ((FMath::Sin(WnAng) >= 0) == bOver) DrawGiantPhase(B); return; }
	if (T - WnBurstAt < .45) return;
	const float Old = B.Alpha;
	if (bOver && T - WnBurstAt < .8) B.Alpha = (float)((T - WnBurstAt - .45) / .35);
	for (int32 I = 0; I < UE_ARRAY_COUNT(Frags); ++I)
	{
		bool bBack; const FVector2D Fp = WnFragPos(I, bBack);
		if (bBack == bOver) continue;
		DrawFrag(B, Fp.X, Fp.Y, Frags[I].Spin, Frags[I].Cd <= T, Frags[I].Kick);
		if (bOver && Frags[I].Flash > T) { const FPal St = Pal(TEXT("steel")); B.RaysFrame(Fp.X, Fp.Y, 6, 7, St.C, .5, 1); }
	}
	B.Alpha = Old;
	if (bOver) for (int32 I = 0; I < WnCharge; ++I) B.Rect(P.X - 11 + I * 2, P.Y + 17, 1, 1, H(TEXT("#fff3c8")));
}

// ---------------------------------------------------------------- 롱고미니아드
void UARRelicVfxSubsystem::ThrowLance(FVector To)
{
	PlayRelicSound(TEXT("RU05")); // 유물 효과음(2026-11-30)
	const FVector2D P = PlayerDemo(), Td = Demo(To); TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	FARRelicFlyer Fl; Fl.Start = FVector2D(P.X, P.Y - 10); Fl.LastTo = FVector2D(Td.X, Td.Y - 4); Fl.Dur = .22; Fl.H = 6;
	const double Rot = FMath::Atan2(Td.Y - Fl.Start.Y, Td.X - Fl.Start.X);
	Fl.Draw = [Self, Rot](FPB& B, const FARRelicFlyer& F) { if (const UARRelicPixelSpriteSet::FDecoded* S = Self.IsValid() && Self->SpriteSet ? Self->SpriteSet->Find(TEXT("LanceFlight")) : nullptr) B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, F.Cur.X, F.Cur.Y, Rot); };
	Fl.OnArrive = [Self, Td](FARRelicFlyer&)
	{
		if (!Self.IsValid()) return;
		Self->bLance = true; Self->LanceP = Td; Self->LanceEnd = Self->Now() + 4;
		Self->FxRing(World(Td, 0), 0, 6, 6, 60, TEXT("#ffe27a"), .45f, 22, .45f);
		Self->Punch(.06f, .2f, .08f, TEXT("#ffe27a"));
	};
	QueueFlyer(MoveTemp(Fl));
}

bool UARRelicVfxSubsystem::GetLance(FVector& Location) const
{
	if (!bLance) return false;
	Location = World(LanceP, 0);
	return true;
}

void UARRelicVfxSubsystem::RecallLance(FARRelicFxTargetDelegate OnHit)
{
	PlayRelicSound(TEXT("RU05")); // 유물 효과음(2026-11-30)
	UARRelicCombatHub* Hb = Hub.Get();
	if (!bLance || !Hb) return;
	bLance = false;
	const FVector2D L = LanceP, P = PlayerDemo(); const double A = FMath::Atan2(P.Y - L.Y, P.X - L.X), Len = FVector2D::Distance(L, P);
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	FARRelicFlyer Fl; Fl.Start = FVector2D(L.X, L.Y - 10); Fl.Dur = .2; Fl.H = 2;
	Fl.ToFn = [Self](FVector2D& O) { if (!Self.IsValid()) return false; O = Self->PlayerDemo() + FVector2D(0, -8); return true; };
	Fl.ToFn(Fl.LastTo);
	Fl.Draw = [Self, A](FPB& B, const FARRelicFlyer& F) { if (const UARRelicPixelSpriteSet::FDecoded* S = Self.IsValid() && Self->SpriteSet ? Self->SpriteSet->Find(TEXT("LanceFlight")) : nullptr) B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, F.Cur.X, F.Cur.Y, A); };
	QueueFlyer(MoveTemp(Fl));
	const FVector Dir(-FMath::Sin(A), FMath::Cos(A), 0);
	for (AActor* E : Hb->GetEnemiesOnLine(World(FVector2D(L.X, L.Y - 6), 0), Dir, Len, 16)) OnHit.ExecuteIfBound(E, GetVisualCenter(E));
	Punch(.08f, .25f, .1f, TEXT("#ffe27a"));
}

// ---------------------------------------------------------------- 아서의 망토 은신 모습
void UARRelicVfxSubsystem::UpdateStealthLook(float Dt)
{
	UARRelicCombatHub* Hb = Hub.Get(); APawn* Pl = UGameplayStatics::GetPlayerPawn(this, 0);
	const bool bOn = Hb && Pl && Hb->IsPlayerStealthed();
	if (bOn && !bStealthLook && GhostMaterial)
	{
		UPaperFlipbookComponent* Body = nullptr;
		TInlineComponentArray<UPaperFlipbookComponent*> Books(Pl);
		for (UPaperFlipbookComponent* Bk : Books) if (Bk && Bk->IsVisible() && Bk->GetFlipbook() && Bk != StealthCopy.Get()) { Body = Bk; break; }
		if (Body)
		{
			UPaperFlipbookComponent* O = NewObject<UPaperFlipbookComponent>(Pl, NAME_None, RF_Transient);
			O->SetupAttachment(Body); O->SetCollisionEnabled(ECollisionEnabled::NoCollision); O->SetCastShadow(false); O->RegisterComponent();
			UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(GhostMaterial, O);
			Mid->SetScalarParameterValue(TEXT("TintAmount"), 0.f); Mid->SetScalarParameterValue(TEXT("TintAlpha"), FMath::Pow(.35f, 1.5f)); Mid->SetScalarParameterValue(TEXT("MaskX"), 1.0e7f);
			O->SetMaterial(0, Mid); O->SetTranslucentSortPriority(Body->TranslucencySortPriority);
			Body->SetHiddenInGame(true, false);
			StealthBody = Body; StealthCopy = O; bStealthLook = true; PlayRelicSound(TEXT("RU09")); // 유물 효과음(2026-11-30)
		}
	}
	if (bStealthLook)
	{
		UPaperFlipbookComponent* Body = StealthBody.Get(); UPaperFlipbookComponent* O = StealthCopy.Get();
		if (!bOn || !Body || !O)
		{
			if (Body) Body->SetHiddenInGame(false, false);
			if (O) O->DestroyComponent();
			bStealthLook = false; StealthBody = nullptr; StealthCopy = nullptr;
			return;
		}
		if (O->GetFlipbook() != Body->GetFlipbook()) O->SetFlipbook(Body->GetFlipbook());
		O->SetPlaybackPositionInFrames(Body->GetPlaybackPositionInFrames(), false); O->Stop();
		// vfx_v9 N124.tick: 연기(60fps 기준 확률 .25)
		const FVector2D P = PlayerDemo();
		if (Chance(.25 * FMath::Min(1.0, Dt * 60.0))) AddParticle(FVector2D(P.X + Rnd(-8, 8), P.Y + Rnd(-6, 10)), FVector2D(Rnd(-6, 6), Rnd(-20, -8)), 0, .6, Chance(.5) ? H(TEXT("#4a4a5a")) : H(TEXT("#6a6a7a")), 2);
	}
}

// ---------------------------------------------------------------- 남은 21종 3묶음
static const FColor& Glass(int32 I) { static const FColor C[3] = { H(TEXT("#6a8aa8")), H(TEXT("#c8dcf0")), H(TEXT("#ffffff")) }; return C[I]; }

void UARRelicVfxSubsystem::CopyAttack(const FVector2D& At, double FaceAng, const FColor& Col, float Multiplier, FName RelicId)
{
	UARRelicCombatHub* Hb = Hub.Get();
	if (!Hb) return;
	const FVector2D F(FMath::Cos(FaceAng), FMath::Sin(FaceAng));
	if (Hb->IsRangedWeapon())
	{
		FARRelicProjectile Pr; Pr.P = FVector2D(At.X + F.X * 12, At.Y - 6 + F.Y * 12); Pr.V = F * 380; Pr.Life = .7; Pr.R = 10;
		Pr.Draw = [Col](FPB& B, const FARRelicProjectile& Q) { for (int32 I = 0; I < Q.Trail.Num(); ++I) { B.Alpha = (float)(.2 + I * .12); B.Rect(Q.Trail[I].X - 1, Q.Trail[I].Y - 1, 2, 2, Col); } B.Alpha = 1.f; B.Orb(Q.P.X, Q.P.Y, 3, Col, H(TEXT("#ffffff")), H(TEXT("#ffffff"))); };
		TWeakObjectPtr<UARRelicCombatHub> WH(Hb);
		Pr.OnHit = [WH, Multiplier, RelicId](AActor* E) { if (WH.IsValid()) WH->ApplyRelicDamage(E, Multiplier, EARDamageAttribute::Physical, RelicId, EARRelicDamageKind::Summon); };
		QueueProjectile(MoveTemp(Pr));
		return;
	}
	for (AActor* E : Hb->GetLivingEnemies())
	{
		const FVector2D Ep = Demo(E->GetActorLocation()) - At; const double D = Ep.Size();
		if (D < 54 && FVector2D::DotProduct(Ep, F) / FMath::Max(D, 1e-6) > .15) Hb->ApplyRelicDamage(E, Multiplier, EARDamageAttribute::Physical, RelicId, EARRelicDamageKind::Summon);
	}
}

void UARRelicVfxSubsystem::StartMirror()
{
	PlayRelicSound(TEXT("RU07")); // 유물 효과음(2026-11-30)
	UARRelicCombatHub* Hb = Hub.Get(); APawn* Pl = UGameplayStatics::GetPlayerPawn(this, 0);
	if (!Hb || !Pl) return;
	const FVector2D P = PlayerDemo();
	FDouble M; M.P = FVector2D(P.X + Rnd(-24, 24), P.Y + Rnd(-14, 14)); M.T = 3; M.bMirror = true; { const FVector F = Hb->GetPlayerFacing(); M.Face = FMath::Atan2(-F.X, F.Y); }
	Doubles.RemoveAll([](const FDouble& D) { return D.bMirror; });
	const FVector Mw(World(M.P, 0).X, World(M.P, 0).Y, Pl->GetActorLocation().Z);
	FxFlash(Mw, 0, -4, 14, 18, TEXT("#bfe8ff"), .2f);
	for (AActor* E : Hb->GetEnemiesWithin(Mw, 90, TArray<AActor*>())) Hb->PullEnemy(E, Mw, 20);
	for (int32 I = 0; I < 8; ++I)
	{
		const double A = I / 8.0 * 6.283;
		FARRelicFlyer Fl; Fl.Start = FVector2D(M.P.X + FMath::Cos(A) * 26, M.P.Y - 4 + FMath::Sin(A) * 16); Fl.LastTo = FVector2D(M.P.X, M.P.Y - 4); Fl.Dur = .18; Fl.H = 0;
		Fl.Draw = [](FPB& B, const FARRelicFlyer& F) { static const FColor Gp[3] = { H(TEXT("#6a8aa8")), H(TEXT("#c8dcf0")), H(TEXT("#ffffff")) }; B.DrawShard({ FVector2D(F.Cur.X - 2, F.Cur.Y), FVector2D(F.Cur.X, F.Cur.Y - 3), FVector2D(F.Cur.X + 2, F.Cur.Y + 1) }, Gp); };
		QueueFlyer(MoveTemp(Fl));
	}
	// drawMirror: 유리색 실루엣 두 겹(.8 / .35)
	SpawnPlayerGhostEx(Mw, 3, FLinearColor(Glass(1)), .8, .8, FVector2D::ZeroVector, false);
	SpawnPlayerGhostEx(Mw, 3, FLinearColor(Glass(2)), .35, .35, FVector2D(-1, 0), false);
	Doubles.Add(M);
}

void UARRelicVfxSubsystem::AddShade()
{
	PlayRelicSound(TEXT("RU08")); // 유물 효과음(2026-11-30)
	UARRelicCombatHub* Hb = Hub.Get(); APawn* Pl = UGameplayStatics::GetPlayerPawn(this, 0);
	if (!Hb || !Pl) return;
	FDouble S; S.P = Demo(Hb->GetRollStartLocation()); S.T = 1.5; { const FVector F = Hb->GetPlayerFacing(); S.Face = FMath::Atan2(-F.X, F.Y); }
	int32 N = 0; for (const FDouble& D : Doubles) if (!D.bMirror) ++N;
	if (N >= 3) { const int32 I = Doubles.IndexOfByPredicate([](const FDouble& D) { return !D.bMirror; }); if (I != INDEX_NONE) Doubles.RemoveAt(I); }
	FVector W = World(S.P, 0); W.Z = Pl->GetActorLocation().Z;
	SpawnPlayerGhostEx(W, 1.5, FLinearColor(FColor::FromHex(TEXT("#2a1a3a"))), .6, .6, FVector2D::ZeroVector, false);
	Doubles.Add(S);
}

void UARRelicVfxSubsystem::DoublesAttack(bool bMirror)
{
	UARRelicCombatHub* Hb = Hub.Get();
	if (!Hb) return;
	const FVector F = Hb->GetPlayerFacing(); const double Face = FMath::Atan2(-F.X, F.Y);
	for (FDouble& D : Doubles)
	{
		if (D.bMirror != bMirror) continue;
		if (D.bMirror)
		{
			if (AActor* O = Hb->GetNearestEnemy(World(D.P, 0), 200, nullptr)) { const FVector2D Op = Demo(O->GetActorLocation()); D.Face = FMath::Atan2(Op.Y - D.P.Y, Op.X - D.P.X); }
			D.Sw = .14; CopyAttack(D.P, D.Face, H(TEXT("#bfe8ff")), 1, TEXT("N111"));
		}
		else { D.Face = Face; D.Sw = .14; CopyAttack(D.P, D.Face, H(TEXT("#cdb8ff")), .35f, TEXT("N122")); }
	}
}

bool UARRelicVfxSubsystem::ShadowDagger(AActor* Target)
{
	PlayRelicSound(TEXT("RU08")); // 유물 효과음(2026-11-30)
	UARRelicCombatHub* Hb = Hub.Get();
	if (!Hb || !Target || ShadowUntil <= Now()) return false;
	ShadowUntil = -100;
	const FVector2D P = PlayerDemo(), E = Demo(GetVisualCenter(Target)); const double A = FMath::Atan2(E.Y - P.Y, E.X - P.X);
	const double Bx = E.X + FMath::Cos(A) * 16, By = E.Y + FMath::Sin(A) * 10 - 4;
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	AddFx(.35, [Self, Bx, By, A](FPB& B, double, double)
	{
		if (const UARRelicPixelSpriteSet::FDecoded* S = Self.IsValid() && Self->SpriteSet ? Self->SpriteSet->Find(TEXT("ShadowDagger")) : nullptr)
			B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, Bx - FMath::Cos(A) * 6, By + 2, A + PI);
	});
	FARRelicFlyer Timer; Timer.Dur = .1; Timer.H = 0; Timer.Target = Target;
	TWeakObjectPtr<UARRelicCombatHub> WH(Hb);
	Timer.OnArrive = [Self, WH](FARRelicFlyer& F)
	{
		AActor* Tg = F.Target.Get();
		if (!Tg || !WH.IsValid() || !WH->IsEnemyActor(Tg)) return;
		WH->ApplyRelicDamageIgnoreDefense(Tg, 2.f, EARDamageAttribute::Physical, TEXT("N122"), EARRelicDamageKind::Extra);
		if (!Self.IsValid()) return;
		Self->FxFlash(GetVisualCenter(Tg), 0, -6, 12, 14, TEXT("#cdb8ff"), .2f);
		Self->Punch(.07f, .2f, .1f, TEXT("#8a6ab8"));
	};
	QueueFlyer(MoveTemp(Timer));
	return true;
}

// ---- 엑스칼리버의 칼집
void UARRelicVfxSubsystem::SetN125Active(bool bOn)
{
	bN125 = bOn; Delays.Reset(); ScabBlood = 0; bRedSword = false;
	if (UARRelicHudOverlay* Ov = EnsureHudOverlay()) Ov->SetHealthPending(0);
}

void UARRelicVfxSubsystem::N125ModifyHurt(FARCombatDamageResult& Result)
{
	// relics_v7 N125.hurt: 절반만 지금, 절반은 3초에 나눠 / vfx_v15: 나눠 받은 피해가 칼집 피(최대 체력 50%)로
	UARRelicCombatHub* Hb = Hub.Get();
	if (!bN125 || !Hb || Result.FinalDamage <= 0) return;
	const double D = Result.FinalDamage, Half = D * .5;
	Result.FinalDamage = FMath::Max(0, FMath::RoundToInt(Half));
	FDelay Dl; Dl.A = Half; Dl.R = Half / 3; Delays.Add(Dl);
	const double Max = Hb->GetPlayerMaxHealth() * .5;
	ScabBlood = FMath::Min(Max, ScabBlood + Half);
	if (ScabBlood >= Max && !bRedSword && Max > 0) RedExcalibur();
}

void UARRelicVfxSubsystem::N125OnKill(AActor* Dead)
{
	PlayRelicSound(TEXT("RU01")); // 유물 효과음(2026-11-30)
	UARRelicCombatHub* Hb = Hub.Get();
	if (!bN125 || !Hb || !Dead) return;
	const float Heal = static_cast<float>(PendingSum() * .3);
	if (Heal <= 0.f) return;
	const FVector2D P = PlayerDemo();
	FxRing(World(P, 0), 9, 0, 4, 18, TEXT("#f2c04a"), .35f, 12);
	TWeakObjectPtr<UARRelicCombatHub> WH(Hb); APawn* Pl = UGameplayStatics::GetPlayerPawn(this, 0);
	LaunchOrbNative(GetVisualCenter(Dead), -8, Pl, TEXT("#f2c04a"), 3, .35f, 10, [WH, Heal]() { if (WH.IsValid()) WH->HealPlayer(Heal, TEXT("N125")); });
}

static void DrawRedBlade(FARRelicPixelBuffer& B, double X, double Y, double Ang, double Len)
{
	const double C = FMath::Cos(Ang), S = FMath::Sin(Ang);
	for (int32 Q = 0; Q < Len; ++Q)
	{
		const int32 W = Q > Len - 4 ? 0 : 1; const double Px = X + C * Q, Py = Y + S * Q;
		B.Rect(Px - S * W, Py + C * W, 1, 1, H(TEXT("#7a1d1d"))); B.Rect(Px + S * W, Py - C * W, 1, 1, H(TEXT("#ff8a7a"))); B.Rect(Px, Py, 1, 1, Q > Len - 3 ? H(TEXT("#ffffff")) : H(TEXT("#e0302a")));
	}
	for (int32 Q = -4; Q <= 4; ++Q) B.Rect(X + S * Q - C * 1, Y - C * Q - S * 1, 1, 1, H(TEXT("#e8b55e")));
	for (int32 Q = 1; Q < 5; ++Q) B.Rect(X - C * (Q + 1), Y - S * (Q + 1), 1, 1, H(TEXT("#5a2a1a")));
	B.Rect(X - C * 6, Y - S * 6, 2, 2, H(TEXT("#e8b55e")));
}

void UARRelicVfxSubsystem::RedExcalibur()
{
	// vfx_v15 redExcalibur: 칼집에서 뽑혀 솟음(0.25) → 한 바퀴 베기(0.3) → 칼집으로 돌아감
	UARRelicCombatHub* Hb = Hub.Get();
	if (!Hb) return;
	bRedSword = true; const double Blood = ScabBlood; ScabBlood = 0; Punch(.06f, .15f);
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	AddFx(.9, [Self](FPB& B, double, double Tt)
	{
		if (!Self.IsValid()) return;
		const FVector2D P = Self->PlayerDemo(); const FVector2D Sp(P.X + 10, P.Y + 2); const double Cx = P.X, Cy = P.Y - 4;
		if (Tt < .25) { const double U = Ease(Tt / .25); DrawRedBlade(B, FMath::Lerp(Sp.X, Cx, U), FMath::Lerp(Sp.Y, Cy - 26, U), -PI / 2, FPB::JsRound(10 + U * 26)); for (int32 Q = 0; Q < 2; ++Q) Self->AddParticle(FVector2D(FMath::Lerp(Sp.X, Cx, U) + Rnd(-3, 3), FMath::Lerp(Sp.Y, Cy - 26, U)), FVector2D(Rnd(-10, 10), Rnd(10, 30)), 100, .3, H(TEXT("#c0302a")), 1); }
		else if (Tt < .55) { const double U = (Tt - .25) / .3, A = -PI / 2 + U * 6.283; DrawRedBlade(B, Cx, Cy, A, 40); for (int32 Q = 1; Q < 10; ++Q) { B.Alpha = 1.f - Q / 10.f; DrawRedBlade(B, Cx, Cy, A - Q * .09, 38 - Q); } B.Alpha = 1.f; }
		else { const double U = (Tt - .55) / .35; B.Alpha = (float)(1 - U); DrawRedBlade(B, FMath::Lerp(Cx, Sp.X, U), FMath::Lerp(Cy - 20, Sp.Y, U), -PI / 2, FPB::JsRound(36 - U * 26)); B.Alpha = 1.f; }
	});
	TWeakObjectPtr<UARRelicCombatHub> WH(Hb);
	FARRelicFlyer Timer; Timer.Dur = .25; Timer.H = 0;
	Timer.OnArrive = [Self, WH, Blood](FARRelicFlyer&)
	{
		if (!Self.IsValid() || !WH.IsValid()) return;
		const FVector2D P = Self->PlayerDemo(); const FPal Bl = Pal(TEXT("blood"));
		Self->AddFx(.62, [P](FPB& B, double K, double) { const FPal Bl2 = Pal(TEXT("blood")); B.ArcSlashFrame(P.X, P.Y - 4, 0, 44, Bl2.C, FMath::Min(1.0, K * .62 / .45), 6.283, .62); });
		Self->AddFx(.62, [P](FPB& B, double K, double) { static const FColor C2[3] = { H(TEXT("#5a1010")), H(TEXT("#ff6a5a")), H(TEXT("#ffffff")) }; B.ArcSlashFrame(P.X, P.Y - 4, 0, 36, C2, FMath::Min(1.0, K * .62 / .4), 6.283, .62); });
		for (AActor* E : WH->GetEnemiesWithin(World(P, 0), 300.f / AARRelicPixelLayer::UnitsPerPixel, TArray<AActor*>()))
		{
			WH->ApplyRelicFlatDamage(E, static_cast<float>(Blood * 2), EARDamageAttribute::Physical, TEXT("N125"), EARRelicDamageKind::Summon);
			Self->Sparks(GetVisualCenter(E), 0, -6, 8, TEXT("blood"), 90, .3f);
		}
		Self->Punch(.1f, .35f);
	};
	QueueFlyer(MoveTemp(Timer));
	FARRelicFlyer End; End.Dur = .9; End.H = 0; End.OnArrive = [Self](FARRelicFlyer&) { if (Self.IsValid()) Self->bRedSword = false; };
	QueueFlyer(MoveTemp(End));
}

// ---- 이상한 띠의 검
static FColor BeltColor(int32 K) { return K >= 10 ? H(TEXT("#fff3c8")) : K >= 6 ? H(TEXT("#f2c04a")) : K >= 3 ? H(TEXT("#ffd77a")) : K >= 1 ? H(TEXT("#fff0c0")) : H(TEXT("#ffffff")); }

FVector2D UARRelicVfxSubsystem::SwordPos() const
{
	const UARRelicCombatHub* Hb = Hub.Get(); const FVector F = Hb ? Hb->GetPlayerFacing() : FVector(1, 0, 0); const FVector2D Fc(F.Y, -F.X), P = PlayerDemo();
	const double Side = Fc.X >= 0 ? -1 : 1, Bob = FPB::JsRound(FMath::Sin(Now() * 3) * 2); const bool bSw = Gs > 0;
	return FVector2D(P.X + Side * 13 + (bSw ? Fc.X * 10 : 0), P.Y - 18 + Bob + (bSw ? Fc.Y * 8 : 0));
}

void UARRelicVfxSubsystem::N129OnKill(AActor* Dead)
{
	PlayRelicSound(TEXT("RU03")); // 유물 효과음(2026-11-30)
	if (!bN129 || !Dead || Knots + ShardsFlying >= 10) return;
	++ShardsFlying;
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	FARRelicFlyer Fl; Fl.Start = Demo(GetVisualCenter(Dead)) + FVector2D(0, -8); Fl.Dur = .45; Fl.H = 22;
	Fl.ToFn = [Self](FVector2D& O) { if (!Self.IsValid()) return false; O = Self->SwordPos() + FVector2D(0, -6); return true; };
	Fl.ToFn(Fl.LastTo);
	const FColor Col = H(TEXT("#f2c04a"));
	Fl.Draw = [Col](FPB& B, const FARRelicFlyer& F) { DrawOrbFlyer(B, F, Col, 2); };
	Fl.OnArrive = [Self](FARRelicFlyer&)
	{
		if (!Self.IsValid()) return;
		--Self->ShardsFlying; Self->Knots = FMath::Min(10, Self->Knots + 1);
		const FVector2D S = Self->SwordPos();
		Self->FxFlash(World(S, 0), 0, -6, 6, 6, TEXT("#fff3c8"), .25f);
		if (Self->Knots >= 10 && !Self->bAwake)
		{
			Self->bAwake = true;
			Self->FxRing(World(S, 0), 0, 14, 12, 100, TEXT("#f2c04a"), .8f, 40, .5f);
			const double X = S.X, Y = S.Y + 10;
			Self->AddFx(.8, [X, Y](FPB& B, double K, double) { const double T0 = -B.OffsetY; B.Alpha = (float)(.5 * (1 - K)); B.Rect(X - 6, T0, 12, Y - T0, H(TEXT("#f2c04a"))); B.Alpha = (float)(.9 * (1 - K)); B.Rect(X - 1, T0, 2, Y - T0, H(TEXT("#ffffff"))); B.Alpha = 1.f; });
			Self->Punch(.12f, .3f, .25f, TEXT("#f2c04a"));
		}
	};
	QueueFlyer(MoveTemp(Fl));
}

void UARRelicVfxSubsystem::GhostWave(const FVector2D& Sp)
{
	UARRelicCombatHub* Hb = Hub.Get();
	if (!Hb) return;
	const FVector F = Hb->GetPlayerFacing(); const double Ang = FMath::Atan2(-F.X, F.Y);
	TWeakObjectPtr<UARRelicCombatHub> WH(Hb);
	if (bAwake)
	{
		AddFx(.35, [Sp, Ang](FPB& B, double K, double)
		{
			const double C = FMath::Cos(Ang), S = FMath::Sin(Ang); const int32 W = (int32)FPB::JsRound(6 * (1 - K)) + 2;
			for (double D = 14; D < 760; D += 2) { const double X = Sp.X + C * D, Y = Sp.Y - 4 + S * D; B.Alpha = (float)(.45 * (1 - K)); B.Rect(X - W, Y - W, W * 2, W * 2, H(TEXT("#f2c04a"))); B.Alpha = (float)(.9 * (1 - K)); B.Rect(X - 1, Y - 1, 3, 3, H(TEXT("#fff3c8"))); }
			B.Alpha = 1.f;
		});
		for (AActor* E : Hb->GetEnemiesOnLine(World(FVector2D(Sp.X, Sp.Y - 4), 0), FVector(-FMath::Sin(Ang), FMath::Cos(Ang), 0), 760, 16)) Hb->ApplyRelicDamage(E, 1.2f, EARDamageAttribute::Physical, TEXT("N129"), EARRelicDamageKind::Summon);
		return;
	}
	const int32 Size = 1 + Knots / 3; const double Range = 40 + Knots * 18; const float Mult = .1f * Knots + .2f; const int32 K0 = Knots;
	FARRelicProjectile Pr; Pr.P = FVector2D(Sp.X, Sp.Y - 4); Pr.V = FVector2D(FMath::Cos(Ang), FMath::Sin(Ang)) * 300; Pr.Life = Range / 300; Pr.R = 14 + Size * 3; Pr.bPierce = true;
	Pr.Draw = [Ang, Size, K0](FPB& B, const FARRelicProjectile& Q) { const FColor C = K0 >= 8 ? H(TEXT("#fff3c8")) : H(TEXT("#ffd77a")); const double R = 8 + Size * 3; for (int32 I = 0; I < 9; ++I) { const double Aa = Ang - .9 + I / 8.0 * 1.8; B.Rect(FPB::JsRound(Q.P.X + FMath::Cos(Aa) * R), FPB::JsRound(Q.P.Y + FMath::Sin(Aa) * R), Size + 1, Size + 1, C); } };
	Pr.OnHit = [WH, Mult](AActor* E) { if (WH.IsValid()) WH->ApplyRelicDamage(E, Mult, EARDamageAttribute::Physical, TEXT("N129"), EARRelicDamageKind::Summon); };
	QueueProjectile(MoveTemp(Pr));
}

void UARRelicVfxSubsystem::N129OnAttack()
{
	UARRelicCombatHub* Hb = Hub.Get();
	if (!bN129 || !Hb) return;
	const FVector F = Hb->GetPlayerFacing(); Gs = .18; Ga = FMath::Atan2(-F.X, F.Y);
	if (Knots > 0) { const FVector2D S = SwordPos(); GhostWave(S); if (bAwake) GhostWave(FVector2D(PlayerDemo().X * 2 - S.X, S.Y)); }
}

// ---- 피 흘리는 성창
FVector2D UARRelicVfxSubsystem::SpearAim(int32 I, int32 N, double& Ang) const
{
	const UARRelicCombatHub* Hb = Hub.Get(); const FVector2D P = PlayerDemo();
	const double Bx = P.X + (I - (N - 1) / 2.0) * 7, By = P.Y - 30 - FMath::Abs(I - (N - 1) / 2.0) * 2 + FPB::JsRound(FMath::Sin(Now() * 3 + I) * 1.5);
	AActor* Tg = Hb ? Hb->GetNearestEnemy(World(P, 0), 260, nullptr) : nullptr;
	if (Tg) { const FVector2D E = Demo(Tg->GetActorLocation()); Ang = FMath::Atan2(E.Y - 8 - By, E.X - Bx); } else Ang = -PI / 2;
	return FVector2D(Bx, By);
}

void UARRelicVfxSubsystem::N131OnAttack()
{
	UARRelicCombatHub* Hb = Hub.Get();
	if (!bN131 || !Hb || Spears + SpearRise.Num() >= 5 || !Hb->TryCooldown(TEXT("N131.Spear"), 1.f)) return;
	const float Spent = Hb->SpendPlayerHealth(Hb->GetPlayerMaxHealth() * .01f, 1);
	if (Spent <= 0.f) return;
	Hb->AddBloodSpent(Spent);
	const double RiseTime = Now();
	SpearRise.Add(RiseTime);
	const FVector2D P = PlayerDemo(); const FPal Bl = Pal(TEXT("blood"));
	for (int32 Q = 0; Q < 4; ++Q) AddParticle(FVector2D(P.X + Rnd(-4, 4), P.Y - 2), FVector2D(Rnd(-10, 10), Rnd(10, 30)), 120, .35, Bl.C[Q % 2], 1);
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	FARRelicFlyer Timer; Timer.Dur = .2; Timer.H = 0;
	Timer.OnArrive = [Self, RiseTime](FARRelicFlyer&)
	{
		if (!Self.IsValid() || !Self->bN131 || Self->SpearRise.RemoveSingle(RiseTime) == 0) return;
		Self->Spears = FMath::Min(5, Self->Spears + 1);
	};
	QueueFlyer(MoveTemp(Timer));
}

void UARRelicVfxSubsystem::N131OnHit(AActor* Target, int32 Depth, float Amount)
{
	PlayRelicSound(TEXT("RU02")); // 유물 효과음(2026-11-30)
	UARRelicCombatHub* Hb = Hub.Get();
	if (!bN131 || !Hb || !Target) return;
	if (const TPair<double, double>* In = SpearIn.Find(Target); In && In->Key > Now() && Amount > 0) Hb->Lifesteal(Target, Amount * .1f, TEXT("N131"));
	if (Depth != 0 || Spears < 5) return;
	const int32 N = Spears; Spears = 0;
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this); TWeakObjectPtr<AActor> WE(Target);
	for (int32 K = 0; K < N; ++K)
	{
		double A0; const FVector2D S0 = SpearAim(K, N, A0); const double Delay = K * .05;
		AddFx(.08 + Delay, [Self, S0, A0, Delay](FPB& B, double, double Tt)
		{
			const UARRelicPixelSpriteSet::FDecoded* S = Self.IsValid() && Self->SpriteSet ? Self->SpriteSet->Find(TEXT("BloodLance")) : nullptr;
			if (!S) return;
			const double T2 = Tt - Delay;
			if (T2 < 0) { B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, S0.X, S0.Y, A0); return; }
			const double Kk = FMath::Min(1.0, T2 / .08); B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, S0.X - FMath::Cos(A0) * 7 * Kk, S0.Y - FMath::Sin(A0) * 7 * Kk, A0);
		});
		FARRelicFlyer Timer; Timer.Dur = .08 + Delay; Timer.H = 0;
		Timer.OnArrive = [Self, WE, S0, A0](FARRelicFlyer&)
		{
			AActor* E = WE.Get();
			if (!Self.IsValid() || !Self->bN131 || !E) return;
			const FVector2D Sx(S0.X - FMath::Cos(A0) * 7, S0.Y - FMath::Sin(A0) * 7); const FVector2D Ed = Demo(GetVisualCenter(E)) + FVector2D(0, -8);
			FARRelicFlyer Fl; Fl.Start = Sx; Fl.Target = E; Fl.LastTo = Ed; Fl.Dur = FMath::Max(.1, FVector2D::Distance(Sx, Ed) / 520); Fl.H = 0;
			Fl.Draw = [Self, A0](FPB& B, const FARRelicFlyer& F)
			{
				const int32 Nn = F.Trail.Num(); double G = A0;
				if (Nn >= 2 && FVector2D::Distance(F.Trail[Nn - 2], F.Trail[Nn - 1]) >= .01) G = FMath::Atan2(F.Trail[Nn - 1].Y - F.Trail[Nn - 2].Y, F.Trail[Nn - 1].X - F.Trail[Nn - 2].X);
				const double C = FMath::Cos(G), Sn = FMath::Sin(G); const FPal Bl = Pal(TEXT("blood"));
				for (int32 Q = 4; Q < 30; Q += 2) { B.Alpha = (float)(.7 * (1 - Q / 30.0)); B.Rect(F.Cur.X - C * (Q + 14), F.Cur.Y - Sn * (Q + 14), 2, 1, Q < 12 ? Bl.C[2] : Bl.C[1]); }
				B.Alpha = 1.f;
				if (const UARRelicPixelSpriteSet::FDecoded* S = Self.IsValid() && Self->SpriteSet ? Self->SpriteSet->Find(TEXT("BloodLance")) : nullptr) B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, F.Cur.X - C * 10, F.Cur.Y - Sn * 10, G);
			};
			Fl.OnArrive = [Self, A0](FARRelicFlyer& F)
			{
				AActor* E2 = F.Target.Get(); UARRelicCombatHub* H2 = Self.IsValid() && Self->bN131 ? Self->Hub.Get() : nullptr;
				if (!E2 || !H2 || !H2->IsEnemyActor(E2)) return;
				double G = A0; const int32 Nn = F.Trail.Num();
				if (Nn >= 2) G = FMath::Atan2(F.Trail[Nn - 1].Y - F.Trail[Nn - 2].Y, F.Trail[Nn - 1].X - F.Trail[Nn - 2].X);
				H2->ApplyRelicDamage(E2, .70f, /* 12-15 사용자 2차: 계수 2배 */ EARDamageAttribute::Physical, TEXT("N131"), EARRelicDamageKind::Extra);
				Self->SpearIn.Add(E2, TPair<double, double>(Self->Now() + 5, G));
				Self->Punch(.03f, .06f);
				const FVector2D Pe = Demo(GetVisualCenter(E2)) + FVector2D(0, -6);
				Self->AddFx(.35, [Self, Pe, G](FPB& B, double Q2, double T2)
				{
					const double Sh = T2 < .08 ? FPB::JsRound(FMath::Sin(T2 * 120) * 1.5) : 0;
					if (const UARRelicPixelSpriteSet::FDecoded* S = Self.IsValid() && Self->SpriteSet ? Self->SpriteSet->Find(TEXT("BloodLance")) : nullptr)
						B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, Pe.X - FMath::Cos(G) * 14 + Sh, Pe.Y - FMath::Sin(G) * 14, G, Q2 < .6 ? 1 : (1 - Q2) / .4);
				});
				const FPal Bl = Pal(TEXT("blood"));
				for (int32 Q = 0; Q < 8; ++Q) { const double A = G + PI + Rnd(-.7, .7), V = Rnd(40, 90); Self->AddParticle(Pe, FVector2D(FMath::Cos(A) * V, FMath::Sin(A) * V - 20), 220, .45, Bl.C[Q % 3], Q % 3 ? 1 : 2); }
			};
			Self->QueueFlyer(MoveTemp(Fl));
		};
		QueueFlyer(MoveTemp(Timer));
	}
}

void UARRelicVfxSubsystem::N131Throw()
{
	PlayRelicSound(TEXT("RU02")); // 유물 효과음(2026-11-30)
	// 창을 모두 던져 직선 피해를 주고 4초 동안 갈라진 땅을 남긴다.
	UARRelicCombatHub* Hb = Hub.Get();
	if (!bN131 || !Hb) return;
	const FVector2D P = PlayerDemo(); AActor* Near = Hb->GetNearestEnemy(World(P, 0), 100000, nullptr); double Ang;
	if (Near) { const FVector2D E = Demo(Near->GetActorLocation()); Ang = FMath::Atan2(E.Y - P.Y, E.X - P.X); } else { const FVector F = Hb->GetPlayerFacing(); Ang = FMath::Atan2(-F.X, F.Y); }
	const double Len = 220, X0 = P.X, Y0 = P.Y + 4; const int32 N = Spears; Spears = 0;
	TWeakObjectPtr<UARRelicVfxSubsystem> Self(this);
	AddFx(.25, [Self, X0, Y0, Ang, Len](FPB& B, double K, double)
	{
		const double Kk = Ease(FMath::Min(1.0, K / .5));
		if (const UARRelicPixelSpriteSet::FDecoded* S = Self.IsValid() && Self->SpriteSet ? Self->SpriteSet->Find(TEXT("BloodLance")) : nullptr)
			B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, X0 + FMath::Cos(Ang) * Len * Kk, Y0 - 10 + FMath::Sin(Ang) * Len * Kk, Ang);
	});
	const FVector Dir(-FMath::Sin(Ang), FMath::Cos(Ang), 0);
	for (AActor* E : Hb->GetEnemiesOnLine(World(FVector2D(X0, Y0 - 10), 0), Dir, Len, 16)) { Hb->ApplyRelicDamage(E, 1.6f + .5f * N, EARDamageAttribute::Physical, TEXT("N131"), EARRelicDamageKind::Summon); SpearIn.Add(E, TPair<double, double>(Now() + 5, Ang)); }
	FCrackLine Cl; Cl.P = FVector2D(X0, Y0); Cl.Ang = Ang; Cl.Len = Len; Cl.End = Now() + 4; CrackLines.Add(Cl);
	Punch(.07f, .25f, .12f, TEXT("#c0302a"));
}

void UARRelicVfxSubsystem::TickRemain3(float Dt)
{
	UARRelicCombatHub* Hb = Hub.Get();
	const double T = Now();
	for (FDouble& D : Doubles) { D.T -= Dt; D.Sw -= Dt; }
	for (int32 I = 0; I < Doubles.Num(); ++I)
		if (Doubles[I].T <= 0)
		{
			if (Doubles[I].bMirror)
			{
				// vfx_v11 N111.tick: 끝나면 유리 조각 9개가 흩어짐
				const FVector2D M = Doubles[I].P;
				for (int32 Q = 0; Q < 9; ++Q)
				{
					const double Ox = M.X + Rnd(-8, 8), Oy = M.Y + Rnd(-12, 8), Vx = Rnd(-40, 40), Vy = Rnd(-60, -10);
					AddFx(.55, [Ox, Oy, Vx, Vy](FPB& B, double K, double Tt) { static const FColor Gp[3] = { H(TEXT("#6a8aa8")), H(TEXT("#c8dcf0")), H(TEXT("#ffffff")) }; const double Px = Ox + Vx * Tt, Py = Oy + Vy * Tt + 260 * Tt * Tt; B.DrawShard({ FVector2D(Px - 2, Py), FVector2D(Px, Py - 3), FVector2D(Px + 3, Py + 1) }, Gp, 1 - K); });
				}
			}
			Doubles.RemoveAt(I--);
		}
	if (Gs > -1) Gs -= Dt;
	// 칼집 지연 피해(초당 a/3씩, 최소 1)
	if (bN125 && Hb && Delays.Num())
	{
		for (FDelay& D : Delays) { const double X = FMath::Min(D.A, D.R * Dt); D.A -= X; DrainAcc += X; }
		Delays.RemoveAll([](const FDelay& D) { return D.A <= .01; });
		if (DrainAcc >= 1) { const float A = FMath::FloorToFloat((float)DrainAcc); DrainAcc -= A; Hb->SpendPlayerHealth(A, 1); }
	}
	if (bN125 && Hb) if (UARRelicHudOverlay* Ov = EnsureHudOverlay()) Ov->SetHealthPending(Hb->GetPlayerMaxHealth() > 0 ? (float)(PendingSum() / Hb->GetPlayerMaxHealth()) : 0.f);
	// 성창 갈라진 땅 위 적 받는 피해 +30%
	CrackLines.RemoveAll([T](const FCrackLine& C) { return C.End <= T; });
	if (Hb)
		for (const FCrackLine& C : CrackLines)
			for (AActor* E : Hb->GetEnemiesOnLine(World(FVector2D(C.P.X, C.P.Y - 10), 0), FVector(-FMath::Sin(C.Ang), FMath::Cos(C.Ang), 0), C.Len, 18))
				Hb->ApplyEnemyStatTimed(E, TEXT("N131.Crack"), EARStatType::OverallDamageTakenIncrease, EARStatModifierOperation::Flat, 25, .2f);
	for (auto It = SpearIn.CreateIterator(); It; ++It) if (!It.Key().IsValid() || It.Value().Key <= T) It.RemoveCurrent();
	// 카른웨난 그림자 상태: 플레이어 몸을 짙게 물들임(.45)
	if (APawn* Pl = UGameplayStatics::GetPlayerPawn(this, 0))
	{
		const bool bOn = ShadowUntil > T && TintMaterial;
		UPaperFlipbookComponent* O = ShadowCopy.Get();
		if (bOn && !O)
		{
			UPaperFlipbookComponent* Body = nullptr; TInlineComponentArray<UPaperFlipbookComponent*> Books(Pl);
			for (UPaperFlipbookComponent* Bk : Books) if (Bk && Bk->GetFlipbook() && Bk != StealthCopy.Get()) { Body = Bk; break; }
			if (Body)
			{
				O = NewObject<UPaperFlipbookComponent>(Pl, NAME_None, RF_Transient); O->SetupAttachment(Body); O->SetCollisionEnabled(ECollisionEnabled::NoCollision); O->SetCastShadow(false); O->RegisterComponent();
				UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(TintMaterial, O);
				Mid->SetVectorParameterValue(TEXT("TintColor"), FLinearColor(FColor::FromHex(TEXT("#2a1a3a")))); Mid->SetScalarParameterValue(TEXT("TintAlpha"), FMath::Pow(.45f, 1.5f)); Mid->SetScalarParameterValue(TEXT("MaskX"), 1.0e7f);
				O->SetMaterial(0, Mid); O->SetTranslucentSortPriority(Body->TranslucencySortPriority + 10); ShadowCopy = O;
			}
		}
		if (O)
		{
			if (!bOn) { O->DestroyComponent(); ShadowCopy = nullptr; }
			else if (UPaperFlipbookComponent* Body = Cast<UPaperFlipbookComponent>(O->GetAttachParent())) { if (O->GetFlipbook() != Body->GetFlipbook()) O->SetFlipbook(Body->GetFlipbook()); O->SetPlaybackPositionInFrames(Body->GetPlaybackPositionInFrames(), false); O->Stop(); }
		}
	}
}

void UARRelicVfxSubsystem::DrawRemain3(FARRelicPixelBuffer& B, bool bOver) const
{
	const double T = Now(); const FVector2D P = PlayerDemo(); const FPal Bl = Pal(TEXT("blood"));
	if (!bOver)
	{
		// 성창 갈라진 땅(builds.js N131 zone crack)
		for (const FCrackLine& C : CrackLines)
		{
			const double A = FMath::Min(1.0, (C.End - T) * 2), Cc = FMath::Cos(C.Ang), S = FMath::Sin(C.Ang);
			B.Alpha = (float)A;
			for (double D = 6; D < C.Len; D += 3) { const double J = FMath::Sin(D * .7) * 3; B.Rect(C.P.X + Cc * D - S * J, C.P.Y + S * D + Cc * J * .4, 3, 2, H(TEXT("#2c2923"))); if (FMath::Fmod(D, 9.0) < 3) B.Rect(C.P.X + Cc * D - S * J, C.P.Y + S * D + Cc * J * .4 - 1, 2, 1, H(TEXT("#c0302a"))); }
			B.Alpha = 1.f;
		}
		return;
	}
	// 분신·그림자 휘두르기 호(builds.js drawShadeFig sw)
	for (const FDouble& D : Doubles)
	{
		if (D.bMirror)
		{
			// drawMirror 빛 띠(20×28 안에서 지나감)
			const double G = FMath::Fmod(T * 1.2, 1.6) * 30 - 8;
			for (int32 Q = 0; Q < 26; ++Q) { const double X = D.P.X - 12 + G + Q * .5; if (X >= D.P.X - 10 && X < D.P.X + 10) B.Rect(X, D.P.Y - 14 + Q, 2, 1, H(TEXT("#ffffff"))); }
		}
		if (D.Sw > 0) { const double K = 1 - D.Sw / .14; for (int32 I = 0; I < 12; ++I) { const double Aa = D.Face - 1 + I / 11.0 * 2 * K; B.Rect(FPB::JsRound(D.P.X + FMath::Cos(Aa) * 30 - 1), FPB::JsRound(D.P.Y - 4 + FMath::Sin(Aa) * 30 - 1), 2, 2, H(TEXT("#8a6ab8"))); } }
	}
	// 칼집(vfx_v15 N125.overPlayer)
	if (bN125 && !bRedSword)
	{
		const UARRelicCombatHub* Hb = Hub.Get(); const double Max = Hb ? Hb->GetPlayerMaxHealth() * .5 : 0; const double Full = Max > 0 ? ScabBlood / Max : 0; const FVector2D Sp(P.X + 10, P.Y + 2);
		if (const UARRelicPixelSpriteSet::FDecoded* S = SpriteSet ? SpriteSet->Find(TEXT("Scabbard")) : nullptr) B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, Sp.X, Sp.Y);
		const int32 N = (int32)FPB::JsRound(Full * 12);
		for (int32 Q = 0; Q < N; ++Q) B.Rect(Sp.X - 1, Sp.Y + 6 - Q, 2, 1, Full > .8 && ((int32)FMath::FloorToDouble(T * 10) + Q) % 2 ? H(TEXT("#ff8a7a")) : Q % 3 ? Bl.C[1] : Bl.C[2]);
		if (Full > .8) for (int32 Q = 0; Q < 2; ++Q) { const double K = JsMod(T * 2 + Q / 2.0, 1); B.Rect(Sp.X + (Q ? 2 : -2), Sp.Y - 6 - K * 8, 1, 1, H(TEXT("#ff6a5a"))); }
		if (PendingSum() > 0 && (int32)FMath::FloorToDouble(T * 6) % 2) B.Rect(Sp.X - 1, Sp.Y - 7, 2, 1, Bl.C[2]);
	}
	// 띠의 검(builds.js N129.over)
	if (bN129)
	{
		const FVector2D S = SwordPos(); const int32 F = FMath::Min(4, (int32)FMath::FloorToDouble(Knots / 2.2));
		if (bAwake) { if (const UARRelicPixelSpriteSet::FDecoded* Sp = SpriteSet ? SpriteSet->Find(TEXT("GhostSwordAwake")) : nullptr) { B.Sprite(Sp->Pixels, Sp->SheetWidth, Sp->FrameWidth, Sp->Height, Sp->Frames, 0, S.X, S.Y + 6, 0, -1, .5, 1); B.Sprite(Sp->Pixels, Sp->SheetWidth, Sp->FrameWidth, Sp->Height, Sp->Frames, 0, P.X * 2 - S.X, S.Y + 6, 0, -1, .5, 1); } }
		else if (const UARRelicPixelSpriteSet::FDecoded* Sp = SpriteSet ? SpriteSet->Find(TEXT("GhostSwordGrow")) : nullptr) B.Sprite(Sp->Pixels, Sp->SheetWidth, Sp->FrameWidth, Sp->Height, Sp->Frames, F, S.X, S.Y + 6, 0, -1, .5, 1);
		if (Gs > 0) { const double K = 1 - Gs / .18, R = 14 + Knots * 1.2; const FColor C = BeltColor(Knots); for (int32 I = 0; I < 10; ++I) { const double Aa = Ga - 1 + I / 9.0 * 2 * K; B.Rect(FPB::JsRound(S.X + FMath::Cos(Aa) * R), FPB::JsRound(S.Y + FMath::Sin(Aa) * R), 2, 2, C); } }
	}
	// 성창: 머리 위 창(vfx_v10)·떠오르는 창·적에 꽂힌 창(vfx_v9)
	if (bN131)
	{
		const int32 N = Spears + SpearRise.Num();
		if (const UARRelicPixelSpriteSet::FDecoded* S = SpriteSet ? SpriteSet->Find(TEXT("BloodLance")) : nullptr)
		{
			for (int32 I = 0; I < Spears; ++I) { double A; const FVector2D Sa = SpearAim(I, Spears, A); B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, Sa.X - FMath::Cos(A) * 6, Sa.Y - FMath::Sin(A) * 6, A); if (((int32)FMath::FloorToDouble(T * 6) + I) % 3 == 0) B.Rect(Sa.X - FMath::Cos(A) * 22, Sa.Y - FMath::Sin(A) * 22 + 2, 1, 2, Bl.C[1]); }
			for (int32 J = 0; J < SpearRise.Num(); ++J)
			{
				double A; const FVector2D Sa = SpearAim(Spears + J, N, A); const double K = Ease(FMath::Min(1.0, (T - SpearRise[J]) / .2)), Y = FMath::Lerp(P.Y - 4, Sa.Y, K), Ar = FMath::Lerp(-PI / 2, A, K);
				B.Sprite(S->Pixels, S->SheetWidth, S->FrameWidth, S->Height, S->Frames, 0, Sa.X, Y, Ar, .4 + .6 * K); if (K < 1) B.Rect(Sa.X, Y + 8, 1, 3, Bl.C[1]);
			}
		}
		for (const auto& In : SpearIn)
			if (AActor* E = In.Key.Get())
			{
				const FVector2D Ep = Demo(GetVisualCenter(E)); const double G = In.Value.Value + PI, C = FMath::Cos(G), S2 = FMath::Sin(G);
				for (int32 Q = 0; Q < 9; ++Q) B.Rect(Ep.X + C * (Q + 1) - .5, Ep.Y - 8 + S2 * (Q + 1) * .7, 1, 1, Bl.C[0]);
				B.Rect(Ep.X - 1, Ep.Y - 9, 3, 2, Bl.C[1]);
			}
	}
}
