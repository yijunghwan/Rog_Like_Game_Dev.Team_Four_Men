#include "Acquisition/ARRunUIStyle.h"
#include "Engine/Font.h"
#include "Engine/Texture2D.h"
#include "Styling/CoreStyle.h"
FSlateBrush UARRunUIStyle::Brush(FName Key,bool bSlice) const
{
	FSlateBrush B; const auto* T=Images.Find(Key);
	if (T && *T) { B.SetResourceObject(*T); B.ImageSize=FVector2D((*T)->GetSizeX(),(*T)->GetSizeY()); }
	B.DrawAs=bSlice ? ESlateBrushDrawType::Box : ESlateBrushDrawType::Image;
	if (bSlice) B.Margin=FMargin(5.f/32.f);
	return B;
}
FSlateFontInfo UARRunUIStyle::TextFont(int32 Size) const
{
	const int32 Actual=Size>0?Size:BodySize;
	return Font ? FSlateFontInfo(Font,Actual) : FCoreStyle::GetDefaultFontStyle(TEXT("Regular"),Actual);
}
