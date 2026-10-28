#include "Map/ARMapGenerationTask.h"
#include "Async/Async.h"

void UARMapGenerationTask::Start(FGuid Id, FARMapGenerationInput Input, FARMapGenerationCompleted Completed)
{
	Cancel();
	Token = MakeShared<std::atomic_bool, ESPMode::ThreadSafe>(false);
	const auto Cancellation = Token;
	TWeakObjectPtr<UARMapGenerationTask> WeakThis(this);
	Async(EAsyncExecution::ThreadPool, [WeakThis, Cancellation, Id, Input = MoveTemp(Input), Completed]() mutable
	{
		FARMapLayoutResult Result = FARMapLayoutGenerator::Generate(Input,Cancellation.Get());
		AsyncTask(ENamedThreads::GameThread,[WeakThis,Cancellation,Id,Result = MoveTemp(Result),Completed]() mutable
		{
			if (WeakThis.IsValid() && !Cancellation->load()) Completed.ExecuteIfBound(Id,MoveTemp(Result));
		});
	});
}
void UARMapGenerationTask::Cancel() { if (Token) Token->store(true); }
void UARMapGenerationTask::BeginDestroy() { Cancel(); Super::BeginDestroy(); }
