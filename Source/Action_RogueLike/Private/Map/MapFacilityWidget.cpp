#include "Map/MapFacilityPresentation.h"

#include "Engine/Texture2D.h"
#include "Input/Reply.h"
#include "InputCoreTypes.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SConstraintCanvas.h"
#include "Widgets/Layout/SScaleBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SUniformGridPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
const FLinearColor Ink(0.956f, 0.945f, 0.875f);

void At(const TSharedRef<SConstraintCanvas>& Canvas, FVector4 Rect, TSharedRef<SWidget> Widget, float Z = 10)
{
	Canvas->AddSlot().Anchors(FAnchors(0, 0)).Alignment(FVector2D::ZeroVector)
		.Offset(FMargin(Rect.X, Rect.Y, Rect.Z, Rect.W)).ZOrder(Z)[Widget];
}

TSharedRef<STextBlock> Text(TAttribute<FText> Value, int32 Size, ETextJustify::Type Align = ETextJustify::Left)
{
	// Approved layout uses pixels; Slate font sizes are points at 96 DPI.
	return SNew(STextBlock).Text(Value).Font(FCoreStyle::GetDefaultFontStyle("Bold", FMath::RoundToInt(Size * 0.75f)))
		.ColorAndOpacity(Ink).Justification(Align).AutoWrapText(true)
		.Visibility(EVisibility::HitTestInvisible).Clipping(EWidgetClipping::ClipToBounds);
}

FText Label(const TCHAR* Value) { return FText::FromString(Value); }
}

void UMapFacilityWidget::Configure(AMapFacilityNPC* NPC, EMapFacilityKind InKind, const TMap<FName, TObjectPtr<UTexture2D>>& InImages)
{
	OwnerNPC = NPC;
	Kind = InKind;
	Images = InImages;
	Gold = Label(TEXT("—"));
	SetIsFocusable(true);
}

void UMapFacilityWidget::SetShopPresentation(const TArray<FMapFacilityItemView>& InGoods, const TArray<FMapFacilityItemView>& InOwned, FText InGold)
{
	Goods = InGoods;
	Owned = InOwned;
	Gold = InGold;
	SelectedIndex = INDEX_NONE;
	PopulateShop();
}

void UMapFacilityWidget::SetEvolutionPresentation(const FMapFacilityItemView& InBefore, const FMapFacilityItemView& InAfter)
{
	Before = InBefore;
	After = InAfter;
}

const FSlateBrush* UMapFacilityWidget::Brush(FName Name)
{
	if (const auto* Existing = Brushes.Find(Name)) return Existing->Get();
	TSharedPtr<FSlateBrush> New = MakeShared<FSlateBrush>();
	if (const auto* Texture = Images.Find(Name))
	{
		New->SetResourceObject(*Texture);
		New->SetImageSize(FVector2D((*Texture)->GetSizeX(), (*Texture)->GetSizeY()));
		New->DrawAs = ESlateBrushDrawType::Image;
	}
	else New->DrawAs = ESlateBrushDrawType::NoDrawType;
	Brushes.Add(Name, New);
	return New.Get();
}

const FSlateBrush* UMapFacilityWidget::IconBrush(UTexture2D* Texture)
{
	if (!Texture) return Brush(NAME_None);
	FName Key(*Texture->GetPathName());
	if (!Images.Contains(Key))
	{
		Images.Add(Key, Texture);
		HeldIcons.AddUnique(Texture);
	}
	return Brush(Key);
}

const FButtonStyle* UMapFacilityWidget::ButtonStyle(FName Name, bool bSelected)
{
	const FString Prefix = Name.ToString();
	FName Key(*(Prefix + (bSelected ? TEXT("_ActiveStyle") : TEXT("_Style"))));
	if (const auto* Existing = ButtonStyles.Find(Key)) return Existing->Get();
	TSharedPtr<FButtonStyle> Style = MakeShared<FButtonStyle>();
	Style->SetNormal(*Brush(FName(*(Prefix + (bSelected ? TEXT("_Selected") : TEXT("_Normal"))))));
	Style->SetHovered(*Brush(FName(*(Prefix + (bSelected ? TEXT("_Selected") : TEXT("_Hover"))))));
	Style->SetPressed(*Brush(FName(*(Prefix + TEXT("_Pressed")))));
	Style->SetDisabled(*Brush(FName(*(Prefix + TEXT("_Disabled")))));
	Style->SetNormalPadding(FMargin(0));
	Style->SetPressedPadding(FMargin(0, 2, 0, -2));
	ButtonStyles.Add(Key, Style);
	return Style.Get();
}

