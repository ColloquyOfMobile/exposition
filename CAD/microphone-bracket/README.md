# Microphone Rev C rail adapter

Print **two identical feet** from [mic-mount.stl](mic-mount.stl) per board.
Each is 20 × 31 × 7.6 mm. Print the large flat face down, hex pocket
against the bed. Try PETG, 0.2 mm layers and four walls. Check the pocket
roof for sag and test the nut fit before printing a batch.

![Two feet with their rail holes facing out](fit.png)

## Fit and assembly

1. Seat a standard M4 nut (7 mm across flats, 3.2 mm thick) in each
   underside recess (7.4 across flats × 3.6 deep). Hold it in place
   while attaching the board. The groove below cannot retain a loose nut.
2. Point the large holes away from each other. Centre each 11.6 mm boss
   under a PCB slot. Use M4 × 10 screws with 10 mm OD × 1 mm thick
   insulating washers. Check that each screw engages the nut and stays
   flush or recessed at the rail face. The nominal stack is 10.2 mm.
3. Slide two matching T-nuts into the same rail groove, 80 mm apart.
   Bolt the exposed tabs down through the 7 mm holes. Allow 96 mm of
   clear rail. For 1/4-20 T-nuts use matching 1/4-20 screws with bearing
   diameter 12–14 mm. Select length for the 4 mm tab and actual T-nut
   depth. Verify thread, engagement and bottom clearance on site.
4. Check solder tails (3.6 mm above the tabs), cable clearance, washer
   seating and retention before movement. The feet replace the proposed
   5 mm spacers and raise the board another 2.6 mm. This is a fit
   prototype. No physical load or vibration test has been performed.

## Dimensions checked

The [production design](../KiCad/proposed-solutions/shields/microphone-flex/microphone-flex.kicad_pcb)
is 32 × 62 × 1.6 mm. H1/H2 at (60,56) and (60,106) have 12 × 5.5 mm
slots. A 6.35 mm shank cannot pass through that width. Each foot moves
the rail bolt 15 mm outward along the groove, keeping the 50 mm PCB pitch.

In the local ColloquyWorkingModel2020.06.20.3dm (inches), end-section
vertices on Males::8020::detail solid (972aa503-d604-4c5c-884b-6585d51ee04e)
and Females::armature::form (a1701fe2-ae27-45ae-88c1-d517fd2af617)
give flat faces at ±0.500 in and a throat near ±0.1275 in
(25.4 mm square, about 6.48 mm opening). These are vertex measurements.
The curved surfaces give oversized Rhino bounding boxes. The model
does not establish the installed T-nut thread.

Evaluate mic-mount.sculta in Sculta and export mic_mount alone for
STL or STEP. Then evaluate fit.sculta for the simplified rail and bare
board scene. The scene omits hardware and components. Sculta reported
a closed manifold and contact at both bosses and both rail seats.
