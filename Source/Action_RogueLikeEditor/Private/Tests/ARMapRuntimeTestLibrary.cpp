#include "Tests/ARMapRuntimeTestLibrary.h"
#include "Map/ARMapActorContract.h"
#include "Map/ARMapEncounterComponent.h"
#include "Map/ARMapRuntimeComponent.h"
#include "Map/ARMapPersistentActor.h"
#include "Foundation/Blueprint/ARCombatBlueprintLibrary.h"
#include "Foundation/Components/ARStatsComponent.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Engine/World.h"
#include "Engine/Engine.h"
#include "TimerManager.h"
#include "Components/CapsuleComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerInput.h"
#include "InputKeyEventArgs.h"
#include "UObject/GarbageCollection.h"
#include "PaperTileMap.h"
#include "Camera/ARCameraBoundsComponent.h"

UARCameraBoundsComponent* UARMapRuntimeTestLibrary::CreateCameraBoundsProbe(AActor* Room)
{
	if (!IsValid(Room) || !Room->GetWorld() || Room->GetWorld()->WorldType != EWorldType::PIE) return nullptr;
	auto* Bounds = NewObject<UARCameraBoundsComponent>(Room,NAME_None,RF_Transient);
	Room->AddInstanceComponent(Bounds);
	Bounds->SetupAttachment(Room->GetRootComponent());
	Bounds->RegisterComponent();
	return Bounds;
}

FPaperTileInfo UARMapRuntimeTestLibrary::ReadTemplateTile(UPaperTileMap* Map,int32 X,int32 Y,int32 Layer)
{
	if (!Map || !Map->TileLayers.IsValidIndex(Layer) || !Map->TileLayers[Layer] || X<0 || Y<0 || X>=Map->MapWidth || Y>=Map->MapHeight) return FPaperTileInfo();
	return Map->TileLayers[Layer]->GetCell(X,Y);
}

bool UARMapRuntimeTestLibrary::WriteTemplateTile(UPaperTileMap* Map,int32 X,int32 Y,int32 Layer,FPaperTileInfo Tile)
{
	if (!Map || !Map->GetOutermost()->GetName().StartsWith(TEXT("/Game/Game/Maps/Authoring/Tilemaps/")) || !Map->TileLayers.IsValidIndex(Layer) || !Map->TileLayers[Layer] || X<0 || Y<0 || X>=Map->MapWidth || Y>=Map->MapHeight) return false;
	Map->Modify(); Map->TileLayers[Layer]->Modify(); Map->TileLayers[Layer]->SetCell(X,Y,Tile); Map->MarkPackageDirty(); return true;
}

