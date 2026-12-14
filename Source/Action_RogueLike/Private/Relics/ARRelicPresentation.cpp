#include "Relics/ARRelicPresentation.h"
#include "Relics/ARRelicRules.h"
#include "Relics/ARRelicVfx.h"

#include "Blueprint/UserWidget.h"
#include "Blueprint/WidgetLayoutLibrary.h"
#include "Camera/CameraShakeBase.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/GameViewportClient.h"
#include "Components/Border.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/Image.h"
#include "Components/ScaleBox.h"
#include "Components/SizeBox.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Components/WrapBox.h"
#include "Acquisition/ARRunRichText.h"
#include "Blueprint/SlateBlueprintLibrary.h"
#include "Blueprint/WidgetTree.h"
#include "Components/TextBlock.h"
#include "Acquisition/ARRunTooltip.h"
#include "Acquisition/ARRunUIStyle.h"
#include "Acquisition/ARRunDescription.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "Rendering/SlateRenderer.h"
#include "Engine/Font.h"
#include "Engine/World.h"
#include "Foundation/Blueprint/ARItemCatalogBlueprintLibrary.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Core/ARBodyCenter.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/PackageName.h"
#include "PaperSprite.h"
#include "PaperSpriteComponent.h"
#include "TimerManager.h"

namespace ARRelicPresentation
{
const TCHAR* SettingsPath = TEXT("/Game/Game/Objects/Items/Relics/Presentation/DA_RelicPresentation.DA_RelicPresentation");
constexpr float UnitsPerPixel = 3.125f; // 32 px = 100 cm
float EaseOut(float K) { K = FMath::Clamp(K, 0.f, 1.f); return 1.f - FMath::Pow(1.f - K, 3.f); }
/** Round "pill" (half-height corners) for tier chips and set tags; tinted by the Border's brush colour. */
FSlateBrush Pill()
{
	FSlateBrush Brush;
	Brush.DrawAs = ESlateBrushDrawType::RoundedBox;
	Brush.TintColor = FSlateColor(FLinearColor::White);
	Brush.OutlineSettings.RoundingType = ESlateBrushRoundingType::HalfHeightRadius;
	Brush.OutlineSettings.Width = 0;
	return Brush;
}
/** Outlined pill: Fill inside, 1 px Outline. Used with BrushColor = white. */
FSlateBrush OutlinePill(FLinearColor Fill, FLinearColor Outline)
{
	FSlateBrush Brush = Pill();
	Brush.TintColor = FSlateColor(Fill);
	Brush.OutlineSettings.Width = 1;
	Brush.OutlineSettings.Color = FSlateColor(Outline);
	Brush.OutlineSettings.bUseBrushTransparency = false;
	return Brush;
}
FLinearColor Accent(const UARRunUIStyle* Style) { return Style ? Style->AccentColor : FLinearColor(.91f, .71f, .37f, 1); }
const FLinearColor Bright(1.f, .95f, .78f, 1.f);
/** Hover text for a card's set name: owned count, every stage (active ones coloured by the run description markup) and the members still missing. */
FText SetTooltip(const FARRelicSetInfo& Set, const AARPlayerCharacter* Player, const UARItemDefinition* CardRelic, FString& OutHeading)
{
	const FString Tag = TEXT("Set.") + Set.SetId.ToString();
	const int32 Owned = UARRelicPresentationLibrary::CountOwnedSetMembers(Player, Set.SetId);
	OutHeading = FString::Printf(TEXT("%s 세트"), *Set.DisplayName.ToString());
	FString Body = FString::Printf(TEXT("보유 %d/%d"), Owned, Set.MemberCount); // whether this card reaches a stage is shown by the glowing set name
	for (const FARRelicSetStage& Stage : Set.Stages)
		Body += FString::Printf(TEXT("\n<세트 태그=\"%s\" 필요=\"%d\">%d개: %s</>"), *Tag, Stage.Count, Stage.Count, *Stage.Summary.ToString());
	TSet<const UARItemDefinition*> Have;
	if (const UARLoadoutComponent* Loadout = Player ? Player->GetLoadoutComponent() : nullptr)
		for (const FARLoadoutItemSnapshot& Item : Loadout->GetLoadoutInventory()) Have.Add(Item.Definition);
	TArray<UARItemDefinition*> Members = UARItemCatalogBlueprintLibrary::FindItemsByAdditionalTag(Tag, FGameplayTag());
	Members.Sort([](const UARItemDefinition& A, const UARItemDefinition& B) { return A.ItemId < B.ItemId; });
	TArray<FString> Missing, Got;
	for (const UARItemDefinition* Member : Members)
	{
		if (!Member) continue;
		FString Name = Member->DisplayName.ToString();
		if (Have.Contains(Member)) { Got.Add(Name); continue; }
		if (Member == CardRelic) Name += TEXT("(이 카드)");
		Missing.Add(Name);
	}
	if (Got.Num()) Body += TEXT("\n보유: ") + FString::Join(Got, TEXT(", "));
	if (Missing.Num()) Body += TEXT("\n남은 유물: ") + FString::Join(Missing, TEXT(", "));
	return FText::FromString(Body);
}
float TextWidth(const FText& Text, const FSlateFontInfo& Font)
{
	if (!FSlateApplication::IsInitialized()) return Text.ToString().Len() * Font.Size;
	return FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(Text, Font).X;
}
}

// ---------------------------------------------------------------- settings
const FARRelicSetInfo* UARRelicPresentationSettings::FindSet(FName SetId) const
{
	if (SetId.IsNone()) return nullptr;
	return Sets.FindByPredicate([SetId](const FARRelicSetInfo& Set) { return Set.SetId == SetId; });
}

FLinearColor UARRelicPresentationSettings::TierColor(int32 Tier) const
{
	// 0.10.0.7 S19: 5 = T5, 6 = 저주, 7 = 조건부
	static const FLinearColor Fallback[7] = { FLinearColor(FColor(232, 226, 207)), FLinearColor(FColor(111, 176, 240)), FLinearColor(FColor(185, 138, 232)), FLinearColor(FColor(242, 192, 74)),
		FLinearColor(FColor(255, 92, 92)), FLinearColor(FColor(150, 70, 110)), FLinearColor(FColor(90, 214, 196)) };
	const int32 Index = FMath::Clamp(Tier, 1, 7) - 1;
	return TierColors.IsValidIndex(Index) ? TierColors[Index] : Fallback[Index];
}

// ---------------------------------------------------------------- library
int32 UARRelicPresentationLibrary::ParseTier(const TArray<FString>& Tags)
{
	int32 Best = 0;
	for (const FString& Raw : Tags)
	{
		const FString Tag = Raw.TrimStartAndEnd();
		if (Tag.Len() == 2 && (Tag[0] == TEXT('T') || Tag[0] == TEXT('t')) && FChar::IsDigit(Tag[1]))
			Best = FMath::Max(Best, FMath::Clamp(Tag[1] - TEXT('0'), 0, 5));
	}
	return Best;
}

FName UARRelicPresentationLibrary::ParseSetId(const TArray<FString>& Tags)
{
	const TArray<FName> Ids = ParseSetIds(Tags);
	return Ids.Num() ? Ids[0] : NAME_None;
}

TArray<FName> UARRelicPresentationLibrary::ParseSetIds(const TArray<FString>& Tags)
{
	TArray<FName> Ids;
	for (const FString& Raw : Tags)
	{
		const FString Tag = Raw.TrimStartAndEnd();
		if (Tag.StartsWith(TEXT("Set."), ESearchCase::IgnoreCase) && Tag.Len() > 4) Ids.AddUnique(FName(*Tag.Mid(4).ToUpper()));
	}
	return Ids;
}

EARRelicTierKind UARRelicPresentationLibrary::ParseTierKind(const TArray<FString>& Tags)
{
	for (const FString& Raw : Tags)
	{
		const FString Tag = Raw.TrimStartAndEnd();
		if (Tag.Equals(TEXT("Curse"), ESearchCase::IgnoreCase)) return EARRelicTierKind::Curse;
		if (Tag.Equals(TEXT("Conditional"), ESearchCase::IgnoreCase)) return EARRelicTierKind::Conditional;
	}
	const int32 Tier = ParseTier(Tags);
	return Tier > 0 ? static_cast<EARRelicTierKind>(Tier) : EARRelicTierKind::None;
}

int32 UARRelicPresentationLibrary::TierKindToDisplayTier(EARRelicTierKind Kind)
{
	return static_cast<int32>(Kind);  // None 0, T1~T5 1~5, Curse 6, Conditional 7
}

