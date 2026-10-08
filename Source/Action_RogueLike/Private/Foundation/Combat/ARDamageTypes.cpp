#include "Foundation/Combat/ARDamageTypes.h"
#include "GameFramework/Actor.h"

void FARDamageHitContext::CaptureSpatialSnapshots()
{
	if (!bHasTargetSpatialSnapshot && IsValid(Target.Get()))
	{
		TargetLocationSnapshot = Target->GetActorLocation();
		TargetRotationSnapshot = Target->GetActorRotation();
		TargetVelocitySnapshot = Target->GetVelocity();
		bHasTargetSpatialSnapshot = true;
	}
	if (!bHasAttackerSpatialSnapshot && IsValid(Attacker.Get()))
	{
		AttackerLocationSnapshot = Attacker->GetActorLocation();
		bHasAttackerSpatialSnapshot = true;
	}
}
