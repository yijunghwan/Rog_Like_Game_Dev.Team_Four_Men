#include "Relics/ARRelicPixelCanvas.h"

// 이 파일의 각 함수는 유물 연출 시연 HTML(EffectDemo_v16/src)의 같은 이름 함수를 한 줄씩 옮긴 것이다.
// 반올림·반복 경계·그리기 순서를 바꾸면 HTML과 픽셀이 달라진다(AR.Relics.PixelParity로 확인).

namespace
{
	inline double Lerp(double A, double B, double K) { return A + (B - A) * K; }
	inline double Ease(double K) { const double C = FMath::Clamp(K, 0.0, 1.0); return 1.0 - FMath::Pow(1.0 - C, 3.0); }
}

void FARRelicPixelBuffer::Init(int32 InWidth, int32 InHeight)
{
	Width = FMath::Max(1, InWidth);
	Height = FMath::Max(1, InHeight);
	Pixels.SetNumZeroed(Width * Height);
	Alpha = 1.f;
}

void FARRelicPixelBuffer::Clear()
{
	FMemory::Memzero(Pixels.GetData(), Pixels.Num() * sizeof(FColor));
	Alpha = 1.f;
}

void FARRelicPixelBuffer::BlendPixel(int32 X, int32 Y, const FColor& C)
{
	const double A = FMath::Clamp((double)Alpha * (C.A / 255.0), 0.0, 1.0);
	if (A <= 0.0) return;
	// 버퍼는 브라우저 캔버스처럼 알파를 미리 곱한 8비트 값을 보관한다(읽을 때 GetStraight로 되돌림)
	FColor& D = Pixels[Y * Width + X];
	if (A >= 1.0) { D = FColor(C.R, C.G, C.B, 255); return; }
	// 브라우저 그래픽 라이브러리의 8비트 곱셈(a·b/255 반올림). 반투명 위 반투명 겹침에서 HTML과 색이 1~2 단계 다를 수 있다(위치·모양은 같음)
	const int32 SA = (int32)JsRound(A * 255.0);
	const int32 InvA = 255 - SA;
	auto Mul255 = [](int32 X, int32 Y) { const int32 P = X * Y + 128; return (P + (P >> 8)) >> 8; };
	auto Out = [&](uint8 S, uint8 Dp) { return (uint8)FMath::Min(255, Mul255(S, SA) + Mul255(Dp, InvA)); };
	D = FColor(Out(C.R, D.R), Out(C.G, D.G), Out(C.B, D.B), (uint8)FMath::Min(255, SA + Mul255(D.A, InvA)));
}

FColor FARRelicPixelBuffer::GetStraight(int32 Index) const
{
	const FColor& P = Pixels[Index];
	if (P.A == 0) return FColor(0, 0, 0, 0);
	if (P.A == 255) return P;
	auto U = [&](uint8 C) { return (uint8)FMath::Clamp((C * 255 + P.A / 2) / P.A, 0, 255); };
	return FColor(U(P.R), U(P.G), U(P.B), P.A);
}

void FARRelicPixelBuffer::SetClipRect(double X, double Y, double W, double H)
{
	bClip = true;
	ClipX0 = (int32)FMath::FloorToDouble(X); ClipY0 = (int32)FMath::FloorToDouble(Y);
	ClipX1 = (int32)FMath::FloorToDouble(X + W); ClipY1 = (int32)FMath::FloorToDouble(Y + H);
}