TArray<FName> UARRelicPresentationLibrary::GetRelicSetIds(const UARItemDefinition* Definition)
{
	return Definition ? ParseSetIds(Definition->AdditionalTags) : TArray<FName>();
}

bool UARRelicPresentationLibrary::IsRelicInSet(const UARItemDefinition* Definition, FName SetId)
{
	return !SetId.IsNone() && GetRelicSetIds(Definition).Contains(SetId);
}

EARRelicTierKind UARRelicPresentationLibrary::GetRelicTierKind(const UARItemDefinition* Definition)
{
	return Definition ? ParseTierKind(Definition->AdditionalTags) : EARRelicTierKind::None;
}

int32 UARRelicPresentationLibrary::GetRelicDisplayTier(const UARItemDefinition* Definition)
{
	return TierKindToDisplayTier(GetRelicTierKind(Definition));
}

int32 UARRelicPresentationLibrary::GetRelicTier(const UARItemDefinition* Definition)
{
	return Definition ? ParseTier(Definition->AdditionalTags) : 0;
}

FName UARRelicPresentationLibrary::GetRelicSetId(const UARItemDefinition* Definition)
{
	return Definition ? ParseSetId(Definition->AdditionalTags) : NAME_None;
}

int32 UARRelicPresentationLibrary::CountOwnedSetMembers(const AARPlayerCharacter* Player, FName SetId)
{
	if (!Player || SetId.IsNone()) return 0;
	return UARItemCatalogBlueprintLibrary::CountOwnedItemsByAdditionalTag(Player, TEXT("Set.") + SetId.ToString(), FGameplayTag());
}

UARRelicPresentationSettings* UARRelicPresentationLibrary::GetSettings()
{
	static TWeakObjectPtr<UARRelicPresentationSettings> Cached;
	if (!Cached.IsValid()) Cached = LoadObject<UARRelicPresentationSettings>(nullptr, ARRelicPresentation::SettingsPath);
	return Cached.Get();
}

int32 UARRelicPresentationLibrary::ReachedStage(const FARRelicSetInfo& Set, int32 Count)
{
	int32 Best = 0;
	for (const FARRelicSetStage& Stage : Set.Stages) if (Stage.Count <= Count) Best = FMath::Max(Best, Stage.Count);
	return Best;
}

bool UARRelicPresentationLibrary::IsFinalStage(const FARRelicSetInfo& Set, int32 Stage)
{
	int32 Top = 0;
	for (const FARRelicSetStage& Each : Set.Stages) Top = FMath::Max(Top, Each.Count);
	return Stage > 0 && Stage == Top;
}

const FARRelicSetStage* UARRelicPresentationLibrary::FindStage(const FARRelicSetInfo& Set, int32 Stage)
{
	return Set.Stages.FindByPredicate([Stage](const FARRelicSetStage& Each) { return Each.Count == Stage; });
}

FText UARRelicPresentationLibrary::MakeSetLine(const FARRelicSetInfo& Set, int32 Owned, bool& bReachesStage)
{
	const int32 Total = FMath::Max(1, Set.MemberCount), Now = FMath::Clamp(Owned, 0, Total), Next = FMath::Min(Total, Now + 1);
	bReachesStage = Next > Now && FindStage(Set, Next) != nullptr;
	// Small tag beside the card name: the count after taking this card, e.g. "전하 2/5".
	return FText::FromString(FString::Printf(TEXT("%s %d/%d"), *Set.DisplayName.ToString(), Next, Total));
}

UPaperSprite* UARRelicPresentationLibrary::FindRelicSprite(const UARItemDefinition* Definition)
{
	if (!Definition) return nullptr;
	// /Game/Game/Objects/Items/Relics/<Active|Passive>/N053/Data/DA_Relic_N053
	const FString Path = Definition->GetOutermost()->GetName();
	const int32 At = Path.Find(TEXT("/Relics/"));
	if (At == INDEX_NONE) return nullptr;
	FString Rest = Path.Mid(At + 8), Kind, After;
	if (!Rest.Split(TEXT("/"), &Kind, &After)) return nullptr;
	FString Id = FPackageName::GetShortName(Path);
	if (!Id.RemoveFromStart(TEXT("DA_Relic_"))) return nullptr;
	for (const TCHAR* Prefix : { TEXT("SPR_Relic_"), TEXT("S_Relic_") })
	{
		const FString Name = Prefix + Id;
		if (auto* Sprite = LoadObject<UPaperSprite>(nullptr, *FString::Printf(TEXT("/Game/Game/Art/Items/Relics/%s/Sprites/%s.%s"), *Kind, *Name, *Name), nullptr, LOAD_NoWarn | LOAD_Quiet)) return Sprite;
	}
	return nullptr;
}

void UARRelicPresentationLibrary::DecorateRelicCard(UUserWidget* Card, const UARItemDefinition* Relic, const AARPlayerCharacter* Player, float RevealDelay, UARRunUIStyle* Style)
{
	if (!Card) return;
	const UARRelicPresentationSettings* Settings = GetSettings();
	const int32 Tier = GetRelicTier(Relic);
	const bool bTier = Settings && Relic && Tier > 0;
	const FLinearColor Color = bTier ? Settings->TierColor(FMath::Max(Tier, GetRelicDisplayTier(Relic))) : FLinearColor::White;
	auto Find = [Card](const TCHAR* Name) { return Card->GetWidgetFromName(FName(Name)); };
	static const TCHAR* Edges[] = { TEXT("TierTop"), TEXT("TierBottom"), TEXT("TierLeft"), TEXT("TierRight") };
	for (const TCHAR* Name : Edges)
		if (auto* Edge = Cast<UImage>(Find(Name))) { Edge->SetColorAndOpacity(Color); Edge->SetVisibility(bTier ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed); }
	// Tier is shown by colour only (edges + name); the old tier chip stays hidden.
	if (auto* Chip = Find(TEXT("TierChip"))) Chip->SetVisibility(ESlateVisibility::Collapsed);
	if (bTier) if (auto* Name = Cast<UTextBlock>(Find(TEXT("Name")))) Name->SetColorAndOpacity(Color);

	// The set badge uses the card's font and the same gold for every set.
	bool bLine = false;
	UWidget* LineWidget = Find(TEXT("SetLine"));
	auto* TagText = Cast<UTextBlock>(Find(TEXT("SetLineText")));
	UTextBlock* KindLabel = Cast<UTextBlock>(Find(TEXT("Kind")));
	if (Settings && Relic && LineWidget && TagText)
		if (const FARRelicSetInfo* Set = Settings->FindSet(GetRelicSetId(Relic)))
		{
			bool bReach = false;
			MakeSetLine(*Set, CountOwnedSetMembers(Player, Set->SetId), bReach);
			// Same look for every set: accent-gold outline and text. Only a card that would reach a stage glows (pulses).
			const FLinearColor RelicGold = ARRelicPresentation::Accent(Style);
			auto* Box = Cast<UBorder>(LineWidget);
			if (Box) { Box->SetBrush(ARRelicPresentation::OutlinePill(FLinearColor::Transparent, RelicGold)); Box->SetBrushColor(FLinearColor::White); Box->SetPadding(FMargin(4, 0, 4, 0)); }
			if (KindLabel) TagText->SetFont(KindLabel->GetFont());
			TagText->SetText(Set->DisplayName);
			TagText->SetColorAndOpacity(RelicGold);
			TagText->SetVisibility(ESlateVisibility::HitTestInvisible);
			if (auto* TagSlot = Cast<UCanvasPanelSlot>(LineWidget->Slot))
			{
				UWidget* ChipWidget = Find(TEXT("TierChip"));
				auto* ChipSlot = ChipWidget ? Cast<UCanvasPanelSlot>(ChipWidget->Slot) : nullptr;
				const FVector2D At = ChipSlot ? ChipSlot->GetPosition() : FVector2D(2, 2);
				const float Height = ChipSlot ? ChipSlot->GetSize().Y : 15.f;
				TagSlot->SetAutoSize(false);
				TagSlot->SetPosition(At);
				TagSlot->SetSize(FVector2D(ARRelicPresentation::TextWidth(Set->DisplayName, TagText->GetFont()) + 10.f, Height));
				if (auto* KindSlot = Cast<UCanvasPanelSlot>(KindLabel ? KindLabel->Slot : nullptr))
				{
					const FVector2D KindPosition = KindSlot->GetPosition();
					const FVector2D KindSize = KindSlot->GetSize();
					const double Left = FMath::Max(KindPosition.X, At.X + TagSlot->GetSize().X + 6.);
					const double Right = KindPosition.X + KindSize.X;
					if (Left < Right)
					{
						KindSlot->SetPosition({Left, KindPosition.Y});
						KindSlot->SetSize({Right - Left, KindSize.Y});
					}
				}
			}
			auto* Presentation = Card->GetWorld() ? Card->GetWorld()->GetSubsystem<UARRelicPresentationSubsystem>() : nullptr;
			if (!Presentation || !Presentation->RegisterSetHost(LineWidget, Set->SetId, Relic, Style, bReach))
			{
				FString Heading;
				const FText Body = ARRelicPresentation::SetTooltip(*Set, Player, Relic, Heading);
				UARRunTooltip::Attach(LineWidget, Style, FText::FromString(Heading + TEXT("\n") + Body.ToString()));
			}
			else if (!Cast<USizeBox>(LineWidget->GetToolTip()))
			{
				// The badge has its own hover panel, so intercept the parent card's Slate tooltip.
				LineWidget->SetToolTip(NewObject<USizeBox>(LineWidget));
			}
			bLine = true;
		}
	// Visible (not hit-test invisible) so the set name receives hover for its tooltip.
	if (LineWidget) LineWidget->SetVisibility(bLine ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);

	// The card stays visible and clickable at once (players may pick immediately); only its tier edge lights up in order:
	// dim -> white -> tier colour, lower tiers first, T3+ last with a second blink.
	if (RevealDelay < 0 || !bTier || !Card->GetWorld()) return;
	auto Paint = [](UUserWidget* View, FLinearColor Value)
	{
		for (const TCHAR* Name : Edges) if (auto* Edge = Cast<UImage>(View->GetWidgetFromName(FName(Name)))) Edge->SetColorAndOpacity(Value);
	};
	Paint(Card, FLinearColor(Color.R * .35f, Color.G * .35f, Color.B * .35f, 1));
	TWeakObjectPtr<UUserWidget> Weak(Card);
	TArray<TPair<float, FLinearColor>> Steps = { { RevealDelay, FLinearColor::White }, { RevealDelay + .12f, Color } };
	if (Tier >= 3) { Steps.Emplace(RevealDelay + .24f, FLinearColor::White); Steps.Emplace(RevealDelay + .36f, Color); }
	for (const auto& Step : Steps)
	{
		FTimerHandle Handle;
		const FLinearColor Value = Step.Value;
		Card->GetWorld()->GetTimerManager().SetTimer(Handle, FTimerDelegate::CreateWeakLambda(Card, [Weak, Value, Paint]() { if (UUserWidget* View = Weak.Get()) Paint(View, Value); }), Step.Key, false);
	}
}

