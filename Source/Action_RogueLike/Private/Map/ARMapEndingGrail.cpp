#include "Map/ARMapEndingGrail.h"
#include "Map/ARMapRoomArt.h"
#include "Map/ARMapDoorCinematic.h"
#include "Audio/ARMusicSubsystem.h"
#include "Components/SphereComponent.h"
#include "Components/WidgetComponent.h"
#include "Engine/GameViewportClient.h"
#include "Engine/Texture2D.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARUIManagerComponent.h"
#include "Math/RotationMatrix.h"
#include "Framework/Application/IInputProcessor.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Menu/ARMenuRoutes.h"
#include "PaperFlipbookComponent.h"
#include "PaperSprite.h"
#include "PaperSpriteComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Styling/SlateBrush.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Layout/SScaleBox.h"
#include "Widgets/SOverlay.h"

namespace
{
constexpr double EndingCmPerPx = 100.0 / 32.0;
// 시간표(초). 사용자: "성배가 위로 떠오르면서 환한 빛에 휩싸였다가 화면이 어두워지면서 저 엔딩 사진 나오고 끝나는"
constexpr double EndingRiseEnd = 1.8;          // 성배 떠오름(감속)
constexpr double EndingWhiteStart = 1.1, EndingWhiteEnd = 2.6;   // 빛이 화면을 덮음
constexpr double EndingDarkStart = 3.0, EndingDarkEnd = 4.2;     // 흰 화면 → 검은 화면
constexpr double EndingImageStart = 4.7, EndingImageEnd = 6.2;   // 엔딩 그림이 떠오름
constexpr double EndingLeaveSeconds = 0.8;                 // 그림 → 검은 화면 후 메인 메뉴

double EndingRamp(double T, double A, double B) { return FMath::Clamp((T - A) / (B - A), 0.0, 1.0); }
double EndingEaseOut(double X) { return 1.0 - (1.0 - X) * (1.0 - X); }
double EndingEaseIn(double X) { return X * X; }

class FEndingInputBlockerLocal final : public IInputProcessor
{
public:
	explicit FEndingInputBlockerLocal(AARMapEndingGrail* InOwner) : Owner(InOwner) {}
	virtual void Tick(float, FSlateApplication&, TSharedRef<ICursor>) override {}
	virtual bool HandleKeyDownEvent(FSlateApplication&, const FKeyEvent& Event) override
	{
		if (!Owner.IsValid()) return false;
		if (!Event.IsRepeat()) Owner->HandleAnyInput();
		return true;                                       // ESC(일시정지 메뉴)·이동·공격 모두 막는다
	}
	virtual bool HandleMouseButtonDownEvent(FSlateApplication&, const FPointerEvent&) override
	{
		if (!Owner.IsValid()) return false;
		Owner->HandleAnyInput();
		return true;
	}
	virtual bool HandleMouseButtonDoubleClickEvent(FSlateApplication& App, const FPointerEvent& Event) override
	{ return HandleMouseButtonDownEvent(App, Event); }
private:
	TWeakObjectPtr<AARMapEndingGrail> Owner;
};

void EndingSetupArt(UPaperSpriteComponent* Sprite, const TCHAR* Material, int32 Priority)
{
	Sprite->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Sprite->SetCanEverAffectNavigation(false);
	Sprite->SetCastShadow(false);
	Sprite->SetGenerateOverlapEvents(false);
	Sprite->TranslucencySortPriority = Priority;
	Sprite->SetMaterial(0, LoadObject<UMaterialInterface>(nullptr, Material));
	Sprite->SetVisibility(false);
}
}

AARMapEndingGrail::AARMapEndingGrail()
{
	GrailSprite = CreateDefaultSubobject<UPaperSpriteComponent>(TEXT("EndingGrail"));
	GrailSprite->SetupAttachment(RootComponent);
	GlowSprite = CreateDefaultSubobject<UPaperSpriteComponent>(TEXT("EndingGlow"));
	GlowSprite->SetupAttachment(RootComponent);
	InteractionPrompt = FText::FromString(TEXT("성배를 든다"));
	InteractionPriority = 50;
	if (InteractionVolume) InteractionVolume->InitSphereRadius(96.0f);   // 단 앞 어디서든(단 폭 약 200px의 가운데 쪽)
}

