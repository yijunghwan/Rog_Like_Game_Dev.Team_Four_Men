#include "Relics/ARRelicPixelSprites.h"

#include "Misc/Base64.h"

const TCHAR* UARRelicPixelSpriteSet::DefaultPath = TEXT("/Game/Game/Objects/Items/Relics/Presentation/PixelCanvas/DA_RelicPixelSprites.DA_RelicPixelSprites");

const UARRelicPixelSpriteSet::FDecoded* UARRelicPixelSpriteSet::Find(FName Name) const
{
	if (const FDecoded* Hit = Cache.Find(Name)) return Hit->Pixels.Num() ? Hit : nullptr;
	FDecoded& Out = Cache.Add(Name);
	for (const FARRelicPixelSpriteData& S : Sprites)
	{
		if (S.Name != Name) continue;
		TArray<uint8> Bytes;
		if (!FBase64::Decode(S.RgbaBase64, Bytes) || Bytes.Num() < S.SheetWidth * S.Height * 4) break;
		Out.FrameWidth = S.FrameWidth; Out.Height = S.Height; Out.Frames = FMath::Max(1, S.Frames); Out.SheetWidth = S.SheetWidth;
		Out.Pixels.SetNumUninitialized(S.SheetWidth * S.Height);
		for (int32 I = 0; I < Out.Pixels.Num(); ++I) Out.Pixels[I] = FColor(Bytes[I * 4], Bytes[I * 4 + 1], Bytes[I * 4 + 2], Bytes[I * 4 + 3]);
		break;
	}
	return Out.Pixels.Num() ? &Out : nullptr;
}
