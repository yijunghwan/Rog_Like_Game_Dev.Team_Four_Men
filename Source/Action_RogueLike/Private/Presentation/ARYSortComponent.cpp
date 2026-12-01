#include "Presentation/ARYSortComponent.h"

#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "PaperCharacter.h"
#include "PaperFlipbook.h"
#include "PaperSprite.h"
#include "PaperFlipbookComponent.h"
#include "PaperSpriteComponent.h"
#include "PaperTileMapComponent.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInterface.h"
#include "ProfilingDebugging/CpuProfilerTrace.h"

namespace
{
	TAutoConsoleVariable<bool> CVarYSortEnabled(TEXT("ar.YSort.Enabled"), true,
		TEXT("Y 정렬 부품 동작. 0이면 그림 Z를 원래대로 두고 아무것도 하지 않는다(측정·비교용)."));
}

UARYSortComponent::UARYSortComponent()
{
	// 매 프레임 액터 틱 직전에 정렬 Z를 빼고(BP는 정렬 전 Z만 본다) 모든 틱이 끝난 뒤 다시 더한다(월드 틱 알림 사용).
	PrimaryComponentTick.bCanEverTick = false;
}

float UARYSortComponent::ComputeDepthOffset(double SortKey, double ReferenceKey, float DepthPerCentimeter, float MaxDepth, float MinDepth)
{
	const double Difference = ReferenceKey - SortKey;
	if (FMath::Abs(Difference) < 0.01) return 0.0f;
	// 부호 유지: 최소 간격 + 거리 비례(상한). 같은 쪽 캐릭터끼리는 최소 간격이 상쇄돼 순서가 그대로 남는다.
	const double Scaled = FMath::Min(FMath::Abs(Difference) * FMath::Max(0.0, double(DepthPerCentimeter)), FMath::Max(0.0, double(MaxDepth)));
	return float(FMath::Sign(Difference) * (FMath::Max(0.0, double(MinDepth)) + Scaled));
}

int32 UARYSortComponent::LayeredPriority(int32 OriginalPriority, double DepthOffset, int32 Shift)
{
	if (DepthOffset > 0.0) return OriginalPriority + Shift;
	if (DepthOffset < 0.0) return OriginalPriority - Shift;
	return OriginalPriority;
}

double UARYSortComponent::GetSortKey() const
{
	const AActor* Owner = GetOwner();
	if (!Owner) return 0.0;
	if (bUseSpriteFeet)
		if (const APaperCharacter* Character = Cast<APaperCharacter>(Owner))
			if (UPaperFlipbookComponent* Sprite = Character->GetSprite())
				if (const UPaperFlipbook* Flipbook = Sprite->GetFlipbook())
				{
					if (MeasuredFlipbook.Get() != Flipbook)
					{
						// 그림 발 = 첫 프레임 실제 그림(투명 여백 제외 렌더 경계)의 화면 아래 끝(월드 X 최솟값).
						MeasuredFlipbook = Flipbook;
						const UPaperSprite* Frame = Flipbook->GetNumKeyFrames() > 0 ? Flipbook->GetSpriteAtFrame(0) : nullptr;
						bFootValid = Frame != nullptr;
						if (Frame)
						{
							const FBoxSphereBounds Bounds = Frame->GetRenderBounds().TransformBy(Sprite->GetComponentTransform());
							FootOffsetX = (Bounds.Origin.X - Bounds.BoxExtent.X) - Owner->GetActorLocation().X;
						}
					}
					if (bFootValid) return Owner->GetActorLocation().X + FootOffsetX;
				}
	if (bUseSpriteFeet && !Cast<APaperCharacter>(Owner))
		for (const USceneComponent* Target : Targets)
			if (const UPrimitiveComponent* Visual = Cast<UPrimitiveComponent>(Target); Visual && Visual->IsVisible())
				// 소품·줍기 그림: 지금 보이는 그림 범위의 화면 아래 끝.
				return Visual->Bounds.Origin.X - Visual->Bounds.BoxExtent.X + SortPointOffset.X;
	if (bUseCapsuleBottom)
		if (const UCapsuleComponent* Capsule = Cast<UCapsuleComponent>(Owner->GetRootComponent()))
			return Capsule->GetComponentLocation().X - Capsule->GetScaledCapsuleRadius();
	return (Owner->GetActorLocation() + SortPointOffset).X;
}