AMapRuntimeProbeEnemy::AMapRuntimeProbeEnemy()
{
	AutoPossessAI = EAutoPossessAI::Disabled; AIControllerClass = nullptr;
	GetCapsuleComponent()->SetCapsuleSize(30,70);
	GetCharacterMovement()->SetPlaneConstraintOrigin(FVector(0,0,74));
	GetStatsComponent()->SetBaseStat(EARStatType::MaxHealth,100);
}
void AMapRuntimeProbeEnemy::BeginPlay()
{
	Super::BeginPlay();
	const auto* C = FindComponentByClass<UARMapActorContextComponent>();
	bContextReadyOnBegin = C && C->Encounter.IsValid() && C->Context.RoomInstanceId.IsValid() && !C->Context.SourceLogicalId.IsNone();
	GetHealthComponent()->OnDamageApplied.AddUniqueDynamic(this,&ThisClass::ProbeDamage);
	if (bDieOnBeginPlay)
	{
		FARCombatDamageRequest R; R.Attacker = UGameplayStatics::GetPlayerPawn(this,0); R.Target = this;
		R.BaseDamage = 1000000; R.bGuaranteedHit = true; R.bApplyEvasion = false; R.bIgnoreDefense = true;
		R.bCanCrit = false; R.bApplyOnHitEffects = false; R.bApplyGroggyDamage = false;
		UARCombatBlueprintLibrary::ApplyCombatDamage(this,R);
	}
}
void AMapRuntimeProbeEnemy::ProbeDamage(AActor*,const FARCombatDamageResult& D)
{
	if (!D.bKilledTarget || bHandledDeath) return;
	bHandledDeath = true;
	if (bSpawnOnDeath)
	{
		const auto* C = FindComponentByClass<UARMapActorContextComponent>();
		UARMapEncounterComponent* Encounter = C ? C->Encounter.Get() : nullptr;
		if (!Encounter || !ChildPattern) return;
		FARMapExternalSpawnSpec Spec; Spec.Context = C->Context; Spec.Source = this; Spec.Pattern = ChildPattern;
		Spec.RuleId = TEXT("Child"); Spec.PlanKey = FName(*(TEXT("Death/") + C->Context.SourceLogicalId.ToString())); Spec.bDeathTriggered = true;
		FGuid Reservation; FARMapSpawnPlan Plan;
		bDeathReservationAccepted = Encounter->BeginExternalSpawn(Spec,Reservation,Plan,LastProbeFailure);
		if (bDeathReservationAccepted)
		{
			TWeakObjectPtr<UARMapEncounterComponent> Weak(Encounter); const FTransform Position(FRotator::ZeroRotator,GetActorLocation()+FVector(200,0,0));
			auto Spawn = [Weak,Reservation,Plan,Position]()
			{
				UARMapEncounterComponent* E = Weak.Get();
				if (!E || E->GetEncounterState() != EARMapRoomState::Combat) return;
				FARMapFailure F;
				for (int32 I = 0; I < Plan.Enemies.Num(); ++I)
				{
					AARBaseEnemy* Child = nullptr; E->SpawnReservedEnemy(Reservation,I,Position,Child,F);
				}
				E->CompleteExternalSpawn(Reservation,F);
			};
			if (ChildDelaySeconds > 0) { FTimerHandle H; GetWorld()->GetTimerManager().SetTimer(H,FTimerDelegate::CreateLambda(Spawn),ChildDelaySeconds,false); }
			else Spawn();
		}
	}
	if (bDestroySelfOnDeath) Destroy();
}

