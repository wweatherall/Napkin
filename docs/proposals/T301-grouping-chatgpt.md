# T301 grouping: ChatGPT's entry (through William, 2026-12-07)

William: "ChatGPT gave us some pretty good ideas, I think, here. I like how it also had breaking up in there."
Saved from his screenshots; the full text stayed in his ChatGPT chat.

## Three words, one meaning each
| Name | What it is | In Napkin today | Look when selected |
|---|---|---|---|
| Assembly | moves together; a cut stays on its board (I99) | `make_assembly` (App::DocumentObjectGroup) | dashed blue envelope around the boards |
| Composite | cuts together, one piece (A53, A58, I100) | App::Part of Bodies (Option-pull, disjoint Union) | one solid blue contour around the whole |
| Component | edits together: copies follow one definition | `make_component` (definition + links) | linked outlines: blue on the picked one, teal on its copies (I85) |

"Use geometry and line styles rather than introducing additional colours" (G07).

## Toolbar
One button after Solid, named for its last use (Assembly at first, dashed-boxes icon), with a down arrow (I97):
- Make Assembly ⌘G
- Make Composite
- Make Component (greyed in the example with two independent boards selected)
- separator, then the breaking-up actions: Ungroup Assembly ⇧⌘G, Explode Composite, Make Unique

![visual identification](T301-grouping-chatgpt-visual.jpg)
![toolbar and menu](T301-grouping-chatgpt-toolbar.jpg)
