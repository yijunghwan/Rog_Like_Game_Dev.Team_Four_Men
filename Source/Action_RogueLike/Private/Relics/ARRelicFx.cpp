#include "Relics/ARRelicFx.h"

#include "Components/AudioComponent.h"
#include "Engine/World.h"
#include "TimerManager.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Kismet/GameplayStatics.h"
#include "PaperFlipbook.h"
#include "PaperFlipbookComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Sound/SoundBase.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Core/ARBodyCenter.h"
#include "Presentation/ARYSortComponent.h"
#include "Relics/ARRelicRules.h"
#include "Relics/ARRelicSounds.h"
#include "Relics/ARRelicVfx.h"

namespace ARRelicFxConst
{
	constexpr float CmPerPixel = 3.125f;   // 32px = 1m
	constexpr float BackDepth = -6.f;      // 플레이어 그림(칼 ±2, 상태 레이어 ±2)보다 뒤
	constexpr float FrontDepth = 6.f;      // 플레이어 그림보다 앞
	constexpr float HandPixels = 12.f;     // 손앞: 몸 중심에서 조준 방향 12px
	constexpr float HeadPixels = 18.f;     // 머리 위: 몸 중심에서 화면 위 18px
}

// ---------------------------------------------------------------- 정의

const FARRelicFxPart* UARRelicFxDefinition::FindPart(FName Key) const
{
	return Parts.FindByPredicate([Key](const FARRelicFxPart& P) { return P.Key == Key; });
}

void UARRelicFxDefinition::Resolve(FName KeyOrGroup, TArray<const FARRelicFxPart*>& Out) const
{
	Out.Reset();
	if (const FARRelicFxPart* One = FindPart(KeyOrGroup)) { Out.Add(One); return; }
	for (const FARRelicFxPart& P : Parts) if (!P.Group.IsNone() && P.Group == KeyOrGroup) Out.Add(&P);
}

// ---------------------------------------------------------------- 재생기

AARRelicFxPlayer::AARRelicFxPlayer()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork;
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
	SetActorEnableCollision(false);
}

float AARRelicFxPlayer::LayerDepth(EARRelicFxLayer Layer)
{
	return Layer == EARRelicFxLayer::Back ? ARRelicFxConst::BackDepth : ARRelicFxConst::FrontDepth;
}

int32 AARRelicFxPlayer::TileCount(float LengthCm, float TilePixels)
{
	if (TilePixels <= 0.f || LengthCm <= 0.f) return 1;
	return FMath::Max(1, FMath::CeilToInt(LengthCm / (TilePixels * ARRelicFxConst::CmPerPixel)));
}

void AARRelicFxPlayer::AimBasis(const FVector& Right, const FVector& Up, const FVector& InDirection, FVector& OutRight, FVector& OutUp)
{
	const FVector D = InDirection.GetSafeNormal();
	if (D.IsNearlyZero()) { OutRight = Right; OutUp = Up; return; }
	const double Angle = FMath::Atan2(FVector::DotProduct(D, Up), FVector::DotProduct(D, Right));
	const double C = FMath::Cos(Angle), S = FMath::Sin(Angle);
	OutRight = Right * C + Up * S;
	OutUp = Up * C - Right * S;
}

UPaperFlipbookComponent* AARRelicFxPlayer::MakeComponent(const FARRelicFxPart& Part)
{
	auto* Comp = NewObject<UPaperFlipbookComponent>(this);
	Comp->SetupAttachment(GetRootComponent());
	Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Comp->SetCastShadow(false);
	Comp->SetCanEverAffectNavigation(false);
	Comp->SetFlipbook(Part.Flipbook);
	Comp->SetLooping(Part.bLoop);
	Comp->RegisterComponent();
	Comp->PlayFromStart();
	Components.Add(Comp);
	return Comp;
}