UARMapSpawnPattern* UARMapRuntimeTestLibrary::MakeChildPattern(bool bImmediateDeath)
{
	auto* Pattern = NewObject<UARMapSpawnPattern>(); Pattern->PatternId = TEXT("ProbeChildPattern");
	FARMapSpawnRule Rule; Rule.RuleId = TEXT("Child"); Rule.RequestedCount = 1; Rule.MinimumCount = 1;
	FARMapEnemyCandidate Candidate; Candidate.EnemyClass = bImmediateDeath ? AMapRuntimeProbeImmediateChild::StaticClass() : AMapRuntimeProbeChild::StaticClass(); Rule.Candidates.Add(Candidate);
	Rule.SharedQuotaIds.Add(TEXT("SharedOne")); Pattern->Rules.Add(Rule); return Pattern;
}
UARMapFloorDefinition* UARMapRuntimeTestLibrary::MakeContractFloor()
{
	UClass* Host = LoadClass<AActor>(nullptr,TEXT("/Game/Game/Maps/Rooms/BP_RoomBase_XY.BP_RoomBase_XY_C"));
	UClass* Layout = LoadClass<AActor>(nullptr,TEXT("/Game/Game/Maps/Layouts/BP_Layout_Boss.BP_Layout_Boss_C"));
	auto* Start = NewObject<UARMapRoomDefinition>(); Start->VariantId = TEXT("ProbeStart"); Start->RoomKind = EARMapRoomKind::Start;
	Start->RoomHostClass = Host; Start->LayoutClass = LoadClass<AActor>(nullptr,TEXT("/Game/Game/Maps/Layouts/BP_Layout_Common.BP_Layout_Common_C"));
	auto* Combat = NewObject<UARMapRoomDefinition>(); Combat->VariantId = TEXT("ProbeCombat"); Combat->RoomKind = EARMapRoomKind::Boss;
	Combat->RoomHostClass = Host; Combat->LayoutClass = Layout; Combat->bUseCombat = true;
	FARMapSpawnRule Rule; Rule.RuleId = TEXT("Main"); Rule.MarkerIds.Add(TEXT("Enemy_01"));
	FARMapEnemyCandidate Candidate; Candidate.EnemyClass = AMapRuntimeProbeEnemy::StaticClass(); Rule.Candidates.Add(Candidate);
	Rule.SharedQuotaIds.Add(TEXT("SharedOne")); Combat->SpawnRules.Add(Rule);
	Combat->SpawnRules[0].DeathRewardMode = EARMapDeathRewardMode::Override;
	Combat->SpawnRules[0].DeathReward.ActorClass = AARMapPersistentActor::StaticClass(); Combat->SpawnRules[0].DeathReward.SpawnChance = 1;
	FARMapQuotaDefinition Quota; Quota.QuotaId = TEXT("SharedOne"); Quota.bUseMaxAlive = true; Quota.MaxAlive = 1;
	Quota.bUseMaxTotal = true; Quota.MaxTotal = 2; Combat->Quotas.Add(Quota);
	FARMapWaveDefinition Wave; Wave.WaveId = TEXT("ProbeWave"); Wave.SpawnRuleIds.Add(TEXT("Main")); Combat->Waves.Add(Wave);
	FARMapRoomCandidate RoomCandidate; RoomCandidate.Room = Combat; FARMapGroupDefinition Group;
	Group.GroupId = TEXT("Probe"); Group.Candidates.Add(RoomCandidate);
	auto* Floor = NewObject<UARMapFloorDefinition>(); Floor->FloorId = TEXT("ProbeFloor"); Floor->TotalRoomCount = 2;
	Floor->StartRoom = Start; Floor->Groups.Add(Group); Floor->CheckpointRoom = LoadObject<UARMapRoomDefinition>(nullptr,TEXT("/Game/Game/Maps/Data/Rooms/DA_Room_Checkpoint_01.DA_Room_Checkpoint_01"));
	Floor->NextFloor = Floor; return Floor;
}
void UARMapRuntimeTestLibrary::CollectTestGarbage() { CollectGarbage(RF_NoFlags); }
bool UARMapRuntimeTestLibrary::InputPlayerKey(UObject* Context,FName Key,bool bDown)
{
	auto* PC = UGameplayStatics::GetPlayerController(Context,0);
	return PC && PC->InputKey(FInputKeyEventArgs(nullptr,FInputDeviceId::CreateFromInternalId(0),FKey(Key),bDown ? IE_Pressed : IE_Released,bDown ? 1.0f : 0.0f,false,FPlatformTime::Cycles64()));
}
FMapProbeResult UARMapRuntimeTestLibrary::BeginExternal(UARMapEncounterComponent* E,const FARMapExternalSpawnSpec& S)
{ FMapProbeResult R; if (E) R.bSuccess = E->BeginExternalSpawn(S,R.Handle,R.Plan,R.Failure); return R; }
FMapProbeResult UARMapRuntimeTestLibrary::RegisterExternal(UARMapEncounterComponent* E,FGuid H,AARBaseEnemy* A,int32 I)
{ FMapProbeResult R; if (E) R.bSuccess = E->RegisterExternalEnemy(H,A,I,R.Failure); return R; }
FMapProbeResult UARMapRuntimeTestLibrary::CompleteExternal(UARMapEncounterComponent* E,FGuid H)
{ FMapProbeResult R; if (E) R.bSuccess = E->CompleteExternalSpawn(H,R.Failure); return R; }
FMapProbeResult UARMapRuntimeTestLibrary::BeginDelivery(UARMapRuntimeComponent* E,const FARMapContext& C,FName K)
{ FMapProbeResult R; if (E) R.bSuccess = E->TryBeginRewardDelivery(C,K,R.Handle); return R; }
bool UARMapRuntimeTestLibrary::SavedConsumed(UARMapRuntimeComponent* Runtime,FName Id)
{
	const auto* Record = Runtime ? Runtime->FindCurrentRecord() : nullptr;
	const auto* Saved = Record ? Record->Actors.FindByPredicate([&](const auto& R) { return R.LogicalId == Id; }) : nullptr;
	return Saved && Saved->State && Saved->State->bConsumed;
}
AActor* UARMapRuntimeTestLibrary::SpawnProbeActor(UObject* Context,TSubclassOf<AActor> Class,const FTransform& Transform)
{
	UWorld* World = GEngine->GetWorldFromContextObject(Context,EGetWorldErrorMode::ReturnNull);
	FActorSpawnParameters P; P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	return World && Class ? World->SpawnActor<AActor>(Class,Transform,P) : nullptr;
}
