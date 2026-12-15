#include "Presentation/AREnemyHealthBarWidget.h"

#include "Acquisition/ARRunUIPrimitives.h"
#include "Brushes/SlateColorBrush.h"
#include "Engine/Font.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Foundation/Components/ARUIManagerComponent.h"
#include "GameFramework/PlayerController.h"
#include "Map/ARMapActorContract.h"
#include "Map/ARMapEncounterComponent.h"
#include "Map/ARMapRuntimeComponent.h"
#include "Misc/Base64.h"
#include "Misc/Compression.h"
#include "Rendering/DrawElements.h"
#include "TextureResource.h"

namespace
{
    constexpr double RowWidth = 256.0;
    constexpr double RowHeight = 48.0;
    constexpr double FrameTop = 13.0;
    constexpr double HealthTop = FrameTop + 9.0;
    constexpr int32 HealthLeft = 22;
    constexpr double RowGap = 6.0;
    constexpr double BottomMargin = 12.0;
    constexpr float TrailHold = 0.12f;
    constexpr float TrailDuration = 0.62f;
    constexpr float CrackLead = 0.22f;
    constexpr float FragmentTravelTime = 0.34f;
    constexpr float FragmentDustTime = 0.52f;
    constexpr float BarBreakDuration = 1.60f;
    constexpr float AssembleTime = 0.52f;
    constexpr int32 MaxDustParticles = 224;
    constexpr int32 MaxDamageDots = 848;
    constexpr FColor HealthDustColors[] = { {155, 63, 72}, {203, 83, 86}, {241, 152, 127} };
    constexpr FColor FrameDustColors[] = { {107, 87, 84}, {168, 141, 119}, {233, 205, 151} };
    constexpr FColor AssemblyDustColors[] = { {121, 84, 103}, {185, 121, 135}, {242, 193, 152} };
    constexpr FColor HitDotColors[] = {
        {203, 112, 102}, {182, 83, 83}, {182, 83, 83}, {164, 73, 74},
        {164, 73, 74}, {164, 73, 74}, {148, 62, 68}, {124, 52, 62}
    };
    constexpr FColor TrailDotColors[] = {
        {226, 189, 147}, {211, 151, 108}, {211, 151, 108}, {196, 139, 98},
        {196, 139, 98}, {196, 139, 98}, {181, 121, 86}, {166, 106, 77}
    };
    static_assert(UE_ARRAY_COUNT(HitDotColors) == UE_ARRAY_COUNT(TrailDotColors));

    constexpr int32 DeathFrameWidth = 256;
    constexpr int32 DeathFrameHeight = 24;
    constexpr float LastDeathShardRelease = 1.10f;
    constexpr float DeathShardFallTime = 0.32f;
    constexpr float DeathShardFlashTime = 0.085f;
    constexpr float DeathDustDelay = 0.085f;
    constexpr float DeathDustMinLife = 0.50f;
    constexpr float DeathDustMaxLife = 0.91f;
    constexpr float DeathBreakDuration = LastDeathShardRelease + DeathShardFallTime + DeathDustDelay + DeathDustMaxLife;
    constexpr FColor DeathDustColors[] = { {230, 222, 207}, {201, 193, 181}, {170, 164, 151} };

    struct FDeathSeam
    {
        int32 X;
        int32 Bends[7]; // One knot every four native rows.

        int32 AtRow(int32 Y) const
        {
            const int32 Knot = Y / 4;
            return X + FMath::RoundToInt(FMath::Lerp(
                static_cast<float>(Bends[Knot]), static_cast<float>(Bends[Knot + 1]), (Y % 4) * 0.25f));
        }
    };

    constexpr FDeathSeam DeathSeams[] = {
        {33,  {-6, -2,  2,  5,  2,  5,   9}},
        {61,  { 9,  4,  2, -4, -2, -5, -10}},
        {90,  {-8, -4, -2,  4,  1,  6,  10}},
        {111, { 4,  0, -4, -7, -5, -10, -7}},
        {130, {-8, -5,  1,  3,  8,  5,  12}},
        {154, { 8,  6,  2, -5, -4, -10, -9}},
        {181, {-8, -6, -1,  4,  2,  7,  10}},
        {210, {10,  5,  2, -3, -5, -3,  -9}},
        {234, {-5, -2,  3,  5,  1,  7,   9}},
    };
    constexpr float DeathShardReleaseTimes[] = {
        1.04f, 0.80f, 0.60f, 0.40f, 0.25f, 0.31f, 0.46f, 0.65f, 0.85f, LastDeathShardRelease
    };
    static_assert(UE_ARRAY_COUNT(DeathSeams) + 1 == UE_ARRAY_COUNT(DeathShardReleaseTimes));

    TArray<uint8> ReadImportedDeathFrameMask(const UTexture2D& Texture)
    {
        // Cooked inline mips can be discarded after GPU upload. These fallback masks
        // are row-major, MSB-first, one bit per pixel (source PNG alpha > 0).
        static constexpr struct
        {
            const TCHAR* AssetName;
            const TCHAR* Mask;
        } Masks[] = {
            { TEXT("T_EnemyBar_HP_Frame_Wolf_256x24"),
              TEXT("eJxjYKAQ8OCTNGBglMEnb9HAuA+ffG0D83/+/0CAIcMIEv3w/4Dwf7zghD1++T+E5Ovxy/8jJI9fmjCg1H5C8vb45QmGjwxeC/5ZMOCXZ2D4DGZgRj1Y+DwDQ+MD3MmDvRFINOCWZ8SXtiAAAL9Gz5o=") },
            { TEXT("T_EnemyBar_HP_Frame_OrkLord_256x24"),
              TEXT("eJxjYCAA6htwyzH+Y2D4j0/+PxDhlW/gxy//gf8/GGCRAgOYPC5AUB6/9NAH9fil/8njl/9Ba3loPGLGPUS8geH/B9zpgx+or/4Bbnn2f7jloAAAJyXh+g==") },
            { TEXT("T_EnemyBar_HP_Frame_DungeonCore_256x24"),
              TEXT("eJxjYGPAAxIYGPjxyX9gYLA/gFua+Q8DQ/0D3PLs/xgY/n/ALc//HygPBhhSjDDx/3gBgzx++R/2+OX/1OOX/4dfehTw45f+wA6hMeMeIv6AGX/6OIBbkjgAAHeE3nw=") },
            { TEXT("T_EnemyBar_HP_Frame_Arthur_P1_256x24"),
              TEXT("eJyl0sEJgDAMBdCIghfBEXQEr4LoYkIdxGEKDuAIOoLgRVAa03qUfA9+aA950Ia0RH+T6VT5rdE9UK97KysxLHlR5KuuJDInq1mc+K77LM7I5V5G5/PTh54hxm5T7GuOfSuwH1/eYb++3OD5OcOT7hO7egsTer+9r9p8LK3+PYjihAbkEcKQG7QTwb0=") },
            { TEXT("T_EnemyBar_HP_Frame_Arthur_P2_256x24"),
              TEXT("eJxjYKAtYP6DT9b+APt/fPL/H8j/P/wfCDBkGEGih///sP//+D9OcPz/n///f+OWv///PztuWRB4wI9f/gMheXn88j8I2c+MX/4ApfKE7Ge3xyf95wGLDb7wtVFgECjGLX+OAxiTyiAWlqgHgiOkpTVyAADadMOR") },
        };
        if (!Texture.GetPathName().StartsWith(TEXT("/Game/Game/UI/Art/EnemyBars/Frames/"))) return {};
        for (const auto& Entry : Masks)
        {
            if (Texture.GetFName() != FName(Entry.AssetName)) continue;

            TArray<uint8> Compressed;
            uint8 Packed[DeathFrameWidth * DeathFrameHeight / 8];
            if (!FBase64::Decode(Entry.Mask, Compressed)
                || !FCompression::UncompressMemory(NAME_Zlib, Packed, sizeof(Packed), Compressed.GetData(), Compressed.Num()))
            {
                return {};
            }
            TArray<uint8> Alpha;
            Alpha.SetNumUninitialized(DeathFrameWidth * DeathFrameHeight);
            for (int32 Index = 0; Index < Alpha.Num(); ++Index)
            {
                Alpha[Index] = (Packed[Index / 8] & (0x80 >> (Index % 8))) != 0;
            }
            return Alpha;
        }
        return {};
    }