namespace
{
	// 0.11.0: UPaperSprite::GetSourceSize() is editor-only (packaging failed). Baked atlas data has the same pixel size in game builds.
	FVector2D EndingSpritePixelSize(const UPaperSprite* Sprite)
	{
		if (!Sprite) return FVector2D::ZeroVector;
		const FSlateAtlasData Data = Sprite->GetSlateAtlasData();
		const UTexture2D* Texture = Cast<UTexture2D>(Data.AtlasTexture);
		return Texture ? Data.SizeUV * FVector2D(Texture->GetImportedSize()) : FVector2D::ZeroVector;
	}
}

void AARMapEndingGrail::BeginPlay()
{
	Super::BeginPlay();
	EndingSetupArt(GrailSprite, TEXT("/Paper2D/MaskedUnlitSpriteMaterial.MaskedUnlitSpriteMaterial"), 200);
	EndingSetupArt(GlowSprite, TEXT("/Paper2D/TranslucentUnlitSpriteMaterial.TranslucentUnlitSpriteMaterial"), 199);
	GrailSprite->SetSprite(GrailArt);
	GlowSprite->SetSprite(GlowArt);
}

FText AARMapEndingGrail::GetInteractionPrompt_Implementation(AARPlayerCharacter*) const
{ return InteractionPrompt; }

bool AARMapEndingGrail::CanInteract_Implementation(AARPlayerCharacter* Interactor, FText& FailureReason) const
{
	FailureReason = FText::GetEmpty();
	return StartedAt < 0.0 && IsValid(Interactor) && !IsHidden() && Interactor->GetUIManagerComponent()
		&& !Interactor->GetUIManagerComponent()->IsScreenOpen();
}

FARRequestStatus AARMapEndingGrail::Interact_Implementation(AARPlayerCharacter* Interactor)
{
	FARRequestStatus Status;
	FText Failure;
	if (!CanInteract_Implementation(Interactor, Failure)) { Status.Result = EARRequestResult::Blocked; return Status; }
	StartedAt = Now();
	Prompt->SetVisibility(false);
	if (auto* Move = Interactor->GetCharacterMovement()) Move->StopMovementImmediately();
	if (APlayerController* PC = Cast<APlayerController>(Interactor->GetController()))
	{
		Interactor->DisableInput(PC);
		PC->SetIgnoreMoveInput(true);
	}
	FocusCamera(Interactor);
	UARMusicLibrary::StopMusic(this);
	if (LightSound) UGameplayStatics::PlaySound2D(this, LightSound);
	ShowOverlay();
	Status.Result = EARRequestResult::Success;
	return Status;
}

double AARMapEndingGrail::Now() const { return GetWorld() ? GetWorld()->GetRealTimeSeconds() : 0.0; }

int32 AARMapEndingGrail::GetEndingPhase() const
{
	if (StartedAt < 0.0) return -1;
	if (LeaveAt >= 0.0) return 4;
	const double T = Now() - StartedAt;
	return T < EndingWhiteEnd ? 0 : T < EndingDarkStart ? 1 : T < EndingImageStart ? 2 : 3;
}

float AARMapEndingGrail::GetEndingSeconds() const { return StartedAt < 0.0 ? -1.f : float(Now() - StartedAt); }

void AARMapEndingGrail::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	if (StartedAt < 0.0) { UpdateArt(-1.0); return; }        // F 전: 성배가 단 위에 놓여 있다(빛 없음)
	Prompt->SetVisibility(false);
	const double T = Now() - StartedAt;
	UpdateArt(T);
	UpdateOverlay(T);
	if (LeaveAt < 0.0 && AutoReturnSeconds > 0.f && T > EndingImageEnd + AutoReturnSeconds) RequestLeave();
	if (LeaveAt >= 0.0 && !bOpenedMenu && Now() - LeaveAt >= EndingLeaveSeconds) OpenMainMenu();
}

