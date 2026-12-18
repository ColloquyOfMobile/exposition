# One-piece 90° microphone mount

Print **one** [mic-mount.stl](mic-mount.stl) per Rev C board.
The 62 mm edge runs along the rail. The component side faces outward,
perpendicular to the mounting face. Flip the bracket end for end on the
rail to face the other way.

![Rear view of the PCB on the rail](fit.png)

## Print and fit

- Print the 62 × 24 mm base flat on the bed with the two ribs up.
  Overall size is 62 × 28 × 27.5 mm. Try PETG, 0.2 mm layers and four
  perimeters. Check the horizontal 4.5 mm bores for sag.
- Set two T-nuts 23 mm apart in one groove. Check their lengths allow
  this spacing. The base is 4 mm thick with 7 mm holes. Use matching
  rail screws (1/4-20 only if confirmed), bearing OD 12–14 mm. Each
  axis is 8 mm from the nearest rib. Verify engagement and bottom
  clearance before tightening.
- Centre the board slots on the uprights, 22 mm above the rail face.
  Fit two M4 × 16 screws from the component side with 10 mm OD × 1 mm
  insulating washers. Hold standard M4 nuts against the rib side using
  an open-ended wrench. The stack is 1 + 1.6 + 8 + 3.2 = 13.8 mm.
  Check the nuts seat flat and secure the fasteners against vibration.
- Check the 6 mm lower edge clearance to the rail face, solder tails,
  module, cables and full motion envelope before operation. The board
  back sits 3.3 mm beyond the side of the centred rail. No physical
  fit, vibration or load test has been performed.

## Dimensions checked

The [production design](../KiCad/proposed-solutions/shields/microphone-flex/microphone-flex.kicad_pcb)
is 32 × 62 × 1.6 mm. H1/H2 at (60,56) and (60,106) have 12 × 5.5 mm
slots. A 6.35 mm shank cannot pass through that width. The two
uprights retain the 50 mm PCB pitch independently of the rail bolts.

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
a closed manifold and contact with both the rail and board.
