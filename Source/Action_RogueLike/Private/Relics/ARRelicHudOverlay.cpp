#include "Relics/ARRelicHudOverlay.h"

#include "Blueprint/SlateBlueprintLibrary.h"
#include "Blueprint/WidgetTree.h"
#include "Components/ProgressBar.h"
#include "Foundation/UI/ARResourceHUDWidget.h"
#include "Rendering/DrawElements.h"
#include "Styling/CoreStyle.h"
#include "UObject/UObjectIterator.h"
#include "Engine/Texture2D.h"
#include "Fonts/SlateFontInfo.h"

UProgressBar* UARRelicHudOverlay::FindBar(EARRelicHudBar Bar) const
{
	if (CachedHud.IsValid() && !CachedHud->IsInViewport()) CachedHud.Reset();   // HUD가 다시 만들어지면 새 것을 찾는다
	if (!CachedHud.IsValid())
		for (TObjectIterator<UARResourceHUDWidget> It; It; ++It)
			if (It->GetWorld() == GetWorld() && It->IsInViewport()) { CachedHud = *It; break; }
	const UARResourceHUDWidget* Hud = CachedHud.Get();
	if (!Hud || !Hud->WidgetTree) return nullptr;
	static const FName Names[3] = { TEXT("HealthBar"), TEXT("ManaBar"), TEXT("StaminaBar") };
	return Cast<UProgressBar>(Hud->WidgetTree->FindWidget(Names[(int32)Bar]));
}

bool UARRelicHudOverlay::GetBarFillEnd(EARRelicHudBar Bar, FVector2D& OutViewportPixel) const
{
	const UProgressBar* P = FindBar(Bar);
	if (!P) return false;
	const FGeometry& G = P->GetCachedGeometry();
	const FVector2D Size = FVector2D(G.GetAbsoluteSize());
	if (Size.X <= 0) return false;
	const FVector2D Abs = FVector2D(G.GetAbsolutePosition()) + FVector2D(Size.X * FMath::Clamp(P->GetPercent(), 0.f, 1.f), Size.Y * .5);
	FVector2D Viewport;
	USlateBlueprintLibrary::AbsoluteToViewport(const_cast<UARRelicHudOverlay*>(this), Abs, OutViewportPixel, Viewport);
	return true;
}

void UARRelicHudOverlay::Pulse(EARRelicHudBar Bar, float Seconds)
{
	PulseLeft[(int32)Bar] = FMath::Max(PulseLeft[(int32)Bar], Seconds);
}

void UARRelicHudOverlay::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);
	for (float& L : PulseLeft) L -= InDeltaTime;
	for (FCounter& C : Counters) C.Blink -= InDeltaTime;
}

