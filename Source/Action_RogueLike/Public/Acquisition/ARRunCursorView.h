#pragma once
#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "ARRunCursorView.generated.h"
UCLASS(Blueprintable, meta=(DisplayName="도트 커서 디자인"))
class ACTION_ROGUELIKE_API UARRunCursorView : public UUserWidget
{
 GENERATED_BODY()
public:
 UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="클릭 연출",meta=(DisplayName="기본 눌림 연출 사용")) bool bUseDefaultClick=true;
 UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="클릭 연출",meta=(DisplayName="눌림 크기",ClampMin="0",ClampMax="0.5")) float PressDepth=.12f;
 UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="클릭 연출",meta=(DisplayName="복귀 반동",ClampMin="0",ClampMax="0.2")) float Rebound=.0275f;
 UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="클릭 연출",meta=(DisplayName="눌림 색 변화")) FLinearColor PressTint=FLinearColor(.5f,.36f,.18f,0);
 void ApplyClick(float Phase);
 UFUNCTION(BlueprintImplementableEvent,Category="클릭 연출",meta=(DisplayName="클릭 표시 갱신")) void ClickVisualChanged(float Progress,bool bPressed);
};
