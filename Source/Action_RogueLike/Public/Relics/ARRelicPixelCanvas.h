#pragma once

#include "CoreMinimal.h"

/**
 * 유물 픽셀 그림판(재설계 v6).
 *
 * 유물 연출 시연 HTML(EffectDemo_v16)의 그리기 함수를 한 줄씩 옮긴 CPU 픽셀 버퍼다.
 * 1px = 3.125cm(32px/m)로, 게임의 캐릭터·타일 그림과 같은 밀도다.
 * 좌표·반올림(JS Math.round = floor(x + 0.5))·그리기 순서를 HTML과 같게 유지해,
 * 같은 입력이면 HTML 캔버스와 같은 픽셀이 나온다(AR.Relics.PixelParity 시험).
 *
 * 색은 straight alpha sRGB(FColor)로 저장하고 HTML 캔버스의 globalAlpha + source-over 합성을 따른다.
 */
struct ACTION_ROGUELIKE_API FARRelicPixelBuffer
{
	int32 Width = 0;
	int32 Height = 0;
	TArray<FColor> Pixels;
	/** HTML ctx.globalAlpha */
	float Alpha = 1.f;
	/** HTML 그리기 시간(초). 불꽃·연기처럼 시간에 따라 흔들리는 함수가 읽는다(HTML 전역 t) */
	double Time = 0.0;
	/** HTML ctx.translate(정수): 모든 칠하기에 더하는 버퍼 좌표 이동. 게임에서는 시연 좌표(월드 고정) → 층 버퍼 좌표 */
	int32 OffsetX = 0;
	int32 OffsetY = 0;
	/** HTML ctx.clip(rect): 이동 전 좌표 기준 사각형 안만 칠한다 */
	bool bClip = false;
	int32 ClipX0 = 0, ClipY0 = 0, ClipX1 = 0, ClipY1 = 0;
	void SetClipRect(double X, double Y, double W, double H);
	void ClearClip() { bClip = false; }

	void Init(int32 InWidth, int32 InHeight);
	void Clear();
	/** 버퍼는 알파를 미리 곱한 값을 보관한다. 원래(straight) 색으로 되돌려 읽는다 */
	FColor GetStraight(int32 Index) const;

	/** HTML ctx.fillRect(정수 좌표) — 음수 폭·높이는 캔버스처럼 뒤집고, 버퍼 밖은 자른다 */
	void FillRectInt(int32 X, int32 Y, int32 W, int32 H, const FColor& C);
	/** HTML rect(): fillRect(round(x), round(y), round(w), round(h)) */
	void Rect(double X, double Y, double W, double H, const FColor& C);
	void Ellipse(double CX, double CY, double RX, double RY, const FColor& C);
	void DotRing(double CX, double CY, double R, int32 N, const FColor& C, double S = 2, double Flat = 1, double Rot = 0, int32 Skip = 0);
	void ArcDots(double CX, double CY, double R, double A0, double A1, int32 N, const FColor& C, double S = 2, double Flat = 1);
	/** 이어진 3단 고리(v12): 퍼지며 얇아지고 끝에 세 토막으로 줄어듦 */
	void SwordRing(double X, double Y, double R, const FColor& Col, double K, double Flat = .8, int32 N = 12, double Rot = 0);
	/** v10 edgeLine: 1px 선 */
	void EdgeLine(const FVector2D& A, const FVector2D& B, const FColor& C);
	/** v13 solidLine: 끊기지 않는 줄(+ 아래 그림자 줄) */
	void SolidLine(const FVector2D& A, const FVector2D& B, const FColor& C1, const FColor* C2, double W = 1);
	/** v10 fillPoly: 가로줄 채우기 */
	void FillPoly(const TArray<FVector2D>& Pts, const FColor& C);
	/** v10 drawShard: 결정 조각(중간색 채움·어두운 테두리·빛 받는 모서리 밝게) */
	void DrawShard(const TArray<FVector2D>& Pts, const FColor Pal[3], double A = 1);
	/** 엔진 bolt: 지그재그 번개(난수는 Rand) */
	void Bolt(double AX, double AY, double BX, double BY, const FColor& Col, bool bColIsWhite, int32 Seg, double Jag, bool bThick, TFunctionRef<double()> Rand);
	/** v9 flame: 불꽃 혀 하나 */
	void Flame(double X, double By, double H, double W, const FColor Pal[3], double Ph);
	/** v12 puff: 연기 뭉치 */
	void Puff(double X, double Y, double R, const FColor Pal[3], double Ph);
	/** v9 arcSlash의 한 프레임(K = 0..1) */
	void ArcSlashFrame(double X, double Y, double Ang, double R, const FColor Pal[3], double K, double Span = 2.2, double Flat = .75);
	/** v11 rays의 한 프레임(K = 0..1) */
	void RaysFrame(double X, double Y, int32 N, double Len, const FColor Pal[3], double K, double Flat = .6, double Rot = 0);
	/** v11 windStreak: 끝이 가늘어지는 호 */
	void WindStreak(double X, double Y, double R, double A0, double Span, const FColor Pal[3], double Flat = .42);
	void ChainLine(const FVector2D& A, const FVector2D& B, const FColor& C1, const FColor& C2);
	void Orb(double X, double Y, double S, const FColor& C1, const FColor& C2, const FColor& C3);
	/**
	 * 엔진 spr(): 스프라이트 한 프레임을 (X,Y)에 찍는다. 기준점 = 프레임 크기 × (AX, AY), 회전(라디안)·좌우 반전·투명도.
	 * Rgba = 왼쪽 위부터 RGBA 8비트(프레임이 가로로 이어짐). 브라우저 imageSmoothingEnabled=false와 같은 최근접 샘플링
	 */
	void Sprite(const TArray<FColor>& Rgba, int32 SheetWidth, int32 FrameWidth, int32 FrameHeight, int32 Frames, int32 Frame,
		double X, double Y, double Rot = 0, double SpriteAlpha = -1, double AX = .5, double AY = .5, bool bFlip = false);

	/** '#rrggbb' / '#rgb' → FColor(불투명) */
	static FColor Hex(const TCHAR* Hex);
	/** HTML mixc: 두 색을 f만큼 섞고 반올림 */
	static FColor Mix(const FColor& A, const FColor& B, double F);
	/** HTML tones(): {밝음, 중간, 어두움} */
	static void Tones(const FColor& C, FColor& OutLight, FColor& OutMid, FColor& OutDark);
	/** JS Math.round */
	static int64 JsRound(double V) { return (int64)FMath::FloorToDouble(V + 0.5); }

private:
	void BlendPixel(int32 X, int32 Y, const FColor& C);
};

/** HTML 시험용 난수(mulberry32) — 같은 씨앗이면 HTML seeded()와 같은 수열 */
struct ACTION_ROGUELIKE_API FARRelicSeededRandom
{
	uint32 State = 0;
	explicit FARRelicSeededRandom(uint32 Seed) : State(Seed) {}
	double Next();
	double Range(double A, double B) { return A + Next() * (B - A); }
};
