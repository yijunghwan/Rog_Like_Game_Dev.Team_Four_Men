#include "ARMapStateSnapshot.h"
#include "Components/ActorComponent.h"
#include "GameFramework/Actor.h"
#include "UObject/UnrealType.h"

namespace ARMapState
{
namespace
{
bool CheckObject(const UObject* Object,const UARMapActorState* Root,TSet<const UObject*>& Seen);
bool CheckProperty(const FProperty* P,const void* Value,const UARMapActorState* Root,TSet<const UObject*>& Seen)
{
	if (const auto* Object = CastField<FObjectPropertyBase>(P))
		return CheckObject(Object->GetObjectPropertyValue(Value),Root,Seen);
	if (const auto* Struct = CastField<FStructProperty>(P))
	{
		for (TFieldIterator<FProperty> It(Struct->Struct); It; ++It)
			if (!CheckProperty(*It,It->ContainerPtrToValuePtr<void>(Value),Root,Seen)) return false;
	}
	if (const auto* Array = CastField<FArrayProperty>(P))
	{
		FScriptArrayHelper H(Array,Value);
		for (int32 I = 0; I < H.Num(); ++I) if (!CheckProperty(Array->Inner,H.GetRawPtr(I),Root,Seen)) return false;
	}
	if (const auto* Map = CastField<FMapProperty>(P))
	{
		FScriptMapHelper H(Map,Value);
		for (int32 I = 0; I < H.GetMaxIndex(); ++I) if (H.IsValidIndex(I))
			if (!CheckProperty(Map->KeyProp,H.GetKeyPtr(I),Root,Seen) || !CheckProperty(Map->ValueProp,H.GetValuePtr(I),Root,Seen)) return false;
	}
	if (const auto* Set = CastField<FSetProperty>(P))
	{
		FScriptSetHelper H(Set,Value);
		for (int32 I = 0; I < H.GetMaxIndex(); ++I) if (H.IsValidIndex(I) && !CheckProperty(Set->ElementProp,H.GetElementPtr(I),Root,Seen)) return false;
	}
	return true;
}
bool CheckObject(const UObject* Object,const UARMapActorState* Root,TSet<const UObject*>& Seen)
{
	if (!Object) return true;
	if (Object->IsA<AActor>() || Object->IsA<UActorComponent>()) return false;
	if (Object->IsA<UClass>() || Object->IsAsset()) return true;
	if (!Object->IsA<UARMapActorState>() || (Object != Root && !Object->IsIn(Root))) return false;
	if (Seen.Contains(Object)) return true;
	Seen.Add(Object);
	for (TFieldIterator<FProperty> It(Object->GetClass()); It; ++It)
		if (!CheckProperty(*It,It->ContainerPtrToValuePtr<void>(Object),Root,Seen)) return false;
	return true;
}
}
bool Validate(const UARMapActorState* State)
{
	TSet<const UObject*> Seen; return State && CheckObject(State,State,Seen);
}
}