void AARRelicFxPlayer::Setup(const UARRelicFxDefinition* Definition, const TArray<const FARRelicFxPart*>& InParts, AActor* InFollow, const FVector& InLocation, const FVector& InDirection)
{
	Follow = InFollow; Location = InLocation;
	SetDirection(InDirection.IsNearlyZero() ? FVector(0, 1, 0) : InDirection);
	UARRelicVfxSubsystem* Vfx = GetWorld() ? GetWorld()->GetSubsystem<UARRelicVfxSubsystem>() : nullptr;
	const UARRelicSoundTable* Table = LoadObject<UARRelicSoundTable>(nullptr, UARRelicSoundTable::DefaultPath);
	for (const FARRelicFxPart* P : InParts)
	{
		if (!P || !P->Flipbook || P->Anchor == EARRelicFxAnchor::UISlot) continue;
		const int32 Index = PartCopies.Add(*P);
		RebuildTiles(Index);
		if (!P->SoundId.IsNone())
		{
			if (P->bSoundLoop && Table)
			{
				if (const FARRelicSound* S = Table->Sounds.Find(P->SoundId))
					if (S->Sound)
						if (UAudioComponent* A = UGameplayStatics::SpawnSound2D(this, S->Sound, S->Volume * Table->MasterVolume, S->Pitch, 0.f, nullptr, false, false))
							LoopSounds.Add(A);
			}
			else if (Vfx) Vfx->PlayRelicSound(P->SoundId);
		}
	}
	Place();
	if (Pieces.IsEmpty()) { Destroy(); return; }
	// 0.11.0.1 E1: 월드 한 자리에 남는 반복 연출은 기본 생존 시간 30초(멈추지 않은 채 쌓이지 않게). 대상을 따라가는 것은 대상이 끝낸다
	if (!InFollow && HasLoopingParts()) SetLifeSpan(30.f);
}

void AARRelicFxPlayer::RebuildTiles(int32 PartIndex)
{
	const FARRelicFxPart& Part = PartCopies[PartIndex];
	const int32 Want = Part.TilePixels > 0.f ? TileCount(BeamCm, Part.TilePixels) : 1;
	int32 Have = 0;
	for (const FPiece& P : Pieces) if (P.PartIndex == PartIndex) ++Have;
	const double Ends = Part.bLoop ? TNumericLimits<double>::Max() : Elapsed + (Part.Flipbook ? Part.Flipbook->GetTotalDuration() : 0.0);
	for (int32 T = Have; T < Want; ++T)
	{
		FPiece Piece; Piece.Comp = MakeComponent(Part); Piece.PartIndex = PartIndex; Piece.Tile = T; Piece.EndsAt = Ends;
		Pieces.Add(Piece);
	}
	for (FPiece& P : Pieces) if (P.PartIndex == PartIndex && P.Comp) P.Comp->SetVisibility(P.Tile < Want);
}

void AARRelicFxPlayer::DelayStart(float Seconds)
{
	if (Seconds <= 0.f) return;
	StartAt = Elapsed + Seconds;
	for (FPiece& P : Pieces)
	{
		if (!P.Comp) continue;
		P.Comp->SetVisibility(false); P.Comp->Stop();
		if (P.EndsAt < TNumericLimits<double>::Max()) P.EndsAt += Seconds;
	}
	for (UAudioComponent* A : LoopSounds) if (A) A->Stop();
	bWaiting = true;
}

void AARRelicFxPlayer::SetPlaybackPhase(float Fraction)
{
	const float F = FMath::Frac(Fraction);
	for (FPiece& P : Pieces)
	{
		if (!P.Comp) continue;
		const int32 Frames = P.Comp->GetFlipbookLengthInFrames();
		if (Frames > 0) P.Comp->SetPlaybackPositionInFrames(FMath::RoundToInt(Frames * F) % Frames, false);
	}
}

float AARRelicFxPlayer::GroupDuration(const UARRelicFxDefinition* Definition, FName KeyOrGroup)
{
	if (!Definition) return 0.f;
	TArray<const FARRelicFxPart*> Parts; Definition->Resolve(KeyOrGroup, Parts);
	float Max = 0.f;
	for (const FARRelicFxPart* P : Parts) if (P && P->Flipbook) Max = FMath::Max(Max, P->Flipbook->GetTotalDuration());
	return Max;
}

void AARRelicFxPlayer::SetBeamLength(float Centimeters)
{
	BeamCm = FMath::Max(0.f, Centimeters);
	for (int32 I = 0; I < PartCopies.Num(); ++I) if (PartCopies[I].TilePixels > 0.f) RebuildTiles(I);
	Place();
}

bool AARRelicFxPlayer::HasLoopingParts() const
{
	if (bStopped) return false;
	for (const FPiece& P : Pieces) if (P.Comp && PartCopies[P.PartIndex].bLoop) return true;
	return false;
}

