#include "Relics/ARRelicPixelLayer.h"
#include "Relics/ARRelicVfx.h"

#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Camera/PlayerCameraManager.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "UObject/ConstructorHelpers.h"

namespace ARRelicPixel
{
	static const TCHAR* MaterialPath = TEXT("/Game/Game/Objects/Items/Relics/Presentation/PixelCanvas/M_RelicPixelLayer.M_RelicPixelLayer");
	/** 시야 밖 여백(px): 시야 끝에 걸친 효과가 잘리지 않게 */
	static constexpr int32 MarginPx = 24;
	static int32 TestPattern = 0;
	static FAutoConsoleVariableRef CVarTest(TEXT("ar.Relics.PixelTest"), TestPattern, TEXT("1이면 유물 픽셀 그림판 시험 무늬(방향·크기·도형)를 플레이어 둘레에 그린다"));
}

AARRelicPixelLayer::AARRelicPixelLayer()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork;
	Plane = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Plane"));
	SetRootComponent(Plane);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> PlaneMesh(TEXT("/Engine/BasicShapes/Plane.Plane"));
	if (PlaneMesh.Succeeded()) Plane->SetStaticMesh(PlaneMesh.Object);
	Plane->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Plane->SetCastShadow(false);
	Plane->SetGenerateOverlapEvents(false);
	Plane->bReceivesDecals = false;
	Plane->SetMobility(EComponentMobility::Movable);
}

void AARRelicPixelLayer::SetupLayer(EARRelicPixelLayerKind InLayer, double InZ)
{
	Layer = InLayer;
	LayerZ = InZ;
	// 반투명끼리의 순서를 카메라 거리 대신 고정한다: 화면을 덮는 판은 중심 거리 비교가 흔들려 무기·상태 그림과 앞뒤가 바뀐다.
	// 바닥층은 모든 반투명 그림 아래, 위층은 모든 반투명 그림 위(캐릭터 상태 층은 -3..5를 쓴다)
	Plane->SetTranslucentSortPriority(InLayer == EARRelicPixelLayerKind::Ground ? -100 : 100);
}

void AARRelicPixelLayer::BeginPlay()
{
	Super::BeginPlay();
	if (UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, ARRelicPixel::MaterialPath))
	{
		Material = UMaterialInstanceDynamic::Create(Base, this);
		Plane->SetMaterial(0, Material);
	}
	else
	{
		UE_LOG(LogTemp, Warning, TEXT("유물 픽셀 그림판 머티리얼이 없습니다: %s"), ARRelicPixel::MaterialPath);
	}
}

void AARRelicPixelLayer::EndPlay(const EEndPlayReason::Type Reason)
{
	OnPaint.Clear();
	Super::EndPlay(Reason);
}

FVector2D AARRelicPixelLayer::WorldToPixel(const FVector& World) const
{
	return FVector2D((World.Y - OriginY) / UnitsPerPixel, (OriginX - World.X) / UnitsPerPixel);
}

FVector AARRelicPixelLayer::PixelToWorld(const FVector2D& Pixel) const
{
	return FVector(OriginX - Pixel.Y * UnitsPerPixel, OriginY + Pixel.X * UnitsPerPixel, LayerZ);
}

