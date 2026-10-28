#include "Map/ARMapLayoutGenerator.h"
#include "Map/ARMapDefinition.h"

uint64 FARMapRandom::Mix(uint64 Z)
{
	Z = (Z ^ (Z >> 30)) * 0xBF58476D1CE4E5B9ULL;
	Z = (Z ^ (Z >> 27)) * 0x94D049BB133111EBULL;
	return Z ^ (Z >> 31);
}
uint64 FARMapRandom::Next() { State += 0x9E3779B97F4A7C15ULL; return Mix(State); }
double FARMapRandom::Unit() { return (Next() >> 11) * (1.0 / 9007199254740992.0); }
int32 FARMapRandom::Index(int32 Count)
{
	if (Count <= 0) return INDEX_NONE;
	const uint64 Bound = uint64(Count), Threshold = (uint64(0) - Bound) % Bound;
	uint64 Value; do { Value = Next(); } while (Value < Threshold);
	return int32(Value % Bound);
}
int32 FARMapRandom::Weighted(const TArray<double>& Weights)
{
	// Scale first, so a finite collection of large finite weights cannot overflow its sum.
	double Scale = 0;
	for (double W : Weights) if (FMath::IsFinite(W) && W > Scale) Scale = W;
	if (Scale <= 0) return INDEX_NONE;
	double Sum = 0;
	for (double W : Weights) if (FMath::IsFinite(W) && W > 0) Sum += W / Scale;
	double Pick = Unit() * Sum;
	int32 Last = INDEX_NONE;
	for (int32 I = 0; I < Weights.Num(); ++I)
		if (FMath::IsFinite(Weights[I]) && Weights[I] > 0)
		{
			Last = I; Pick -= Weights[I] / Scale;
			if (Pick < 0) return I;
		}
	return Last;
}

