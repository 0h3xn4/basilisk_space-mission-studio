## RAIL-1: the rail is laid out at once when it changes to icons (2026-12-26)

**Context.** A window too short for the names of all areas shows the
rail with icons only. The rail made that change when the window
showed, but its layout and the scroll bar's range followed one pass of
the event loop later. So the first frame had the names and a scroll
bar, 39 px wider, and then the page jumped back.

**Decision.** When the rail changes between names and icons, it
activates its own layout and those above it at once. The rail's scroll
area takes the scroll bar's width from the rail's least height, which
is current at once, not from the bar's range.

**Consequence.** The rail has its final width from the first frame.
