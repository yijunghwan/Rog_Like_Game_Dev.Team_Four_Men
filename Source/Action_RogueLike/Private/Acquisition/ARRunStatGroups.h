#pragma once
#include "Foundation/Core/ARFoundationTypes.h"
// UI grouping only: no stat IDs, calculations, or gameplay rules are changed.
// 0.10.0.7: StaggerPower is shown as "경직 피해 증가" in the 증폭 group (percentage via IsPercentage).
namespace ARRunStatGroups
{
struct FGroup { const TCHAR* Name; TArray<EARStatType> Types; };
inline const TArray<EARStatType>& Primary() { static const TArray<EARStatType> Value={EARStatType::MaxHealth,EARStatType::MaxMana,EARStatType::MaxStamina,EARStatType::AttackPower,EARStatType::SpellPower,EARStatType::PhysicalDefense,EARStatType::FireDefense,EARStatType::MagicDefense,EARStatType::AttackSpeed,EARStatType::MoveSpeed,EARStatType::CriticalChance,EARStatType::CriticalDamage}; return Value; }
inline const TArray<FGroup>& Details() { static const TArray<FGroup> Value={
{TEXT("체력"),{EARStatType::MaxHealth,EARStatType::RecoveryPower,EARStatType::Absorption}},
{TEXT("마나·스킬"),{EARStatType::MaxMana,EARStatType::ManaRecoveryPerSecond,EARStatType::CooldownReduction}},
{TEXT("스태미나"),{EARStatType::MaxStamina,EARStatType::StaminaRecoveryPerSecond,EARStatType::StaminaRecoveryDelay,EARStatType::RollStaminaCost}},
{TEXT("공격"),{EARStatType::AttackPower,EARStatType::SpellPower,EARStatType::AttackSpeed,EARStatType::Range,EARStatType::CriticalChance,EARStatType::CriticalDamage,EARStatType::DefensePenetration}},
{TEXT("증폭"),{EARStatType::OverallDamageAmplification,EARStatType::DirectDamageAmplification,EARStatType::DamageOverTimeAmplification,EARStatType::PhysicalDamageAmplification,EARStatType::FireDamageAmplification,EARStatType::MagicDamageAmplification,EARStatType::StaggerPower}},
{TEXT("방어"),{EARStatType::PhysicalDefense,EARStatType::FireDefense,EARStatType::MagicDefense,EARStatType::OverallDamageReduction,EARStatType::DirectDamageReduction,EARStatType::DamageOverTimeReduction,EARStatType::PhysicalDamageReduction,EARStatType::FireDamageReduction,EARStatType::MagicDamageReduction}},
{TEXT("이동·회피·저항"),{EARStatType::MoveSpeed,EARStatType::RollDistance,EARStatType::RollSpeed,EARStatType::RollCooldown,EARStatType::Evasion,EARStatType::Tenacity,EARStatType::StaggerResistance,EARStatType::RollEvasionDuration}},
{TEXT("저주"),{EARStatType::OverallDamageTakenIncrease,EARStatType::DirectDamageTakenIncrease,EARStatType::DamageOverTimeTakenIncrease,EARStatType::PhysicalDamageTakenIncrease,EARStatType::FireDamageTakenIncrease,EARStatType::MagicDamageTakenIncrease}},
{TEXT("기타"),{EARStatType::Luck,EARStatType::MaxConsumableSlots,EARStatType::MaxPassiveRelicCount,EARStatType::Money}},
}; return Value; }
inline bool IsPercentage(EARStatType T)
{
 const auto& G=Details();return G[4].Types.Contains(T)||G[7].Types.Contains(T)||(G[5].Types.Contains(T)&&T!=EARStatType::PhysicalDefense&&T!=EARStatType::FireDefense&&T!=EARStatType::MagicDefense)||T==EARStatType::AttackSpeed||T==EARStatType::CriticalChance||T==EARStatType::CriticalDamage||T==EARStatType::DefensePenetration||T==EARStatType::Evasion||T==EARStatType::Tenacity||T==EARStatType::CooldownReduction;
}
}