void AARMapEndingGrail::UpdateArt(double T)
{
	if (!GrailArt) return;
	APlayerCameraManager* Camera = UGameplayStatics::GetPlayerCameraManager(this, 0);
	const FRotator View = Camera ? Camera->GetCameraRotation() : FRotator(-90, 0, 0);
	const FVector Right = View.RotateVector(FVector::YAxisVector);
	const FVector Up = View.RotateVector(FVector::ZAxisVector);
	const FQuat Facing = FRotationMatrix::MakeFromXZ(Right, Up).ToQuat();
	const FVector Toward = -View.Vector() * 45.0;            // 단(몸 그림 Y 정렬 최대 30cm)보다 항상 앞
	const double Rise = T < 0.0 ? 0.0 : RisePixels * EndingEaseOut(EndingRamp(T, 0.0, EndingRiseEnd)) + (T > EndingRiseEnd ? 2.0 * FMath::Sin((T - EndingRiseEnd) * 2.4) : 0.0);
	GrailBase = GetActorLocation();                         // 방은 생성 뒤 제자리로 옮겨지므로 매번 읽는다
	FVector TopLeft = GrailBase + (Right * GrailPixelOffset.X - Up * (GrailPixelOffset.Y - Rise)) * EndingCmPerPx + Toward;
	// 단(몸 그림)은 Y 정렬이 그림 높이를 플레이어 그림 높이까지 올린다. 성배가 단 뒤로 가려지지 않게 같은 방 몸 그림 중
	// 가장 높은 그림보다 위에 둔다(직교 탑다운 카메라라 Z는 화면 위치를 바꾸지 않는다).
	if (const AActor* Room = GetAttachParentActor())
	{
		TArray<AActor*> RoomChildren;
		Room->GetAttachedActors(RoomChildren);
		double TopZ = -DBL_MAX;
		for (const AActor* Child : RoomChildren)
			if (const AARMapRoomArtBody* Body = Cast<AARMapRoomArtBody>(Child))
			{
				if (Body->Sprite && Body->Sprite->IsVisible()) TopZ = FMath::Max(TopZ, Body->Sprite->GetComponentLocation().Z);
				if (Body->Flipbook && Body->Flipbook->IsVisible()) TopZ = FMath::Max(TopZ, Body->Flipbook->GetComponentLocation().Z);
			}
		if (TopZ > -DBL_MAX && TopLeft.Z < TopZ + 6.0) TopLeft.Z = TopZ + 6.0;
	}
	GrailSprite->SetVisibility(true);
	GrailSprite->SetWorldLocationAndRotation(TopLeft, Facing);
	if (!GlowArt || T < 0.0) { GlowSprite->SetVisibility(false); return; }
	const FVector2D GrailSize = EndingSpritePixelSize(GrailArt);
	const FVector2D GlowSize = EndingSpritePixelSize(GlowArt);
	const double Grow = 0.5 + 2.6 * EndingEaseIn(EndingRamp(T, 0.2, EndingWhiteEnd)) + 0.12 * FMath::Sin(T * 9.0);
	const double Alpha = FMath::Clamp(EndingRamp(T, 0.0, 0.6) * (0.75 + 0.25 * FMath::Sin(T * 7.0)), 0.0, 1.0);
	const FVector Center = TopLeft - Toward * 0.02 + (Right * GrailSize.X * 0.5 - Up * GrailSize.Y * 0.4) * EndingCmPerPx;
	GlowSprite->SetVisibility(true);
	GlowSprite->SetWorldScale3D(FVector(Grow));
	GlowSprite->SetWorldLocationAndRotation(Center - (Right * GlowSize.X * 0.5 - Up * GlowSize.Y * 0.5) * EndingCmPerPx * Grow, Facing);
	GlowSprite->SetSpriteColor(FLinearColor(1, 1, 1, float(Alpha)));
}

void AARMapEndingGrail::UpdateOverlay(double T)
{
	WhiteAlpha = float(EndingEaseIn(EndingRamp(T, EndingWhiteStart, EndingWhiteEnd)));
	DarkAlpha = float(EndingRamp(T, EndingDarkStart, EndingDarkEnd));
	ImageAlpha = float(EndingRamp(T, EndingImageStart, EndingImageEnd));
	LeaveAlpha = LeaveAt >= 0.0 ? float(EndingRamp(Now() - LeaveAt, 0.0, EndingLeaveSeconds)) : 0.f;
}

void AARMapEndingGrail::HandleAnyInput()
{
	if (StartedAt >= 0.0 && Now() - StartedAt >= EndingImageEnd + MinImageSeconds) RequestLeave();
}

