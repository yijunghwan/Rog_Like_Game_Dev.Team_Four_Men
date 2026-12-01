#include "Map/ARRoomTransitionWidget.h"
#include "Map/ARRoomTransitionSubsystem.h"
#include "Blueprint/WidgetTree.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/Image.h"
#include "Components/TextBlock.h"
#include "Engine/Font.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "PaperFlipbook.h"
#include "PaperSprite.h"
#include "Rendering/SlateRenderer.h"

namespace
{
// Layout (2026-11-27 user request): the runner sits at the screen centre, the text right below it, the floor below the text.
constexpr float RunnerGap = 4.f;            // runner bottom → '이동중' top (logical px)
constexpr float FloorGap = 2.f;             // '이동중' bottom → 'N층' top (logical px)
constexpr int32 DustPoolSize = 3;
// Dust placement inside the 32×32 cells: runner foot contact ≈ (13,28), dust sprite pivot (17,18).
const FVector2D RunnerFoot(13.f, 28.f);
const FVector2D DustPivot(17.f, 18.f);
constexpr float StridePixelsPerCycle = 24.f; // one 8-frame run cycle covers 24 source px (player 0.3.3.2 stride rule)

FSlateFontInfo MakeFont(float LocalHeight)
{
	const auto* S = GetDefault<UARRoomTransitionSettings>();
	const UObject* FontObject = S->Font.TryLoad();
	return FontObject ? FSlateFontInfo(FontObject, FMath::Max(1.f, LocalHeight * 0.75f)) : FCoreStyle::GetDefaultFontStyle(TEXT("Regular"), FMath::Max(1, FMath::RoundToInt(LocalHeight * 0.75f)));
}
}

void UARRoomTransitionWidget::BuildDefaultTree()
{
	auto* Root = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("Root"));
	WidgetTree->RootWidget = Root;
	auto Full = [](UCanvasPanelSlot* CanvasSlot) { CanvasSlot->SetAnchors(FAnchors(0, 0, 1, 1)); CanvasSlot->SetOffsets(FMargin(0)); };
	auto* BlackImage = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("Black"));
	BlackImage->SetColorAndOpacity(FLinearColor::Black);
	Full(Root->AddChildToCanvas(BlackImage));
	auto* Box = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("LoadingBox"));
	Full(Root->AddChildToCanvas(Box));
	auto* Dust = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("LoadingDust"));
	Full(Box->AddChildToCanvas(Dust));
	Box->AddChildToCanvas(WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("LoadingRunner")));
	Box->AddChildToCanvas(WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), TEXT("LoadingWord")));
	Box->AddChildToCanvas(WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), TEXT("LoadingDots")));
	Box->AddChildToCanvas(WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), TEXT("FloorLabel")));
}

void UARRoomTransitionWidget::BindNamed()
{
	Black = Cast<UImage>(GetWidgetFromName(TEXT("Black")));
	LoadingBox = Cast<UCanvasPanel>(GetWidgetFromName(TEXT("LoadingBox")));
	LoadingDust = Cast<UCanvasPanel>(GetWidgetFromName(TEXT("LoadingDust")));
	LoadingRunner = Cast<UImage>(GetWidgetFromName(TEXT("LoadingRunner")));
	LoadingWord = Cast<UTextBlock>(GetWidgetFromName(TEXT("LoadingWord")));
	LoadingDots = Cast<UTextBlock>(GetWidgetFromName(TEXT("LoadingDots")));
	FloorLabel = Cast<UTextBlock>(GetWidgetFromName(TEXT("FloorLabel")));
	const auto* S = GetDefault<UARRoomTransitionSettings>();
	RunnerBook = Cast<UPaperFlipbook>(S->RunnerFlipbook.TryLoad());
	DustBook = S->bShowDust ? Cast<UPaperFlipbook>(S->DustFlipbook.TryLoad()) : nullptr;
	if (LoadingDust && DustPool.IsEmpty())
		for (int32 I = 0; I < DustPoolSize; ++I)
		{
			auto* Image = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass());
			Image->SetVisibility(ESlateVisibility::Collapsed); Image->SetColorAndOpacity(S->DustTint);
			if (auto* CanvasSlot = LoadingDust->AddChildToCanvas(Image)) CanvasSlot->SetAnchors(FAnchors(0, 0));
			DustPool.Add(Image);
		}
	for (UTextBlock* Text : {LoadingWord.Get(), LoadingDots.Get(), FloorLabel.Get()})
		if (Text) { Text->SetColorAndOpacity(FSlateColor(S->TextColor)); Text->SetAutoWrapText(false); }
	if (LoadingWord) LoadingWord->SetText(S->MovingText);
	if (LoadingDots) LoadingDots->SetText(FText::GetEmpty());
	SetVisibility(ESlateVisibility::HitTestInvisible);
}