const APawn* UARYSortComponent::ReferencePawn(const UARYSortComponent** OutReference) const
{
	const APawn* Player = UGameplayStatics::GetPlayerPawn(this, 0);
	if (Player != CachedPlayer.Get())
	{
		// 플레이어가 바뀔 때만 부품을 다시 찾는다(매 프레임 컴포넌트 목록 검색 생략).
		CachedPlayer = Player;
		CachedReference = Player ? Player->FindComponentByClass<UARYSortComponent>() : nullptr;
	}
	if (OutReference) *OutReference = CachedReference.Get();
	return Player;
}

double UARYSortComponent::ReferenceKey() const
{
	const UARYSortComponent* Reference = nullptr;
	ReferencePawn(&Reference);
	return Reference ? Reference->GetSortKey() : GetSortKey();
}

float UARYSortComponent::GetDepthOffset() const
{
	return ComputeDepthOffset(GetSortKey(), ReferenceKey(), DepthPerCentimeter, MaxDepth, MinDepth);
}

void UARYSortComponent::SetTargets(const TArray<USceneComponent*>& NewTargets)
{
	Apply(true);
	Targets.Reset();
	BaseZ.Reset();
	InitialZ.Reset();
	AppliedZ.Reset();
	OriginalPriority.Reset();
	const bool bCharacterOwner = Cast<ACharacter>(GetOwner()) != nullptr;
	for (USceneComponent* Target : NewTargets)
		if (Target)
		{
			Targets.Add(Target);
			BaseZ.Add(Target->GetRelativeLocation().Z);
			AppliedZ.Add(0.0f);
			// 처음 그림 높이(월드, 액터 기준). 캐릭터가 아닌 액터는 이 높이를 플레이어 높이로 맞춘다.
			InitialZ.Add(Target->GetComponentLocation().Z - Target->GetOwner()->GetActorLocation().Z);
			// 캐릭터가 아닌 액터의 반투명 그림만 앞뒤에 따라 정렬 우선순위를 옮긴다(캐릭터 몸은 Masked라 깊이로 충분).
			int32 Priority = INDEX_NONE;
			if (const UPrimitiveComponent* Visual = Cast<UPrimitiveComponent>(Target); Visual && !bCharacterOwner)
				if (const UMaterialInterface* Material = Visual->GetMaterial(0); Material && IsTranslucentBlendMode(Material->GetBlendMode()))
					Priority = Visual->TranslucencySortPriority;
			OriginalPriority.Add(Priority);
		}
	bAnyApplied = false;
}

void UARYSortComponent::BeginPlay()
{
	Super::BeginPlay();
	PreTickHandle = FWorldDelegates::OnWorldPreActorTick.AddUObject(this, &UARYSortComponent::HandlePreActorTick);
	PostTickHandle = FWorldDelegates::OnWorldPostActorTick.AddUObject(this, &UARYSortComponent::HandlePostActorTick);
	if (!Targets.IsEmpty() || !bApplyToTargets) return;
	TArray<USceneComponent*> Found;
	if (const APaperCharacter* Character = Cast<APaperCharacter>(GetOwner()))
	{
		if (Character->GetSprite()) Found.Add(Character->GetSprite());
	}
	else if (const AActor* Owner = GetOwner())
	{
		TArray<USceneComponent*> Scene;
		Owner->GetComponents<USceneComponent>(Scene);
		for (USceneComponent* C : Scene)
			if ((C->IsA<UPaperSpriteComponent>() || C->IsA<UPaperFlipbookComponent>() || C->IsA<UPaperTileMapComponent>()) && C->GetAttachParent() == Owner->GetRootComponent())
				Found.Add(C);
	}
	SetTargets(Found);
}

void UARYSortComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	FWorldDelegates::OnWorldPreActorTick.Remove(PreTickHandle);
	FWorldDelegates::OnWorldPostActorTick.Remove(PostTickHandle);
	Apply(true);
	Super::EndPlay(EndPlayReason);
}