void AARRelicFxPlayer::StopLoops()
{
	bStopped = true;
	for (FPiece& P : Pieces) if (P.Comp && PartCopies[P.PartIndex].bLoop) { P.Comp->SetVisibility(false); P.EndsAt = 0; }
	for (UAudioComponent* A : LoopSounds) if (A) A->Stop();
	LoopSounds.Reset();
}

FVector AARRelicFxPlayer::AnchorPoint(const FARRelicFxPart& Part, const FVector& Right, const FVector& Up) const
{
	using namespace ARRelicFxConst;
	const AActor* F = Follow.Get();
	FVector At = Location;
	float Depth = 0.f;
	switch (Part.Anchor)
	{
	case EARRelicFxAnchor::PlayerFeet:
		if (F)
		{
			At = ARBody::Center(F);
			if (const UARYSortComponent* Sort = F->FindComponentByClass<UARYSortComponent>()) At.X = Sort->GetSortKey();
		}
		break;
	case EARRelicFxAnchor::PlayerCenter:
		if (F) At = ARBody::Center(F);
		break;
	case EARRelicFxAnchor::PlayerHand:
		if (F) At = ARBody::Center(F);
		At += Direction * HandPixels * CmPerPixel;
		break;
	case EARRelicFxAnchor::TargetCenter:
		if (F) { At = UARRelicVfxSubsystem::GetVisualCenter(F); At.Z = F->GetActorLocation().Z; }
		break;
	case EARRelicFxAnchor::TargetHead:
		if (F) { At = UARRelicVfxSubsystem::GetVisualCenter(F); At.Z = F->GetActorLocation().Z; }
		At += Up * HeadPixels * CmPerPixel;
		break;
	case EARRelicFxAnchor::TargetPoint:
	case EARRelicFxAnchor::World:
	default:
		if (F && Location.IsNearlyZero()) { At = UARRelicVfxSubsystem::GetVisualCenter(F); At.Z = F->GetActorLocation().Z; }
		break;
	}
	// 적에게 붙는 그림은 그 적의 Y 정렬 깊이만큼 함께 옮겨 적 그림 앞(또는 뒤)에 둔다
	if (F && !F->IsA<AARPlayerCharacter>()) if (const UARYSortComponent* Sort = F->FindComponentByClass<UARYSortComponent>()) Depth = Sort->GetDepthOffset();
	At.Z += Depth;
	return At;
}

void AARRelicFxPlayer::Place()
{
	const APlayerCameraManager* Camera = UGameplayStatics::GetPlayerCameraManager(this, 0);
	const FRotator CamRot = Camera ? Camera->GetCameraRotation() : FRotator(-90, 0, 0);
	const FVector Right = CamRot.RotateVector(FVector::YAxisVector), Up = CamRot.RotateVector(FVector::ZAxisVector);
	for (const FPiece& P : Pieces)
	{
		if (!P.Comp) continue;
		const FARRelicFxPart& Part = PartCopies[P.PartIndex];
		FVector R = Right, U = Up;
		if (Part.bRotateToAim) AimBasis(Right, Up, Direction, R, U);
		FVector At = AnchorPoint(Part, Right, Up) + R * (P.Tile * Part.TilePixels * ARRelicFxConst::CmPerPixel);
		At.Z += LayerDepth(Part.Layer);
		P.Comp->SetWorldLocationAndRotation(At, FRotationMatrix::MakeFromXZ(R, U).ToQuat());
		if (VisualScale != 1.f) P.Comp->SetWorldScale3D(FVector(VisualScale));
	}
}

void AARRelicFxPlayer::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Elapsed += DeltaSeconds;
	if (bWaiting)
	{
		if (Elapsed < StartAt) { Place(); return; }
		bWaiting = false;
		for (FPiece& P : Pieces) if (P.Comp && !bStopped) { P.Comp->SetVisibility(true); P.Comp->PlayFromStart(); }
		for (UAudioComponent* A : LoopSounds) if (A && !bStopped) A->Play();
	}
	bool bAlive = false;
	for (FPiece& P : Pieces)
	{
		if (!P.Comp) continue;
		if (Elapsed >= P.EndsAt) { P.Comp->SetVisibility(false); continue; }
		bAlive = true;
	}
	if (!bAlive) { Destroy(); return; }
	Place();
}

