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
 UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="디자인",meta=(DisplayName="Designer 글자 스타일 유지")) bool bPreserveDesignerStyle=false;
	void Configure(UARRunUIStyle* Style,const FText& Value,int32 FontSize=0,AActor* Viewer=nullptr);
	void RefreshConditions(AActor* Viewer=nullptr);
	UDataTable* GetIconTable() const { return IconTable; }
	static FString Plain(const FString& Text,const UARRunUIStyle* Style);
	static FString Markup(const FString& Text,const UARRunUIStyle* Style);
private:
	UPROPERTY(Transient) TObjectPtr<UARRunUIStyle> Theme;
	UPROPERTY(Transient) TObjectPtr<UDataTable> StyleTable;
	UPROPERTY(Transient) TObjectPtr<UDataTable> IconTable;
	UPROPERTY(Transient) FText SourceValue;
	UPROPERTY(Transient) TWeakObjectPtr<AActor> DescriptionViewer;
};
UCLASS()
class ACTION_ROGUELIKE_API UARRunInlineImageDecorator : public URichTextBlockImageDecorator
{
	GENERATED_BODY()
public:
	virtual TSharedPtr<ITextDecorator> CreateDecorator(URichTextBlock* Owner) override;
};
