#include "Map/ARMapArrivalCinematic.h"
#include "Map/ARRoomTransitionSubsystem.h"
#include "Presentation/ARYSortComponent.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "EngineUtils.h"
#include "Materials/MaterialInterface.h"
#include "PaperFlipbook.h"
#include "PaperFlipbookComponent.h"
#include "PaperSprite.h"
#include "PaperSpriteComponent.h"

namespace ARMapArrivalLocal
{
	constexpr double ArrivalCmPerPx = 100.0 / 32.0;
	const FRotator ArrivalSpriteRotation(0.0, 90.0, -90.0);          // 방 그림과 같다: 그림 오른쪽 = +Y, 그림 위 = +X
	constexpr double ArrivalGlowZ = 0.65;                             // 바탕(0.6)과 문(0.7) 사이(횃불 빛 그림과 같음)
	double ArrivalRamp(double T, double A, double B) { return B <= A ? (T >= B ? 1.0 : 0.0) : FMath::Clamp((T - A) / (B - A), 0.0, 1.0); }
}

AARMapArrivalCinematic::AARMapArrivalCinematic()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostPhysics;
	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);
	Portal = CreateDefaultSubobject<UPaperFlipbookComponent>(TEXT("ArrivalPortal"));
	Portal->SetupAttachment(Root);
	Portal->SetRelativeLocationAndRotation(FVector(0, 0, 1.0), ARMapArrivalLocal::ArrivalSpriteRotation);
	Portal->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Portal->SetCastShadow(false);
	Portal->SetLooping(false);
	Portal->SetVisibility(false);
	YSort = CreateDefaultSubobject<UARYSortComponent>(TEXT("YSort"));
	YSort->bUseSpriteFeet = false;                                    // 기준 = 액터 위치(마법진 가운데). 플레이어 발은 더 남쪽이라 늘 플레이어가 앞
	YSort->bUseCapsuleBottom = false;
	SetActorEnableCollision(false);
}

double AARMapArrivalCinematic::Now() const { return GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0; }

AARPlayerCharacter* AARMapArrivalCinematic::Player() const
{
	return Cast<AARPlayerCharacter>(UGameplayStatics::GetPlayerPawn(this, 0));
}

void AARMapArrivalCinematic::BeginPlay()
{
	Super::BeginPlay();
	using namespace ARMapArrivalLocal;
	UMaterialInterface* Translucent = LoadObject<UMaterialInterface>(nullptr, TEXT("/Paper2D/TranslucentUnlitSpriteMaterial.TranslucentUnlitSpriteMaterial"));
	for (int32 I = 0; I < GlowLayers.Num(); ++I)
	{
		auto* Part = NewObject<UPaperSpriteComponent>(this, *FString::Printf(TEXT("ArrivalGlow%d"), I));
		Part->SetupAttachment(Root);
		Part->SetSprite(GlowLayers[I]);
		if (Translucent) Part->SetMaterial(0, Translucent);
		Part->SetRelativeLocationAndRotation(FVector(-GlowOffsetPx.Y * ArrivalCmPerPx, GlowOffsetPx.X * ArrivalCmPerPx, ArrivalGlowZ), ArrivalSpriteRotation);
		Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Part->SetCanEverAffectNavigation(false);
		Part->SetCastShadow(false);
		Part->SetSpriteColor(FLinearColor(1, 1, 1, 0));
		Part->SetVisibility(false);
		Part->RegisterComponent();
		Glows.Add(Part);
	}
	GlowAlpha.Init(0.f, Glows.Num());
	if (PortalOpen)
	{
		Portal->SetFlipbook(PortalOpen);
		Portal->Stop();
		Portal->SetPlaybackPosition(0.f, false);
	}
	YSort->SetTargets({ Portal.Get() });
}

bool AARMapArrivalCinematic::TransitionCovering() const
{
	const UARRoomTransitionSubsystem* Transition = UARRoomTransitionSubsystem::Get(this);
	if (!Transition || !Transition->IsPresenting()) return false;
	return Transition->GetPhase() != EARRoomTransitionPhase::RevealingIn;
}

void AARMapArrivalCinematic::Arm(AARPlayerCharacter* P)
{
	// 페이드로 가려진 동안 플레이어를 숨기고 입력을 막는다(포털에서 나오기 전 서 있는 모습이 보이지 않게).
	if (APlayerController* PC = Cast<APlayerController>(P->GetController()))
	{
		if (auto* Move = P->GetCharacterMovement()) Move->StopMovementImmediately();
		P->DisableInput(PC);
		PC->SetIgnoreMoveInput(true);
		bLocked = true;
	}
	bPlayerHidden = true;
	HidePlayerActors(P);
	Phase = 0;
}

void AARMapArrivalCinematic::HidePlayerActors(AARPlayerCharacter* P)
{
	// 2026-12-12 사용자 "층 넘어갈 때 무기는 허공에 먼저 떠 있다": 붙은 액터뿐 아니라 플레이어가 주인(주인의 주인)·가해자인
	// 액터(무기 그림 등)도 숨긴다. 연출 중 새로 생기거나 다시 보이게 된 것도 잡도록 숨긴 동안 매 틱 부른다.
	TArray<AActor*> Found;
	P->GetAttachedActors(Found, true, true);
	Found.Add(P);
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		AActor* A = *It;
		if (A == this || A->IsHidden()) continue;
		bool bMine = A->GetInstigator() == P;
		for (AActor* O = A->GetOwner(); O && !bMine; O = O->GetOwner()) bMine = O == P;
		for (AActor* O = A->GetAttachParentActor(); O && !bMine; O = O->GetAttachParentActor()) bMine = O == P;
		if (bMine) Found.Add(A);
	}
	for (AActor* A : Found)
		if (IsValid(A) && !A->IsHidden())
		{
			A->SetActorHiddenInGame(true);
			HiddenActors.AddUnique(A);
		}
}

