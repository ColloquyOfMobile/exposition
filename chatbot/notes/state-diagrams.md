# State diagrams of the units (text version)

Written from the pictures `CAD/Blender/female state diagram.png` and `CAD/Blender/male state diagram.png`, "The Female / Male Units Seek Satisfaction", marked "In Progress, 10/12/22". They describe the intended behaviour, not the current code. Both units have the same three states: Satisfied (the start), Searching for a partner, Engaging with a partner. The system variables are the P drive, the O drive and "have partner".

| From | To | When |
|---|---|---|
| Satisfied | Satisfied | drive <= satisfaction threshold |
| Satisfied | Searching | drive > satisfaction threshold |
| Searching | Searching | drive > threshold and no partner |
| Searching | Engaging | drive > threshold and a partner is found |
| Engaging | Engaging | drive > threshold and still a partner |
| Engaging | Searching | drive > threshold and the partner is lost |
| Engaging | Satisfied | drive <= threshold |

Female: her desire for a satisfying conversation builds up over time. Searching, she moves her body back and forth looking for a light signal, and ignores signals that make no sense or offer a conversation she does not desire. Engaging, she stops her body, wiggles her mirror and sounds out that she is interested. Hearing a confirmation gives her a little satisfaction and lowers her drive. Without confirmation she returns to her search. Completely satisfied, she expresses it in a light show.

Male: searching, he moves his body back and forth broadcasting a light signal with his name and the conversation he desires (O or P), and listens for a sound showing interest. Engaging, he stops his body, asks the bar to stop and lights his energetic beam. Sensing enough light back gives him a little satisfaction and lowers his drive. Without light he returns to his search. Completely satisfied, he expresses it in a sound show.