bool AARRelicPixelLayer::UpdatePlacement()
{
	const APlayerController* PC = UGameplayStatics::GetPlayerController(this, 0);
	if (!PC || !PC->PlayerCameraManager) return false;
	const FMinimalViewInfo View = PC->PlayerCameraManager->GetCameraCacheView();
	const double ViewW = View.ProjectionMode == ECameraProjectionMode::Orthographic ? View.OrthoWidth : 1536.0;
	const double Aspect = View.AspectRatio > 0 ? View.AspectRatio : 16.0 / 9.0;
	const double ViewH = ViewW / Aspect;
	const int32 W = FMath::CeilToInt(ViewW / UnitsPerPixel) + ARRelicPixel::MarginPx * 2;
	const int32 H = FMath::CeilToInt(ViewH / UnitsPerPixel) + ARRelicPixel::MarginPx * 2;
	if (W != Buffer.Width || H != Buffer.Height) Buffer.Init(W, H);
	// 화면 위쪽 끝(+X)·왼쪽 끝(-Y)을 3.125cm 격자에 맞춘다
	// 유물 타격감 흔들림만큼 되돌려 그림판이 세상과 함께 흔들리게 한다(시연은 화면 전체를 옮김)
	FVector C = View.Location;
	if (const UARRelicVfxSubsystem* Vfx = GetWorld() ? GetWorld()->GetSubsystem<UARRelicVfxSubsystem>() : nullptr) C -= Vfx->GetShakeWorldOffset();
	OriginX = FMath::GridSnap(C.X + (H * UnitsPerPixel) / 2, UnitsPerPixel);
	OriginY = FMath::GridSnap(C.Y - (W * UnitsPerPixel) / 2, UnitsPerPixel);
	// 엔진 Plane은 100×100, 가운데 기준
	const FVector Center(OriginX - H * UnitsPerPixel / 2, OriginY + W * UnitsPerPixel / 2, LayerZ);
	SetActorLocationAndRotation(Center, FRotator(0, 90, 0));
	SetActorScale3D(FVector(W * UnitsPerPixel / 100.0, H * UnitsPerPixel / 100.0, 1.0));
	return true;
}

void AARRelicPixelLayer::EnsureTexture()
{
	if (Texture && Texture->GetSizeX() == Buffer.Width && Texture->GetSizeY() == Buffer.Height) return;
	// 층마다 고유 이름: 같은 이름으로 만들면 임시 패키지에서 앞 층의 텍스처를 덮어써 두 층이 한 텍스처를 쓰게 된다
	Texture = UTexture2D::CreateTransient(Buffer.Width, Buffer.Height, PF_B8G8R8A8,
		MakeUniqueObjectName(GetTransientPackage(), UTexture2D::StaticClass(), FName(Layer == EARRelicPixelLayerKind::Ground ? TEXT("RelicPixelGround") : TEXT("RelicPixelOver"))));
	Texture->Filter = TF_Nearest;
	Texture->SRGB = true;
	Texture->NeverStream = true;
	Texture->UpdateResource();
	if (Material) Material->SetTextureParameterValue(TEXT("Tex"), Texture);
}

void AARRelicPixelLayer::Upload()
{
	EnsureTexture();
	const int32 N = Buffer.Pixels.Num();
	UploadScratch.SetNumUninitialized(N);
	for (int32 I = 0; I < N; ++I) UploadScratch[I] = Buffer.GetStraight(I);
	// 렌더 스레드가 끝낼 때까지 살아 있도록 복사본을 넘긴다
	uint8* Data = (uint8*)FMemory::Malloc(N * sizeof(FColor));
	FMemory::Memcpy(Data, UploadScratch.GetData(), N * sizeof(FColor));
	FUpdateTextureRegion2D* Region = new FUpdateTextureRegion2D(0, 0, 0, 0, Buffer.Width, Buffer.Height);
	Texture->UpdateTextureRegions(0, 1, Region, Buffer.Width * sizeof(FColor), sizeof(FColor), Data,
		[](uint8* SrcData, const FUpdateTextureRegion2D* Regions) { FMemory::Free(SrcData); delete Regions; });
}

void AARRelicPixelLayer::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!UpdatePlacement()) return;
	Buffer.Clear();
	Buffer.Time = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	OnPaint.Broadcast(*this);
	Upload();
}

// ---------------------------------------------------------------- 서브시스템

bool UARRelicPixelSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return World && (World->WorldType == EWorldType::Game || World->WorldType == EWorldType::PIE);
}

TStatId UARRelicPixelSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UARRelicPixelSubsystem, STATGROUP_Tickables);
}

AARRelicPixelLayer* UARRelicPixelSubsystem::GetLayer(EARRelicPixelLayerKind Layer)
{
	TObjectPtr<AARRelicPixelLayer>& Slot = Layer == EARRelicPixelLayerKind::Ground ? GroundLayer : OverLayer;
	if (Slot && IsValid(Slot)) return Slot;
	UWorld* World = GetWorld();
	if (!World || !World->HasBegunPlay()) return nullptr;
	FActorSpawnParameters P; P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	P.ObjectFlags |= RF_Transient;
	AARRelicPixelLayer* New = World->SpawnActor<AARRelicPixelLayer>(AARRelicPixelLayer::StaticClass(), FTransform::Identity, P);
	if (!New) return nullptr;
	// 바닥층은 바닥 타일보다 위·캐릭터 몸(캡슐 중심 근처)보다 아래인 20cm, 위층은 모든 캐릭터 위인 400cm
	New->SetupLayer(Layer, Layer == EARRelicPixelLayerKind::Ground ? 20.0 : 400.0);
	Slot = New;
	return New;
}

