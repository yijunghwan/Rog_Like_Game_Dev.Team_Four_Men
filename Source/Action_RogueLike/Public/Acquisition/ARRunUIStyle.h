#pragma once
#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "Styling/SlateBrush.h"
#include "Fonts/SlateFontInfo.h"
#include "Foundation/Core/ARFoundationTypes.h"
#include "ARRunUIStyle.generated.h"
class UTexture2D;
class UFont;
class UUserWidget;

USTRUCT(BlueprintType)
struct FARRunInlineIcon
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta=(DisplayName="이미지")) TObjectPtr<UTexture2D> Image;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta=(DisplayName="글줄 대비 크기",ClampMin="0.5",ClampMax="2")) float LineScale=1;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta=(DisplayName="이미지가 없을 때 표시할 이름")) FText Label;
};
/** One glossary term for <용어 id="..."/> (0.10.0.7). Icon: DescriptionIcons["용어.<id>"] (optional). */
USTRUCT(BlueprintType)
struct FARRunDescriptionTerm
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta=(DisplayName="표시 이름",ToolTip="문장에 보이는 이름입니다. 비우면 id를 그대로 씁니다.")) FText Name;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta=(DisplayName="색 키",ToolTip="'강조 글자색 목록'의 키입니다. 비우거나 없는 키면 '용어' 키 색, 그것도 없으면 둘레 글자색을 씁니다.")) FName ColorKey;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta=(DisplayName="한 줄 뜻",MultiLine="true",ToolTip="인벤토리 상세 끝 '용어 ·' 줄에 붙는 뜻입니다. 색 문법을 쓸 수 있습니다. 비우면 줄을 붙이지 않습니다.")) FText Meaning;
};
USTRUCT(BlueprintType)
struct FARRunStatDescription
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta=(DisplayName="짧은 설명",MultiLine="true")) FText Summary;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta=(DisplayName="상세 설명",MultiLine="true")) FText Detail;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRunCursorStyle
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere,BlueprintReadOnly,meta=(DisplayName="커서 이미지")) TObjectPtr<UTexture2D> Image;
	UPROPERTY(EditAnywhere,BlueprintReadOnly,meta=(DisplayName="클릭 기준점",ToolTip="원본 이미지의 픽셀 좌표입니다. 이미지 교체 시 뾰족한 끝 또는 조준점을 지정하세요.")) FVector2D Hotspot=FVector2D::ZeroVector;
	UPROPERTY(EditAnywhere,BlueprintReadOnly,meta=(DisplayName="정수 표시 배율",ClampMin="1",ClampMax="4")) int32 PixelScale=1;
	UPROPERTY(EditAnywhere,BlueprintReadOnly,meta=(DisplayName="표시 너비 (화면 픽셀)",ClampMin="0",ClampMax="256",ToolTip="0이면 원본 크기×정수 표시 배율을 사용합니다. 48처럼 중간 크기를 지정할 수 있으며 이미지 비율과 클릭 기준점을 함께 맞춥니다. 월드 거리 단위가 아닙니다.")) int32 DisplayWidth=0;
	UPROPERTY(EditAnywhere,BlueprintReadOnly,meta=(DisplayName="클릭 반짝임 사용")) bool bAnimateClicks=false;
	UPROPERTY(EditAnywhere,BlueprintReadOnly,meta=(DisplayName="클릭 연출 시간 (초)",ClampMin="0.05",ClampMax="0.5",EditCondition="bAnimateClicks",ToolTip="게임 일시정지와 무관한 화면 시간입니다. 실제 클릭 입력이나 클릭 위치는 변경하지 않습니다.")) float ClickDuration=.18f;
};

UENUM(BlueprintType)
enum class EARRunMapLegendSwatch : uint8
{
	Image UMETA(DisplayName="이미지"),
	CurrentRoom UMETA(DisplayName="현재 방 칸"),
	RoomWithImage UMETA(DisplayName="방 칸 + 이미지")
};