void AARMapEndingGrail::RequestLeave()
{
	if (StartedAt < 0.0 || LeaveAt >= 0.0) return;
	LeaveAt = Now();
}

void AARMapEndingGrail::ShowOverlay()
{
	UGameViewportClient* Viewport = GetWorld() ? GetWorld()->GetGameViewport() : nullptr;
	if (!Viewport || Overlay.IsValid()) return;
	ImageBrush = MakeShared<FSlateBrush>();
	if (EndingImage)
	{
		ImageBrush->SetResourceObject(EndingImage);
		ImageBrush->ImageSize = FVector2D(EndingImage->GetSizeX(), EndingImage->GetSizeY());
	}
	static const FSlateColorBrush Solid(FLinearColor::White);
	TWeakObjectPtr<AARMapEndingGrail> Self(this);
	auto Color = [Self](int32 Layer)
	{
		return TAttribute<FSlateColor>::CreateLambda([Self, Layer]
		{
			if (!Self.IsValid()) return FSlateColor(FLinearColor::Transparent);
			const AARMapEndingGrail* G = Self.Get();
			switch (Layer)
			{
			case 0: return FSlateColor(FLinearColor(1.f, 0.97f, 0.88f, G->WhiteAlpha));        // 성배 빛(따뜻한 흰색)
			case 1: return FSlateColor(FLinearColor(0.f, 0.f, 0.f, G->DarkAlpha));
			case 2: return FSlateColor(FLinearColor(1.f, 1.f, 1.f, G->ImageAlpha));
			default: return FSlateColor(FLinearColor(0.f, 0.f, 0.f, G->LeaveAlpha));
			}
		});
	};
	Overlay = SNew(SOverlay).Visibility(EVisibility::HitTestInvisible)
		+ SOverlay::Slot()[SNew(SImage).Image(&Solid).ColorAndOpacity(Color(0))]
		+ SOverlay::Slot()[SNew(SImage).Image(&Solid).ColorAndOpacity(Color(1))]
		+ SOverlay::Slot()[SNew(SScaleBox).Stretch(EStretch::ScaleToFit)[SNew(SImage).Image(ImageBrush.Get()).ColorAndOpacity(Color(2))]]
		+ SOverlay::Slot()[SNew(SImage).Image(&Solid).ColorAndOpacity(Color(3))];
	Viewport->AddViewportWidgetContent(Overlay.ToSharedRef(), 150);   // 메뉴 덮개(110)보다 위
	if (FSlateApplication::IsInitialized())
	{
		InputBlocker = MakeShared<FEndingInputBlockerLocal>(this);
		FSlateApplication::Get().RegisterInputPreProcessor(InputBlocker, 0);   // 메뉴 ESC 처리보다 먼저
	}
}

void AARMapEndingGrail::HideOverlay()
{
	if (InputBlocker.IsValid() && FSlateApplication::IsInitialized()) FSlateApplication::Get().UnregisterInputPreProcessor(InputBlocker);
	InputBlocker.Reset();
	if (Overlay.IsValid())
		if (UGameViewportClient* Viewport = GetWorld() ? GetWorld()->GetGameViewport() : nullptr)
			Viewport->RemoveViewportWidgetContent(Overlay.ToSharedRef());
	Overlay.Reset();
}

void AARMapEndingGrail::FocusCamera(AARPlayerCharacter* Player)
{
	// 성배는 단 맨 윗칸이라 단 앞에 선 플레이어 중심 화면에서는 위쪽 밖에 있다. 지금 화면 설정을 복사한 임시 카메라로
	// 떠오른 성배 가운데를 보게 하고 시점만 넘긴다(플레이어 카메라·캐릭터 코드는 건드리지 않는다).
	APlayerController* PC = Player ? Cast<APlayerController>(Player->GetController()) : nullptr;
	if (!PC || !PC->PlayerCameraManager || !GrailArt) return;
	const FRotator View = PC->PlayerCameraManager->GetCameraCacheView().Rotation;
	const FVector Up = View.RotateVector(FVector::ZAxisVector);
	const FVector Right = View.RotateVector(FVector::YAxisVector);
	const FVector2D Size = EndingSpritePixelSize(GrailArt);
	const FVector Focus = GetActorLocation() + (Right * (GrailPixelOffset.X + Size.X * 0.5)
		- Up * (GrailPixelOffset.Y + Size.Y * 0.5 - RisePixels * 0.5)) * EndingCmPerPx;
	EndingCamera = ARMapCinema::SpawnViewCamera(Player, Focus);
	if (EndingCamera) PC->SetViewTargetWithBlend(EndingCamera, CameraBlendSeconds, VTBlend_EaseInOut, 2.0f);
}