void AARRelicFxPlayer::SetPlayRate(float Rate)
{
	Rate = FMath::Max(Rate, .05f);
	for (FPiece& P : Pieces)
	{
		if (!P.Comp) continue;
		const float Old = FMath::Max(P.Comp->GetPlayRate(), .05f);
		P.Comp->SetPlayRate(Rate);
		if (P.EndsAt < TNumericLimits<double>::Max()) P.EndsAt = Elapsed + (P.EndsAt - Elapsed) * Old / Rate;
	}
}

float AARRelicFxPlayer::KeyFrameStartSeconds(const UARRelicFxDefinition* Definition, FName PartKey, int32 KeyFrame)
{
	if (!Definition) return -1.f;
	for (const FARRelicFxPart& Part : Definition->Parts)
	{
		if (Part.Key != PartKey || !Part.Flipbook) continue;
		const UPaperFlipbook* F = Part.Flipbook;
		if (KeyFrame < 0 || KeyFrame >= F->GetNumKeyFrames() || F->GetFramesPerSecond() <= 0.f) return -1.f;
		int32 Run = 0;
		for (int32 I = 0; I < KeyFrame; ++I) Run += F->GetKeyFrameChecked(I).FrameRun;
		return Run / F->GetFramesPerSecond();
	}
	return -1.f;
}

void AARRelicFxPlayer::EndPlay(const EEndPlayReason::Type Reason)
{
	for (UAudioComponent* A : LoopSounds) if (A) A->Stop();
	LoopSounds.Reset();
	Super::EndPlay(Reason);
}

// ---------------------------------------------------------------- 투사체

AARRelicProjectile::AARRelicProjectile()
{
	PrimaryActorTick.bCanEverTick = true;
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
	SetActorEnableCollision(false);
}

void AARRelicProjectile::Launch(const UARRelicFxDefinition* InDefinition, const FARRelicShotSpec& InSpec, const FVector& From, const FVector& InDirection)
{
	Definition = InDefinition; Spec = InSpec;
	Direction = InDirection.GetSafeNormal2D();
	if (Direction.IsNearlyZero()) Direction = FVector(0, 1, 0);
	SetActorLocation(From);
	if (Definition && !Spec.BodyPart.IsNone())
		Body = UARRelicFxLibrary::PlayRelicFx(this, Definition, Spec.BodyPart, nullptr, From, Direction);
}

void AARRelicProjectile::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	UARRelicCombatHub* Hub = GetWorld() ? GetWorld()->GetSubsystem<UARRelicCombatHub>() : nullptr;
	const float Step = FMath::Min(Spec.SpeedCm * DeltaSeconds, FMath::Max(0.f, Spec.RangeCm - Travelled));
	const FVector A = GetActorLocation(), B = A + Direction * Step;
	const float Reach = Spec.HitRadiusPixels * ARRelicFxConst::CmPerPixel;
	if (Hub)
	{
		// 이번 틱에 지나간 선분에 닿은 적을 가까운 순서로(첫 적에서 멈춤)
		TArray<TPair<float, AActor*>> Touch;
		for (AActor* E : Hub->GetLivingEnemies())
		{
			if (!E || AlreadyHit.Contains(E)) continue;
			const FVector C = UARRelicVfxSubsystem::GetVisualCenter(E);
			const FVector C2(C.X, C.Y, A.Z);
			const FVector Closest = FMath::ClosestPointOnSegment(C2, A, B);
			if (FVector::Dist2D(Closest, C2) <= Reach) Touch.Add({ (float)FVector::Dist2D(A, Closest), E });
		}
		Touch.Sort([](const auto& L, const auto& R) { return L.Key < R.Key; });
		for (const auto& T : Touch)
		{
			AActor* E = T.Value;
			AlreadyHit.Add(E); ++HitCount;
			Hub->ApplyRelicDamageScaled(E, Spec.Multiplier, Spec.Scale, Spec.Attribute, Spec.RelicId, Spec.Kind);
			if (Definition && !Spec.ImpactPart.IsNone())
				UARRelicFxLibrary::PlayRelicFx(this, Definition, Spec.ImpactPart, E, UARRelicVfxSubsystem::GetVisualCenter(E), Direction);
			if (!Spec.ImpactSoundId.IsNone()) if (UARRelicVfxSubsystem* V = GetWorld()->GetSubsystem<UARRelicVfxSubsystem>()) V->PlayRelicSound(Spec.ImpactSoundId);
			if (!Spec.bPierce)
			{
				SetActorLocation(A + Direction * T.Key);
				Finish();
				return;
			}
		}
	}
	SetActorLocation(B);
	Travelled += Step;
	if (Body) Body->SetLocation(B);
	if (Travelled >= Spec.RangeCm - KINDA_SMALL_NUMBER) Finish();
}

