#pragma once
#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "ARRunDesignerView.generated.h"
class UARRunUIStyle;
class UPanelWidget;
class UImage;
/** Visual templates have no transaction authority. Their saved WidgetTree owns layout. */
UCLASS(Blueprintable, meta=(DisplayName="런 UI 디자인 부품"))
class ACTION_ROGUELIKE_API UARRunDesignerView : public UUserWidget
{
 GENERATED_BODY()
public:
 UFUNCTION(BlueprintImplementableEvent, Category="디자인", meta=(DisplayName="표시 데이터 갱신됨")) void PresentationUpdated();
};
namespace ARRunDesigner
{
 ACTION_ROGUELIKE_API UWidget* Find(UUserWidget* View,FName Name);
 ACTION_ROGUELIKE_API UUserWidget* Create(UUserWidget* Owner,UARRunUIStyle* Style,FName Key);
 ACTION_ROGUELIKE_API void Fill(UPanelWidget* Host,UWidget* Child);
 ACTION_ROGUELIKE_API void Text(UUserWidget* View,FName Name,const FText& Value);
 ACTION_ROGUELIKE_API void Image(UUserWidget* View,FName Name,UTexture2D* Texture);
 ACTION_ROGUELIKE_API void Show(UUserWidget* View,FName Name,bool bShow);
 ACTION_ROGUELIKE_API void LeadingIcon(UUserWidget* View,FName Label,FName Icon);
}