void AARMapEndingGrail::OpenMainMenu()
{
	bOpenedMenu = true;
	FString Package;
	if (const UARMenuFlowSettings* Settings = GetDefault<UARMenuFlowSettings>())
		if (const UARMenuRoutes* Routes = Settings->Routes.LoadSynchronous())
			Package = Routes->MainMenuMap.ToSoftObjectPath().GetLongPackageName();
	if (Package.IsEmpty()) { UE_LOG(LogTemp, Warning, TEXT("[EndingGrail] 메뉴 경로 데이터(UARMenuFlowSettings.Routes)에 메인 메뉴 레벨이 없습니다.")); return; }
	UE_LOG(LogTemp, Log, TEXT("[EndingGrail] 엔딩 끝 → 메인 메뉴 %s"), *Package);
	UGameplayStatics::OpenLevel(this, FName(*Package));   // 덮개(검은 화면)는 월드가 내려갈 때 EndPlay에서 치운다
}

void AARMapEndingGrail::EndPlay(const EEndPlayReason::Type Reason)
{
	if (IsValid(EndingCamera)) EndingCamera->Destroy();
	HideOverlay();
	Super::EndPlay(Reason);
}

// ===================================================================== 맵 문 연출(AARMapDoorCinematic)
// 새 cpp를 따로 두면 Unity 묶음이 바뀌어 공통 메뉴(ARMenuView)의 전역 이름이 유물 파일과 충돌하므로 이 파일에 함께 둔다.
namespace
{
constexpr double DoorCineCmPerPx = 100.0 / 32.0;
double DoorCineRamp(double T, double A, double B) { return B <= A ? (T >= B ? 1.0 : 0.0) : FMath::Clamp((T - A) / (B - A), 0.0, 1.0); }
double DoorCineEaseInOut(double X) { return X * X * (3.0 - 2.0 * X); }
}

ACameraActor* ARMapCinema::SpawnViewCamera(AARPlayerCharacter* Player, const FVector& Focus)
{
	APlayerController* PC = Player ? Cast<APlayerController>(Player->GetController()) : nullptr;
	if (!PC || !PC->PlayerCameraManager || !Player->GetWorld()) return nullptr;
	const FMinimalViewInfo View = PC->PlayerCameraManager->GetCameraCacheView();
	FVector Delta = Focus - Player->GetActorLocation();
	Delta -= View.Rotation.Vector() * FVector::DotProduct(Delta, View.Rotation.Vector());   // 화면 평면 안에서만 옮긴다
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	ACameraActor* Camera = Player->GetWorld()->SpawnActor<ACameraActor>(ACameraActor::StaticClass(), View.Location + Delta, View.Rotation, Params);
	if (!Camera) return nullptr;
	UCameraComponent* Cam = Camera->GetCameraComponent();
	// 플레이어 카메라 컴포넌트 설정(직교 폭, 카메라 추적 컴포넌트가 정한 가로 기준 축 포함)을 그대로 복사한다. 없으면 캐시된 화면 값.
	if (const UCameraComponent* PlayerCam = Player->FindComponentByClass<UCameraComponent>())
	{
		Cam->SetProjectionMode(PlayerCam->ProjectionMode);
		Cam->SetOrthoWidth(PlayerCam->OrthoWidth);
		Cam->SetOrthoNearClipPlane(PlayerCam->OrthoNearClipPlane);
		Cam->SetOrthoFarClipPlane(PlayerCam->OrthoFarClipPlane);
		Cam->bAutoCalculateOrthoPlanes = PlayerCam->bAutoCalculateOrthoPlanes;
		Cam->SetFieldOfView(PlayerCam->FieldOfView);
		Cam->SetAspectRatio(PlayerCam->AspectRatio);
		Cam->SetConstraintAspectRatio(PlayerCam->bConstrainAspectRatio);
		Cam->bOverrideAspectRatioAxisConstraint = PlayerCam->bOverrideAspectRatioAxisConstraint;
		Cam->AspectRatioAxisConstraint = PlayerCam->AspectRatioAxisConstraint;
		Cam->PostProcessSettings = PlayerCam->PostProcessSettings;
		Cam->PostProcessBlendWeight = PlayerCam->PostProcessBlendWeight;
	}
	else
	{
		Cam->SetProjectionMode(View.ProjectionMode);
		Cam->SetOrthoWidth(View.OrthoWidth);
		Cam->SetFieldOfView(View.FOV);
		Cam->SetAspectRatio(View.AspectRatio);
		Cam->SetConstraintAspectRatio(View.bConstrainAspectRatio);
	}
	return Camera;
}

