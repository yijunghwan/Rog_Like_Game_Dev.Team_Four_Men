#include "Menu/ARMenuFlowSubsystem.h"

#include "Acquisition/ARRunCursorView.h"
#include "Acquisition/ARRunUIComponent.h"
#include "Brushes/SlateColorBrush.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/Texture2D.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Framework/Application/SlateApplication.h"
#include "Menu/ARMenuRoutes.h"
#include "PaperFlipbook.h"
#include "PaperSprite.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Notifications/SProgressBar.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Input/SSlider.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SConstraintCanvas.h"
#include "Widgets/Layout/SScaleBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/SViewport.h"
#include "Widgets/Text/STextBlock.h"

#define LOCTEXT_NAMESPACE "ARMenu"

namespace
{
	constexpr int32 BodySize = 8;
	constexpr int32 HeadingSize = 10;
	constexpr int32 TitleSize = 16;
	const FLinearColor MenuAccentGold(0.92f, 0.72f, 0.41f);
	const FLinearColor Parchment(0.92f, 0.88f, 0.78f);
	const FLinearColor FailureColor(FColor(198, 134, 125));
	const FLinearColor FailureShadow(FColor(163, 69, 73));
	const FSlateColorBrush Black(FLinearColor::Black);
	const FSlateColorBrush MenuShadeBrush(FLinearColor(0.015f, 0.025f, 0.04f, 0.65f));
	const FSlateColorBrush BrandRule(FLinearColor(FColor(107, 93, 68)));
	const FSlateColorBrush VolumeTrack(FLinearColor(FColor(107, 93, 68)));

	void SetTexture(FSlateBrush& Brush, UTexture2D* Texture)
	{
		Brush.SetResourceObject(Texture);
		Brush.TintColor = FSlateColor(FLinearColor::White);
		Brush.DrawAs = Texture ? ESlateBrushDrawType::Image : ESlateBrushDrawType::NoDrawType;
		if (Texture)
		{
			Brush.SetImageSize(FVector2D(Texture->GetSizeX(), Texture->GetSizeY()));
		}
	}

	void SetButtonTexture(FSlateBrush& Brush, UTexture2D* Texture)
	{
		SetTexture(Brush, Texture);
		Brush.DrawAs = ESlateBrushDrawType::Box;
		Brush.Margin = FMargin(5.0f / Texture->GetSizeX(), 5.0f / Texture->GetSizeY());
	}

	void SetStripFrame(FSlateBrush& Brush, int32 Frame, int32 Frames)
	{
		Brush.SetUVRegion(FBox2f(FVector2f(static_cast<float>(Frame) / Frames, 0.0f),
			FVector2f(static_cast<float>(Frame + 1) / Frames, 1.0f)));
	}

	void SetSprite(FSlateBrush& Brush, const UPaperSprite* Sprite)
	{
		if (Sprite)
		{
			const FSlateAtlasData Atlas = Sprite->GetSlateAtlasData();
			Brush.SetResourceObject(Atlas.AtlasTexture);
			Brush.SetUVRegion(FBox2f(FVector2f(Atlas.StartUV), FVector2f(Atlas.StartUV + Atlas.SizeUV)));
			Brush.DrawAs = ESlateBrushDrawType::Image;
		}
	}

	FText AspectLabel(EARMenuAspect Aspect)
	{
		switch (Aspect)
		{
		case EARMenuAspect::Ratio16x9: return LOCTEXT("Ratio16x9", "16:9");
		case EARMenuAspect::Ratio16x10: return LOCTEXT("Ratio16x10", "16:10");
		case EARMenuAspect::Ratio4x3: return LOCTEXT("Ratio4x3", "4:3");
		default: return LOCTEXT("Fit", "창에 맞춤");
		}
	}

	FText ModeLabel(EWindowMode::Type Mode)
	{
		return Mode == EWindowMode::Windowed ? LOCTEXT("Windowed", "창 모드") : LOCTEXT("Fullscreen", "전체화면");
	}
}

class SARMenuLayer final : public SOverlay
{
public:
	TSharedPtr<SWidget> PixelCursor;

	virtual FCursorReply OnCursorQuery(const FGeometry&, const FPointerEvent&) const override
	{
		return FCursorReply::Cursor(EMouseCursor::Default);
	}

	virtual TOptional<TSharedRef<SWidget>> OnMapCursor(const FCursorReply&) const override
	{
		return PixelCursor ? TOptional<TSharedRef<SWidget>>(PixelCursor.ToSharedRef()) : TOptional<TSharedRef<SWidget>>();
	}
};

