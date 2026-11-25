#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "ARCameraFollowComponent.generated.h"

class USceneComponent;
class UCameraComponent;
class UARCameraBoundsComponent;
struct FMinimalViewInfo;

UCLASS(ClassGroup=(ARFoundation), meta=(BlueprintSpawnableComponent))
class ACTION_ROGUELIKE_API UARCameraFollowComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UARCameraFollowComponent();

	virtual void BeginPlay() override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

	void SetCameraAnchor(USceneComponent* InCameraAnchor);
	/** Called after the camera manager has populated its final view-target offset. */
	bool CorrectBoundedView(FMinimalViewInfo& View) const;

	UFUNCTION(BlueprintCallable, Category="AR|Camera") void SnapToTarget();
	UFUNCTION(BlueprintCallable, Category="카메라|경계", meta=(DisplayName="카메라 경계 지정", ToolTip="방 템플릿의 카메라 경계 박스를 전달합니다. 비우면 경계 제한만 해제합니다. 현재 확대율은 유지합니다."))
	void SetCameraBounds(UARCameraBoundsComponent* Bounds, bool bSnap = true);
	UFUNCTION(BlueprintPure, Category="카메라|경계", meta=(DisplayName="현재 카메라 경계"))
	UARCameraBoundsComponent* GetCameraBounds() const;
	UFUNCTION(BlueprintCallable, Category="카메라|확대·축소", meta=(DisplayName="카메라 휠 확대·축소", ToolTip="양수는 확대, 음수는 축소입니다. UI·일시정지·다른 카메라 사용 중에는 적용하지 않습니다."))
	bool AddZoomInput(float WheelDelta);
	UFUNCTION(BlueprintPure, Category="카메라|확대·축소", meta=(DisplayName="목표 시야 가로폭"))
	float GetTargetViewWidth() const { return TargetViewWidth; }
	UFUNCTION(BlueprintPure, Category="카메라|경계", meta=(DisplayName="현재 시야가 경계 안에 들어가는가", ToolTip="시야보다 작은 박스에서는 False입니다. 해당 축은 중앙에 고정되지만 바깥 여백이 보일 수 있습니다."))
	bool DoesViewFitBounds() const { return bViewFitsBounds; }

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="AR|Camera", meta=(ClampMin="0.0")) float BaseFollowSpeed = 5.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="AR|Camera", meta=(ClampMin="0.0")) float AccelerationStartDistance = 150.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="AR|Camera", meta=(ClampMin="0.0")) float DistanceSpeedMultiplier = 0.025f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="AR|Camera", meta=(ClampMin="0.0")) float MaximumFollowSpeed = 18.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="AR|Camera", meta=(ClampMin="0.0")) float SnapDistance = 1200.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="AR|Camera") float CameraHeight = 2000.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="카메라|추종", meta=(DisplayName="추종 기준 보정", Units="cm", ToolTip="액터 위치에 더한 지점을 따라갑니다. 판정 중심(액터 위치)이 보이는 몸 중심과 다를 때 화면 구도를 몸 기준으로 유지합니다. 기본 0."))
	FVector FollowTargetOffset = FVector::ZeroVector;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="카메라|추종", meta=(DisplayName="데드존 반지름", ClampMin="0.0", UIMin="0.0", Units="cm", ToolTip="카메라 추종 중심의 지면 XY 원형 반경입니다. 안에서는 수평 위치를 유지하고 밖에서는 원의 가장자리까지 부드럽게 따라갑니다.0은 중앙 추종입니다. 방 경계와 먼 거리 즉시 이동은 우선 적용됩니다."))
	float DeadZoneRadius = 100.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="카메라|확대·축소", meta=(DisplayName="휠 확대·축소 허용"))
	bool bAllowMouseWheelZoom = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="카메라|확대·축소", meta=(DisplayName="기본 시야 가로폭", ClampMin="0.0", Units="cm", ToolTip="플레이 시작 때 한 번 적용합니다.0이면 기존 TopDownCamera의 Ortho Width를 사용합니다. 방 이동 시 초기화하지 않습니다."))
	float DefaultViewWidth = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="카메라|확대·축소", meta=(DisplayName="최소 시야 가로폭", ClampMin="1.0", Units="cm", ToolTip="최대로 확대했을 때의 가로 길이입니다."))
	float MinimumViewWidth = 768.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="카메라|확대·축소", meta=(DisplayName="최대 시야 가로폭", ClampMin="1.0", Units="cm", ToolTip="최대로 축소했을 때의 가로 길이입니다. 방 크기에 따라 자동 변경하지 않습니다."))
	float MaximumViewWidth = 3072.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="카메라|확대·축소", meta=(DisplayName="휠 한 칸당 변화량", ClampMin="0.0", Units="cm"))
	float WheelStep = 128.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="카메라|확대·축소", meta=(DisplayName="확대·축소 전환 속도", ClampMin="0.0", ToolTip="클수록 빠릅니다.0은 즉시 전환합니다."))
	float ZoomInterpolationSpeed = 8.f;

	float ClampViewWidth(float Width) const;

private:
	UCameraComponent* FindCamera() const;
	void UpdateZoom(float DeltaTime);
	FVector ConstrainLocation(const FVector& DesiredLocation);
	UPROPERTY(Transient) TObjectPtr<USceneComponent> CameraAnchor;
	UPROPERTY(Transient) TWeakObjectPtr<UARCameraBoundsComponent> CameraBounds;
	float TargetViewWidth = 0.f;
	bool bZoomInitialized = false;
	bool bUsingOrthoZoom = false;
	bool bViewFitsBounds = true;
	bool bOriginalOverrideAspectAxis = false;
	uint8 OriginalAspectAxis = 0;
};