void AARRelicProjectile::Finish()
{
	if (Body) { Body->StopLoops(); Body->Destroy(); Body = nullptr; }
	Destroy();
}

// ---------------------------------------------------------------- 월드 상태(껍질·오라)

bool UARRelicFxSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* W = Cast<UWorld>(Outer);
	return W && (W->WorldType == EWorldType::Game || W->WorldType == EWorldType::PIE);
}

void UARRelicFxSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	if (UARRelicRuleSubsystem* Rules = InWorld.GetSubsystem<UARRelicRuleSubsystem>())
	{
		Rules->OnShellStacksChanged.AddUniqueDynamic(this, &UARRelicFxSubsystem::HandleShellChanged);
		Rules->OnRelicRemoved.AddUniqueDynamic(this, &UARRelicFxSubsystem::HandleRelicRemoved);
	}
}

void UARRelicFxSubsystem::HandleRelicRemoved(const UARItemDefinition* Definition, EARItemRemovalReason Reason)
{
	if (!Definition || Reason != EARItemRemovalReason::Discarded) return;
	const UARRelicFxDefinition* Fx = UARRelicFxLibrary::LoadRelicFxDefinition(FName(*FString::Printf(TEXT("N%03d"), Definition->ItemId)));
	if (!Fx || Fx->DiscardPart.IsNone()) return;
	AActor* Player = UGameplayStatics::GetPlayerCharacter(this, 0);
	UARRelicFxLibrary::PlayRelicFx(this, Fx, Fx->DiscardPart, Player, Player ? ARBody::Center(Player) : FVector::ZeroVector, FVector::ZeroVector);
}

void UARRelicFxSubsystem::Deinitialize()
{
	if (UWorld* W = GetWorld()) if (UARRelicRuleSubsystem* Rules = W->GetSubsystem<UARRelicRuleSubsystem>()) Rules->OnShellStacksChanged.RemoveAll(this);
	Super::Deinitialize();
}

void UARRelicFxSubsystem::HandleShellChanged(int32 Stacks)
{
	RefreshShell(Stacks, ShownShell);
}

void UARRelicFxSubsystem::RefreshShell(int32 Stacks, int32 OldStacks)
{
	Stacks = FMath::Max(0, Stacks);
	const UARRelicFxDefinition* Def = LoadObject<UARRelicFxDefinition>(nullptr, ShellDefinitionPath);
	AActor* Player = UGameplayStatics::GetPlayerCharacter(this, 0);
	UARRelicVfxSubsystem* Vfx = GetWorld() ? GetWorld()->GetSubsystem<UARRelicVfxSubsystem>() : nullptr;
	const UARRelicRuleSubsystem* Rules = GetWorld() ? GetWorld()->GetSubsystem<UARRelicRuleSubsystem>() : nullptr;
	const bool bInCombat = Rules && Rules->IsInCombatRoom();
	// 피격으로 잃은 스택: 깨짐(전투방 클리어로 모두 없어질 때는 깨짐 없이 사라짐, 사용자 서류 "클리어하면 모두 없어진다")
	if (Stacks < OldStacks && bInCombat && Def && Player)
	{
		const FVector Right(0, 1, 0);
		for (int32 I = 0; I < FMath::Min(OldStacks - Stacks, 2); ++I)
			UARRelicFxLibrary::PlayRelicFx(this, Def, TEXT("break"), Player, ARBody::Center(Player) + Right * (I ? -1.f : 1.f) * 13.f * ARRelicFxConst::CmPerPixel, FVector::ZeroVector);
		if (Vfx) Vfx->PlayRelicSound(TEXT("S-SHELL-BREAK"));
	}
	if (Stacks > OldStacks && Vfx) Vfx->PlayRelicSound(TEXT("S-SHELL-ADD"));
	// 1.0.1.1.2(Q12): 스택 수만큼 orbit1(최대 5개), 재생 위치를 1/N씩 어긋나게 → N개가 같은 간격으로 돈다. 스택 수가 바뀔 때만 다시 만든다
	const int32 Want = FMath::Min(Stacks, MaxShownShells);
	const bool bAllValid = !ShellLoops.ContainsByPredicate([](const TWeakObjectPtr<AARRelicFxPlayer>& L) { return !L.IsValid(); });
	if (Want != ShellLoops.Num() || !bAllValid)
	{
		for (const TWeakObjectPtr<AARRelicFxPlayer>& L : ShellLoops) if (AARRelicFxPlayer* A = L.Get()) { A->StopLoops(); A->Destroy(); }
		ShellLoops.Reset();
		if (Def && Player)
			for (int32 I = 0; I < Want; ++I)
				if (AARRelicFxPlayer* A = UARRelicFxLibrary::PlayRelicFx(this, Def, TEXT("orbit1"), Player, FVector::ZeroVector, FVector::ZeroVector))
				{
					A->SetPlaybackPhase((float)I / Want);
					ShellLoops.Add(A);
				}
	}
	ShownShell = Stacks;
}

