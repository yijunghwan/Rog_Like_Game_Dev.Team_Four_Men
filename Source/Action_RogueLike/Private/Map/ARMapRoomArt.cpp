#include "Map/ARMapRoomArt.h"
#include "ARMapLegacyBridge.h"
#include "PaperSprite.h"
#include "PaperFlipbook.h"
#include "PaperSpriteComponent.h"
#include "PaperFlipbookComponent.h"
#include "PaperTileMap.h"
#include "PaperTileMapComponent.h"
#include "Components/BoxComponent.h"
#include "Components/ChildActorComponent.h"
#include "Presentation/ARYSortComponent.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "PhysicsEngine/BodySetup.h"
#include "Materials/MaterialInterface.h"

namespace
{
constexpr double CmPerPx = 100.0 / 32.0;
const FRotator RoomArtSpriteRotation(0.0, 90.0, -90.0);         // 플레이어 그림과 같다: 그림 오른쪽 = 월드 +Y, 그림 위 = 월드 +X
const TCHAR* DirectionNames[4] = { TEXT("Up"), TEXT("Down"), TEXT("Left"), TEXT("Right") };
const TCHAR* ConnectedNames[4] = { TEXT("ConnectedUp"), TEXT("ConnectedDown"), TEXT("ConnectedLeft"), TEXT("ConnectedRight") };
constexpr int32 NoDirection = 4;

bool ReadBool(const UObject* Object, FName Name)
{
	const auto* P = Object ? FindFProperty<FBoolProperty>(Object->GetClass(), Name) : nullptr;
	return P && P->GetPropertyValue_InContainer(Object);
}
int32 ReadInt(const UObject* Object, FName Name, int32 Default)
{
	FProperty* P = Object ? FindFProperty<FProperty>(Object->GetClass(), Name) : nullptr;
	if (const auto* Enum = CastField<FEnumProperty>(P))
		return int32(Enum->GetUnderlyingProperty()->GetSignedIntPropertyValue(Enum->ContainerPtrToValuePtr<void>(Object)));
	if (const auto* Number = CastField<FNumericProperty>(P))
		return Number->IsInteger() ? int32(Number->GetSignedIntPropertyValue(Number->ContainerPtrToValuePtr<void>(Object)))
			: FMath::RoundToInt(Number->GetFloatingPointPropertyValue(Number->ContainerPtrToValuePtr<void>(Object)));
	return Default;
}
template<class T> T* Legacy(AActor* Owner, const FString& Name) { return Cast<T>(ARMapLegacy::Object(Owner, FName(*Name))); }

template<class T> T* NewPart(AActor* Owner, const TCHAR* Name, TFunctionRef<void(T*)> Configure)
{
	T* Part = NewObject<T>(Owner, MakeUniqueObjectName(Owner, T::StaticClass(), FName(Name)));
	Part->SetupAttachment(Owner->GetRootComponent());
	Configure(Part);
	Owner->AddInstanceComponent(Part);
	Part->RegisterComponent();
	return Part;
}
}

AARMapRoomArtBody::AARMapRoomArtBody()
{
	PrimaryActorTick.bCanEverTick = false;
	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;
	Sprite = CreateDefaultSubobject<UPaperSpriteComponent>(TEXT("Sprite"));
	Sprite->SetupAttachment(Root);
	Sprite->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Sprite->SetCanEverAffectNavigation(false);
	Sprite->SetCastShadow(false);
	Sprite->SetGenerateOverlapEvents(false);
	Flipbook = CreateDefaultSubobject<UPaperFlipbookComponent>(TEXT("Flipbook"));
	Flipbook->SetupAttachment(Root);
	Flipbook->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Flipbook->SetCanEverAffectNavigation(false);
	Flipbook->SetCastShadow(false);
	Flipbook->SetGenerateOverlapEvents(false);
	Flipbook->SetLooping(true);
	YSort = CreateDefaultSubobject<UARYSortComponent>(TEXT("YSort"));
	YSort->bUseSpriteFeet = false;                       // 기준 = 액터 위치(앞 모서리)
	YSort->bUseCapsuleBottom = false;
	SetActorEnableCollision(false);
}

UARMapRoomArtComponent::UARMapRoomArtComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
}

FVector UARMapRoomArtComponent::PixelToLocal(double X, double Y, double Z) const
{
	const double GX = X - Art->GameOffset.X, GY = Y - Art->GameOffset.Y;
	return FVector(Art->GameCells.Y * 50.0 - GY * CmPerPx, GX * CmPerPx - Art->GameCells.X * 50.0, Z);
}

