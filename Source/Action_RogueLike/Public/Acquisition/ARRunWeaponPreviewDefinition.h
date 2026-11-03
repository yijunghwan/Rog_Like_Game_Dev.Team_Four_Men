#pragma once
#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "ARRunWeaponPreviewDefinition.generated.h"
/** Screen-space pose in player-atlas pixels, captured from the equipped visual. */
USTRUCT(BlueprintType)
struct FARRunWeaponPreviewPose
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta=(DisplayName="몸 중심에서 손잡이까지 도트")) FVector2D GripOffset=FVector2D::ZeroVector;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta=(DisplayName="플레이어 도트 기준 검 크기")) FVector2D Size=FVector2D(32,64);
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta=(DisplayName="텍스처 손잡이 기준점")) FVector2D Pivot=FVector2D(.5,11./64.);
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta=(DisplayName="화면에서 검 기울기")) float AngleDegrees=0;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta=(DisplayName="몸 앞에 표시")) bool bInFront=true;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta=(DisplayName="유효한 장착 자세")) bool bValid=false;
};
UCLASS(BlueprintType, meta=(DisplayName="무기 장착 미리보기 자료"))
class ACTION_ROGUELIKE_API UARRunWeaponPreviewDefinition : public UDataAsset
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="장착 자세", meta=(DisplayName="8방향 대기 자세",ToolTip="북쪽부터 시계 방향입니다. 위치와 크기는 플레이어 원본32도트 기준입니다.")) TArray<FARRunWeaponPreviewPose> Poses;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="장착 자세", meta=(DisplayName="초당 방향 전환 각도",ClampMin="90")) float TurnSpeed=900;
};