void UARMenuFlowSubsystem::AttachLayers()
{
	UGameViewportClient* Viewport = GetGameInstance()->GetGameViewportClient();
	if (!Viewport)
	{
		return;
	}
	LayerViewport = Viewport;
	MenuLayer = SNew(SARMenuLayer)
		.Visibility_Lambda([this] { return MenuHitTest(); })
		.IsEnabled_Lambda([this] { return Travel == ETravel::None; });
	CoverLayer = SNew(SBorder)
		.Padding(0.0f)
		.BorderImage(&Black)
		.BorderBackgroundColor_Lambda([this] { return FSlateColor(FLinearColor(1, 1, 1, CoverAlpha)); })
		.Visibility_Lambda([this] { return CoverAlpha > 0.0f ? EVisibility::Visible : EVisibility::Collapsed; })
		.OnMouseButtonDown_Lambda([](const FGeometry&, const FPointerEvent&) { return FReply::Handled(); });
	Viewport->AddViewportWidgetContent(MenuLayer.ToSharedRef(), 100);
	Viewport->AddViewportWidgetContent(CoverLayer.ToSharedRef(), 110);
}

void UARMenuFlowSubsystem::DetachLayers()
{
	ReleaseMenuCursor();
	if (UGameViewportClient* Viewport = LayerViewport.Get())
	{
		if (MenuLayer)
		{
			Viewport->RemoveViewportWidgetContent(MenuLayer.ToSharedRef());
		}
		if (CoverLayer)
		{
			Viewport->RemoveViewportWidgetContent(CoverLayer.ToSharedRef());
		}
	}
	MenuLayer.Reset();
	CoverLayer.Reset();
	MenuCursor = nullptr;
	LayerViewport.Reset();
}

void UARMenuFlowSubsystem::InstallMenuCursor()
{
	UGameViewportClient* Viewport = LayerViewport.Get();
	if (!Viewport || !MenuLayer || !PreviousSoftwareCursors.IsEmpty())
	{
		return;
	}
	if (!MenuCursor)
	{
		const auto* Pawn = ActivePawn.Get();
		const auto* RunUI = Pawn ? Pawn->FindComponentByClass<UARRunUIComponent>() : nullptr;
		const UARRunUIStyle* Style = RunUI ? RunUI->Style.Get() : nullptr;
		if (!Style)
		{
			Style = LoadObject<UARRunUIStyle>(nullptr, TEXT("/Game/Game/UI/Styles/DA_RunUIStyle.DA_RunUIStyle"));
		}
		const auto* CursorClass = Style ? Style->DesignerParts.Find(TEXT("cursor.menu")) : nullptr;
		if (CursorClass)
		{
			MenuCursor = CreateWidget<UARRunCursorView>(Controller(), CursorClass->LoadSynchronous());
			CursorClickDuration = Style->MenuCursor.bAnimateClicks ? FMath::Clamp(Style->MenuCursor.ClickDuration, 0.05f, 0.5f) : 0.0f;
		}
	}
	if (!MenuCursor)
	{
		return;
	}
	MenuLayer->PixelCursor = MenuCursor->TakeWidget();
	MenuLayer->PixelCursor->SetVisibility(EVisibility::HitTestInvisible);
	// FSceneViewport also draws a software cursor of its own while handling mouse capture.
	bPreviouslyUsingSoftwareCursors = Viewport->GetIsUsingSoftwareCursorWidgets();
	for (int32 Index = EMouseCursor::Default; Index < EMouseCursor::TotalCursorCount; ++Index)
	{
		const auto Type = static_cast<EMouseCursor::Type>(Index);
		PreviousSoftwareCursors.Add(Type, Viewport->GetSoftwareCursorWidget(Type));
		Viewport->SetSoftwareCursorWidget(Type, MenuLayer->PixelCursor);
	}
	Viewport->SetUseSoftwareCursorWidgets(true);
}

void UARMenuFlowSubsystem::ReleaseMenuCursor()
{
	if (UGameViewportClient* Viewport = LayerViewport.Get(); Viewport && MenuLayer && !PreviousSoftwareCursors.IsEmpty())
	{
		bool bStillOwnsAll = true;
		for (const auto& [Type, Previous] : PreviousSoftwareCursors)
		{
			if (Viewport->GetSoftwareCursorWidget(Type) == MenuLayer->PixelCursor)
			{
				Viewport->SetSoftwareCursorWidget(Type, Previous);
			}
			else
			{
				bStillOwnsAll = false;
			}
		}
		if (bStillOwnsAll)
		{
			Viewport->SetUseSoftwareCursorWidgets(bPreviouslyUsingSoftwareCursors);
		}
	}
	PreviousSoftwareCursors.Reset();
	CursorPressedAt = CursorReleasedAt = -1.0;
	CursorButton = FKey();
	if (MenuCursor)
	{
		MenuCursor->ApplyClick(-1.0f);
	}
}