namespace
{
const FIntPoint Directions[] = {{0,1}, {0,-1}, {-1,0}, {1,0}};
bool CoordLess(FIntPoint A, FIntPoint B) { return A.X == B.X ? A.Y < B.Y : A.X < B.X; }
bool GoodWeight(double V) { return FMath::IsFinite(V) && V >= 0; }
bool GoodDistance(const FARMapDistanceRule& D) { return D.Minimum >= 0 && (!D.bUseMaximum || D.Maximum >= D.Minimum); }
bool GroupFits(const FARMapGroupInput& G, const FARMapLayoutRoom& R)
{
	const int32 Degree = FMath::CountBits(uint32(R.EntranceMask));
	return G.Distance.Allows(R.Distance) && (G.Connection != EARMapConnectionRule::Leaf || Degree == 1)
		&& (G.Connection != EARMapConnectionRule::NonLeaf || Degree > 1);
}
bool VariantFits(const FARMapVariantInput& V, const FARMapLayoutRoom& R)
{
	return V.Distance.Allows(R.Distance) && (R.EntranceMask & ~V.EntranceMask) == 0;
}
bool Recalculate(FARMapLayoutResult& Result)
{
	TMap<FIntPoint, int32> Lookup;
	for (int32 I = 0; I < Result.Rooms.Num(); ++I)
	{
		auto& R = Result.Rooms[I];
		if (Lookup.Contains(R.Coord)) return false;
		Lookup.Add(R.Coord, I); R.Distance = INDEX_NONE; R.EntranceMask = 0;
	}
	const int32* Start = Lookup.Find(FIntPoint::ZeroValue);
	if (!Start) return false;
	for (const FARMapEdge& Edge : Result.Edges)
	{
		const int32* A = Lookup.Find(Edge.A); const int32* B = Lookup.Find(Edge.B);
		const int32 Mask = FARMapLayoutGenerator::DirectionMask(Edge.B - Edge.A);
		if (!A || !B || Mask == 0) return false;
		if (Result.Rooms[*A].EntranceMask & Mask) return false;
		Result.Rooms[*A].EntranceMask |= Mask;
		Result.Rooms[*B].EntranceMask |= FARMapLayoutGenerator::DirectionMask(Edge.A - Edge.B);
	}
	TArray<int32> Queue = {*Start}; Result.Rooms[*Start].Distance = 0;
	for (int32 Head = 0; Head < Queue.Num(); ++Head)
	{
		const auto Current = Result.Rooms[Queue[Head]];
		for (FIntPoint D : Directions)
			if (Current.EntranceMask & FARMapLayoutGenerator::DirectionMask(D))
			{
				const int32 Other = Lookup.FindChecked(Current.Coord + D);
				if (Result.Rooms[Other].Distance == INDEX_NONE)
				{
					Result.Rooms[Other].Distance = Current.Distance + 1; Queue.Add(Other);
				}
			}
	}
	return Queue.Num() == Result.Rooms.Num();
}

bool Shape(const FARMapGenerationInput& In, FARMapFailure& Failure)
{
	auto Fail = [&](const TCHAR* Text) { Failure = FARMapFailure::Make(TEXT("InputInvalid"), Text); return false; };
	if (In.TotalRooms < 1 || In.TotalRooms > In.Settings.RoomSafetyLimit || In.Settings.RoomSafetyLimit > 4096)
		return Fail(TEXT("전체 방 수가 생성 안전 한도 범위를 벗어났습니다."));
	if (In.Settings.MaxAttempts < 1 || In.Settings.SearchBudget < 1 || In.Settings.AssignmentBudget < 1 ||
		In.Settings.MaxExtraEdges < 0 || !GoodWeight(In.Settings.ExtraConnectionChance) || In.Settings.ExtraConnectionChance > 1)
		return Fail(TEXT("지도 생성 설정의 수치가 올바르지 않습니다."));
	if (!In.Variants.IsValidIndex(In.StartVariant)) return Fail(TEXT("시작방 설정이 없습니다."));
	TSet<FName> Ids;
	for (const auto& V : In.Variants)
	{
		if (V.Id.IsNone() || Ids.Contains(V.Id) || V.MinCount < 1 || V.MaxCount < 0 || !GoodDistance(V.Distance) || V.EntranceMask < 0 || V.EntranceMask > 15)
			return Fail(TEXT("방 변형 ID·수량·거리·출입 방향을 확인하세요."));
		Ids.Add(V.Id);
	}
	Ids.Empty();
	for (const auto& G : In.Groups)
	{
		if (G.Id.IsNone() || Ids.Contains(G.Id) || !GoodWeight(G.Weight) || G.MaxCount < 0 || !GoodDistance(G.Distance) || G.Candidates.IsEmpty())
			return Fail(TEXT("그룹 ID·가중치·수량·거리·방 후보를 확인하세요."));
		Ids.Add(G.Id); TSet<int32> Seen;
		for (const auto& C : G.Candidates)
		{
			if (!In.Variants.IsValidIndex(C.Variant) || Seen.Contains(C.Variant) || !GoodWeight(C.Weight))
				return Fail(TEXT("한 그룹 안의 방 후보가 누락·중복되었거나 가중치가 잘못됐습니다."));
			Seen.Add(C.Variant);
		}
	}
	for (const auto& R : In.Requirements)
	{
		if (!In.Groups.IsValidIndex(R.Group) || R.Count < 1) return Fail(TEXT("필수 배정의 그룹과 수량을 확인하세요."));
		if (R.Variant != INDEX_NONE && !In.Groups[R.Group].Candidates.ContainsByPredicate([&](const auto& C) { return C.Variant == R.Variant && C.Weight > 0; }))
			return Fail(TEXT("필수 지정 방은 해당 그룹의 양수 가중치 후보여야 합니다."));
	}
	return true;
}

struct FWorker
{
	const FARMapGenerationInput& In;
	const std::atomic_bool* Cancel;
	FARMapRandom Topology, Extra, GroupRandom, VariantRandom;
	FARMapLayoutResult Layout;
	TArray<bool> Protected;
	TArray<int32> Exact;
	int32 Steps = 0, AssignSteps = 0;
	FName Reason = TEXT("RequiredPathBlocked");
	FWorker(const FARMapGenerationInput& Input, const std::atomic_bool* Token, uint64 Seed)
		: In(Input), Cancel(Token), Topology(FARMapRandom::Mix(Seed ^ 1)), Extra(FARMapRandom::Mix(Seed ^ 2)),
		GroupRandom(FARMapRandom::Mix(Seed ^ 3)), VariantRandom(FARMapRandom::Mix(Seed ^ 4)) {}
	bool Step(bool Assignment = false)
	{
		if (Cancel && Cancel->load()) { Reason = TEXT("Cancelled"); return false; }
		if (++Steps > In.Settings.SearchBudget || (Assignment && ++AssignSteps > In.Settings.AssignmentBudget))
		{ Reason = TEXT("SearchBudgetExceeded"); return false; }
		return true;
	}
	int32 Find(FIntPoint Coord) const { return Layout.Rooms.IndexOfByPredicate([&](const auto& R) { return R.Coord == Coord; }); }
	void Add(FIntPoint Coord, int32 Parent)
	{
		FARMapLayoutRoom R; R.Coord = Coord;
		if (Parent != INDEX_NONE) R.Distance = Layout.Rooms[Parent].Distance + 1;
		Layout.Rooms.Add(R); Protected.Add(false); Exact.Add(INDEX_NONE);
		if (Parent != INDEX_NONE) { FARMapEdge E; E.A = Layout.Rooms[Parent].Coord; E.B = Coord; Layout.Edges.Add(E); }
	}
	bool Domain(int32 Slot, int32 Group, int32 V = INDEX_NONE) const
	{
		const auto& R = Layout.Rooms[Slot]; const auto& G = In.Groups[Group];
		if (!GroupFits(G, R)) return false;
		return G.Candidates.ContainsByPredicate([&](const auto& C)
		{
			return C.Weight > 0 && (V == INDEX_NONE || V == C.Variant) && VariantFits(In.Variants[C.Variant], R);
		});
	}
	bool RequiredValid() const
	{
		if (!VariantFits(In.Variants[In.StartVariant], Layout.Rooms[0])) return false;
		for (int32 I = 1; I < Layout.Rooms.Num(); ++I)
			if (Layout.Rooms[I].GroupIndex != INDEX_NONE && !Domain(I, Layout.Rooms[I].GroupIndex, Exact[I])) return false;
		return true;
	}
	bool Path(int32 Parent, const FARMapRequirementInput& Req)
	{
		if (!Step() || Layout.Rooms.Num() >= In.TotalRooms) return false;
		TArray<FIntPoint> Dirs; for (FIntPoint D : Directions) Dirs.Add(D); Topology.Shuffle(Dirs);
		for (FIntPoint D : Dirs)
		{
			const FIntPoint Coord = Layout.Rooms[Parent].Coord + D;
			if (Find(Coord) != INDEX_NONE) continue;
			const int32 N = Layout.Rooms.Num(), E = Layout.Edges.Num();
			Add(Coord, Parent); Recalculate(Layout);
			const auto& Group = In.Groups[Req.Group];
			const bool Beyond = Group.Distance.bUseMaximum && Layout.Rooms[N].Distance > Group.Distance.Maximum;
			// Randomize stop versus extending; this avoids always stopping at minimum distance.
			const bool ExtendFirst = Topology.Index(2) == 0;
			auto Extend = [&]() { return !Beyond && RequiredValid() && Path(N, Req); };
			auto Stop = [&]()
			{
				if (Beyond) return false;
				Layout.Rooms[N].GroupIndex = Req.Group; Exact[N] = Req.Variant;
				bool Fits = false;
				if (Group.Connection == EARMapConnectionRule::NonLeaf)
				{
					for (FIntPoint ChildDir : Dirs)
					{
						const FIntPoint Child = Coord + ChildDir;
						if (Find(Child) != INDEX_NONE || Layout.Rooms.Num() >= In.TotalRooms) continue;
						Add(Child, N); Recalculate(Layout);
						if (RequiredValid()) { Fits = true; break; }
						Layout.Rooms.Pop(); Protected.Pop(); Exact.Pop(); Layout.Edges.Pop(); Recalculate(Layout);
					}
				}
				else Fits = RequiredValid();
				if (Fits) { Protected[N] = Group.Connection == EARMapConnectionRule::Leaf; return true; }
				Layout.Rooms[N].GroupIndex = INDEX_NONE; Exact[N] = INDEX_NONE; return false;
			};
			if ((ExtendFirst && Extend()) || Stop() || (!ExtendFirst && Extend())) return true;
			Layout.Rooms.SetNum(N); Protected.SetNum(N); Exact.SetNum(N); Layout.Edges.SetNum(E); Recalculate(Layout);
			if (!Step()) return false;
		}
		return false;
	}
	bool Required()
	{
		TArray<FARMapRequirementInput> Targets;
		for (int32 G = 0; G < In.Groups.Num(); ++G)
		{
			int64 Generic = 0, Specified = 0; TArray<int64> Counts; Counts.Init(0, In.Variants.Num());
			for (const auto& R : In.Requirements) if (R.Group == G)
				if (R.Variant == INDEX_NONE) Generic += R.Count; else { Counts[R.Variant] += R.Count; Specified += R.Count; }
			for (int32 V = 0; V < Counts.Num(); ++V) for (int64 C = 0; C < Counts[V]; ++C)
			{ if (!Step()) return false; Targets.Add({G,V,1}); }
			for (int64 C = 0; C < FMath::Max(int64(0), Generic - Specified); ++C)
			{ if (!Step()) return false; Targets.Add({G,INDEX_NONE,1}); }
		}
		Topology.Shuffle(Targets);
		Targets.StableSort([&](const auto& A, const auto& B)
		{ return (In.Groups[A.Group].Connection == EARMapConnectionRule::Leaf) < (In.Groups[B.Group].Connection == EARMapConnectionRule::Leaf); });
		for (const auto& Req : Targets)
		{
			TArray<int32> Anchors;
			for (int32 I = 0; I < Layout.Rooms.Num(); ++I) if (!Protected[I]) Anchors.Add(I);
			Topology.Shuffle(Anchors); bool Placed = false;
			for (int32 Anchor : Anchors) if (Path(Anchor, Req)) { Placed = true; break; }
			if (!Placed) return false;
		}
		return true;
	}
	bool Fill()
	{
		// Save parents first; extra coordinates are not edges until every coordinate exists.
		TArray<TPair<FIntPoint, int32>> Pending;
		while (Layout.Rooms.Num() < In.TotalRooms)
		{
			if (!Step()) return false;
			TMap<FIntPoint,TArray<int32>> Possible;
			for (int32 I = 0; I < Layout.Rooms.Num(); ++I) if (!Protected[I])
				for (FIntPoint D : Directions) if (Find(Layout.Rooms[I].Coord + D) == INDEX_NONE) Possible.FindOrAdd(Layout.Rooms[I].Coord + D).Add(I);
			TArray<FIntPoint> Coords; Possible.GetKeys(Coords); Coords.Sort(CoordLess);
			if (Coords.IsEmpty()) { Reason = TEXT("NoExpansionCoordinate"); return false; }
			const auto Coord = Coords[Topology.Index(Coords.Num())]; const auto& Parents = Possible[Coord];
			const int32 Parent = Parents[Topology.Index(Parents.Num())];
			Pending.Add({Coord,Parent}); Add(Coord, INDEX_NONE);
		}
		for (const auto& P : Pending) { FARMapEdge E; E.A = Layout.Rooms[P.Value].Coord; E.B = P.Key; Layout.Edges.Add(E); }
		if (!Recalculate(Layout) || !RequiredValid()) return false;
		TArray<FARMapEdge> Pairs;
		for (const auto& R : Layout.Rooms) for (FIntPoint D : Directions)
		{
			const auto Other = R.Coord + D;
			if (Find(Other) != INDEX_NONE && CoordLess(R.Coord, Other) && !Layout.IsConnected(R.Coord, Other))
			{ FARMapEdge E; E.A = R.Coord; E.B = Other; Pairs.Add(E); }
		}
		Pairs.Sort([](const auto& A, const auto& B) { return A.A == B.A ? CoordLess(A.B,B.B) : CoordLess(A.A,B.A); });
		Extra.Shuffle(Pairs); int32 Added = 0;
		for (const auto& E : Pairs)
		{
			if (Added >= In.Settings.MaxExtraEdges) break;
			if (!Step()) return false;
			if (Protected[Find(E.A)] || Protected[Find(E.B)] || Extra.Unit() >= In.Settings.ExtraConnectionChance) continue;
			Layout.Edges.Add(E); Recalculate(Layout);
			if (RequiredValid()) ++Added; else { Layout.Edges.Pop(); Recalculate(Layout); }
		}
		return true;
	}
	TArray<int32> GroupCounts, VariantCounts, Order;
	bool AssignVariant(int32 At)
	{
		if (!Step(true)) return false;
		if (At == Order.Num())
		{
			for (int32 V = 0; V < VariantCounts.Num(); ++V)
				if (VariantCounts[V] > 0 && VariantCounts[V] < In.Variants[V].MinCount) { Reason = TEXT("ConditionalMinimumUnfillable"); return false; }
			return true;
		}
		const int32 S = Order[At]; auto& R = Layout.Rooms[S];
		TArray<int32> Options; TArray<double> Weights;
		for (const auto& C : In.Groups[R.GroupIndex].Candidates)
			if (C.Weight > 0 && (Exact[S] == INDEX_NONE || Exact[S] == C.Variant) && VariantFits(In.Variants[C.Variant], R) && VariantCounts[C.Variant] < In.Variants[C.Variant].MaxCount)
			{ Options.Add(C.Variant); Weights.Add(C.Weight); }
		while (!Options.IsEmpty())
		{
			const int32 Pick = VariantRandom.Weighted(Weights); if (Pick == INDEX_NONE) break;
			const int32 V = Options[Pick]; ++VariantCounts[V]; R.VariantIndex = V;
			bool Feasible = true;
			for (int32 Check = 0; Check < VariantCounts.Num() && Feasible; ++Check) if (VariantCounts[Check] > 0 && VariantCounts[Check] < In.Variants[Check].MinCount)
			{
				int32 RoomLeft = 0;
				for (int32 J = At + 1; J < Order.Num(); ++J)
				{
					const int32 Peer = Order[J];
					if ((Exact[Peer] == INDEX_NONE || Exact[Peer] == Check) && Domain(Peer, Layout.Rooms[Peer].GroupIndex, Check)) ++RoomLeft;
				}
				Feasible = VariantCounts[Check] + RoomLeft >= In.Variants[Check].MinCount;
			}
			if (Feasible && AssignVariant(At + 1)) return true;
			--VariantCounts[V]; R.VariantIndex = INDEX_NONE; Options.RemoveAt(Pick); Weights.RemoveAt(Pick);
			if (!Step()) return false;
		}
		return false;
	}
	bool AssignGroup(int32 At)
	{
		if (!Step(true)) return false;
		if (At == Order.Num())
		{
			VariantCounts.Init(0, In.Variants.Num()); VariantCounts[In.StartVariant] = 1;
			return AssignVariant(0);
		}
		const int32 S = Order[At]; auto& R = Layout.Rooms[S];
		const int32 RequiredGroup = R.GroupIndex;
		if (RequiredGroup != INDEX_NONE)
		{
			if (!Domain(S, RequiredGroup, Exact[S]) || GroupCounts[RequiredGroup] >= In.Groups[RequiredGroup].MaxCount) return false;
			++GroupCounts[RequiredGroup]; const bool Ok = AssignGroup(At + 1); --GroupCounts[RequiredGroup]; return Ok;
		}
		TArray<int32> Options; TArray<double> Weights;
		for (int32 G = 0; G < In.Groups.Num(); ++G)
			if (GroupCounts[G] < In.Groups[G].MaxCount && In.Groups[G].Weight > 0 && Domain(S,G))
			{ Options.Add(G); Weights.Add(In.Groups[G].Weight); }
		while (!Options.IsEmpty())
		{
			const int32 Pick = GroupRandom.Weighted(Weights); if (Pick == INDEX_NONE) break;
			const int32 G = Options[Pick]; R.GroupIndex = G; ++GroupCounts[G];
			if (AssignGroup(At + 1)) return true;
			--GroupCounts[G]; R.GroupIndex = INDEX_NONE; Options.RemoveAt(Pick); Weights.RemoveAt(Pick);
			if (!Step()) return false;
		}
		Reason = TEXT("NoGroupCandidate"); return false;
	}
	bool Assign()
	{
		GroupCounts.Init(0, In.Groups.Num());
		for (int32 I = 1; I < Layout.Rooms.Num(); ++I) Order.Add(I);
		GroupRandom.Shuffle(Order);
		Order.StableSort([&](int32 A,int32 B) { return (Exact[A] != INDEX_NONE) > (Exact[B] != INDEX_NONE); });
		return AssignGroup(0);
	}
};
}