void FARRelicPixelBuffer::FillRectInt(int32 X, int32 Y, int32 W, int32 H, const FColor& C)
{
	if (W < 0) { X += W; W = -W; }
	if (H < 0) { Y += H; H = -H; }
	if (bClip)
	{
		const int32 NX0 = FMath::Max(X, ClipX0), NY0 = FMath::Max(Y, ClipY0), NX1 = FMath::Min(X + W, ClipX1), NY1 = FMath::Min(Y + H, ClipY1);
		if (NX1 <= NX0 || NY1 <= NY0) return;
		X = NX0; Y = NY0; W = NX1 - NX0; H = NY1 - NY0;
	}
	X += OffsetX; Y += OffsetY;
	const int32 X0 = FMath::Max(0, X), Y0 = FMath::Max(0, Y), X1 = FMath::Min(Width, X + W), Y1 = FMath::Min(Height, Y + H);
	for (int32 YY = Y0; YY < Y1; ++YY)
		for (int32 XX = X0; XX < X1; ++XX)
			BlendPixel(XX, YY, C);
}

// engine.js rect
void FARRelicPixelBuffer::Rect(double X, double Y, double W, double H, const FColor& C)
{
	FillRectInt((int32)JsRound(X), (int32)JsRound(Y), (int32)JsRound(W), (int32)JsRound(H), C);
}

// engine.js ellipse
void FARRelicPixelBuffer::Ellipse(double CX, double CY, double RX, double RY, const FColor& C)
{
	const int64 Cx = JsRound(CX), Cy = JsRound(CY);
	const int64 Rx = FMath::Max<int64>(1, JsRound(RX)), Ry = FMath::Max<int64>(1, JsRound(RY));
	for (int64 Yy = -Ry; Yy <= Ry; ++Yy)
	{
		const double R = (double)Yy / (double)Ry;
		const int64 Hw = JsRound((double)Rx * FMath::Sqrt(FMath::Max(0.0, 1.0 - R * R)));
		FillRectInt((int32)(Cx - Hw), (int32)(Cy + Yy), (int32)(Hw * 2 + 1), 1, C);
	}
}

// engine.js dotRing
void FARRelicPixelBuffer::DotRing(double CX, double CY, double R, int32 N, const FColor& C, double S, double Flat, double Rot, int32 Skip)
{
	for (int32 I = 0; I < N; ++I)
	{
		if (Skip && I % Skip == 0) continue;
		const double A = Rot + (double)I / N * PI * 2;
		FillRectInt((int32)JsRound(CX + FMath::Cos(A) * R - S / 2), (int32)JsRound(CY + FMath::Sin(A) * R * Flat - S / 2), (int32)S, (int32)S, C);
	}
}

// engine.js arcDots
void FARRelicPixelBuffer::ArcDots(double CX, double CY, double R, double A0, double A1, int32 N, const FColor& C, double S, double Flat)
{
	for (int32 I = 0; I < N; ++I)
	{
		const double A = Lerp(A0, A1, (double)I / (N - 1));
		FillRectInt((int32)JsRound(CX + FMath::Cos(A) * R - S / 2), (int32)JsRound(CY + FMath::Sin(A) * R * Flat - S / 2), (int32)S, (int32)S, C);
	}
}

// vfx_v12.js swordRing
void FARRelicPixelBuffer::SwordRing(double X, double Y, double R, const FColor& Col, double K, double Flat, int32 /*N*/, double Rot)
{
	FColor L, M, D; Tones(Col, L, M, D);
	const int32 Th = FMath::Max(1, (int32)JsRound((1 - K) * 3) + 1);
	const int32 Segs = K < .6 ? 1 : 3;
	const double Cover = K < .6 ? 1 : FMath::Max(.12, 1 - (K - .6) / .4);
	const int32 Steps = FMath::Max(16, (int32)FMath::CeilToDouble(R * 6.283 / 1.1));
	for (int32 Sg = 0; Sg < Segs; ++Sg)
	{
		const double A0 = Rot + (double)Sg / Segs * 6.283 + (Segs > 1 ? (1 - Cover) * 1.05 : 0);
		const double Span = 6.283 / Segs * Cover;
		const int32 Mm = FMath::Max(2, (int32)FMath::CeilToDouble(Steps / (double)Segs * Cover));
		for (int32 J = 0; J <= Mm; ++J)
		{
			const double A = A0 + Span * J / Mm, Cx = X + FMath::Cos(A) * R, Cy = Y + FMath::Sin(A) * R * Flat, Nx = FMath::Cos(A), Ny = FMath::Sin(A) * Flat;
			for (int32 Q = 0; Q < Th; ++Q) Rect(Cx - Nx * Q, Cy - Ny * Q, 1, 1, Q == 0 ? D : Q == Th - 1 ? L : M);
		}
	}
}

