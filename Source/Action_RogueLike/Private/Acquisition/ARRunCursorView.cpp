#include "Acquisition/ARRunCursorView.h"
#include "Components/Image.h"
void UARRunCursorView::ApplyClick(float Phase)
{
 const float Return=Phase>=.32f?FMath::Clamp((Phase-.32f)/.68f,0.f,1.f):0.f;
 const float Press=Phase<0?0:Phase<.32f?1:FMath::Max(0.f,1-Return*2.5f),Shine=Phase>=.32f?FMath::Sin(Return*PI):0;
 if(bUseDefaultClick)if(auto* I=Cast<UImage>(GetWidgetFromName(TEXT("CursorImage")))){I->SetRenderScale(FVector2D(1-PressDepth*Press+Rebound*Shine));I->SetColorAndOpacity(FLinearColor(1-PressTint.R*Press+.22f*Shine,1-PressTint.G*Press+.22f*Shine,1-PressTint.B*Press+.18f*Shine,1));}
 if(auto* Glint=GetWidgetFromName(TEXT("Glint")))Glint->SetRenderOpacity(.8f*Shine);
 ClickVisualChanged(Phase,Press>0);
}
