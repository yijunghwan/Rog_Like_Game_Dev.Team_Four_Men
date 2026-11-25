#include "Acquisition/ARRunDescription.h"
#include "Acquisition/ARRunUIStyle.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Engine/Texture2D.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRunDescriptionConditionsTest,"AR.Acquisition.UI.SetDescriptionConditions",EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRunDescriptionConditionsTest::RunTest(const FString&)
{
	auto* Style=NewObject<UARRunUIStyle>(); Style->DescriptionColors.Add(TEXT("강조"),FLinearColor::Yellow); Style->DescriptionColors.Add(TEXT("마법"),FLinearColor::Blue);
	FARRunInlineIcon Icon; Icon.Image=NewObject<UTexture2D>(); Icon.Label=FText::FromString(TEXT("보석")); Style->DescriptionIcons.Add(TEXT("gem"),Icon);
	const FString Source=TEXT("공성 <세트개수 태그=\"Set.S07\"/>/4\n<세트 태그=\"Set.S07\" 필요=\"2\">2개 효과</>\n<세트 태그=\"Set.S07\" 필요=\"4\">4개 효과</>");
	for (int32 N=0;N<=5;++N)
	{
		ARRunDescription::FTagCounts Counts; Counts.Add(TEXT("set.s07"),N);
		const FString Value=ARRunDescription::Convert(Source,Style,Counts,false);
		TestTrue(TEXT("Live count inserted"),Value.StartsWith(FString::Printf(TEXT("공성 %d/4"),N)));
		TestTrue(TEXT("Two-item threshold"),Value.Contains(N>=2?TEXT("<세트활성>2개 효과</>"):TEXT("<세트미활성>2개 효과</>")));
		TestTrue(TEXT("Four-item threshold; lower tier remains active"),Value.Contains(N>=4?TEXT("<세트활성>4개 효과</>"):TEXT("<세트미활성>4개 효과</>")));
		TestEqual(TEXT("Plain text strips only supported tags"),ARRunDescription::Convert(Source,Style,Counts,true),FString::Printf(TEXT("공성 %d/4\n2개 효과\n4개 효과"),N));
	}
	ARRunDescription::FTagCounts Counts={{TEXT("set.s07"),2}};
	TestEqual(TEXT("Tag whitespace and casing"),ARRunDescription::Convert(TEXT("<세트개수 태그=\" SET.s07 \"/>"),Style,Counts,false),FString(TEXT("2")));
	TestEqual(TEXT("Missing tag cannot acquire candidate count"),ARRunDescription::Convert(TEXT("<세트개수 태그=\"Other\"/>"),Style,Counts,false),FString(TEXT("0")));
	TestEqual(TEXT("Null viewer is safe"),UARRunDescriptionLibrary::GetEquippedTagCount(nullptr,TEXT("set.s07")),0);
	const auto Mixed=ARRunDescription::Convert(TEXT("A < B & C\n<강조>제목 <세트개수 태그=\"Set.S07\"/></>\n<세트 태그=\"Set.S07\" 필요=\"4\"><마법>마법</> <img id=\"gem\"/></>"),Style,Counts,false);
	TestTrue(TEXT("Ordinary punctuation escaped"),Mixed.Contains(TEXT("A &lt; B &amp; C")));
	TestTrue(TEXT("Count inside existing colour"),Mixed.Contains(TEXT("<강조>2</>")));
	TestTrue(TEXT("Inactive condition cannot be overridden by inner colour"),Mixed.Contains(TEXT("<세트미활성>마법</>")) && !Mixed.Contains(TEXT("<마법>")));
	TestTrue(TEXT("Inline image preserved inside condition"),Mixed.Contains(TEXT("<img id=\"gem\"/>")));
	TestEqual(TEXT("Inline image plain label"),ARRunDescription::Convert(TEXT("<img id=\"gem\"/>"),Style,{},true),FString(TEXT("보석")));
	TestEqual(TEXT("Missing image label"),ARRunDescription::Convert(TEXT("<img id=\"missing\"/>"),Style,{},false),FString(TEXT("missing")));
	TestTrue(TEXT("Unknown markup stays literal"),ARRunDescription::Convert(TEXT("<미등록>원문</>"),Style,{},false).Contains(TEXT("&lt;미등록&gt;원문&lt;/&gt;")));
	TestTrue(TEXT("No style still resolves counts"),ARRunDescription::Convert(TEXT("<세트개수 태그=\"Set.S07\"/>"),nullptr,Counts,true)==TEXT("2"));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRunDescriptionInvalidTest,"AR.Acquisition.UI.SetDescriptionMalformedInput",EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRunDescriptionInvalidTest::RunTest(const FString&)
{
	auto* Style=NewObject<UARRunUIStyle>();
	for (const auto* N:{TEXT("0"),TEXT("-1"),TEXT("2.5"),TEXT("2x"),TEXT("2147483648"),TEXT("999999999999999999"),TEXT("")})
	{
		const auto Raw=FString::Printf(TEXT("<세트 태그=\"S\" 필요=\"%s\">효과</>"),N);
		const auto Result=ARRunDescription::Convert(Raw,Style,{{TEXT("s"),100}},false);
		TestFalse(TEXT("Invalid minimum never activates"),Result.Contains(TEXT("<세트활성>")));
		TestTrue(TEXT("Invalid input remains readable"),Result.Contains(TEXT("효과")));
	}
	for (const auto* Raw:{TEXT("<세트 태그=\"S\" 필요=\"2\">닫힘 없음"),TEXT("<세트 태그=\"S\" 태그=\"S\" 필요=\"2\">중복</>"),TEXT("<세트개수 태그=\"\"/>"),TEXT("<세트 태그=\"S\" 필요=\"2\" extra=\"1\">잘못된 속성</>")})
		TestFalse(TEXT("Malformed input is not a valid active run"),ARRunDescription::Convert(Raw,Style,{{TEXT("s"),5}},false).Contains(TEXT("<세트활성>")));
	FString Deep=TEXT("가운데"); for (int32 I=0;I<40;++I) Deep=TEXT("<세트 태그=\"S\" 필요=\"1\">")+Deep+TEXT("</>");
	TestTrue(TEXT("Deep nesting is bounded and content survives"),ARRunDescription::Convert(Deep,Style,{{TEXT("s"),5}},false).Contains(TEXT("가운데")));
	return true;
}
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARItemDescriptionSplitTest,"AR.Acquisition.UI.ItemDescriptionSplit",EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARItemDescriptionSplitTest::RunTest(const FString&)
{
	auto* Style=NewObject<UARRunUIStyle>(); Style->DescriptionColors.Add(TEXT("강조"),FLinearColor::Yellow);
	TestEqual(TEXT("Provided-stats tag is hidden by the common formatter"),ARRunDescription::Convert(TEXT("앞<제공스탯/>뒤"),Style,{},false),FString(TEXT("앞뒤")));
	TestTrue(TEXT("Tag with attributes is not the provided-stats tag"),ARRunDescription::Convert(TEXT("<제공스탯 a=\"1\"/>"),Style,{},false).Contains(TEXT("&lt;")));
	auto* D=NewObject<UARItemDefinition>();
	TestTrue(TEXT("Both empty"),D->GetCombinedDescription().IsEmpty());
	D->DetailedDescription=FText::FromString(TEXT("<강조>제목</>"));
	TestEqual(TEXT("Detailed only"),D->GetCombinedDescription().ToString(),FString(TEXT("<강조>제목</>")));
	D->PassiveDescription=FText::FromString(TEXT("효과 문장."));
	TestEqual(TEXT("One-block detailed continues on the next line"),D->GetCombinedDescription().ToString(),FString(TEXT("<강조>제목</>\n효과 문장.")));
	D->DetailedDescription=FText::FromString(TEXT("<강조>제목</>\n\n<제공스탯/>\n\n소개"));
	TestEqual(TEXT("Tag removed without a double gap"),D->GetCombinedDescription().ToString(),FString(TEXT("<강조>제목</>\n\n소개\n\n효과 문장.")));
	D->DetailedDescription=FText::GetEmpty();
	TestEqual(TEXT("Passive only"),D->GetCombinedDescription().ToString(),FString(TEXT("효과 문장.")));
	return true;
}
#endif