bool UARMapRoomArtComponent::Setup(UARMapRoomArt* InArt, FARMapFailure& Failure)
{
	AActor* Owner = GetOwner();
	Art = InArt;
	auto Fail = [&](const TCHAR* Message) { Failure = FARMapFailure::Make(TEXT("RoomArtFailed"), Message, Art ? Art->GetFName() : NAME_None); return false; };
	if (!Art || !Art->Base || Art->GameCells.X < 5 || Art->GameCells.Y < 5) return Fail(TEXT("방 그림 자료가 비어 있거나 크기가 올바르지 않습니다."));
	const int32 GC = Art->GameCells.X, GR = Art->GameCells.Y;

	// 1) 호스트 크기·문 위치: 기존 BP 함수로 그림 크기에 맞춘다. 동·서문 그림 구멍은 5칸(위 2칸 벽 앞면, 아래 3칸 바닥, 2026-12-06 승인)이라
	//    걷는 3칸이 방 세로 가운데(GR/2)로 기존 호스트 문 위치와 같다. 옮기는 칸 수는 0.
	if (Art->bResizeHost)
	{
		ARMapLegacy::FCall Size(Owner, TEXT("ApplyWideRoomSize"));
		if (!Size.Value(TEXT("Width"), int32(GR)) || !Size.Value(TEXT("Height"), int32(GC)) || !Size.Invoke())
			return Fail(TEXT("기존 방 BP의 크기 함수 계약이 다릅니다."));
		ARMapLegacy::FCall Entrances(Owner, TEXT("ConfigureRoomEntrances"));
		if (!Entrances.Invoke()) return Fail(TEXT("기존 방 BP의 문 위치 함수가 없습니다."));
	}
	SideShiftCells = 0;
	const FVector SideShift(100.0 * SideShiftCells, 0, 0);
	for (const TCHAR* Name : { TEXT("Door_Up"), TEXT("Door_Down"), TEXT("Spawn_Up"), TEXT("Spawn_Down"), TEXT("DoorBlocker_Up"), TEXT("DoorBlocker_Down") })
		if (auto* Part = Legacy<USceneComponent>(Owner, Name)) Part->AddRelativeLocation(SideShift);
	// 방 이동 트리거: 문 세 칸 폭, 안쪽 면 = 방 끝(2026-12-06 "방 끝에 닿으면 넘어가게").
	PlaceDoorTriggers();
	for (const TCHAR* Name : { TEXT("StageExitTrigger"), TEXT("StageExitBlocker") })
		StageExitShifts.Add({ Legacy<USceneComponent>(Owner, Name) });

	// 2) 바탕·문·불꽃·바깥 검은 칸.
	auto Sprite = [&](UPaperSprite* Image, double X, double Y, double Z, const TCHAR* Name)
	{
		return NewPart<UPaperSpriteComponent>(Owner, Name, [&](UPaperSpriteComponent* Part)
		{
			Part->SetSprite(Image);
			Part->SetRelativeLocationAndRotation(PixelToLocal(X, Y, Z), RoomArtSpriteRotation);
			Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Part->SetCanEverAffectNavigation(false);
			Part->SetCastShadow(false);
			Part->SetGenerateOverlapEvents(false);
		});
	};
	Sprite(Art->Base, 0, 0, 0.6, TEXT("ArtBase"));
	DoorSprites.Init(nullptr, 4); ShownFrames.Init(-2, 4); DoorBlockers.Init(nullptr, 4);
	for (int32 D = 0; D < 4 && D < Art->Doors.Num(); ++D)
	{
		const auto& Door = Art->Doors[D];
		if (Door.Frames.Num() != 8 || Door.Frames.Contains(nullptr)) return Fail(TEXT("문 그림은 8장이어야 합니다."));
		DoorSprites[D] = Sprite(Door.Frames[0], Door.PixelMin.X, Door.PixelMin.Y, 0.7, TEXT("ArtDoor"));
		DoorSprites[D]->SetVisibility(false);
	}
	DoorOverride.Init(-1.f, 4);
	FlameParts.Reset(); FlameLightParts.Reset(); FlameLitAt.Reset();
	if (Art->Flame)
		for (int32 I = 0; I < Art->Flames.Num(); ++I)
		{
			const FIntPoint At = Art->Flames[I];
			UPaperFlipbookComponent* Flame = NewPart<UPaperFlipbookComponent>(Owner, TEXT("ArtFlame"), [&](UPaperFlipbookComponent* Part)
			{
				Part->SetFlipbook(Art->Flame);
				Part->SetRelativeLocationAndRotation(PixelToLocal(At.X, At.Y, 0.8), RoomArtSpriteRotation);
				Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				Part->SetCanEverAffectNavigation(false);
				Part->SetCastShadow(false);
				Part->SetLooping(true);
			});
			Flame->Play();
			FlameParts.Add(Flame);
			FlameLitAt.Add(Art->bLightFlamesOnApproach ? -1.0 : 0.0);
			UPaperSpriteComponent* Light = nullptr;
			if (Art->bLightFlamesOnApproach && Art->FlameLights.IsValidIndex(I) && Art->FlameLights[I].Sprite)
			{
				// 빛 그림: 바탕(0.6)과 문(0.7) 사이, 반투명으로 서서히 나타난다.
				Light = Sprite(Art->FlameLights[I].Sprite, Art->FlameLights[I].PixelMin.X, Art->FlameLights[I].PixelMin.Y, 0.65, TEXT("ArtFlameLight"));
				Light->SetMaterial(0, LoadObject<UMaterialInterface>(nullptr, TEXT("/Paper2D/TranslucentUnlitSpriteMaterial.TranslucentUnlitSpriteMaterial")));
				Light->SetSpriteColor(FLinearColor(1, 1, 1, 0));
				Light->SetVisibility(false);
			}
			FlameLightParts.Add(Light);
			if (Art->bLightFlamesOnApproach) Flame->SetVisibility(false);
		}
	if (Art->Black)
	{
		const double W = GC * 32 + 2 * Art->GameOffset.X, H = GR * 32 + Art->GameOffset.Y + 32, M = 1600.0;
		const FVector TL = PixelToLocal(0, 0, 50.0), BR = PixelToLocal(W, H, 50.0);
		// (위 X, 왼쪽 Y, 높이 cm, 너비 cm)
		const double Rects[4][4] = { { TL.X + M, TL.Y - M, M, BR.Y - TL.Y + 2 * M }, { BR.X, TL.Y - M, M, BR.Y - TL.Y + 2 * M },
			{ TL.X, TL.Y - M, TL.X - BR.X, M }, { TL.X, BR.Y, TL.X - BR.X, M } };
		for (const auto& R : Rects)
			NewPart<UPaperSpriteComponent>(Owner, TEXT("ArtExterior"), [&](UPaperSpriteComponent* Part)
			{
				Part->SetSprite(Art->Black);
				Part->SetRelativeLocationAndRotation(FVector(R[0], R[1], 50.0), RoomArtSpriteRotation);
				Part->SetRelativeScale3D(FVector(R[3] / 100.0, 1.0, R[2] / 100.0));
				Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				Part->SetCanEverAffectNavigation(false);
				Part->SetCastShadow(false);
			});
	}

	// 3) 충돌: 외벽(문 칸 제외)·문 막이·방 안 사각형. 기존 타일 충돌은 끈다(문이 3칸이고 동·서문이 한 칸 위라서).
	if (Art->bOwnCollision)
	{
		auto* Tiles = Owner->FindComponentByClass<UPaperTileMapComponent>();
		auto* HostBlocker = Legacy<UBoxComponent>(Owner, TEXT("DoorBlocker_Up"));
		if (!Tiles || !HostBlocker) return Fail(TEXT("기존 방의 타일맵·문 막이를 찾을 수 없습니다."));
		// 충돌 종류·채널 응답은 기존 부품을 그대로 복사한다(프로필 이름이 Custom이면 이름만으로는 복사되지 않는다).
		// 높이는 캐릭터 몸통을 넉넉히 덮게 한다(타일맵 두께는 화면 기준이라 높이가 낮다).
		constexpr double WallHalf = 300.0, DoorHalf = 300.0;
		// 시설방: 기존 타일맵 충돌(시설 소품) 중 중심이 복사 범위 안에 있는 것을 같은 크기 상자로 복사한 뒤 타일맵 충돌을 끈다.
		if (!Art->HostWindows.IsEmpty())
		{
			const UBodySetup* Body = Tiles->GetBodySetup();
			if (!Body) return Fail(TEXT("기존 시설 충돌(타일맵 몸체)을 읽을 수 없습니다."));
			const FTransform ToHost = Tiles->GetComponentTransform() * Owner->GetActorTransform().Inverse();
			TArray<FBox> Windows;
			for (const auto& R : Art->HostWindows)
			{
				const FVector A = PixelToLocal(Art->GameOffset.X + R.Min.X, Art->GameOffset.Y + R.Min.Y, -1000.0);
				const FVector B = PixelToLocal(Art->GameOffset.X + R.Min.X + R.Size.X, Art->GameOffset.Y + R.Min.Y + R.Size.Y, 1000.0);
				Windows.Add(FBox(A.ComponentMin(B), A.ComponentMax(B)));
			}
			auto Copy = [&](const FBox& LocalBox, const FTransform& ElemToComponent)
			{
				FBox Host(ForceInit);
				for (int32 I = 0; I < 8; ++I)
				{
					const FVector Corner((I & 1) ? LocalBox.Max.X : LocalBox.Min.X, (I & 2) ? LocalBox.Max.Y : LocalBox.Min.Y, (I & 4) ? LocalBox.Max.Z : LocalBox.Min.Z);
					Host += ToHost.TransformPosition(ElemToComponent.TransformPosition(Corner));
				}
				const FVector Center = Host.GetCenter();
				if (!Windows.ContainsByPredicate([&](const FBox& W) { return W.IsInsideXY(Center); })) return;
				NewPart<UBoxComponent>(Owner, TEXT("ArtHostBlock"), [&](UBoxComponent* Part)
				{
					Part->SetCanEverAffectNavigation(true);
					Part->bDynamicObstacle = false;
					Part->SetBoxExtent(FVector(Host.GetExtent().X, Host.GetExtent().Y, WallHalf), false);
					Part->SetRelativeLocation(FVector(Center.X, Center.Y, 0.0));
					Part->SetCollisionProfileName(Tiles->GetCollisionProfileName());
					Part->SetCollisionObjectType(Tiles->GetCollisionObjectType());
					Part->SetCollisionResponseToChannels(Tiles->GetCollisionResponseToChannels());
					Part->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
					Part->SetHiddenInGame(true);
					Part->SetGenerateOverlapEvents(false);
				});
				++HostBlockCount;
			};
			for (const FKBoxElem& E : Body->AggGeom.BoxElems)
				Copy(FBox(-FVector(E.X, E.Y, E.Z) * 0.5, FVector(E.X, E.Y, E.Z) * 0.5), E.GetTransform());
			for (const FKConvexElem& E : Body->AggGeom.ConvexElems)
				Copy(E.ElemBox, E.GetTransform());
		}
		Tiles->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		auto Box = [&](int32 X, int32 Y, int32 W, int32 H, const UPrimitiveComponent* Source, double ZHalf, bool bNavigation, const TCHAR* Name)
		{
			return NewPart<UBoxComponent>(Owner, Name, [&](UBoxComponent* Part)
			{
				Part->SetCanEverAffectNavigation(bNavigation);
				Part->bDynamicObstacle = false;
				Part->SetBoxExtent(FVector(H * CmPerPx * 0.5, W * CmPerPx * 0.5, ZHalf), false);
				Part->SetRelativeLocation(PixelToLocal(Art->GameOffset.X + X + W * 0.5, Art->GameOffset.Y + Y + H * 0.5, 0.0));
				Part->SetCollisionProfileName(Source->GetCollisionProfileName());
				Part->SetCollisionObjectType(Source->GetCollisionObjectType());
				Part->SetCollisionResponseToChannels(Source->GetCollisionResponseToChannels());
				Part->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
				Part->SetHiddenInGame(true);
				Part->SetGenerateOverlapEvents(false);
			});
		};
		const int32 Mid = GC / 2, Side = GR / 2;          // 동·서문 걷는 3칸 = 바닥 3칸(구멍 아래쪽)
		TArray<TArray<FIntPoint>> DoorCells; DoorCells.SetNum(4);
		for (int32 I = -1; I <= 1; ++I)
		{
			DoorCells[0].Add({ 0, Side + I }); DoorCells[1].Add({ GC - 1, Side + I });
			DoorCells[2].Add({ Mid + I, GR - 1 }); DoorCells[3].Add({ Mid + I, 0 });
		}
		auto IsDoor = [&](int32 C, int32 R) { for (const auto& Cells : DoorCells) if (Cells.Contains(FIntPoint(C, R))) return true; return false; };
		auto Runs = [&](bool bRow, int32 Fixed, int32 From, int32 To)
		{
			int32 Start = -1;
			for (int32 I = From; I <= To + 1; ++I)
			{
				const bool Wall = I <= To && !(bRow ? IsDoor(I, Fixed) : IsDoor(Fixed, I));
				if (Wall && Start < 0) Start = I;
				if (!Wall && Start >= 0)
				{
					if (bRow) Box(Start * 32, Fixed * 32, (I - Start) * 32, 32, Tiles, WallHalf, true, TEXT("ArtWall"));
					else Box(Fixed * 32, Start * 32, 32, (I - Start) * 32, Tiles, WallHalf, true, TEXT("ArtWall"));
					Start = -1;
				}
			}
		};
		Runs(true, 0, 0, GC - 1); Runs(true, GR - 1, 0, GC - 1);
		Runs(false, 0, 1, GR - 2); Runs(false, GC - 1, 1, GR - 2);
		for (int32 D = 0; D < 4; ++D)
		{
			const FIntPoint A = DoorCells[D][0], B = DoorCells[D][2];
			DoorBlockers[D] = Box(A.X * 32, A.Y * 32, (B.X - A.X + 1) * 32, (B.Y - A.Y + 1) * 32, HostBlocker, DoorHalf, false, TEXT("ArtDoorBlocker"));
		}
		// 문 바깥 막이: 방 끝에서 6px 바깥에 늘 켜 둔다. 트리거(안쪽 면 = 방 끝)는 닿게 두고, 이동이 거절돼도 방 밖 검은 칸으로 나가지 않는다.
		constexpr int32 Gap = 6;
		Box(-32 - Gap, (Side - 2) * 32, 32, 5 * 32, HostBlocker, DoorHalf, false, TEXT("ArtDoorBackstop"));
		Box(GC * 32 + Gap, (Side - 2) * 32, 32, 5 * 32, HostBlocker, DoorHalf, false, TEXT("ArtDoorBackstop"));
		Box((Mid - 2) * 32, GR * 32 + Gap, 5 * 32, 32, HostBlocker, DoorHalf, false, TEXT("ArtDoorBackstop"));
		Box((Mid - 2) * 32, -32 - Gap, 5 * 32, 32, HostBlocker, DoorHalf, false, TEXT("ArtDoorBackstop"));
		for (const auto& R : Art->Blocks)
			if (R.Size.X > 0 && R.Size.Y > 0)
				if (UBoxComponent* Part = Box(R.Min.X, R.Min.Y, R.Size.X, R.Size.Y, Tiles, WallHalf, true, R.bLow ? TEXT("ArtLowBlock") : TEXT("ArtBlock")); Part && R.bLow)
				{
					// 낮은 장애물: 이동만 막는다. 공격 추적(BP 오브젝트 추적 WorldStatic·WorldDynamic·Pawn·AREnemy·ARWorldObstacle,
					// 적 투사체 구체 WorldDynamic)은 이 종류를 찾지도, 막히지도 않는다.
					Part->SetCollisionObjectType(ECC_PhysicsBody);
					Part->SetCollisionResponseToAllChannels(ECR_Ignore);
					Part->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
				}
	}

	// 4) 몸 그림: 앞 모서리를 액터 위치로 두고 Y 정렬.
	for (const auto& Body : Art->Bodies)
	{
		if (!Body.Sprite && !Body.Flipbook) continue;
		const FTransform At(Owner->GetActorTransform().TransformPosition(PixelToLocal(Body.PixelMin.X, Body.FrontY, 0.0)));
		auto* Actor = GetWorld()->SpawnActorDeferred<AARMapRoomArtBody>(AARMapRoomArtBody::StaticClass(), At, Owner, nullptr,
			ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
		if (!Actor) return Fail(TEXT("몸 그림 생성에 실패했습니다."));
		const FVector Offset((Body.FrontY - Body.PixelMin.Y) * CmPerPx, 0.0, 0.0);
		if (Body.Flipbook)
		{
			Actor->Sprite->SetVisibility(false);
			Actor->Flipbook->SetFlipbook(Body.Flipbook);
			Actor->Flipbook->SetRelativeLocationAndRotation(Offset, RoomArtSpriteRotation);
		}
		else
		{
			Actor->Flipbook->SetVisibility(false);
			Actor->Sprite->SetSprite(Body.Sprite);
			Actor->Sprite->SetRelativeLocationAndRotation(Offset, RoomArtSpriteRotation);
		}
		UGameplayStatics::FinishSpawningActor(Actor, At);
		if (Body.Flipbook) Actor->Flipbook->PlayFromStart();
		Actor->AttachToActor(Owner, FAttachmentTransformRules::KeepWorldTransform);
		Bodies.Add(Actor);
	}
	// 5) 놓을 액터(엔딩 성배 등): 몸 그림과 같이 방에 붙이고, 방을 숨기거나 지울 때 함께 숨기고 지운다.
	for (const auto& Spot : Art->Actors)
	{
		if (!Spot.ActorClass) continue;
		FActorSpawnParameters Params;
		Params.Owner = Owner;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		const FVector At = Owner->GetActorTransform().TransformPosition(PixelToLocal(Spot.Pixel.X, Spot.Pixel.Y, 0.0));
		AActor* Actor = GetWorld()->SpawnActor<AActor>(Spot.ActorClass, At, FRotator::ZeroRotator, Params);
		if (!Actor) return Fail(TEXT("방 그림 액터 생성에 실패했습니다."));
		Actor->AttachToActor(Owner, FAttachmentTransformRules::KeepWorldTransform);
		Bodies.Add(Actor);
	}
	UpdateDoors();
	HideLegacy();
	return true;
}

bool UARMapRoomArtComponent::Connected(int32 D) const
{
	const AActor* Owner = GetOwner();
	return ReadBool(Owner, ConnectedNames[D]) || ReadInt(Owner, TEXT("StageExitDirection"), NoDirection) == D;
}
int32 UARMapRoomArtComponent::Frame(int32 D) const
{
	const AActor* Owner = GetOwner();
	return ReadInt(Owner, ReadInt(Owner, TEXT("StageExitDirection"), NoDirection) == D ? TEXT("StageExitAnimationFrame") : TEXT("DoorAnimationFrame"), 0);
}
bool UARMapRoomArtComponent::HostBlocked(int32 D) const
{
	AActor* Owner = GetOwner();
	const bool Exit = ReadInt(Owner, TEXT("StageExitDirection"), NoDirection) == D;
	const auto* Box = Legacy<UBoxComponent>(Owner, Exit ? FString(TEXT("StageExitBlocker")) : FString(TEXT("DoorBlocker_")) + DirectionNames[D]);
	return Box && Box->GetCollisionEnabled() != ECollisionEnabled::NoCollision;
}

void UARMapRoomArtComponent::SetBossDoors(UARMapBossDoorArt* InBossArt, int32 InMask)
{
	AActor* Owner = GetOwner();
	BossArt = InBossArt;
	BossDoorSprites.Init(nullptr, 4);
	if (!Art || !BossArt || !Owner) return;
	for (int32 D = 0; D < 4; ++D)
	{
		if (!(InMask & (1 << D)) || !Art->Doors.IsValidIndex(D) || !BossArt->Doors.IsValidIndex(D)) continue;
		const auto& Door = BossArt->Doors[D];
		if (Door.Frames.Num() != 8 || Door.Frames.Contains(nullptr)) continue;
		const FIntPoint At = Art->Doors[D].PixelMin + Door.PixelMin;
		BossDoorSprites[D] = NewPart<UPaperSpriteComponent>(Owner, TEXT("ArtBossDoor"), [&](UPaperSpriteComponent* Part)
		{
			Part->SetSprite(Door.Frames[0]);
			Part->SetRelativeLocationAndRotation(PixelToLocal(At.X, At.Y, 0.72), RoomArtSpriteRotation);     // 일반 문(0.7) 자리 위
			Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Part->SetCanEverAffectNavigation(false);
			Part->SetCastShadow(false);
			Part->SetGenerateOverlapEvents(false);
		});
		BossDoorSprites[D]->SetVisibility(false);
		if (DoorSprites.IsValidIndex(D) && DoorSprites[D]) DoorSprites[D]->SetVisibility(false);
	}
	ShownFrames.Init(-2, 4);
	UpdateDoors();
}

bool UARMapRoomArtComponent::IsDoorSpriteVisible(int32 D) const
{
	const UPaperSpriteComponent* Part = IsBossDoor(D) ? BossDoorSprites[D].Get() : (DoorSprites.IsValidIndex(D) ? DoorSprites[D].Get() : nullptr);
	return Part && Part->IsVisible();
}

void UARMapRoomArtComponent::UpdateDoors()
{
	if (!Art) return;
	for (int32 D = 0; D < 4; ++D)
	{
		const bool bConnected = Connected(D);
		const float Override = DoorOverride.IsValidIndex(D) ? DoorOverride[D] : -1.f;
		const bool bBoss = IsBossDoor(D);
		UPaperSpriteComponent* Part = bBoss ? BossDoorSprites[D].Get() : DoorSprites[D].Get();
		if (Part)
		{
			const int32 F = bConnected ? (Override >= 0.f ? FMath::Clamp(FMath::RoundToInt(Override * 7.f), 0, 7) : FMath::Clamp(Frame(D), 0, 7)) : -1;
			if (F != ShownFrames[D])
			{
				if (F >= 0) Part->SetSprite(bBoss ? BossArt->Doors[D].Frames[F] : Art->Doors[D].Frames[F]);
				Part->SetVisibility(F >= 0);
				ShownFrames[D] = F;
			}
		}
		if (DoorBlockers[D])
		{
			const bool bHeld = Override >= 0.f && Override < 1.f;      // 문 연출 중에는 다 열릴 때까지 막는다
			const ECollisionEnabled::Type Want = !bConnected || HostBlocked(D) || bHeld ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision;
			if (DoorBlockers[D]->GetCollisionEnabled() != Want) DoorBlockers[D]->SetCollisionEnabled(Want);
		}
	}
}

void UARMapRoomArtComponent::UpdateStageExitShift()
{
	const int32 Exit = ReadInt(GetOwner(), TEXT("StageExitDirection"), NoDirection);
	if (Exit < 0 || Exit > 3) return;
	for (int32 I = 0; I < StageExitShifts.Num(); ++I)
		if (USceneComponent* Part = StageExitShifts[I].Component.Get())
			if (!Part->GetRelativeLocation().Equals(StageExitShifts[I].LastSet, 0.01))
			{
				FVector Loc = Part->GetRelativeLocation();
				if (Exit < 2) Loc.X += 100.0 * SideShiftCells;      // 동·서 출구는 한 칸 위로
				if (I == 0)                                          // 출구 트리거: 안쪽 면 = 방 끝
					if (const auto* Box = Cast<UBoxComponent>(Part))
					{
						const FVector Extent = Box->GetUnscaledBoxExtent();
						(Exit < 2 ? Loc.Y : Loc.X) = OuterEdge(Exit) + (Exit % 2 == 0 ? -1.0 : 1.0) * (Exit < 2 ? Extent.Y : Extent.X);
					}
				Part->SetRelativeLocation(Loc);
				StageExitShifts[I].LastSet = Loc;
			}
}

double UARMapRoomArtComponent::OuterEdge(int32 D) const
{
	const double HalfY = Art->GameCells.X * 50.0, HalfX = Art->GameCells.Y * 50.0;
	switch (D)
	{
	case 0: return -HalfY;
	case 1: return HalfY;
	case 2: return -HalfX;
	default: return HalfX;
	}
}

void UARMapRoomArtComponent::PlaceDoorTriggers()
{
	AActor* Owner = GetOwner();
	if (!Art || !Owner) return;
	for (int32 D = 0; D < 4; ++D)
		if (auto* Door = Legacy<UChildActorComponent>(Owner, FString(TEXT("Door_")) + DirectionNames[D]))
		{
			double Depth = 50.0;
			if (AActor* Child = Door->GetChildActor())
			{
				TArray<UBoxComponent*> Boxes; Child->GetComponents(Boxes);
				for (UBoxComponent* Box : Boxes)
				{
					FVector Extent = Box->GetUnscaledBoxExtent();
					double& Width = D < 2 ? Extent.X : Extent.Y;
					if (!FMath::IsNearlyEqual(Width, 150.0)) { Width = 150.0; Box->SetBoxExtent(Extent, true); }
					Depth = D < 2 ? Extent.Y : Extent.X;
				}
			}
			FVector Loc = Door->GetRelativeLocation();
			double& Axis = D < 2 ? Loc.Y : Loc.X;
			const double Want = OuterEdge(D) + (D % 2 == 0 ? -Depth : Depth);
			if (!FMath::IsNearlyEqual(Axis, Want, 0.5)) { Axis = Want; Door->SetRelativeLocation(Loc); }
		}
}

void UARMapRoomArtComponent::HideLegacy() const
{
	AActor* Owner = GetOwner();
	if (!Art || !Owner) return;
	// 기존 방 BP가 문·크기 처리 중 타일맵 충돌을 다시 켤 수 있어 매번 끈다(벽·문 충돌은 그림 기준 상자가 맡는다).
	if (Art->bOwnCollision)
		if (auto* Tiles = Owner->FindComponentByClass<UPaperTileMapComponent>(); Tiles && Tiles->GetCollisionEnabled() != ECollisionEnabled::NoCollision)
			Tiles->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	if (auto* Doors = Legacy<UChildActorComponent>(Owner, TEXT("ThemedDoors")))
		if (AActor* Child = Doors->GetChildActor(); Child && !Child->IsHidden()) Child->SetActorHiddenInGame(true);
	if (auto* Occlusion = Legacy<UChildActorComponent>(Owner, TEXT("RoomOcclusion")))
		if (AActor* Child = Occlusion->GetChildActor())
		{
			if (!Art->bKeepHostFloor) { if (!Child->IsHidden()) Child->SetActorHiddenInGame(true); }
			else
			{
				TArray<UPaperTileMapComponent*> Maps; Child->GetComponents(Maps);
				for (UPaperTileMapComponent* Map : Maps)
					if (Map->GetFName() == TEXT("ExteriorTiles") && Map->IsVisible()) Map->SetVisibility(false);
			}
		}
}

void UARMapRoomArtComponent::SetRoomActive(bool bActive)
{
	for (AActor* Body : Bodies)
		if (IsValid(Body)) Body->SetActorHiddenInGame(!bActive);
	SetComponentTickEnabled(bActive);
	if (bActive) { UpdateDoors(); HideLegacy(); }
}

void UARMapRoomArtComponent::DestroyBodies()
{
	for (AActor* Body : Bodies)
		if (IsValid(Body)) Body->Destroy();
	Bodies.Empty();
}

void UARMapRoomArtComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	if (!Art || !GetOwner() || GetOwner()->IsHidden()) return;
	UpdateStageExitShift();
	PlaceDoorTriggers();          // 기존 방 BP가 문 위치를 다시 정해도 방 끝으로 되돌린다
	UpdateDoors();
	UpdateFlames();
	HideLegacy();
}