// vfx_v10.js edgeLine
void FARRelicPixelBuffer::EdgeLine(const FVector2D& A, const FVector2D& B, const FColor& C)
{
	const int32 N = FMath::Max(1, (int32)JsRound(FMath::Max(FMath::Abs(B.X - A.X), FMath::Abs(B.Y - A.Y))));
	for (int32 I = 0; I <= N; ++I)
		FillRectInt((int32)JsRound(A.X + (B.X - A.X) * I / N), (int32)JsRound(A.Y + (B.Y - A.Y) * I / N), 1, 1, C);
}

// vfx_v13.js solidLine
void FARRelicPixelBuffer::SolidLine(const FVector2D& A, const FVector2D& B, const FColor& C1, const FColor* C2, double W)
{
	const int32 L = FMath::Max(1, (int32)FMath::CeilToDouble(FVector2D::Distance(A, B)));
	for (int32 I = 0; I <= L; ++I)
	{
		const double X = Lerp(A.X, B.X, (double)I / L), Y = Lerp(A.Y, B.Y, (double)I / L);
		Rect(X, Y, W, W, C1);
		if (C2) Rect(X, Y + W, W, 1, *C2);
	}
}

// vfx_v10.js fillPoly
void FARRelicPixelBuffer::FillPoly(const TArray<FVector2D>& Pts, const FColor& C)
{
	if (Pts.Num() < 3) return;
	double Y0 = 1e9, Y1 = -1e9;
	for (const FVector2D& P : Pts) { Y0 = FMath::Min(Y0, P.Y); Y1 = FMath::Max(Y1, P.Y); }
	TArray<double> Xs;
	for (int32 Y = (int32)FMath::FloorToDouble(Y0); Y <= (int32)FMath::CeilToDouble(Y1); ++Y)
	{
		const double Yy = Y + .5; Xs.Reset();
		for (int32 I = 0; I < Pts.Num(); ++I)
		{
			const FVector2D& A = Pts[I]; const FVector2D& B = Pts[(I + 1) % Pts.Num()];
			if ((A.Y <= Yy && B.Y > Yy) || (B.Y <= Yy && A.Y > Yy)) Xs.Add(A.X + (Yy - A.Y) / (B.Y - A.Y) * (B.X - A.X));
		}
		Xs.Sort();
		for (int32 I = 0; I + 1 < Xs.Num(); I += 2)
		{
			const int64 Xa = JsRound(Xs[I]), Xb = JsRound(Xs[I + 1]);
			if (Xb > Xa) FillRectInt((int32)Xa, Y, (int32)(Xb - Xa), 1, C);
		}
	}
}

// vfx_v10.js drawShard
void FARRelicPixelBuffer::DrawShard(const TArray<FVector2D>& Pts, const FColor Pal[3], double A)
{
	const float Prev = Alpha; Alpha = (float)A;
	FillPoly(Pts, Pal[1]);
	for (int32 I = 0; I < Pts.Num(); ++I)
	{
		const FVector2D& P = Pts[I]; const FVector2D& Q = Pts[(I + 1) % Pts.Num()];
		const bool bLit = (Q.X - P.X) * -1 + (Q.Y - P.Y) * 1 < 0 && Q.Y < P.Y + 1;
		EdgeLine(P, Q, bLit ? Pal[2] : Pal[0]);
	}
	Alpha = 1.f; (void)Prev;
}

