----------------------------- MODULE MangaSplit -----------------------------
EXTENDS Integers, Sequences, FiniteSets
CONSTANT MaxDepth
ASSUME MaxDepth = 5

\* A finite edition with two openable siblings, mixed story emphasis, and
\* an asymmetric spine ending at depth five. Node 0 is the cover.
Values(s) == {s[i] : i \in DOMAIN s}
Side(n) == MaxDepth + 1 + 2*n
Kids(n) ==
    IF n < MaxDepth THEN <<n+1, Side(n), Side(n)+1>>
    ELSE IF n = Side(0) THEN <<Side(MaxDepth), Side(MaxDepth)+1, Side(MaxDepth)+2>>
    ELSE <<>>
RECURSIVE Below(_, _)
Below(n, k) == IF k = 0 THEN {n}
               ELSE UNION {Below(c, k-1) : c \in Values(Kids(n))}
Nodes == UNION {Below(0, k) : k \in 0..MaxDepth}
Pages == {n \in Nodes : Kids(n) # <<>>}
Max(s) == CHOOSE m \in s : \A x \in s : x <= m

\* Independent source inventory, cut annotations, and the HUD's global index.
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


\* The fixture uses r0(c0(LL)L), c0(Lr0(LL)) and r6(LLL). The parser
\* abstraction below uses the full cutdict ratio table and both nesting rules.
Rat == <<<<1,1>>, <<1,2>>, <<2,1>>, <<1,3>>, <<3,1>>, <<1,1,1>>,
         <<2,1,1>>, <<1,1,2>>, <<1,2,1>>, <<1,1,1,1>>>>
Leaf(i) == [dir |-> "L", slot |-> i]
Split(d, ri, cells) == [dir |-> d, ri |-> ri, children |-> cells]
RowPage(p) == p % 2 = 0 /\ p # Side(0)
Frame(p) ==
    IF p = Side(0) THEN Split("r", 6, <<Leaf(1), Leaf(2), Leaf(3)>>)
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

Rect(x,y,w,h) == [x |-> x, y |-> y, w |-> w, h |-> h]
Page == Rect(0,0,276,400)
RECURSIVE Sum(_), Concat(_)
Sum(s) == IF s = <<>> THEN 0 ELSE Head(s) + Sum(Tail(s))
Concat(s) == IF s = <<>> THEN <<>> ELSE Head(s) \o Concat(Tail(s))
\* All boxes in this finite instance have integral coordinates.
Slot(b, t, i) ==
    LET weights == Rat[t.ri+1]
        total == Sum(weights)
        preceding == Sum(SubSeq(weights,1,i-1))
    IN IF t.dir = "r" THEN
           Rect(b.x, b.y + ((b.h*preceding) \div total), b.w, (b.h*weights[i]) \div total)
       ELSE Rect(b.x + ((b.w*preceding) \div total), b.y, (b.w*weights[i]) \div total, b.h)
RECURSIVE LayOut(_, _)
LayOut(t, b) ==
    IF t.dir = "L" THEN <<[slot |-> t.slot, box |-> b]>>
    ELSE Concat([i \in DOMAIN t.children |-> LayOut(t.children[i], Slot(b,t,i))])

\* Published child rectangles, ordered by the reader, checked against the frame.
Boxes(p) ==
    IF p = Side(0) THEN <<Rect(0,0,276,200), Rect(0,200,276,100), Rect(0,300,276,100)>>
    ELSE IF RowPage(p) THEN <<Rect(0,0,138,200), Rect(138,0,138,200), Rect(0,200,276,200)>>
    ELSE <<Rect(0,0,138,400), Rect(138,0,138,200), Rect(138,200,138,200)>>
Area(b) == b.w * b.h
Inside(b) == /\ b.x >= 0 /\ b.y >= 0 /\ b.w > 0 /\ b.h > 0
             /\ b.x + b.w <= Page.w /\ b.y + b.h <= Page.h
Apart(a,b) == a.x+a.w <= b.x \/ b.x+b.w <= a.x \/ a.y+a.h <= b.y \/ b.y+b.h <= a.y
ZOrderPreserved == \A p \in Pages :
    LET tiles == LayOut(Frame(p), Page)
        b == Boxes(p)
    IN /\ Legal(Frame(p), "root")
       /\ Len(tiles) = Len(Kids(p)) /\ Len(b) = Len(tiles)
       /\ \A i \in DOMAIN b : tiles[i] = [slot |-> i, box |-> b[i]] /\ Inside(b[i])
       /\ \A i,j \in DOMAIN b : i < j => Apart(b[i], b[j])
       /\ Sum([i \in DOMAIN b |-> Area(b[i])]) = Area(Page)

Grades(p) == IF RowPage(p) THEN <<0,1,2>> ELSE <<2,1,0>>
RequestedType(p) == IF RowPage(p) THEN "gyeol" ELSE "gi"
\* The finite templates have exactly one dominant cell (twice every other area).
\* Class thresholds are the dictionary's 12*share < 1.6 or < 3.4.
AreaClass(b) == IF 120*Area(b) < 16*Area(Page) THEN 0
                ELSE IF 120*Area(b) < 34*Area(Page) THEN 1 ELSE 2
SizeMatchesImportance == \A p \in Pages :
    LET b == Boxes(p)
        peak == CHOOSE i \in DOMAIN b : \A j \in DOMAIN b : Area(b[j]) <= Area(b[i])
        emphasisType == CASE peak = 1 -> "gi" [] peak = Len(b) -> "gyeol" [] OTHER -> "jeon"
    IN /\ emphasisType = RequestedType(p)
       /\ \A i,j \in DOMAIN b : Grades(p)[i] > Grades(p)[j] =>
               Area(b[i]) >= Area(b[j]) /\ AreaClass(b[i]) >= AreaClass(b[j])

VARIABLES stack, visible, badges, focus, dialog, shownFacts, beforeOpen, afterCollapse
vars == <<stack, visible, badges, focus, dialog, shownFacts, beforeOpen, afterCollapse>>
NoCut == -1
Active == Head(stack)
Asset(n) == <<"art", n>>
RECURSIVE Height(_)
Height(n) == IF Kids(n) = <<>> THEN 0 ELSE 1 + Max({Height(c) : c \in Values(Kids(n))})
BadgeMap(s) == [n \in Values(s) |-> Height(n)]
Render(p) == /\ visible' = Kids(p) /\ badges' = BadgeMap(Kids(p))
Init == /\ stack = <<0>> /\ visible = Kids(0) /\ badges = BadgeMap(visible)
        /\ focus = NoCut /\ dialog = "none" /\ shownFacts = {} /\ beforeOpen = <<>> /\ afterCollapse = <<>>

Open(c) == /\ dialog = "none" /\ c \in Values(visible) \cap Pages
           /\ stack' = <<c>> \o stack /\ Render(c)
           /\ focus' = NoCut /\ dialog' = "none" /\ shownFacts' = {}
           /\ beforeOpen' = <<stack>> \o beforeOpen /\ afterCollapse' = <<>>
Collapse == /\ dialog = "none" /\ Len(stack) > 1
            /\ stack' = Tail(stack) /\ Render(Head(stack'))
            /\ focus' = NoCut /\ dialog' = "none" /\ shownFacts' = {}
            /\ afterCollapse' = Head(beforeOpen) /\ beforeOpen' = Tail(beforeOpen)