// ---------------------------------------------------------------- shop
void UARRelicPresentationLibrary::DecorateShopOffer(UUserWidget* Cell, const UARItemDefinition* Relic, UARRunUIStyle* Style)
{
	if (!Cell) return;
	const UARRelicPresentationSettings* Settings = GetSettings();
	const int32 Tier = GetRelicTier(Relic);
	const bool bTier = Settings && Relic && Tier > 0;
	const FLinearColor Color = bTier ? Settings->TierColor(FMath::Max(Tier, GetRelicDisplayTier(Relic))) : FLinearColor::White;
	// The offer content fills the cell vertically but is inset horizontally, so inset the tier frame top/bottom by the same margin.
	constexpr float Inset = 2.f;
	const TPair<const TCHAR*, FMargin> Frame[] = {
		{ TEXT("TierTop"), FMargin(0, Inset, 0, 1) }, { TEXT("TierBottom"), FMargin(0, -Inset - 1, 0, 1) },
		{ TEXT("TierLeft"), FMargin(0, Inset, 1, Inset) }, { TEXT("TierRight"), FMargin(-1, Inset, 1, Inset) } };
	for (const auto& Each : Frame)
		if (auto* Edge = Cast<UImage>(Cell->GetWidgetFromName(FName(Each.Key))))
		{
			Edge->SetColorAndOpacity(Color);
			Edge->SetVisibility(bTier ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
			if (auto* EdgeSlot = Cast<UCanvasPanelSlot>(Edge->Slot)) EdgeSlot->SetOffsets(Each.Value);
		}
	if (auto* Name = Cast<UTextBlock>(Cell->GetWidgetFromName(TEXT("Name"))))
		Name->SetColorAndOpacity(bTier ? Color : (Style ? Style->TextColor : FLinearColor::White));
}

void UARRelicPresentationLibrary::DecorateShopDetail(UUserWidget* Page, const UARItemDefinition* Relic, const AARPlayerCharacter* Player, UARRunUIStyle* Style)
{
	if (!Page) return;
	const UARRelicPresentationSettings* Settings = GetSettings();
	const int32 Tier = GetRelicTier(Relic);
	if (auto* Title = Cast<UTextBlock>(Page->GetWidgetFromName(TEXT("OfferTitle"))))
		Title->SetColorAndOpacity(Settings && Relic && Tier > 0 ? Settings->TierColor(FMath::Max(Tier, GetRelicDisplayTier(Relic))) : ARRelicPresentation::Accent(Style));
	UWidget* Line = Page->GetWidgetFromName(TEXT("OfferSetLine"));
	auto* LineText = Cast<UTextBlock>(Page->GetWidgetFromName(TEXT("OfferSetLineText")));
	UWidget* Type = Page->GetWidgetFromName(TEXT("OfferType"));
	const FARRelicSetInfo* Set = Settings && Relic ? Settings->FindSet(GetRelicSetId(Relic)) : nullptr;
	if (!Line || !LineText || !Set)
	{
		if (Line) Line->SetVisibility(ESlateVisibility::Collapsed);
		return;
	}
	bool bReach = false;
	MakeSetLine(*Set, CountOwnedSetMembers(Player, Set->SetId), bReach);
	const FLinearColor RelicGold = ARRelicPresentation::Accent(Style);
	if (auto* Box = Cast<UBorder>(Line))
	{
		if (!LineText->GetText().EqualTo(Set->DisplayName)) // new offer: reset the glow state to plain gold
		{
			Box->SetBrush(ARRelicPresentation::OutlinePill(FLinearColor::Transparent, RelicGold)); Box->SetBrushColor(FLinearColor::White); Box->SetPadding(FMargin(4, 0, 4, 0));
			LineText->SetColorAndOpacity(RelicGold);
		}
	}
	if (const auto* TypeText = Cast<UTextBlock>(Type)) LineText->SetFont(TypeText->GetFont());
	LineText->SetText(Set->DisplayName);
	LineText->SetVisibility(ESlateVisibility::HitTestInvisible);
	// The set pill takes the kind row ("유물"), centred in that row.
	if (auto* LineSlot = Cast<UCanvasPanelSlot>(Line->Slot))
		if (auto* TypeSlot = Type ? Cast<UCanvasPanelSlot>(Type->Slot) : nullptr)
		{
			const float Width = ARRelicPresentation::TextWidth(Set->DisplayName, LineText->GetFont()) + 10.f;
			LineSlot->SetAutoSize(false);
			LineSlot->SetPosition(FVector2D(TypeSlot->GetPosition().X + (TypeSlot->GetSize().X - Width) * .5f, TypeSlot->GetPosition().Y));
			LineSlot->SetSize(FVector2D(Width, FMath::Max(14.f, TypeSlot->GetSize().Y + 1.f)));
		}
	if (Type) Type->SetVisibility(ESlateVisibility::Collapsed);
	Line->SetVisibility(ESlateVisibility::Visible);
	if (auto* Presentation = Page->GetWorld() ? Page->GetWorld()->GetSubsystem<UARRelicPresentationSubsystem>() : nullptr)
		Presentation->RegisterSetHost(Line, Set->SetId, Relic, Style, bReach, TEXT("사면"));
}

// ---------------------------------------------------------------- fly icon
TSharedRef<SWidget> UARRelicFlyIcon::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		Picture = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("Picture"));
		Picture->SetVisibility(ESlateVisibility::HitTestInvisible);
		WidgetTree->RootWidget = Picture;
	}
	return Super::RebuildWidget();
}

