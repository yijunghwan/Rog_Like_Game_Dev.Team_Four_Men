#include "Map/ARMapTravelNPC.h"
#include "Map/ARMapRuntimeComponent.h"
#include "Map/ARMapDefinition.h"
#include "Map/ARMapActorContract.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Acquisition/ARFacilityServiceComponent.h"
#include "UObject/UObjectHash.h"

bool AARMapTravelNPC::IsBlockedByEvolution(bool bInNextFloor,bool bInCheckpointRoom,const UARLoadoutComponent* Loadout,bool bEvolvedInRoom)
{
	if (!bInNextFloor || !bInCheckpointRoom || !Loadout || bEvolvedInRoom) return false;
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
	if (!Runtime || !Interactor || !bNextFloor || !Runtime->GetContext().RoomKey.bCheckpoint) return false;
	return IsBlockedByEvolution(bNextFloor,true,Interactor->GetLoadoutComponent(),HasEvolvedInThisRoom());
}
bool AARMapTravelNPC::HasEvolvedInThisRoom() const
{
	// 1.0.3.1: 진화 정령은 방문당 1회만 진화한다. 봉인된 칼리번 → 칼리번처럼 다음 단계가 또 남아도, 이 방에서 진화했으면 게이트를 연다.
	// 표시 문구가 매 프레임 묻기 때문에 클래스 해시로만 찾고, 한 번 진화를 보면 기억한다(진화 기록은 되돌아가지 않음).
	if (bEvolvedSeen) return true;
	const auto* Mine = FindComponentByClass<UARMapActorContextComponent>();
	const UWorld* World = GetWorld();
	if (!Mine || !World) return false;
	bool bFound = false;
	ForEachObjectOfClass(UARFacilityServiceComponent::StaticClass(), [&](UObject* Object)
	{
		const auto* Facility = Cast<UARFacilityServiceComponent>(Object);
		if (bFound || !IsValid(Facility) || Facility->GetWorld() != World || !Facility->GetRecord().bEvolved) return;
		const AActor* FacilityActor = Facility->GetOwner();
		const auto* Theirs = IsValid(FacilityActor) ? FacilityActor->FindComponentByClass<UARMapActorContextComponent>() : nullptr;
		bFound = Theirs && Theirs->Context.RoomInstanceId == Mine->Context.RoomInstanceId;
	});
	bEvolvedSeen = bFound;
	return bFound;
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
