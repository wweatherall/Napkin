# What the kittens can teach

**H926 · T673 · 29 December 2026**

**Try one change first.** Keep the first bridge ready to pull. Put a short upward arrow on its face and a tick at 50 mm. Let the first pull erase the arrow. In the second yard, let players choose where to cross and see who can draw and pull without the arrow. A kitten reaching the bowl tells you the bridge works. A second bridge built unaided tells you the player learned something.

```text
1   grass  [ ↑ 50 ]  grass         2   grass   gap   grass
           pull here                       draw anywhere
```

**Spend the next effort on Rotate.** Show the hinge, then the starting ray, then a faint ramp at the target angle. Test the actual gesture. The existing scripted solution inserts the rotation directly. A beginner still has to find the right side of a thin board. [Ramp test](../../viewport/tests/suites/pips.gd#L74)

**Keep the kittens coming.** Give a player who stalls one local clue, such as a line across the last 300 mm of missing bridge. Keep the four-kitten meal and every working route. A kitten can scramble up 200 mm, so a player can win the stairs with fewer steps than the array lesson suggests. Offer a smooth walk as an extra challenge. [Height rules](../../viewport/pips/pips.gd#L35) · [Alternative solutions](../../viewport/tests/suites/pips.gd#L120)

**Check the teaching.** Give fresh players either the present opening or the arrow version. Record the first successful pull, the first unprompted bridge in yard two and the point at which each player asks for help. Try both mouse and touch. Keep the arrow if more players can build the second bridge on their own. Ask where they expected to click before showing a solution.

---

## What I examined

I chose eight games and six programs for specific teaching decisions. The opening tasks are my estimates for the first five minutes of each lesson. Pace varies. The software examples include guided projects and reference exercises. For Factorio I compare historical tutorials. I read the sources, code, screenshots and walkthroughs. I didn't play the games or operate the programs.

**Read** marks something I inspected directly in an artifact such as a manual, transcript or source file. **Reported** attributes an account to its author. **My take** gives my reasons for choosing an example, likely frustrations and what might draw someone onward. A visual cue can work without words even in a lesson that also uses text. Individual complaints illustrate problems and say little about frequency.

In a study of over 45,000 players, Andersen and colleagues compared eight tutorial designs across three games. They found up to 29% more play time in the most complex game and no significant engagement gain in the two simpler games. I'd spend the teaching time where an action has hidden prerequisites, especially choosing a rotation plane. I'd measure independent construction here since the study measured engagement. [CHI 2012 study](https://grail.cs.washington.edu/projects/game-abtesting/chi2012/)

## Eight games

### 1. Super Mario Bros. · World 1-1

**Reported.** Miyamoto describes a first encounter with a Goomba. Walking straight into it costs a turn. A player trying to jump clear can land on it and discover the stomp. Then a block releases a mushroom that looks dangerous. The pipe sends it back toward Mario and the blocks above limit escape. Contact makes Mario grow. [Miyamoto and Iwata on the first mushroom](https://iwataasks.nintendo.com/interviews/wii/nsmb/0/3/)

**Read.** The level description puts a staircase with ground between the two halves before a similar crossing with a pit. The same jump gets a rehearsal before the consequences change. The flag gives the course a visible end. [World 1-1 map](https://www.mariowiki.com/World_1-1_%28SMB%29)

**My take.** I chose the mushroom because the designers anticipated a reasonable wrong guess. Losing a turn can be a rough introduction. Watching a feared object become a reward gives me a reason to try the next block. In Pips, let a short pull produce a useful little step before asking for a precise height.

### 2. Portal · Chambers 00 and 01

**Reported.** Chamber 00 asks you to wait for a portal, walk through and put a cube on a floor button to open a door. Kim Swift says the first portal was placed to let players see themselves. The familiar room and continuous radio sound help them recognize where they are. Closing portals push or transport people and objects to safety. [Opening walkthrough](https://www.thonky.com/portal-walkthrough/test-chamber-00) · [Valve commentary, chambers 00–01](https://theportalwiki.com/wiki/Portal_developer_commentary)

**Reported.** The next room brings back the button. Wait for the blue opening to reach the cube's room, fetch it and bring it back. Valve found testers could stand on a later button and shoot through the door, skipping the cube lesson. A glass barrier closed that shortcut. Another room needed a forced pause because players ran straight past the source of a portal. [Chamber 01](https://www.thonky.com/portal-walkthrough/test-chamber-01) · [Valve commentary, chambers 02–04](https://theportalwiki.com/wiki/Portal_developer_commentary)

**My take.** I chose this for the view of yourself through the opening. The next room promises a new use for something you just recognized. Waiting for a cycle can feel like a failed input. Frame the near edge and the far edge together in Pips and let the player see the relationship change as they drag.

### 3. The Witness · The fort

**Reported.** Start a line at the large circle and trace it to the rounded end. A solved panel lights a yellow cable that leads to the next one. A blocked path or a second starting point makes you reconsider the route. An apparently valid exit can lead to the wrong cable. The panels eventually unlock the gate. [Fort walkthrough](https://www.gamepressure.com/thewitness/walkthrough-the-fort-in/z6845e)

**Reported.** Later, a large grid with unfamiliar black and white symbols has smaller examples beyond it. A player can leave the big puzzle and practice the same marks in simpler arrangements. Jonathan Blow also describes collecting snapshots of play to reduce the influence of someone watching over a player's shoulder. [Puzzle sequence](https://www.gamesradar.com/eureka-moment-what-witness-story-really-about/) · [Blow on playtesting](https://the-witness.net/news/2012/12/collecting-playtest-data/)

**My take.** I chose the cable because it makes the consequence of a solution point to the next question. A player who stays at the big grid can miss the lesson entirely. Let the first kitten across a bridge lead the eye to the next broken crossing.

### 4. Baba Is You · Levels 0–2

**Reported.** First walk right into the flag. In the next room, push words apart to remove the wall's stopping rule and assemble the rule that makes the flag the goal. The third room gives the flag the stopping rule. The same flag now calls for a different action. Later puzzles can make a rock the character you control. [Level walkthrough](https://www.walkthroughking.com/text/babaisyou.aspx)

**Reported.** A reviewer describes undoing moves indefinitely or restarting, and getting stuck on all available branches. Another player wanted to redo after rewinding too far. The developer explained that the engine discarded the undone moves at the time. [Player review](https://steamcommunity.com/id/macwh/recommended/736260/) · [Redo discussion](https://steamcommunity.com/app/736260/discussions/0/1846946102851443797/)

**My take.** I chose this for the change in meaning of a familiar object. The words carry the rules, while their physical alignment and the immediate change in what can move teach the editing gesture. The next room invites a prediction. An undo that goes too far can erase the experiment. Let a player try the same plank as a bridge and then as a ramp, with an easy way back to the last good position.

### 5. Celeste · Prologue

**Reported.** A bird appears at the obstacle where climbing is needed and later at the dash. It shows the controls. Hair changes from red to blue when the single dash is spent and ground restores it. One keyboard player reported getting stuck on the falling bridge while pressing jump, right and dash. A reply suggested holding up and right together. [Bird prompts](https://teemo.dev/game-design/celeste/wiki/characters/the-bird/) · [Dash state](https://teemo.dev/game-design/celeste/wiki/moves/dash/) · [Bridge discussion](https://steamcommunity.com/app/504230/discussions/0/4410795530130640117/)

**Reported.** A reviewer describes returning to the start of the current room in about a second after death. A Chapter 1 side room combines a wall grab, upward dash and spring to reach a strawberry. The bird returns for advanced moves in the harder versions of chapters. [Retry account](https://goombastomp.com/celeste-review/) · [Strawberry route](https://www.switchaboo.com/celeste-100-strawberry-guide/) · [Later prompts](https://teemo.dev/game-design/celeste/wiki/characters/the-bird/)

**My take.** I chose the hair because it answers a question exactly when you need it. The bridge complaint shows how a missing direction can look like a broken key. A nearby strawberry makes another attempt tempting. Show a plus by the held plank as soon as Copy is active and keep the direction visible.

### 6. Lemmings · Just Dig

**Reported.** The developers had made many hard levels before Gary Timmons built simpler ones. Their account says some children under five managed the first few unaided. In the PSP walkthrough, select diggers near the exit so all ten survive the drop. The hole shows where the walkers can descend. The second level asks for floaters and allows two losses. The fourth combines mining and climbing. [Developer history](https://lemmings.info/lemmings-gamehistory/) · [PSP walkthrough, Fun 1–4](https://multiplayer.it/soluzioni/soluzione-di-lemmings.html)

**Read.** The Atari Lynx manual describes a skills screen that pauses motion, a separate pause button and a saved percentage alongside the target. These controls are specific to that edition. [Lynx manual](https://static.atariage.com/manual_html_page.php?SoftwareID=2377)

**Reported.** A fan making gentler levels describes a new player laughing through the easy ones and quitting at the jump in difficulty. The example concerns the wider series. [Difficulty discussion](https://www.lemmingsforums.net/index.php?topic=7613.0)

**My take.** I chose the closest relative of the kitten game. Seeing one intervention help a whole crowd makes the next rescue appealing. The target can also turn a slow decision into a loss. Give the player time to inspect a hinge while the kittens wait.

### 7. Factorio · The tutorial that was withdrawn

**Reported.** The 0.17 experiment pushed players toward assembling machines in the first five minutes. The team feared that early hand crafting would make the whole game look like a grind. They withdrew that version. The intended progression starts with mining by hand, then automates mining, transport and finally production. Each machine takes over a job the player already knows. [Kovarex on the reversal](https://factorio.com/blog/post/fff-327)

**Reported.** Earlier testers tried to hold a pickaxe on the cursor to mine. The team removed the tool. In the 0.18 replacement, an objective window could still guide players who skipped dialogue. The designer called the pausing speech bubbles annoying. Players deliberately reopened inventory to place remaining items and practice the sequence again. [Pickaxe playtest](https://factorio.com/blog/post/fff-266) · [Revised tutorial](https://factorio.com/blog/post/fff-342)

**My take.** I chose this because a polished shortcut cost the lesson its purpose. I'd watch a belt carry away the output of my own work to understand what the machine saved me. The prospect of automating the next chore makes the next machine desirable. Give someone two individual steps to place before offering an array that saves four more placements. [Earlier classroom observations](https://factorio.com/blog/post/fff-241)

### 8. 2048 · Original browser game

**Read.** The page asks for arrow moves and equal-number merges. The code starts with two tiles. A move that changes nothing adds nothing. A successful move adds a random tile, and a merged tile can't merge again in that move. The game ends when no move remains. The player can retry or continue beyond 2048. [Playable page](https://gabrielecirulli.github.io/2048/) · [Game manager](https://raw.githubusercontent.com/gabrielecirulli/2048/master/js/game_manager.js)

**My take.** I chose this for the small experiment available on every press. A left move on `[2 2 2 ·]` gives `[4 2 · ·]` before the new tile. The next pair lets you use the same rule at a higher value. A blocked key can look dead, and a random arrival complicates the lesson. Show the exact distance a pull added before the kittens move. [Analysis of random placement](https://jdlm.info/articles/2018/03/18/markov-decision-process-2048.html)

## Six programs

### 1. SketchUp · Rectangle and Push/Pull

**Read.** The basic shapes exercise starts with a corner and a diagonal to the opposite corner. Dots and a tooltip mark a square. With Push/Pull, the selected face shades, the depth changes as the cursor moves, and a second click sets it. A precise distance can follow. Double-click another face to repeat the extrusion. [Drawing shapes](https://help.sketchup.com/en/sketchup/drawing-basic-shapes) · [Push/Pull](https://help.sketchup.com/en/sketchup/pushing-and-pulling-shapes-3d)

**Read.** For a difficult pick, select the face first. Esc starts the pull over. A surface inside a group or component requires opening that editing context first. [Picking advice](https://help.sketchup.com/en/sketchup/pushing-and-pulling-shapes-3d) · [Troubleshooting](https://help.sketchup.com/en/troubleshooting/why-push-pull-not-working)

**My take.** I chose the nearest match to the two gestures in Pips. The shading tells you what will move before you commit. An apparently identical face that won't pull can make the tool seem arbitrary. A second part at the same depth is a reason to explore repetition. On the first bridge, make it easy to tell whether the drawing or the grass is under the pointer.

### 2. Shapr3D · Bracket Mount

**Read.** In the publisher's lesson, the first five minutes cover units, a 5 mm grid, a centered 30 × 40 mm rectangle, construction lines and holes. At 2:08 the instructor locks the grid so zooming won't change its interval. Near five minutes the filled profile signals that it can become a solid. Pull it 5 mm. At 6:01 the top face becomes the plane for another rectangle and a 50 mm column. The instructor invites pauses. [Shapr3D video, 0:00–6:34](https://www.youtube.com/watch?v=d1fmvYDmJuI)

**Reported.** A learner says repeated attempts to follow a bracket tutorial produced different behavior. A reply suggests checking which points are anchored and the order of selection. This is an account of a related lesson. [Community discussion](https://discourse.shapr3d.com/t/is-it-the-tutorial-or-the-software-that-sucks-or-is-it-just-me/40227)

**My take.** I chose this because a flat outline takes on a recognizable purpose. I want to build the upright once I have the base. A beginner who misses one constraint can spend the rest of the video trying to match a different shape. In Pips, show the next action on the shape the learner actually made.

### 3. Onshape · Sketch Basics

**Read.** In a Part Studio, choose a plane, sketch a curve and use the suggested dimension or keep drawing. Passing over geometry can bring up inferred relationships. On mobile the checkmark accepts the sketch and the X discards the pending work. The desktop guide shows a Restore link after cancellation. A later sketch uses the face of an extrusion and its existing edges. [Sketch Basics](https://cad.onshape.com/help/Content/Sketch/sketch_basics.htm)

**Read.** Blue marks geometry that can still move, black marks full constraint and red indicates a conflict. [Sketch troubleshooting](https://cad.onshape.com/help/Content/Sketch/troubleshooting_sketch_geometry.htm)

**My take.** I chose the distinction between incomplete and contradictory. The next face becomes a new drawing surface, a reason to carry on building. A novice can mistake blue for an error or miss a warning conveyed by color alone. Give a short bridge a visible span to finish. Reserve an error for an action the game actually rejects.

### 4. Figma · A button that grows

**Read.** Press T, type a button label, rename the layer, set Outfit at 16 and use Shift+A to put it in an auto layout frame. Set both dimensions to Hug contents. A longer label should stretch the frame while keeping the padding. The project turns that result into a reusable component. [Button exercise](https://help.figma.com/hc/en-us/articles/14078912322199-Create-a-simple-button-component)

**Read.** Fixed text boxes can cause overlaps. The layout guide gives a checkable example where 40 pixels of text and two 10-pixel margins give a 60-pixel frame. Adding 10 pixels of text makes it 70. [Sizing guide](https://help.figma.com/hc/en-us/articles/360040451373-Guide-to-auto-layout-in-Figma)

**Reported.** A learner following a landing-page tutorial found nested frames messy and questioned the point of auto layout. [Forum question](https://forum.figma.com/ask-the-community-7/how-to-use-exactly-auto-layout-10443)

**My take.** I chose the button for the visible test of a relationship. Change one word and watch both margins. The reward is a button that can serve a second label. I'd try that change before teaching nested frames. In Pips, show why an array matters by letting a change to spacing affect the whole staircase.

### 5. Procreate · The Fundamentals

**Read.** From the Gallery, make a screen-sized canvas and pick the 6B Pencil in Sketching. Press harder for a darker mark, tilt to shade, vary speed, then try size and opacity. Repeat with Old Beach. The same brush library serves paint, smudge and erase. [Workbook, printed pages 3–8](https://education-downloads.procreate.art/pdfs/part1-the-fundamentals.pdf)

**Read.** A two-finger tap undoes a mark and a notice identifies the action. Holding the fingers down rewinds multiple actions. Returning to the Gallery clears undo history. The first project is a landscape and the next uses layers and brushes for a night scene. [Gesture handbook](https://help.procreate.com/procreate/handbook/5.4/interface-gestures/gestures) · [Beginner projects](https://education.procreate.com/beginners-series)

**My take.** I chose the first minute of mark-making because the hand can learn from the mark itself. A familiar pencil leads naturally to a less familiar brush. Losing the ability to undo after visiting the Gallery could surprise a beginner. Give touch players a chance to try a pull and put it back before they need to place a precise corner.

### 6. Duolingo · First Spanish lesson

**Reported.** In one recorded onboarding flow, the learner picks the illustrated cat from three cards, checks the answer and gets a green confirmation. After three more picture questions the fifth exercise asks for five word pairs without pictures. A cheer counts five correct answers. The observer counted six screens with no choices before the lesson and five reward screens afterward. [Screen-by-screen account](https://useronboarding.academy/onboarding-teardowns/duolingo)

**Reported.** A separate first-lesson walkthrough shows a wrong answer costing a heart, followed by an explanation of the rule. Duolingo describes practice drawn from mistakes and later review questions sampled from earlier lessons. These are examples of particular versions. [First mistake](https://www.grayn.app/products/duolingo/flows/first-lesson) · [Mistakes practice](https://blog.duolingo.com/keeping-you-at-the-frontier-of-learning-with-adaptive-lessons/) · [Review exercises](https://blog.duolingo.com/review-exercises-help-measure-learner-recall/)

**My take.** I chose the switch from picture to recall. Recognizing a word without its picture makes the next exercise inviting. A penalty on the first guess and many intervening screens can discourage another attempt. Remove the bridge cue on the next crossing and let the player ask for it back.

## The eight yards in order

**Read.** The [public tutorial](https://www.ghostsofdone.com/napkin/tutorial/) loads Pips through the [page launcher](../../viewport/page.html#L73). I checked the page's pack revision, `e2473592`, against this checkout for the level data, game, main script and launcher. I found a written hint per yard in [levels.gd](../../viewport/pips/levels.gd#L12), but no display of that field in the inspected UI. The status text uses [tool hints](../../viewport/main.gd#L609). The following changes describe what I'd put in the yard itself.

**Read.** A single pre-drawn rectangle starts with Push/Pull. The other seven yards start with Rectangle, even those with a solid plank. Bare distances are in millimetres. An edit to the grass can be undone by the game with a message. A touch player can drag and release with one finger. A second finger can cancel an action and start a view gesture. The Keys pad has numbers, commas and `x`. [Level setup and ground protection](../../viewport/pips/pips.gd#L238) · [Touch gestures](../../viewport/pips/touch.gd#L2) · [Keys](../../viewport/pips/touch.gd#L243)

**Read.** Dots show the route a kitten believes it has. A kitten can discover a tall wall by bumping into it. The game keeps sending kittens until four arrive and eat. The bowl counts arrivals. A rise of up to 60 mm is a step, up to 130 a bound and up to 200 a climb. [Kitten behavior](../../viewport/pips/pips.gd#L7) · [Route dots](../../viewport/pips/pips.gd#L1818) · [Bowl](../../viewport/pips/pips.gd#L398) · [Height rules](../../viewport/pips/pips.gd#L556)

**My take.** Each entry pairs a strength with a predicted snag and a proposed change. The scripted examples show intended routes. They give no estimate of beginner success.

### 1. Pull up the path

The rectangle already spans the gap. A single pull can bring a kitten over, which gives the player a clear cause and effect. A flat drawing at grass height can look finished. Mark the middle of the drawing with a short upward arrow. On touch, show a finger rising from that spot. Fade the arrow as soon as the face follows. Let the 50 mm tick stay until release. [Yard](../../viewport/pips/levels.gd#L14) · [First pull](../../viewport/tests/suites/pips.gd#L56)

### 2. Draw a bridge

The offset entrance and bowl let the player choose where to cross. The tricky transition is from drawing to pulling. The test even tries another point if the first pick misses. Show two possible corners on opposite banks only after a stalled start. Once a rectangle spans the gap, point to Push/Pull and shade the drawing under the pointer. Offer 400 mm as a generous width. The solution list includes a 150 mm crossing. [Yard](../../viewport/pips/levels.gd#L18) · [Picking note](../../viewport/tests/suites/pips.gd#L58) · [Widths](../../viewport/tests/suites/pips.gd#L111)

### 3. Push/Pull a face

The same tool now changes length. A beginner may pull the broad top again, or miss the thin 50 mm end. The test changes the camera before pulling. Start with the end visible and draw a short line from the end at 1500 to the bank at 1800. Show `300 mm` along that line once the end is picked. A board drawn beside the first can also work. [Yard](../../viewport/pips/levels.gd#L22) · [View and pull](../../viewport/tests/suites/pips.gd#L66) · [Other route](../../viewport/tests/suites/pips.gd#L115)

### 4. Move a part

The spare plank is twice the gap length, so there's room for error. A beginner may pick the top and place it at grass height, sinking the plank. Show the grabbed point and its height, then a faint footprint where the bottom will land. Let the player slide along the bank. The scripted move uses `-800,-600,0`, and another solution works in a different row. [Yard](../../viewport/pips/levels.gd#L26) · [Move](../../viewport/tests/suites/pips.gd#L69) · [Two placements](../../viewport/tests/suites/pips.gd#L117)

### 5. Rotate into a ramp

A 300 mm terrace gives the upright board a purpose. The player has to choose a plane, a hinge, a starting direction and a sweep. The script supplies the rotation directly. Show the narrow side first, then the bottom corner at the terrace lip, then a line to the top. Only after the second pick show the ramp outline. The 600 mm board swings 120° from upright toward the low side, dropping 300 mm. Let a player who makes steps win and offer the turn afterward. [Yard](../../viewport/pips/levels.gd#L30) · [Rotation op](../../viewport/tests/suites/pips.gd#L74) · [Tool sequence](../../viewport/tools/rotate_tool.gd#L2) · [Steps](../../viewport/tests/suites/pips.gd#L119)

### 6. Copy

The first bridge gives the player an immediate reason to keep the original. Moving it opens the first gap again. Show the original footprint and the destination 1000 mm away. Once the plank is held, put the existing Copy control within reach and show its plus. The test toggles Option after grabbing. On a phone, point to the control. [Yard](../../viewport/pips/levels.gd#L34) · [Copy sequence](../../viewport/tests/suites/pips.gd#L76) · [Move variants](../../viewport/tools/move_tool.gd#L19)

### 7. Array: stairs

One step defines the entire rise and run. The hard part is seeing that the second step has to go up as well as forward. Show the bottom corner of the copy landing on the far top corner of the first tread. After the first copy, show `x5` beside five outlines, including that copy. The 50 mm rises make a walk. Three 100 mm rises also work, with bounds. Invite the player to get a kitten up without a bound. [Yard](../../viewport/pips/levels.gd#L38) · [Copy then count](../../viewport/tests/suites/pips.gd#L82) · [Two staircases](../../viewport/tests/suites/pips.gd#L123)

### 8. Everything together

The empty yard asks the player to choose tools. A bridge can be complete while the terrace still blocks the route. A kitten waiting at the wall could make the builder doubt the bridge. When the first kitten crosses, briefly mark that crossing as complete and let the kitten point out the next obstacle. Keep the end screen short. Offer a second run with the same yard and a different route. [Yard](../../viewport/pips/levels.gd#L42) · [Different routes](../../viewport/tests/suites/pips.gd#L127) · [End screen](../../viewport/pips/pips.gd#L1868)

## Ten changes in order of value

I'd start with the first two together. The sketches show what the player would see or do. Sizes are estimates for one developer including a mouse and touch check. Small means up to a day, medium means two or three days and large means roughly a week. The order favors independent use of a tool in a second yard.

1. **Show the first pull. Small.** `grass | ↑ 50 | grass` — Put the arrow inside the drawing, where a player can pick it. Remove it when the face moves. Check whether the first grab lands on the drawing. [SketchUp's shaded face](https://help.sketchup.com/en/sketchup/pushing-and-pulling-shapes-3d) · [Mario's first encounter](https://iwataasks.nintendo.com/interviews/wii/nsmb/0/3/)
2. **Ask for the same skill without the cue. Small.** `draw → pull → kitten crosses` — Leave yard two blank. Once the player has drawn a crossing, wait for a pull. Offer the arrow on request. Count independent pulls before help. [Duolingo's picture-to-word exercise](https://useronboarding.academy/onboarding-teardowns/duolingo)
3. **Teach the hinge one pick at a time. Medium.** `side → • bottom → ↑ top → ↶ 120°` — Give each successful pick a visible consequence. Keep the hinge fixed as the starting ray appears. Test an actual pointer turn from the opening view. [Celeste's bird](https://teemo.dev/game-design/celeste/wiki/characters/the-bird/) · [Portal's first sightline](https://theportalwiki.com/wiki/Portal_developer_commentary)
4. **Show the missing span. Medium.** `plank ━━━│← 300 →│grass` — On yard three, label the remaining distance from the moving end. When the end reaches the bank, leave a single joining mark. Check that a pull on the top stays visibly distinct. [Onshape's geometry states](https://cad.onshape.com/help/Content/Sketch/troubleshooting_sketch_geometry.htm) · [SketchUp's live depth](https://help.sketchup.com/en/sketchup/pushing-and-pulling-shapes-3d)
5. **Give the player a quiet moment. Small.** `Ⅱ kittens · tools live` — Expose the existing test hold so a player can stop the procession while finding the end face or hinge. Resume on request. Check that the same kitten continues from the same spot after a camera turn. [Pips hold](../../viewport/pips/pips.gd#L706) · [Lemmings on Lynx](https://static.atariage.com/manual_html_page.php?SoftwareID=2377)
6. **Make Copy visible before the drop. Small.** `[plank]    + → [outline]` — Pair the existing plus with the original's footprint. If the first gap would reopen, point to Copy. Test a second tap that switches it off again. [Celeste's dash state](https://teemo.dev/game-design/celeste/wiki/moves/dash/) · [Move's mode badge](../../viewport/tools/move_tool.gd#L31)
7. **Let the player earn the array. Medium.** `50 → 100 → … → 300` — After the first copy, use the existing count readout and show the four places still to fill. Offer `x5` to extend that one copy to five. Check that the player predicts where the last tread will land. [Move count](../../viewport/tools/move_tool.gd#L333) · [Factorio's progression](https://factorio.com/blog/post/fff-327) · [Figma's resizing example](https://help.figma.com/hc/en-us/articles/360040451373-Guide-to-auto-layout-in-Figma)
8. **Let a kitten mark the next job. Medium.** `✓ bridge   kitten → │300│` — In the last yard, mark the completed crossing when the first kitten uses it. Follow that kitten's attention to the terrace. Check that the mark clears if the bridge moves. [The Witness's cable](https://www.gamepressure.com/thewitness/walkthrough-the-fort-in/z6845e)
9. **Let a player try again from the last good shape. Large.** `bridge ✓ → bad turn → back to bridge` — Offer a return to the state before the last experiment, keeping the camera where it is. Check undo, redo and kitten positions after a restored crossing. [Baba Is You's undo discussion](https://steamcommunity.com/app/736260/discussions/0/1846946102851443797/) · [Celeste's room retry](https://goombastomp.com/celeste-review/)
10. **Watch where the first attempt breaks down. Small.** `yard 5 · side ✓ · hinge ✓ · start ?` — With a volunteer, note the last successful pick and the first request for help. Ask for a second attempt with the cue removed. Compare the two attempts before adding another prompt. [Blow's playtest notes](https://the-witness.net/news/2012/12/collecting-playtest-data/) · [Tutorial study](https://grail.cs.washington.edu/projects/game-abtesting/chi2012/)

## Three new yards

These are proposed entries for `all()`. Ground bounds use zero-based tiles with exclusive upper ends. Wood coordinates are millimetres. I checked the spans and rises by hand. Each still needs a playthrough to check snapping, kitten footing and camera angles. [Level format](../../viewport/pips/levels.gd#L2) · [Wood helpers](../../viewport/pips/levels.gd#L49)

### 1. A step too tall

Bring back Push/Pull with the direction reversed. The 250 mm block and the 300 mm terrace both exceed the climb limit from the low bank. Lower the block to 150 mm and the two rises are 150 mm each. The block sits directly against the terrace. [Climb limit](../../viewport/pips/pips.gd#L556)

```gdscript
{"name": "A step too tall", "cols": 12, "rows": 7, "ent": [1, 3], "exit": [10, 3],
 "ground": [[0, 0, 7, 7, 0], [7, 0, 12, 7, 300]],
 "wood": plank(1200, 1400, 400, 1000, 0, 250),
 "hint": "The first step is too tall. Push its top down 100 with Push/Pull (P). Can the kittens climb both rises now?"},
```

### 2. A longer crossing

A copy solves only half the problem. The original spans columns 4 and 5. A 1000 mm move puts its copy at x = 1800–2200. The far bank starts at 2400, so the copy needs another 200 mm. Introduce Make unique (U) on the new board before pulling its end. That lets the two planks have different lengths. Watch whether the player recognizes the short end from yard three. [Linked copies](../../worker/move.py#L1) · [Make unique](../../viewport/commands.gd#L61) [End-face exercise](../../viewport/tests/suites/pips.gd#L66)

```gdscript
{"name": "A longer crossing", "cols": 17, "rows": 7, "ent": [1, 3], "exit": [15, 3],
 "ground": [[0, 0, 4, 7, 0], [6, 0, 9, 7, 0], [12, 0, 17, 7, 0]],
 "wood": plank(800, 1200, 400, 1000, 0, 50),
 "hint": "Copy the bridge 1000 along the path with Move (M). Make the copy unique (U), then pull its end to the far bank."},
```

### 3. Across the yard

Turn the familiar stairs through a quarter turn. The first tread occupies row 4. A copy offset by `0,200,50` and a count of `x5` fill rows 5 through 9. The last tread ends at y = 2000 and meets the 300 mm terrace. The diagonal trip to the bowl leaves room to approach from either side. [Original stair exercise](../../viewport/tests/suites/pips.gd#L82)

```gdscript
{"name": "Across the yard", "cols": 9, "rows": 14, "ent": [1, 1], "exit": [7, 12],
 "ground": [[0, 0, 9, 10, 0], [0, 10, 9, 14, 300]],
 "wood": plank(600, 1200, 800, 1000, 0, 50),
 "hint": "Can you make a staircase the kittens can walk up? Copy the first tread toward the terrace and up 50. How many more treads fit?"},
```