void UARRelicFlyIcon::Launch(UTexture2D* Icon, const FVector2D& FromPixel, const FVector2D& FromSize, const FVector2D& ToPixel, const FVector2D& ToSize, bool bLocalLift)
{
	From = FromPixel; FromSz = FromSize; To = ToPixel; ToSz = ToSize; Elapsed = 0; bLift = bLocalLift;
	if (!Picture) TakeWidget();
	if (Picture) Picture->SetBrushFromTexture(Icon, false);
	SetVisibility(ESlateVisibility::HitTestInvisible);
	SetAlignmentInViewport(FVector2D::ZeroVector);
	const float Dpi = FMath::Max(.01f, UWidgetLayoutLibrary::GetViewportScale(this));
	SetDesiredSizeInViewport(FromSz / Dpi);
	SetPositionInViewport(From, true);
}

void UARRelicFlyIcon::NativeTick(const FGeometry& Geometry, float DeltaTime)
{
	Super::NativeTick(Geometry, DeltaTime);
	Elapsed += DeltaTime;
	if (bLift)
	{
		const float Phase=FMath::Clamp(Elapsed/.35f,0.f,1.f);
		const float Rise=FMath::Sin(Phase*PI);
		const FVector2D Size=FromSz*(1.+.18*Rise);
		const float Dpi=FMath::Max(.01f,UWidgetLayoutLibrary::GetViewportScale(this));
		SetDesiredSizeInViewport(Size/Dpi);
		SetPositionInViewport(From+(FromSz-Size)*.5-FVector2D(0,FromSz.Y*.4*Rise),true);
		SetRenderOpacity(1.f-FMath::Clamp((Phase-.55f)/.45f,0.f,1.f));
		if (Phase>=1.f) RemoveFromParent();
		return;
	}
	constexpr float Flight = .5f, Hold = .15f;
	const float K = ARRelicPresentation::EaseOut(Elapsed / Flight);
	// A small arc: rise a little mid-flight so it reads as "picked up" rather than a slide.
	const FVector2D Arc(0, -FMath::Sin(FMath::Min(1.f, Elapsed / Flight) * PI) * 24.f);
	const float Dpi = FMath::Max(.01f, UWidgetLayoutLibrary::GetViewportScale(this));
	SetDesiredSizeInViewport(FMath::Lerp(FromSz, ToSz, K) / Dpi);
	SetPositionInViewport(FMath::Lerp(From, To, K) + Arc, true);
	if (Picture) Picture->SetColorAndOpacity(Elapsed > Flight && FMath::FloorToInt((Elapsed - Flight) / .05f) % 2 == 0 ? FLinearColor(1.6f, 1.5f, 1.2f, 1) : FLinearColor::White);
	if (Elapsed > Flight + Hold) RemoveFromParent();
}

// ---------------------------------------------------------------- fx actor
AARRelicFxActor::AARRelicFxActor()
{
	PrimaryActorTick.bCanEverTick = true;
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
	SetActorEnableCollision(false);
}

FQuat AARRelicFxActor::Facing(FVector& Right, FVector& Up) const
{
	// Same camera-facing basis as the reward chest sprite.
	const auto* Camera = UGameplayStatics::GetPlayerCameraManager(this, 0);
	const FRotator Rotation = Camera ? Camera->GetCameraRotation() : FRotator(-90, 0, 0);
	Right = Rotation.RotateVector(FVector::YAxisVector);
	Up = Rotation.RotateVector(FVector::ZAxisVector);
	return FRotationMatrix::MakeFromXZ(Right, Up).ToQuat();
}

static UPaperSpriteComponent* MakePart(AActor* Owner, UPaperSprite* Sprite, UMaterialInterface* Material, FLinearColor Tint, int32 Sort)
{
	auto* Part = NewObject<UPaperSpriteComponent>(Owner);
	Part->SetupAttachment(Owner->GetRootComponent());
	Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Part->SetCastShadow(false);
	Part->SetCanEverAffectNavigation(false);
	Part->TranslucencySortPriority = Sort;
	Part->SetSprite(Sprite);
	if (Material) Part->SetMaterial(0, Material);
	Part->SetSpriteColor(Tint);
	Part->RegisterComponent();
	return Part;
}

void AARRelicFxActor::SetupSprite(UPaperSprite* Sprite, UMaterialInterface* Material, FLinearColor InTint, const FVector& FromWorld, AActor* InFollow, FVector2D FromPixels, FVector2D ToPixels, float InMove, float InDuration, float FlickerPeriod, int32 Sort)
{
	bRing = false; From = FromWorld; Follow = InFollow; FromPx = FromPixels; ToPx = ToPixels; Tint = InTint;
	MoveSeconds = FMath::Max(.01f, InMove); Duration = FMath::Max(.05f, InDuration); Flicker = FlickerPeriod;
	if (Sprite) Parts.Add(MakePart(this, Sprite, Material, Tint, Sort));
	Place();
}

void AARRelicFxActor::SetupRing(UPaperSprite* Dot, UMaterialInterface* Material, FLinearColor InTint, const FVector& Center, AActor* InFollow, FVector2D CenterPixels, int32 Count, float RadiusFrom, float RadiusTo, float InFlat, int32 InSkip, float InDuration, float InDelay, int32 Sort)
{
	bRing = true; From = Center; Follow = InFollow; FromPx = CenterPixels; Tint = InTint; R0 = RadiusFrom; R1 = RadiusTo; Flat = InFlat; Skip = InSkip;
	Duration = FMath::Max(.05f, InDuration); Delay = FMath::Max(0.f, InDelay);
	if (Dot) for (int32 Index = 0; Index < FMath::Clamp(Count, 1, 96); ++Index) Parts.Add(MakePart(this, Dot, Material, Tint, Sort));
	Place();
}

void AARRelicFxActor::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Elapsed += DeltaSeconds;
	if (Elapsed >= Delay + Duration) { Destroy(); return; }
	Place();
}

FVector AARRelicFxActor::CrispPlace(const FVector& At, const FVector& Right, const FVector& Up, float& OutScale) const
{
	using namespace ARRelicPresentation;
	OutScale = 1.f;
	const UWorld* World = GetWorld();
	const APlayerCameraManager* Camera = UGameplayStatics::GetPlayerCameraManager(this, 0);
	UGameViewportClient* Viewport = World ? World->GetGameViewport() : nullptr;
	if (!Camera || !Viewport) return At;
	const FMinimalViewInfo& View = Camera->GetCameraCacheView();
	FVector2D Size; Viewport->GetViewportSize(Size);
	if (View.ProjectionMode != ECameraProjectionMode::Orthographic || View.OrthoWidth <= 0 || Size.X < 1 || Size.Y < 1) return At;
	const double CmPerScreenPx = View.OrthoWidth / Size.X;
	// 스프라이트 1px = 3.125cm. 화면에서 몇 px인지 정수로 맞춘다(최소 1)
	const double Native = UnitsPerPixel / CmPerScreenPx;
	const double Whole = FMath::Max(1.0, FMath::RoundToDouble(Native));
	OutScale = float(Whole / Native);
	// 화면 왼쪽 위 모서리 기준 정수 픽셀에 중심을 둔다(32px 아이콘 × 정수배 = 짝수 폭이라 가장자리도 격자 위)
	const FVector D = At - View.Location;
	const double Px = D | Right, Py = D | Up;
	const double SnapX = (FMath::RoundToDouble(Px / CmPerScreenPx + Size.X * .5) - Size.X * .5) * CmPerScreenPx;
	const double SnapY = (FMath::RoundToDouble(Py / CmPerScreenPx + Size.Y * .5) - Size.Y * .5) * CmPerScreenPx;
	return At + Right * (SnapX - Px) + Up * (SnapY - Py);
}

