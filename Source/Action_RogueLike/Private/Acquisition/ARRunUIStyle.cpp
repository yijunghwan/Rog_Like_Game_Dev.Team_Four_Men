#include "Acquisition/ARRunUIStyle.h"
#include "Engine/Font.h"
#include "Engine/Texture2D.h"
#include "Styling/CoreStyle.h"
FSlateBrush UARRunUIStyle::Brush(FName Key,bool bSlice) const
{
	FSlateBrush B; const auto* T=Images.Find(Key);
	if (T && *T) { B.SetResourceObject(*T); B.ImageSize=FVector2D((*T)->GetSizeX(),(*T)->GetSizeY()); }
	B.DrawAs=bSlice ? ESlateBrushDrawType::Box : ESlateBrushDrawType::Image;
	if (bSlice) { const auto* Margin=SliceMargins.Find(Key); B.Margin=Margin?*Margin:FMargin(5.f/32.f); }
	return B;
}
FSlateFontInfo UARRunUIStyle::TextFont(int32 Size) const
{
	const int32 Actual=Size>0?Size:BodySize;
	UFont* Face=Actual<=10 && SmallFont?SmallFont.Get():Actual>=14 && HeadingFont?HeadingFont.Get():Font.Get();
	// Approved atlas sizes are pixels; Slate font sizes are points at 96 DPI.
	return Face ? FSlateFontInfo(Face,Actual*.75f) : FCoreStyle::GetDefaultFontStyle(TEXT("Regular"),Actual*.75f);
}
