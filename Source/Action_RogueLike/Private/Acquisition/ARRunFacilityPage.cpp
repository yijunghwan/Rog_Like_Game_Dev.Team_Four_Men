#include "Relics/ARRelicPresentation.h"
#include "Acquisition/ARRunDesignerView.h"
#include "Acquisition/ARRunUIWidget.h"
#include "Acquisition/ARRunUIComponent.h"
#include "Acquisition/ARFacilityServiceComponent.h"
#include "Acquisition/ARAcquisitionComponent.h"
#include "Acquisition/ARRunRichText.h"
#include "Acquisition/ARRunTooltip.h"
#include "ARRunUIPrimitives.h"
#include "Components/Button.h"
#include "Components/VerticalBox.h"
#include "Components/Image.h"
#include "Engine/Font.h"
#include "Internationalization/BreakIterator.h"
#include "Framework/Application/SlateApplication.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Foundation/Components/ARUIManagerComponent.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Map/MapFacilityPresentation.h"

void UARRunUIWidget::CloseFacilityTooltip() const
{
    if (Facility && FSlateApplication::IsInitialized()) FSlateApplication::Get().CloseToolTip();
}

bool UARRunUIWidget::ShowFacilityIntro()
{
    using namespace ARRunPixelUI;
    auto* Screen=Cast<UCanvasPanel>(GetWidgetFromName(TEXT("ScreenCanvas")));
    if (!Screen || !Style) return false;
    FacilityIntroLines.Reset();
    const FText Intro=Facility->GetIntroLine();
    if (!Intro.IsEmpty()) Intro.ToString().ParseIntoArrayLines(FacilityIntroLines);
    else if (!Facility->GetLine().IsEmpty()) FacilityIntroLines.Add(Facility->GetLine().ToString());
    if (FacilityIntroLines.IsEmpty()) return false;

    const auto Kind=Facility->GetKind();
    const bool Shop=Kind==EARFacilityType::Shop, Evolution=Kind==EARFacilityType::Evolution;
    const FName PortraitKey=Shop?TEXT("npc.dialogue.shop"):Evolution?TEXT("npc.dialogue.evolution"):TEXT("npc.dialogue.shrine");
    auto* Portrait=Style->Images.FindRef(PortraitKey).Get();
    auto* Bubble=Style->Images.FindRef(TEXT("npc.dialogue.box")).Get();
    auto* Arrow=Style->Images.FindRef(TEXT("npc.dialogue.arrow")).Get();
    if (!Portrait || Portrait->GetSizeX()<=0 || Portrait->GetSizeY()<=0 || !Bubble || !Arrow) return false;

    if (!UsesDesigner())
    {
        for (const auto* Name:{TEXT("InventoryPage"),TEXT("RewardPage"),TEXT("PageTitle"),TEXT("MoneyValue"),
                              TEXT("FooterMessage"),TEXT("CloseButton"),TEXT("InventoryButton"),TEXT("ConfirmPanel")})
        {
            if (auto* Widget=GetWidgetFromName(Name)) Widget->SetVisibility(ESlateVisibility::Collapsed);
        }
    }

    FacilityIntroPage=Canvas(WidgetTree,TEXT("FacilityIntroPage"));
    Place(Screen,FacilityIntroPage,{0,0},{640,360});
    const FVector2D Native(Portrait->GetSizeX(),Portrait->GetSizeY());
    const FVector2D Draw=Native*FMath::Min(216.0/Native.X,218.0/Native.Y);
    Picture(WidgetTree,FacilityIntroPage,{6+(216-Draw.X)*.5,360-Draw.Y},Draw,Portrait,TEXT("FacilityIntroPortrait"),false);

    const FVector2D BubbleAt(191,251);
    const FVector2D BubbleSize(Bubble->GetSizeX()*2, Bubble->GetSizeY()*2);
    Picture(WidgetTree,FacilityIntroPage,BubbleAt,BubbleSize,Bubble,TEXT("FacilityIntroBubble"),false);
    const FText Speaker=Facility->Speaker.IsEmpty()?FText::FromString(Shop?TEXT("여우 상인"):Evolution?TEXT("호수의 여인"):TEXT("성소의 사슴")):Facility->Speaker;
    auto* Name=Label(WidgetTree,Style,FacilityIntroPage,BubbleAt+FVector2D(36,-23),{330,22},
        Speaker,16,ETextJustify::Left,TEXT("FacilityIntroSpeaker"));
    Name->SetColorAndOpacity(FLinearColor::FromSRGBColor(FColor(250,244,233)));
    Name->SetShadowColorAndOpacity(FLinearColor::FromSRGBColor(FColor(42,29,25)));
    Name->SetShadowOffset({1,1});

    auto* Scroll=WidgetTree->ConstructWidget<UScrollBox>();
    ScrollStyle(Scroll,Style);
    Place(FacilityIntroPage,Scroll,BubbleAt+FVector2D(60,20),{300,49});
    FacilityIntroIndex=0;
    auto* Line=Rich(Scroll,FText::FromString(FacilityIntroLines[0]),13);
    FacilityIntroText=Line;
    if (Style->FacilityDialogueFont)
    {
        FSlateFontInfo NameFont(Style->FacilityDialogueFont.Get(),12.0f);
        NameFont.OutlineSettings.OutlineSize=1;
        NameFont.OutlineSettings.OutlineColor=FLinearColor::FromSRGBColor(FColor(42,29,25));
        Name->SetFont(NameFont);
        Name->SetShadowOffset(FVector2D::ZeroVector);
        Line->SetDefaultFont(FSlateFontInfo(Style->FacilityDialogueFont.Get(),9.75f));
    }
    Line->SetDefaultColorAndOpacity(FLinearColor::FromSRGBColor(FColor(65,39,23)));
    Line->SetWrapTextAt(288);

    const FVector2D ArrowSize(Arrow->GetSizeX()*2, Arrow->GetSizeY()*2);
    const FVector2D ArrowAt=BubbleAt+FVector2D(BubbleSize.X*.5+12-ArrowSize.X*.5,BubbleSize.Y-12);
    Picture(WidgetTree,FacilityIntroPage,ArrowAt,ArrowSize,Arrow,TEXT("FacilityIntroArrow"),false);
    FacilityIntroClick=ActionAt(FacilityIntroPage,{0,0},{640,360},FText::GetEmpty(),EARRunUIAction::FacilityContinue,{},0,true,false);
    if (auto* Overlay=Cast<UOverlay>(WidgetTree->RootWidget))
    {
        FacilityIntroClick->RemoveFromParent();
        auto* ClickSlot=Overlay->AddChildToOverlay(FacilityIntroClick);
        ClickSlot->SetHorizontalAlignment(HAlign_Fill);
        ClickSlot->SetVerticalAlignment(VAlign_Fill);
    }
    StartFacilityReveal(Line);
    return true;
}

