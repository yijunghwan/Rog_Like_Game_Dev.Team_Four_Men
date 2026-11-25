#include "Presentation/ARCombatTestDummy.h"
#include "Presentation/ARCombatPresentation.h"
#include "Foundation/Components/ARStatsComponent.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Components/CapsuleComponent.h"
#include "PaperFlipbookComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/World.h"

AARCombatTestDummy::AARCombatTestDummy()
{
    AIControllerClass=nullptr;AutoPossessAI=EAutoPossessAI::Disabled;
    DamageNumbers=CreateDefaultSubobject<UARDamageNumberComponent>(TEXT("DamageNumbers"));
    DamageNumbers->bFlashSprite=false; // This reference fixture keeps its authored white HitAnimation.
    GetCharacterMovement()->GravityScale=0;
    GetCharacterMovement()->bSnapToPlaneAtStart=false;
    PrimaryActorTick.bCanEverTick=true;
    GetSprite()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
}
void AARCombatTestDummy::ConfigureDisplay()
{
    // Only the capsule is a combat volume. Artwork/pivot changes cannot shift it.
    GetSprite()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    GetSprite()->SetRelativeLocation(FVector(0,0,-GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight()+2));
    if (IdleAnimation) { GetSprite()->SetFlipbook(IdleAnimation);GetSprite()->SetLooping(true);GetSprite()->Play(); }
}
void AARCombatTestDummy::OnConstruction(const FTransform& Transform)
{
    Super::OnConstruction(Transform);ConfigureDisplay();
}
void AARCombatTestDummy::BeginPlay()
{
    // Old BP defaults may still serialize the inherited Z=0 startup snap.
    auto* Movement=GetCharacterMovement();Movement->bSnapToPlaneAtStart=false;
    if (bPlaceOnGround)
    {
        const float Half=GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
        const FVector Here=GetActorLocation();FHitResult Ground;
        FCollisionQueryParams Query(SCENE_QUERY_STAT(CombatDummyGround),false,this);
        if (GetWorld()->LineTraceSingleByObjectType(Ground,Here+FVector(0,0,Half+100),Here-FVector(0,0,Half+1000),FCollisionObjectQueryParams(ECC_WorldStatic),Query))
            SetActorLocation(FVector(Here.X,Here.Y,Ground.ImpactPoint.Z+Half+FMath::Max(0.f,GroundClearance)),false,nullptr,ETeleportType::TeleportPhysics);
    }
    Movement->SetPlaneConstraintOrigin(GetActorLocation());
    ConfigureDisplay();
    GetSprite()->OnFinishedPlaying.AddUniqueDynamic(this,&AARCombatTestDummy::ReturnToIdle);
    GetHealthComponent()->OnDamageApplied.AddUniqueDynamic(this,&AARCombatTestDummy::ShowDummyHit);
    GetStatsComponent()->SetBaseStat(EARStatType::MaxHealth,FMath::Max(1.f,TestHealth));
    Super::BeginPlay();RestoreDummy();
}
void AARCombatTestDummy::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (bFaceCamera) if (auto* Camera=UGameplayStatics::GetPlayerCameraManager(this,0))
        GetSprite()->SetWorldRotation(Camera->GetCameraRotation().Quaternion()*FRotator(0,90,0).Quaternion());
}
void AARCombatTestDummy::EndPlay(const EEndPlayReason::Type Reason)
{
    GetHealthComponent()->OnDamageApplied.RemoveDynamic(this,&AARCombatTestDummy::ShowDummyHit);
    GetSprite()->OnFinishedPlaying.RemoveDynamic(this,&AARCombatTestDummy::ReturnToIdle);
    Super::EndPlay(Reason);
}
void AARCombatTestDummy::ShowDummyHit(AActor* Target,const FARCombatDamageResult& Result)
{
    if (Target!=this || Result.Outcome!=EARDamageOutcome::Applied || Result.FinalDamage<=0 || !HitAnimation) return;
    GetSprite()->SetFlipbook(HitAnimation);GetSprite()->SetLooping(false);GetSprite()->PlayFromStart();
}
void AARCombatTestDummy::ReturnToIdle()
{
    if (IdleAnimation) { GetSprite()->SetFlipbook(IdleAnimation);GetSprite()->SetLooping(true);GetSprite()->PlayFromStart(); }
}
void AARCombatTestDummy::RestoreDummy()
{
    FARSourceInfo Source;Source.SourceId=TEXT("TestDummy.Reset");
    if (!GetHealthComponent()->IsDead()) GetHealthComponent()->RestoreHealthWithCause(0.0f, Source, EARHealthRestoreCause::FullRestore);
}
