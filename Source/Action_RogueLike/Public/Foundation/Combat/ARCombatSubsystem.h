#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "Foundation/Combat/ARDamageTypes.h"
#include "Foundation/Combat/ARDotTypes.h"
#include "ARCombatSubsystem.generated.h"

DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FARCombatResultEventSignature, AActor*, Subject, const FARCombatDamageResult&, Result);

struct FARActiveDotInstance
{
	FARDotHandle Handle;
	FARDamageOverTimeSpec Spec;
	TWeakObjectPtr<AActor> Attacker;
	TWeakObjectPtr<AActor> Target;
	FAROffensiveStatSnapshot LastOffensiveSnapshot;
	double ExpireAt = 0.0;
	double NextTickAt = 0.0;
	// Opt-in domain prevents legacy same-name refreshes from mutating configured instances.
	bool bUsesApplyOptions = false;
	FARDotApplyOptions ApplyOptions;
};

UCLASS()
class ACTION_ROGUELIKE_API UARCombatSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;

	UFUNCTION(BlueprintPure, Category="AR|Combat")
	bool CanDamageTarget(AActor* Attacker, AActor* Target, EARRequestResult& FailureReason) const;

	UFUNCTION(BlueprintCallable, Category="AR|Combat")
	FARCombatDamageResult ApplyCombatDamage(const FARCombatDamageRequest& Request);

	UFUNCTION(BlueprintCallable, Category="AR|Combat")
	FARDotHandle ApplyDamageOverTime(const FARDamageOverTimeSpec& Spec, bool& bSuccess, EARRequestResult& FailureReason);

	/** New optional policies; the legacy function and defaults are unchanged. */
	UFUNCTION(BlueprintCallable, Category="AR|Combat", meta=(DisplayName="Apply Damage Over Time (Options)", AutoCreateRefTerm="Options"))
	FARDotHandle ApplyDamageOverTimeWithOptions(const FARDamageOverTimeSpec& Spec, const FARDotApplyOptions& Options, bool& bSuccess, EARRequestResult& FailureReason);

	UFUNCTION(BlueprintCallable, Category="AR|Combat")
	bool RemoveDamageOverTime(FARDotHandle Handle);

	UFUNCTION(BlueprintCallable, Category="AR|Combat")
	int32 RemoveDamageOverTimeBySource(AActor* Target, EARModifierSourceCategory Category, FName SourceId, FName DotName = NAME_None);

	UFUNCTION(BlueprintCallable, Category="AR|Combat")
	int32 RemoveAllDamageOverTimeFromTarget(AActor* Target);

	UFUNCTION(BlueprintPure, Category="AR|Combat")
	int32 GetActiveDamageOverTimeCount(AActor* Target) const;

	/** 유물 재설계 v6 훅(2026-11-29, 사용자 허락): 피해 계산 전에 요청을 고칠 수 있음(확정 치명·추가 배율 등). C++ 전용 */
	DECLARE_MULTICAST_DELEGATE_OneParam(FARModifyDamageRequestNative, FARCombatDamageRequest&);
	FARModifyDamageRequestNative OnModifyDamageRequest;
	/** 유물 재설계 v6 훅(2026-11-29, 사용자 허락): 피해를 적용하기 직전(계산 끝, 아직 체력 변화 없음). FinalDamage를 0 이하로 하면 막힌 것으로 처리. C++ 전용 */
	DECLARE_MULTICAST_DELEGATE_TwoParams(FARPreApplyDamageNative, const FARCombatDamageRequest&, FARCombatDamageResult&);
	FARPreApplyDamageNative OnPreApplyDamage;
	UPROPERTY(BlueprintAssignable, Category="AR|Combat") FARCombatResultEventSignature OnDamageReceived;
	UPROPERTY(BlueprintAssignable, Category="AR|Combat") FARCombatResultEventSignature OnDamageHit;
	UPROPERTY(BlueprintAssignable, Category="AR|Combat") FARCombatResultEventSignature OnDamageEvaded;
	UPROPERTY(BlueprintAssignable, Category="AR|Combat") FARCombatResultEventSignature OnDamageBlocked;

private:
	FARCombatDamageResult ProcessDamageRequest(const FARCombatDamageRequest& InRequest, bool bSourceAlreadyValidated = false, double DamageTime = -1.0);
	void PruneDamageNameIntervals(double Now);
	FAROffensiveStatSnapshot CaptureOffensiveSnapshot(const AActor* Attacker, EARDamageDelivery Delivery, EARDamageAttribute Attribute) const;
	bool TryGetCombatTeam(const AActor* Actor, EARCombatTeam& OutTeam, bool& bOutCanBeTarget) const;
	void ApplyAbsorption(const FARCombatDamageRequest& Request, const FARCombatDamageResult& Result, const FAROffensiveStatSnapshot& Offense);
	bool IsRefreshDotDefinitionEqual(const FARDamageOverTimeSpec& A, const FARDamageOverTimeSpec& B) const;

	UPROPERTY(Transient) TArray<FARCombatDamageRequest> QueuedDamageRequests;
	TArray<FARActiveDotInstance> ActiveDots;
	TMap<TWeakObjectPtr<AActor>, double> AbsorptionRemainders;
	// Weak target identity prevents retaining actors or sharing windows with a reused actor address.
	TMap<TWeakObjectPtr<AActor>, TMap<FName, double>> DamageNameIntervals;
	FRandomStream CombatRandomStream;
	bool bProcessingDamage = false;

	UPROPERTY(EditAnywhere, Category="AR|Combat", meta=(ClampMin="1"))
	int32 MaxQueuedRequestsPerChain = 256;

	UPROPERTY(EditAnywhere, Category="AR|Combat", meta=(ClampMin="1"))
	int32 ActiveDotWarningThreshold = 512;

	UPROPERTY(EditAnywhere, Category="AR|Combat", meta=(ClampMin="1"))
	int32 CatchUpTickWarningThreshold = 32;
};
