#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "Engine/DeveloperSettings.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/PlayerController.h"
#include "ARMenuRoutes.generated.h"

class UFont;
class UPaperFlipbook;
class USoundBase;
class UTexture2D;

UCLASS(BlueprintType)
class UARMenuRoutes : public UDataAsset
{
	GENERATED_BODY()

public:
	UPROPERTY(EditAnywhere, Category="레벨", meta=(DisplayName="메인메뉴 레벨"))
	TSoftObjectPtr<UWorld> MainMenuMap;
	UPROPERTY(EditAnywhere, Category="레벨", meta=(DisplayName="플레이 레벨"))
	TSoftObjectPtr<UWorld> PlayMap;
	UPROPERTY(EditAnywhere, Category="레벨", meta=(DisplayName="데모 플레이 레벨"))
	TSoftObjectPtr<UWorld> DemoMap;

	UPROPERTY(EditAnywhere, Category="음악", meta=(DisplayName="메인메뉴 OST"))
	TSoftObjectPtr<USoundBase> MainMenuOST;
	UPROPERTY(EditAnywhere, Category="음악", meta=(DisplayName="사망곡"))
	TObjectPtr<USoundBase> DeathMusic;

	UPROPERTY(EditAnywhere, Category="화면") FText Title = NSLOCTEXT("ARMenu", "DefaultTitle", "Action Roguelike");
	UPROPERTY(EditAnywhere, Category="화면") TObjectPtr<UTexture2D> TitleBackground;
	UPROPERTY(EditAnywhere, Category="화면") TObjectPtr<UTexture2D> TitleTorchStrip;
	UPROPERTY(EditAnywhere, Category="화면") TObjectPtr<UPaperFlipbook> TitleIdle;
	UPROPERTY(EditAnywhere, Category="화면") TObjectPtr<UTexture2D> TitleIdleStrip;
	UPROPERTY(EditAnywhere, Category="화면") TObjectPtr<UPaperFlipbook> DeathFlipbook;
	UPROPERTY(EditAnywhere, Category="화면") TObjectPtr<UTexture2D> DeathDivider;
	UPROPERTY(EditAnywhere, Category="화면") TObjectPtr<UFont> Font;
	UPROPERTY(EditAnywhere, Category="화면") TObjectPtr<UTexture2D> PanelTexture;
	UPROPERTY(EditAnywhere, Category="화면") TObjectPtr<UTexture2D> ButtonTexture;
	UPROPERTY(EditAnywhere, Category="화면") TObjectPtr<UTexture2D> ButtonHovered;
	UPROPERTY(EditAnywhere, Category="화면") TObjectPtr<UTexture2D> ButtonPressed;
	UPROPERTY(EditAnywhere, Category="화면") TObjectPtr<UTexture2D> TabTexture;
	UPROPERTY(EditAnywhere, Category="화면") TObjectPtr<UTexture2D> TabHovered;
	UPROPERTY(EditAnywhere, Category="화면") TObjectPtr<UTexture2D> TabSelected;
	UPROPERTY(EditAnywhere, Category="화면") TObjectPtr<UTexture2D> SliderTrack;
	UPROPERTY(EditAnywhere, Category="화면") TObjectPtr<UTexture2D> SliderFill;
	UPROPERTY(EditAnywhere, Category="화면") TObjectPtr<UTexture2D> SliderKnob;
	UPROPERTY(EditAnywhere, Category="화면") TObjectPtr<UTexture2D> SelectorArrow;
};

UCLASS(Config=Game, DefaultConfig, meta=(DisplayName="AR 메뉴"))
class UARMenuFlowSettings : public UDeveloperSettings
{
	GENERATED_BODY()

public:
	UPROPERTY(Config, EditAnywhere, Category="메뉴", meta=(DisplayName="레벨 연결 데이터"))
	TSoftObjectPtr<UARMenuRoutes> Routes;
};

UCLASS()
class AARMenuPlayerController : public APlayerController
{
	GENERATED_BODY()

protected:
	virtual ASpectatorPawn* SpawnSpectatorPawn() override;
};

UCLASS()
class AARMenuGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AARMenuGameMode();
	virtual void RestartPlayer(AController* NewPlayer) override;
};
