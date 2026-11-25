#include "Acquisition/ARRunDescription.h"
#include "Acquisition/ARRunUIStyle.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Foundation/Items/ARLoadoutItemInstance.h"
#include "Internationalization/Regex.h"
#include "GameFramework/Actor.h"

namespace ARRunDescriptionPrivate
{
FString Key(const FString& V) { return V.TrimStartAndEnd().ToLower(); }
FString Escape(FString V) { return V.Replace(TEXT("&"),TEXT("&amp;")).Replace(TEXT("<"),TEXT("&lt;")).Replace(TEXT(">"),TEXT("&gt;")); }
bool PositiveInteger(const FString& V,int32& Number)
{
	if (V.IsEmpty() || V.Len()>10) return false;
	Number=0;
	for (const TCHAR C:V) { if (C<TEXT('0') || C>TEXT('9') || Number>(MAX_int32-(C-TEXT('0')))/10) return false; Number=Number*10+C-TEXT('0'); }
	return Number>0;
}
struct FToken { FString Name; TMap<FString,FString> Attrs; int32 End=0; bool bClosing=false,bSelf=false; };

// Deliberately small grammar. No free HTML, links, expressions or executable content.
bool Read(const FString& V,int32 At,FToken& Out)
{
	if (V.Mid(At,3)==TEXT("</>")) { Out={}; Out.bClosing=true; Out.End=At+3; return true; }
	const int32 End=V.Find(TEXT(">"),ESearchCase::CaseSensitive,ESearchDir::FromStart,At+1);
	if (End==INDEX_NONE || End-At>1024) return false;
	FString Header=V.Mid(At+1,End-At-1); Out={}; Out.End=End+1;
	Out.bSelf=Header.EndsWith(TEXT("/")); if (Out.bSelf) Header.LeftChopInline(1);
	FRegexMatcher Name(FRegexPattern(TEXT("^([\\w.-]+)")),Header);
	if (!Name.FindNext()) return false;
	Out.Name=Name.GetCaptureGroup(1); int32 Pos=Name.GetMatchEnding();
	while (Pos<Header.Len())
	{
		if (!FChar::IsWhitespace(Header[Pos])) return false;
		while (Pos<Header.Len() && FChar::IsWhitespace(Header[Pos])) ++Pos;
		if (Pos==Header.Len()) break;
		FRegexMatcher Attr(FRegexPattern(TEXT("^([\\w.-]+)=\"([^\"<>]*)\"")),Header.Mid(Pos));
		if (!Attr.FindNext() || Out.Attrs.Contains(Attr.GetCaptureGroup(1))) return false;
		Out.Attrs.Add(Attr.GetCaptureGroup(1),Attr.GetCaptureGroup(2)); Pos+=Attr.GetMatchEnding();
	}
	return true;
}
bool Closing(const FString& V,int32 Start,int32& Begin,int32& End)
{
	int32 Depth=1,At=Start;
	while (At<V.Len())
	{
		const int32 Next=V.Find(TEXT("<"),ESearchCase::CaseSensitive,ESearchDir::FromStart,At);
		if (Next==INDEX_NONE) return false;
		FToken T; if (!Read(V,Next,T)) { At=Next+1; continue; }
		if (T.bClosing && --Depth==0) { Begin=Next; End=T.End; return true; }
		if (!T.bClosing && !T.bSelf && ++Depth>32) return false;
		At=T.End;
	}
	return false;
}
struct FRenderer
{
	const UARRunUIStyle* Style;
	const ARRunDescription::FTagCounts& Counts;
	bool bPlain;
	FString Emit(const FString& V,const FString& Color) const
	{
		if (bPlain) return V;
		const FString Safe=Escape(V);
		return Style && !Color.IsEmpty() && !V.IsEmpty()?FString::Printf(TEXT("<%s>%s</>"),*Color,*Safe):Safe;
	}
	int32 Count(const FString& Tag) const { return FMath::Max(0,Counts.FindRef(Key(Tag))); }
	FString Render(const FString& V,int32 Depth=0,const FString& Color=FString(),bool bCondition=false) const
	{
		if (Depth>8) return Emit(V,Color);
		FString Result; int32 At=0;
		while (At<V.Len())
		{
			const int32 Next=V.Find(TEXT("<"),ESearchCase::CaseSensitive,ESearchDir::FromStart,At);
			if (Next==INDEX_NONE) { Result+=Emit(V.Mid(At),Color); break; }
			Result+=Emit(V.Mid(At,Next-At),Color);
			FToken T;
			if (!Read(V,Next,T) || T.bClosing) { Result+=Emit(TEXT("<"),Color); At=Next+1; continue; }
			int32 BodyEnd=T.End,FullEnd=T.End;
			if (!T.bSelf && !Closing(V,T.End,BodyEnd,FullEnd)) { Result+=Emit(V.Mid(Next,T.End-Next),Color); At=T.End; continue; }
			const FString Literal=V.Mid(Next,FullEnd-Next);
			const auto* Tag=T.Attrs.Find(TEXT("태그"));
			// Inventory detail replaces this with provided stats before formatting; anywhere else it is not shown.
			if (T.Name==TEXT("제공스탯") && T.bSelf && T.Attrs.IsEmpty()) {}
			else if (T.Name==TEXT("세트개수") && T.bSelf && T.Attrs.Num()==1 && Tag && !Key(*Tag).IsEmpty())
				Result+=Emit(FString::FromInt(Count(*Tag)),Color);
			else if (T.Name==TEXT("세트") && !T.bSelf && T.Attrs.Num()==2 && Tag && !Key(*Tag).IsEmpty())
			{
				const auto* Minimum=T.Attrs.Find(TEXT("필요")); int32 N=0;
				if (Minimum && PositiveInteger(*Minimum,N))
					Result+=Render(V.Mid(T.End,BodyEnd-T.End),Depth+1,Count(*Tag)>=N?TEXT("세트활성"):TEXT("세트미활성"),true);
				else Result+=Emit(Literal,Color);
			}
			else if (T.Name==TEXT("img") && T.bSelf && T.Attrs.Num()==1 && T.Attrs.Contains(TEXT("id")))
			{
				const FString Id=T.Attrs[TEXT("id")]; const auto* Icon=Style?Style->DescriptionIcons.Find(FName(Id)):nullptr;
				if (!bPlain && Style && Icon && Icon->Image) Result+=FString::Printf(TEXT("<img id=\"%s\"/>"),*Escape(Id));
				else Result+=Emit(Icon && !Icon->Label.IsEmpty()?Icon->Label.ToString():Id,Color);
			}
			else if (!T.bSelf && T.Attrs.IsEmpty() && Style && (Style->DescriptionColors.Contains(FName(T.Name)) || T.Name==TEXT("세트활성") || T.Name==TEXT("세트미활성")))
				Result+=Render(V.Mid(T.End,BodyEnd-T.End),Depth+1,bCondition?Color:T.Name,bCondition);
			else Result+=Emit(Literal,Color);
			At=FullEnd;
		}
		return Result;
	}
};
}