const FScrollBarStyle* UMapFacilityWidget::ScrollStyle()
{
	if (ScrollbarStyle) return ScrollbarStyle.Get();
	ScrollbarStyle = MakeShared<FScrollBarStyle>();
	const FString Prefix = Kind == EMapFacilityKind::Shop ? TEXT("Shop") : TEXT("Evolution");
	auto Stretch = [this](const FString& Name)
	{
		FSlateBrush Copy = *Brush(FName(*Name));
		Copy.DrawAs = ESlateBrushDrawType::Box;
		Copy.Margin = FMargin(0, 2.0f / FMath::Max(4.0f, Copy.GetImageSize().Y), 0, 2.0f / FMath::Max(4.0f, Copy.GetImageSize().Y));
		return Copy;
	};
	ScrollbarStyle->SetVerticalBackgroundImage(Stretch(Prefix + TEXT("_ScrollTrack")));
	ScrollbarStyle->SetNormalThumbImage(Stretch(Prefix + TEXT("_ScrollThumb_Normal")));
	ScrollbarStyle->SetHoveredThumbImage(Stretch(Prefix + TEXT("_ScrollThumb_Hover")));
	ScrollbarStyle->SetDraggedThumbImage(Stretch(Prefix + TEXT("_ScrollThumb_Pressed")));
	return ScrollbarStyle.Get();
}

TSharedRef<SWidget> UMapFacilityWidget::MakeIcon(UTexture2D* Texture)
{
	return SNew(SScaleBox).Stretch(EStretch::ScaleToFit).Visibility(EVisibility::HitTestInvisible)
		[SNew(SImage).Image(IconBrush(Texture))];
}

TSharedRef<SWidget> UMapFacilityWidget::MakeButton(FName Style, TAttribute<FText> Value, int32 FontSize, TFunction<void()> Click, TAttribute<bool> Enabled)
{
	TSharedRef<SButton> Button = SNew(SButton).ButtonStyle(ButtonStyle(Style)).ContentPadding(0).IsFocusable(true)
		.IsEnabled(Enabled).OnClicked_Lambda([Click = MoveTemp(Click)]() { Click(); return FReply::Handled(); })
		.HAlign(HAlign_Center).VAlign(VAlign_Center)[Text(Value, FontSize, ETextJustify::Center)];
	TWeakPtr<SButton> WeakButton = Button;
	return SNew(SOverlay)
		+ SOverlay::Slot()[Button]
		+ SOverlay::Slot()[SNew(SImage).Image(Brush(FName(*(Style.ToString() + TEXT("_Selected")))))
			.Visibility_Lambda([WeakButton]() { auto B = WeakButton.Pin(); return B && B->HasKeyboardFocus() ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })];
}

void UMapFacilityWidget::AddDescription(const TSharedRef<SConstraintCanvas>& Target, FVector4 Rect, TFunction<FText()> Value, int32 FontSize)
{
	At(Target, Rect, SNew(SScrollBox).ScrollBarStyle(ScrollStyle()).ScrollBarThickness(FVector2D(8, 8))
		.ScrollBarPadding(FMargin(2, 0)).AllowOverscroll(EAllowOverscroll::No).AnimateWheelScrolling(true)
		.Clipping(EWidgetClipping::ClipToBounds)
		+ SScrollBox::Slot()[Text(TAttribute<FText>::CreateLambda(MoveTemp(Value)), FontSize)]);
}

const FMapFacilityItemView& UMapFacilityWidget::SelectedItem() const
{
	const auto& Items = bInventorySelection || bSell ? Owned : Goods;
	static const FMapFacilityItemView Empty;
	return Items.IsValidIndex(SelectedIndex) ? Items[SelectedIndex] : Empty;
}