/** One row of the full-map legend. Display only; the map drawing itself is edited separately. */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRunMapLegendEntry
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere,BlueprintReadOnly,meta=(DisplayName="견본 모양",ToolTip="이미지: 그림만. 현재 방 칸: 지도의 현재 방과 같은 칸. 방 칸 + 이미지: 지도의 방 칸 안에 그림.")) EARRunMapLegendSwatch Swatch=EARRunMapLegendSwatch::RoomWithImage;
	UPROPERTY(EditAnywhere,BlueprintReadOnly,meta=(DisplayName="이미지",ToolTip="아무 텍스처나 쓸 수 있습니다. 보통 T_map_*.")) TObjectPtr<UTexture2D> Icon;
	UPROPERTY(EditAnywhere,BlueprintReadOnly,meta=(DisplayName="이름",ToolTip="범례 줄 글자이자 설명창 제목입니다.")) FText Name;
	UPROPERTY(EditAnywhere,BlueprintReadOnly,meta=(DisplayName="설명",MultiLine="true",ToolTip="마우스를 올리면 보이는 설명입니다. 색·아이콘 문법을 쓸 수 있습니다. 비우면 이름만 보입니다.")) FText Description;
};

UCLASS(BlueprintType, meta=(DisplayName="런 UI 공통 스타일"))
class ACTION_ROGUELIKE_API UARRunUIStyle : public UDataAsset
{
	GENERATED_BODY()
public:
 UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="HUD 자원", meta=(DisplayName="최대치 100 기준 바 길이",ClampMin="24",ClampMax="160")) float ResourceReferenceWidth=60;
 UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="HUD 자원", meta=(DisplayName="자원 바 최소 길이",ClampMin="24",ClampMax="160")) float ResourceMinimumWidth=48;
 UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="HUD 자원", meta=(DisplayName="자원 바 최대 길이",ClampMin="48",ClampMax="240")) float ResourceMaximumWidth=160;
 UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="위젯 디자인", meta=(DisplayName="Designer 화면 사용")) bool bUseDesignerViews=false;
 UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="위젯 디자인", meta=(DisplayName="화면과 반복 부품",ToolTip="위젯 BP의 Designer에서 위치·폰트·여백을 편집합니다. 실행 중 배치를 다시 생성하지 않습니다.")) TMap<FName,TSoftClassPtr<UUserWidget>> DesignerParts;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="글꼴", meta=(DisplayName="도트 글꼴")) TObjectPtr<UFont> Font;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="글꼴", meta=(DisplayName="작은 표시 글꼴")) TObjectPtr<UFont> SmallFont;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="글꼴", meta=(DisplayName="제목 글꼴")) TObjectPtr<UFont> HeadingFont;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="글꼴", meta=(DisplayName="시설 대화 글꼴")) TObjectPtr<UFont> FacilityDialogueFont;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="글꼴", meta=(DisplayName="본문 크기", ClampMin="8",ClampMax="14")) int32 BodySize=9;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="글꼴", meta=(DisplayName="제목 크기", ClampMin="10",ClampMax="18")) int32 TitleSize=14;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="글꼴", meta=(DisplayName="항목과 이름 크기",ClampMin="9",ClampMax="14")) int32 NameSize=11;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="글꼴", meta=(DisplayName="보조 글자 크기",ClampMin="8",ClampMax="11")) int32 SmallSize=9;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="글꼴", meta=(DisplayName="스탯 글자 크기",ClampMin="9",ClampMax="12")) int32 StatSize=10;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="여백", meta=(DisplayName="스탯 행 높이",ClampMin="16",ClampMax="24")) float StatRowHeight=18;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="여백", meta=(DisplayName="테두리 안쪽 여백",ClampMin="5",ClampMax="12",ToolTip="텍스트와 아이콘이 차지하지 않는 공간입니다.")) float ContentPadding=6;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="아이콘", meta=(DisplayName="소지품 칸 크기",ClampMin="30",ClampMax="40")) float InventorySlotSize=32;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="아이콘", meta=(DisplayName="소지품 이미지 크기",ClampMin="16",ClampMax="28")) float InventoryIconSize=22;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="아이콘", meta=(DisplayName="HUD 스킬 프레임 크기",ClampMin="20",ClampMax="20",ToolTip="좌측 HUD는 20픽셀 프레임과 16픽셀 이미지로 표시합니다. 소지품 이미지 크기와 별개입니다.")) float SkillFrameSize=20;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="설명창", meta=(DisplayName="설명창 너비",ClampMin="240",ClampMax="340")) float TooltipWidth=292;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="설명창", meta=(DisplayName="설명창 안쪽 여백",ClampMin="8",ClampMax="16")) float TooltipPadding=12;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="설명 문장", meta=(DisplayName="강조 글자색 목록")) TMap<FName,FLinearColor> DescriptionColors;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="설명 문장", meta=(DisplayName="문장 안 아이콘 목록")) TMap<FName,FARRunInlineIcon> DescriptionIcons;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="설명 문장", meta=(DisplayName="용어 목록",ToolTip="설명에 <용어 id=\"화상\"/>로 씁니다. 키가 id입니다. 아이콘은 '문장 안 아이콘 목록'의 '용어.<id>' 키에서 찾고, 없으면 색 이름만 보입니다. 인벤토리 상세 끝에 쓰인 용어의 뜻 줄이 자동으로 붙습니다. 등록하지 않은 id는 글자 그대로 보입니다.")) TMap<FName,FARRunDescriptionTerm> DescriptionTerms;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="스탯 표시", meta=(DisplayName="스탯 기능 설명")) TMap<EARStatType,FARRunStatDescription> StatDescriptions;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="이미지", meta=(DisplayName="이미지 목록", ToolTip="제작 묶음 catalog.json의 ID입니다. 이미지 교체는 이 에셋에서 합니다.")) TMap<FName,TObjectPtr<UTexture2D>> Images;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="이미지", meta=(DisplayName="부품별 9분할 여백")) TMap<FName,FMargin> SliceMargins;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="플레이어 미리보기", meta=(DisplayName="현재 플레이어 대기 아틀라스")) TObjectPtr<UTexture2D> PlayerIdleAtlas;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="플레이어 미리보기", meta=(DisplayName="방향별 프레임 수", ClampMin="1")) int32 PlayerIdleFrameCount=1;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="플레이어 미리보기", meta=(DisplayName="대기 초당 프레임", ClampMin="1")) float PlayerIdleFPS=12;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="색상", meta=(DisplayName="보조 글자색")) FLinearColor DimColor=FLinearColor(FColor(160,166,169));
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="스탯 표시", meta=(DisplayName="스탯 한국어 이름")) TMap<EARStatType,FText> StatNames;
 UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="스탯 표시", meta=(DisplayName="16픽셀 능력치 아이콘")) TMap<EARStatType,TObjectPtr<UTexture2D>> StatIcons;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="색상", meta=(DisplayName="기본 글자색")) FLinearColor TextColor=FLinearColor(0.86f,0.83f,0.72f,1);
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="색상", meta=(DisplayName="강조 글자색")) FLinearColor AccentColor=FLinearColor(0.91f,0.71f,0.37f,1);
	UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="커서",meta=(DisplayName="맞춤 도트 커서 사용")) bool bUsePixelCursors=false;
	UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="커서",meta=(DisplayName="전투·이동 커서")) FARRunCursorStyle AimCursor;
	UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="커서",meta=(DisplayName="인벤토리·NPC·보상 커서")) FARRunCursorStyle MenuCursor;
	UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="지도 범례",meta=(DisplayName="지도 범례",ToolTip="M 전체 지도의 범례입니다. 순서대로 표시하며 추가·삭제·순서 변경할 수 있습니다. 비우면 범례 판을 숨깁니다.")) TArray<FARRunMapLegendEntry> MapLegend;
	FSlateBrush Brush(FName Key, bool bSlice=false) const;
	FSlateFontInfo TextFont(int32 Size=0) const;
};
