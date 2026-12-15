#include "Foundation/Blueprint/ARBodyCenterBlueprintLibrary.h"

#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "Foundation/Core/ARBodyCenter.h"

FVector UARBodyCenterBlueprintLibrary::GetBodyCenterLocation(AActor* Actor)
{
	return ARBody::Center(Actor);
}

FVector UARBodyCenterBlueprintLibrary::GetBodyCenterOffset(AActor* Actor)
{
	return ARBody::Offset(Actor);
}

FVector UARBodyCenterBlueprintLibrary::GetBodyCenterLocationWallSafe(AActor* Actor)
{
	const FVector Center = ARBody::Center(Actor);
	UWorld* World = Actor ? Actor->GetWorld() : nullptr;
	if (!World) return Center;
	const FVector Feet = Actor->GetActorLocation();
	if (FVector::DistSquared2D(Feet, Center) < KINDA_SMALL_NUMBER) return Center;
	// 판정 반지름(루트 캡슐)보다 2cm 작은 구로 발 → 몸 중심을 쓸어 본다. 벽(정적·동적 물체)에 막히면 그 구 중심을 돌려준다.
	// 그래서 위쪽 벽에 붙어도 발사 원점·추적 시작점이 벽에서 판정 반지름 가까이 떨어진다(1cm만 띄우면 투사체가 벽과 겹친 채 시작한다).
	// 2cm 작게 잡는 이유: 벽에 닿아 있는 발 위치에서 시작해도 처음부터 겹친 것으로 처리되지 않게 한다(아래·옆 벽에 붙어 있을 때).
	const UCapsuleComponent* Capsule = Cast<UCapsuleComponent>(Actor->GetRootComponent());
	const float Radius = Capsule ? FMath::Max(1.f, Capsule->GetScaledCapsuleRadius() - 2.f) : 1.f;
	FCollisionQueryParams Query(SCENE_QUERY_STAT(ARBodyCenterWallSafe), false, Actor);
	FCollisionObjectQueryParams Objects;
	Objects.AddObjectTypesToQuery(ECC_WorldStatic);
	Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
	FHitResult Hit;
	if (!World->SweepSingleByObjectType(Hit, Feet, Center, FQuat::Identity, Objects, FCollisionShape::MakeSphere(Radius), Query))
		return Center;
	FVector Safe = Hit.bStartPenetrating ? Feet : Hit.Location;
	Safe.Z = Center.Z;
	return Safe;
}
