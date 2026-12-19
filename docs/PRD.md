# LabWithoutLab AI | Product requirements

## Who needs this?

A teacher has 30 students, 40 minutes and a limited set of classroom materials. The lesson is on air pressure. If the balloons are missing, the teacher needs to know whether another activity fits the same lesson and budget.

## What the teacher should be able to do

1. Select a grade and topic. Enter student count, time available and the maximum extra cost in PKR.
2. Enter quantities for the entire class. In live mode, an optional photo can suggest counts. The teacher corrects the counts, enters water volume in mL and confirms the inventory. No student photos are needed.
3. Specify materials to avoid. Add a unit price only if the teacher has confirmed an item can be purchased.
4. Request an activity, see its materials and cost, then change a quantity and ask the app to check the existing plan again.
5. See a reason if no plan fits. Review the explanation, precautions and student questions. Export the plan and worksheet with a separate teacher answer key.

## How to check the classroom example

Use Grade 7, Air pressure, 30 students, 40 minutes and PKR 200. For a repeatable rehearsal use practice mode. Leave all unit prices blank.

| Test | What changes | Expected behaviour |
|---|---|---|
| First plan | Six bottles, balloons, cups, bowls and paper towels, plus 3,000 mL of water | Six groups, bottle activity, 25 minutes and PKR 0 in extra purchases |
| Replan | Set balloons to zero, confirm and select Replan | The bottle plan fails. The inverted cup plan is available. |
| No alternative | Leave balloons at zero, set cups to zero, confirm and replan | Explain the shortage and do not offer an invalid plan for export. |
| Review | Restore a valid plan and compare the two PDF states | The unreviewed file is a draft. Teacher confirmation is shown only after review. |

The expected outcomes describe a test plan. They are not results from a school trial.

## Scope and limits

- The example catalog contains four activities across air pressure, density and buoyancy, and magnetism. Grade tags support planning only. Local curriculum alignment needs a separate review.
- Practice mode uses fixed classroom examples and makes no AI request. Live mode uses Groq for supported AI tasks. A teacher may skip the photo.
- Groups have up to five students. Inventory is entered for the class. Catalog quantities are per group. A blank price does not make missing materials free.
- The teacher checks actual equipment, local prices, science, suitability and safety. Software checks cannot certify classroom safety.