void UMapFacilityWidget::SelectShopItem(int32 Index, bool bInventory)
{
	const auto& Items = bInventory || bSell ? Owned : Goods;
	if (!Items.IsValidIndex(Index)) return;
	SelectedIndex = Index;
	bInventorySelection = bInventory;
}

void UMapFacilityWidget::SetSelling(bool bSelling)
{
	if (bSell == bSelling) return;
	bSell = bSelling;
	SelectedIndex = INDEX_NONE;
	bInventorySelection = false;
	PopulateShop();
}

void UMapFacilityWidget::InvokeAction()
{
	if (bClosing) return;
	if (Kind == EMapFacilityKind::Shop && (SelectedIndex == INDEX_NONE || (bInventorySelection && !bSell))) return;
	ActionPulse = 0.24f;
	OnActionRequested.Broadcast(Kind == EMapFacilityKind::Evolution ? FName("Evolution") : (bSell ? FName("Sell") : FName("Buy")), Kind == EMapFacilityKind::Evolution ? Before : SelectedItem());
}

void UMapFacilityWidget::RequestClose() { bClosing = true; }

void UMapFacilityWidget::PopulateShop()
{
	if (!Products || !Inventory) return;
	Products->ClearChildren();
	Inventory->ClearChildren();
	Products->ScrollToStart();
	const auto& Items = bSell ? Owned : Goods;
	for (int32 I = 0; I < FMath::Max(8, Items.Num()); ++I)
	{
		const bool Valid = Items.IsValidIndex(I);
		TSharedRef<SConstraintCanvas> Row = SNew(SConstraintCanvas);
		if (Valid)
		{
			At(Row, FVector4(6, 4, 62, 62), MakeIcon(Items[I].Icon));
			At(Row, FVector4(80, 12, 218, 44), Text(Items[I].Name, 24));
			At(Row, FVector4(332, 14, 32, 36), SNew(SImage).Image(Brush("Gold_Icon")).Visibility(EVisibility::HitTestInvisible));
			At(Row, FVector4(370, 10, 94, 48), Text(Items[I].Price.IsEmpty() ? Label(TEXT("—")) : Items[I].Price, 24, ETextJustify::Right));
		}
		TSharedRef<SButton> Button = SNew(SButton).ButtonStyle(ButtonStyle("Shop_Row")).ContentPadding(0).IsEnabled(Valid)
			.OnClicked_Lambda([this, I]() { SelectShopItem(I, false); return FReply::Handled(); })[Row];
		TWeakPtr<SButton> WeakButton = Button;
		Products->AddSlot().Padding(0, 0, 0, 4)
			[SNew(SBox).WidthOverride(474).HeightOverride(70)[SNew(SOverlay)
				+ SOverlay::Slot()[Button]
				+ SOverlay::Slot()[SNew(SImage).Image(Brush("Shop_Row_Selected"))
					.Visibility_Lambda([this, I, WeakButton]() { auto B = WeakButton.Pin(); return (!bInventorySelection && SelectedIndex == I) || (B && B->HasKeyboardFocus()) ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })]]];
	}
	TSharedRef<SUniformGridPanel> Grid = SNew(SUniformGridPanel).SlotPadding(FMargin(0, 0, 10, 8));
	for (int32 I = 0; I < FMath::Max(36, Owned.Num()); ++I)
	{
		const bool Valid = Owned.IsValidIndex(I);
		TSharedRef<SButton> Button = SNew(SButton).ButtonStyle(ButtonStyle("Shop_Slot")).ContentPadding(6).IsEnabled(Valid)
			.OnClicked_Lambda([this, I]() { SelectShopItem(I, true); return FReply::Handled(); })[MakeIcon(Valid ? Owned[I].Icon : nullptr)];
		TWeakPtr<SButton> WeakButton = Button;
		Grid->AddSlot(I % 6, I / 6)[SNew(SBox).WidthOverride(98).HeightOverride(106)[SNew(SOverlay)
			+ SOverlay::Slot()[Button]
			+ SOverlay::Slot()[SNew(SImage).Image(Brush("Shop_Slot_Selected"))
				.Visibility_Lambda([this, I, WeakButton]() { auto B = WeakButton.Pin(); return (bInventorySelection && SelectedIndex == I) || (B && B->HasKeyboardFocus()) ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })]]];
	}
	Inventory->AddSlot()[Grid];
}