void AARRelicFxActor::Place()
{
	using namespace ARRelicPresentation;
	FVector Right, Up;
	const FQuat Rotation = Facing(Right, Up);
	const float Local = Elapsed - Delay, K = Local / Duration;
	const bool bStarted = Local >= 0;
	// Pixel-art blink instead of fading: hide every other 0.05 s in the last quarter.
	const bool bBlinkOff = K > .75f && FMath::FloorToInt(Local / .05f) % 2 == 1;
	const bool bFlickerDim = Flicker > 0 && FMath::FloorToInt(Local / Flicker) % 2 == 1;
	const FVector Base = Follow.IsValid() ? ARBody::Center(Follow.Get()) : From; // 0.10.0.1: 몸 중심
	if (!bRing)
	{
		const FVector Start = From + (Right * FromPx.X + Up * FromPx.Y) * UnitsPerPixel;
		const FVector End = Base + (Right * ToPx.X + Up * ToPx.Y) * UnitsPerPixel;
		const float Rise = Local > MoveSeconds ? FMath::Min(4.f, (Local - MoveSeconds) * 8.f) : 0.f;
		FVector At = FMath::Lerp(Start, End, EaseOut(Local / MoveSeconds)) + Up * Rise * UnitsPerPixel + FVector(0, 0, 6);
		float CrispScale = 1.f;
		if (bCrisp) At = CrispPlace(At, Right, Up, CrispScale);
		for (UPaperSpriteComponent* Part : Parts)
		{
			if (!Part) continue;
			Part->SetWorldLocationAndRotation(At, Rotation);
			if (bCrisp) Part->SetWorldScale3D(FVector(CrispScale));
			Part->SetVisibility(bStarted && !bBlinkOff);
			Part->SetSpriteColor(bFlickerDim ? FLinearColor(Tint.R, Tint.G, Tint.B, Tint.A * .7f) : Tint);
		}
		return;
	}
	const float Radius = R0 + (R1 - R0) * EaseOut(K);
	const FVector Center = Base + (Right * FromPx.X + Up * FromPx.Y) * UnitsPerPixel + FVector(0, 0, 4);
	for (int32 Index = 0; Index < Parts.Num(); ++Index)
	{
		UPaperSpriteComponent* Part = Parts[Index];
		if (!Part) continue;
		const float Angle = Index * 2.f * PI / Parts.Num();
		const FVector At = Center + (Right * FMath::RoundToFloat(FMath::Cos(Angle) * Radius) + Up * FMath::RoundToFloat(FMath::Sin(Angle) * Radius * Flat)) * UnitsPerPixel;
		Part->SetWorldLocationAndRotation(At, Rotation);
		Part->SetVisibility(bStarted && !bBlinkOff && !(Skip > 0 && Index % Skip == 0));
	}
}

// ---------------------------------------------------------------- subsystem
bool UARRelicPresentationSubsystem::DoesSupportWorldType(EWorldType::Type WorldType) const
{
	return WorldType == EWorldType::Game || WorldType == EWorldType::PIE;
}

TStatId UARRelicPresentationSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UARRelicPresentationSubsystem, STATGROUP_Tickables);
}

void UARRelicPresentationSubsystem::Deinitialize()
{
	for (UUserWidget* Banner : { RelicBanner.Get(), SetBanner.Get(), static_cast<UUserWidget*>(SetPanel.Get()) }) if (Banner) Banner->RemoveFromParent();
	RelicBanner = SetBanner = nullptr;
	if (AARPlayerCharacter* Current = Player.Get())
		if (UARLoadoutComponent* Loadout = Current->GetLoadoutComponent()) Loadout->OnLoadoutChanged.RemoveDynamic(this, &ThisClass::HandleLoadoutChanged);
	Super::Deinitialize();
}

void UARRelicPresentationSubsystem::Tick(float DeltaTime)
{
	UWorld* World = GetWorld();
	if (!World) return;
	if (!Player.IsValid())
	{
		bBound = false;
		if (auto* Found = Cast<AARPlayerCharacter>(UGameplayStatics::GetPlayerCharacter(World, 0)))
			if (UARLoadoutComponent* Loadout = Found->GetLoadoutComponent())
			{
				Player = Found;
				Loadout->OnLoadoutChanged.AddUniqueDynamic(this, &ThisClass::HandleLoadoutChanged);
				bBound = true;
				Known.Reset(); Stages.Reset();
				Scan(false); // existing relics are not announced
			}
	}
	// Badge and banner timing follows the UI even when the world is paused.
	const double Now = World->GetRealTimeSeconds();
	const bool bPulseOn = FMath::Fmod(Now, .9) >= .45;
	const FSetHost* Hovered = nullptr;
	SetHosts.RemoveAll([](const FSetHost& Entry) { return !Entry.Host.IsValid(); });
	for (FSetHost& Entry : SetHosts)
	{
		UWidget* Host = Entry.Host.Get();
		if (!Host->IsVisible()) continue;
		const bool bGlow = Entry.bReachesStage && bPulseOn;
		if (bGlow != Entry.bGlowOn)
		{
			Entry.bGlowOn = bGlow;
			const FLinearColor RelicGold = ARRelicPresentation::Accent(Entry.Style.Get());
			const FLinearColor Outline = bGlow ? ARRelicPresentation::Bright : RelicGold;
			if (auto* Pill = Cast<UBorder>(Host))
			{
				const FLinearColor Fill = bGlow ? FLinearColor(RelicGold.R, RelicGold.G, RelicGold.B, .35f) : FLinearColor::Transparent;
				Pill->SetBrush(ARRelicPresentation::OutlinePill(Fill, Outline));
				if (auto* Text = Cast<UTextBlock>(Pill->GetContent())) Text->SetColorAndOpacity(Outline);
			}
		}
		if (!Hovered && Host->IsHovered()) Hovered = &Entry;
	}
	if (Hovered && !(SetPanel && SetPanel->IsInViewport() && SetPanel->GetHost() == Hovered->Host.Get()))
		OpenSetPanel(*Hovered);
	for (int32 Index = PendingStages.Num() - 1; Index >= 0; --Index)
		if (Now >= PendingStages[Index].Due) { const FPendingStage Due = PendingStages[Index]; PendingStages.RemoveAt(Index); PlayStage(Due.SetId, Due.Stage); }
	if (RelicBanner && RelicBanner->IsInViewport() && Now >= RelicBannerUntil) RelicBanner->RemoveFromParent();
	if (SetBanner && SetBanner->IsInViewport() && Now >= SetBannerUntil) SetBanner->RemoveFromParent();
}

void UARRelicPresentationSubsystem::HandleLoadoutChanged(int32 Revision)
{
	Scan(true);
}

void UARRelicPresentationSubsystem::Scan(bool bAnnounce)
{
	AARPlayerCharacter* Current = Player.Get();
	UARLoadoutComponent* Loadout = Current ? Current->GetLoadoutComponent() : nullptr;
	if (!Loadout) return;
	TSet<FGuid> Seen;
	TArray<const UARItemDefinition*> Added;
	for (const FARLoadoutItemSnapshot& Item : Loadout->GetLoadoutInventory())
	{
		if (Item.Kind == EARLoadoutItemKind::Weapon || !Item.Definition) continue;
		Seen.Add(Item.InstanceId);
		if (!Known.Contains(Item.InstanceId)) Added.Add(Item.Definition);
	}
	Known = MoveTemp(Seen);

	TArray<TPair<FName, int32>> Raised;
	if (const UARRelicPresentationSettings* Settings = UARRelicPresentationLibrary::GetSettings())
		for (const FARRelicSetInfo& Set : Settings->Sets)
		{
			const int32 Stage = UARRelicPresentationLibrary::ReachedStage(Set, UARRelicPresentationLibrary::CountOwnedSetMembers(Current, Set.SetId));
			const int32 Before = Stages.FindRef(Set.SetId);
			if (Stage > Before) Raised.Emplace(Set.SetId, Stage);
			Stages.Add(Set.SetId, Stage);
		}
	if (!bAnnounce) return;
	for (const UARItemDefinition* Definition : Added) PlayAcquire(Definition);
	for (const auto& Each : Raised) PendingStages.Add({ Each.Key, Each.Value, GetWorld()->GetRealTimeSeconds() + .7 });
}

AARRelicFxActor* UARRelicPresentationSubsystem::Spawn(const FVector& At)
{
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	return GetWorld() ? GetWorld()->SpawnActor<AARRelicFxActor>(At, FRotator::ZeroRotator, Params) : nullptr;
}

void UARRelicPresentationSubsystem::Shake(float Scale) const
{
	const UARRelicPresentationSettings* Settings = UARRelicPresentationLibrary::GetSettings();
	if (!Settings || Settings->ShakeClass.IsNull()) return;
	if (APlayerController* Controller = UGameplayStatics::GetPlayerController(GetWorld(), 0))
		if (UClass* Class = Settings->ShakeClass.LoadSynchronous()) Controller->ClientStartCameraShake(Class, Scale);
}

