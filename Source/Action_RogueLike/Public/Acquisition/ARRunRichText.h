#pragma once
#include "CoreMinimal.h"
#include "Components/RichTextBlock.h"
#include "Components/RichTextBlockImageDecorator.h"
#include "ARRunRichText.generated.h"
class UARRunUIStyle;

/** Existing plain FText remains valid. Styles and inline images are presentation data only. */
UCLASS()
class ACTION_ROGUELIKE_API UARRunRichText : public URichTextBlock
{
	GENERATED_BODY()
public:
	void Configure(UARRunUIStyle* Style,const FText& Value,int32 FontSize=0);
	UDataTable* GetIconTable() const { return IconTable; }
	static FString Plain(const FString& Text,const UARRunUIStyle* Style);
	static FString Markup(const FString& Text,const UARRunUIStyle* Style);
private:
	UPROPERTY(Transient) TObjectPtr<UARRunUIStyle> Theme;
	UPROPERTY(Transient) TObjectPtr<UDataTable> StyleTable;
	UPROPERTY(Transient) TObjectPtr<UDataTable> IconTable;
};
UCLASS()
class ACTION_ROGUELIKE_API UARRunInlineImageDecorator : public URichTextBlockImageDecorator
{
	GENERATED_BODY()
public:
	virtual TSharedPtr<ITextDecorator> CreateDecorator(URichTextBlock* Owner) override;
};