void UARMenuFlowSubsystem::ObserveMenuPointer(const FPointerEvent& Event, bool bPressed)
{
	const FKey Button = Event.GetEffectingButton();
	if (!bHasMenuInput || !MenuCursor || CursorClickDuration <= 0.0f ||
		(Button != EKeys::LeftMouseButton && Button != EKeys::RightMouseButton))
	{
		return;
	}
	const double Now = FPlatformTime::Seconds();
	if (bPressed)
	{
		const auto* Client = LayerViewport.Get();
		const auto Viewport = Client ? Client->GetGameViewportWidget() : nullptr;
		if (Viewport && Viewport->GetCachedGeometry().GetLayoutBoundingRect().ContainsPoint(Event.GetScreenSpacePosition()))
		{
			CursorPressedAt = Now;
			CursorReleasedAt = -1.0;
			CursorButton = Button;
		}
	}
	else if (Button == CursorButton)
	{
		CursorReleasedAt = FMath::Max(Now, CursorPressedAt + 0.055);
		CursorButton = FKey();
	}
}

FSlateFontInfo UARMenuFlowSubsystem::MenuFont(int32 Size) const
{
	return Routes->Font ? FSlateFontInfo(Routes->Font.Get(), Size) : FCoreStyle::GetDefaultFontStyle(TEXT("Regular"), Size);
}

EVisibility UARMenuFlowSubsystem::MenuHitTest() const
{
	return Page == EPage::None ? EVisibility::Collapsed : EVisibility::Visible;
}

void UARMenuFlowSubsystem::PrepareBrushes()
{
	SetTexture(BackgroundBrush, Routes->TitleBackground);
	SetTexture(TorchBrush, Routes->TitleTorchStrip);
	SetTexture(IdleBrush, Routes->TitleIdleStrip);
	SetTexture(DividerBrush, Routes->DeathDivider);
	SetTexture(PanelBrush, Routes->PanelTexture);
	SetTexture(SelectorArrowBrush, Routes->SelectorArrow);
	SelectorArrowBrush.SetImageSize(FVector2D(7, 7));
	if (Routes->PanelTexture)
	{
		PanelBrush.DrawAs = ESlateBrushDrawType::Box;
		PanelBrush.Margin = FMargin(5.0f / Routes->PanelTexture->GetSizeX(), 5.0f / Routes->PanelTexture->GetSizeY());
	}
	ButtonStyle = FCoreStyle::Get().GetWidgetStyle<FButtonStyle>(TEXT("Button"));
	if (Routes->ButtonTexture && Routes->ButtonHovered && Routes->ButtonPressed)
	{
		SetButtonTexture(ButtonStyle.Normal, Routes->ButtonTexture);
		SetButtonTexture(ButtonStyle.Hovered, Routes->ButtonHovered);
		SetButtonTexture(ButtonStyle.Pressed, Routes->ButtonPressed);
		ButtonStyle.Disabled = ButtonStyle.Normal;
	}
	TabStyle = ButtonStyle;
	if (Routes->TabTexture && Routes->TabHovered)
	{
		SetButtonTexture(TabStyle.Normal, Routes->TabTexture);
		SetButtonTexture(TabStyle.Hovered, Routes->TabHovered);
	}
	SelectedTabStyle = TabStyle;
	if (Routes->TabSelected)
	{
		SetButtonTexture(SelectedTabStyle.Normal, Routes->TabSelected);
		SelectedTabStyle.Hovered = SelectedTabStyle.Normal;
	}
	if (Routes->SliderTrack && Routes->SliderFill && Routes->SliderKnob)
	{
		SliderTrackStyle.BackgroundImage = VolumeTrack;
		SetTexture(SliderTrackStyle.FillImage, Routes->SliderFill);
		SetTexture(SliderKnobStyle.NormalThumbImage, Routes->SliderKnob);
		SliderKnobStyle.NormalThumbImage.SetImageSize(FVector2D(7, 10));
		SliderKnobStyle.HoveredThumbImage = SliderKnobStyle.NormalThumbImage;
		SliderKnobStyle.DisabledThumbImage = SliderKnobStyle.NormalThumbImage;
		SliderKnobStyle.BarThickness = 4.0f;
	}
}

void UARMenuFlowSubsystem::UpdateBrushes(double Now)
{
	if (MenuCursor && CursorPressedAt >= 0.0)
	{
		const double Phase = CursorReleasedAt < 0.0 || Now < CursorReleasedAt
			? 0.2 : 0.32 + (Now - CursorReleasedAt) / (0.7 * CursorClickDuration) * 0.68;
		MenuCursor->ApplyClick(Phase < 1.0 ? static_cast<float>(Phase) : -1.0f);
		if (Phase >= 1.0)
		{
			CursorPressedAt = -1.0;
		}
	}
	if (bMainWorld)
	{
		SetStripFrame(TorchBrush, static_cast<int32>(FMath::Fmod(Now, 0.8) * 10.0), 8);
		if (Routes->TitleIdleStrip)
		{
			SetStripFrame(IdleBrush, static_cast<int32>(FMath::Fmod(Now, 3.0) * 8.0), 24);
		}
		else if (Routes->TitleIdle && Routes->TitleIdle->GetTotalDuration() > 0)
		{
			const float At = static_cast<float>(FMath::Fmod(Now, static_cast<double>(Routes->TitleIdle->GetTotalDuration())));
			SetSprite(IdleBrush, Routes->TitleIdle->GetSpriteAtTime(At, true));
		}
	}
	if (Page == EPage::Death && Routes->DeathFlipbook)
	{
		const float At = FMath::Min(static_cast<float>(Now - DeathAt), FMath::Max(0.0f, Routes->DeathFlipbook->GetTotalDuration() - 0.001f));
		SetSprite(DeathBrush, Routes->DeathFlipbook->GetSpriteAtTime(At, true));
	}
	if (Page == EPage::Death && !bDeathFocusAssigned && CanReturnFromDeath(Now))
	{
		if (const auto Button = InitialFocus.Pin())
		{
			Button->SetVisibility(EVisibility::Visible);
		}
		FocusMenu();
		bDeathFocusAssigned = true;
	}
	if (MenuLayer && (bMainWorld || Page == EPage::Death))
	{
		MenuLayer->Invalidate(EInvalidateWidgetReason::Paint);
	}
}

