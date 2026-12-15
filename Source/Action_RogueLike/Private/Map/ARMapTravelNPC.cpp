#include "Map/ARMapTravelNPC.h"
#include "Map/ARMapRuntimeComponent.h"
#include "Map/ARMapDefinition.h"
#include "Map/ARMapActorContract.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARLoadoutComponent.h"

bool AARMapTravelNPC::IsBlockedByEvolution(bool bInNextFloor,bool bInCheckpointRoom,const UARLoadoutComponent* Loadout)
{
	if (!bInNextFloor || !bInCheckpointRoom || !Loadout) return false;
	const FARWeaponEvolutionResult Preview = Loadout->GetWeaponEvolutionPreview();
	return Preview.Status.IsSuccess() && Preview.Candidates.Num() > 0;
}
FText AARMapTravelNPC::GetEvolutionBlockedMessage()
{
	return FText::FromString(TEXT("진화 정령에게 무기를 진화해야 다음 층으로 갈 수 있다"));
}
bool AARMapTravelNPC::IsBlockedForPlayer(const AARPlayerCharacter* Interactor) const
{
	const AActor* Room = GetOwner(); const AActor* Manager = IsValid(Room) ? Room->GetOwner() : nullptr;
	const auto* Runtime = IsValid(Manager) ? Manager->FindComponentByClass<UARMapRuntimeComponent>() : nullptr;
	return Runtime && Interactor && IsBlockedByEvolution(bNextFloor,Runtime->GetContext().RoomKey.bCheckpoint,Interactor->GetLoadoutComponent());
}

FText AARMapTravelNPC::GetInteractionPrompt_Implementation(AARPlayerCharacter* Interactor) const
{
	if (IsBlockedForPlayer(Interactor)) return GetEvolutionBlockedMessage(); // 상호작용 표시 자리에 안내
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
	if (IsBlockedForPlayer(Interactor)) { Status.Result = EARRequestResult::Blocked; Status.Message = GetEvolutionBlockedMessage(); return Status; }
	const auto* Context = FindComponentByClass<UARMapActorContextComponent>();
	AActor* Room = GetOwner(); AActor* Manager = IsValid(Room) ? Room->GetOwner() : nullptr;
	auto* Runtime = IsValid(Manager) ? Manager->FindComponentByClass<UARMapRuntimeComponent>() : nullptr;
	if (!Runtime || !Context) { Status.Result = EARRequestResult::InvalidOwner; return Status; }
	const auto Result = bNextFloor ? Runtime->RequestNextFloor(Context->Context.RoomInstanceId) : Runtime->RequestCheckpointRoom(Context->Context.RoomInstanceId);
	Status.Result = Result.bAccepted ? EARRequestResult::Success : EARRequestResult::Rejected;
	Status.Message = Result.Failure.Message; return Status;
}
