#include "Audio/ARMusicSubsystem.h"
#include "Misc/AutomationTest.h"
#include "Sound/SoundWave.h"

#if WITH_DEV_AUTOMATION_TESTS
// Request rules only. No world/audio device: components stay null, the track state still follows the rules.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARMusicRequestRulesTest, "AR.Audio.MusicRequestRules", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARMusicRequestRulesTest::RunTest(const FString&)
{
	const UARMusicSettings* Settings = GetDefault<UARMusicSettings>();
	TestEqual(TEXT("Default fade out"), Settings->FadeOutSeconds, 1.0f);
	TestEqual(TEXT("Default fade in"), Settings->FadeInSeconds, 1.0f);
	TestTrue(TEXT("Default cross fade"), Settings->bCrossFade);
	auto* Music = NewObject<UARMusicSubsystem>();
	auto* A = NewObject<USoundWave>(); auto* B = NewObject<USoundWave>(); auto* C = NewObject<USoundWave>();

	TestTrue(TEXT("Request A"), Music->RequestMusic(A));
	TestEqual(TEXT("A is requested"), Music->GetRequestedMusic(), static_cast<USoundBase*>(A));
	Music->Advance(0.5f);
	TestEqual(TEXT("A half faded in"), Music->GetTracks()[0].Volume, 0.5f);
	Music->Advance(1.0f);
	TestEqual(TEXT("A full"), Music->GetTracks()[0].Volume, 1.0f);

	Music->RequestMusic(A);
	TestEqual(TEXT("Same song keeps one track"), Music->GetTracks().Num(), 1);
	TestEqual(TEXT("Same song keeps volume"), Music->GetTracks()[0].Volume, 1.0f);

	Music->RequestMusic(B);
	Music->Advance(0.5f);
	auto Tracks = Music->GetTracks();
	TestEqual(TEXT("Cross fade has two tracks"), Tracks.Num(), 2);
	TestEqual(TEXT("A fading out"), Tracks[0].Volume, 0.5f);
	TestEqual(TEXT("B fading in"), Tracks[1].Volume, 0.5f);

	Music->RequestMusic(A); // revive A where it is
	TestEqual(TEXT("Revive keeps two tracks"), Music->GetTracks().Num(), 2);
	TestEqual(TEXT("A requested again"), Music->GetRequestedMusic(), static_cast<USoundBase*>(A));
	Music->Advance(0.5f);
	Tracks = Music->GetTracks();
	TestEqual(TEXT("A back to full"), Tracks.Num() == 1 ? Tracks[0].Volume : Tracks[0].Volume, 1.0f);
	TestEqual(TEXT("B removed after fading out"), Tracks.Num(), 1);

	Music->RequestMusic(B); Music->RequestMusic(C);
	TestEqual(TEXT("Last request wins"), Music->GetRequestedMusic(), static_cast<USoundBase*>(C));
	Music->Advance(2.0f);
	Tracks = Music->GetTracks();
	TestEqual(TEXT("Only C remains"), Tracks.Num(), 1);
	TestEqual(TEXT("C is the remaining sound"), Tracks.Num() ? Tracks[0].Sound : nullptr, static_cast<USoundBase*>(C));

	TestTrue(TEXT("Empty request accepted"), Music->RequestMusic(nullptr));
	TestNull(TEXT("Nothing requested"), Music->GetRequestedMusic());
	Music->Advance(1.0f);
	TestEqual(TEXT("Silence after fade out"), Music->GetTracks().Num(), 0);
	TestTrue(TEXT("Empty soft request accepted"), Music->RequestMusicAsset(TSoftObjectPtr<USoundBase>()));
	return true;
}
#endif
