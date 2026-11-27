#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "ARYSortComponent.generated.h"

class USceneComponent;
class APawn;

/**
 * 'Y 정렬' 부품. 화면 위쪽이 월드 +X인 탑뷰에서 정렬 기준값(기본: 그림 발)이 작을수록(화면 아래) 앞에 그린다.
 * 직교 카메라라 그림을 월드 Z로만 옮겨 깊이로 앞뒤를 정한다(화면 위치·크기 불변).
 * 정렬 Z는 모든 액터 틱이 끝난 뒤 더하고 다음 프레임 액터 틱 직전에 빼서, BP가 읽고 쓰는 그림 Z에는 섞이지 않는다.
 * 플레이어 0번의 기준값을 0으로 두는 상대 방식이라 플레이어 몸·칼·상태 레이어의 Z는 바뀌지 않는다.
 */
UCLASS(ClassGroup=(AR), meta=(BlueprintSpawnableComponent, DisplayName="Y 정렬"))
class ACTION_ROGUELIKE_API UARYSortComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UARYSortComponent();

	/** 그림 발을 기준으로 쓴다. 캐릭터: 현재 플립북 첫 프레임 실제 그림의 화면 아래 끝(플립북이 바뀔 때 다시 잼). 그 밖: 지금 보이는 대상 그림 범위의 화면 아래 끝. 우선 적용. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="AR|Y 정렬", meta=(DisplayName="그림 발 사용"))
	bool bUseSpriteFeet = true;

	/** 그림 발을 쓰지 않을 때: 루트가 캡슐이면 캡슐 화면 아래쪽 끝(X − 반지름). 끄면 액터 위치 + 기준점 보정. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="AR|Y 정렬", meta=(DisplayName="캡슐 아래 끝 사용"))
	bool bUseCapsuleBottom = true;

	/** 캡슐을 쓰지 않을 때 액터 위치에 더하는 기준점(cm, 월드). 소품의 바닥 접점을 지정한다. 예: (-150,0,0) = 화면 아래로 1.5m. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="AR|Y 정렬", meta=(DisplayName="기준점 보정"))
	FVector SortPointOffset = FVector::ZeroVector;

	/** 기준값 1cm 차이당 Z 이동량(cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="AR|Y 정렬", meta=(DisplayName="cm당 깊이", ClampMin="0.001"))
	float DepthPerCentimeter = 0.05f;

	/** Z 이동 상한(cm, ±). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="AR|Y 정렬", meta=(DisplayName="최대 깊이", ClampMin="0"))
	float MaxDepth = 30.0f;


	/** 플레이어와 기준값이 다르면 최소한 이만큼(cm) 앞뒤로 띄운다. 플레이어에 붙은 칼(+2)·상태 레이어(±1~2)까지 한 덩어리로 가리기 위함. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="AR|Y 정렬", meta=(DisplayName="최소 깊이", ClampMin="0"))
	float MinDepth = 3.0f;

	/** 켜면 대상 그림의 상대 Z를 직접 옮긴다. 끄면 값만 계산한다(그림 위치를 스스로 정하는 액터용). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="AR|Y 정렬", meta=(DisplayName="그림 자동 이동"))
	bool bApplyToTargets = true;

	/** 켜면 그림 높이를 플레이어 기준으로 맞춘다. 캐릭터: 액터 높이 차 보정. 줍기·상자 등: 그림 기본 높이를 플레이어(캐릭터 그림 기본 Z)와 같게. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="AR|Y 정렬", meta=(DisplayName="플레이어 높이에 맞춤"))
	bool bMatchPlayerHeight = true;

	/** 반투명 그림(줍기·상자 등)은 반투명끼리 깊이보다 정렬 우선순위가 먼저라, 플레이어보다 앞이면 원래 값 + 이 폭, 뒤면 − 이 폭으로 둔다.
	 *  플레이어 칼(방향에 따라 −5~6)이 늘 플레이어 층 안에 남도록 칼 범위보다 크게. 캐릭터가 아닌 액터에만 적용. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="AR|Y 정렬", meta=(DisplayName="반투명 앞뒤 우선순위 폭", ClampMin="0"))
	int32 TranslucentLayerShift = 30;

	/** 깊이 부호에 따른 반투명 정렬 우선순위(앞: 원래 + 폭, 뒤: 원래 − 폭, 같으면 원래). 시설 NPC 소품도 사용. */
	static int32 LayeredPriority(int32 OriginalPriority, double DepthOffset, int32 Shift);

	/** 정렬 기준값(cm). 작을수록 앞. */
	UFUNCTION(BlueprintPure, Category="AR|Y 정렬")
	double GetSortKey() const;

	/** 플레이어 기준 Z 이동량(cm). 양수 = 플레이어보다 앞. */
	UFUNCTION(BlueprintPure, Category="AR|Y 정렬")
	float GetDepthOffset() const;

	/** 옮길 그림을 직접 지정한다(비우면 BeginPlay에서 자동: 캐릭터는 몸 그림, 그 밖에는 루트 바로 아래 Paper2D 그림). */
	UFUNCTION(BlueprintCallable, Category="AR|Y 정렬")
	void SetTargets(const TArray<USceneComponent*>& NewTargets);

	static float ComputeDepthOffset(double SortKey, double ReferenceKey, float DepthPerCentimeter, float MaxDepth, float MinDepth = 0.0f);

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
	double ReferenceKey() const;
	/** bClear: 정렬 값 없이 원래 Z로. bValueOnly: 상대 Z 값만 바꾸고 그리기 위치 갱신은 하지 않는다(틱 전 빼기 단계). */
	void Apply(bool bClear, bool bValueOnly = false);
	const APawn* ReferencePawn(const UARYSortComponent** OutReference) const;
	float HeightCompensation(int32 Index) const;
	void HandlePreActorTick(UWorld* World, ELevelTick TickType, float DeltaSeconds);
	void HandlePostActorTick(UWorld* World, ELevelTick TickType, float DeltaSeconds);

	mutable TWeakObjectPtr<const APawn> CachedPlayer;
	mutable TWeakObjectPtr<const UARYSortComponent> CachedReference;
	FDelegateHandle PreTickHandle;
	FDelegateHandle PostTickHandle;

	UPROPERTY(Transient) TArray<TObjectPtr<USceneComponent>> Targets;
	TArray<double> BaseZ;
	mutable TWeakObjectPtr<const class UPaperFlipbook> MeasuredFlipbook;
	mutable double FootOffsetX = 0.0;
	mutable bool bFootValid = false;
	TArray<double> InitialZ;
	TArray<int32> OriginalPriority; // INDEX_NONE = 반투명 우선순위를 건드리지 않음
	TArray<float> AppliedZ;
	bool bAnyApplied = false;
};