void UARRunUIWidget::ContinueFacilityIntro()
{
    if (FacilityRevealText.Get()==FacilityIntroText.Get() && FacilityIntroText)
    {
        CompleteFacilityReveal();
        return;
    }
    if (FacilityIntroLines.IsValidIndex(++FacilityIntroIndex))
    {
        FacilityIntroText->Configure(Style,FText::FromString(FacilityIntroLines[FacilityIntroIndex]),13,Connection->Player());
        if (Style->FacilityDialogueFont)
            FacilityIntroText->SetDefaultFont(FSlateFontInfo(Style->FacilityDialogueFont.Get(),9.75f));
        FacilityIntroText->SetDefaultColorAndOpacity(FLinearColor::FromSRGBColor(FColor(65,39,23)));
        if (auto* Scroll=Cast<UScrollBox>(FacilityIntroText->GetParent())) Scroll->ScrollToStart();
        StartFacilityReveal(FacilityIntroText);
        return;
    }
    FacilityIntroPage->RemoveFromParent();
    FacilityIntroClick->RemoveFromParent();
    FacilityIntroPage=nullptr;
    FacilityIntroClick=nullptr;
    FacilityIntroText=nullptr;
    FacilityIntroLines.Reset();
    bFacilityIntroFinished=true;
    Refresh();
    SetKeyboardFocus();
}

void UARRunUIWidget::StartFacilityReveal(UARRunRichText* Text)
{
    FacilityRevealText.Reset();
    FacilityRevealSteps.Reset();
    FacilityRevealFullText=Text->GetText();
    const FString Markup=FacilityRevealFullText.ToString();
    if (Markup.IsEmpty()) return;

    auto Characters=FBreakIterator::CreateCharacterBoundaryIterator();
    Characters->SetStringRef(Markup);
    int32 OpenStyles=0;
    for (int32 At=0; At<Markup.Len();)
    {
        // Rich-text tags occupy no letter slots. An inline image occupies one slot.
        const int32 TagEnd=Markup[At]=='<'?Markup.Find(TEXT(">"),ESearchCase::CaseSensitive,ESearchDir::FromStart,At+1):INDEX_NONE;
        if (TagEnd>At+1 && (Markup[At+1]=='/' || Markup[TagEnd-1]!='/'))
        {
            OpenStyles=Markup[At+1]=='/'?FMath::Max(0,OpenStyles-1):OpenStyles+1;
            At=TagEnd+1;
            continue;
        }
        int32 Next=TagEnd!=INDEX_NONE?TagEnd+1:Characters->MoveToCandidateAfter(At);
        if (Markup[At]=='&')
            for (const TCHAR* Entity:{TEXT("&amp;"),TEXT("&lt;"),TEXT("&gt;"),TEXT("&quot;")})
            {
                const int32 Len=FCString::Strlen(Entity);
                if (FCString::Strncmp(*Markup+At,Entity,Len)==0) { Next=At+Len; break; }
            }
        At=Next>At?Next:At+1;
        FString Step=Markup.Left(At);
        for (int32 I=0; I<OpenStyles; ++I) Step+=TEXT("</>");
        FacilityRevealSteps.Add(MoveTemp(Step));
    }
    if (FacilityRevealSteps.IsEmpty()) return;
    FacilityRevealText=Text;
    FacilityRevealElapsed=0;
    FacilityRevealCount=0;
    Text->SetText(FText::GetEmpty());
}

void UARRunUIWidget::TickFacilityReveal(float DeltaTime)
{
    auto* Text=FacilityRevealText.Get();
    if (!Text) return;
    constexpr float LettersPerSecond=30.f;
    FacilityRevealElapsed+=DeltaTime;
    const int32 Count=FMath::Min(FMath::FloorToInt(FacilityRevealElapsed*LettersPerSecond),FacilityRevealSteps.Num());
    if (Count<=FacilityRevealCount) return;
    FacilityRevealCount=Count;
    if (Count==FacilityRevealSteps.Num()) CompleteFacilityReveal();
    else Text->SetText(FText::FromString(FacilityRevealSteps[Count-1]));
}

