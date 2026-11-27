#include "Map/MapFacilityPresentation.h"
#include "Presentation/ARYSortComponent.h"
#include "Acquisition/ARFacilityServiceComponent.h"
#include "Acquisition/ARDialogueComponent.h"
#include "Acquisition/ARRunUIComponent.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SphereComponent.h"
#include "Components/ChildActorComponent.h"
#include "Components/WidgetComponent.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARInteractionComponent.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Foundation/Components/ARUIManagerComponent.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Kismet/GameplayStatics.h"
#include "Map/ARMapTravelNPC.h"
#include "Materials/MaterialInterface.h"
#include "Math/RotationMatrix.h"
#include "PaperFlipbookComponent.h"
#include "PaperSpriteComponent.h"
#include "TimerManager.h"

#if WITH_EDITOR
#include "Engine/Texture2D.h"
#include "PaperFlipbook.h"
#include "PaperSprite.h"
#include "TextureCompiler.h"
#endif

AMapFacilityNPC* AMapFacilityNPC::AttachPresentation(AActor* Room, uint8 RoomType, TSubclassOf<AMapFacilityNPC> ShopClass, TSubclassOf<AMapFacilityNPC> EvolutionClass, TSubclassOf<AMapFacilityNPC> ShrineClass)
{
	if (!IsValid(Room) || !Room->GetRootComponent()) return nullptr;
	const TSubclassOf<AMapFacilityNPC> Class = RoomType == 3 ? ShopClass : (RoomType == 7 ? EvolutionClass : (RoomType == 8 ? ShrineClass : nullptr));
	UChildActorComponent* Component = nullptr;
	TArray<UChildActorComponent*> Children;
	Room->GetComponents(Children);
	for (UChildActorComponent* Child : Children)
	{
		if (Child->GetFName() == TEXT("FacilityPresentation")) { Component = Child; break; }
	}
	if (!Class)
	{
		if (Component) Component->DestroyComponent();
		return nullptr;
	}
	if (!Component)
	{
		Component = NewObject<UChildActorComponent>(Room, TEXT("FacilityPresentation"));
		Component->SetupAttachment(Room->GetRootComponent());
		Component->SetRelativeLocation(FVector::ZeroVector);
		Component->SetChildActorClass(Class);
		Room->AddInstanceComponent(Component);
		Component->RegisterComponent();
	}
	else Component->SetChildActorClass(Class);
	return Cast<AMapFacilityNPC>(Component->GetChildActor());
}

AMapFacilityNPC::AMapFacilityNPC()
{
	Services=CreateDefaultSubobject<UARFacilityServiceComponent>(TEXT("FacilityServices"));
	Dialogue=CreateDefaultSubobject<UARDialogueComponent>(TEXT("FacilityDialogue"));
	Dialogue->DefaultLine=FText::FromString(TEXT("무엇을 도와드릴까요?"));
	PrimaryActorTick.bCanEverTick = true;
	YSortComponent->bUseSpriteFeet = false;
	YSortComponent->bUseCapsuleBottom = false;
	YSortComponent->bApplyToTargets = false;
	FootCollision = CreateDefaultSubobject<UBoxComponent>(TEXT("FootCollision"));
	FootCollision->SetupAttachment(RootComponent);
	FootCollision->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	FootCollision->SetCollisionObjectType(ECC_WorldDynamic);
	FootCollision->SetCollisionResponseToAllChannels(ECR_Ignore);
	FootCollision->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
	FootCollision->SetGenerateOverlapEvents(false);
	FootCollision->SetCanEverAffectNavigation(false);
	FootCollision->CanCharacterStepUpOn = ECB_No;
	BackSprite = CreateDefaultSubobject<UPaperSpriteComponent>(TEXT("FacilityBack"));
	NPCSprite = CreateDefaultSubobject<UPaperFlipbookComponent>(TEXT("NPCIdle"));
	FrontSprite = CreateDefaultSubobject<UPaperSpriteComponent>(TEXT("FacilityFront"));
	for (UPaperSpriteComponent* Sprite : {BackSprite.Get(), FrontSprite.Get()})
	{
		Sprite->SetupAttachment(RootComponent);
		Sprite->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Sprite->SetCastShadow(false);
		Sprite->SetCanEverAffectNavigation(false);
	}
	NPCSprite->SetupAttachment(RootComponent);
	NPCSprite->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	NPCSprite->SetCastShadow(false);
	NPCSprite->SetCanEverAffectNavigation(false);
	BackSprite->TranslucencySortPriority = 10;
	NPCSprite->TranslucencySortPriority = 11;
	FrontSprite->TranslucencySortPriority = 12;
	Prompt = CreateDefaultSubobject<UWidgetComponent>(TEXT("InteractionPrompt"));
	Prompt->SetupAttachment(RootComponent);
	Prompt->SetWidgetSpace(EWidgetSpace::Screen);
	Prompt->SetWidgetClass(UMapInteractionPromptWidget::StaticClass());
	Prompt->SetDrawSize(FVector2D(48, 48));
	Prompt->SetPivot(FVector2D(0.5f, 1.0f));
	Prompt->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Prompt->SetVisibility(false);
	ScreenClass = UMapFacilityWidget::StaticClass();
	InteractionPrompt = FText::FromString(TEXT("대화"));
	InteractionPriority = 5; // Match reward chests so distance decides when the two share a room.
}