int32 UARRelicFxSubsystem::GetShellLoopCount() const
{
	int32 N = 0;
	for (const TWeakObjectPtr<AARRelicFxPlayer>& L : ShellLoops) N += L.IsValid();
	return N;
}

void UARRelicFxSubsystem::SetAura(const UARRelicFxDefinition* Definition, FName Key, bool bOn, AActor* Follow)
{
	if (Key.IsNone() || !Definition) return;
	FAura* Had = Auras.Find(Key);
	if (bOn == (Had != nullptr)) return;
	if (bOn)
	{
		FAura A; A.Definition = Definition; A.Follow = Follow;
		const bool bOnPlayed = UARRelicFxLibrary::PlayRelicFx(this, Definition, TEXT("on"), Follow, FVector::ZeroVector, FVector::ZeroVector) != nullptr;
		A.Loop = UARRelicFxLibrary::PlayRelicFx(this, Definition, TEXT("loop"), Follow, FVector::ZeroVector, FVector::ZeroVector);
		// 켜짐(on)이 끝난 뒤 유지(loop)를 시작한다
		if (bOnPlayed && A.Loop.IsValid()) A.Loop->DelayStart(AARRelicFxPlayer::GroupDuration(Definition, TEXT("on")));
		Auras.Add(Key, A);
		return;
	}
	if (Had->Loop.IsValid()) { Had->Loop->StopLoops(); Had->Loop->Destroy(); }
	UARRelicFxLibrary::PlayRelicFx(this, Definition, TEXT("off"), Had->Follow.Get(), FVector::ZeroVector, FVector::ZeroVector);
	Auras.Remove(Key);
}

// ---------------------------------------------------------------- 노드

AARRelicFxPlayer* UARRelicFxLibrary::PlayRelicFx(const UObject* WorldContext, const UARRelicFxDefinition* Definition, FName PartOrGroup, AActor* Target, FVector Location, FVector Direction)
{
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContext, EGetWorldErrorMode::ReturnNull) : nullptr;
	if (!World || !Definition) return nullptr;
	TArray<const FARRelicFxPart*> Parts;
	Definition->Resolve(PartOrGroup, Parts);
	if (Parts.IsEmpty()) return nullptr;
	if (Direction.IsNearlyZero()) if (const auto* P = Cast<AARBaseCharacter>(UGameplayStatics::GetPlayerCharacter(World, 0))) Direction = P->GetAimDirection();
	FActorSpawnParameters Params; Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AARRelicFxPlayer* Fx = World->SpawnActor<AARRelicFxPlayer>(Location, FRotator::ZeroRotator, Params);
	if (Fx) Fx->Setup(Definition, Parts, Target, Location, Direction);
	return IsValid(Fx) ? Fx : nullptr;
}

void UARRelicFxLibrary::StopRelicFx(AARRelicFxPlayer* Handle)
{
	if (IsValid(Handle)) Handle->StopLoops();
}

