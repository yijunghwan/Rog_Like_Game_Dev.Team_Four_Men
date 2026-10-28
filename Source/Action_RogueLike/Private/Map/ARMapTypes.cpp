#include "Map/ARMapTypes.h"

FARMapFailure FARMapFailure::Make(FName InCode, const FString& Text, FName InSubject)
{
	FARMapFailure Result;
	Result.Code = InCode; Result.Message = FText::FromString(Text); Result.Subject = InSubject;
	return Result;
}

bool FARMapLayoutResult::IsConnected(FIntPoint A, FIntPoint B) const
{
	return Edges.ContainsByPredicate([&](const FARMapEdge& Edge) { return Edge.Joins(A, B); });
}

FName FARMapRoomKey::ToName() const
{
	return bCheckpoint ? FName(*FString::Printf(TEXT("Checkpoint_%s"), *CheckpointId.ToString()))
		: FName(*FString::Printf(TEXT("Grid_%d_%d"), Coord.X, Coord.Y));
}