void UARMenuFlowSubsystem::FocusMenu()
{
	if (FSlateApplication::IsInitialized())
	{
		if (const auto Button = InitialFocus.Pin(); Button && Button->GetVisibility().IsVisible())
		{
			FSlateApplication::Get().SetKeyboardFocus(Button, EFocusCause::SetDirectly);
		}
	}
}

TSharedRef<SWidget> UARMenuFlowSubsystem::MakeButton(const FText& Label, TFunction<void()> Action,
	bool bFirst, const FButtonStyle* Style, TSharedPtr<SWidget> Content)
{
	const bool bIconOnly = Content.IsValid();
	if (!Content)
	{
		Content = SNew(STextBlock).Text(Label).Font(MenuFont(BodySize)).ColorAndOpacity(Parchment);
	}
	TSharedRef<SButton> Button = SNew(SButton)
		.ButtonStyle(Style ? Style : &ButtonStyle)
		.AccessibleText(Label)
		.HAlign(HAlign_Center)
		.VAlign(VAlign_Center)
		.ContentPadding(FMargin(bIconOnly ? 0.0f : 8.0f, 0.0f))
		.OnClicked_Lambda([this, Action = MoveTemp(Action)]
		{
			if (Travel == ETravel::None)
			{
				PlayMenuClick();
				Action();
			}
			return FReply::Handled();
		})
		[Content.ToSharedRef()];
	if (bFirst)
	{
		InitialFocus = Button;
	}
	return Button;
}

TSharedRef<SWidget> UARMenuFlowSubsystem::MakeStepper(const FText& Label, TAttribute<FText> Value, TFunction<void(int32)> Step)
{
	const auto Arrow = [this, &Step](int32 Direction)
	{
		TSharedPtr<SWidget> Icon;
		if (Routes->SelectorArrow)
		{
			Icon = SNew(SImage).Image(&SelectorArrowBrush)
				.RenderTransform(FSlateRenderTransform(FScale2D(Direction < 0 ? 1.0f : -1.0f, 1.0f)))
				.RenderTransformPivot(FVector2D(0.5, 0.5));
		}
		else
		{
			Icon = SNew(STextBlock).Text(Direction < 0 ? FText::FromString(TEXT("<")) : FText::FromString(TEXT(">")))
				.Font(MenuFont(BodySize)).ColorAndOpacity(Parchment);
		}
		return SNew(SBox).WidthOverride(36).HeightOverride(26)
		[MakeButton(Direction < 0 ? LOCTEXT("Previous", "이전") : LOCTEXT("Next", "다음"),
			[Step, Direction] { Step(Direction); }, false, nullptr, Icon)];
	};
	return SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)
		[SNew(STextBlock).Text(Label).Font(MenuFont(BodySize)).ColorAndOpacity(Parchment)]
		+ SHorizontalBox::Slot().AutoWidth()
		[Arrow(-1)]
		+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
		[
			SNew(SBox).WidthOverride(90.0f).HAlign(HAlign_Center)
			[SNew(STextBlock).Text(Value).Font(MenuFont(BodySize)).ColorAndOpacity(MenuAccentGold)]
		]
		+ SHorizontalBox::Slot().AutoWidth()
		[Arrow(1)];
}