void UARRelicFxLibrary::SetRelicFxBeamLength(AARRelicFxPlayer* Handle, float Centimeters)
{
	if (IsValid(Handle)) Handle->SetBeamLength(Centimeters);
}

void UARRelicFxLibrary::UpdateShellDisplay(const UObject* WorldContext, int32 Stacks)
{
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContext, EGetWorldErrorMode::ReturnNull) : nullptr;
	if (UARRelicFxSubsystem* S = World ? World->GetSubsystem<UARRelicFxSubsystem>() : nullptr) S->RefreshShell(Stacks, S->GetShownShellStacks());
}

void UARRelicFxLibrary::SetRelicAura(const UObject* WorldContext, const UARRelicFxDefinition* Definition, FName Key, bool bOn, AActor* Follow)
{
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContext, EGetWorldErrorMode::ReturnNull) : nullptr;
	if (UARRelicFxSubsystem* S = World ? World->GetSubsystem<UARRelicFxSubsystem>() : nullptr) S->SetAura(Definition, Key, bOn, Follow);
}

AARRelicProjectile* UARRelicFxLibrary::FireRelicProjectile(const UObject* WorldContext, const UARRelicFxDefinition* Definition, const FARRelicShotSpec& Spec, FVector From, FVector Direction)
{
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContext, EGetWorldErrorMode::ReturnNull) : nullptr;
	if (!World) return nullptr;
	if (Direction.IsNearlyZero()) if (const auto* P = Cast<AARBaseCharacter>(UGameplayStatics::GetPlayerCharacter(World, 0))) Direction = P->GetAimDirection();
	FActorSpawnParameters Params; Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AARRelicProjectile* Shot = World->SpawnActor<AARRelicProjectile>(From, FRotator::ZeroRotator, Params);
	if (Shot) Shot->Launch(Definition, Spec, From, Direction);
	return Shot;
}

AARRelicProjectile* UARRelicFxLibrary::FireRelicShotSimple(const UObject* WorldContext, const UARRelicFxDefinition* Definition, FName RelicId, float Multiplier, EARRelicDamageScale Scale, EARDamageAttribute Attribute, EARRelicDamageKind Kind, float RangeCm, float SpeedCm, FName BodyPart, FName ImpactPart, FName LaunchPart)
{
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContext, EGetWorldErrorMode::ReturnNull) : nullptr;
	AARBaseCharacter* P = World ? Cast<AARBaseCharacter>(UGameplayStatics::GetPlayerCharacter(World, 0)) : nullptr;
	if (!P) return nullptr;
	FVector Aim = P->GetAimDirection().GetSafeNormal2D();
	if (Aim.IsNearlyZero()) Aim = FVector(0, 1, 0);
	const FVector From = ARBody::Center(P) + Aim * ARRelicFxConst::HandPixels * ARRelicFxConst::CmPerPixel;
	if (Definition && !LaunchPart.IsNone()) PlayRelicFx(World, Definition, LaunchPart, P, FVector::ZeroVector, Aim);
	FARRelicShotSpec Spec;
	Spec.Multiplier = Multiplier; Spec.Scale = Scale; Spec.Attribute = Attribute; Spec.Kind = Kind; Spec.RelicId = RelicId;
	Spec.RangeCm = RangeCm; Spec.SpeedCm = SpeedCm; Spec.BodyPart = BodyPart; Spec.ImpactPart = ImpactPart;
	return FireRelicProjectile(World, Definition, Spec, From, Aim);
}

bool UARRelicFxLibrary::IsInCone(const FVector& Origin, const FVector& Direction, const FVector& Point, float RangeCm, float AngleDegrees)
{
	const FVector D = FVector(Point.X - Origin.X, Point.Y - Origin.Y, 0);
	if (D.Size2D() > RangeCm) return false;
	if (D.IsNearlyZero()) return true;
	const FVector A = Direction.GetSafeNormal2D();
	if (A.IsNearlyZero()) return false;
	const double Cos = FVector::DotProduct(D.GetSafeNormal2D(), A);
	return FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(Cos, -1.0, 1.0))) <= AngleDegrees * .5 + KINDA_SMALL_NUMBER;
}