void UARMapRoomArtComponent::SetDoorOverride(int32 D, float Open01)
{
	if (!DoorOverride.IsValidIndex(D) || DoorOverride[D] == Open01) return;
	DoorOverride[D] = Open01;
	UpdateDoors();
}

FVector UARMapRoomArtComponent::GetDoorEdgeLocal(int32 D) const
{
	if (!Art) return FVector::ZeroVector;
	return D < 2 ? FVector(100.0 * SideShiftCells, OuterEdge(D), 0.0) : FVector(OuterEdge(D), 0.0, 0.0);
}

int32 UARMapRoomArtComponent::GetLitFlameCount() const
{
	int32 N = 0;
	for (const double T : FlameLitAt) N += T >= 0.0;
	return N;
}

void UARMapRoomArtComponent::UpdateFlames()
{
	if (!Art || !Art->bLightFlamesOnApproach || FlameParts.IsEmpty()) return;
	const APawn* Pawn = UGameplayStatics::GetPlayerPawn(this, 0);
	const AActor* Owner = GetOwner();
	if (!Pawn || !Owner) return;
	const double Now = GetWorld()->GetTimeSeconds();
	const FVector Local = Owner->GetActorTransform().InverseTransformPosition(Pawn->GetActorLocation());
	for (int32 I = 0; I < FlameParts.Num(); ++I)
	{
		if (FlameLitAt[I] < 0.0)
		{
			// 그림 y가 클수록 남쪽(호스트 X가 작음). 플레이어가 횃불 그림 y + 거리보다 북쪽에 오면 켠다.
			const FIntPoint At = Art->Flames[I];
			const double LightX = PixelToLocal(At.X, At.Y + Art->FlameLightReachPx, 0.0).X;
			if (Local.X < LightX) continue;
			FlameLitAt[I] = Now;
			if (FlameParts[I]) { FlameParts[I]->SetVisibility(true); FlameParts[I]->PlayFromStart(); }
			if (FlameLightParts[I]) FlameLightParts[I]->SetVisibility(true);
			if (Art->FlameLightSound) UGameplayStatics::PlaySoundAtLocation(this, Art->FlameLightSound, Owner->GetActorTransform().TransformPosition(PixelToLocal(At.X, At.Y, 0.0)));
		}
		if (UPaperSpriteComponent* Light = FlameLightParts[I])
		{
			const double K = FMath::Clamp((Now - FlameLitAt[I]) / 0.45, 0.0, 1.0);
			const float A = float(K * K * (3.0 - 2.0 * K));
			if (Light->GetSpriteColor().A != A) Light->SetSpriteColor(FLinearColor(1, 1, 1, A));
		}
	}
}

void UARMapRoomArtComponent::OnComponentDestroyed(bool bDestroyingHierarchy)
{
	DestroyBodies();
	Super::OnComponentDestroyed(bDestroyingHierarchy);
}