void AMapFacilityNPC::BeginPlay()
{
#if WITH_EDITOR
	if (Idle)
	{
		TArray<UTexture*> PendingTextures;
		for (int32 Index = 0; Index < Idle->GetNumKeyFrames(); ++Index)
		{
			const UPaperSprite* Sprite = Idle->GetKeyFrameChecked(Index).Sprite;
			UTexture2D* Texture = Sprite ? Sprite->GetBakedTexture() : nullptr;
			if (Texture && Texture->IsCompiling()) PendingTextures.AddUnique(Texture);
		}
		if (!PendingTextures.IsEmpty()) FTextureCompilingManager::Get().FinishCompilation(PendingTextures);
	}
#endif
	Super::BeginPlay();
	BackSprite->SetSprite(PropsBack);
	FrontSprite->SetSprite(PropsFront);
	NPCSprite->SetFlipbook(Idle);
	NPCSprite->SetLooping(true);
	NPCSprite->Play();
	if (Idle && !IsA<AARMapTravelNPC>())
	{
		const double HalfWidth = Kind == EMapFacilityKind::Shrine ? 43.75 : 18.75;
		FootCollision->SetBoxExtent(FVector(HalfWidth, 9.375, 14.0));
		FootCollision->SetRelativeLocation(FVector(0, 0, 14.0));
		FootCollision->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		NPCSprite->SetMaterial(0, LoadObject<UMaterialInterface>(nullptr,
			TEXT("/Paper2D/MaskedUnlitSpriteMaterial.MaskedUnlitSpriteMaterial")));
	}
	Prompt->InitWidget();
	if (auto* Widget = Cast<UMapInteractionPromptWidget>(Prompt->GetUserWidgetObject())) Widget->SetFrames(PromptFrames);
	UpdateFacing(Cast<AARPlayerCharacter>(UGameplayStatics::GetPlayerCharacter(this, 0)));
}