int32 FARMapLayoutGenerator::DirectionMask(FIntPoint D)
{
	for (int32 I = 0; I < 4; ++I) if (Directions[I] == D) return 1 << I;
	return 0;
}

bool FARMapLayoutGenerator::MakeInput(const UARMapFloorDefinition* Floor, int64 Seed, FARMapGenerationInput& Out,
	TArray<UARMapRoomDefinition*>& Assets, FARMapFailure& Failure)
{
	Out = {}; Assets.Empty(); Failure = {};
	if (!Floor || Floor->FloorId.IsNone() || !Floor->StartRoom)
	{ Failure = FARMapFailure::Make(TEXT("InputInvalid"), TEXT("층 식별자와 시작방 설정이 필요합니다.")); return false; }
	Out.Seed = Seed; Out.TotalRooms = Floor->TotalRoomCount; Out.Settings = Floor->Generation;
	auto AddVariant = [&](UARMapRoomDefinition* Room)
	{
		int32 Index = Assets.IndexOfByKey(Room);
		if (Index != INDEX_NONE) return Index;
		Index = Assets.Add(Room); FARMapVariantInput V;
		if (Room) { V.Id = Room->VariantId; V.Distance = Room->AllowedDistance; V.MinCount = Room->MinimumWhenSelected;
			V.MaxCount = Room->bUseMaximum ? Room->Maximum : MAX_int32; V.EntranceMask = Room->AllowedEntrances; }
		Out.Variants.Add(V); return Index;
	};
	Out.StartVariant = AddVariant(Floor->StartRoom);
	for (const auto& Group : Floor->Groups)
	{
		FARMapGroupInput G; G.Id = Group.GroupId; G.Weight = Group.Weight; G.Distance = Group.Distance;
		G.Connection = Group.ConnectionRule; G.MaxCount = Group.bUseMaximum ? Group.Maximum : MAX_int32;
		for (const auto& C : Group.Candidates) G.Candidates.Add({AddVariant(C.Room),C.Weight});
		Out.Groups.Add(G);
	}
	TSet<FName> ReqIds;
	for (const auto& Required : Floor->Requirements)
	{
		if (Required.RequirementId.IsNone() || ReqIds.Contains(Required.RequirementId))
		{ Failure = FARMapFailure::Make(TEXT("InputInvalid"), TEXT("필수 배정 ID가 비어 있거나 중복됐습니다.")); return false; }
		ReqIds.Add(Required.RequirementId);
		const int32 Group = Out.Groups.IndexOfByPredicate([&](const auto& G) { return G.Id == Required.GroupId; });
		const int32 Variant = Required.ExactRoom ? AddVariant(Required.ExactRoom) : INDEX_NONE;
		Out.Requirements.Add({Group,Variant,Required.Count});
	}
	for (auto* Room : Assets)
	{
		if (!Room) { Failure = FARMapFailure::Make(TEXT("MissingRoom"),TEXT("층 그룹 또는 필수 배정의 방 설정 참조가 없습니다.")); return false; }
		if (!Room->ValidateDefinition(Failure)) return false;
	}
	return Shape(Out, Failure);
}

