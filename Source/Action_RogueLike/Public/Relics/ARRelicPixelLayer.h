#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Subsystems/WorldSubsystem.h"
#include "Relics/ARRelicPixelCanvas.h"
#include "ARRelicPixelLayer.generated.h"

class UStaticMeshComponent;
class UTexture2D;
class UMaterialInstanceDynamic;

/** 유물 픽셀 그림판의 층(HTML 그리기 순서): 바닥층 = 모든 캐릭터 아래(HTML under·장판), 위층 = 모든 캐릭터 위(HTML over·투사체·입자·효과) */
UENUM(BlueprintType)
enum class EARRelicPixelLayerKind : uint8
{
	Ground,
	Over
};

DECLARE_MULTICAST_DELEGATE_OneParam(FARRelicPixelPaint, class AARRelicPixelLayer& /*Layer*/);

/**
 * 유물 픽셀 그림판 한 층. 카메라 시야를 덮는 32px/m(1px = 3.125cm) 버퍼를 매 프레임 지우고 칠한 뒤 텍스처로 올려
 * 바닥과 나란한 판에 보인다. 판의 위치는 3.125cm 격자에 맞춰 캐릭터·타일 그림과 픽셀이 어긋나지 않게 한다.
 * 화면 오른쪽 = 월드 +Y, 화면 아래 = 월드 -X(카메라 피치 -90).
 */
UCLASS(NotBlueprintable, NotPlaceable)
class ACTION_ROGUELIKE_API AARRelicPixelLayer : public AActor
{
	GENERATED_BODY()

public:
	AARRelicPixelLayer();
	virtual void Tick(float DeltaSeconds) override;

	static constexpr double UnitsPerPixel = 3.125;

	void SetupLayer(EARRelicPixelLayerKind InLayer, double InZ);
	EARRelicPixelLayerKind GetLayer() const { return Layer; }

	/** 월드 위치(XY) → 이 층 버퍼의 픽셀 좌표(HTML 캔버스 좌표와 같은 방향) */
	FVector2D WorldToPixel(const FVector& World) const;
	/** 버퍼 픽셀 좌표 → 월드 위치(Z는 층 높이) */
	FVector PixelToWorld(const FVector2D& Pixel) const;

	FARRelicPixelBuffer& GetBuffer() { return Buffer; }
	/** 시연 좌표(월드 고정: X = 월드 Y / 3.125, Y = -월드 X / 3.125)를 이 층 버퍼 좌표로 옮기는 정수 이동량 */
	FIntPoint GetDemoOffset() const { return FIntPoint(-(int32)FMath::RoundToDouble(OriginY / UnitsPerPixel), (int32)FMath::RoundToDouble(OriginX / UnitsPerPixel)); }
	/** 매 프레임 버퍼를 지운 다음 불린다. 여기서 칠한다 */
	FARRelicPixelPaint OnPaint;

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
	bool UpdatePlacement();
	void EnsureTexture();
	void Upload();

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UStaticMeshComponent> Plane;
	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Texture;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> Material;

	EARRelicPixelLayerKind Layer = EARRelicPixelLayerKind::Over;
	double LayerZ = 400.0;
	/** 버퍼 (0,0) 픽셀의 왼쪽 위 모서리 월드 좌표: X = 화면 위쪽 끝, Y = 화면 왼쪽 끝 */
	double OriginX = 0.0;
	double OriginY = 0.0;
	FARRelicPixelBuffer Buffer;
	TArray<FColor> UploadScratch;
};

/** 유물 픽셀 그림판 층을 필요할 때 만들어 주는 서브시스템(게임 월드에서만) */
UCLASS()
class ACTION_ROGUELIKE_API UARRelicPixelSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;

	/** 층을 돌려준다(없으면 만든다) */
	AARRelicPixelLayer* GetLayer(EARRelicPixelLayerKind Layer);

private:
	void PaintTestPattern(AARRelicPixelLayer& Layer);

	UPROPERTY(Transient)
	TObjectPtr<AARRelicPixelLayer> GroundLayer;
	UPROPERTY(Transient)
	TObjectPtr<AARRelicPixelLayer> OverLayer;
	FDelegateHandle TestGroundHandle;
	FDelegateHandle TestOverHandle;
	double TestTime = 0.0;
};