void AMapFacilityNPC::UpdateFacing(const AARPlayerCharacter* Player)
{
	APlayerCameraManager* Camera = UGameplayStatics::GetPlayerCameraManager(this, 0);
	const FRotator Rotation = Camera ? Camera->GetCameraRotation() : FRotator(-90, 0, 0);
	const FVector Right = Rotation.RotateVector(FVector::YAxisVector);
	const FVector Up = Rotation.RotateVector(FVector::ZAxisVector);
	const FQuat SpriteRotation = FRotationMatrix::MakeFromXZ(Right, Up).ToQuat();
	const FVector Offset = (Right * PropsTopLeftPixels.X - Up * PropsTopLeftPixels.Y) * 3.125f;
	FVector SpriteLocation = GetActorLocation() + FVector(0, 0, 3);
	double NPCDepth = 0.0;
	Prompt->SetWorldLocation(GetActorLocation() + Up * PromptHeightPixels * 3.125f + FVector(0, 0, 5));
	if (FootCollision->GetCollisionEnabled() != ECollisionEnabled::NoCollision)
		FootCollision->SetWorldRotation(FRotationMatrix::MakeFromX(Right.GetSafeNormal2D()).Rotator());
	if (Player && Player->GetSprite())
	{
		// The masked player writes depth. Move only along the orthographic view axis to keep the NPC fixed on screen.
		// 0.8.0.3: Y 정렬 값(플레이어 그림 발 vs NPC 위치)으로 플레이어 그림 높이 기준 앞뒤. 같은 깊이로 겹치지 않게 최소 2cm 차이.
		// 포털(이동 NPC)도 포함. 소품(뒤·앞 그림)은 NPC 그림 기준 −1·+1로 함께 옮겨 기존 순서(뒤 < NPC < 앞)를 유지한다.
		const double SortDepth = YSortComponent ? YSortComponent->GetDepthOffset() : 0.0;
		NPCDepth = SortDepth > 0.0 ? FMath::Max(SortDepth, 2.0) : FMath::Min(SortDepth, -2.0);
		const FVector ViewForward = Rotation.Vector();
		const double PlayerDepthOffset = FVector::DotProduct(Player->GetSprite()->GetComponentLocation() - SpriteLocation, ViewForward);
		SpriteLocation += ViewForward * (PlayerDepthOffset - NPCDepth);
	}
	const FVector PropsDepth = SpriteLocation - (GetActorLocation() + FVector(0, 0, 3));
	BackSprite->SetWorldLocationAndRotation(GetActorLocation() + Offset + FVector(0, 0, 2) + PropsDepth, SpriteRotation);
	FrontSprite->SetWorldLocationAndRotation(GetActorLocation() + Offset + FVector(0, 0, 4) + PropsDepth, SpriteRotation);
	// 반투명 소품은 반투명끼리 우선순위가 먼저라, 플레이어 칼과도 층이 맞게 앞뒤에 따라 우선순위를 옮긴다(원래 10·11·12).
	const int32 Shift = YSortComponent ? YSortComponent->TranslucentLayerShift : 30;
	for (const TPair<UPrimitiveComponent*, int32>& Layer : {TPair<UPrimitiveComponent*, int32>(BackSprite, 10), TPair<UPrimitiveComponent*, int32>(NPCSprite, 11), TPair<UPrimitiveComponent*, int32>(FrontSprite, 12)})
		if (Layer.Key)
		{
			const int32 Wanted = UARYSortComponent::LayeredPriority(Layer.Value, NPCDepth, Shift);
			if (Layer.Key->TranslucencySortPriority != Wanted) Layer.Key->SetTranslucentSortPriority(Wanted);
		}
	NPCSprite->SetWorldLocationAndRotation(SpriteLocation, SpriteRotation);
}

void AMapFacilityNPC::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	AARPlayerCharacter* Player = Cast<AARPlayerCharacter>(UGameplayStatics::GetPlayerCharacter(this, 0));
	UpdateFacing(Player);
	const bool Show = IsValid(Player) && Player->GetInteractionComponent()
		&& Player->GetInteractionComponent()->GetCurrentCandidate() == this
		&& Player->GetUIManagerComponent() && !Player->GetUIManagerComponent()->IsScreenOpen();
	Prompt->SetVisibility(Show);
}

bool AMapFacilityNPC::IsPromptVisible() const { return Prompt && Prompt->IsVisible(); }

bool AMapFacilityNPC::CanInteract_Implementation(AARPlayerCharacter* Interactor, FText& FailureReason) const
{
	if (!bFacilityActive) return false;
	if (Interactor) if (auto* Run=Interactor->FindComponentByClass<UARRunUIComponent>(); Run && Run->bEnabled && !Services->IsReady()) return false;
	return Super::CanInteract_Implementation(Interactor, FailureReason) && Interactor->GetUIManagerComponent()
		&& !Interactor->GetUIManagerComponent()->IsScreenOpen() && !IsValid(ActiveUI);
}