void UARRelicPixelSubsystem::Tick(float DeltaTime)
{
	TestTime += DeltaTime;
	const bool bTest = ARRelicPixel::TestPattern != 0;
	if (bTest && !TestGroundHandle.IsValid())
	{
		if (AARRelicPixelLayer* G = GetLayer(EARRelicPixelLayerKind::Ground)) TestGroundHandle = G->OnPaint.AddUObject(this, &UARRelicPixelSubsystem::PaintTestPattern);
		if (AARRelicPixelLayer* O = GetLayer(EARRelicPixelLayerKind::Over)) TestOverHandle = O->OnPaint.AddUObject(this, &UARRelicPixelSubsystem::PaintTestPattern);
	}
	else if (!bTest && TestGroundHandle.IsValid())
	{
		if (GroundLayer) GroundLayer->OnPaint.Remove(TestGroundHandle);
		if (OverLayer) OverLayer->OnPaint.Remove(TestOverHandle);
		TestGroundHandle.Reset(); TestOverHandle.Reset();
	}
}

void UARRelicPixelSubsystem::PaintTestPattern(AARRelicPixelLayer& Layer)
{
	const APawn* Pawn = UGameplayStatics::GetPlayerPawn(this, 0);
	if (!Pawn) return;
	FARRelicPixelBuffer& B = Layer.GetBuffer();
	const FVector2D P = Layer.WorldToPixel(Pawn->GetActorLocation());
	using F = FARRelicPixelBuffer;
	if (Layer.GetLayer() == EARRelicPixelLayerKind::Ground)
	{
		// 크기: 플레이어 발밑 기준 1m(32px) 사각 테두리 — 바닥 타일 한 칸과 같아야 한다
		const FColor W = F::Hex(TEXT("#ffffff"));
		B.Rect(P.X - 16, P.Y - 16, 32, 1, W); B.Rect(P.X - 16, P.Y + 15, 32, 1, W); B.Rect(P.X - 16, P.Y - 16, 1, 32, W); B.Rect(P.X + 15, P.Y - 16, 1, 32, W);
		// 방향: 화면 오른쪽(+Y) 빨강, 화면 아래(-X) 파랑, 각 2m
		B.Rect(P.X + 48, P.Y - 4, 64, 8, F::Hex(TEXT("#e0302a")));
		B.Rect(P.X - 4, P.Y + 48, 8, 64, F::Hex(TEXT("#2a6ae0")));
		// 도형: 이어진 고리(시연 수호 말뚝 띠와 같은 값)
		B.SwordRing(P.X, P.Y + 8, 64, F::Hex(TEXT("#e8b55e")), .2, .4, 24, B.Time * .3);
		FColor Fire[3] = { F::Hex(TEXT("#b8401a")), F::Hex(TEXT("#ff8a2a")), F::Hex(TEXT("#ffd77a")) };
		for (int32 I = 0; I < 5; ++I) B.Flame(P.X - 40 + I * 20, P.Y - 50, 12, 4, Fire, I * 1.7);
	}
	else
	{
		FColor RelicGold[3] = { F::Hex(TEXT("#8a5a18")), F::Hex(TEXT("#e8b55e")), F::Hex(TEXT("#fff3c8")) };
		const double K = FMath::Fmod(TestTime, 1.2) / 1.2;
		B.RaysFrame(P.X + 70, P.Y - 40, 10, 26, RelicGold, K, .55, .3);
		FColor Blood[3] = { F::Hex(TEXT("#5a1010")), F::Hex(TEXT("#c0302a")), F::Hex(TEXT("#ff8a7a")) };
		B.ArcSlashFrame(P.X - 70, P.Y - 40, .6, 18, Blood, FMath::Fmod(TestTime, .8) / .8);
	}
}