void UARRelicPresentationSubsystem::NotifyChestOpened(AActor* Chest, int32 BestTier)
{
	if (UWorld* W = GetWorld()) if (UARRelicRuleSubsystem* Rules = W->GetSubsystem<UARRelicRuleSubsystem>()) Rules->NotifyChestOpened(Chest);  // 0.10.0.7 S06 N139 · 5부 N134 상자 종류
	if (!Chest || !GetWorld()) return;
	LastChest = Chest; LastChestTime = GetWorld()->GetRealTimeSeconds();
	const UARRelicPresentationSettings* Settings = UARRelicPresentationLibrary::GetSettings();
	if (!Settings || BestTier <= 0) return;
	const int32 Tier = FMath::Clamp(BestTier, 1, 4);
	const FLinearColor Color = Settings->TierColor(Tier);
	const FVector At = Chest->GetActorLocation();
	// Light leaking from the chest while it opens: colour = best tier among the fixed cards.
	if (Tier >= 3 && Settings->PoolSprite)
		if (auto* Pool = Spawn(At)) Pool->SetupSprite(Settings->PoolSprite, Settings->SpriteMaterial, FLinearColor(Color.R, Color.G, Color.B, .55f), At, nullptr, FVector2D(0, -4), FVector2D(0, -4), .01f, 1.2f, .1f, 0);
	if (Tier == 4 && Settings->ColumnSprite)
		if (auto* Column = Spawn(At)) Column->SetupSprite(Settings->ColumnSprite, Settings->SpriteMaterial, FLinearColor(Color.R, Color.G, Color.B, .6f), At, nullptr, FVector2D(0, 96), FVector2D(0, 96), .01f, 1.2f, .1f, 3);
	if (Tier >= 2 && Settings->DotSprite)
		if (auto* Ring = Spawn(At)) Ring->SetupRing(Settings->DotSprite, Settings->SpriteMaterial, Color, At, nullptr, FVector2D(0, -2), 12 + Tier * 4, 6, 14 + Tier * 6, .45f, 0, .45f, 0, 2);
	if (Settings->SparkSprite)
		for (int32 Index = 0; Index < 2 + Tier; ++Index)
		{
			const float X = -10.f + (Index * 7 % 21);
			if (auto* Spark = Spawn(At))
				Spark->SetupSprite(Settings->SparkSprite, Settings->SpriteMaterial, Index % 3 == 2 ? FLinearColor::White : Color, At, nullptr, FVector2D(X, 4), FVector2D(X, 22 + Tier * 8), .9f, 1.f + Index * .08f, 0, 3);
		}
	if (Tier == 4) Shake(.6f);
}

void UARRelicPresentationSubsystem::PlayAcquire(const UARItemDefinition* Definition)
{
	AARPlayerCharacter* Current = Player.Get();
	const UARRelicPresentationSettings* Settings = UARRelicPresentationLibrary::GetSettings();
	if (!Current || !Settings || !Definition || !GetWorld()) return;
	++AnnouncedRelics;
	const int32 Tier = FMath::Clamp(UARRelicPresentationLibrary::GetRelicTier(Definition), 1, 4);
	const int32 DisplayTier = UARRelicPresentationLibrary::GetRelicDisplayTier(Definition);  // 0.10.0.7 S19
	const FLinearColor Color = Settings->TierColor(FMath::Max(Tier, DisplayTier));
	const double Now = GetWorld()->GetRealTimeSeconds();
	const bool bFromChest = LastChest.IsValid() && Now - LastChestTime < 600;
	const FVector From = bFromChest ? LastChest->GetActorLocation() : ARBody::Center(Current);
	const bool bPaused = UGameplayStatics::IsGamePaused(GetWorld());
	if (bPaused) { ShowBanner(false, FText::GetEmpty(), Definition->DisplayName, Definition->ShortDescription, Color, Tier >= 3 ? 2.8f : 2.2f); return; }
	if (UPaperSprite* Icon = UARRelicPresentationLibrary::FindRelicSprite(Definition))
		if (auto* Rise = Spawn(From)) { Rise->SetupSprite(Icon, Settings->SpriteMaterial, FLinearColor::White, From, Current, FVector2D(0, bFromChest ? 10 : 20), FVector2D(0, 40), .35f, 1.4f, 0, 20); Rise->SetPixelCrisp(true); }
	static const float Radius[] = { 22, 34, 54, 100 }, Seconds[] = { .35f, .4f, .5f, .6f };
	static const int32 Dots[] = { 16, 20, 28, 40 };
	const int32 I = Tier - 1;
	if (Settings->DotSprite)
	{
		if (auto* Ring = Spawn(ARBody::Center(Current))) Ring->SetupRing(Settings->DotSprite, Settings->SpriteMaterial, Color, FVector::ZeroVector, Current, FVector2D(0, -10), Dots[I], 6, Radius[I], .55f, 0, Seconds[I], 0, 2);
		if (Tier >= 3)
			if (auto* Inner = Spawn(ARBody::Center(Current))) Inner->SetupRing(Settings->DotSprite, Settings->SpriteMaterial, Color * FLinearColor(.6f, .6f, .6f, 1), FVector::ZeroVector, Current, FVector2D(0, -10), Dots[I], 6, Radius[I] * .7f, .55f, 3, Seconds[I], .1f, 2);
	}
	if (Tier >= 3) Shake(Tier == 4 ? 1.f : .5f);
	ShowBanner(false, FText::FromString(DisplayTier == 6 ? FString(TEXT("저주")) : DisplayTier == 7 ? FString(TEXT("조건부")) : DisplayTier == 5 ? FString(TEXT("T5")) : Tier >= 4 ? FString(TEXT("T4 전설")) : FString::Printf(TEXT("T%d"), Tier)), Definition->DisplayName, Definition->ShortDescription, Color, Tier >= 3 ? 2.8f : 2.2f);
}

void UARRelicPresentationSubsystem::PlayStage(FName SetId, int32 Stage)
{
	if (UWorld* W = GetWorld()) if (UARRelicVfxSubsystem* Vx = W->GetSubsystem<UARRelicVfxSubsystem>()) Vx->PlayRelicSound(TEXT("RS01")); // 유물 효과음(2026-11-30)
	AARPlayerCharacter* Current = Player.Get();
	const UARRelicPresentationSettings* Settings = UARRelicPresentationLibrary::GetSettings();
	const FARRelicSetInfo* Set = Settings ? Settings->FindSet(SetId) : nullptr;
	if (!Current || !Set) return;
	++AnnouncedStages;
	const bool bFinal = UARRelicPresentationLibrary::IsFinalStage(*Set, Stage);
	const bool bPaused = UGameplayStatics::IsGamePaused(GetWorld());
	if (Settings->DotSprite && !bPaused)
	{
		if (auto* Ring = Spawn(ARBody::Center(Current))) Ring->SetupRing(Settings->DotSprite, Settings->SpriteMaterial, Set->Color, FVector::ZeroVector, Current, FVector2D(0, -10), bFinal ? 48 : 32, 10, bFinal ? 120 : 70, .55f, 2, bFinal ? .7f : .5f, 0, 2);
		if (bFinal)
			if (auto* White = Spawn(ARBody::Center(Current))) White->SetupRing(Settings->DotSprite, Settings->SpriteMaterial, FLinearColor::White, FVector::ZeroVector, Current, FVector2D(0, -10), 32, 10, 80, .55f, 4, .6f, .12f, 2);
	}
	if (bFinal && !bPaused) Shake(.4f);
	const FARRelicSetStage* Info = UARRelicPresentationLibrary::FindStage(*Set, Stage);
	ShowBanner(true, FText::FromString(FString::Printf(TEXT("세트 %d/%d%s"), Stage, Set->MemberCount, bFinal ? TEXT(" 완성") : TEXT(""))), Set->DisplayName, Info ? Info->Summary : FText::GetEmpty(), Set->Color, bFinal ? 3.2f : 2.6f);
}