FARRequestStatus AMapFacilityNPC::Interact_Implementation(AARPlayerCharacter* Interactor)
{
	FARRequestStatus Status;
	FText Failure;
	if (!CanInteract_Implementation(Interactor, Failure)) { Status.Result = EARRequestResult::Blocked; return Status; }
	if (auto* Run=Interactor->FindComponentByClass<UARRunUIComponent>(); Run && Run->bEnabled)
	{
		Status.Result=Run->OpenFacility(Services,static_cast<EARFacilityType>(Kind))?EARRequestResult::Success:EARRequestResult::Rejected;
		return Status;
	}
	if (Kind == EMapFacilityKind::Shrine) { Status.Result = EARRequestResult::Success; return Status; }
	APlayerController* Controller = Cast<APlayerController>(Interactor->GetController());
	if (!IsValid(Controller)) { Status.Result = EARRequestResult::InvalidOwner; return Status; }
	UARUIManagerComponent* UI = Interactor->GetUIManagerComponent();
	UGameViewportClient* Viewport = Controller->GetWorld() ? Controller->GetWorld()->GetGameViewport() : nullptr;
	const TOptional<EMouseCaptureMode> CaptureBefore = Viewport && Controller->IsLocalController()
		? TOptional<EMouseCaptureMode>(Viewport->GetMouseCaptureMode()) : TOptional<EMouseCaptureMode>();
	Status = UI->OpenScreen(Kind == EMapFacilityKind::Shop ? EARUIScreen::Shop : EARUIScreen::Custom, this);
	if (!Status.IsSuccess()) return Status;
	PreviousMouseCaptureMode = CaptureBefore;
	ObservedUI = UI;
	UI->OnScreenCloseRequested.AddDynamic(this, &AMapFacilityNPC::HandleScreenClosed);
	UI->OnScreenBackRequested.AddDynamic(this, &AMapFacilityNPC::HandleBack);
	ActiveUI = CreateWidget<UMapFacilityWidget>(Controller, ScreenClass);
	if (!IsValid(ActiveUI))
	{
		ClosePresentation();
		Status.Result = EARRequestResult::InvalidDefinition;
		return Status;
	}
	ActiveUI->Configure(this, Kind, UIImages);
	if (const UARLoadoutComponent* Loadout = Interactor->GetLoadoutComponent())
	{
		TArray<FMapFacilityItemView> OwnedViews;
		FMapFacilityItemView Weapon;
		for (const FARLoadoutItemSnapshot& Item : Loadout->GetLoadoutInventory())
		{
			if (!Item.Definition) continue;
			FMapFacilityItemView View;
			View.Key = FName(*Item.InstanceId.ToString());
			View.Icon = Item.Definition->Icon.LoadSynchronous();
			View.Name = Item.Definition->DisplayName;
			View.Description = Item.Definition->GetCombinedDescription();
			FString Skills;
			for (const FARSkillDefinition& Skill : Item.Definition->SkillDefinitions)
			{
				if (Skill.SkillDescription.IsEmpty()) continue;
				if (!Skills.IsEmpty()) Skills += TEXT("\n\n");
				Skills += Skill.SkillDescription.ToString();
			}
			View.SkillDescription = FText::FromString(Skills);
			if (Item.Kind == EARLoadoutItemKind::Weapon) Weapon = View;
			else OwnedViews.Add(View);
		}
		if (Kind == EMapFacilityKind::Shop) ActiveUI->SetShopPresentation({}, OwnedViews, FText::FromString(TEXT("—")));
		else ActiveUI->SetEvolutionPresentation(Weapon, FMapFacilityItemView());
	}
	ActiveUI->AddToViewport(100);
	ActiveUI->SetKeyboardFocus();
	Prompt->SetVisibility(false);
	bWasPaused = UGameplayStatics::IsGamePaused(this);
	bOwnsPause = true;
	UGameplayStatics::SetGamePaused(this, true);
	OnPresentationOpened(ActiveUI);
	return Status;
}