TSharedRef<SWidget> UMapFacilityWidget::BuildScreen()
{
	Canvas = SNew(SConstraintCanvas);
	const bool Shop = Kind == EMapFacilityKind::Shop;
	At(Canvas.ToSharedRef(), FVector4(0, 0, 1920, 1080), SNew(SImage).Image(Brush(Shop ? "Shop_Base" : "Evolution_Base")).Visibility(EVisibility::HitTestInvisible), 0);
	auto StaticText = [this](FVector4 Rect, const TCHAR* Value, int32 Size, bool Center = false)
	{
		At(Canvas.ToSharedRef(), Rect, Text(Label(Value), Size, Center ? ETextJustify::Center : ETextJustify::Left), 50);
	};
	if (Shop)
	{
		At(Canvas.ToSharedRef(), FVector4(118, 168, 238, 66), MakeButton("Shop_Tab", FText::GetEmpty(), 34, [this]() { SetSelling(false); }));
		At(Canvas.ToSharedRef(), FVector4(362, 168, 238, 66), MakeButton("Shop_Tab", FText::GetEmpty(), 34, [this]() { SetSelling(true); }));
		for (int32 I = 0; I < 2; ++I)
		{
			At(Canvas.ToSharedRef(), FVector4(I == 0 ? 118 : 362, 168, 238, 66), SNew(SImage).Image(Brush("Shop_Tab_Selected"))
				.Visibility_Lambda([this, I]() { return bSell == (I == 1) ? EVisibility::HitTestInvisible : EVisibility::Collapsed; }), 11);
			StaticText(FVector4(I == 0 ? 118 : 362, 176, 238, 52), I == 0 ? TEXT("구입") : TEXT("판매"), 34, true);
		}
		StaticText(FVector4(668, 178, 620, 48), TEXT("보유 유물"), 34);
		StaticText(FVector4(1430, 100, 190, 42), TEXT("보유 골드"), 28);
		StaticText(FVector4(1374, 228, 400, 50), TEXT("선택한 유물"), 32);
		StaticText(FVector4(1376, 716, 148, 54), TEXT("가격"), 32);
		StaticText(FVector4(270, 872, 320, 46), TEXT("여우 행상인"), 28);
		StaticText(FVector4(270, 926, 326, 52), TEXT("길 위에서 찾은 보물들이라네."), 24);
		At(Canvas.ToSharedRef(), FVector4(96, 844, 168, 156), MakeIcon(Images.FindRef("Fox_Portrait")), 40);
		At(Canvas.ToSharedRef(), FVector4(1692, 98, 46, 48), SNew(SImage).Image(Brush("Gold_Icon")).Visibility(EVisibility::HitTestInvisible));
		At(Canvas.ToSharedRef(), FVector4(1640, 722, 46, 48), SNew(SImage).Image(Brush("Gold_Icon")).Visibility(EVisibility::HitTestInvisible));
		At(Canvas.ToSharedRef(), FVector4(1628, 100, 62, 42), Text(TAttribute<FText>::CreateLambda([this]() { return Gold; }), 28, ETextJustify::Right));
		At(Canvas.ToSharedRef(), FVector4(1580, 338, 220, 106), Text(TAttribute<FText>::CreateLambda([this]() { return SelectedItem().Name; }), 28));
		At(Canvas.ToSharedRef(), FVector4(1684, 718, 104, 54), Text(TAttribute<FText>::CreateLambda([this]() { return SelectedItem().Price; }), 32, ETextJustify::Right));
		AddDescription(Canvas.ToSharedRef(), FVector4(1372, 538, 414, 146), [this]() { return SelectedItem().Description; }, 26);
		At(Canvas.ToSharedRef(), FVector4(1382, 320, 150, 164), SNew(SScaleBox).Stretch(EStretch::ScaleToFit).Visibility(EVisibility::HitTestInvisible)
			[SNew(SImage).Image_Lambda([this]() { return IconBrush(SelectedItem().Icon); })]);
		Products = SNew(SScrollBox).ScrollBarStyle(ScrollStyle()).ScrollBarThickness(FVector2D(8, 8)).AllowOverscroll(EAllowOverscroll::No).AnimateWheelScrolling(true).Clipping(EWidgetClipping::ClipToBounds);
		Inventory = SNew(SScrollBox).ScrollBarStyle(ScrollStyle()).ScrollBarThickness(FVector2D(8, 8)).AllowOverscroll(EAllowOverscroll::No).AnimateWheelScrolling(true).Clipping(EWidgetClipping::ClipToBounds);
		Products->SetTag("Products");
		Inventory->SetTag("Inventory");
		At(Canvas.ToSharedRef(), FVector4(124, 246, 486, 596), Products.ToSharedRef());
		At(Canvas.ToSharedRef(), FVector4(656, 248, 660, 678), Inventory.ToSharedRef());
		PopulateShop();
		At(Canvas.ToSharedRef(), FVector4(1356, 784, 452, 104), MakeButton("Shop_Action", TAttribute<FText>::CreateLambda([this]() { return Label(bSell ? TEXT("판매") : TEXT("구입")); }), 46, [this]() { InvokeAction(); }, TAttribute<bool>::CreateLambda([this]() { return SelectedIndex != INDEX_NONE && (!bInventorySelection || bSell) && !bClosing; })));
		At(Canvas.ToSharedRef(), FVector4(1346, 920, 486, 76), MakeButton("Shop_Exit", Label(TEXT("나가기")), 36, [this]() { RequestClose(); }));
	}
	else
	{
		StaticText(FVector4(260, 40, 586, 54), TEXT("진화 전"), 42, true);
		StaticText(FVector4(1140, 40, 590, 54), TEXT("진화 후"), 42, true);
		for (int32 I = 0; I < 2; ++I)
		{
			const bool AfterSide = I == 1;
			const float X = AfterSide ? 884 : 0;
			At(Canvas.ToSharedRef(), FVector4(426 + X, 118, 178, 310), SNew(SScaleBox).Stretch(EStretch::ScaleToFit).Visibility(EVisibility::HitTestInvisible)
				[SNew(SImage).Image_Lambda([this, AfterSide]() { return IconBrush(AfterSide ? After.Icon : Before.Icon); })
					.ColorAndOpacity_Lambda([this, AfterSide]() { return AfterSide && ActionPulse > 0 ? FLinearColor(0.65f, 1, 1) : FLinearColor::White; })]);
			StaticText(FVector4(158 + X, 458, 152, 38), TEXT("무기 이름"), 26);
			StaticText(FVector4(158 + X, 530, 240, 40), TEXT("무기 설명"), 28);
			StaticText(FVector4(158 + X, 716, 240, 40), TEXT("스킬 설명"), 28);
			At(Canvas.ToSharedRef(), FVector4(348 + X, 458, 550, 38), Text(TAttribute<FText>::CreateLambda([this, AfterSide]() { return AfterSide ? After.Name : Before.Name; }), 26));
			AddDescription(Canvas.ToSharedRef(), FVector4(130 + X, 586, 756, 70), [this, AfterSide]() { return AfterSide ? After.Description : Before.Description; }, 28);
			AddDescription(Canvas.ToSharedRef(), FVector4(130 + X, 778, 756, 96), [this, AfterSide]() { return AfterSide ? After.SkillDescription : Before.SkillDescription; }, 28);
		}
		At(Canvas.ToSharedRef(), FVector4(824, 222, 276, 144), MakeButton("Evolution_Action", Label(TEXT("강화")), 52, [this]() { InvokeAction(); }));
		At(Canvas.ToSharedRef(), FVector4(1554, 934, 274, 98), MakeButton("Evolution_Exit", Label(TEXT("나가기")), 44, [this]() { RequestClose(); }));
		At(Canvas.ToSharedRef(), FVector4(88, 928, 164, 100), MakeIcon(Images.FindRef("Fairy_Portrait")), 40);
		StaticText(FVector4(304, 932, 500, 42), TEXT("호수의 요정"), 32);
		StaticText(FVector4(304, 978, 1208, 50), TEXT("무기의 가능성을 깨워줄 수 있을 것 같군."), 30);
	}
	Canvas->SetRenderOpacity(Transition);
	return Canvas.ToSharedRef();
}