int32 UARRelicHudOverlay::NativePaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect, FSlateWindowElementList& OutDrawElements,
	int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const
{
	const int32 Layer = Super::NativePaint(Args, AllottedGeometry, MyCullingRect, OutDrawElements, LayerId, InWidgetStyle, bParentEnabled) + 1;
	// 2026-12-12: 자원 HUD가 화면에 없거나 숨겨졌으면(엔딩·전환 등) 유물 표시도 그리지 않는다
	FindBar(EARRelicHudBar::Health);
	if (!CachedHud.IsValid() || !CachedHud->IsVisible()) return Layer;
	const FSlateBrush* White = FCoreStyle::Get().GetBrush(TEXT("WhiteBrush"));
	auto Box = [&](const FVector2D& AbsPos, const FVector2D& AbsSize, const FLinearColor& C)
	{
		const FVector2f Local = FVector2f(AllottedGeometry.AbsoluteToLocal(AbsPos));
		const FVector2f Sz = FVector2f(AbsSize / AllottedGeometry.Scale);
		FSlateDrawElement::MakeBox(OutDrawElements, Layer, AllottedGeometry.ToPaintGeometry(Sz, FSlateLayoutTransform(Local)), White, ESlateDrawEffect::None, C);
	};
	for (int32 K = 0; K < 3; ++K)
	{
		const UProgressBar* P = FindBar((EARRelicHudBar)K);
		if (!P) continue;
		const FGeometry& G = P->GetCachedGeometry();
		const FVector2D Pos = FVector2D(G.GetAbsolutePosition()), Size = FVector2D(G.GetAbsoluteSize());
		// engine.js drawHud: pulse면 채운 부분을 #ffffff로
		if (PulseLeft[K] > 0) Box(Pos, FVector2D(Size.X * FMath::Clamp(P->GetPercent(), 0.f, 1.f), Size.Y), FLinearColor::White);
		// buff_v8 S12_2.hudBars: rect(cx - 1, y + 4, 2, 11, '#ff5a4a') — 바(높이 7) 위아래로 2씩 넘는 눈금
		if (K == 2 && bStaminaGrey) Box(Pos, FVector2D(Size.X * FMath::Clamp(P->GetPercent(), 0.f, 1.f), Size.Y), FLinearColor(FColor::FromHex(TEXT("#6a6a6a"))));
		if (K == 2 && bStaminaOutline)
		{
			// strokeRect(x - .5, y + 22.5, 141, 5): 바(높이 4)를 1px 테두리로 감쌈
			const double U = Size.Y / 4.0; const FLinearColor Gc(FColor::FromHex(TEXT("#9be07a")));
			Box(FVector2D(Pos.X - U, Pos.Y - U), FVector2D(Size.X + 2 * U, U), Gc); Box(FVector2D(Pos.X - U, Pos.Y + Size.Y), FVector2D(Size.X + 2 * U, U), Gc);
			Box(FVector2D(Pos.X - U, Pos.Y), FVector2D(U, Size.Y), Gc); Box(FVector2D(Pos.X + Size.X, Pos.Y), FVector2D(U, Size.Y), Gc);
		}
		// rect(x, y + 21 / + 28, 140, 1, '#1a2a3a') + 채움 '#9cd8ff': 마나(높이 4, y + 16) 바로 밑 1px, 스태미나(y + 23) 바로 밑 1px
		if ((K == 1 && Flow[0] >= 0) || (K == 2 && Flow[1] >= 0))
		{
			const double U = Size.Y / 4.0; const float F = FMath::Clamp(K == 1 ? Flow[0] : Flow[1], 0.f, 1.f);
			Box(FVector2D(Pos.X, Pos.Y + Size.Y + U), FVector2D(Size.X, U), FLinearColor(FColor::FromHex(TEXT("#1a2a3a"))));
			Box(FVector2D(Pos.X, Pos.Y + Size.Y + U), FVector2D(Size.X * F, U), FLinearColor(FColor::FromHex(TEXT("#9cd8ff"))));
		}
		if (K == 0 && HealthPending > 0)
		{
			// w = bw × min(hp, s) / maxHp, x0 = 체력 끝 - w, 2px마다 1px 줄 '#4a1a1a'
			const double U = Size.Y / 7.0, Hp = FMath::Clamp(P->GetPercent(), 0.f, 1.f), W = Size.X * FMath::Min((double)HealthPending, Hp), X0 = Pos.X + Size.X * Hp - W;
			for (double Kx = 0; Kx < W; Kx += 2 * U) Box(FVector2D(X0 + Kx, Pos.Y), FVector2D(U, Size.Y), FLinearColor(FColor::FromHex(TEXT("#4a1a1a"))));
		}
		if (K == 0 && HealthMark > 0)
		{
			const double U = Size.Y / 7.0;
			Box(FVector2D(Pos.X + Size.X * HealthMark - U, Pos.Y - 2 * U), FVector2D(2 * U, 11 * U), FLinearColor(FColor::FromHex(TEXT("#ff5a4a"))));
		}
	}
	// 유물 아이콘 줄
	for (int32 I = 0; I < Counters.Num(); ++I)
	{
		FVector2D At; double U;
		if (!CounterSlot(I, At, U)) break;
		const FCounter& C = Counters[I];
		Box(FVector2D(At.X - 2 * U, At.Y - 2 * U), FVector2D(28 * U, 28 * U), FLinearColor(FColor(0x17, 0x16, 0x1b, 0xcc)));
		if (UTexture2D* Tex = C.Icon.Get())
		{
			FSlateBrush Br; Br.SetResourceObject(Tex); Br.ImageSize = FVector2D(24, 24); Br.DrawAs = ESlateBrushDrawType::Image;
			const FVector2f Local = FVector2f(AllottedGeometry.AbsoluteToLocal(At)); const FVector2f Sz = FVector2f(FVector2D(24 * U, 24 * U) / AllottedGeometry.Scale);
			FSlateDrawElement::MakeBox(OutDrawElements, Layer, AllottedGeometry.ToPaintGeometry(Sz, FSlateLayoutTransform(Local)), &Br, ESlateDrawEffect::None, FLinearColor(1, 1, 1, C.bOn ? 1.f : .35f));
		}
		if (C.Blink > 0)
		{
			const FLinearColor G(FColor::FromHex(TEXT("#ffd77a")));
			Box(FVector2D(At.X - 2 * U, At.Y - 2 * U), FVector2D(28 * U, 2 * U), G); Box(FVector2D(At.X - 2 * U, At.Y + 24 * U), FVector2D(28 * U, 2 * U), G);
			Box(FVector2D(At.X - 2 * U, At.Y), FVector2D(2 * U, 24 * U), G); Box(FVector2D(At.X + 24 * U, At.Y), FVector2D(2 * U, 24 * U), G);
		}
		// 숫자: bold 10px, 그림자 (+1, +1), 자리 (ix + 16, y + 28) = 아이콘 왼쪽 위 기준 (16, 24) 기준선
		const FString N = FString::FromInt(C.Count);
		FSlateFontInfo Font = FCoreStyle::GetDefaultFontStyle(TEXT("Bold"), FMath::Max(1, (int32)FMath::RoundToInt(10 * U / AllottedGeometry.Scale * .75)));
		for (int32 Pass = 0; Pass < 2; ++Pass)
		{
			const FVector2D P(At.X + (16 + (Pass ? 0 : 1)) * U, At.Y + (16 + (Pass ? 0 : 1)) * U);
			const FVector2f Local = FVector2f(AllottedGeometry.AbsoluteToLocal(P));
			FSlateDrawElement::MakeText(OutDrawElements, Layer + 1, AllottedGeometry.ToPaintGeometry(FVector2f(40, 20), FSlateLayoutTransform(Local)), N, Font, ESlateDrawEffect::None,
				Pass ? FLinearColor::White : FLinearColor(FColor::FromHex(TEXT("#17161b"))));
		}
	}
	return Layer + 1;
}