FARMapLayoutResult FARMapLayoutGenerator::Generate(const FARMapGenerationInput& Input, const std::atomic_bool* Cancel)
{
	FARMapLayoutResult Result;
	if (!Shape(Input, Result.Failure)) return Result;
	TMap<FName,int32> Reasons;
	for (int32 Attempt = 0; Attempt < Input.Settings.MaxAttempts; ++Attempt)
	{
		const uint64 Seed = FARMapRandom::Mix(uint64(Input.Seed) ^ uint64(Attempt + 1) * 0xD1B54A32D192ED03ULL);
		FWorker Worker(Input,Cancel,Seed); Worker.Add(FIntPoint::ZeroValue,INDEX_NONE);
		Worker.Layout.Rooms[0].VariantIndex = Input.StartVariant;
		if (Worker.Required() && Worker.Fill() && Worker.Assign() && Validate(Input,Worker.Layout,Worker.Layout.Failure))
		{
			Result = MoveTemp(Worker.Layout); Result.bSuccess = true; Result.AttemptIndex = Attempt; Result.AttemptSeed = int64(Seed); return Result;
		}
		Reasons.FindOrAdd(Worker.Reason)++;
		if (Worker.Reason == TEXT("Cancelled")) break;
	}
	TArray<FName> Keys; Reasons.GetKeys(Keys); Keys.Sort(FNameLexicalLess()); FString Message;
	for (FName Key : Keys) Message += FString::Printf(TEXT("%s: %d회. "),*Key.ToString(),Reasons[Key]);
	Result.Failure = FARMapFailure::Make(Cancel && Cancel->load() ? TEXT("Cancelled") : TEXT("GenerationFailed"),
		TEXT("제한된 시도 안에 조건을 만족하는 지도를 찾지 못했습니다. ") + Message);
	Result.Failure.Seed = Input.Seed; for (const auto& Pair : Reasons) Result.Failure.Attempts += Pair.Value;
	return Result;
}