TSharedRef<SVerticalBox> UARMenuFlowSubsystem::BuildOptions()
{
	TSharedRef<SVerticalBox> Options = SNew(SVerticalBox);
	Options->AddSlot().AutoHeight().Padding(0, 0, 0, 8)
	[SNew(STextBlock).Text(LOCTEXT("SettingsHeading", "설정")).Font(MenuFont(HeadingSize)).ColorAndOpacity(MenuAccentGold)];

	TSharedRef<SHorizontalBox> Tabs = SNew(SHorizontalBox);
	const auto AddTab = [this, &Tabs](EOptionTab Tab, const FText& Label)
	{
		const bool bSelected = OptionTab == Tab;
		Tabs->AddSlot().FillWidth(1).Padding(1)
		[
			SNew(SBox).MinDesiredHeight(24)
			[
				MakeButton(Label, [this, Tab]
				{
					if (OptionTab != Tab)
					{
						OptionTab = Tab;
						ErrorText = FText::GetEmpty();
						SetPage(EPage::Options);
					}
				},
					bSelected, bSelected ? &SelectedTabStyle : &TabStyle)
			]
		];
	};
	AddTab(EOptionTab::Sound, LOCTEXT("SoundTab", "사운드"));
	AddTab(EOptionTab::Display, LOCTEXT("DisplayTab", "해상도"));
	AddTab(EOptionTab::Frame, LOCTEXT("FrameTab", "프레임"));
	Options->AddSlot().AutoHeight().Padding(0, 0, 0, 12)[Tabs];
	TSharedRef<SVerticalBox> Fields = SNew(SVerticalBox);
	Options->AddSlot().AutoHeight()[SNew(SBox).MinDesiredHeight(109)[Fields]];

	if (OptionTab == EOptionTab::Sound)
	{
		const auto AddVolume = [this, &Fields](const FText& Label, float FOptions::*Member)
		{
			const bool bHasSliderArt = Routes->SliderTrack && Routes->SliderFill && Routes->SliderKnob;
			TSharedRef<SOverlay> Slider = SNew(SOverlay);
			if (bHasSliderArt)
			{
				Slider->AddSlot().VAlign(VAlign_Center)
				[
					SNew(SBox).HeightOverride(4).Visibility(EVisibility::HitTestInvisible)
					[
						SNew(SProgressBar).Style(&SliderTrackStyle)
						.BorderPadding(FVector2D::ZeroVector).BarFillStyle(EProgressBarFillStyle::Scale)
						.FillColorAndOpacity(FLinearColor::White)
						.Percent_Lambda([this, Member] { return TOptional<float>(Draft.*Member); })
					]
				];
			}
			Slider->AddSlot().VAlign(VAlign_Center)
			[
				SNew(SSlider).Style(bHasSliderArt ? &SliderKnobStyle : &FCoreStyle::Get().GetWidgetStyle<FSliderStyle>(TEXT("Slider")))
				.IndentHandle(!bHasSliderArt)
				.SliderBarColor(bHasSliderArt ? FLinearColor::Transparent : FLinearColor::White)
				.Value_Lambda([this, Member] { return Draft.*Member; }).StepSize(0.01f)
				.OnValueChanged_Lambda([this, Member](float Value)
				{
					Draft.*Member = FMath::RoundToFloat(Value * 100.0f) / 100.0f;
					ApplyMix(Draft);
				})
			];
			Fields->AddSlot().AutoHeight().Padding(0, 4)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)
				[SNew(STextBlock).Text(Label).Font(MenuFont(BodySize)).ColorAndOpacity(Parchment)]
				+ SHorizontalBox::Slot().FillWidth(1.4f).VAlign(VAlign_Center)
				[Slider]
				+ SHorizontalBox::Slot().AutoWidth().Padding(5, 0, 0, 0)
				[
					SNew(SBox).WidthOverride(38.0f).HAlign(HAlign_Right)
					[SNew(STextBlock).Font(MenuFont(BodySize)).ColorAndOpacity(MenuAccentGold)
						.Text_Lambda([this, Member] { return FText::AsPercent(Draft.*Member); })]
				]
			];
		};
		AddVolume(LOCTEXT("Master", "전체 음량"), &FOptions::Master);
		AddVolume(LOCTEXT("Music", "배경음"), &FOptions::Music);
		AddVolume(LOCTEXT("Effects", "효과음"), &FOptions::Effects);
	}
	else if (OptionTab == EOptionTab::Display)
	{
		Fields->AddSlot().AutoHeight().Padding(0, 3)
		[MakeStepper(LOCTEXT("VideoMode", "화면 모드"),
			TAttribute<FText>::CreateLambda([this] { return ModeLabel(Draft.Mode); }), [this](int32) { ChangeMode(); })];
		Fields->AddSlot().AutoHeight().Padding(0, 3)
		[MakeStepper(LOCTEXT("Resolution", "출력 해상도"),
			TAttribute<FText>::CreateLambda([this]
			{
				return FText::Format(LOCTEXT("ResolutionValue", "{0} × {1}"),
					FText::AsNumber(Draft.Resolution.X, &FNumberFormattingOptions::DefaultNoGrouping()),
					FText::AsNumber(Draft.Resolution.Y, &FNumberFormattingOptions::DefaultNoGrouping()));
			}), [this](int32 Direction) { ChangeResolution(Direction); })];
		Fields->AddSlot().AutoHeight().Padding(0, 3)
		[MakeStepper(LOCTEXT("GameAspect", "게임 화면비율"),
			TAttribute<FText>::CreateLambda([this] { return AspectLabel(Draft.Aspect); }), [this](int32 Direction) { ChangeAspect(Direction); })];
	}
	else
	{
		Fields->AddSlot().AutoHeight().Padding(0, 3)
		[MakeStepper(LOCTEXT("FPSLimit", "FPS 제한"),
			TAttribute<FText>::CreateLambda([this]
			{
				return Draft.FrameLimit == 0.0f ? LOCTEXT("Unlimited", "무제한") : LOCTEXT("FPS60", "60 FPS");
			}), [this](int32) { Draft.FrameLimit = Draft.FrameLimit == 0.0f ? 60.0f : 0.0f; })];
	}

	Options->AddSlot().AutoHeight().HAlign(HAlign_Right).Padding(0, 8, 0, 0)
	[
		SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 6, 0)
		[SNew(SBox).MinDesiredWidth(61).MinDesiredHeight(24)[MakeButton(LOCTEXT("Back", "뒤로"), [this] { CancelOptions(); })]]
		+ SHorizontalBox::Slot().AutoWidth()
		[SNew(SBox).MinDesiredWidth(61).MinDesiredHeight(24)[MakeButton(LOCTEXT("Done", "완료"), [this] { ApplyOptions(); })]]
	];
	Options->AddSlot().AutoHeight().Padding(0, 4, 0, 0)
	[
		SNew(SBox).HeightOverride(34).VAlign(VAlign_Top)
		[SNew(STextBlock).Font(MenuFont(BodySize)).ColorAndOpacity(MenuAccentGold).WrapTextAt(285.0f)
			.Text_Lambda([this] { return ErrorText; })]
	];
	return Options;
}