TSharedRef<SWidget> UARRoomTransitionWidget::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget) BuildDefaultTree();
	BindNamed();
	LastLocalSize = FVector2D::ZeroVector;
	return Super::RebuildWidget();
}

void UARRoomTransitionWidget::PlaceChild(UWidget* Child, FVector2D TopLeft, FVector2D Size)
{
	auto* CanvasSlot = Child ? Cast<UCanvasPanelSlot>(Child->Slot) : nullptr; if (!CanvasSlot) return;
	// Snap to whole physical pixels so the dot font and sprites stay crisp.
	auto Snap = [this](double V) { return PixelToLocal > 0 ? FMath::RoundToDouble(V / PixelToLocal) * PixelToLocal : V; };
	CanvasSlot->SetAnchors(FAnchors(0, 0)); CanvasSlot->SetAlignment(FVector2D::ZeroVector); CanvasSlot->SetAutoSize(false);
	CanvasSlot->SetPosition(FVector2D(Snap(TopLeft.X), Snap(TopLeft.Y))); CanvasSlot->SetSize(FVector2D(Snap(Size.X), Snap(Size.Y)));
}

void UARRoomTransitionWidget::ApplyLayout(const FGeometry& Geometry)
{
	const FVector2D Local = Geometry.GetLocalSize(), Absolute = Geometry.GetAbsoluteSize();
	if (Local.X <= 0 || Local.Y <= 0 || Absolute.Y <= 0) return;
	LastLocalSize = Local;
	PixelToLocal = float(Local.Y / Absolute.Y);
	const int32 PhysicalScale = FMath::Max(1, FMath::FloorToInt(float(Absolute.Y) / 360.f)); // integer scale keeps pixel art crisp
	Unit = PhysicalScale * PixelToLocal; // local units per logical pixel
	const auto* S = GetDefault<UARRoomTransitionSettings>();
	const FSlateFontInfo TextFont = MakeFont(S->TextPixelSize * Unit), FloorFont = MakeFont(S->FloorPixelSize * Unit);
	const TSharedRef<FSlateFontMeasure> Measure = FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
	const FVector2D WordSize = Measure->Measure(S->MovingText, TextFont), DotsSize = Measure->Measure(FText::FromString(TEXT("...")), TextFont);
	const float RunnerSize = 32.f * S->RunnerScale * Unit;
	RunnerTopLeft = FVector2D((Local.X - RunnerSize) * 0.5, (Local.Y - RunnerSize) * 0.5);
	const double TextTop = RunnerTopLeft.Y + RunnerSize + RunnerGap * Unit;
	const double Left = (Local.X - (WordSize.X + DotsSize.X)) * 0.5;
	if (LoadingWord) { LoadingWord->SetFont(TextFont); PlaceChild(LoadingWord, FVector2D(Left, TextTop), WordSize); }
	if (LoadingDots) { LoadingDots->SetFont(TextFont); LoadingDots->SetJustification(ETextJustify::Left); PlaceChild(LoadingDots, FVector2D(Left + WordSize.X, TextTop), DotsSize); }
	if (FloorLabel)
	{
		FloorLabel->SetFont(FloorFont);
		const FVector2D FloorSize = Measure->Measure(FloorLabel->GetText(), FloorFont);
		PlaceChild(FloorLabel, FVector2D((Local.X - FloorSize.X) * 0.5, TextTop + WordSize.Y + FloorGap * Unit), FloorSize);
	}
	if (LoadingRunner) PlaceChild(LoadingRunner, RunnerTopLeft, FVector2D(RunnerSize));
	for (UImage* Puff : DustPool) if (auto* CanvasSlot = Puff ? Cast<UCanvasPanelSlot>(Puff->Slot) : nullptr) CanvasSlot->SetSize(FVector2D(RunnerSize));
}