bool UARRelicHudOverlay::CounterSlot(int32 Index, FVector2D& OutAbsPos, double& OutUnit) const
{
	// 시연: 체력 바(높이 7, 왼쪽 x + 8, 길이 140)의 오른쪽 끝에서 16px 뒤부터, 바 위쪽 2px 위에 30px 간격
	const UProgressBar* P = FindBar(EARRelicHudBar::Health);
	if (!P) return false;
	const FGeometry& G = P->GetCachedGeometry();
	const FVector2D Pos = FVector2D(G.GetAbsolutePosition()), Size = FVector2D(G.GetAbsoluteSize());
	if (Size.Y <= 0) return false;
	OutUnit = Size.Y / 7.0;
	OutAbsPos = FVector2D(Pos.X + Size.X + 16 * OutUnit + Index * 30 * OutUnit, Pos.Y - 2 * OutUnit);
	return true;
}

void UARRelicHudOverlay::SetCounter(FGuid Id, UTexture2D* Icon, int32 Count, bool bOn, float Blink)
{
	FCounter* C = Counters.FindByPredicate([Id](const FCounter& X) { return X.Id == Id; });
	if (!C) { C = &Counters.AddDefaulted_GetRef(); C->Id = Id; }
	C->Icon = Icon; C->Count = Count; C->bOn = bOn; if (Blink > 0) C->Blink = Blink;
	if (Icon) CounterIcons.AddUnique(Icon);
}

void UARRelicHudOverlay::RemoveCounter(FGuid Id)
{
	Counters.RemoveAll([Id](const FCounter& X) { return X.Id == Id; });
}

bool UARRelicHudOverlay::GetCounterIconCenter(FGuid Id, FVector2D& OutViewportPixel) const
{
	const int32 I = Counters.IndexOfByPredicate([Id](const FCounter& X) { return X.Id == Id; });
	FVector2D At; double U;
	if (I == INDEX_NONE || !CounterSlot(I, At, U)) return false;
	FVector2D Vp;
	USlateBlueprintLibrary::AbsoluteToViewport(const_cast<UARRelicHudOverlay*>(this), At + FVector2D(12 * U, 12 * U), OutViewportPixel, Vp);
	return true;
}

bool UARRelicHudOverlay::GetHudPoint(float DX, float DY, FVector2D& OutViewportPixel) const
{
	const UProgressBar* P = FindBar(EARRelicHudBar::Health);
	if (!P) return false;
	const FGeometry& G = P->GetCachedGeometry();
	const FVector2D Pos = FVector2D(G.GetAbsolutePosition()), Size = FVector2D(G.GetAbsoluteSize());
	if (Size.Y <= 0) return false;
	const double U = Size.Y / 7.0; FVector2D Vp;
	USlateBlueprintLibrary::AbsoluteToViewport(const_cast<UARRelicHudOverlay*>(this), Pos + FVector2D(DX * U, DY * U), OutViewportPixel, Vp);
	return true;
}