// engine.js bolt
void FARRelicPixelBuffer::Bolt(double AX, double AY, double BX, double BY, const FColor& Col, bool bColIsWhite, int32 Seg, double Jag, bool bThick, TFunctionRef<double()> Rand)
{
	TArray<FVector2D> Pts; Pts.Add(FVector2D(AX, AY));
	for (int32 I = 1; I <= Seg; ++I)
	{
		const double K = (double)I / Seg;
		const double Jx = I < Seg ? (-Jag + Rand() * (2 * Jag)) : 0;
		const double Jy = I < Seg ? (-Jag + Rand() * (2 * Jag)) : 0;
		Pts.Add(FVector2D(AX + (BX - AX) * K + Jx, AY + (BY - AY) * K + Jy));
	}
	auto Line = [&](int32 W, const FColor& C)
	{
		for (int32 I = 1; I < Pts.Num(); ++I)
		{
			const FVector2D P = Pts[I - 1], Nn = Pts[I];
			const int32 N = FMath::Max(1, (int32)JsRound(FMath::Sqrt((Nn.X - P.X) * (Nn.X - P.X) + (Nn.Y - P.Y) * (Nn.Y - P.Y)) / 1.5));
			for (int32 J = 0; J <= N; ++J)
				FillRectInt((int32)JsRound(P.X + (Nn.X - P.X) * J / N - W / 2.0), (int32)JsRound(P.Y + (Nn.Y - P.Y) * J / N - W / 2.0), W, W, C);
		}
	};
	if (bThick)
	{
		Alpha = .45f; Line(6, bColIsWhite ? Hex(TEXT("#6f9cf0")) : Col);
		Alpha = 1.f; Line(3, bColIsWhite ? Hex(TEXT("#bfe0ff")) : Col);
		Line(1, Hex(TEXT("#ffffff")));
	}
	else Line(2, Col);
}

// vfx_v9.js flame
void FARRelicPixelBuffer::Flame(double X, double By, double H, double W, const FColor Pal[3], double Ph)
{
	const int32 Hh = FMath::Max(2, (int32)JsRound(H * (.8 + .25 * FMath::Sin(Time * 14 + Ph))));
	for (int32 K = 0; K < Hh; ++K)
	{
		const double R = (double)K / Hh;
		const int32 Ww = FMath::Max(1, (int32)JsRound(W * (1 - R * R)));
		const int64 Sw = JsRound(FMath::Sin(Time * 9 + Ph + K * .6) * R * 1.6);
		Rect(X - Ww / 2.0 + Sw, By - K, Ww, 1, R < .35 ? Pal[0] : R < .72 ? Pal[1] : Pal[2]);
	}
}

// vfx_v12.js puff
void FARRelicPixelBuffer::Puff(double X, double Y, double R, const FColor Pal[3], double Ph)
{
	const double B = FMath::Sin(Time * 2 + Ph) * .8;
	Ellipse(X - R * .5, Y + 1, R * .8 + B * .3, R * .55, Pal[0]);
	Ellipse(X + R * .45, Y + 1, R * .75, R * .5 + B * .2, Pal[0]);
	Ellipse(X, Y - R * .25, R + B * .4, R * .7, Pal[1]);
	Ellipse(X - R * .3, Y - R * .45, R * .5, R * .35, Pal[2]);
}

// vfx_v9.js arcSlash(한 프레임)
void FARRelicPixelBuffer::ArcSlashFrame(double X, double Y, double Ang, double R, const FColor Pal[3], double K, double Span, double Flat)
{
	const double Sw = FMath::Min(1.0, K / .32), Fade = K < .55 ? 1 : 1 - (K - .55) / .45, A0 = Ang - Span / 2;
	const int32 N = (int32)FMath::CeilToDouble(Span * R / 1.3);
	for (int32 I = 0; I <= N * Sw; ++I)
	{
		const double U = (double)I / N;
		if (Fade < 1 && (I % 4) >= FMath::CeilToDouble(4 * Fade)) continue;
		const double A = A0 + Span * U;
		const int32 Th = FMath::Max(1, (int32)JsRound(4.5 * FMath::Sin(PI * U) * (K < .55 ? 1 : Fade)));
		const double Cx = X + FMath::Cos(A) * R, Cy = Y + FMath::Sin(A) * R * Flat, Nx = FMath::Cos(A), Ny = FMath::Sin(A) * Flat;
		for (int32 Q = 0; Q < Th; ++Q) Rect(Cx - Nx * Q, Cy - Ny * Q, 2, 2, Q == 0 ? Pal[0] : Q >= Th - 1 ? Pal[2] : Pal[1]);
	}
}