TSharedRef<SWidget> UMapFacilityWidget::RebuildWidget()
{
	return SNew(SOverlay)
		+ SOverlay::Slot()[SNew(SImage).Image(FCoreStyle::Get().GetBrush("WhiteBrush")).ColorAndOpacity(FLinearColor(0, 0, 0, 0.45f))]
		+ SOverlay::Slot()[SNew(SScaleBox).Stretch(EStretch::ScaleToFit)
			[SNew(SBox).WidthOverride(1920).HeightOverride(1080)[BuildScreen()]]];
}

void UMapFacilityWidget::NativeTick(const FGeometry& Geometry, float DeltaTime)
{
	Super::NativeTick(Geometry, DeltaTime);
	Transition = FMath::Clamp(Transition + DeltaTime * (bClosing ? -8.0f : 6.25f), 0.0f, 1.0f);
	ActionPulse = FMath::Max(0.0f, ActionPulse - DeltaTime);
	if (Canvas)
	{
		const float Ease = FMath::SmoothStep(0.0f, 1.0f, Transition);
		Canvas->SetRenderOpacity(Ease);
		Canvas->SetRenderTransform(FSlateRenderTransform(FVector2D(0, FMath::RoundToFloat((1.0f - Ease) * 16.0f))));
	}
	if (bClosing && Transition <= 0 && OwnerNPC.IsValid()) OwnerNPC->ClosePresentation();
}

