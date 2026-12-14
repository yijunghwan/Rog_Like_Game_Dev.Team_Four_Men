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
#include "Blueprint/WidgetLayoutLibrary.h"
#include "Foundation/Core/ARBodyCenter.h"
#include "GameFramework/PlayerController.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARUIManagerComponent.h"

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
	// 0.10.0.7 5부 후속: 인벤토리 등 화면이 열려 있으면 유물 아이콘 줄(N100 푸른 봉인패 숫자 등)을 잠시 숨긴다
	const AARPlayerCharacter* Pl = GetOwningPlayer() ? Cast<AARPlayerCharacter>(GetOwningPlayer()->GetPawn()) : nullptr;
	const UARUIManagerComponent* Ui = Pl ? Pl->GetUIManagerComponent() : nullptr;
	bHideCounters = Ui && Ui->IsScreenOpen();
	// Q49 아이콘: 따라갈 액터 몸 위 화면 자리(뷰포트 기준 = 이 화면 로컬, 화면 전체에 붙어 있음)
	APlayerController* PC = GetOwningPlayer();
	for (FIconPop& P : IconPops)
	{
		P.Age += InDeltaTime;
		FVector2D S;
		const AActor* F = P.Follow.Get();
		P.bOnScreen = PC && F && UWidgetLayoutLibrary::ProjectWorldLocationToWidgetPosition(PC, ARBody::Center(F), S, false);
		if (P.bOnScreen) P.Local = S;
	}
	IconPops.RemoveAll([](const FIconPop& P) { return P.Age >= P.Life; });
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
	// Q49: 변환 결과 유물 아이콘(0.15초 커지며 나타나 위로 조금 뜨고, 마지막 0.3초 흐려짐)
	for (const FIconPop& P : IconPops)
	{
		UTexture2D* Tex = P.Icon.Get();
		if (!Tex || !P.bOnScreen) continue;
		const float Grow = FMath::Clamp(P.Age / .15f, 0.f, 1.f), Fade = FMath::Clamp((P.Life - P.Age) / .3f, 0.f, 1.f);
		// 아이콘 1px = 화면 정수 px, 왼쪽 위를 화면 픽셀에 맞춘다(뭉개짐 방지)
		const float DpiScale = FMath::Max(AllottedGeometry.Scale, .01f);
		const float Whole = FMath::Max(1.f, FMath::RoundToFloat(DpiScale * Grow));
		const float Side = 32.f * Whole / DpiScale;
		FSlateBrush Br; Br.SetResourceObject(Tex); Br.ImageSize = FVector2D(32, 32); Br.DrawAs = ESlateBrushDrawType::Image;
		const FVector2f Raw(P.Local.X - Side * .5f, P.Local.Y - Side * .5f - 36.f - 12.f * FMath::Min(P.Age / P.Life, 1.f));
		const FVector2f Abs = FVector2f(AllottedGeometry.LocalToAbsolute(FVector2D(Raw)));
		const FVector2f Local = FVector2f(AllottedGeometry.AbsoluteToLocal(FVector2D(FMath::RoundToFloat(Abs.X), FMath::RoundToFloat(Abs.Y))));
		FSlateDrawElement::MakeBox(OutDrawElements, Layer + 1, AllottedGeometry.ToPaintGeometry(FVector2f(Side, Side), FSlateLayoutTransform(Local)), &Br, ESlateDrawEffect::None, FLinearColor(1, 1, 1, Fade));
	}
	// 유물 아이콘 줄
	for (int32 I = 0; !bHideCounters && I < Counters.Num(); ++I)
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
		// N192 게이지: 칸 아래 2px(어두운 바탕 + 채움, 가득이면 금빛)
		if (C.Fill >= 0)
		{
			const float F = FMath::Clamp(C.Fill, 0.f, 1.f);
			Box(FVector2D(At.X - 2 * U, At.Y + 26 * U), FVector2D(28 * U, 2 * U), FLinearColor(FColor::FromHex(TEXT("#1a2a3a"))));
			Box(FVector2D(At.X - 2 * U, At.Y + 26 * U), FVector2D(28 * U * F, 2 * U), FLinearColor(FColor::FromHex(F >= 1.f ? TEXT("#ffd77a") : TEXT("#9cd8ff"))));
		}
		if (C.Count < 0) continue;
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
	const FGeometry G = P ? P->GetCachedGeometry() : FGeometry();
	const FVector2D Pos = FVector2D(G.GetAbsolutePosition()), Size = FVector2D(G.GetAbsoluteSize());
	if (Size.Y <= 0)
	{
		// 0.10.0.7 5부: 런 HUD(디자이너 칸)는 체력 ProgressBar 크기가 0이다. 화면 왼쪽, 액티브 칸 아래에 줄 세운다(화면 높이 300 = 시연 단위)
		// 이 겹침 화면은 내용이 없어 자기 크기가 0일 수 있다 → 뷰포트 크기(로컬 단위 = 픽셀 / 뷰포트 배율)로 잡는다
		const FGeometry& Me = GetCachedGeometry();
		UObject* Ctx = const_cast<UARRelicHudOverlay*>(this);
		const float VpScale = FMath::Max(UWidgetLayoutLibrary::GetViewportScale(Ctx), .01f);
		const FVector2D L = UWidgetLayoutLibrary::GetViewportSize(Ctx) / VpScale;
		if (L.Y <= 0) return false;
		const double Ul = L.Y / 300.0;
		OutUnit = Ul * Me.Scale;
		OutAbsPos = FVector2D(Me.LocalToAbsolute(FVector2D(L.X * .015 + Index * 30 * Ul, L.Y * .42)));
		return true;
	}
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

FString UARRelicHudOverlay::DescribeCountersForTest() const
{
	FString Out = FString::Printf(TEXT("counters=%d size=%s"), Counters.Num(), *FVector2D(GetCachedGeometry().GetLocalSize()).ToString());
	for (int32 I = 0; I < Counters.Num(); ++I)
	{
		FVector2D At; double U = 0; const bool bOk = CounterSlot(I, At, U);
		Out += FString::Printf(TEXT(" | %d count=%d on=%d fill=%.2f slot=%d at=%s u=%.2f"), I, Counters[I].Count, Counters[I].bOn ? 1 : 0, Counters[I].Fill, bOk ? 1 : 0, *At.ToString(), U);
	}
	return Out;
}

void UARRelicHudOverlay::SetCounterFill(FGuid Id, float Fraction)
{
	if (FCounter* C = Counters.FindByPredicate([Id](const FCounter& X) { return X.Id == Id; })) C->Fill = Fraction;
}

void UARRelicHudOverlay::AddIconPop(UTexture2D* Icon, AActor* Follow, float Seconds)
{
	if (!Icon || !Follow) return;
	FIconPop& P = IconPops.AddDefaulted_GetRef();
	P.Icon = Icon; P.Follow = Follow; P.Life = FMath::Max(.3f, Seconds);
	CounterIcons.AddUnique(Icon);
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