bool UARMapShakeModifier::ModifyCamera(float DeltaTime, FMinimalViewInfo& InOutPOV)
{
	Super::ModifyCamera(DeltaTime, InOutPOV);
	Time += DeltaTime;
	if (Amplitude > 0.f)
	{
		const FVector Right = InOutPOV.Rotation.RotateVector(FVector::YAxisVector);
		const FVector Up = InOutPOV.Rotation.RotateVector(FVector::ZAxisVector);
		InOutPOV.Location += (Right * FMath::Sin(Time * 41.0) + Up * 0.7 * FMath::Sin(Time * 33.0 + 1.3)) * Amplitude;
	}
	return false;
}

AARMapDoorCinematic::AARMapDoorCinematic()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostPhysics;
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
	SetActorEnableCollision(false);
}

double AARMapDoorCinematic::Now() const { return GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0; }

UARMapRoomArtComponent* AARMapDoorCinematic::FindArt() const
{
	const AActor* Room = GetAttachParentActor() ? GetAttachParentActor() : GetOwner();
	return Room ? Room->FindComponentByClass<UARMapRoomArtComponent>() : nullptr;
}

AARPlayerCharacter* AARMapDoorCinematic::Player() const
{
	return Cast<AARPlayerCharacter>(UGameplayStatics::GetPlayerPawn(this, 0));
}

void AARMapDoorCinematic::SetShake(float Cm)
{
	if (Cm > 0.f && !Shake.IsValid())
		if (APlayerController* PC = UGameplayStatics::GetPlayerController(this, 0); PC && PC->PlayerCameraManager)
			Shake = Cast<UARMapShakeModifier>(PC->PlayerCameraManager->AddNewCameraModifier(UARMapShakeModifier::StaticClass()));
	if (Shake.IsValid()) Shake->Amplitude = Cm;
}

void AARMapDoorCinematic::StartNow()
{
	if (Phase < 0) Begin();
}

void AARMapDoorCinematic::Begin()
{
	UARMapRoomArtComponent* Art = FindArt();
	AARPlayerCharacter* P = Player();
	if (!Art || !P) return;
	StartedAt = Now();
	Art->SetDoorOverride(Direction, 0.f);
	if (Mode == EARMapDoorCinematicMode::Approach) { Phase = 1; return; }
	// 클리어 후 열림: 입력을 막고 카메라를 문으로 옮긴다.
	if (APlayerController* PC = Cast<APlayerController>(P->GetController()))
	{
		if (auto* Move = P->GetCharacterMovement()) Move->StopMovementImmediately();
		P->DisableInput(PC);
		PC->SetIgnoreMoveInput(true);
		bLocked = true;
		const FVector Edge = Art->GetDoorEdgeLocal(Direction);
		const FVector Inward = -Edge.GetSafeNormal2D();
		const FVector Focus = GetAttachParentActor()->GetActorTransform().TransformPosition(Edge + Inward * FocusInsetPixels * DoorCineCmPerPx);
		Camera = ARMapCinema::SpawnViewCamera(P, Focus);
		if (Camera) PC->SetViewTargetWithBlend(Camera, PanSeconds, VTBlend_EaseInOut, 2.0f);
	}
	Phase = 0;
}