void UARRelicPresentationSubsystem::ShowBanner(bool bSet, const FText& Chip, const FText& Name, const FText& Description, FLinearColor Color, float Seconds)
{
	const UARRelicPresentationSettings* Settings = UARRelicPresentationLibrary::GetSettings();
	APlayerController* Controller = UGameplayStatics::GetPlayerController(GetWorld(), 0);
	if (!Settings || Settings->BannerClass.IsNull() || !Controller) return;
	TObjectPtr<UUserWidget>& Slot = bSet ? SetBanner : RelicBanner;
	if (!Slot)
	{
		UClass* Class = Settings->BannerClass.LoadSynchronous();
		if (!Class) return;
		Slot = CreateWidget<UUserWidget>(Controller, Class);
		if (!Slot) return;
	}
	UUserWidget* View = Slot.Get();
	if (auto* Frame = Cast<UBorder>(View->GetWidgetFromName(TEXT("Frame")))) Frame->SetBrushColor(Color);
	if (auto* ChipBox = Cast<UBorder>(View->GetWidgetFromName(TEXT("Chip"))))
	{
		ChipBox->SetBrush(ARRelicPresentation::Pill()); ChipBox->SetBrushColor(Color);
		ChipBox->SetVisibility(bSet ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed); // relic tier = colour only
	}
	if (auto* ChipText = Cast<UTextBlock>(View->GetWidgetFromName(TEXT("ChipText"))))
	{
		ChipText->SetText(Chip);
		if (const auto* DescFont = Cast<UTextBlock>(View->GetWidgetFromName(TEXT("DescText")))) ChipText->SetFont(DescFont->GetFont());
	}
	if (auto* NameText = Cast<UTextBlock>(View->GetWidgetFromName(TEXT("NameText")))) { NameText->SetText(Name); NameText->SetColorAndOpacity(Color); }
	// DescText is a plain text block: render description markup (<수치>, <용어 id/> ...) to plain words first (0.10.0.7 5부).
	if (auto* DescText = Cast<UTextBlock>(View->GetWidgetFromName(TEXT("DescText"))))
	{
		const UARRunUIStyle* Style = LoadObject<UARRunUIStyle>(nullptr, TEXT("/Game/Game/UI/Styles/DA_RunUIStyle.DA_RunUIStyle"));
		DescText->SetText(FText::FromString(ARRunDescription::Convert(Description.ToString(), Style, ARRunDescription::Collect(Player.Get()), true)));
	}
	if (!View->IsInViewport()) View->AddToViewport(60);
	View->SetAnchorsInViewport(FAnchors(.5f, bSet ? .78f : .04f));
	View->SetAlignmentInViewport(FVector2D(.5f, 0));
	// The run UI is authored at 640x360 and scaled up; scale the banner the same way so its text matches the reward page.
	const float Scale = UIScale();
	if (auto* ScaleRoot = Cast<UScaleBox>(View->GetWidgetFromName(TEXT("ScaleRoot")))) ScaleRoot->SetUserSpecifiedScale(Scale); // crisp text
	else { View->SetRenderTransformPivot(FVector2D(.5f, 0)); View->SetRenderScale(FVector2D(Scale, Scale)); }
	(bSet ? SetBannerUntil : RelicBannerUntil) = GetWorld()->GetRealTimeSeconds() + Seconds;
}

// ---------------------------------------------------------------- set window
float UARRelicPresentationSubsystem::UIScale() const
{
	const FVector2D Pixels = UWidgetLayoutLibrary::GetViewportSize(GetWorld());
	const float Dpi = FMath::Max(.01f, UWidgetLayoutLibrary::GetViewportScale(GetWorld()));
	return FMath::Max(1.f, FMath::RoundToFloat(Pixels.Y / Dpi / 360.f * 2.f) / 2.f);
}

bool UARRelicPresentationSubsystem::RegisterSetHost(UWidget* Host, FName SetId, const UARItemDefinition* CardRelic, UARRunUIStyle* Style, bool bReachesStage, const FString& Verb)
{
	const UARRelicPresentationSettings* Settings = UARRelicPresentationLibrary::GetSettings();
	if (!Host || !Settings || Settings->SetPanelClass.IsNull()) return false;
	SetHosts.RemoveAll([](const FSetHost& Entry) { return !Entry.Host.IsValid(); });
	// The shop re-registers its detail pill on every value refresh: update in place so the glow phase is kept.
	if (FSetHost* Existing = SetHosts.FindByPredicate([Host](const FSetHost& Entry) { return Entry.Host.Get() == Host; }))
	{
		const bool bChanged = Existing->SetId != SetId || Existing->Relic.Get() != CardRelic || Existing->bReachesStage != bReachesStage;
		Existing->SetId = SetId; Existing->Relic = CardRelic; Existing->Style = Style; Existing->bReachesStage = bReachesStage; Existing->Verb = Verb;
		if (bChanged) Existing->bGlowOn = false;
		return true;
	}
	FSetHost Entry;
	Entry.Host = Host; Entry.SetId = SetId; Entry.Relic = CardRelic; Entry.Style = Style; Entry.bReachesStage = bReachesStage; Entry.Verb = Verb;
	SetHosts.Add(Entry);
	return true;
}

void UARRelicPresentationSubsystem::UnregisterSetHost(UWidget* Host)
{
	if (SetPanel && SetPanel->GetHost()==Host) SetPanel->RemoveFromParent();
	SetHosts.RemoveAll([Host](const FSetHost& Entry) { return !Entry.Host.IsValid() || Entry.Host.Get()==Host; });
}

UARRelicFlyIcon* UARRelicPresentationSubsystem::FlyIcon(UTexture2D* Icon, const FVector2D& FromAbs, const FVector2D& FromSize, const FVector2D& ToAbs, const FVector2D& ToSize, bool bLocalLift)
{
	APlayerController* Controller = UGameplayStatics::GetPlayerController(GetWorld(), 0);
	if (!Icon || !Controller) return nullptr;
	FVector2D FromPixel, ToPixel, FromEnd, ToEnd, Ignored;
	USlateBlueprintLibrary::AbsoluteToViewport(GetWorld(), FromAbs, FromPixel, Ignored);
	USlateBlueprintLibrary::AbsoluteToViewport(GetWorld(), FromAbs + FromSize, FromEnd, Ignored);
	USlateBlueprintLibrary::AbsoluteToViewport(GetWorld(), ToAbs, ToPixel, Ignored);
	USlateBlueprintLibrary::AbsoluteToViewport(GetWorld(), ToAbs + ToSize, ToEnd, Ignored);
	auto* Fly = CreateWidget<UARRelicFlyIcon>(Controller, UARRelicFlyIcon::StaticClass());
	if (!Fly) return nullptr;
	Fly->AddToViewport(75);
	Fly->Launch(Icon, FromPixel, FromEnd - FromPixel, ToPixel, ToEnd - ToPixel, bLocalLift);
	return Fly;
}

void UARRelicPresentationSubsystem::OpenSetPanel(const FSetHost& Entry)
{
	const UARRelicPresentationSettings* Settings = UARRelicPresentationLibrary::GetSettings();
	const FARRelicSetInfo* Set = Settings ? Settings->FindSet(Entry.SetId) : nullptr;
	APlayerController* Controller = UGameplayStatics::GetPlayerController(GetWorld(), 0);
	if (!Set || !Controller || !Entry.Host.IsValid()) return;
	if (!SetPanel)
	{
		UClass* Class = Settings->SetPanelClass.LoadSynchronous();
		if (!Class) return;
		SetPanel = CreateWidget<UARRelicSetPanel>(Controller, Class);
		if (!SetPanel) return;
	}
	SetPanel->Populate(*Set, Player.Get(), Entry.Relic.Get(), Entry.Style.Get(), Entry.Verb.IsEmpty() ? FString(TEXT("이 카드를 고르면")) : Entry.Verb);
	SetPanel->SetHost(Entry.Host.Get());
	auto* ScaleRoot = Cast<UScaleBox>(SetPanel->GetWidgetFromName(TEXT("ScaleRoot")));
	const float RunScale = UIScale();
	if (ScaleRoot) ScaleRoot->SetUserSpecifiedScale(RunScale);
	if (!SetPanel->IsInViewport()) SetPanel->AddToViewport(70);
	const FGeometry& Geometry = Entry.Host->GetCachedGeometry();
	FVector2D BadgeMin, BadgeMax, Viewport;
	USlateBlueprintLibrary::AbsoluteToViewport(GetWorld(), Geometry.GetAbsolutePosition(), BadgeMin, Viewport);
	USlateBlueprintLibrary::AbsoluteToViewport(GetWorld(), Geometry.GetAbsolutePosition() + Geometry.GetAbsoluteSize(), BadgeMax, Viewport);
	SetPanel->ForceLayoutPrepass();
	const float Dpi = FMath::Max(.01f, UWidgetLayoutLibrary::GetViewportScale(GetWorld()));
	const FVector2D ViewportPixels = UWidgetLayoutLibrary::GetViewportSize(GetWorld());
	if (ViewportPixels.X < 16 || ViewportPixels.Y < 16) return;
	const FVector2D Unscaled = ScaleRoot && ScaleRoot->GetContent()
		? ScaleRoot->GetContent()->GetDesiredSize() : SetPanel->GetDesiredSize();
	// The ScaleBox's cached desired size may still reflect the previous hover layout.
	const float Fit = static_cast<float>(FMath::Min3<double>(RunScale,
		(ViewportPixels.X - 12.) / FMath::Max(1., Unscaled.X * Dpi),
		(ViewportPixels.Y - 24.) / FMath::Max(1., Unscaled.Y * Dpi)));
	if (ScaleRoot) ScaleRoot->SetUserSpecifiedScale(Fit);
	const FVector2D PanelPixels = Unscaled * Fit * Dpi;
	FVector2D Pixel(BadgeMax.X - 1., BadgeMin.Y);
	if (Pixel.X + PanelPixels.X > ViewportPixels.X - 6.)
	{
		Pixel.X = BadgeMin.X - PanelPixels.X + 1.;
		if (Pixel.X < 6.) Pixel = FVector2D(BadgeMin.X, BadgeMax.Y - 1.);
	}
	Pixel.X = FMath::Clamp(Pixel.X, 6., FMath::Max(6., ViewportPixels.X - PanelPixels.X - 6.));
	Pixel.Y = FMath::Clamp(Pixel.Y, 12., FMath::Max(12., ViewportPixels.Y - PanelPixels.Y - 12.));
	SetPanel->SetDesiredSizeInViewport(PanelPixels / Dpi);
	SetPanel->SetAlignmentInViewport(FVector2D::ZeroVector);
	SetPanel->SetPositionInViewport(Pixel, true);
}