ARRunDescription::FTagCounts ARRunDescription::Collect(AActor* Viewer)
{
	FTagCounts Counts; const auto* Loadout=IsValid(Viewer)?Viewer->FindComponentByClass<UARLoadoutComponent>():nullptr;
	if (!Loadout) return Counts;
	TArray<UARLoadoutItemInstance*> Items=Loadout->GetPassiveRelics(); Items.Append(Loadout->GetActiveRelics());
	TSet<const UARItemDefinition*> Seen;
	for (const auto* Item:Items) if (IsValid(Item) && Item->IsRegistered())
	{
		const auto* D=Item->GetItemDefinition(); if (!D || Seen.Contains(D)) continue; Seen.Add(D);
		TSet<FString> Tags;
		for (const auto& Tag:D->AdditionalTags) { const auto K=ARRunDescriptionPrivate::Key(Tag); if (!K.IsEmpty()) Tags.Add(K); }
		for (const auto& Tag:Tags) ++Counts.FindOrAdd(Tag);
	}
	return Counts;
}
FString ARRunDescription::Convert(const FString& V,const UARRunUIStyle* Style,const FTagCounts& Counts,bool bPlain)
{
	return ARRunDescriptionPrivate::FRenderer{Style,Counts,bPlain}.Render(V);
}
int32 UARRunDescriptionLibrary::GetEquippedTagCount(AActor* Viewer,const FString& Tag)
{
	return ARRunDescription::Collect(Viewer).FindRef(ARRunDescriptionPrivate::Key(Tag));
}
FText UARRunDescriptionLibrary::FormatDescription(AActor* Viewer,const FText& Source,UARRunUIStyle* Style,bool bPlain)
{
	return FText::FromString(ARRunDescription::Convert(Source.ToString(),Style,ARRunDescription::Collect(Viewer),bPlain));
}