    TArray<uint8> ReadDeathFrameAlpha(UTexture2D* Texture)
    {
        constexpr int32 PixelCount = DeathFrameWidth * DeathFrameHeight;
        TArray<uint8> Alpha;
        if (!Texture) return Alpha;

        const auto CopyAlpha = [&](const uint8* Pixels)
        {
            Alpha.SetNumUninitialized(PixelCount);
            for (int32 Index = 0; Index < PixelCount; ++Index) Alpha[Index] = Pixels[4 * Index + 3];
        };

#if WITH_EDITORONLY_DATA
        TArray64<uint8> SourcePixels;
        if (Texture->Source.GetFormat() == TSF_BGRA8
            && Texture->Source.GetSizeX() == DeathFrameWidth && Texture->Source.GetSizeY() == DeathFrameHeight
            && Texture->Source.GetMipData(SourcePixels, 0) && SourcePixels.Num() == PixelCount * 4)
        {
            CopyAlpha(SourcePixels.GetData());
            return Alpha;
        }
#endif

        // The imported UI frames have one uncompressed, non-streamed RGBA mip.
        const FTexturePlatformData* Data = Texture->GetPlatformData();
        if (Data && (Data->PixelFormat == PF_B8G8R8A8 || Data->PixelFormat == PF_R8G8B8A8) && !Data->Mips.IsEmpty())
        {
            const FTexture2DMipMap& Mip = Data->Mips[0];
            const auto& Bulk = Mip.BulkData;
            if (Mip.SizeX == DeathFrameWidth && Mip.SizeY == DeathFrameHeight
                && Bulk.GetBulkDataSize() == PixelCount * 4 && !Bulk.IsLocked()
                && (Bulk.IsBulkDataLoaded() || Bulk.CanLoadFromDisk()))
            {
                if (const void* Pixels = Bulk.LockReadOnly())
                {
                    CopyAlpha(static_cast<const uint8*>(Pixels));
                }
                Bulk.Unlock();
                if (!Alpha.IsEmpty()) return Alpha;
            }
        }

        return ReadImportedDeathFrameMask(*Texture);
    }

    // Galmuri9 masks from EnemyBar_Status_Review at the same scale as the name artwork.
    constexpr int32 LabelHeight = 11;
    constexpr ANSICHAR GroggyLabel[LabelHeight][28] =
    {
        "..++++++...++++++..+++++++.",
        ".+######+.+######++#####+#+",
        "..+++++#+.++++++#+.++++#+#+",
        ".......#+.+#####++....+#+#+",
        ".......#+.+######+....+#+#+",
        ".......#+..++#+++....+#++#+",
        ".++++++#+.+++#++++.++#+.+#+",
        "+########+########+##+..+#+",
        ".++++++++.++++++++.++...+#+",
        ".........................+.",
        "..........................."
    };
    constexpr ANSICHAR StunLabel[LabelHeight][19] =
    {
        ".+++++++..++++..+.",
        "+#####+#++####++#+",
        ".++++#+#+.++#+###+",
        "....+#+#+.+#+#++#+",
        "....+#+#+.++++++++",
        "...+#++#+.+######+",
        ".++#+.+#+.+++####+",
        "+##+..+#+.+##+++++",
        ".++...+#+.+######+",
        ".......+...++++++.",
        ".................."
    };

    template <SIZE_T Stride>
    UTexture2D* MakeStatusLabelTexture(const ANSICHAR (&Mask)[LabelHeight][Stride])
    {
        constexpr int32 Width = static_cast<int32>(Stride) - 1;
        UTexture2D* Texture = UTexture2D::CreateTransient(Width, LabelHeight, PF_B8G8R8A8);
        if (!Texture) return nullptr;

        auto& Pixels = Texture->GetPlatformData()->Mips[0].BulkData;
        auto* Data = static_cast<FColor*>(Pixels.Lock(LOCK_READ_WRITE));
        for (int32 Y = 0; Y < LabelHeight; ++Y)
        {
            for (int32 X = 0; X < Width; ++X)
            {
                const ANSICHAR Pixel = Mask[Y][X];
                Data[Y * Width + X] = Pixel == '#' ? FColor(241, 231, 213)
                    : Pixel == '+' ? FColor(19, 23, 34) : FColor::Transparent;
            }
        }
        Pixels.Unlock();
        Texture->Filter = TF_Nearest;
        Texture->LODGroup = TEXTUREGROUP_Pixels2D;
        Texture->SRGB = true;
        Texture->NeverStream = true;
        Texture->UpdateResource();
        return Texture;
    }

    int32 FillWidth(float Current, float Maximum)
    {
        return Maximum > 0.0f ? FMath::RoundToInt(212.0f * FMath::Clamp(Current / Maximum, 0.0f, 1.0f)) : 0;
    }

