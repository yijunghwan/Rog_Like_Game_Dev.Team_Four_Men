#include "Map/ARMapTravelNPC.h"
#include "Map/ARMapRuntimeComponent.h"
#include "Map/ARMapDefinition.h"
#include "Map/ARMapActorContract.h"
#include "Foundation/Characters/ARPlayerCharacter.h"

FText AARMapTravelNPC::GetInteractionPrompt_Implementation(AARPlayerCharacter*) const
{
	// 2026-12-12: 중간 점검방이 없는 층(3층)의 보스방 포털은 바로 다음 계층으로 간다.
	bool bDirect = bNextFloor;
	if (!bDirect)
	{
		const AActor* Room = GetOwner(); const AActor* Manager = IsValid(Room) ? Room->GetOwner() : nullptr;
		const auto* Runtime = IsValid(Manager) ? Manager->FindComponentByClass<UARMapRuntimeComponent>() : nullptr;
		const auto* Floor = Runtime ? Runtime->GetCurrentFloor() : nullptr;
		bDirect = Floor && !Floor->CheckpointRoom && Floor->NextFloor;
	}
	return FText::FromString(bDirect ? TEXT("다음 계층으로 이동") : TEXT("중간 점검방으로 이동"));
}
FARRequestStatus AARMapTravelNPC::Interact_Implementation(AARPlayerCharacter* Interactor)
{
	FARRequestStatus Status; FText Failure;
	if (!CanInteract_Implementation(Interactor,Failure)) { Status.Result = EARRequestResult::Blocked; Status.Message = Failure; return Status; }
	const auto* Context = FindComponentByClass<UARMapActorContextComponent>();
	AActor* Room = GetOwner(); AActor* Manager = IsValid(Room) ? Room->GetOwner() : nullptr;
	auto* Runtime = IsValid(Manager) ? Manager->FindComponentByClass<UARMapRuntimeComponent>() : nullptr;
	if (!Runtime || !Context) { Status.Result = EARRequestResult::InvalidOwner; return Status; }
	const auto Result = bNextFloor ? Runtime->RequestNextFloor(Context->Context.RoomInstanceId) : Runtime->RequestCheckpointRoom(Context->Context.RoomInstanceId);
	Status.Result = Result.bAccepted ? EARRequestResult::Success : EARRequestResult::Rejected;
	Status.Message = Result.Failure.Message; return Status;
}
