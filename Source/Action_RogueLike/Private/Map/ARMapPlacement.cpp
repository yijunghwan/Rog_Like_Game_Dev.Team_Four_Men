#include "ARMapPlacement.h"
#include "Components/CapsuleComponent.h"
#include "GameFramework/Character.h"
#include "GameFramework/Pawn.h"
#include "NavigationSystem.h"
#include "NavigationData.h"
#include "Engine/World.h"
#include "Engine/OverlapResult.h"

AActor* ARMapPlacement::SpawnDeferred(UWorld* World,UClass* Class,const FTransform& Origin,AActor* Owner,
	const FARMapPlacementSafety& S,FARMapFailure& F,bool* bTemporarilyBlocked)
{
	if (bTemporarilyBlocked) *bTemporarilyBlocked = false;
	if (!FMath::IsFinite(S.SearchRadiusCm) || S.SearchRadiusCm < 0 || !FMath::IsFinite(S.ClearanceCm) || S.ClearanceCm < 0 || S.CandidateLimit < 1 || S.CandidateLimit > 1024 || Origin.ContainsNaN())
	{ F = FARMapFailure::Make(TEXT("InvalidPlacementSettings"),TEXT("안전 배치의 반경·후보 수(1~1024)·변환을 확인하세요.")); return nullptr; }
	if (!World || !Class || !Class->IsChildOf(AActor::StaticClass()))
	{ F = FARMapFailure::Make(TEXT("MissingSpawnClass"),TEXT("생성할 액터 클래스를 불러올 수 없습니다.")); return nullptr; }
	const ACharacter* Character = Cast<ACharacter>(Class->GetDefaultObject());
	const auto* Capsule = Character ? Character->GetCapsuleComponent() : nullptr;
	const float Radius = FMath::Max(S.ClearanceCm,Capsule ? Capsule->GetScaledCapsuleRadius() : 0.0f);
	const float HalfHeight = Capsule ? Capsule->GetScaledCapsuleHalfHeight() : 0;
	const int32 Tries = S.bAdjustNearby ? FMath::Clamp(S.CandidateLimit,1,1024) : 1;
	for (int32 Attempt = 0; Attempt < Tries; ++Attempt)
	{
		FTransform T = Origin;
		if (Attempt > 0)
		{
			const double Angle = Attempt * 2.399963229728653;
			T.AddToTranslation(FVector(FMath::Cos(Angle),FMath::Sin(Angle),0) * S.SearchRadiusCm * FMath::Sqrt(double(Attempt)/Tries));
		}
		if (S.bRequireNavigation)
		{
			auto* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World);
			FNavLocation End,Start;
			const ANavigationData* Data = Nav ? Nav->GetDefaultNavDataInstance(FNavigationSystem::DontCreate) : nullptr;
			if (!Nav || !Data || !Nav->ProjectPointToNavigation(T.GetLocation(),End,FVector(75,75,200)) ||
				!Nav->ProjectPointToNavigation(Owner ? Owner->GetActorLocation() : Origin.GetLocation(),Start,FVector(100,100,200))) continue;
			if (!Nav->TestPathSync(FPathFindingQuery(Owner,*Data,Start.Location,End.Location))) continue;
			End.Location.Z += Capsule ? HalfHeight + 2 : FMath::Max(2.0,Origin.GetLocation().Z - (Owner ? Owner->GetActorLocation().Z : 0.0));
			T.SetLocation(End.Location);
		}
		if (Radius > 0)
		{
			FCollisionQueryParams Query(SCENE_QUERY_STAT(MapSpawnClearance),false);
			FVector Center = T.GetLocation(); if (!Capsule) Center.Z += Radius;
			const FCollisionShape Shape = Capsule ? FCollisionShape::MakeBox(FVector(Radius,Radius,FMath::Max(1.0f,HalfHeight-1))) : FCollisionShape::MakeSphere(Radius);
			if (World->OverlapBlockingTestByChannel(Center,FQuat::Identity,ECC_Pawn,Shape,Query))
			{
				if (bTemporarilyBlocked)
				{
					TArray<FOverlapResult> Overlaps;
					World->OverlapMultiByChannel(Overlaps,Center,FQuat::Identity,ECC_Pawn,Shape,Query);
					bool bPawn = false, bOtherBlocker = false;
					for (const FOverlapResult& Hit : Overlaps) if (Hit.bBlockingHit)
					{
						if (IsValid(Hit.GetActor()) && Hit.GetActor()->IsA<APawn>()) bPawn = true;
						else bOtherBlocker = true;
					}
					// Wait only when this candidate is obstructed solely by characters.
					*bTemporarilyBlocked |= bPawn && !bOtherBlocker;
				}
				continue;
			}
		}
		if (AActor* Actor = World->SpawnActorDeferred<AActor>(Class,T,Owner,nullptr,ESpawnActorCollisionHandlingMethod::DontSpawnIfColliding)) return Actor;
	}
	F = FARMapFailure::Make(S.bRequireNavigation ? TEXT("NavigationOrPlacementUnavailable") : TEXT("UnsafeSpawnLocation"),
		TEXT("허용된 위치 후보에서 충돌·여유 공간·이동 경로 조건을 만족하지 못했습니다."));
	return nullptr;
}
