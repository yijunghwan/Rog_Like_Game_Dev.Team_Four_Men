#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "Foundation/Combat/ARDamageTypes.h"
#include "Foundation/Combat/ARDotTypes.h"
#include "Foundation/Combat/ARStaggerTypes.h"
#include "Foundation/Status/ARStatusEffectTypes.h"
#include "ARCombatBlueprintLibrary.generated.h"

UCLASS()
class ACTION_ROGUELIKE_API UARCombatBlueprintLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	UFUNCTION(BlueprintPure, Category="AR|Combat", meta=(WorldContext="WorldContextObject"))
	static bool CanDamageTarget(const UObject* WorldContextObject, AActor* Attacker, AActor* Target, EARRequestResult& FailureReason);

	UFUNCTION(BlueprintCallable, Category="AR|Combat", meta=(WorldContext="WorldContextObject"))
	static FARCombatDamageResult ApplyCombatDamage(const UObject* WorldContextObject, const FARCombatDamageRequest& Request);

	UFUNCTION(BlueprintCallable, Category="AR|Combat", meta=(WorldContext="WorldContextObject"))
	static FARDotHandle ApplyDamageOverTime(const UObject* WorldContextObject, const FARDamageOverTimeSpec& Spec, bool& bSuccess, EARRequestResult& FailureReason);

	/** Opt-in DOT policies. Options override Spec.StackPolicy. Existing nodes are not migrated. */
	UFUNCTION(BlueprintCallable, Category="AR|Combat", meta=(WorldContext="WorldContextObject", DisplayName="Apply Damage Over Time (Options)", AutoCreateRefTerm="Options", Keywords="DOT Stack Refresh Preserve Tick"))
	static FARDotHandle ApplyDamageOverTimeWithOptions(const UObject* WorldContextObject, const FARDamageOverTimeSpec& Spec, const FARDotApplyOptions& Options, bool& bSuccess, EARRequestResult& FailureReason);

	UFUNCTION(BlueprintCallable, Category="AR|Combat", meta=(WorldContext="WorldContextObject"))
	static bool RemoveDamageOverTime(const UObject* WorldContextObject, FARDotHandle Handle);

	/** Stagger only. Internal name and active request fields are retained; groggy is applied by the damage request. */
	UFUNCTION(BlueprintCallable, Category="AR|Combat", meta=(DisplayName="Apply Stagger Damage", Keywords="Stagger Groggy legacy"))
	static FARStaggerResult ApplyStaggerAndGroggyDamage(const FARStaggerRequest& Request);

	/** Connect the damage result for stagger only. Legacy groggy outputs report the originating hit without applying it again. Non-Applied results do nothing. Repeated calls do not deduplicate stagger. */
	UFUNCTION(BlueprintCallable, Category="AR|Combat", meta=(DisplayName="Apply Stagger Damage From Result", Keywords="Stagger Groggy legacy", AutoCreateRefTerm="Source", AdvancedDisplay="Source,EffectName", CPP_Default_BaseStaggerDamage="0.0", CPP_Default_StaggerMultiplier="1.0", CPP_Default_EffectName="None"))
	static FARStaggerResult ApplyStaggerAndGroggyDamageFromResult(const FARCombatDamageResult& DamageResult, float BaseStaggerDamage, float StaggerMultiplier, const FARSourceInfo& Source, FName EffectName);

	UFUNCTION(BlueprintCallable, Category="AR|Combat")
	static FARSuperArmorHandle ApplySuperArmor(AActor* Target, const FARSuperArmorSpec& Spec, bool& bSuccess);

	UFUNCTION(BlueprintCallable, Category="AR|Combat")
	static bool RemoveSuperArmor(AActor* Target, FARSuperArmorHandle Handle);

	/** Guarantees that new crowd-control statuses have zero effective duration. */
	UFUNCTION(BlueprintCallable, Category="AR|Combat|CC Immunity")
	static FARCCImmunityHandle ApplyCCImmunity(AActor* Target, const FARCCImmunitySpec& Spec, bool& bSuccess);

	UFUNCTION(BlueprintCallable, Category="AR|Combat|CC Immunity")
	static bool RemoveCCImmunity(AActor* Target, FARCCImmunityHandle Handle);

	/** True while Target has any CC immunity (unstoppable). False when it has no status component. */
	UFUNCTION(BlueprintPure, Category="AR|Combat|CC Immunity")
	static bool IsCCImmunityActive(AActor* Target);

	/** DA-free stun/root. Duration is seconds (>0); tenacity is enabled by default. Respects CC immunity and same-tag longest-duration refresh. Stun requests action cancellation; Root cancels rolls only. Return Value is the status handle, usable with Remove Status Effect and On Status Removed. Applied Duration is this request's reduced duration, not the existing status's remaining time. */
	UFUNCTION(BlueprintCallable, Category="AR|Combat|CC", meta=(DisplayName="Apply Crowd Control", Keywords="CC Stun Root", AutoCreateRefTerm="Source", AdvancedDisplay="Source,FailureReason,AppliedDuration", CPP_Default_CCType="Stun", CPP_Default_Duration="1.0", CPP_Default_bAffectedByTenacity="true"))
	static FARStatusEffectHandle ApplyCrowdControl(AActor* Target, EARCrowdControlType CCType, float Duration, bool bAffectedByTenacity, bool& bSuccess, EARRequestResult& FailureReason, float& AppliedDuration, const FARSourceInfo& Source);
	/** 유물 재설계 v6 훅(2026-11-29, 사용자 허락): CC를 걸기 직전(대상, 종류, 시간, 막기). bBlock을 참으로 하면 걸지 않음. C++ 전용 */
	DECLARE_MULTICAST_DELEGATE_FourParams(FARPreApplyCrowdControlNative, AActor*, EARCrowdControlType, float, bool&);
	static FARPreApplyCrowdControlNative OnPreApplyCrowdControl;

	UFUNCTION(BlueprintCallable, Category="AR|Combat")
	static FARStatusEffectResult ApplyStatusEffect(AActor* Target, const FARStatusEffectRequest& Request);

	UFUNCTION(BlueprintCallable, Category="AR|Combat")
	static bool RemoveStatusEffect(AActor* Target, FARStatusEffectHandle Handle);
};
