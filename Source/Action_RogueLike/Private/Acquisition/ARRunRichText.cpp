#include "Acquisition/ARRunRichText.h"
#include "Acquisition/ARRunUIStyle.h"
#include "Engine/DataTable.h"
#include "Engine/Texture2D.h"
#include "Internationalization/Regex.h"

namespace ARRunRichTextPrivate
{
FString Escape(FString V) { return V.Replace(TEXT("&"),TEXT("&amp;")).Replace(TEXT("<"),TEXT("&lt;")).Replace(TEXT(">"),TEXT("&gt;")); }
// Accept only complete, registered runs. Unknown markup remains readable literal text.
FString Convert(const FString& V,const UARRunUIStyle* Style,bool bPlain)
{
	if (!Style) return bPlain?V:Escape(V);
	FRegexMatcher Match(FRegexPattern(TEXT("<([\\w.-]+)(?: id=\"([^\"]+)\")?(?:/>|>([^<>]*)</>)")),V);
	FString Result; int32 At=0;
	while (Match.FindNext())
	{
		const auto Name=Match.GetCaptureGroup(1); const auto Id=Match.GetCaptureGroup(2); const auto Body=Match.GetCaptureGroup(3);
		const auto Before=V.Mid(At,Match.GetMatchBeginning()-At); Result+=bPlain?Before:Escape(Before);
		if (Name==TEXT("img"))
		{
			const auto* Icon=Style->DescriptionIcons.Find(FName(Id));
			if (Icon && Icon->Image) Result+=bPlain?(Icon->Label.IsEmpty()?Id:Icon->Label.ToString()):FString::Printf(TEXT("<img id=\"%s\"/>"),*Id);
			else { const FString Label=Icon && !Icon->Label.IsEmpty()?Icon->Label.ToString():Id; Result+=bPlain?Label:Escape(Label); }
		}
		else if (Style->DescriptionColors.Contains(FName(Name))) Result+=bPlain?Body:FString::Printf(TEXT("<%s>%s</>"),*Name,*Escape(Body));
		else { const auto Literal=V.Mid(Match.GetMatchBeginning(),Match.GetMatchEnding()-Match.GetMatchBeginning()); Result+=bPlain?Literal:Escape(Literal); }
		At=Match.GetMatchEnding();
	}
	const auto Tail=V.Mid(At); return Result+(bPlain?Tail:Escape(Tail));
}
}
FString UARRunRichText::Plain(const FString& V,const UARRunUIStyle* S) { return ARRunRichTextPrivate::Convert(V,S,true); }
FString UARRunRichText::Markup(const FString& V,const UARRunUIStyle* S) { return ARRunRichTextPrivate::Convert(V,S,false); }
TSharedPtr<ITextDecorator> UARRunInlineImageDecorator::CreateDecorator(URichTextBlock* Owner)
{
	if (const auto* Run=Cast<UARRunRichText>(Owner)) ImageSet=Run->GetIconTable();
	return Super::CreateDecorator(Owner);
}
void UARRunRichText::Configure(UARRunUIStyle* Style,const FText& Value,int32 FontSize)
{
	Theme=Style; if (!Style) { SetText(Value); return; }
	const int32 Size=FontSize>0?FontSize:Style->BodySize;
	FTextBlockStyle Default; Default.SetFont(Style->TextFont(Size)); Default.SetColorAndOpacity(Style->TextColor);
	SetDefaultTextStyle(Default); SetAutoWrapText(true); SetVisibility(ESlateVisibility::HitTestInvisible);
	StyleTable=NewObject<UDataTable>(this); StyleTable->RowStruct=FRichTextStyleRow::StaticStruct();
	FRichTextStyleRow Row; Row.TextStyle=Default; StyleTable->AddRow(TEXT("Default"),Row);
	for (const auto& Color:Style->DescriptionColors) { Row.TextStyle=Default; Row.TextStyle.SetColorAndOpacity(Color.Value); StyleTable->AddRow(Color.Key,Row); }
	SetTextStyleSet(StyleTable);
	IconTable=NewObject<UDataTable>(this); IconTable->RowStruct=FRichImageRow::StaticStruct();
	for (const auto& Icon:Style->DescriptionIcons) if (Icon.Value.Image)
	{
		FRichImageRow Image; Image.Brush.SetResourceObject(Icon.Value.Image);
		const FVector2D Native(Icon.Value.Image->GetSizeX(),Icon.Value.Image->GetSizeY());
		const float Height=Size*FMath::Clamp(Icon.Value.LineScale,.5f,2.f);
		Image.Brush.ImageSize=FVector2D(Height*Native.X/FMath::Max(1.,Native.Y),Height); IconTable->AddRow(Icon.Key,Image);
	}
	SetDecorators({UARRunInlineImageDecorator::StaticClass()});
	SetText(FText::FromString(Markup(Value.ToString(),Style)));
}