void AMapFacilityNPC::ClosePresentation()
{
	UMapFacilityWidget* Closing = ActiveUI;
	ActiveUI = nullptr;
	UARUIManagerComponent* ClosingUI = ObservedUI.Get();
	const TOptional<EMouseCaptureMode> RestoreMode = PreviousMouseCaptureMode;
	PreviousMouseCaptureMode.Reset();
	const bool bRestoreCapture = ClosingUI && RestoreMode.IsSet()
		&& (!ClosingUI->IsScreenOpen() || ClosingUI->GetCurrentContext() == this);
	AARPlayerCharacter* Player = ClosingUI ? Cast<AARPlayerCharacter>(ClosingUI->GetOwner()) : nullptr;
	APlayerController* Controller = Player ? Cast<APlayerController>(Player->GetController()) : nullptr;
	UWorld* World = GetWorld();
	UGameViewportClient* Viewport = World ? World->GetGameViewport() : nullptr;
	if (ObservedUI.IsValid())
	{
		UARUIManagerComponent* UI = ObservedUI.Get();
		UI->OnScreenCloseRequested.RemoveDynamic(this, &AMapFacilityNPC::HandleScreenClosed);
		UI->OnScreenBackRequested.RemoveDynamic(this, &AMapFacilityNPC::HandleBack);
		if (UI->GetCurrentContext() == this) UI->CloseCurrentScreen();
	}
	ObservedUI.Reset();
	if (IsValid(Closing)) Closing->RemoveFromParent();
	if (bOwnsPause && GetWorld() && !GetWorld()->bIsTearingDown) UGameplayStatics::SetGamePaused(this, bWasPaused);
	bOwnsPause = false;
	if (bRestoreCapture && IsValid(Controller) && Controller->IsLocalController() && IsValid(Viewport) && World && !World->bIsTearingDown)
	{
		// CloseCurrentScreen applies its game input mode after broadcasting close.
		// Restore on the next tick so both direct and external close paths are covered.
		const TWeakObjectPtr<UARUIManagerComponent> WeakUI(ClosingUI);
		const TWeakObjectPtr<APlayerController> WeakController(Controller);
		const TWeakObjectPtr<UGameViewportClient> WeakViewport(Viewport);
		const EMouseCaptureMode Mode = RestoreMode.GetValue();
		World->GetTimerManager().SetTimerForNextTick(FTimerDelegate::CreateLambda([WeakUI,WeakController,WeakViewport,Mode]()
		{
			const auto* UI = WeakUI.Get();
			const auto* PC = WeakController.Get();
			auto* TargetViewport = WeakViewport.Get();
			if (!IsValid(UI) || UI->IsScreenOpen() || !IsValid(PC) || !PC->IsLocalController()
				|| PC->GetPawn() != UI->GetOwner() || !IsValid(TargetViewport)) return;
			const UWorld* CurrentWorld = PC->GetWorld();
			if (!CurrentWorld || CurrentWorld->bIsTearingDown || CurrentWorld->GetGameViewport() != TargetViewport) return;
			// Another system may have deliberately changed capture after the UI closed.
			if (TargetViewport->GetMouseCaptureMode() != EMouseCaptureMode::CapturePermanently) return;
			TargetViewport->SetMouseCaptureMode(Mode);
		}));
	}
}

void AMapFacilityNPC::HandleScreenClosed(EARUIScreen Screen) { ClosePresentation(); }
void AMapFacilityNPC::HandleBack(EARUIScreen Screen) { if (ActiveUI) ActiveUI->RequestClose(); }

void AMapFacilityNPC::EndPlay(const EEndPlayReason::Type Reason)
{
	if (Services) Services->SetServiceActive(false);
	ClosePresentation();
	Super::EndPlay(Reason);
}
bool AMapFacilityNPC::CaptureMapActorState_Implementation(UObject* Outer,UARMapActorState*& State) { return Services && Services->Capture(Outer,State); }
bool AMapFacilityNPC::RestoreMapActorState_Implementation(UARMapActorState* State) { return Services && Services->Restore(State); }
void AMapFacilityNPC::SetMapActorActive_Implementation(bool V)
{
	bFacilityActive=V; if (Services) Services->SetServiceActive(V); SetActorHiddenInGame(!V); SetActorEnableCollision(V);
	if (!V) { ClosePresentation(); Prompt->SetVisibility(false); }
}
void AMapFacilityNPC::BeginMapCleanup_Implementation(FName) { SetMapActorActive_Implementation(false); }
