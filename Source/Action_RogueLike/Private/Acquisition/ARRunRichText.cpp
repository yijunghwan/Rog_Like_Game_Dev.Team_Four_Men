#include "Acquisition/ARRunRichText.h"
#include "Acquisition/ARRunUIStyle.h"
#include "Acquisition/ARRunDescription.h"
#include "Engine/DataTable.h"
#include "Engine/Texture2D.h"

FString UARRunRichText::Plain(const FString& V,const UARRunUIStyle* S) { return ARRunDescription::Convert(V,S,{},true); }
FString UARRunRichText::Markup(const FString& V,const UARRunUIStyle* S) { return ARRunDescription::Convert(V,S,{},false); }
TSharedPtr<ITextDecorator> UARRunInlineImageDecorator::CreateDecorator(URichTextBlock* Owner)
{
	if (const auto* Run=Cast<UARRunRichText>(Owner)) ImageSet=Run->GetIconTable();
	return Super::CreateDecorator(Owner);
}
void UARRunRichText::Configure(UARRunUIStyle* Style,const FText& Value,int32 FontSize,AActor* Viewer)
{
	Theme=Style; SourceValue=Value; DescriptionViewer=Viewer;
	if (!Style) { RefreshConditions(); return; }
	const int32 Size=FontSize>0?FontSize:Style->BodySize;
	FTextBlockStyle Default; if(bPreserveDesignerStyle)Default=GetCurrentDefaultTextStyle(); if (!bPreserveDesignerStyle) { Default.SetFont(Style->TextFont(Size)); Default.SetColorAndOpacity(Style->TextColor); }
	SetDefaultTextStyle(Default); if(!bPreserveDesignerStyle) { SetAutoWrapText(true); SetVisibility(ESlateVisibility::HitTestInvisible); }
	StyleTable=NewObject<UDataTable>(this); StyleTable->RowStruct=FRichTextStyleRow::StaticStruct();
	FRichTextStyleRow Row; Row.TextStyle=Default; StyleTable->AddRow(TEXT("Default"),Row);
	for (const auto& Color:Style->DescriptionColors) { Row.TextStyle=Default; Row.TextStyle.SetColorAndOpacity(Color.Value); StyleTable->AddRow(Color.Key,Row); }
	for (const FName Name:{FName(TEXT("세트활성")),FName(TEXT("세트미활성"))})
	{
		Row.TextStyle=Default; const auto* Custom=Style->DescriptionColors.Find(Name);
		Row.TextStyle.SetColorAndOpacity(Custom?*Custom:(Name==TEXT("세트활성")?Style->AccentColor:Style->DimColor)); StyleTable->AddRow(Name,Row);
	}
	SetTextStyleSet(StyleTable);
	IconTable=NewObject<UDataTable>(this); IconTable->RowStruct=FRichImageRow::StaticStruct();
	for (const auto& Icon:Style->DescriptionIcons) if (Icon.Value.Image)
	{
		FRichImageRow Image; Image.Brush.SetResourceObject(Icon.Value.Image);
		const FVector2D Native(Icon.Value.Image->GetSizeX(),Icon.Value.Image->GetSizeY());
		const float Height=(bPreserveDesignerStyle?Default.Font.Size/0.75f:Size)*FMath::Clamp(Icon.Value.LineScale,.5f,2.f);
		Image.Brush.ImageSize=FVector2D(Height*Native.X/FMath::Max(1.,Native.Y),Height); IconTable->AddRow(Icon.Key,Image);
	}
	// 0.10.0.7 5부 후속: 무기 스킬 그림(줄 높이의 1.5배로 조금 크게)
	ARRunDescription::ForEachRuntimeIcon([&](FName Id,UTexture2D* Tex)
	{
		if (IconTable->FindRowUnchecked(Id)) return;
		FRichImageRow Image; Image.Brush.SetResourceObject(Tex);
		const float Height=(bPreserveDesignerStyle?Default.Font.Size/0.75f:Size)*1.5f;
		const FVector2D Native(Tex->GetSizeX(),Tex->GetSizeY());
		Image.Brush.ImageSize=FVector2D(Height*Native.X/FMath::Max(1.,Native.Y),Height); IconTable->AddRow(Id,Image);
	});
	SetDecorators({UARRunInlineImageDecorator::StaticClass()});
	RefreshConditions();
}
void UARRunRichText::RefreshConditions(AActor* Viewer)
{
	if (Viewer) DescriptionViewer=Viewer;
	const auto Next=UARRunDescriptionLibrary::FormatDescription(DescriptionViewer.Get(),SourceValue,Theme,!Theme);
	if (!GetText().EqualTo(Next)) SetText(Next);
}