void UARRelicSetPanel::NativeTick(const FGeometry& Geometry, float DeltaTime)
{
	Super::NativeTick(Geometry, DeltaTime);
	const bool bInside = IsHovered() || (Host.IsValid() && Host->IsHovered());
	Away = bInside ? 0.f : Away + DeltaTime;
	if (!Host.IsValid() || !Host->IsVisible() || Away > .2f) RemoveFromParent();
}

UWidget* UARRelicSetPanel::MakeEntry(const UARItemDefinition* Definition, bool bThisCard, UARRunUIStyle* Style)
{
	auto* Box = WidgetTree->ConstructWidget<USizeBox>();
	Box->SetWidthOverride(56);
	Box->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
	auto* Column = WidgetTree->ConstructWidget<UVerticalBox>();
	Box->AddChild(Column);
	auto* Frame = WidgetTree->ConstructWidget<UBorder>();
	const FLinearColor RelicGold = ARRelicPresentation::Accent(Style);
	Frame->SetBrush(ARRelicPresentation::OutlinePill(FLinearColor(0, 0, 0, .25f), bThisCard ? RelicGold : FLinearColor(1, 1, 1, .15f)));
	Frame->SetBrushColor(FLinearColor::White);
	Frame->SetPadding(FMargin(5, 2));
	Frame->SetHorizontalAlignment(HAlign_Center);
	Frame->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
	auto* Icon = WidgetTree->ConstructWidget<UImage>();
	if (UTexture2D* Texture = Definition->Icon.LoadSynchronous()) { Icon->SetBrushFromTexture(Texture, false); Icon->SetDesiredSizeOverride(FVector2D(24, 24)); }
	Icon->SetVisibility(ESlateVisibility::Visible);
	Frame->SetContent(Icon);
	if (auto* Top = Column->AddChildToVerticalBox(Frame)) Top->SetHorizontalAlignment(HAlign_Center);
	auto* Name = WidgetTree->ConstructWidget<UTextBlock>();
	Name->SetText(Definition->DisplayName);
	if (Style) Name->SetFont(Style->TextFont(Style->SmallSize));
	Name->SetColorAndOpacity(bThisCard ? RelicGold : (Style ? Style->TextColor : FLinearColor::White));
	Name->SetJustification(ETextJustify::Center);
	Name->SetWrapTextAt(56.f);
	Name->SetVisibility(ESlateVisibility::HitTestInvisible);
	if (auto* Under = Column->AddChildToVerticalBox(Name)) { Under->SetHorizontalAlignment(HAlign_Fill); Under->SetPadding(FMargin(0, 2, 0, 0)); }
	FString Effect;
	TArray<FString> Lines;
	Definition->PassiveDescription.ToString().ParseIntoArrayLines(Lines, false);
	for (const FString& Line : Lines)
	{
		// The generated relic descriptions append the shared set heading and stages.
		if (Line.TrimStart().StartsWith(TEXT("<세트 ")) || Line.Contains(TEXT("<세트개수 "))) continue;
		if (!Effect.IsEmpty()) Effect += TEXT("\n");
		Effect += Line;
	}
	Effect.TrimStartAndEndInline();
	for (const FARSkillDefinition& Skill : Definition->SkillDefinitions)
	{
		if (Skill.SkillDescription.IsEmpty()) continue;
		if (!Effect.IsEmpty()) Effect += TEXT("\n\n");
		Effect += Skill.SkillDescription.ToString();
	}
	if (Effect.IsEmpty()) Effect = Definition->ShortDescription.ToString();
	UARRunTooltip::Attach(Icon, Style, FText::FromString(Definition->DisplayName.ToString() + TEXT("\n") + Effect));
	return Box;
}

void UARRelicSetPanel::Populate(const FARRelicSetInfo& Set, const AARPlayerCharacter* Player, const UARItemDefinition* CardRelic, UARRunUIStyle* Style, const FString& Verb)
{
	const FString Tag = TEXT("Set.") + Set.SetId.ToString();
	const int32 Owned = UARRelicPresentationLibrary::CountOwnedSetMembers(Player, Set.SetId);
	bool bReach = false;
	UARRelicPresentationLibrary::MakeSetLine(Set, Owned, bReach);
	const int32 Next = FMath::Min(Set.MemberCount, Owned + 1);
	if (auto* Title = Cast<UTextBlock>(GetWidgetFromName(TEXT("Title")))) Title->SetText(FText::FromString(Set.DisplayName.ToString() + TEXT(" 세트")));
	if (auto* Count = Cast<UTextBlock>(GetWidgetFromName(TEXT("Count"))))
		Count->SetText(FText::FromString(FString::Printf(TEXT("보유 %d/%d"), Owned, Set.MemberCount))); // user request: no "사면/고르면 n/N"; the glowing pill shows a stage-up
	if (auto* Stages = Cast<UARRunRichText>(GetWidgetFromName(TEXT("Stages"))))
	{
		FString Lines;
		for (const FARRelicSetStage& Stage : Set.Stages)
			Lines += (Lines.IsEmpty() ? TEXT("") : TEXT("\n")) + FString::Printf(TEXT("<세트 태그=\"%s\" 필요=\"%d\">%d개: %s</>"), *Tag, Stage.Count, Stage.Count, *Stage.Summary.ToString());
		Stages->Configure(Style, FText::FromString(Lines), 0, const_cast<AARPlayerCharacter*>(Player));
	}
	TSet<const UARItemDefinition*> Have;
	if (const UARLoadoutComponent* Loadout = Player ? Player->GetLoadoutComponent() : nullptr)
		for (const FARLoadoutItemSnapshot& Item : Loadout->GetLoadoutInventory()) Have.Add(Item.Definition);
	TArray<UARItemDefinition*> Members = UARItemCatalogBlueprintLibrary::FindItemsByAdditionalTag(Tag, FGameplayTag());
	Members.Sort([](const UARItemDefinition& A, const UARItemDefinition& B) { return A.ItemId < B.ItemId; });
	auto* OwnedList = Cast<UWrapBox>(GetWidgetFromName(TEXT("OwnedList")));
	auto* MissingList = Cast<UWrapBox>(GetWidgetFromName(TEXT("MissingList")));
	if (OwnedList) OwnedList->ClearChildren();
	if (MissingList) MissingList->ClearChildren();
	int32 OwnedShown = 0, MissingShown = 0;
	for (const UARItemDefinition* Member : Members)
	{
		if (!Member) continue;
		const bool bHave = Have.Contains(Member);
		UWrapBox* List = bHave ? OwnedList : MissingList;
		if (!List) continue;
		List->AddChildToWrapBox(MakeEntry(Member, !bHave && Member == CardRelic, Style));
		++(bHave ? OwnedShown : MissingShown);
	}
	auto ShowGroup = [this](const TCHAR* Label, const TCHAR* ListName, bool bShow)
	{
		for (const TCHAR* Name : { Label, ListName })
			if (UWidget* Widget = GetWidgetFromName(Name)) Widget->SetVisibility(bShow ? ESlateVisibility::SelfHitTestInvisible : ESlateVisibility::Collapsed);
	};
	ShowGroup(TEXT("OwnedLabel"), TEXT("OwnedList"), OwnedShown > 0);
	ShowGroup(TEXT("MissingLabel"), TEXT("MissingList"), MissingShown > 0);
}