void UARRoomTransitionWidget::NativeTick(const FGeometry& Geometry, float DeltaTime)
{
	Super::NativeTick(Geometry, DeltaTime);
	if (!Geometry.GetLocalSize().Equals(LastLocalSize, 0.5)) ApplyLayout(Geometry);
}

void UARRoomTransitionWidget::SetBlackAlpha(float Alpha)
{
	if (Black) Black->SetColorAndOpacity(FLinearColor(0, 0, 0, Alpha));
	if (Black) Black->SetVisibility(Alpha > 0.f ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
}

void UARRoomTransitionWidget::SetLoadingVisible(bool bVisible, int32 FloorNumber)
{
	bLoadingVisible = bVisible; Floor = FloorNumber; DotCount = -1; RunnerFrame = -1; Shown = 0;
	if (FloorLabel) FloorLabel->SetText(FText::Format(GetDefault<UARRoomTransitionSettings>()->FloorFormat, FText::AsNumber(FloorNumber)));
	LastLocalSize = FVector2D::ZeroVector; // Floor text width may change.
	if (LoadingBox) LoadingBox->SetVisibility(bVisible ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
	if (bVisible) TickLoading(0);
	else for (UImage* Puff : DustPool) if (Puff) Puff->SetVisibility(ESlateVisibility::Collapsed);
}

void UARRoomTransitionWidget::TickLoading(double Seconds)
{
	if (!bLoadingVisible) return;
	Shown = Seconds;
	const auto* S = GetDefault<UARRoomTransitionSettings>();
	const int32 Dots = 1 + int32(FMath::FloorToDouble(Seconds / FMath::Max(0.05f, S->DotIntervalSeconds))) % 3;
	if (Dots != DotCount && LoadingDots) { DotCount = Dots; LoadingDots->SetText(FText::FromString(FString::ChrN(Dots, TEXT('.')))); }
	if (RunnerBook && RunnerBook->GetNumKeyFrames() > 0 && LoadingRunner)
	{
		const int32 Frame = int32(FMath::FloorToDouble(Seconds * RunnerBook->GetFramesPerSecond())) % RunnerBook->GetNumKeyFrames();
		if (Frame != RunnerFrame)
		{
			RunnerFrame = Frame;
			if (UPaperSprite* Sprite = RunnerBook->GetKeyFrameChecked(Frame).Sprite) LoadingRunner->SetBrushFromAtlasInterface(Sprite, false);
		}
	}
	UpdateDust(Seconds);
}

void UARRoomTransitionWidget::UpdateDust(double Seconds)
{
	if (!DustBook || DustBook->GetNumKeyFrames() == 0 || !RunnerBook || RunnerBook->GetNumKeyFrames() == 0) return;
	const auto* S = GetDefault<UARRoomTransitionSettings>();
	const double RunFps = FMath::Max(1.f, RunnerBook->GetFramesPerSecond()), DustFps = FMath::Max(1.f, DustBook->GetFramesPerSecond());
	const double Half = (RunnerBook->GetNumKeyFrames() * 0.5) / RunFps;           // one puff per half cycle (alternating feet)
	const double Life = DustBook->GetNumKeyFrames() / DustFps;
	const double Speed = StridePixelsPerCycle / (RunnerBook->GetNumKeyFrames() / RunFps); // source px per second, drifts backwards
	const float Scale = S->RunnerScale * Unit;
	int32 Used = 0;
	for (int64 K = FMath::FloorToInt64(Seconds / Half); K >= 0 && Used < DustPool.Num(); --K)
	{
		const double Age = Seconds - K * Half; if (Age >= Life) break;
		UImage* Puff = DustPool[Used++]; if (!Puff) continue;
		const int32 Frame = FMath::Min(DustBook->GetNumKeyFrames() - 1, int32(Age * DustFps));
		if (UPaperSprite* Sprite = DustBook->GetKeyFrameChecked(Frame).Sprite) Puff->SetBrushFromAtlasInterface(Sprite, false);
		const FVector2D Pos = RunnerTopLeft + (RunnerFoot - DustPivot) * Scale - FVector2D(Age * Speed * Scale, 0);
		PlaceChild(Puff, Pos, FVector2D(32.f * Scale));
		Puff->SetVisibility(ESlateVisibility::HitTestInvisible);
	}
	for (int32 I = Used; I < DustPool.Num(); ++I) if (DustPool[I]) DustPool[I]->SetVisibility(ESlateVisibility::Collapsed);
}