bool FARMapLayoutGenerator::Validate(const FARMapGenerationInput& Input, const FARMapLayoutResult& Result, FARMapFailure& Failure)
{
	auto Fail = [&](const TCHAR* Text) { Failure = FARMapFailure::Make(TEXT("LayoutInvalid"),Text); return false; };
	FARMapLayoutResult Rebuilt = Result;
	if (Result.Rooms.Num() != Input.TotalRooms || !Recalculate(Rebuilt)) return Fail(TEXT("방 수 또는 지도 연결이 올바르지 않습니다."));
	TArray<int32> Groups, Variants; Groups.Init(0,Input.Groups.Num()); Variants.Init(0,Input.Variants.Num());
	int32 StartCount = 0;
	for (int32 I = 0; I < Result.Rooms.Num(); ++I)
	{
		const auto& R = Result.Rooms[I]; const auto& Actual = Rebuilt.Rooms[I];
		if (R.Distance != Actual.Distance || R.EntranceMask != Actual.EntranceMask || !Input.Variants.IsValidIndex(R.VariantIndex) || !VariantFits(Input.Variants[R.VariantIndex],Actual)) return Fail(TEXT("거리·출입구·방 변형이 올바르지 않습니다."));
		++Variants[R.VariantIndex];
		if (R.Coord == FIntPoint::ZeroValue)
		{
			if (R.GroupIndex != INDEX_NONE || R.VariantIndex != Input.StartVariant) return Fail(TEXT("시작방 배정이 올바르지 않습니다."));
			++StartCount; continue;
		}
		if (!Input.Groups.IsValidIndex(R.GroupIndex) || !GroupFits(Input.Groups[R.GroupIndex],Actual)) return Fail(TEXT("그룹 조건을 만족하지 않습니다."));
		++Groups[R.GroupIndex];
		if (!Input.Groups[R.GroupIndex].Candidates.ContainsByPredicate([&](const auto& C) { return C.Variant == R.VariantIndex && C.Weight > 0; })) return Fail(TEXT("그룹 후보가 아닌 방이 배정됐습니다."));
	}
	if (StartCount != 1) return Fail(TEXT("시작방 수가 올바르지 않습니다."));
	for (int32 G = 0; G < Groups.Num(); ++G) if (Groups[G] > Input.Groups[G].MaxCount) return Fail(TEXT("그룹 최대 수를 넘었습니다."));
	for (int32 V = 0; V < Variants.Num(); ++V) if (Variants[V] > Input.Variants[V].MaxCount || (Variants[V] > 0 && Variants[V] < Input.Variants[V].MinCount)) return Fail(TEXT("변형 최소·최대 수를 만족하지 않습니다."));
	for (const auto& Required : Input.Requirements)
	{
		// Identical entries are additive; group and exact demands overlap deliberately.
		int64 Need = 0, Have = 0;
		for (const auto& Other : Input.Requirements) if (Other.Group == Required.Group && Other.Variant == Required.Variant) Need += Other.Count;
		for (const auto& R : Result.Rooms) if (R.GroupIndex == Required.Group && (Required.Variant == INDEX_NONE || Required.Variant == R.VariantIndex)) ++Have;
		if (Have < Need) return Fail(TEXT("필수 배정 수를 만족하지 않습니다."));
	}
	Failure = {}; return true;
}