void UARRelicFxLibrary::ApplyRelicConeDamage(const UObject* WorldContext, FName RelicId, float RangeCm, float AngleDegrees, float Multiplier, EARRelicDamageScale Scale, EARDamageAttribute Attribute, EARRelicDamageKind Kind, float DelaySeconds)
{
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContext, EGetWorldErrorMode::ReturnNull) : nullptr;
	AARBaseCharacter* P = World ? Cast<AARBaseCharacter>(UGameplayStatics::GetPlayerCharacter(World, 0)) : nullptr;
	if (!P) return;
	FVector Aim = P->GetAimDirection().GetSafeNormal2D();
	if (Aim.IsNearlyZero()) Aim = FVector(0, 1, 0);
	TWeakObjectPtr<UWorld> WeakWorld = World; TWeakObjectPtr<AARBaseCharacter> WeakPlayer = P;
	auto Strike = [WeakWorld, WeakPlayer, Aim, RelicId, RangeCm, AngleDegrees, Multiplier, Scale, Attribute, Kind]()
	{
		UWorld* W = WeakWorld.Get(); AARBaseCharacter* Pl = WeakPlayer.Get();
		UARRelicCombatHub* Hub = W ? W->GetSubsystem<UARRelicCombatHub>() : nullptr;
		if (!Hub || !Pl) return;
		const FVector Origin = ARBody::Center(Pl);
		// 적 기준점은 그림 가운데(허브 찾기와 같음). 적 몸 크기만큼(16px) 반경을 넓혀 가장자리에 걸친 적도 맞힌다
		for (AActor* E : Hub->GetLivingEnemies())
			if (IsInCone(Origin, Aim, UARRelicVfxSubsystem::GetVisualCenter(E), RangeCm, AngleDegrees))
				Hub->ApplyRelicDamageScaled(E, Multiplier, Scale, Attribute, RelicId, Kind);
	};
	if (DelaySeconds <= 0.f) { Strike(); return; }
	FTimerHandle Handle;
	World->GetTimerManager().SetTimer(Handle, FTimerDelegate::CreateLambda(Strike), DelaySeconds, false);
}

UARRelicFxDefinition* UARRelicFxLibrary::LoadRelicFxDefinition(FName RelicId)
{
	const FString Id = RelicId.ToString();
	for (const TCHAR* Kind : { TEXT("Passive"), TEXT("Active") })
	{
		const FString Path = FString::Printf(TEXT("/Game/Game/Objects/Items/Relics/%s/%s/Data/DA_RelicFx_%s.DA_RelicFx_%s"), Kind, *Id, *Id, *Id);
		if (UARRelicFxDefinition* D = LoadObject<UARRelicFxDefinition>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet)) return D;
	}
	return nullptr;
}

EARRelicFxAnchor UARRelicFxLibrary::AnchorFromNote(const FString& Note)
{
	// 임포트 도구(import_relic_assets_5bu.py anchor_kind)와 같은 순서·규칙
	if (Note.Contains(TEXT("UI")) || Note.Contains(TEXT("유물 칸")) || Note.Contains(TEXT("아이콘 자리"))) return EARRelicFxAnchor::UISlot;
	if (Note.Contains(TEXT("출발점")) || Note.Contains(TEXT("도착점")) || Note.Contains(TEXT("지나간")) || Note.Contains(TEXT("월드 고정"))) return EARRelicFxAnchor::World;
	if (Note.Contains(TEXT("머리 위")) && !Note.Contains(TEXT("플레이어"))) return EARRelicFxAnchor::TargetHead;
	if (Note.Contains(TEXT("적중점")) || Note.Contains(TEXT("맞은 지점")) || Note.Contains(TEXT("받아낸 지점")) || Note.Contains(TEXT("충돌점"))) return EARRelicFxAnchor::TargetPoint;
	if (Note.StartsWith(TEXT("적 ")) || Note.Contains(TEXT("좌왕이"))) return EARRelicFxAnchor::TargetCenter;
	if (Note.Contains(TEXT("손앞")) || Note.Contains(TEXT("손)")) || Note.Contains(TEXT("어깨"))) return EARRelicFxAnchor::PlayerHand;
	if (Note.StartsWith(TEXT("플레이어 발밑"))) return EARRelicFxAnchor::PlayerFeet;
	if (Note.StartsWith(TEXT("플레이어"))) return EARRelicFxAnchor::PlayerCenter;
	return EARRelicFxAnchor::World;
}
