#pragma once

#include "CoreMinimal.h"
#include "UObject/StructOnScope.h"
#include "UObject/UnrealType.h"

// A single adapter boundary for the existing BP-only room assets. Missing members fail closed.
namespace ARMapLegacy
{
class FCall
{
	UObject* Object;
	UFunction* Function;
	TUniquePtr<FStructOnScope> Data;
public:
	FCall(UObject* InObject, FName Name) : Object(InObject), Function(IsValid(InObject) ? InObject->FindFunction(Name) : nullptr)
	{ if (Function) Data = MakeUnique<FStructOnScope>(Function); }
	template<class T> bool Value(FName Name, const T& V)
	{
		FProperty* P = Function ? Function->FindPropertyByName(Name) : nullptr;
		if (!P || P->GetSize() != sizeof(T)) return false;
		P->CopyCompleteValue(P->ContainerPtrToValuePtr<void>(Data->GetStructMemory()), &V); return true;
	}
	bool Byte(FName Name, uint8 V)
	{
		FProperty* P = Function ? Function->FindPropertyByName(Name) : nullptr;
		if (auto* Enum = CastField<FEnumProperty>(P)) { Enum->GetUnderlyingProperty()->SetIntPropertyValue(Enum->ContainerPtrToValuePtr<void>(Data->GetStructMemory()),uint64(V)); return true; }
		if (auto* Numeric = CastField<FNumericProperty>(P)) { Numeric->SetIntPropertyValue(P->ContainerPtrToValuePtr<void>(Data->GetStructMemory()),uint64(V)); return true; }
		return false;
	}
	bool Invoke() { if (!Function || !IsValid(Object)) return false; Object->ProcessEvent(Function,Data->GetStructMemory()); return true; }
	template<class T> bool Read(FName Name,T& V) const
	{
		FProperty* P = Function ? Function->FindPropertyByName(Name) : nullptr;
		if (!P || P->GetSize() != sizeof(T)) return false;
		P->CopyCompleteValue(&V,P->ContainerPtrToValuePtr<void>(Data->GetStructMemory())); return true;
	}
};
inline bool Object(UObject* Target, FName Name, UObject* Value)
{
	FObjectPropertyBase* P = Target ? FindFProperty<FObjectPropertyBase>(Target->GetClass(),Name) : nullptr;
	if (!P || (Value && !Value->IsA(P->PropertyClass))) return false;
	P->SetObjectPropertyValue_InContainer(Target,Value); return true;
}
inline UObject* Object(UObject* Target,FName Name)
{
	const auto* P = Target ? FindFProperty<FObjectPropertyBase>(Target->GetClass(),Name) : nullptr;
	return P ? P->GetObjectPropertyValue_InContainer(Target) : nullptr;
}
template<class T> bool Set(UObject* Target,FName Name,const T& Value)
{
	FProperty* P = Target ? Target->GetClass()->FindPropertyByName(Name) : nullptr;
	if (!P || P->GetSize() != sizeof(T)) return false;
	P->CopyCompleteValue(P->ContainerPtrToValuePtr<void>(Target),&Value); return true;
}
inline bool Bool(UObject* Target,FName Name,bool Value)
{
	auto* P = Target ? FindFProperty<FBoolProperty>(Target->GetClass(),Name) : nullptr;
	if (!P) return false; P->SetPropertyValue_InContainer(Target,Value); return true;
}
}
