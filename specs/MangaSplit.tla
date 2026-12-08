----------------------------- MODULE MangaSplit -----------------------------
EXTENDS Integers, Sequences, FiniteSets
CONSTANT MaxDepth
ASSUME MaxDepth = 5
Root == 0
NoCut == -1
Values(s) == {s[i] : i \in DOMAIN s}
Side(n) == MaxDepth + 1 + 2*n
Kids(p) ==
    IF p = Side(0) THEN <<16, 17>>
    ELSE IF p \in 0..(MaxDepth-1) THEN <<Side(p), p+1, Side(p)+1>>
    ELSE <<>>
Nodes == 0..17
Pages == {p \in Nodes : Kids(p) # <<>>}
Max(s) == CHOOSE m \in s : \A x \in s : x <= m
Min(a,b) == IF a <= b THEN a ELSE b
Abs(a) == IF a < 0 THEN -a ELSE a
RECURSIVE Sum(_), Concat(_)
Sum(s) == IF s = <<>> THEN 0 ELSE Head(s) + Sum(Tail(s))
Concat(s) == IF s = <<>> THEN <<>> ELSE Head(s) \o Concat(Tail(s))

RECURSIVE Below(_, _)
Below(n,k) == IF k = 0 THEN {n} ELSE UNION {Below(c,k-1) : c \in Values(Kids(n))}
Badge(n) == IF n \in 0..MaxDepth THEN MaxDepth-n ELSE IF n = Side(0) THEN 1 ELSE 0

Metro == {"route/story", "route/evidence", "transfer/shared", "leg/calls",
          "leg/guards", "claim/result", "unknown/author", "coverage/gap",
          "coverage/window", "coverage/examined", "coverage/omitted"}
CutFacts(n) ==
    CASE n = 1 -> {"route/story", "leg/calls"}
      [] n = Side(0) -> {"route/evidence", "leg/guards"}
      [] n = Side(1) -> {"transfer/shared"}
      [] n = MaxDepth -> {"claim/result"}
      [] OTHER -> {}
InfoFacts == {"unknown/author", "coverage/gap", "coverage/window",
              "coverage/examined", "coverage/omitted"}

Rat == <<<<1,1>>, <<1,2>>, <<2,1>>, <<1,3>>, <<3,1>>, <<1,1,1>>,
         <<2,1,1>>, <<1,1,2>>, <<1,2,1>>, <<1,1,1,1>>>>
Leaf(i) == [dir |-> "L", slot |-> i]
Split(d, ri, cells) == [dir |-> d, ri |-> ri, children |-> cells]
RowPage(p) == p % 2 = 0 /\ p # Side(0)
Frame(p) ==
    IF p = Side(0) THEN Split("c", 0, <<Leaf(1), Leaf(2)>>)
    ELSE IF RowPage(p) THEN Split("r", 0, <<Split("c", 0, <<Leaf(1), Leaf(2)>>), Leaf(3)>>)
    ELSE Split("c", 0, <<Leaf(1), Split("r", 0, <<Leaf(2), Leaf(3)>>)>>)
RECURSIVE Legal(_, _)
Legal(t, last) ==
    IF t.dir = "L" THEN TRUE
    ELSE /\ t.dir \in {"r", "c"} \ {last} /\ t.ri \in 0..9
         /\ Len(t.children) = Len(Rat[t.ri+1])
         /\ \A i \in DOMAIN t.children :
               /\ t.dir = "c" /\ i < Len(t.children) => t.children[i].dir = "L"
               /\ Legal(t.children[i], t.dir)

\* Edition records, in hundredths of a page unit. Stage is local to its cut.
\* Box is always in the same world, including on the two root sibling branches.
Page == <<0,0,27600,40000>>
Box(n) == IF n = Root THEN Page ELSE
    <<<<14200,0,13400,19600>>, <<21095,0,6505,9605>>, <<24443,0,3157,4707>>,
      <<26068,0,1532,2307>>, <<26857,0,743,1131>>, <<0,0,13400,19600>>,
      <<0,20400,27600,19600>>, <<14200,0,6505,19600>>, <<21095,9995,6505,9605>>,
      <<21095,0,3157,4707>>, <<21095,4898,6505,4707>>, <<24443,0,1532,4707>>,
      <<26068,2400,1532,2307>>, <<26068,0,743,1131>>, <<26068,1176,1532,1131>>,
      <<0,0,6505,19600>>, <<6895,0,6505,19600>>>>[n]
Stage(p) == CASE p = Root -> Page
              [] p \in {1, Side(0)} -> <<0,0,27473,40185>>
              [] p = 2 -> <<0,0,27344,40375>>
              [] p = 3 -> <<0,0,27211,40571>>
              [] p = 4 -> <<0,0,27076,40774>>
Area(b) == b[3]*b[4]
Aspect(b) == (1000*b[3]) \div b[4]
ClampedAspect(b) == Max({450, Min(3000, Aspect(b))})
Slot(b, t, i) ==
    LET weights == Rat[t.ri+1]
        total == Sum(weights)
        preceding == Sum(SubSeq(weights,1,i-1))
        axis == IF t.dir = "r" THEN 2 ELSE 1
        extent == b[axis+2]
        start == (extent * preceding) \div total
        stop == (extent * (preceding + weights[i])) \div total
    IN [b EXCEPT ![axis] = @ + start, ![axis+2] = stop-start]
RECURSIVE LayOut(_, _)
LayOut(t, b) ==
    IF t.dir = "L" THEN <<[slot |-> t.slot, box |-> b]>>
    ELSE Concat([i \in DOMAIN t.children |-> LayOut(t.children[i], Slot(b,t,i))])

\* Insets reserve half of the local 8-unit gutter on each interior edge.
Inset(b,s) ==
    LET left == IF b[1] = 0 THEN 0 ELSE 400
        top == IF b[2] = 0 THEN 0 ELSE 400
        right == IF b[1]+b[3] = s[3] THEN 0 ELSE 400
        bottom == IF b[2]+b[4] = s[4] THEN 0 ELSE 400
    IN <<b[1]+left, b[2]+top, b[3]-left-right, b[4]-top-bottom>>
Scale(a,n,d) == (a*n + d \div 2) \div d
ToWorld(p,b) ==
    LET w == Box(p)
        s == Stage(p)
    IN <<w[1]+Scale(b[1],w[3],s[3]), w[2]+Scale(b[2],w[4],s[4]),
         Scale(b[3],w[3],s[3]), Scale(b[4],w[4],s[4])>>
Inside(b,s) == /\ b[1] >= s[1] /\ b[2] >= s[2] /\ b[3] > 0 /\ b[4] > 0
               /\ b[1]+b[3] <= s[1]+s[3] /\ b[2]+b[4] <= s[2]+s[4]
Apart(a,b) == a[1]+a[3] <= b[1] \/ b[1]+b[3] <= a[1] \/ a[2]+a[4] <= b[2] \/ b[2]+b[4] <= a[2]
Partition(p) ==
    LET s == Stage(p)
        tiles == LayOut(Frame(p), s)
        kids == Kids(p)
    IN /\ Legal(Frame(p), "root") /\ Len(tiles) = Len(kids)
       /\ Abs(Aspect(s)-ClampedAspect(Box(p))) <= 30 /\ Abs(Area(s)-Area(Page)) <= 600000
       /\ Sum([i \in DOMAIN tiles |-> Area(tiles[i].box)]) = Area(s)
       /\ \A i \in DOMAIN tiles :
             /\ tiles[i].slot = i /\ Inside(tiles[i].box,s)
             /\ ToWorld(p, Inset(tiles[i].box,s)) = Box(kids[i]) /\ Inside(Box(kids[i]),Box(p))
       /\ \A i,j \in DOMAIN tiles : i < j => Apart(tiles[i].box,tiles[j].box)

Grades(p) == IF p = Side(0) THEN <<0,2>> ELSE IF RowPage(p) THEN <<0,1,2>> ELSE <<2,0,1>>
EmphasisType(p) == IF p = Side(0) THEN "flat" ELSE IF RowPage(p) THEN "gyeol" ELSE "gi"
\* These finite frames exercise the dictionary's flat and unique dominant-end
\* cases. The concrete gate calls cutdict.classify for every published frame.
CeilRatio(x,n,d) == (x \div d)*n + (((x % d)*n + d-1) \div d)
LocalSizeMatchesImportance == \A p \in Pages :
    LET tiles == LayOut(Frame(p),Stage(p))
        area == [i \in DOMAIN tiles |-> Area(Inset(tiles[i].box,Stage(p)))]
        largest == Max(Values(area))
        smallest == CHOOSE a \in Values(area) : \A b \in Values(area) : a <= b
        \* Divide the operands before multiplication to fit TLC's signed integers.
        flat == largest < CeilRatio(smallest,17,10)
        peak == CHOOSE i \in DOMAIN area : area[i] = largest
    IN /\ EmphasisType(p) = (IF flat THEN "flat" ELSE IF peak = 1 THEN "gi" ELSE "gyeol")
       /\ ~flat => /\ peak \in {1,Len(area)}
                   /\ \A i \in DOMAIN area \ {peak} : largest >= CeilRatio(area[i],5,4)
       /\ \A i,j \in DOMAIN area : Grades(p)[i] > Grades(p)[j] =>
               /\ area[i] >= area[j]
               /\ Area(Box(Kids(p)[i])) >= Area(Box(Kids(p)[j]))

\* Model a fixed desktop viewport during each reading session. Zoom is in
\* hundredths; fitting the shrinking world box can exceed 30x on a large display.
Desktops == {<<1280,800>>, <<1440,900>>, <<1920,1080>>}
VARIABLE viewport
FitZoom(p) == Min((86*viewport[1]*100) \div Box(p)[3], (86*viewport[2]*100) \div Box(p)[4])
Legible(p,z) ==
    LET sw == (Box(p)[3]*z) \div 10000
        sh == (Box(p)[4]*z) \div 10000
        font == (125*Box(p)[3]) \div Stage(p)[3]
    IN /\ sw <= viewport[1] /\ sh <= viewport[2]
       /\ 100*sw >= 85*viewport[1] \/ 100*sh >= 85*viewport[2]
       /\ font*z >= 16000  \* 12.5 stage units, at least 16 screen pixels

VARIABLES openStack, liveLeaves, zoom, selected, dialog, shownFacts, prior, restored
vars == <<viewport,openStack, liveLeaves, zoom, selected, dialog, shownFacts, prior, restored>>
Focus == openStack[Len(openStack)]
DimmedContext == UNION {Values(Kids(openStack[i])) \ {openStack[i+1]} : i \in 1..(Len(openStack)-1)}
Asset(n) == <<"art",n>>
RECURSIVE Frontier(_, _)
Frontier(p,opened) ==
    IF p \notin opened THEN <<p>>
    ELSE Concat([i \in DOMAIN Kids(p) |-> Frontier(Kids(p)[i],opened)])

\* Renderer splices just the replaced cut into the existing global sequence.
Replace(s, first, count, withCuts) ==
    LET i == CHOOSE j \in DOMAIN s : s[j] = first
    IN SubSeq(s,1,i-1) \o withCuts \o SubSeq(s,i+count,Len(s))
RECURSIVE CloseTo(_,_,_)
CloseTo(leaves, path, keep) ==
    IF Len(path) = keep THEN leaves
    ELSE LET p == path[Len(path)]
             kids == Kids(p)
         IN CloseTo(Replace(leaves,Head(kids),Len(kids),<<p>>), SubSeq(path,1,Len(path)-1), keep)
Snapshot(path,leaves,z) == [path |-> path, leaves |-> leaves, zoom |-> z]
NoSnapshot == Snapshot(<<>>, <<>>, 0)
ResetUI == /\ selected' = NoCut /\ dialog' = "none" /\ shownFacts' = {}
Init == /\ viewport \in Desktops /\ openStack = <<Root>> /\ liveLeaves = Kids(Root) /\ zoom = FitZoom(Root)
        /\ selected = NoCut /\ dialog = "none" /\ shownFacts = {} /\ prior = <<>> /\ restored = NoSnapshot
Open(c) ==
    /\ dialog = "none" /\ c \in Values(liveLeaves) \cap Pages
    /\ LET k == CHOOSE i \in DOMAIN openStack : c \in Values(Kids(openStack[i]))
           path == SubSeq(openStack,1,k)
           leaves == CloseTo(liveLeaves,openStack,k)
           z == IF k = Len(openStack) THEN zoom ELSE prior[k].zoom
       IN /\ openStack' = Append(path,c)
          /\ liveLeaves' = Replace(leaves,c,1,Kids(c)) /\ zoom' = FitZoom(c)
          /\ prior' = Append(SubSeq(prior,1,k-1),Snapshot(path,leaves,z))
    /\ ResetUI /\ restored' = NoSnapshot
Collapse == /\ dialog = "none" /\ Len(openStack) > 1
            /\ openStack' = SubSeq(openStack,1,Len(openStack)-1)
            /\ liveLeaves' = CloseTo(liveLeaves,openStack,Len(openStack)-1)
            /\ zoom' = FitZoom(openStack'[Len(openStack')])
            /\ restored' = prior[Len(prior)] /\ prior' = SubSeq(prior,1,Len(prior)-1)
            /\ ResetUI
SelectCut(c) == /\ dialog = "none" /\ c \in Values(Kids(Focus)) /\ selected' = c
                /\ UNCHANGED <<openStack,liveLeaves,zoom,dialog,shownFacts,prior,restored>>
EvidenceDialog == /\ dialog = "none" /\ selected # NoCut /\ dialog' = "evidence" /\ shownFacts' = CutFacts(selected)
                  /\ UNCHANGED <<openStack,liveLeaves,zoom,selected,prior,restored>>
InfoDialog == /\ dialog = "none" /\ dialog' = "metro" /\ shownFacts' = InfoFacts
              /\ UNCHANGED <<openStack,liveLeaves,zoom,selected,prior,restored>>
Dismiss == /\ dialog # "none" /\ dialog' = "none" /\ shownFacts' = {}
           /\ UNCHANGED <<openStack,liveLeaves,zoom,selected,prior,restored>>
Unselect == /\ selected # NoCut /\ dialog = "none" /\ selected' = NoCut
            /\ UNCHANGED <<openStack,liveLeaves,zoom,dialog,shownFacts,prior,restored>>
Next == /\ UNCHANGED viewport
        /\ \/ \E c \in Values(liveLeaves) : Open(c) \/ SelectCut(c)
           \/ Collapse \/ EvidenceDialog \/ InfoDialog \/ Dismiss \/ Unselect
Spec == Init /\ [][Next]_vars

TypeOK == /\ openStack \in Seq(Pages) /\ Len(openStack) > 0 /\ liveLeaves \in Seq(Nodes)
          /\ selected \in Nodes \cup {NoCut} /\ dialog \in {"none","evidence","metro"}
          /\ shownFacts \subseteq Metro /\ zoom \in Nat
DedicatedReplacement ==
    /\ Values(openStack) \cap Values(liveLeaves) = {}
    /\ Values(liveLeaves) = Values(Kids(Focus)) \cup DimmedContext
    /\ \A c \in Values(Kids(Focus)) : \A a \in Values(openStack) : Asset(c) # Asset(a)
InPlaceTilingAndZOrder ==
    /\ \A p \in Pages : Partition(p)
    /\ liveLeaves = Frontier(Root,Values(openStack)) /\ Cardinality(Values(liveLeaves)) = Len(liveLeaves)
MetroLossless ==
    /\ Nodes = UNION {Below(Root,k) : k \in 0..MaxDepth}
    /\ Metro \subseteq (InfoFacts \cup UNION {CutFacts(n) : n \in Nodes})
    /\ dialog = "none" => ENABLED InfoDialog
    /\ dialog = "none" /\ selected # NoCut => ENABLED EvidenceDialog
    /\ dialog # "none" => ENABLED Dismiss
    /\ dialog = "metro" => shownFacts = InfoFacts
    /\ dialog = "evidence" => shownFacts = CutFacts(selected)
    /\ dialog = "none" => /\ \A c \in Values(Kids(Focus)) : ENABLED SelectCut(c)
                          /\ \A c \in Values(liveLeaves) \cap Pages : ENABLED Open(c)
\* The deepest openable parent is at depth four. Selecting its terminal child
\* reaches depth five. Escape from an open cut restores its parent and viewport.
Depth == Len(openStack)-1 + (IF selected = NoCut THEN 0 ELSE 1)
DepthAndRoundTrip ==
    /\ Depth \in 0..MaxDepth /\ openStack[1] = Root /\ Len(prior) = Len(openStack)-1
    /\ \A i \in 2..Len(openStack) : openStack[i] \in Values(Kids(openStack[i-1]))
    /\ selected = NoCut \/ selected \in Values(Kids(Focus))
    /\ \A c \in Values(liveLeaves) : Badge(c) = Max({k \in 0..MaxDepth : Below(c,k) # {}})
    /\ zoom = FitZoom(Focus) /\ Legible(Focus,zoom)
    /\ Len(openStack) > 1 /\ dialog = "none" => ENABLED Collapse
    /\ restored = NoSnapshot \/ restored = Snapshot(openStack,liveLeaves,zoom)
=============================================================================