void UARYSortComponent::HandlePreActorTick(UWorld* World, ELevelTick TickType, float DeltaSeconds)
{
	// 적 BP(도약 시작 때 그림 Z 저장·착지 때 복원 등)가 정렬 값이 섞인 Z를 저장하지 않게 틱 동안은 원래 Z로 둔다.
	if (World != GetWorld() || !bAnyApplied) return;
	TRACE_CPUPROFILER_EVENT_SCOPE(ARYSort_Strip);
	Apply(true, true);
}

void UARYSortComponent::HandlePostActorTick(UWorld* World, ELevelTick TickType, float DeltaSeconds)
{
	if (World != GetWorld() || !bApplyToTargets) return;
	TRACE_CPUPROFILER_EVENT_SCOPE(ARYSort_Apply);
	Apply(!CVarYSortEnabled.GetValueOnGameThread());
}

float UARYSortComponent::HeightCompensation(int32 Index) const
{
	// 캐릭터: 액터 높이가 플레이어와 달라져도(관측 44~115cm) 깊이 순서가 유지되게 플레이어 액터 높이에 맞춘다.
	// 그 밖(줍기·상자 등): 그림 기본 높이 자체를 플레이어 높이(캐릭터 그림 기본 Z)로 맞춘다.
	// 직교 카메라라 Z는 화면에 보이지 않는다.
	if (!bMatchPlayerHeight) return 0.0f;
	const AActor* Owner = GetOwner();
	const APawn* Player = ReferencePawn(nullptr);
	if (!Owner || !Player || Player == Owner) return 0.0f;
	const double Difference = Player->GetActorLocation().Z - Owner->GetActorLocation().Z;
	if (Cast<ACharacter>(Owner)) return float(Difference);
	return float(Difference - (InitialZ.IsValidIndex(Index) ? InitialZ[Index] : 0.0));
}

void UARYSortComponent::Apply(bool bClear, bool bValueOnly)
{
	const float Depth = bClear ? 0.0f : GetDepthOffset();
	bAnyApplied = false;
	for (int32 Index = 0; Index < Targets.Num(); ++Index)
		if (USceneComponent* Target = Targets[Index])
		{
			const float Offset = bClear ? 0.0f : Depth + HeightCompensation(Index);
			FVector Location = Target->GetRelativeLocation();
			// 적 BP 등이 그림 위치를 다시 넣었으면 그 Z(정렬 전 값)를 새 기준으로 삼고 정렬 값을 다시 더한다.
			if (!FMath::IsNearlyEqual(Location.Z, BaseZ[Index] + AppliedZ[Index], 0.001)) BaseZ[Index] = Location.Z;
			Location.Z = BaseZ[Index] + Offset;
			AppliedZ[Index] = Offset;
			bAnyApplied |= Offset != 0.0f;
			if (!Location.Equals(Target->GetRelativeLocation(), 0.001)) Target->SetRelativeLocation_Direct(Location);
			// 틱 전에 빼는 단계는 값만 바꾼다(그리기 위치는 그대로라 화면·자식 갱신 불필요).
			if (bValueOnly) continue;
			// 실제 그리기 위치(월드)가 원하는 값과 다를 때만 위치 갱신. 가만히 있는 액터는 대부분 생략된다.
			const USceneComponent* Parent = Target->GetAttachParent();
			const FVector Expected = Parent ? Parent->GetSocketTransform(Target->GetAttachSocketName()).TransformPosition(Location) : Location;
			if (!Target->GetComponentLocation().Equals(Expected, 0.001))
				Target->UpdateComponentToWorld(EUpdateTransformFlags::None, ETeleportType::TeleportPhysics);
			if (OriginalPriority[Index] != INDEX_NONE)
				if (UPrimitiveComponent* Visual = Cast<UPrimitiveComponent>(Target))
				{
					const int32 Wanted = LayeredPriority(OriginalPriority[Index], bClear ? 0.0 : Depth, TranslucentLayerShift);
					if (Visual->TranslucencySortPriority != Wanted) Visual->SetTranslucentSortPriority(Wanted);
				}
		}
}
