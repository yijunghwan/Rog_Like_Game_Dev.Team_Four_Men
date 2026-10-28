#pragma once

#include "CoreMinimal.h"
#include "Map/ARMapTypes.h"
#include <atomic>

class UARMapFloorDefinition;
class UARMapRoomDefinition;

// These snapshots contain no UObject pointers; only the game thread reads the DAs.
struct FARMapVariantInput
{
	FName Id;
	FARMapDistanceRule Distance;
	int32 MinCount = 1;
	int32 MaxCount = MAX_int32;
	int32 EntranceMask = 15;
};
struct FARMapCandidateInput { int32 Variant = INDEX_NONE; double Weight = 1; };
struct FARMapGroupInput
{
	FName Id;
	double Weight = 1;
	FARMapDistanceRule Distance;
	EARMapConnectionRule Connection = EARMapConnectionRule::Any;
	int32 MaxCount = MAX_int32;
	TArray<FARMapCandidateInput> Candidates;
};
struct FARMapRequirementInput { int32 Group = INDEX_NONE; int32 Variant = INDEX_NONE; int32 Count = 1; };
struct FARMapGenerationInput
{
	int64 Seed = 0;
	int32 TotalRooms = 15;
	int32 StartVariant = 0;
	FARMapGenerationSettings Settings;
	TArray<FARMapVariantInput> Variants;
	TArray<FARMapGroupInput> Groups;
	TArray<FARMapRequirementInput> Requirements;
};

struct ACTION_ROGUELIKE_API FARMapRandom
{
	explicit FARMapRandom(uint64 InSeed) : State(InSeed) {}
	uint64 State;
	static uint64 Mix(uint64 Value);
	uint64 Next();
	double Unit();
	int32 Index(int32 Count);
	int32 Weighted(const TArray<double>& Weights);
	template<class T> void Shuffle(TArray<T>& Values)
	{
		for (int32 I = Values.Num() - 1; I > 0; --I) Values.Swap(I, Index(I + 1));
	}
};

class ACTION_ROGUELIKE_API FARMapLayoutGenerator
{
public:
	static bool MakeInput(const UARMapFloorDefinition* Floor, int64 Seed, FARMapGenerationInput& Out,
		TArray<UARMapRoomDefinition*>& VariantAssets, FARMapFailure& Failure);
	static FARMapLayoutResult Generate(const FARMapGenerationInput& Input, const std::atomic_bool* Cancel = nullptr);
	static bool Validate(const FARMapGenerationInput& Input, const FARMapLayoutResult& Result, FARMapFailure& Failure);
	static int32 DirectionMask(FIntPoint Delta);
};