// vfx_v11.js rays(한 프레임)
void FARRelicPixelBuffer::RaysFrame(double X, double Y, int32 N, double Len, const FColor Pal[3], double K, double Flat, double Rot)
{
	const double Grow = FMath::Min(1.0, K / .35), Shrink = K < .5 ? 0 : (K - .5) / .5;
	for (int32 I = 0; I < N; ++I)
	{
		const double A = Rot + (double)I / N * 6.283, L = Len * Grow * (I % 2 ? .65 : 1), S0 = L * Shrink, C = FMath::Cos(A), S = FMath::Sin(A) * Flat;
		for (double Q = S0; Q < L; Q += 1)
		{
			const double U = Q / FMath::Max(1.0, L);
			const int32 W = U < .3 ? 2 : 1;
			Rect(X + C * Q, Y + S * Q, W, W, U < .25 ? Pal[2] : U < .7 ? Pal[1] : Pal[0]);
		}
	}
}

// vfx_v11.js windStreak
void FARRelicPixelBuffer::WindStreak(double X, double Y, double R, double A0, double Span, const FColor Pal[3], double Flat)
{
	const int32 N = (int32)FMath::CeilToDouble(Span * R);
	for (int32 I = 0; I <= N; ++I)
	{
		const double U = (double)I / N, A = A0 + Span * U;
		const int32 Th = (U < .2 || U > .85) ? 1 : 2;
		Rect(X + FMath::Cos(A) * R, Y + FMath::Sin(A) * R * Flat, Th, 1, U > .6 ? Pal[2] : Pal[1]);
	}
}

// engine.js chainLine
void FARRelicPixelBuffer::ChainLine(const FVector2D& A, const FVector2D& B, const FColor& C1, const FColor& C2)
{
	const double L = FVector2D::Distance(A, B);
	const int32 N = FMath::Max(1, (int32)FMath::FloorToDouble(L / 5));
	for (int32 I = 0; I <= N; ++I) Rect(Lerp(A.X, B.X, (double)I / N) - 2, Lerp(A.Y, B.Y, (double)I / N) - 1, 4, 3, I % 2 ? C1 : C2);
}

// engine.js orb
void FARRelicPixelBuffer::Orb(double X, double Y, double S, const FColor& C1, const FColor& C2, const FColor& C3)
{
	Rect(X - S, Y - S, S * 2, S * 2, C1);
	Rect(X - S + 1, Y - S + 1, S * 2 - 2, S * 2 - 2, C2);
	Rect(X - 1, Y - 1, 2, 2, C3);
}

FColor FARRelicPixelBuffer::Hex(const TCHAR* InHex)
{
	FString S(InHex); S.RemoveFromStart(TEXT("#"));
	if (S.Len() == 3) S = FString::Printf(TEXT("%c%c%c%c%c%c"), S[0], S[0], S[1], S[1], S[2], S[2]);
	auto Byte = [&](int32 I) { return (uint8)FParse::HexNumber(*S.Mid(I, 2)); };
	return S.Len() >= 6 ? FColor(Byte(0), Byte(2), Byte(4), 255) : FColor::White;
}