void UARRunUIWidget::CompleteFacilityReveal()
{
    if (auto* Text=FacilityRevealText.Get()) Text->SetText(FacilityRevealFullText);
    FacilityRevealText.Reset();
    FacilityRevealSteps.Reset();
}

void UARRunUIWidget::RefreshFacility()
{
    using namespace ARRunPixelUI;
    if (!Facility || !Connection || !Connection->Player()) return;
    auto* P=Connection->Player(); const auto S=Facility->GetRecord(); const auto Kind=Facility->GetKind();
    auto* Page=Cast<UCanvasPanel>(GetWidgetFromName(TEXT("FacilityPage")));
    if (!Page) { Page=Canvas(WidgetTree,TEXT("FacilityPage")); Place(CastChecked<UCanvasPanel>(GetWidgetFromName(TEXT("ScreenCanvas"))),Page,{0,0},{640,360}); }
    CloseFacilityTooltip();
    ResetFacilityView();
    Page->ClearChildren(); Page->SetVisibility(ESlateVisibility::Visible); FacilityCandidates.Reset();
    FacilityViewKey=FacilityStructureKey();
    auto Keep=[&](FName Key,auto* Widget) { FacilityValues.Add(Key,Widget); return Widget; };
    const int32 Small=Style?Style->SmallSize:9,NameSize=Style?Style->NameSize:11,TitleSize=Style?Style->TitleSize:14;
    const bool Shop=Kind==EARFacilityType::Shop, Evolution=Kind==EARFacilityType::Evolution;
    const FName FrameKey=Shop?TEXT("npc.frame.shop"):Evolution?TEXT("npc.frame.evolution"):TEXT("npc.frame.shrine");
    Frame(WidgetTree,Style,Page,Shop?FVector2D(20,25):FVector2D(42,28),Shop?FVector2D(600,310):FVector2D(556,316),FrameKey,TEXT("FacilityOuterFrame"));
    // Use each approved decoration's native proportions, including the shrine antlers.
    if (Style) if (auto* Header=Style->Images.Find(Shop?TEXT("npc.header.shop"):Evolution?TEXT("npc.header.evolution"):TEXT("npc.header.shrine")))
        Picture(WidgetTree,Page,Shop?FVector2D(37,14):Evolution?FVector2D(163,10):FVector2D(160,0),Shop?FVector2D(248,39):Evolution?FVector2D(313,50):FVector2D(321,61),*Header,TEXT("FacilityHeader"),false);
    FText Title=Facility->Title;
    if (Title.IsEmpty()) Title=FText::FromString(Shop?TEXT("여우의 잡화점"):Evolution?TEXT("호수의 진화"):TEXT("고요한 성소"));
    Label(WidgetTree,Style,Page,Shop?FVector2D(62,23):Evolution?FVector2D(194,19):FVector2D(195,28),Shop?FVector2D(203,23):FVector2D(250,23),Title,TitleSize,ETextJustify::Center,NAME_None,true);
    Keep(TEXT("Money"),Label(WidgetTree,Style,Page,Shop?FVector2D(426,35):FVector2D(442,51),{132,18},FText::FromString(FString::Printf(TEXT("보유 골드 %s"),*FText::AsNumber(FMath::FloorToInt64(P->GetAcquisitionComponent()->GetMoney())).ToString())),Small,ETextJustify::Right,TEXT("FacilityMoney"),true));
    if (!Shop) ActionAt(Page,{63,49},{108,18},FText::FromString(TEXT("I · 인벤토리")),EARRunUIAction::Inventory,{},0,true,false);
    auto Detail=[&](UCanvasPanel* C,FVector2D At,FVector2D Size,const FText& Copy)
    {
        auto* Scroll=WidgetTree->ConstructWidget<UScrollBox>(); ScrollStyle(Scroll,Style); Place(C,Scroll,At,Size);
        auto* R=Rich(Scroll,Copy); R->SetWrapTextAt(Size.X-12);
        return R;
    };
    auto Tile=[&](UCanvasPanel* C,FVector2D At,FVector2D Size,const FText& Copy,EARRunUIAction Action,FGuid Id,int32 Revision,bool Selected=false)
    {
        auto* B=ActionAt(C,At,Size,Copy,Action,Id,Revision);
        if (Style) { FButtonStyle T; T.SetNormal(Style->Brush(Selected?TEXT("panel.tooltip"):TEXT("panel.main"),true)); T.SetHovered(Style->Brush(TEXT("slot.selected"),true)); T.SetPressed(Style->Brush(TEXT("slot.selected"),true)); T.SetNormalPadding(FMargin(0)); T.SetPressedPadding(FMargin(0)); B->SetStyle(T); }
        return B;
    };
    auto OwnedSlot=[&](UCanvasPanel* C,FVector2D At,const FARLoadoutItemSnapshot* Item,FName Name=NAME_None)
    {
        if (Item && Item->Definition)
        {
            auto* B=Tile(C,At,{32,32},Item->Definition->DisplayName,EARRunUIAction::FacilityOwnedItem,Item->InstanceId,0);
            auto* IconCanvas=Canvas(WidgetTree); B->SetContent(IconCanvas);
            Picture(WidgetTree,IconCanvas,{0.5,0},{24,24},Item->Definition->Icon.LoadSynchronous());
            UARRunTooltip::Attach(B,Style,FText::FromString(Item->Definition->DisplayName.ToString()+TEXT("\n")+Item->Definition->ShortDescription.ToString()+TEXT("\n좌클릭 · 상세 보기")));
        }
        else Frame(WidgetTree,Style,C,At,{32,32},TEXT("slot.normal"),Name);
    };
    // A transaction result must be readable instead of being hidden behind the default greeting.
    Frame(WidgetTree,Style,Page,Shop?FVector2D(33,281):FVector2D(64,296),Shop?FVector2D(410,46):FVector2D(518,41));
    UTexture2D* Portrait=Facility->Portrait.LoadSynchronous();
    if (!Portrait && Style) if (auto* Image=Style->Images.Find(Shop?TEXT("npc.portrait.shop"):Evolution?TEXT("npc.portrait.evolution"):TEXT("npc.portrait.shrine"))) Portrait=*Image;
    Picture(WidgetTree,Page,Shop?FVector2D(40,274):Evolution?FVector2D(68,285):FVector2D(66,274),Shop?FVector2D(52,52):Evolution?FVector2D(82,50):FVector2D(64,64),Portrait,TEXT("FacilityPortrait"));
    const FText Speaker=Facility->Speaker.IsEmpty()?FText::FromString(Shop?TEXT("여우 상인"):Evolution?TEXT("호수의 요정"):TEXT("성소의 수호자")):Facility->Speaker;
    Label(WidgetTree,Style,Page,Shop?FVector2D(104,285):Evolution?FVector2D(157,299):FVector2D(140,299),Shop?FVector2D(327,14):FVector2D(351,14),Speaker,NameSize,ETextJustify::Left,NAME_None,true);
    const auto LastResult=Facility->GetLastResult();
    const bool ShowFailure=!Message.IsEmpty() && (!LastResult.IsSuccess() || !LastResult.Message.EqualTo(Message));
    const FText Copy=ShowFailure?Message:Facility->GetLine().IsEmpty()?Message:Facility->GetLine();
    Keep(TEXT("Dialogue"),Detail(Page,Shop?FVector2D(104,302):Evolution?FVector2D(157,316):FVector2D(140,316),Shop?FVector2D(327,20):Evolution?FVector2D(331,17):FVector2D(348,17),Copy));
    ActionAt(Page,Shop?FVector2D(458,308):FVector2D(501,313),Shop?FVector2D(148,20):FVector2D(73,20),FText::FromString(TEXT("나가기 · Esc")),EARRunUIAction::Close);
    const auto Items=P->GetLoadoutComponent()->GetLoadoutInventory();
    if (bRemoving)
    {
        Frame(WidgetTree,Style,Page,{64,82},{512,202});
        Label(WidgetTree,Style,Page,{76,90},{488,20},FText::FromString(TEXT("내려놓을 패시브 유물을 선택하세요")),NameSize,ETextJustify::Center,NAME_None,true);
        auto* Scroll=WidgetTree->ConstructWidget<UScrollBox>(); ScrollStyle(Scroll,Style); Place(Page,Scroll,{78,117},{484,107});
        auto* List=WidgetTree->ConstructWidget<UVerticalBox>(); Scroll->AddChild(List);
        TArray<FARLoadoutItemSnapshot> Passives=Items.FilterByPredicate([](const auto& I){return I.Kind==EARLoadoutItemKind::PassiveRelic && I.Definition;});
        for (int32 I=0;I<Passives.Num();I+=3)
        {
            auto* Row=Canvas(WidgetTree); auto* Box=WidgetTree->ConstructWidget<USizeBox>(); Box->SetHeightOverride(51); Box->SetContent(Row); List->AddChild(Box);
            for (int32 J=0;J<3 && I+J<Passives.Num();++J)
            {
                const auto& Item=Passives[I+J]; const auto Selected=RemovalTarget==Item.InstanceId;
                auto* B=Keep(FName(*(TEXT("PassiveButton_")+Item.InstanceId.ToString())),Tile(Row,{J*157.f,0},{150,46},Item.Definition->DisplayName,EARRunUIAction::FacilitySelectPassive,Item.InstanceId,0,Selected));
                auto* Cell=Canvas(WidgetTree); B->SetContent(Cell); Cell->SetClipping(EWidgetClipping::ClipToBoundsAlways);
                Picture(WidgetTree,Cell,{5,8},{28,28},Item.Definition->Icon.LoadSynchronous());
                auto* L=Label(WidgetTree,Style,Cell,{39,9},{103,31},Item.Definition->DisplayName,Small); L->SetAutoWrapText(true);
                UARRunTooltip::Attach(B,Style,Item.Definition->GetCombinedDescription());
            }
        }
        Keep(TEXT("RemovalCopy"),Label(WidgetTree,Style,Page,{80,230},{480,18},FText::GetEmpty(),Small,ETextJustify::Center));
        Keep(TEXT("RemovalConfirm"),ActionAt(Page,{201,253},{238,23},FText::FromString(TEXT("이 유물 제거 · 결제 확정")),EARRunUIAction::FacilityConfirmPassive));
        Keep(TEXT("RemovalHint"),Label(WidgetTree,Style,Page,{80,240},{480,30},FText::FromString(TEXT("최종 확정 전에는 비용과 이용 횟수가 소모되지 않습니다")),Small,ETextJustify::Center));
        return;
    }
    if (Shop)
    {
        Frame(WidgetTree,Style,Page,{33,65},{251,205}); Frame(WidgetTree,Style,Page,{299,65},{144,205}); Frame(WidgetTree,Style,Page,{457,65},{150,205});
        Label(WidgetTree,Style,Page,{43,71},{230,18},FText::FromString(TEXT("진열 상품")),NameSize,ETextJustify::Center);
        Label(WidgetTree,Style,Page,{307,71},{128,18},FText::FromString(TEXT("보유 장비")),NameSize,ETextJustify::Center);
        Label(WidgetTree,Style,Page,{465,71},{134,18},FText::FromString(TEXT("상품 정보")),NameSize,ETextJustify::Center);
        auto* Scroll=WidgetTree->ConstructWidget<UScrollBox>(); ScrollStyle(Scroll,Style); Place(Page,Scroll,{40,91},{236,172});
        auto* List=WidgetTree->ConstructWidget<UVerticalBox>(); Scroll->AddChild(List);
        if (S.Offers.IsEmpty()) Label(WidgetTree,Style,Page,{49,125},{212,65},FText::FromString(TEXT("진열 상품이 없습니다.\nNPC의 상품 그룹을 설정해 주세요.")),Small,ETextJustify::Center);
        if (!S.Offers.ContainsByPredicate([&](const auto& O){return O.Id==SelectedOffer;})) SelectedOffer=S.Offers.IsEmpty()?FGuid():S.Offers[0].Id;
        for (int32 I=0;I<S.Offers.Num();I+=2)
        {
            auto* Row=Canvas(WidgetTree); auto* Box=WidgetTree->ConstructWidget<USizeBox>(); Box->SetHeightOverride(57); Box->SetContent(Row); List->AddChild(Box);
            for (int32 J=0;J<2 && I+J<S.Offers.Num();++J)
            {
                const auto& O=S.Offers[I+J]; const auto* G=Facility->Settings.Groups.FindByPredicate([&](const auto& V){return V.Id==O.GroupId;}); if (!G) continue;
                const FText Name=O.Reward.Relic?O.Reward.Relic->DisplayName:G->Name;
                auto* B=Tile(Row,{J*116.f,0},{110,51},Name,EARRunUIAction::FacilitySelect,O.Id,O.Revision,O.Id==SelectedOffer);
                Keep(FName(*(TEXT("OfferButton_")+O.Id.ToString())),B);
                auto* Content=Keep(FName(*(TEXT("OfferContent_")+O.Id.ToString())),Canvas(WidgetTree)); B->SetContent(Content); Content->SetClipping(EWidgetClipping::ClipToBoundsAlways);
                Keep(FName(*(TEXT("OfferIcon_")+O.Id.ToString())),Picture(WidgetTree,Content,{4,9},{28,28},O.Reward.Relic?O.Reward.Relic->Icon.LoadSynchronous():G->Icon.LoadSynchronous()));
                auto* L=Keep(FName(*(TEXT("OfferName_")+O.Id.ToString())),Label(WidgetTree,Style,Content,{36,3},{68,27},O.bEmpty?FText::FromString(TEXT("빈 칸")):Name,Small,ETextJustify::Center)); L->SetAutoWrapText(true);
                Keep(FName(*(TEXT("OfferPrice_")+O.Id.ToString())),Label(WidgetTree,Style,Content,{36,33},{68,14},FText::FromString(O.bSold?TEXT("품절"):O.bEmpty?TEXT("후보 없음"):FString::Printf(TEXT("%d 골드"),O.Price)),Small,ETextJustify::Center,NAME_None,true));
                if (O.bSold || O.bEmpty) Content->SetRenderOpacity(.45f);
                UARRunTooltip::Attach(B,Style,Name);
            }
        }
        auto* Owned=Canvas(WidgetTree,TEXT("FacilityOwnedEquipment")); Place(Page,Owned,{307,96},{128,163});
        const auto* Weapon=Items.FindByPredicate([](const auto& I){return I.Kind==EARLoadoutItemKind::Weapon;});
        OwnedSlot(Owned,{2,0},Weapon,TEXT("FacilityOwnedWeapon"));
        auto* WeaponName=Label(WidgetTree,Style,Owned,{41,1},{83,29},Weapon && Weapon->Definition?Weapon->Definition->DisplayName:FText::FromString(TEXT("무기 없음")),NameSize,ETextJustify::Left,NAME_None,true); WeaponName->SetAutoWrapText(true);
        Label(WidgetTree,Style,Owned,{41,30},{83,13},FText::FromString(TEXT("장착 무기")),Small);
        Label(WidgetTree,Style,Owned,{2,47},{120,14},FText::FromString(TEXT("액티브 유물")),NameSize);
        const auto Active=Items.FilterByPredicate([](const auto& I){return I.Kind==EARLoadoutItemKind::ActiveRelic;});
        for (int32 I=0;I<2;++I) OwnedSlot(Owned,{17.f+I*48,65},Active.IsValidIndex(I)?&Active[I]:nullptr);
        const FString Capacity=P->GetMaxPassiveRelicCount()<0?TEXT("∞"):FString::FromInt(P->GetMaxPassiveRelicCount());
        Keep(TEXT("Capacity"),Label(WidgetTree,Style,Owned,{2,103},{120,16},FText::FromString(FString::Printf(TEXT("패시브 %d/%s"),P->GetLoadoutComponent()->GetPassiveRelicCount(),*Capacity)),NameSize));
        auto* PassiveScroll=WidgetTree->ConstructWidget<UScrollBox>(UScrollBox::StaticClass(),TEXT("FacilityOwnedPassives")); ScrollStyle(PassiveScroll,Style); Place(Owned,PassiveScroll,{2,121},{122,35});
        auto* PassiveList=WidgetTree->ConstructWidget<UVerticalBox>(); PassiveScroll->AddChild(PassiveList);
        const auto PassiveOrder=Connection->GetPassiveOrder();
        for (int32 I=0;I<PassiveOrder.Num();I+=3)
        {
            auto* Row=Canvas(WidgetTree); auto* Box=WidgetTree->ConstructWidget<USizeBox>(); Box->SetHeightOverride(35); Box->SetContent(Row); PassiveList->AddChild(Box);
            for (int32 J=0;J<3 && I+J<PassiveOrder.Num();++J) OwnedSlot(Row,{J*37.f,0},Items.FindByPredicate([&](const auto& V){return V.InstanceId==PassiveOrder[I+J];}));
        }
        // Keep a full slot visible; allow later floors and larger capacities to scroll.
        ActionAt(Owned,{0,157},{128,15},FText::FromString(TEXT("I · 인벤토리 · 휠 이동")),EARRunUIAction::Inventory,{},0,true,false);
        Keep(TEXT("OfferIcon"),Picture(WidgetTree,Page,{515,94},{32,32},nullptr,TEXT("FacilityOfferIcon")));
        auto* OfferTitle=Keep(TEXT("OfferTitle"),Label(WidgetTree,Style,Page,{465,133},{134,28},FText::GetEmpty(),NameSize,ETextJustify::Center,TEXT("FacilityOfferName"),true));
        OfferTitle->SetAutoWrapText(true);
        Keep(TEXT("OfferType"),Label(WidgetTree,Style,Page,{465,162},{134,14},FText::GetEmpty(),Small,ETextJustify::Center,TEXT("FacilityOfferKind")));
        auto* DescriptionScroll=WidgetTree->ConstructWidget<UScrollBox>(UScrollBox::StaticClass(),TEXT("FacilityOfferDescription"));
        ScrollStyle(DescriptionScroll,Style); Place(Page,DescriptionScroll,{465,180},{134,52}); Keep(TEXT("OfferScroll"),DescriptionScroll);
        auto* Description=WidgetTree->ConstructWidget<UARRunRichText>(UARRunRichText::StaticClass(),TEXT("FacilityOfferCopy"));
        Description->Configure(Style,FText::GetEmpty(),0,P); Description->SetWrapTextAt(122); DescriptionScroll->AddChild(Description); Keep(TEXT("OfferCopy"),Description);
        Keep(TEXT("Buy"),ActionAt(Page,{465,241},{134,22},FText::GetEmpty(),EARRunUIAction::FacilityBuy,{},0,false));
        Keep(TEXT("Reroll"),ActionAt(Page,{458,281},{148,22},FText::FromString(FString::Printf(TEXT("상품 리롤 %d 골드"),Facility->RerollPrice())),EARRunUIAction::FacilityReroll,{},S.Rerolls,!S.Offers.IsEmpty()));
    }
    else if (Evolution)
    {
        Label(WidgetTree,Style,Page,{64,63},{512,17},FText::FromString(TEXT("장착한 무기를 다음 단계로 진화시킵니다")),Small,ETextJustify::Center);
        const auto* W=Items.FindByPredicate([](const auto& I){return I.Kind==EARLoadoutItemKind::Weapon;});
        const auto Preview=P->GetLoadoutComponent()->GetWeaponEvolutionPreview();
        auto Card=[&](FVector2D At,const UARItemDefinition* D,const TCHAR* Caption)
        {
            Frame(WidgetTree,Style,Page,At,{208,164});
            auto* LabelTop=Label(WidgetTree,Style,Page,At+FVector2D(8,6),{192,18},FText::FromString(Caption),NameSize,ETextJustify::Center); LabelTop->SetColorAndOpacity(FLinearColor(FColor(164,203,208)));
            Frame(WidgetTree,Style,Page,At+FVector2D(84,26),{40,40},TEXT("slot.normal"));
            Picture(WidgetTree,Page,At+FVector2D(88,30),{32,32},D?D->Icon.LoadSynchronous():nullptr);
            Label(WidgetTree,Style,Page,At+FVector2D(8,74),{192,22},D?D->DisplayName:FText::FromString(TEXT("없음")),TitleSize,ETextJustify::Center,NAME_None,true);
            if (D) Detail(Page,At+FVector2D(12,105),{184,52},D->GetCombinedDescription().IsEmpty()?D->ShortDescription:D->GetCombinedDescription());
        };
        Card({64,85},W?W->Definition.Get():nullptr,TEXT("현재 무기"));
        UARItemDefinition* Next=Preview.Candidates.IsEmpty()?nullptr:Preview.Candidates[0].LoadSynchronous();
        Card({367,85},Next,TEXT("다음 단계"));
        Label(WidgetTree,Style,Page,{279,149},{80,64},FText::FromString(TEXT("→\n무료\n1회 이용")),NameSize,ETextJustify::Center);
        if (Preview.Candidates.Num()>1)
        {
            auto* Scroll=WidgetTree->ConstructWidget<UScrollBox>(); ScrollStyle(Scroll,Style); Place(Page,Scroll,{225,257},{230,31});
            auto* List=WidgetTree->ConstructWidget<UVerticalBox>(); Scroll->AddChild(List);
            for (int32 I=0;I<Preview.Candidates.Num();++I) if (auto* D=Preview.Candidates[I].LoadSynchronous())
            { const auto Id=FGuid::NewGuid(); FacilityCandidates.Add(Id,D); Keep(FName(*(TEXT("Evolve_")+Id.ToString())),Button(List,D->DisplayName,EARRunUIAction::FacilityEvolve,Id,0,!S.bUsed)); }
        }
        else
        {
            const auto Id=FGuid::NewGuid(); if (Next) FacilityCandidates.Add(Id,Next);
            Keep(TEXT("Evolve"),ActionAt(Page,{225,260},{190,23},FText::FromString(S.bUsed?TEXT("진화 이용 완료"):Next?TEXT("무료로 진화"):TEXT("진화할 무기가 없습니다")),EARRunUIAction::FacilityEvolve,Id,0,!S.bUsed && Next));
        }
    }
    else
    {
        const auto HUD=P->GetUIManagerComponent()->GetHUDSnapshot(); const auto& C=Facility->Settings;
        Frame(WidgetTree,Style,Page,{64,74},{512,33});
        const FText Values[]={FText::FromString(FString::Printf(TEXT("체력 %.0f/%.0f"),HUD.Health.Current,HUD.Health.Maximum)),FText::FromString(FString::Printf(TEXT("마나 %.0f/%.0f"),HUD.Mana.Current,HUD.Mana.Maximum)),FText::FromString(FString::Printf(TEXT("ST %.0f/%.0f"),HUD.Stamina.Current,HUD.Stamina.Maximum))};
        const FColor Colors[]={FColor(216,184,165),FColor(164,203,208),FColor(215,195,145)};
        for (int32 I=0;I<3;++I) Keep(FName(*FString::Printf(TEXT("Resource%d"),I)),Label(WidgetTree,Style,Page,{76.f+I*166,82},{152,18},Values[I],NameSize,ETextJustify::Center))->SetColorAndOpacity(FLinearColor(Colors[I]));
        Frame(WidgetTree,Style,Page,{65,118},{242,147}); Frame(WidgetTree,Style,Page,{333,118},{242,147});
        Label(WidgetTree,Style,Page,{75,129},{222,22},FText::FromString(TEXT("생명의 축복")),TitleSize,ETextJustify::Center,NAME_None,true);
        Label(WidgetTree,Style,Page,{343,129},{222,22},FText::FromString(TEXT("유물 내려놓기")),TitleSize,ETextJustify::Center,NAME_None,true);
        if (Style)
        {
            if (auto* Icon=Style->Images.Find(TEXT("service.heal"))) Picture(WidgetTree,Page,{80,162},{32,32},*Icon);
            if (auto* Icon=Style->Images.Find(TEXT("service.remove"))) Picture(WidgetTree,Page,{347,162},{32,32},*Icon);
        }
        const float Healed=Facility->GetExpectedHealthRecovery();
        const FString Formula=C.HealMode==EARHealthRestoreMode::Fixed?TEXT("고정 체력 회복"):C.HealMode==EARHealthRestoreMode::MaximumPercent?FString::Printf(TEXT("최대 체력의 %.0f%%"),C.HealAmount):FString::Printf(TEXT("잃은 체력의 %.0f%%"),C.HealAmount);
        Keep(TEXT("HealCopy"),Detail(Page,{121,158},{172,58},FText::FromString(FString::Printf(TEXT("체력 %.0f 회복\n%s\n마나·스태미나 완충"),Healed,*Formula))));
        Detail(Page,{388,158},{174,58},FText::FromString(TEXT("패시브 유물1개 제거\n대상을 직접 선택\n빈 슬롯을 확보합니다")));
        const FText HealLabel=FText::FromString(S.bUsed?TEXT("성소 이용 완료"):!Facility->NeedsHealing()?TEXT("회복이 필요하지 않습니다"):FString::Printf(TEXT("회복 · %d 골드"),C.HealPrice));
        Keep(TEXT("Heal"),ActionAt(Page,{78,230},{216,23},HealLabel,EARRunUIAction::FacilityHeal,{},0,!S.bUsed && Facility->NeedsHealing()));
        const FText RemoveLabel=FText::FromString(S.bUsed?TEXT("성소 이용 완료"):P->GetLoadoutComponent()->GetPassiveRelicCount()==0?TEXT("제거할 유물이 없습니다"):FString::Printf(TEXT("대상 선택 · %d 골드"),C.RemovalPrice));
        Keep(TEXT("Remove"),ActionAt(Page,{346,230},{216,23},RemoveLabel,EARRunUIAction::FacilityRemove,{},0,!S.bUsed && P->GetLoadoutComponent()->GetPassiveRelicCount()>0));
        Keep(TEXT("Gift"),ActionAt(Page,{197,270},{245,22},FText::FromString(FString::Printf(TEXT("축복의 선물 · %d 골드 받기"),C.GiftGold)),EARRunUIAction::FacilityGift));
        Keep(TEXT("ShrineHint"),Label(WidgetTree,Style,Page,{64,275},{512,18},FText::FromString(S.bUsed?TEXT("이번 성소의 축복을 이미 받았습니다"):TEXT("회복 또는 제거 중 하나만 이용할 수 있습니다")),Small,ETextJustify::Center));
    }
}
bool UARRunUIWidget::DispatchFacility(EARRunUIAction Action,FGuid Id,int32 Revision)
{
	if (!Facility) return false;
	CloseFacilityTooltip();
	switch(Action)
	{
	case EARRunUIAction::FacilityOwnedItem: ToggleInventory(); SelectedItem=Id; return true;
	case EARRunUIAction::FacilitySelect:
		SelectedOffer=Id; SelectedOfferRevision=Revision; Message=FText::GetEmpty();
		bDirty=true;
		return true;
	case EARRunUIAction::FacilityBuy:
	{
		const auto Record=Facility->GetRecord(); const auto* O=Record.Offers.FindByPredicate([&](const auto& V){return V.Id==Id;});
		const auto* G=O?Facility->Settings.Groups.FindByPredicate([&](const auto& V){return V.Id==O->GroupId;}):nullptr;
		if (G && G->Kind==EARShopProduct::Removal) { SelectedOffer=Id; SelectedOfferRevision=Revision; bRemoving=true; RemovalTarget.Invalidate(); bDirty=true; }
		else
		{
			// RelicRework: remember where the icon is and where the next passive slot will be, before the page rebuilds.
			const UARItemDefinition* Bought=O?O->Reward.Relic.Get():nullptr;
			UWidget* FromIcon=FacilityValues.FindRef(TEXT("OfferIcon")).Get();
			auto* Owned=UsesDesigner()?Cast<UPanelWidget>(ARRunDesigner::Find(DesignerPage,TEXT("OwnedPassiveList"))):nullptr;
			FVector2D ToAbs=FVector2D::ZeroVector,ToSize=FVector2D::ZeroVector;bool bTarget=false;
			if (Owned && Bought && Bought->GetItemKind()==EARLoadoutItemKind::PassiveRelic)
			{
				const FGeometry ListGeometry=Owned->GetCachedGeometry();
				if (UWidget* Last=Owned->GetChildrenCount()>0?Owned->GetChildAt(Owned->GetChildrenCount()-1):nullptr)
				{
					const FGeometry SlotGeometry=Last->GetCachedGeometry();ToSize=SlotGeometry.GetAbsoluteSize();const float Gap=ToSize.X*5.f/32.f;
					ToAbs=SlotGeometry.GetAbsolutePosition()+FVector2D(ToSize.X+Gap,0);
					if (ToAbs.X+ToSize.X>ListGeometry.GetAbsolutePosition().X+ListGeometry.GetAbsoluteSize().X+1.f) ToAbs=FVector2D(ListGeometry.GetAbsolutePosition().X,SlotGeometry.GetAbsolutePosition().Y+ToSize.Y+Gap);
				}
				else { ToAbs=ListGeometry.GetAbsolutePosition();ToSize=FVector2D(ListGeometry.GetAbsoluteSize().Y,ListGeometry.GetAbsoluteSize().Y); }
				bTarget=ToSize.X>1.f;
			}
			const FARAcquisitionResult Result=Facility->Buy(Id,Revision,{});
			ShowResult(Result);
			if (Result.IsSuccess() && bTarget && FromIcon)
				if (auto* Presentation=GetWorld()?GetWorld()->GetSubsystem<UARRelicPresentationSubsystem>():nullptr)
				{
					const FGeometry IconGeometry=FromIcon->GetCachedGeometry();
					Presentation->FlyIcon(Bought->Icon.LoadSynchronous(),IconGeometry.GetAbsolutePosition(),IconGeometry.GetAbsoluteSize(),ToAbs,ToSize);
				}
		}
		return true;
	}
	case EARRunUIAction::FacilityReroll: ShowResult(Facility->Reroll(Revision)); return true;
	case EARRunUIAction::FacilityEvolve:
	{
		if (auto* Candidate=FacilityCandidates.Find(Id)) ShowResult(Facility->Evolve(*Candidate));
		return true;
	}
	case EARRunUIAction::FacilityHeal: ShowResult(Facility->Heal()); return true;
	case EARRunUIAction::FacilityGift: ShowResult(Facility->Gift()); return true;
	case EARRunUIAction::FacilityRemove: bRemoving=true; RemovalTarget.Invalidate(); bDirty=true; return true;
	case EARRunUIAction::FacilitySelectPassive: RemovalTarget=Id; bDirty=true; return true;
	case EARRunUIAction::FacilityConfirmPassive:
		if (RemovalTarget==Id)
		{
			const auto R=Facility->GetKind()==EARFacilityType::Shop?Facility->Buy(SelectedOffer,SelectedOfferRevision,Id):Facility->RemovePassive(Id);
			ShowResult(R); if (R.IsSuccess()) { bRemoving=false; RemovalTarget.Invalidate(); }
		}
		return true;
	default: return false;
	}
}
bool UARRunUIWidget::BackFacility()
{
	CloseFacilityTooltip();
	if (bInventory) { bInventory=false; bDirty=true; return true; }
	if (RemovalTarget.IsValid()) { RemovalTarget.Invalidate(); bDirty=true; return true; }
	if (bRemoving) { bRemoving=false; bDirty=true; return true; }
	return false;
}