TSharedRef<SVerticalBox> UARMenuFlowSubsystem::BuildCustom()
{
	TSharedRef<SVerticalBox> Body = SNew(SVerticalBox);
	Body->AddSlot().AutoHeight().Padding(0,0,0,9)
	[
		SNew(STextBlock).Text(LOCTEXT("CustomMode","커스텀 모드")).Font(MenuFont(HeadingSize)).ColorAndOpacity(MenuAccentGold)
	];
	Body->AddSlot().AutoHeight().Padding(0,0,0,6)
	[
		MakeStepper(LOCTEXT("CustomLevel","레벨"),
			TAttribute<FText>::CreateLambda([this]
			{
				const auto* Route = SelectedCustomLevel();
				return Route ? Route->DisplayName : FText::GetEmpty();
			}),
			[this](int32 Step)
			{
				const int32 Count = CustomLevelIndices.Num();
				if (!Count) return;
				CustomSelection = (CustomSelection + Step + Count) % Count;
				ErrorText = FText::GetEmpty();
			})
	];
	Body->AddSlot().AutoHeight().Padding(0,0,0,8)
	[
		SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)
		[SNew(STextBlock).Text(LOCTEXT("Seed","시드")).Font(MenuFont(BodySize)).ColorAndOpacity(Parchment)]
		+ SHorizontalBox::Slot().FillWidth(2)
		[
			SNew(SEditableTextBox)
			.Font(MenuFont(BodySize))
			.IsEnabled_Lambda([this] { const auto* Route = SelectedCustomLevel(); return Route && Route->bAcceptsSeed; })
			.HintText_Lambda([this]
			{
				const auto* Route = SelectedCustomLevel();
				return Route && Route->bAcceptsSeed ? LOCTEXT("DefaultSeedHint","비워두면 기본 시드") : LOCTEXT("FixedSeedHint","레벨 기본 설정 사용");
			})
			.Text_Lambda([this]
			{
				const auto* Route = SelectedCustomLevel();
				return Route && Route->bAcceptsSeed ? CustomSeedText : FText::GetEmpty();
			})
			.OnTextChanged_Lambda([this](const FText& Text)
			{
				CustomSeedText = Text;
				ErrorText = FText::GetEmpty();
			})
		]
	];
	Body->AddSlot().AutoHeight()
	[
		SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().FillWidth(1).Padding(1)
		[MakeButton(LOCTEXT("CustomCancel","취소"),[this] { CloseCustom(); })]
		+ SHorizontalBox::Slot().FillWidth(1).Padding(1)
		[MakeButton(LOCTEXT("CustomStart","시작"),[this] { StartCustom(); },true)]
	];
	Body->AddSlot().AutoHeight().Padding(0,4,0,0)
	[
		SNew(STextBlock).Font(MenuFont(BodySize)).ColorAndOpacity(MenuAccentGold).WrapTextAt(265.0f)
		.Text_Lambda([this] { return ErrorText; })
		.Visibility_Lambda([this] { return ErrorText.IsEmpty() ? EVisibility::Collapsed : EVisibility::HitTestInvisible; })
	];
	return Body;
}