void AARMapDoorCinematic::Finish()
{
	if (UARMapRoomArtComponent* Art = FindArt()) Art->SetDoorOverride(Direction, -1.f);
	SetShake(0.f);
	if (Shake.IsValid())
		if (APlayerController* PC = UGameplayStatics::GetPlayerController(this, 0); PC && PC->PlayerCameraManager)
			PC->PlayerCameraManager->RemoveCameraModifier(Shake.Get());
	Shake.Reset();
	if (bLocked)
		if (AARPlayerCharacter* P = Player())
			if (APlayerController* PC = Cast<APlayerController>(P->GetController()))
			{
				if (PC->GetViewTarget() != P) PC->SetViewTarget(P);
				P->EnableInput(PC);
				PC->SetIgnoreMoveInput(false);
			}
	bLocked = false;
	if (IsValid(Camera)) Camera->Destroy();
	Camera = nullptr;
	OpenAlpha = 1.f;
	Phase = 4;
}

void AARMapDoorCinematic::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	UARMapRoomArtComponent* Art = FindArt();
	if (!Art || Phase == 4) return;
	if (Phase < 0)
	{
		if (Mode == EARMapDoorCinematicMode::Approach)
		{
			Art->SetDoorOverride(Direction, 0.f);                 // 다가가기 전까지 닫혀 있다
			const AARPlayerCharacter* P = Player();
			const AActor* Room = GetAttachParentActor();
			if (P && Room && Art->IsDoorConnected(Direction))
			{
				const FVector Local = Room->GetActorTransform().InverseTransformPosition(P->GetActorLocation());
				if (FVector::Dist2D(Local, Art->GetDoorEdgeLocal(Direction)) <= ApproachPixels * DoorCineCmPerPx) Begin();
			}
		}
		else
		{
			// 클리어 전 닫힌 문(그림 0)을 한 번 본 뒤, 기존 방 BP가 문을 열기 시작하면 시작한다(클리어 뒤 다시 들어온 방은 그대로 둔다).
			const int32 HostFrame = Art->GetHostDoorFrame(Direction);
			if (WaitStartedAt < 0.0) WaitStartedAt = Now();
			if (HostFrame == 0 && Art->IsDoorConnected(Direction)) bArmed = true;
			if (bArmed || Now() - WaitStartedAt < InitialHoldSeconds) Art->SetDoorOverride(Direction, 0.f);
			else if (!bReleasedWait) { Art->SetDoorOverride(Direction, -1.f); bReleasedWait = true; }   // 이미 클리어한 방
			if (bArmed && HostFrame > 0) Begin();
		}
		return;
	}
	const double T = Now() - StartedAt;
	const double OpenStart = Mode == EARMapDoorCinematicMode::Approach ? 0.0 : PanSeconds;
	const double OpenEnd = OpenStart + OpenSeconds;
	if (T >= OpenStart && !bSoundPlayed)
	{
		bSoundPlayed = true;
		if (OpenSound) UGameplayStatics::PlaySound2D(this, OpenSound);
	}
	OpenAlpha = float(DoorCineEaseInOut(DoorCineRamp(T, OpenStart, OpenEnd)));
	Art->SetDoorOverride(Direction, OpenAlpha >= 1.f ? 0.999f : OpenAlpha);
	// 흔들림: 여는 동안, 처음과 끝은 약하게
	const double Mid = DoorCineRamp(T, OpenStart, OpenStart + 0.25) * (1.0 - DoorCineRamp(T, OpenEnd - 0.35, OpenEnd));
	SetShake(float(ShakeCm * Mid));
	if (Mode == EARMapDoorCinematicMode::Approach)
	{
		Phase = 1;
		if (T >= OpenEnd) Finish();
		return;
	}
	Phase = T < OpenStart ? 0 : T < OpenEnd ? 1 : T < OpenEnd + HoldSeconds ? 2 : 3;
	if (Phase == 3 && !bReturning)
	{
		bReturning = true;
		Art->SetDoorOverride(Direction, 0.999f);
		if (AARPlayerCharacter* P = Player())
			if (APlayerController* PC = Cast<APlayerController>(P->GetController()))
				PC->SetViewTargetWithBlend(P, PanSeconds, VTBlend_EaseInOut, 2.0f);
	}
	if (T >= OpenEnd + HoldSeconds + PanSeconds) Finish();
}

void AARMapDoorCinematic::EndPlay(const EEndPlayReason::Type Reason)
{
	if (Phase >= 0 && Phase < 4) Finish();
	Super::EndPlay(Reason);
}