void AARMapArrivalCinematic::ShowPlayer()
{
	for (const TWeakObjectPtr<AActor>& A : HiddenActors)
		if (A.IsValid()) A->SetActorHiddenInGame(false);
	HiddenActors.Reset();
	bPlayerHidden = false;
}

void AARMapArrivalCinematic::Release()
{
	if (bLocked)
		if (AARPlayerCharacter* P = Player())
			if (APlayerController* PC = Cast<APlayerController>(P->GetController()))
			{
				P->EnableInput(PC);
				PC->SetIgnoreMoveInput(false);
			}
	bLocked = false;
}

void AARMapArrivalCinematic::Finish()
{
	if (bPlayerHidden) ShowPlayer();
	Release();
	for (UPaperSpriteComponent* G : Glows)
		if (G) G->SetVisibility(false);
	for (float& A : GlowAlpha) A = 0.f;
	Portal->SetVisibility(false);
	Phase = 4;
}

float AARMapArrivalCinematic::GetElapsed() const { return Phase == 1 ? float(Now() - StartedAt) : -1.f; }
float AARMapArrivalCinematic::GetGlowAlpha(int32 Layer) const { return GlowAlpha.IsValidIndex(Layer) ? GlowAlpha[Layer] : 0.f; }
int32 AARMapArrivalCinematic::GetPortalFrame() const { return Portal && Portal->IsVisible() ? Portal->GetPlaybackPositionInFrames() : -1; }

void AARMapArrivalCinematic::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	using namespace ARMapArrivalLocal;
	if (Phase == 4) return;
	AARPlayerCharacter* P = Player();
	if (Phase < 0)
	{
		if (IsHidden() || !P) return;                                  // 방이 아직 보이지 않음
		if (ActiveAt < 0.0) ActiveAt = Now();
		if (FVector::Dist2D(P->GetActorLocation(), GetActorLocation()) <= ArriveRadiusPx * ArrivalCmPerPx) { Arm(P); return; }
		if (Now() - ActiveAt > DecideSeconds && !TransitionCovering()) Phase = 4;   // 문으로 들어온 방
		return;
	}
	if (bPlayerHidden && P) HidePlayerActors(P);
	if (Phase == 0)
	{
		if (bLocked && P)
			if (auto* Move = P->GetCharacterMovement()) Move->StopMovementImmediately();
		if (TransitionCovering()) return;
		StartedAt = Now();
		bPlayed = true;
		Phase = 1;
	}
	const double T = Now() - StartedAt;
	if (!bSoundPlayed && T >= PortalStartSeconds)
	{
		bSoundPlayed = true;
		if (ArriveSound) UGameplayStatics::PlaySound2D(this, ArriveSound);
	}
	// 빛 판: 바깥 → 안으로 켜고, 포털이 닫힐 때 안 → 바깥으로 끈다.
	const int32 N = Glows.Num();
	for (int32 I = 0; I < N; ++I)
	{
		const double On = ArrivalRamp(T, GlowStepSeconds * I, GlowStepSeconds * (I + 1));
		const double OffStart = CloseStartSeconds - 0.1 + 0.12 * (N - 1 - I);
		const double Off = ArrivalRamp(T, OffStart, OffStart + GlowFadeSeconds);
		GlowAlpha[I] = float(On * (1.0 - Off));
		if (UPaperSpriteComponent* G = Glows[I])
		{
			G->SetVisibility(GlowAlpha[I] > 0.f);
			G->SetSpriteColor(FLinearColor(1, 1, 1, GlowAlpha[I]));
		}
	}
	// 포털: 열림 정방향 → 마지막 장 유지 → 거꾸로 닫힘.
	if (PortalOpen)
	{
		const float Len = PortalOpen->GetTotalDuration();
		const float Last = FMath::Max(0.f, Len - 0.001f);
		float Pos = -1.f;
		if (T >= PortalStartSeconds && T < CloseStartSeconds) Pos = FMath::Min(float(T - PortalStartSeconds), Last);
		else if (T >= CloseStartSeconds && T < CloseStartSeconds + CloseSeconds) Pos = Last * float(1.0 - (T - CloseStartSeconds) / CloseSeconds);
		Portal->SetVisibility(Pos >= 0.f);
		if (Pos >= 0.f) Portal->SetPlaybackPosition(Pos, false);
	}
	if (bPlayerHidden && T >= PlayerShowSeconds) ShowPlayer();
	if (bLocked && T >= InputSeconds) Release();
	const double End = FMath::Max3(double(CloseStartSeconds + CloseSeconds), double(InputSeconds), CloseStartSeconds - 0.1 + 0.12 * FMath::Max(N - 1, 0) + GlowFadeSeconds);
	if (T >= End) Finish();
}

void AARMapArrivalCinematic::EndPlay(const EEndPlayReason::Type Reason)
{
	if (Phase == 0 || Phase == 1) Finish();
	Super::EndPlay(Reason);
}