void UARMenuFlowSubsystem::BuildPage()
{
	if (!MenuLayer)
	{
		return;
	}
	MenuLayer->ClearChildren();
	InitialFocus.Reset();
	const EMenuFocus Focus = RequestedFocus;
	RequestedFocus = EMenuFocus::First;
	if (Page == EPage::None)
	{
		return;
	}

	const auto AddShade = [this](const FSlateBrush& Brush)
	{
		MenuLayer->AddSlot()[SNew(SImage).Image(&Brush).Visibility(EVisibility::HitTestInvisible)];
	};
	TSharedRef<SConstraintCanvas> Canvas = SNew(SConstraintCanvas);

	if (bMainWorld)
	{
		AddShade(Black);
	}
	else if (Page == EPage::Death)
	{
		MenuLayer->AddSlot()
		[
			SNew(SImage).Image(&Black).Visibility(EVisibility::HitTestInvisible)
			.ColorAndOpacity_Lambda([this]
			{
				const float Alpha = static_cast<float>(FMath::Clamp((FPlatformTime::Seconds() - DeathAt) / 0.75, 0.0, 1.0));
				return FSlateColor(FLinearColor(1, 1, 1, Alpha));
			})
		];
	}
	if (bMainWorld)
	{
		Canvas->AddSlot().Alignment(FVector2D::ZeroVector).Offset(FMargin(0, 0, 640, 360))[SNew(SImage).Image(&BackgroundBrush)];
		Canvas->AddSlot().Alignment(FVector2D::ZeroVector).Offset(FMargin(556, 166, 30, 38))[SNew(SImage).Image(&TorchBrush)];
		Canvas->AddSlot().Alignment(FVector2D::ZeroVector).Offset(FMargin(441, 240, 64, 64))[SNew(SImage).Image(&IdleBrush)];
		Canvas->AddSlot().Alignment(FVector2D::ZeroVector).Offset(FMargin(55, 69, 400, 36))
		[SNew(STextBlock).Text(Routes->Title).Font(MenuFont(TitleSize)).ColorAndOpacity(MenuAccentGold)
			.ShadowOffset(FVector2D(2, 3)).ShadowColorAndOpacity(FLinearColor(FColor(8, 14, 21)))];
		Canvas->AddSlot().Alignment(FVector2D::ZeroVector).Offset(FMargin(55, 115, 154, 1))[SNew(SImage).Image(&BrandRule)];
	}
	if (Page == EPage::Death)
	{
		Canvas->AddSlot().Alignment(FVector2D::ZeroVector).Offset(FMargin(240, 44, 160, 32))
		[
			SNew(SBox).HAlign(HAlign_Center).Visibility(EVisibility::HitTestInvisible)
			[
				SNew(STextBlock).Text(LOCTEXT("Failure", "실패")).Font(MenuFont(TitleSize))
				.ColorAndOpacity_Lambda([this] { return FSlateColor(FailureColor.CopyWithNewOpacity(DeathTitleOpacity(FPlatformTime::Seconds()))); })
				.ShadowOffset(FVector2D(1, 2))
				.ShadowColorAndOpacity_Lambda([this] { return FailureShadow.CopyWithNewOpacity(DeathTitleOpacity(FPlatformTime::Seconds())); })
			]
		];
		Canvas->AddSlot().Alignment(FVector2D::ZeroVector).Offset(FMargin(303, 85, 34, 10))
		[SNew(SImage).Image(&DividerBrush).Visibility(EVisibility::HitTestInvisible)
			.ColorAndOpacity_Lambda([this] { return FSlateColor(FLinearColor::White.CopyWithNewOpacity(DeathTitleOpacity(FPlatformTime::Seconds()))); })];
		Canvas->AddSlot().Alignment(FVector2D::ZeroVector).Offset(FMargin(288, 108, 64, 64))
		[
			SNew(SImage).Image(&DeathBrush).ColorAndOpacity_Lambda([this]
			{
				const float Alpha = static_cast<float>(FMath::Clamp((FPlatformTime::Seconds() - DeathAt - 0.16) / 0.40, 0.0, 1.0));
				return FSlateColor(FLinearColor(1, 1, 1, Alpha));
			})
		];
		const auto ReturnButton = MakeButton(LOCTEXT("ReturnMain", "메인메뉴로"),
			[this] { TravelTo(Routes->MainMenuMap); }, true);
		ReturnButton->SetVisibility(CanReturnFromDeath(FPlatformTime::Seconds()) ? EVisibility::Visible : EVisibility::Hidden);
		Canvas->AddSlot().Alignment(FVector2D::ZeroVector).Offset(FMargin(264, 204, 112, 23))[ReturnButton];
	}

	MenuLayer->AddSlot().HAlign(HAlign_Fill).VAlign(VAlign_Fill)
	[
		SNew(SScaleBox).Stretch(EStretch::ScaleToFit)
		[SNew(SBox).WidthOverride(640.0f).HeightOverride(360.0f)[Canvas]]
	];
	if (Page != EPage::Main && Page != EPage::Death)
	{
		AddShade(MenuShadeBrush);
	}

	TSharedRef<SVerticalBox> Body = SNew(SVerticalBox);
	if (Page == EPage::Main || Page == EPage::Pause)
	{
		const auto AddButton = [this, &Body](const FText& Label, TFunction<void()> Action, bool bFirst = false)
		{
			Body->AddSlot().AutoHeight().Padding(0, 0, 0, 6)
			[SNew(SBox).HeightOverride(Page == EPage::Main ? 27.0f : 24.0f)[MakeButton(Label, MoveTemp(Action), bFirst)]];
		};
		if (Page == EPage::Main)
		{
			AddButton(LOCTEXT("Play", "플레이"), [this] { TravelTo(Routes->PlayMap,ERunStart::Play); }, Focus == EMenuFocus::First);
			AddButton(LOCTEXT("Demo", "데모 플레이"), [this] { TravelTo(Routes->DemoMap,ERunStart::Demo); });
			if (!CustomLevelIndices.IsEmpty())
			{
				AddButton(LOCTEXT("CustomMode","커스텀 모드"),[this] { OpenCustom(); });
			}
		}
		else
		{
			Body->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(0, 0, 0, 8)
			[SNew(STextBlock).Text(LOCTEXT("PauseHeading", "일시정지")).Font(MenuFont(HeadingSize)).ColorAndOpacity(MenuAccentGold)];
			AddButton(LOCTEXT("Resume", "계속하기"), [this] { Resume(); }, Focus == EMenuFocus::First);
		}
		AddButton(LOCTEXT("Settings", "설정"), [this] { OpenOptions(); }, Focus == EMenuFocus::Settings);
		AddButton(LOCTEXT("Quit", "종료"), [this] { RequestExit(); }, Focus == EMenuFocus::Quit);
	}
	else if (Page == EPage::Custom)
	{
		Body = BuildCustom();
	}
	else if (Page == EPage::Options)
	{
		Body = BuildOptions();
	}
	else if (Page == EPage::ConfirmExit || Page == EPage::ConfirmVideo)
	{
		const bool bVideo = Page == EPage::ConfirmVideo;
		Body->AddSlot().AutoHeight().Padding(0, 0, 0, 8)
		[
			SNew(STextBlock).Font(MenuFont(BodySize)).ColorAndOpacity(Parchment).WrapTextAt(260.0f)
			.Text_Lambda([this, bVideo]
			{
				if (bVideo)
				{
					const int32 Seconds = FMath::Max(0, FMath::CeilToInt(VideoDeadline - FPlatformTime::Seconds()));
					return FText::Format(LOCTEXT("KeepVideo", "이 화면을 유지할까요? ({0}초)"), FText::AsNumber(Seconds));
				}
				return bMainWorld ? LOCTEXT("QuitApp", "게임을 종료할까요?") :
					LOCTEXT("EndRun", "현재 플레이를 종료하고 메인메뉴로 돌아갈까요?");
			})
		];
		Body->AddSlot().AutoHeight()
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().FillWidth(1).Padding(1)
			[MakeButton(LOCTEXT("Cancel", "취소"), [this, bVideo] { if (bVideo) { RejectVideo(); } else { CancelExit(); } }, true)]
			+ SHorizontalBox::Slot().FillWidth(1).Padding(1)
			[MakeButton(bVideo ? LOCTEXT("Keep", "이 화면 유지") : LOCTEXT("Confirm", "확인"),
				[this, bVideo] { if (bVideo) { KeepOptions(); } else { ConfirmExit(); } })]
		];
	}

	if (Page != EPage::Options && Page != EPage::Custom && !ErrorText.IsEmpty())
	{
		Body->AddSlot().AutoHeight().Padding(0, 4, 0, 0)
		[SNew(STextBlock).Text(ErrorText).Font(MenuFont(BodySize)).ColorAndOpacity(MenuAccentGold).WrapTextAt(265.0f)];
	}
	if (Page == EPage::Main)
	{
		const float Height = CustomLevelIndices.IsEmpty() ? 136.0f : 169.0f;
		Canvas->AddSlot().Alignment(FVector2D::ZeroVector).Offset(FMargin(55, 145, 154, Height))[Body];
	}
	else if (Page != EPage::Death)
	{
		TSharedRef<SOverlay> PanelCanvas = SNew(SOverlay)
			+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)
			[
				SNew(SBox).WidthOverride(Page == EPage::Pause ? 164.0f : 312.0f)
				[SNew(SBorder).Padding(12.0f).BorderImage(Routes->PanelTexture ? &PanelBrush : &Black)[Body]]
			];
		MenuLayer->AddSlot()
		[
			SNew(SScaleBox).Stretch(EStretch::ScaleToFit)
			[SNew(SBox).WidthOverride(640.0f).HeightOverride(360.0f)[PanelCanvas]]
		];
	}
	else if (!ErrorText.IsEmpty())
	{
		Canvas->AddSlot().Alignment(FVector2D::ZeroVector).Offset(FMargin(236, 237, 168, 26))[Body];
	}
}

#undef LOCTEXT_NAMESPACE