    void SetTexture(UImage* Image, UTexture2D* Texture)
    {
        if (Image->GetBrush().GetResourceObject() != Texture) Image->SetBrushFromTexture(Texture);
        Image->SetVisibility(Texture ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
    }

    void SetFill(UImage* Image, UTexture2D* Texture, float Current, float Maximum, float Height)
    {
        const int32 Width = FillWidth(Current, Maximum);
        if (Width > 0 && Texture)
        {
            SetTexture(Image, Texture);
            CastChecked<UCanvasPanelSlot>(Image->Slot)->SetSize({static_cast<double>(Width), Height});
        }
        else
        {
            Image->SetVisibility(ESlateVisibility::Collapsed);
        }
    }
}

float UAREnemyHealthBarProfile::GetHealthDisplayFraction(float Health, float MaxHealth) const
{
    if (MaxHealth <= 0.0f) return 0.0f;

    const float Min = FMath::Clamp(HealthDisplayMinPercent, 0.0f, 100.0f);
    const float Max = FMath::Clamp(HealthDisplayMaxPercent, 0.0f, 100.0f);
    const float Percent = 100.0f * Health / MaxHealth;
    if (Max <= Min) return FMath::Clamp(Percent / 100.0f, 0.0f, 1.0f);

    return FMath::Clamp((Percent - Min) / (Max - Min), 0.0f, 1.0f);
}

TSharedRef<SWidget> UAREnemyHealthBarRowWidget::RebuildWidget()
{
    auto* Canvas = WidgetTree ? Cast<UCanvasPanel>(WidgetTree->RootWidget) : nullptr;
    if (WidgetTree && !WidgetTree->RootWidget)
    {
        Canvas = ARRunPixelUI::Canvas(WidgetTree, TEXT("EnemyHealthBarRow"));
        WidgetTree->RootWidget = Canvas;
    }
    if (Canvas && Canvas->GetChildrenCount() == 0)
    {
        using namespace ARRunPixelUI;
        FrameImage = Picture(WidgetTree, Canvas, {0, FrameTop}, {256, 24}, nullptr, TEXT("EnemyBarFrame"));
        GroggyTrackImage = Picture(WidgetTree, Canvas, {0, FrameTop + 17}, {256, 9}, nullptr, TEXT("EnemyBarGroggyTrack"));
        DamageTrailImage = Picture(WidgetTree, Canvas, {22, HealthTop}, {212, 8}, nullptr, TEXT("EnemyBarDamageTrail"));
        DamageTrailImage->SetBrush(FSlateColorBrush(FLinearColor::White));
        DamageTrailImage->SetColorAndOpacity(FLinearColor::FromSRGBColor(FColor(211, 151, 108)));
        DamageTrailImage->SetVisibility(ESlateVisibility::Collapsed);
        HealthImage = Picture(WidgetTree, Canvas, {22, HealthTop}, {212, 8}, nullptr, TEXT("EnemyBarHealth"));
        GroggyImage = Picture(WidgetTree, Canvas, {22, FrameTop + 18}, {212, 3}, nullptr, TEXT("EnemyBarGroggy"));
        StateOverlay = Picture(WidgetTree, Canvas, {0, FrameTop}, {256, 33}, nullptr, TEXT("EnemyBarStateOverlay"));
        NameImage = Picture(WidgetTree, Canvas, {22, 1}, {160, 11}, nullptr, TEXT("EnemyBarName"));
        NameLabel = Label(WidgetTree, nullptr, Canvas, {22, 0}, {160, 13}, FText::GetEmpty(), 9,
            ETextJustify::Left, TEXT("EnemyBarNameText"));
        auto Font = NameLabel->GetFont();
        if (const auto* Face = LoadObject<UFont>(nullptr, TEXT("/Game/Game/UI/Fonts/FF_Galmuri9_Font.FF_Galmuri9_Font")))
        {
            Font.FontObject = Face;
            Font.TypefaceFontName = NAME_None;
        }
        Font.Size = 9;
        Font.OutlineSettings.OutlineSize = 0;
        NameLabel->SetFont(Font);
        NameLabel->SetColorAndOpacity(FLinearColor::FromSRGBColor(FColor(255, 244, 220)));
        StateIcon = Picture(WidgetTree, Canvas, {186, 0}, {12, 12}, nullptr, TEXT("EnemyBarStateIcon"));
        StateLabelImage = Picture(WidgetTree, Canvas, {201, 1}, {27, LabelHeight}, nullptr, TEXT("EnemyBarState"));
        if (!GroggyLabelTexture) GroggyLabelTexture = MakeStatusLabelTexture(GroggyLabel);
        if (!StunLabelTexture) StunLabelTexture = MakeStatusLabelTexture(StunLabel);
    }
    return Super::RebuildWidget();
}

void UAREnemyHealthBarRowWidget::NativeConstruct()
{
    Super::NativeConstruct();
    if (bHasView) ApplyBarView(LastView);
}

void UAREnemyHealthBarRowWidget::SetBarProfile(UAREnemyHealthBarProfile* InProfile)
{
    if (Profile == InProfile) return;
    Profile = InProfile;
    bHasView = false;
}

void UAREnemyHealthBarRowWidget::RefreshBar(const FAREnemyHealthBarView& InView)
{
    if (bHasView && LastView == InView) return;

    if (!bHasView || InView.DisplayedHealthFraction > LastView.DisplayedHealthFraction)
    {
        TrailFraction = InView.DisplayedHealthFraction;
    }
    else if (InView.DisplayedHealthFraction < LastView.DisplayedHealthFraction)
    {
        const bool bTrailMoving = TrailFraction > LastView.DisplayedHealthFraction;
        TrailStart = TrailFraction;
        TrailElapsed = bTrailMoving ? TrailHold : 0.0f;
    }

    LastView = InView;
    bHasView = true;
    ApplyBarView(LastView);
    UpdateDamageTrail();
}

void UAREnemyHealthBarRowWidget::PlayDamage(float Previous, float Current, float Maximum, bool bKilled)
{
    if (!Profile || bDeathEffect) return;

    const int32 PreviousWidth = FillWidth(Profile->GetHealthDisplayFraction(Previous, Maximum), 1.0f);
    if (bKilled)
    {
        bDeathEffect = true;
        AssemblyRemaining = 0.0f;
        if (HealthImage) HealthImage->SetVisibility(ESlateVisibility::Collapsed);
        StartBarBreak();
        return;
    }
    if (bPhaseChanging || AssemblyRemaining > 0.0f) return;

    const int32 CurrentWidth = FillWidth(Profile->GetHealthDisplayFraction(Current, Maximum), 1.0f);
    if (CurrentWidth > 0) ScatterLostHealthColumns(PreviousWidth, CurrentWidth, false);
}

void UAREnemyHealthBarRowWidget::ScatterLostHealthColumns(int32 PreviousWidth, int32 CurrentWidth, bool bTrail)
{
    const int32 LostWidth = PreviousWidth - CurrentWidth;
    if (LostWidth <= 0) return;

    const int32 Overflow = DamageDots.Num() + LostWidth - MaxDamageDots;
    if (Overflow > 0) DamageDots.RemoveAt(0, Overflow, EAllowShrinking::No);

    const FColor* Palette = bTrail ? TrailDotColors : HitDotColors;
    const float BaseLife = bTrail ? 0.47f : 0.34f;
    const float BornDelay = bTrail ? 0.075f : 0.042f;
    const float MotionScale = bTrail ? 0.58f : 1.0f;
    const float OpacityScale = bTrail ? 0.70f : 1.0f;
    for (int32 X = CurrentWidth; X < PreviousWidth; ++X)
    {
        const int32 Y = DamageDotRandom.RandRange(0, UE_ARRAY_COUNT(HitDotColors) - 1);
        const int32 ColorRow = !bTrail && X == PreviousWidth - 1 ? 0 : Y;
        const float BornAt = DamageDotTime + DamageDotRandom.FRandRange(0.0f, BornDelay);
        DamageDots.Add({
            {static_cast<double>(HealthLeft + X), HealthTop + Y},
            {DamageDotRandom.FRandRange(7.0f, 53.0f), DamageDotRandom.FRandRange(-32.0f, -5.0f)},
            FLinearColor(Palette[ColorRow]), BornAt, static_cast<float>(BaseLife * DamageDotRandom.FRandRange(1.0f, 1.82f)),
            static_cast<float>(DamageDotRandom.FRandRange(12.0f, 34.0f)),
            static_cast<float>(DamageDotRandom.FRandRange(0.0f, 2.0f * UE_PI)),
            MotionScale, OpacityScale
        });
    }
}

void UAREnemyHealthBarRowWidget::SetPhaseChanging(bool bChanging)
{
    if (bChanging == bPhaseChanging || bDeathEffect) return;
    bPhaseChanging = bChanging;
    if (bChanging)
    {
        AssemblyRemaining = 0.0f;
        StartBarBreak();
    }
    else
    {
        BreakElapsed = -1.0f;
        Fragments.Reset();
        Dust.Reset();
        AssemblyRemaining = AssembleTime;
        if (FrameImage) FrameImage->SetRenderOpacity(1.0f);
        ScatterBar(FillWidth(LastView.DisplayedHealthFraction, 1.0f), AssembleTime, true);
    }
}

bool UAREnemyHealthBarRowWidget::IsDeathEffectPlaying() const
{
    return bDeathEffect && BreakElapsed < DeathBreakDuration;
}

void UAREnemyHealthBarRowWidget::AddDust(
    FRandomStream& Random, FVector2D Origin, FLinearColor Color, float Lifetime, bool bAssembling)
{
    if (Dust.Num() == MaxDustParticles) Dust.RemoveAt(0, EAllowShrinking::No);
    const FVector2D Travel(Random.FRandRange(-24.0f, 24.0f), Random.FRandRange(-33.0f, -8.0f));
    const float Delay = Random.FRandRange(0.0f, 0.07f);
    Dust.Add({ Origin, Travel, Color, Random.RandRange(1, 5) <= 3 ? 1.0f : 2.0f,
        -Delay, Lifetime - Delay, bAssembling });
}

void UAREnemyHealthBarRowWidget::ScatterBar(float HealthWidth, float Lifetime, bool bAssembling)
{
    FRandomStream Random(++DustSeed);
    const FColor* Colors = bAssembling ? AssemblyDustColors : FrameDustColors;
    constexpr int32 FrameCount = 68;
    for (int32 Index = 0; Index < FrameCount; ++Index)
    {
        const float X = 5.0f + (Index + Random.GetFraction()) * 246.0f / FrameCount;
        const double Y = Index % 5 == 0 && X >= 22.0f && X < 180.0f
            ? Random.FRandRange(4.0f, 16.0f)
            : FrameTop + (Index % 2 == 0 ? 3.0 : 22.0) + Random.FRandRange(-2.0f, 2.0f);
        AddDust(Random, {X, Y}, FLinearColor(Colors[Index % 3]), Lifetime, bAssembling);
    }
    const int32 Count = FMath::CeilToInt(HealthWidth / 4.0f);
    for (int32 Index = 0; Index < Count; ++Index)
    {
        const float X = 22.0f + (Index + Random.GetFraction()) * HealthWidth / Count;
        AddDust(Random, {X, HealthTop + Random.FRandRange(0.0f, 7.0f)}, FLinearColor(HealthDustColors[Index % 3]), Lifetime, bAssembling);
    }
}

void UAREnemyHealthBarRowWidget::UpdateDamageTrail()
{
    if (!DamageTrailImage) return;

    const int32 Width = FillWidth(TrailFraction, 1.0f);
    const bool bVisible = !bPhaseChanging && !bDeathEffect && Width > FillWidth(LastView.DisplayedHealthFraction, 1.0f);
    DamageTrailImage->SetVisibility(bVisible ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
    if (bVisible)
    {
        auto* TrailSlot = CastChecked<UCanvasPanelSlot>(DamageTrailImage->Slot);
        if (TrailSlot->GetSize().X != Width) TrailSlot->SetSize({static_cast<double>(Width), 8.0});
    }
}

void UAREnemyHealthBarRowWidget::StartBarBreak()
{
    BreakElapsed = 0.0f;
    Fragments.Reset();
    Dust.Reset();
    DamageDots.Reset();
    DamageDotTime = 0.0f;
    TrailFraction = 0.0f;
    UpdateDamageTrail();
    if (FrameImage) FrameImage->SetRenderOpacity(0.0f);

    if (bDeathEffect)
    {
        StartDeathBreak();
        return;
    }

    // Uneven slices retain the frame artwork while the centre opens first.
    static constexpr float Seams[] = { 0, 16, 35, 48, 61, 77, 91, 107, 119, 128, 139, 153, 169, 183, 203, 220, 237, 256 };
    for (int32 Index = 0; Index + 1 < UE_ARRAY_COUNT(Seams); ++Index)
    {
        const float Left = Seams[Index];
        const float Right = Seams[Index + 1];
        const float CentreOffset = ((Left + Right) * 0.5f - 128.0f) / 128.0f;
        const float ReleaseAt = 0.27f + FMath::Abs(CentreOffset) * 0.44f;
        Fragments.Add({Left, Right, ReleaseAt, {CentreOffset * 13.0f + (CentreOffset < 0.0f ? -7.0f : 7.0f),
            Index % 3 == 0 ? 14.0f : 8.0f}});
    }
}

void UAREnemyHealthBarRowWidget::TickBarBreak(float DeltaTime)
{
    BreakElapsed = FMath::Min(BreakElapsed + DeltaTime, bDeathEffect ? DeathBreakDuration : BarBreakDuration);
    if (bDeathEffect) return;

    FRandomStream Random(DustSeed);
    for (FBarFragment& Piece : Fragments)
    {
        if (Piece.bReleasedDust || BreakElapsed < Piece.ReleaseAt + FragmentTravelTime) continue;
        Piece.bReleasedDust = true;
        for (int32 Index = 0; Index < 7; ++Index)
        {
            const FVector2D Origin(Piece.Travel.X + Random.FRandRange(Piece.Left, Piece.Right),
                FrameTop + Piece.Travel.Y + Random.FRandRange(3.0f, 21.0f));
            AddDust(Random, Origin, FLinearColor(FrameDustColors[Index % 3]), FragmentDustTime, false);
        }
    }
    DustSeed = Random.GetCurrentSeed();
}

int32 UAREnemyHealthBarRowWidget::PaintBarBreak(const FGeometry& Geometry, FSlateWindowElementList& Elements,
    int32 Layer, const FWidgetStyle& Style) const
{
    if (bDeathEffect) return PaintDeathBreak(Geometry, Elements, Layer, Style);
    if (!FrameImage || BreakElapsed < 0.0f || BreakElapsed >= BarBreakDuration) return Layer;

    const FSlateBrush& FrameBrush = FrameImage->GetBrush();
    if (!FrameBrush.GetResourceObject()) return Layer;

    static const FSlateColorBrush PixelBrush(FLinearColor::White);
    const FLinearColor StyleTint = Style.GetColorAndOpacityTint();
    const auto Draw = [&](const FSlateBrush& Brush, int32 DrawLayer, FVector2D Position,
        FVector2D Size, FLinearColor Color)
    {
        const FVector2f Snapped(FMath::RoundToFloat(Position.X), FMath::RoundToFloat(Position.Y));
        FSlateDrawElement::MakeBox(Elements, DrawLayer,
            Geometry.ToPaintGeometry(FVector2f(Size), FSlateLayoutTransform(Snapped)),
            &Brush, ESlateDrawEffect::None, Color * StyleTint);
    };

    for (const FBarFragment& Piece : Fragments)
    {
        if (Piece.bReleasedDust) continue;

        const float Motion = FMath::Clamp((BreakElapsed - Piece.ReleaseAt) / FragmentTravelTime, 0.0f, 1.0f);
        const FVector2D Movement(Piece.Travel.X * Motion,
            Piece.Travel.Y * FMath::Square(Motion) - 14.0f * Motion * (1.0f - Motion));
        FSlateBrush Slice = FrameBrush;
        Slice.SetUVRegion(FBox2f({Piece.Left / 256.0f, 0.0f}, {Piece.Right / 256.0f, 1.0f}));
        Draw(Slice, Layer + 1, {Piece.Left + Movement.X, FrameTop + Movement.Y},
            {Piece.Right - Piece.Left, 24.0}, FLinearColor::White);
    }

    for (int32 Index = 1; Index < Fragments.Num(); ++Index)
    {
        const FBarFragment& Piece = Fragments[Index];
        const float RevealAt = FMath::Min(Piece.ReleaseAt, Fragments[Index - 1].ReleaseAt) - CrackLead;
        if (BreakElapsed < RevealAt || BreakElapsed >= RevealAt + CrackLead) continue;

        const int32 VisiblePixels = FMath::Clamp(FMath::CeilToInt((BreakElapsed - RevealAt) * 24.0f / CrackLead), 1, 24);
        for (int32 Y = 0; Y < VisiblePixels; ++Y)
        {
            const float Step = static_cast<float>((Y / 3 + Index) % 4) - 2.0f;
            const FLinearColor Shade = Y % 3 == 0 ? FLinearColor(FrameDustColors[2]) : FLinearColor(FrameDustColors[0]);
            Draw(PixelBrush, Layer + 2, {Piece.Left + Step, FrameTop + Y}, {1, 1}, Shade);
        }
    }
    return Layer + 2;
}

void UAREnemyHealthBarRowWidget::StartDeathBreak()
{
    DeathShards.Reset();
    DeathDust.Reset();
    if (!FrameImage) return;

    const TArray<uint8> Alpha = ReadDeathFrameAlpha(Cast<UTexture2D>(FrameImage->GetBrush().GetResourceObject()));
    const bool bHasAlpha = !Alpha.IsEmpty();
    FRandomStream Random(++DustSeed);
    for (int32 Index = 0; Index < UE_ARRAY_COUNT(DeathShardReleaseTimes); ++Index)
    {
        FDeathShard& Shard = DeathShards.AddDefaulted_GetRef();
        Shard.ReleaseAt = DeathShardReleaseTimes[Index];
        const int32 Left = Index == 0 ? 0 : DeathSeams[Index - 1].X;
        const int32 Right = Index == UE_ARRAY_COUNT(DeathSeams) ? DeathFrameWidth : DeathSeams[Index].X;
        const float FromCentre = static_cast<float>(Left + Right) / DeathFrameWidth - 1.0f;
        const double Push = FromCentre < 0.0f ? -3.0 : 3.0;
        Shard.Travel = { FMath::RoundToDouble(FromCentre * 14.0 + Push), 10.0 + (Index * 5) % 8 };
        Shard.Spans.Reserve(DeathFrameHeight);

        for (int32 Y = 0; Y < DeathFrameHeight; ++Y)
        {
            const int32 SpanLeft = Index == 0 ? Left : DeathSeams[Index - 1].AtRow(Y);
            const int32 SpanRight = Right == DeathFrameWidth ? Right : DeathSeams[Index].AtRow(Y);
            Shard.Spans.Emplace(SpanLeft, SpanRight);
            if (!bHasAlpha) continue;

            const int32 Row = Y * DeathFrameWidth;
            int32 RunStart = INDEX_NONE;
            for (int32 X = SpanLeft; X <= SpanRight; ++X)
            {
                if (X == SpanRight || !Alpha[Row + X])
                {
                    if (RunStart != INDEX_NONE)
                    {
                        Shard.OpaqueRuns.Emplace(RunStart, Y, X, Y + 1);
                        RunStart = INDEX_NONE;
                    }
                    continue;
                }
                if (RunStart == INDEX_NONE) RunStart = X;
                if (Random.GetFraction() >= 0.12f) continue;
                const FVector2D Origin = FVector2D(X, FrameTop + Y) + Shard.Travel;
                const float BornAt = Shard.ReleaseAt + DeathShardFallTime + Random.FRandRange(0.0f, DeathDustDelay);
                DeathDust.Add({
                    Origin, {Random.FRandRange(7.0f, 53.0f), Random.FRandRange(-32.0f, -5.0f)},
                    FLinearColor(DeathDustColors[Random.RandRange(0, UE_ARRAY_COUNT(DeathDustColors) - 1)]),
                    BornAt, static_cast<float>(Random.FRandRange(DeathDustMinLife, DeathDustMaxLife)),
                    static_cast<float>(Random.FRandRange(12.0f, 34.0f)),
                    static_cast<float>(Random.FRandRange(0.0f, 2.0f * UE_PI))
                });
            }
        }
    }

    if (!bHasAlpha) return;
    constexpr int32 CentreRow = DeathFrameHeight / 2;
    for (int32 Index = 0; Index < UE_ARRAY_COUNT(DeathSeams); ++Index)
    {
        const FDeathSeam& Seam = DeathSeams[Index];
        const float FirstRelease = FMath::Min(DeathShards[Index].ReleaseAt, DeathShards[Index + 1].ReleaseAt);
        const float CrackLeadTime = 0.24f - FMath::Abs(Seam.X - DeathFrameWidth / 2) * 0.0006f;
        const float CrackStart = FMath::Max(0.0f, FirstRelease - CrackLeadTime);
        for (int32 Y = 0; Y < DeathFrameHeight; ++Y)
        {
            const int32 TowardCentre = Y < CentreRow ? Y + 1 : FMath::Max(CentreRow, Y - 1);
            const int32 Edge = Seam.AtRow(Y);
            const int32 Step = Seam.AtRow(TowardCentre);
            const float Reveal = CrackStart + FMath::Abs(Y - CentreRow) * 0.013f;
            for (int32 X = FMath::Min(Edge, Step); X <= FMath::Max(Edge, Step); ++X)
            {
                if (!Alpha[Y * DeathFrameWidth + X]) continue;
                // The horizontal steps can cross the cut. Each dot moves with its own shard.
                const int32 ShardIndex = Index + (X >= Edge ? 1 : 0);
                DeathShards[ShardIndex].Crack.Add({{X, Y}, Reveal, FirstRelease + 0.15f});
            }
        }
    }
}

int32 UAREnemyHealthBarRowWidget::PaintDeathBreak(const FGeometry& Geometry, FSlateWindowElementList& Elements,
    int32 Layer, const FWidgetStyle& Style) const
{
    if (!FrameImage || BreakElapsed < 0.0f || BreakElapsed >= DeathBreakDuration) return Layer;

    const FSlateBrush& FrameBrush = FrameImage->GetBrush();
    if (!FrameBrush.GetResourceObject()) return Layer;

    static const FSlateColorBrush PixelBrush(FLinearColor::White);
    const FLinearColor StyleTint = Style.GetColorAndOpacityTint();
    const auto Draw = [&](const FSlateBrush& Brush, int32 DrawLayer, FVector2D Position, FVector2f Size, FLinearColor Tint)
    {
        const FVector2f Snapped(FMath::RoundToFloat(Position.X), FMath::RoundToFloat(Position.Y));
        FSlateDrawElement::MakeBox(Elements, DrawLayer, Geometry.ToPaintGeometry(Size, FSlateLayoutTransform(Snapped)),
            &Brush, ESlateDrawEffect::None, Tint * StyleTint);
    };

    for (const FDeathShard& Shard : DeathShards)
    {
        const float FallAge = BreakElapsed - Shard.ReleaseAt;
        if (FallAge >= DeathShardFallTime) continue;
        const float Fall = FMath::Max(FallAge, 0.0f) / DeathShardFallTime;
        const FVector2D Offset(Shard.Travel.X * Fall, Shard.Travel.Y * FMath::Square(Fall));

        // The HTML flashes the alpha silhouette once before dissolving it into dots.
        if (FallAge >= DeathShardFallTime - DeathShardFlashTime && !Shard.OpaqueRuns.IsEmpty())
        {
            const FLinearColor FlashColor(DeathDustColors[0]);
            for (const FIntRect& Run : Shard.OpaqueRuns)
            {
                Draw(PixelBrush, Layer + 1, FVector2D(Run.Min.X, FrameTop + Run.Min.Y) + Offset,
                    {static_cast<float>(Run.Width()), 1.0f}, FlashColor);
            }
            continue;
        }

        FSlateBrush Slice = FrameBrush;
        for (int32 Y = 0; Y < Shard.Spans.Num(); ++Y)
        {
            const FIntPoint Span = Shard.Spans[Y];
            Slice.SetUVRegion(FBox2f({static_cast<float>(Span.X) / DeathFrameWidth, static_cast<float>(Y) / DeathFrameHeight},
                {static_cast<float>(Span.Y) / DeathFrameWidth, static_cast<float>(Y + 1) / DeathFrameHeight}));
            Draw(Slice, Layer + 1, FVector2D(Span.X, FrameTop + Y) + Offset,
                {static_cast<float>(Span.Y - Span.X), 1.0f}, FLinearColor::White);
        }

        for (const FDeathCrackPixel& Pixel : Shard.Crack)
        {
            if (BreakElapsed < Pixel.RevealAt || BreakElapsed >= Pixel.FadeAt) continue;
            const float Opacity = FMath::Min((Pixel.FadeAt - BreakElapsed) / 0.12f, 1.0f);
            const FLinearColor Shade(DeathDustColors[Pixel.Position.Y % UE_ARRAY_COUNT(DeathDustColors)]);
            Draw(PixelBrush, Layer + 2, FVector2D(Pixel.Position.X, FrameTop + Pixel.Position.Y) + Offset,
                {1.0f, 1.0f}, Shade.CopyWithNewOpacity(Opacity));
        }
    }

    PaintDriftingDots(Geometry, Elements, Layer + 3, StyleTint, DeathDust, BreakElapsed);
    return Layer + 3;
}

void UAREnemyHealthBarRowWidget::PaintDriftingDots(const FGeometry& Geometry, FSlateWindowElementList& Elements,
    int32 Layer, const FLinearColor& StyleTint, const TArray<FDriftingDot>& Dots, float Time)
{
    static const FSlateColorBrush PixelBrush(FLinearColor::White);
    for (const FDriftingDot& Dot : Dots)
    {
        const float Age = Time - Dot.BornAt;
        if (Age < 0.0f || Age >= Dot.Lifetime) continue;
        const float Sway = 3.0f * (FMath::Sin(Dot.Sway + Age * 8.0f) - FMath::Sin(Dot.Sway));
        const FVector2D Drift = Dot.Velocity * Age + FVector2D(0.0, 0.5f * Dot.Gravity * FMath::Square(Age) + Sway);
        const FVector2D Position = Dot.Origin + Drift * Dot.MotionScale;
        const float Opacity = 0.88f * Dot.OpacityScale * FMath::Pow(1.0f - Age / Dot.Lifetime, 1.4f);
        const FVector2f Snapped(FMath::RoundToFloat(Position.X), FMath::RoundToFloat(Position.Y));
        FSlateDrawElement::MakeBox(Elements, Layer,
            Geometry.ToPaintGeometry(FVector2f(1.0f, 1.0f), FSlateLayoutTransform(Snapped)),
            &PixelBrush, ESlateDrawEffect::None, Dot.Color.CopyWithNewOpacity(Opacity) * StyleTint);
    }
}

void UAREnemyHealthBarRowWidget::NativeTick(const FGeometry& Geometry, float DeltaTime)
{
    Super::NativeTick(Geometry, DeltaTime);
    // Keep short bursts visible even if a boss's first death loads an effect on the game thread.
    const float EffectDelta = FMath::Min(DeltaTime, 0.05f);
    const bool bHadDamageDots = !DamageDots.IsEmpty();
    if (bHadDamageDots)
    {
        DamageDotTime += EffectDelta;
        DamageDots.RemoveAll([this](const FDriftingDot& Dot) { return DamageDotTime - Dot.BornAt >= Dot.Lifetime; });
        if (DamageDots.IsEmpty()) DamageDotTime = 0.0f;
    }
    if (!bDeathEffect && !bPhaseChanging && TrailFraction > LastView.DisplayedHealthFraction)
    {
        const int32 PreviousTrailWidth = FillWidth(TrailFraction, 1.0f);
        TrailElapsed += EffectDelta;
        const float Progress = FMath::Clamp((TrailElapsed - TrailHold) / TrailDuration, 0.0f, 1.0f);
        TrailFraction = FMath::Lerp(TrailStart, LastView.DisplayedHealthFraction, FMath::SmoothStep(0.0f, 1.0f, Progress));
        UpdateDamageTrail();
        if (DamageTrailImage && AssemblyRemaining <= 0.0f)
        {
            ScatterLostHealthColumns(PreviousTrailWidth, FillWidth(TrailFraction, 1.0f), true);
        }
    }

    const bool bWasBreaking = BreakElapsed >= 0.0f && BreakElapsed < (bDeathEffect ? DeathBreakDuration : BarBreakDuration);
    const bool bHadDust = !Dust.IsEmpty();
    for (FDustParticle& Particle : Dust) Particle.Age += EffectDelta;
    Dust.RemoveAll([](const FDustParticle& Particle) { return Particle.Age >= Particle.Lifetime; });
    if (bWasBreaking) TickBarBreak(EffectDelta);
    if (bHadDust || bWasBreaking || bHadDamageDots || !DamageDots.IsEmpty())
        if (auto Slate = GetCachedWidget()) Slate->Invalidate(EInvalidateWidgetReason::Paint);

    float Opacity = 1.0f;
    if (BreakElapsed >= 0.0f)
    {
        Opacity = 1.0f - FMath::Clamp(BreakElapsed / 0.30f, 0.0f, 1.0f);
    }
    else if (AssemblyRemaining > 0.0f)
    {
        AssemblyRemaining = FMath::Max(0.0f, AssemblyRemaining - EffectDelta);
        Opacity = FMath::Clamp(1.0f - AssemblyRemaining / (AssembleTime * 0.66f), 0.0f, 1.0f);
    }
    if (auto* Root = GetRootWidget(); Root && (Opacity != 1.0f || RootOpacityBeforeEffect.IsSet()))
    {
        if (!RootOpacityBeforeEffect.IsSet()) RootOpacityBeforeEffect = Root->GetRenderOpacity();
        Root->SetRenderOpacity(RootOpacityBeforeEffect.GetValue() * Opacity);
        if (Opacity == 1.0f) RootOpacityBeforeEffect.Reset();
    }
}

int32 UAREnemyHealthBarRowWidget::NativePaint(const FPaintArgs& Args, const FGeometry& Geometry,
    const FSlateRect& CullingRect, FSlateWindowElementList& Elements, int32 Layer, const FWidgetStyle& Style,
    bool bParentEnabled) const
{
    const int32 BaseLayer = Super::NativePaint(Args, Geometry, CullingRect, Elements, Layer, Style, bParentEnabled);
    const int32 BreakLayer = PaintBarBreak(Geometry, Elements, BaseLayer, Style);
    if (Dust.IsEmpty() && DamageDots.IsEmpty()) return BreakLayer;

    PaintDriftingDots(Geometry, Elements, BreakLayer + 1, Style.GetColorAndOpacityTint(), DamageDots, DamageDotTime);

    static const FSlateColorBrush PixelBrush(FLinearColor::White);
    for (const FDustParticle& Particle : Dust)
    {
        if (Particle.Age < 0.0f) continue;
        const float Progress = FMath::Clamp(Particle.Age / Particle.Lifetime, 0.0f, 1.0f);
        const float Spread = Particle.bAssembling ? FMath::Square(1.0f - Progress) : Progress;
        const FVector2D Position = Particle.Origin + Particle.Travel * Spread + FVector2D(0.0, 16.0 * FMath::Square(Spread));
        const float MotionAlpha = Particle.bAssembling
            ? FMath::Min3(1.0f, Progress * 5.0f, (1.0f - Progress) * 5.0f)
            : FMath::Min(1.0f, (1.0f - Progress) * 2.0f);
        const FLinearColor Tint = Particle.Color.CopyWithNewOpacity(MotionAlpha)
            * Style.GetColorAndOpacityTint();
        FSlateDrawElement::MakeBox(Elements, BreakLayer + 1,
            Geometry.ToPaintGeometry(FVector2f(Particle.Size, Particle.Size),
                FSlateLayoutTransform(FVector2f(FMath::RoundToFloat(Position.X), FMath::RoundToFloat(Position.Y)))),
            &PixelBrush, ESlateDrawEffect::None, Tint);
    }
    return BreakLayer + 1;
}

void UAREnemyHealthBarRowWidget::ApplyBarView_Implementation(const FAREnemyHealthBarView& View)
{
    if (!FrameImage || !Profile) return;

    SetTexture(FrameImage, Profile->Frame);
    const bool bShowNameTexture = Profile->NameTexture && (Profile->bUseNameTexture || Profile->DisplayName.IsEmpty());
    SetTexture(NameImage, bShowNameTexture ? Profile->NameTexture.Get() : nullptr);
    const int32 NameWidth = FMath::Clamp(Profile->NameTextureWidth, 1, 160);
    auto* NameSlot = CastChecked<UCanvasPanelSlot>(NameImage->Slot);
    if (bShowNameTexture)
    {
        FSlateBrush Brush = NameImage->GetBrush();
        Brush.SetUVRegion(FBox2f({0.0f, 0.0f}, {NameWidth / 160.0f, 1.0f}));
        NameImage->SetBrush(Brush);
        NameSlot->SetSize({static_cast<double>(NameWidth), 11.0});
    }
    NameLabel->SetVisibility(bShowNameTexture ? ESlateVisibility::Collapsed : ESlateVisibility::HitTestInvisible);
    NameLabel->SetText(Profile->DisplayName);
    SetFill(HealthImage, Profile->HealthFill, View.DisplayedHealthFraction, 1.0f, 8);

    const bool bShowGauge = Profile->bShowGroggyGauge && View.bHasGroggyGauge;
    SetTexture(GroggyTrackImage, bShowGauge ? Profile->GroggyTrack.Get() : nullptr);
    SetFill(GroggyImage, bShowGauge ? Profile->GroggyFill.Get() : nullptr, View.Groggy, View.MaxGroggy, 3);

    const bool bGroggy = View.State == EAREnemyHealthBarState::Groggy;
    const bool bStunned = View.State == EAREnemyHealthBarState::Stunned;
    SetTexture(StateOverlay, bGroggy ? Profile->GroggyOverlay.Get() : bStunned ? Profile->StunOverlay.Get() : nullptr);
    SetTexture(StateIcon, bGroggy ? Profile->GroggyIcon.Get() : bStunned ? Profile->StunIcon.Get() : nullptr);
    UTexture2D* StateLabel = bGroggy ? GroggyLabelTexture.Get() : bStunned ? StunLabelTexture.Get() : nullptr;
    SetTexture(StateLabelImage, StateLabel);
    if (StateLabel)
    {
        CastChecked<UCanvasPanelSlot>(StateLabelImage->Slot)->SetSize({static_cast<double>(StateLabel->GetSizeX()), LabelHeight});
    }
}

TSharedRef<SWidget> UAREnemyHealthBarStackWidget::RebuildWidget()
{
    if (WidgetTree && !WidgetTree->RootWidget)
    {
        BarCanvas = ARRunPixelUI::Canvas(WidgetTree, TEXT("EnemyHealthBarStack"));
        WidgetTree->RootWidget = BarCanvas;
        BarCanvas->SetVisibility(ESlateVisibility::HitTestInvisible);
    }
    return Super::RebuildWidget();
}

void UAREnemyHealthBarStackWidget::NativeConstruct()
{
    Super::NativeConstruct();
    if (auto* Registry = GetWorld()->GetSubsystem<UAREnemyHealthBarRegistry>())
    {
        Registry->OnHealthDamage.AddUObject(this, &UAREnemyHealthBarStackWidget::OnHealthDamage);
    }
}

void UAREnemyHealthBarStackWidget::NativeDestruct()
{
    if (auto* World = GetWorld())
        if (auto* Registry = World->GetSubsystem<UAREnemyHealthBarRegistry>()) Registry->OnHealthDamage.RemoveAll(this);
    Super::NativeDestruct();
}

void UAREnemyHealthBarStackWidget::OnHealthDamage(UAREnemyHealthBarComponent* Source, float Previous, float Current,
    float Maximum, bool bKilled)
{
    auto* Entry = Rows.Find(Source);
    auto* Row = Entry ? Entry->Widget.Get() : nullptr;
    if (!Row) return;

    if (bKilled)
    {
        if (const auto* Context = Source->GetOwner()->FindComponentByClass<UARMapActorContextComponent>())
        {
            if (auto* Encounter = Context->Encounter.Get())
            {
                Entry->Runtime = Encounter->GetRuntime();
                Entry->RoomInstanceId = Context->Context.RoomInstanceId;
            }
        }
    }
    Row->PlayDamage(Previous, Current, Maximum, bKilled);
}

void UAREnemyHealthBarStackWidget::NativeTick(const FGeometry& Geometry, float DeltaTime)
{
    Super::NativeTick(Geometry, DeltaTime);
    if (!BarCanvas) return;

    const auto* Player = Cast<AARPlayerCharacter>(GetOwningPlayerPawn());
    auto* Registry = GetWorld() ? GetWorld()->GetSubsystem<UAREnemyHealthBarRegistry>() : nullptr;
    const bool bShow = IsValid(Player) && Registry && !Player->GetHealthComponent()->IsDead()
        && !Player->GetUIManagerComponent()->IsScreenOpen();
    if (!bShow)
    {
        BarCanvas->SetVisibility(ESlateVisibility::Hidden);
        return;
    }
    BarCanvas->SetVisibility(ESlateVisibility::HitTestInvisible);

    TSet<TWeakObjectPtr<UAREnemyHealthBarComponent>> Visible;
    TArray<UAREnemyHealthBarRowWidget*, TInlineAllocator<8>> Ordered;
    const auto Registered = Registry->GetRegistered();
    for (const auto& Key : Registered)
    {
        auto* Source = Key.Get();
        FAREnemyHealthBarView View;
        if (!Source || !Source->GetVisibleHealthBar(View)) continue;

        UClass* Class = Source->HealthBarWidgetClass.Get();
        if (!Class) Class = Source->HealthBarProfile->WidgetClass.Get();
        if (!Class) Class = UAREnemyHealthBarRowWidget::StaticClass();

        auto* Row = Rows.FindRef(Key).Widget.Get();
        if (Row && Row->GetClass() != Class)
        {
            Row->RemoveFromParent();
            Row = nullptr;
        }
        if (!Row)
        {
            Row = CreateWidget<UAREnemyHealthBarRowWidget>(GetOwningPlayer(), Class);
            if (!Row) continue;
            ARRunPixelUI::Place(BarCanvas, Row, {}, {RowWidth, RowHeight});
            Row->SetRenderTransformPivot(FVector2D::ZeroVector);
            Rows.FindOrAdd(Key).Widget = Row;
            RowOrder.AddUnique(Key);
        }
        Row->SetBarProfile(Source->GetDisplayProfile());
        Row->RefreshBar(View);
        Row->SetPhaseChanging(Source->IsPhaseChanging());
        Visible.Add(Key);
    }
    RowOrder.RemoveAll([&](const TWeakObjectPtr<UAREnemyHealthBarComponent>& Key)
    {
        const auto* Entry = Rows.Find(Key);
        auto* Row = Entry ? Entry->Widget.Get() : nullptr;
        const auto* Runtime = Entry ? Entry->Runtime.Get() : nullptr;
        const bool bInRoom = Entry && (!Entry->RoomInstanceId.IsValid()
            || (Runtime && Runtime->GetContext().RoomInstanceId == Entry->RoomInstanceId));
        if (Row && (Visible.Contains(Key) || (bInRoom && Row->IsDeathEffectPlaying())))
        {
            Ordered.Add(Row);
            return false;
        }
        if (Row) Row->RemoveFromParent();
        Rows.Remove(Key);
        return true;
    });
    if (Ordered.IsEmpty()) return;

    const FBox2D ViewRect = ARRunUILayout::CameraRect(this, Geometry);
    const FVector2D Size = ViewRect.GetSize();
    if (Size.X <= 0.0 || Size.Y <= 0.0) return;
    const double StackHeight = Ordered.Num() * (RowHeight + RowGap) - RowGap;
    const double Scale = FMath::Min3(Size.Y / 360.0, Size.X / (RowWidth + 2 * BottomMargin),
        Size.Y / (StackHeight + 2 * BottomMargin));
    const double Left = FMath::RoundToDouble(ViewRect.GetCenter().X - (RowWidth * Scale / 2.0));
    const double Bottom = ViewRect.Max.Y - BottomMargin * Scale;
    for (int32 Index = 0; Index < Ordered.Num(); ++Index)
    {
        auto* Row = Ordered[Index];
        const double Top = Bottom - (RowHeight + Index * (RowHeight + RowGap)) * Scale;
        CastChecked<UCanvasPanelSlot>(Row->Slot)->SetPosition({Left, FMath::RoundToDouble(Top)});
        Row->SetRenderScale({Scale, Scale});
    }
}