FReply UMapFacilityWidget::NativeOnPreviewKeyDown(const FGeometry& Geometry, const FKeyEvent& Event)
{
	if (Event.GetKey() == EKeys::Escape) { RequestClose(); return FReply::Handled(); }
	return Super::NativeOnPreviewKeyDown(Geometry, Event);
}

void UMapFacilityWidget::NativeDestruct()
{
	if (OwnerNPC.IsValid() && OwnerNPC->ActiveUI == this) OwnerNPC->ClosePresentation();
	Super::NativeDestruct();
}

void UMapFacilityWidget::ReleaseSlateResources(bool bReleaseChildren)
{
	Super::ReleaseSlateResources(bReleaseChildren);
	Canvas.Reset(); Products.Reset(); Inventory.Reset(); SelectedIcon.Reset();
	ButtonStyles.Empty(); ScrollbarStyle.Reset(); Brushes.Empty();
}

void UMapInteractionPromptWidget::SetFrames(const TArray<TObjectPtr<UTexture2D>>& InFrames)
{
	Frames = InFrames;
	FrameBrushes.Empty();
	for (UTexture2D* Texture : Frames)
	{
		TSharedPtr<FSlateBrush> B = MakeShared<FSlateBrush>();
		B->SetResourceObject(Texture); B->SetImageSize(FVector2D(24, 24)); B->DrawAs = ESlateBrushDrawType::Image;
		FrameBrushes.Add(B);
	}
}

TSharedRef<SWidget> UMapInteractionPromptWidget::RebuildWidget()
{
	return SAssignNew(Image, SImage).Image_Lambda([this]() -> const FSlateBrush*
	{
		return FrameBrushes.Num() ? FrameBrushes[FMath::FloorToInt(Elapsed * 8) % FrameBrushes.Num()].Get() : nullptr;
	});
}

void UMapInteractionPromptWidget::NativeTick(const FGeometry& Geometry, float DeltaTime)
{
	Super::NativeTick(Geometry, DeltaTime);
	Elapsed = FMath::Fmod(Elapsed + DeltaTime, 1.0f);
}

void UMapInteractionPromptWidget::ReleaseSlateResources(bool bReleaseChildren)
{
	Super::ReleaseSlateResources(bReleaseChildren);
	Image.Reset();
}