FocusCut(c) == /\ dialog = "none" /\ c \in Values(visible) /\ focus' = c
               /\ UNCHANGED <<stack, visible, badges, dialog, shownFacts, beforeOpen, afterCollapse>>
EvidenceDialog == /\ dialog = "none" /\ focus # NoCut /\ dialog' = "evidence" /\ shownFacts' = CutFacts(focus)
                  /\ UNCHANGED <<stack, visible, badges, focus, beforeOpen, afterCollapse>>
InfoDialog == /\ dialog = "none" /\ dialog' = "metro" /\ shownFacts' = InfoFacts
              /\ UNCHANGED <<stack, visible, badges, focus, beforeOpen, afterCollapse>>
Dismiss == /\ dialog # "none" /\ dialog' = "none" /\ shownFacts' = {}
           /\ UNCHANGED <<stack, visible, badges, focus, beforeOpen, afterCollapse>>
Unfocus == /\ focus # NoCut /\ dialog = "none" /\ focus' = NoCut
           /\ UNCHANGED <<stack, visible, badges, dialog, shownFacts, beforeOpen, afterCollapse>>
Next == (\E c \in Values(visible) : Open(c) \/ FocusCut(c))
        \/ Collapse \/ EvidenceDialog \/ InfoDialog \/ Dismiss \/ Unfocus
Spec == Init /\ [][Next]_vars

MetroLossless ==
    /\ Metro \subseteq (InfoFacts \cup UNION {CutFacts(n) : n \in Nodes})
    /\ dialog = "none" => ENABLED InfoDialog
    /\ dialog = "none" /\ focus # NoCut => ENABLED EvidenceDialog
    /\ dialog # "none" => ENABLED Dismiss
    /\ dialog = "metro" => shownFacts = InfoFacts
    /\ dialog = "evidence" => shownFacts = CutFacts(focus)
    /\ dialog = "none" => \A c \in Values(visible) :
           ENABLED FocusCut(c) /\ (c \in Pages => ENABLED Open(c))

TypeOK == /\ stack \in Seq(Pages) /\ Len(stack) > 0 /\ visible \in Seq(Nodes)
          /\ badges \in [Values(visible) -> 0..MaxDepth]
          /\ focus \in Nodes \cup {NoCut} /\ dialog \in {"none","evidence","metro"}
          /\ shownFacts \subseteq Metro /\ beforeOpen \in Seq(Seq(Pages)) /\ afterCollapse \in Seq(Pages)
DedicatedReplacement ==
    /\ visible = Kids(Active)
    /\ \A c \in Values(visible) :
           /\ \A a \in Values(stack) : Asset(c) # Asset(a)
           /\ \A i \in 2..Len(stack) :
                 \A sibling \in Values(Kids(stack[i])) : Asset(c) # Asset(sibling)

\* The last open page displays leaves at depth five. Focusing one reaches
\* depth five without opening a sixth level. beforeOpen captures the actual
\* predecessor. afterCollapse checks the state actually restored by Collapse.
Depth == Len(stack) - 1 + (IF focus = NoCut THEN 0 ELSE 1)
DepthAndRoundTrip ==
    /\ Depth \in 0..MaxDepth /\ stack[Len(stack)] = 0 /\ Len(beforeOpen) = Len(stack)-1
    /\ \A i \in 1..(Len(stack)-1) : stack[i] \in Values(Kids(stack[i+1]))
    /\ focus = NoCut \/ focus \in Values(visible)
    /\ dialog = "evidence" => focus \in Values(visible)
    /\ Len(stack) > 1 /\ dialog = "none" => ENABLED Collapse
    /\ afterCollapse = <<>> \/ stack = afterCollapse
    /\ \A c \in Values(visible) :
           badges[c] = Max({k \in 0..MaxDepth : Below(c,k) # {}})
=============================================================================