FColor FARRelicPixelBuffer::Mix(const FColor& A, const FColor& B, double F)
{
	auto Ch = [&](uint8 X, uint8 Y) { return (uint8)FMath::Clamp(JsRound(X + (Y - X) * F), (int64)0, (int64)255); };
	return FColor(Ch(A.R, B.R), Ch(A.G, B.G), Ch(A.B, B.B), 255);
}

void FARRelicPixelBuffer::Tones(const FColor& C, FColor& OutLight, FColor& OutMid, FColor& OutDark)
{
	OutLight = Mix(C, Hex(TEXT("#fff8e8")), .65);
	OutMid = C;
	OutDark = Mix(C, Hex(TEXT("#1c1410")), .5);
}

double FARRelicSeededRandom::Next()
{
	// HTML seeded(): mulberry32
	State += 0x6D2B79F5u;
	uint32 X = State;
	X = (X ^ (X >> 15)) * (X | 1u);
	X ^= X + (X ^ (X >> 7)) * (X | 61u);
	return (double)(X ^ (X >> 14)) / 4294967296.0;
}

// engine.js spr(): ctx.translate(round(x), round(y)) → rotate → scale(-1,1) → drawImage(-round(w·ax), -round(h·ay))
void FARRelicPixelBuffer::Sprite(const TArray<FColor>& Rgba, int32 SheetWidth, int32 FrameWidth, int32 FrameHeight, int32 Frames, int32 Frame,
	double X, double Y, double Rot, double SpriteAlpha, double AX, double AY, bool bFlip)
{
	if (FrameWidth <= 0 || FrameHeight <= 0 || Frames <= 0 || Rgba.Num() < SheetWidth * FrameHeight) return;
	const int32 F = ((Frame % Frames) + Frames) % Frames;
	const float SavedAlpha = Alpha;
	if (SpriteAlpha >= 0) Alpha = (float)SpriteAlpha;
	const double TX = (double)JsRound(X), TY = (double)JsRound(Y);
	const double OX = -(double)JsRound(FrameWidth * AX), OY = -(double)JsRound(FrameHeight * AY);
	const double C = FMath::Cos(Rot), S = FMath::Sin(Rot);
	auto Src = [&](int32 SX, int32 SY) -> const FColor& { return Rgba[SY * SheetWidth + F * FrameWidth + SX]; };
	if (FMath::IsNearlyZero(Rot))
	{
		for (int32 SY = 0; SY < FrameHeight; ++SY)
			for (int32 SX = 0; SX < FrameWidth; ++SX)
			{
				const FColor& P = Src(bFlip ? FrameWidth - 1 - SX : SX, SY);
				if (P.A) FillRectInt((int32)(TX + (bFlip ? -(OX + FrameWidth) : OX) + SX), (int32)(TY + OY + SY), 1, 1, P);
			}
		Alpha = SavedAlpha;
		return;
	}
	// 회전: 대상 픽셀 중심을 거꾸로 돌려 원본의 가장 가까운 픽셀을 읽는다
	const double R = FMath::Sqrt((double)FrameWidth * FrameWidth + (double)FrameHeight * FrameHeight) + 2;
	for (int32 DY = (int32)FMath::FloorToDouble(TY - R); DY <= (int32)FMath::CeilToDouble(TY + R); ++DY)
		for (int32 DX = (int32)FMath::FloorToDouble(TX - R); DX <= (int32)FMath::CeilToDouble(TX + R); ++DX)
		{
			const double PX = DX + .5 - TX, PY = DY + .5 - TY;
			double LX = PX * C + PY * S, LY = -PX * S + PY * C;
			if (bFlip) LX = -LX;
			const int32 SX = (int32)FMath::FloorToDouble(LX - OX), SY = (int32)FMath::FloorToDouble(LY - OY);
			if (SX < 0 || SY < 0 || SX >= FrameWidth || SY >= FrameHeight) continue;
			const FColor& P = Src(SX, SY);
			if (P.A) FillRectInt(DX, DY, 1, 1, P);
		}
	Alpha = SavedAlpha;
}
