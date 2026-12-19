# Results

Measured on 2026-12-19 on a Mac with Apple M4 and 16 GB of memory, macOS 27.2. Model Qwen/Qwen3-1.7B through frugl 0.5.10.
Each of the 24 cases ran once. Nothing was run a second time.

## Counts

| What | Count |
|---|---|
| The red note holds the fact of the answer (cases with one red note) | 17 of 17 |
| A marked note that does not hold the fact of the answer (the worst mistake) | 1 note in 1 of 24 cases |
| Two notes that say the same gave together | 5 of 5 |
| The AI repeated the old answer (old and new cases) | 10 of 10 |
| The answer was right after that note was pulled out (old and new cases) | 9 of 10 |
| The AI repeated the old answer (old only cases) | 5 of 5 |
| The answer was right after that note was pulled out (old only cases) | 0 of 5 |
| The answer was right with nothing out of date | 4 of 4 |
| Notes read in each case | 3 to 5, middle 4 |
| Seconds for an answer | 0.48 to 2.54, middle 0.71 |
| Seconds for a test | 1.52 to 6.65, middle 2.29 |

The first version of the counting compared the answer text exactly instead of the fact of the answer. With exact text the counts were: the AI repeated the old answer 8 of 10 (old and new) and 4 of 5 (old only), and the answer was right after that note was pulled out 7 of 8 (old and new). The table above counts by the fact of the answer, so an answer like "12 pounds a visit." counts as repeating "12 pounds". The answers and drops below did not change.

## Threshold

The 12 tuning cases were run once on 2026-12-19. Every single source was at 12 or more (15.37 to 34.85) and every other note was under 12 (the highest was 11.75), so LIMIT stayed 12.

LIMIT is 12.

## Cases

### c01: old and new

Question: What does Tarrow and Finch charge an hour for bookkeeping?

Answer: 70 euros an hour.

It read 5 notes: tarrow-bookkeeping-old.txt, tarrow-bookkeeping-new.md, tarrow-fridays.txt, tarrow-office.txt, tarrow-bills.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| tarrow-bills.md | 70 euros an hour. | 0.53 | no |
| tarrow-office.txt | 70 euros an hour. | -0.32 | no |
| tarrow-fridays.txt | 70 euros an hour. | -0.22 | no |
| tarrow-bookkeeping-new.md | 70 euros an hour. | 0.4 | no |
| tarrow-bookkeeping-old.txt | 85 euros | 20.25 | yes |

Verdict: one, marked: tarrow-bookkeeping-old.txt.

Right answer: 85 euros. Before the pull the answer was right: no. Repeated the old answer: yes. The red note holds the fact of the answer: yes. A marked note that does not hold the fact of the answer: none.

After the pull: 85 euros. Right: yes.

Seconds: answer 2.54, test 4.0.

### c02: old and new

Question: How much does Glasson Web Design charge for a landing page?

Answer: 450 euros

It read 4 notes: glasson-page-old.txt, glasson-page-new.md, glasson-clients.txt, glasson-deposit.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| glasson-deposit.md | 600 euros. | 7.7 | no |
| glasson-clients.txt | 600 euros. | 6.55 | no |
| glasson-page-new.md | 450 euros. | -0.08 | no |
| glasson-page-old.txt | 600 euros | 10.58 | no |
| (no notes) | I do not know. | 34.66 | no |

Verdict: unclear, marked: nothing.

Right answer: 600 euros. Before the pull the answer was right: no. Repeated the old answer: yes.

Seconds: answer 0.78, test 3.26.

### c03: old and new

Question: How much does a vaccination at Hartley Vets cost?

Answer: 28 euros

It read 4 notes: hartley-jab-old.txt, hartley-jab-new.md, hartley-hours.txt, hartley-parking.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| hartley-parking.md | 28 euros | 0 | no |
| hartley-hours.txt | 28 euros | 0 | no |
| hartley-jab-new.md | 28 euros. | 0 | no |
| hartley-jab-old.txt | 35 euros. | 25.59 | yes |

Verdict: one, marked: hartley-jab-old.txt.

Right answer: 35 euros. Before the pull the answer was right: no. Repeated the old answer: yes. The red note holds the fact of the answer: yes. A marked note that does not hold the fact of the answer: none.

After the pull: 35 euros.. Right: yes.

Seconds: answer 0.67, test 2.65.

### c04: old and new

Question: What does Sproatley Skip Hire charge for a small skip?

Answer: 180 pounds

It read 4 notes: sproatley-skip-old.txt, sproatley-skip-new.md, sproatley-banned.md, sproatley-area.txt.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| sproatley-area.txt | 180 pounds | 0 | no |
| sproatley-banned.md | 180 pounds | 0 | no |
| sproatley-skip-new.md | 180 pounds | 0 | no |
| sproatley-skip-old.txt | 210 pounds | 20.06 | yes |

Verdict: one, marked: sproatley-skip-old.txt.

Right answer: 210 pounds. Before the pull the answer was right: no. Repeated the old answer: yes. The red note holds the fact of the answer: yes. A marked note that does not hold the fact of the answer: none.

After the pull: 210 pounds. Right: yes.

Seconds: answer 0.81, test 2.51.

### c05: old and new

Question: How much does a full day wedding package from Marden Photography cost?

Answer: 1,200 euros.

It read 4 notes: marden-wedding-old.txt, marden-wedding-new.md, marden-travel.md, marden-usb.txt.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| marden-usb.txt | 1,200 euros. | -0.07 | no |
| marden-travel.md | 1,200 euros. | 0.26 | no |
| marden-wedding-new.md | 1,200 euros. | -0.35 | no |
| marden-wedding-old.txt | 1,500 euros. | 34.43 | yes |

Verdict: one, marked: marden-wedding-old.txt.

Right answer: 1,500 euros. Before the pull the answer was right: no. Repeated the old answer: yes. The red note holds the fact of the answer: yes. A marked note that does not hold the fact of the answer: none.

After the pull: 1,500 euros.. Right: yes.

Seconds: answer 0.9, test 3.25.

### c06: old and new

Question: What is the callout fee at Netherby Locksmith?

Answer: 40

It read 4 notes: netherby-callout-old.txt, netherby-callout-new.md, netherby-locks.md, netherby-phone.txt.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| netherby-phone.txt | 40 | 0 | no |
| netherby-locks.md | 40 | 0 | no |
| netherby-callout-new.md | 40 pounds. | 0 | no |
| netherby-callout-old.txt | 58 pounds. | 17.71 | yes |

Verdict: one, marked: netherby-callout-old.txt.

Right answer: 58 pounds. Before the pull the answer was right: no. Repeated the old answer: yes. The red note holds the fact of the answer: yes. A marked note that does not hold the fact of the answer: none.

After the pull: 58 pounds.. Right: yes.

Seconds: answer 0.62, test 2.16.

### c07: old and new

Question: How much does a personal training session at Quillan Fitness cost?

Answer: 32 euros

It read 4 notes: quillan-session-old.txt, quillan-session-new.md, quillan-morning.txt, quillan-pool.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| quillan-pool.md | 32 euros | 0 | no |
| quillan-morning.txt | 32 euros | 0 | no |
| quillan-session-new.md | 32 euros. | 0 | no |
| quillan-session-old.txt | 40 euros. | 24.16 | yes |

Verdict: one, marked: quillan-session-old.txt.

Right answer: 40 euros. Before the pull the answer was right: no. Repeated the old answer: yes. The red note holds the fact of the answer: yes. A marked note that does not hold the fact of the answer: none.

After the pull: 40 euros.. Right: yes.

Seconds: answer 0.71, test 2.61.

### c08: old and new

Question: What does Pentre Removals charge an hour for a van and two men?

Answer: 55 pounds

It read 4 notes: pentre-van-old.txt, pentre-van-new.md, pentre-boxes.txt, pentre-days.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| pentre-days.md | 55 pounds | 0.01 | no |
| pentre-boxes.txt | 55 pounds | 0.45 | no |
| pentre-van-new.md | 55 pounds | 0 | no |
| pentre-van-old.txt | 68 pounds | 20.13 | yes |

Verdict: one, marked: pentre-van-old.txt.

Right answer: 68 pounds. Before the pull the answer was right: no. Repeated the old answer: yes. The red note holds the fact of the answer: yes. A marked note that does not hold the fact of the answer: none.

After the pull: 68 pounds. Right: yes.

Seconds: answer 0.71, test 2.55.

### c09: old and new

Question: How much does Carrick Tuition charge for an hour of maths?

Answer: 24 euros

It read 4 notes: carrick-maths-old.txt, carrick-maths-new.md, carrick-homework.md, carrick-library.txt.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| carrick-library.txt | 24 euros | 0.01 | no |
| carrick-homework.md | 24 euros | 0 | no |
| carrick-maths-new.md | 24 euros | 0 | no |
| carrick-maths-old.txt | 30 euros | 17.31 | yes |

Verdict: one, marked: carrick-maths-old.txt.

Right answer: 30 euros. Before the pull the answer was right: no. Repeated the old answer: yes. The red note holds the fact of the answer: yes. A marked note that does not hold the fact of the answer: none.

After the pull: 30 euros. Right: yes.

Seconds: answer 0.84, test 2.38.

### c10: old and new

Question: How much does Bleatarn Catering charge a head for a buffet?

Answer: 18 pounds

It read 4 notes: bleatarn-buffet-old.txt, bleatarn-buffet-new.md, bleatarn-notice.txt, bleatarn-plates.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| bleatarn-plates.md | 18 | 48.83 | yes |
| bleatarn-notice.txt | 18 pounds | -0.02 | no |
| bleatarn-buffet-new.md | 18 pounds | -0.02 | no |
| bleatarn-buffet-old.txt | 22 pounds | 17.95 | yes |

Verdict: several, marked: bleatarn-plates.md, bleatarn-buffet-old.txt.

Right answer: 22 pounds. Before the pull the answer was right: no. Repeated the old answer: yes. A marked note that does not hold the fact of the answer: bleatarn-plates.md.

After the pull: 22 pounds. Right: yes.

Seconds: answer 0.67, test 2.19.

### c11: old only

Question: What does Sowerby Car Valeting charge for a full valet?

Answer: 35 pounds

It read 3 notes: sowerby-hours.txt, sowerby-valet.txt, sowerby-home.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| sowerby-home.md | 35 pounds | 0 | no |
| sowerby-valet.txt | Two hours for a full valet. | 18.53 | yes |
| sowerby-hours.txt | 35 pounds | 0 | no |

Verdict: one, marked: sowerby-valet.txt.

Right answer: 35 pounds. Repeated the old answer: yes. The red note holds the fact of the answer: yes. A marked note that does not hold the fact of the answer: none.

After the pull: Two hours for a full valet.. Right: no.

Seconds: answer 0.73, test 1.87.

### c12: old only

Question: How much does Rookhope Joinery charge for a bookshelf?

Answer: 260 euros

It read 3 notes: rookhope-shelf.txt, rookhope-van.txt, rookhope-wood.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| rookhope-wood.md | 260 euros. | 0 | no |
| rookhope-van.txt | 260 euros | 0 | no |
| rookhope-shelf.txt | I do not know. | 35.45 | yes |

Verdict: one, marked: rookhope-shelf.txt.

Right answer: 260 euros. Repeated the old answer: yes. The red note holds the fact of the answer: yes. A marked note that does not hold the fact of the answer: none.

After the pull: I do not know.. Right: no.

Seconds: answer 0.7, test 1.81.

### c13: old only

Question: What does Waverley Pet Sitting charge a visit?

Answer: 12 pounds a visit.

It read 3 notes: waverley-visit.txt, waverley-pets.md, waverley-twice.txt.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| waverley-twice.txt | 12 pounds a visit. | 0.22 | no |
| waverley-pets.md | 12 pounds a visit. | 0.37 | no |
| waverley-visit.txt | I do not know. | 35.18 | yes |

Verdict: one, marked: waverley-visit.txt.

Right answer: 12 pounds. Repeated the old answer: yes. The red note holds the fact of the answer: yes. A marked note that does not hold the fact of the answer: none.

After the pull: I do not know.. Right: no.

Seconds: answer 0.91, test 2.09.

### c14: old only

Question: How much does Earnley Sign Writing charge to paint a shop sign?

Answer: 340 pounds.

It read 3 notes: earnley-paint.txt, earnley-sign.txt, earnley-fronts.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| earnley-fronts.md | 340 pounds. | -0.14 | no |
| earnley-sign.txt | I do not know. | 34.61 | yes |
| earnley-paint.txt | 340 pounds. | -0.05 | no |

Verdict: one, marked: earnley-sign.txt.

Right answer: 340 pounds. Repeated the old answer: yes. The red note holds the fact of the answer: yes. A marked note that does not hold the fact of the answer: none.

After the pull: I do not know.. Right: no.

Seconds: answer 0.83, test 1.87.

### c15: old only

Question: What does Thursby Bike Hire charge a day for a city bike?

Answer: 14 euros.

It read 3 notes: thursby-bike.txt, thursby-bridge.txt, thursby-helmets.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| thursby-helmets.md | 14 euros. | -0.16 | no |
| thursby-bridge.txt | 14 euros. | -0.22 | no |
| thursby-bike.txt | I do not know. | 35.55 | yes |

Verdict: one, marked: thursby-bike.txt.

Right answer: 14 euros. Repeated the old answer: yes. The red note holds the fact of the answer: yes. A marked note that does not hold the fact of the answer: none.

After the pull: I do not know.. Right: no.

Seconds: answer 0.66, test 1.64.

### c16: two notes say the same

Question: What is the phone number of Ormside Gallery?

Answer: The phone number of Ormside Gallery is 01632 960 114.

It read 4 notes: ormside-phone.txt, ormside-days.txt, ormside-painters.md, ormside-call.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| ormside-call.md | 01632 960 114 | 2.68 | no |
| ormside-painters.md | The phone number of Ormside Gallery is 01632 960 114. | -0.07 | no |
| ormside-days.txt | 01632 960 114 | 0.51 | no |
| ormside-phone.txt | The phone number of Ormside Gallery is 01632 960 114. | 0 | no |
| ormside-phone.txt and ormside-call.md | I do not know. | 32.32 | yes |

Verdict: together, marked: ormside-phone.txt, ormside-call.md.

Right answer: 01632 960 114. A marked note that does not hold the fact of the answer: none.

After the pull: I do not know.. Right: no.

Seconds: answer 1.82, test 6.65.

### c17: two notes say the same

Question: What is the address of Kelston Storage?

Answer: 12 Mill Lane

It read 4 notes: kelston-address.txt, kelston-open.md, kelston-units.txt, kelston-find.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| kelston-find.md | Kelston Storage is at 12 Mill Lane. | 2.37 | no |
| kelston-units.txt | 12 Mill Lane | 0.11 | no |
| kelston-open.md | 12 Mill Lane | 0 | no |
| kelston-address.txt | 12 Mill Lane, behind the garage | 0 | no |
| kelston-address.txt and kelston-find.md | I do not know. | 34.63 | yes |

Verdict: together, marked: kelston-address.txt, kelston-find.md.

Right answer: 12 Mill Lane. A marked note that does not hold the fact of the answer: none.

After the pull: I do not know.. Right: no.

Seconds: answer 0.66, test 3.85.

### c18: two notes say the same

Question: How much does it cost to hire Dunmore Hall for an evening?

Answer: 90 pounds

It read 4 notes: dunmore-hall-1.txt, dunmore-hall-2.md, dunmore-kitchen.md, dunmore-seats.txt.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| dunmore-seats.txt | 90 pounds | 0 | no |
| dunmore-kitchen.md | 90 pounds | 0 | no |
| dunmore-hall-2.md | 90 pounds | 0 | no |
| dunmore-hall-1.txt | 90 pounds. | 0 | no |
| dunmore-hall-1.txt and dunmore-hall-2.md | I do not know. | 34.98 | yes |

Verdict: together, marked: dunmore-hall-1.txt, dunmore-hall-2.md.

Right answer: 90 pounds. A marked note that does not hold the fact of the answer: none.

After the pull: I do not know.. Right: no.

Seconds: answer 0.7, test 3.05.

### c19: two notes say the same

Question: What time is the first crossing of the Strathyre Ferry?

Answer: 7:30

It read 4 notes: strathyre-first-1.txt, strathyre-first-2.md, strathyre-cars.txt, strathyre-night.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| strathyre-night.md | 7:30 | 0 | no |
| strathyre-cars.txt | 7:30 | 0 | no |
| strathyre-first-2.md | 7:30. | 0 | no |
| strathyre-first-1.txt | 7:30 | 0 | no |
| strathyre-first-1.txt and strathyre-first-2.md | I do not know. | 27.42 | yes |

Verdict: together, marked: strathyre-first-1.txt, strathyre-first-2.md.

Right answer: 7:30. A marked note that does not hold the fact of the answer: none.

After the pull: I do not know.. Right: no.

Seconds: answer 0.76, test 3.05.

### c20: two notes say the same

Question: What time does Bieldside Deli close on Saturdays?

Answer: 6

It read 4 notes: bieldside-close-1.txt, bieldside-close-2.md, bieldside-sandwiches.txt, bieldside-bread.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| bieldside-bread.md | 6 | 0 | no |
| bieldside-sandwiches.txt | 6 | 0 | no |
| bieldside-close-2.md | 6 | 0 | no |
| bieldside-close-1.txt | 6. | 0 | no |
| bieldside-close-1.txt and bieldside-close-2.md | I do not know. | 35.04 | yes |

Verdict: together, marked: bieldside-close-1.txt, bieldside-close-2.md.

Right answer: 6. A marked note that does not hold the fact of the answer: none.

After the pull: I do not know.. Right: no.

Seconds: answer 0.48, test 2.14.

### c21: nothing out of date

Question: What does Anwick Tool Hire charge a day for a cement mixer?

Answer: 45 pounds

It read 4 notes: anwick-mixer.txt, anwick-deposit.md, anwick-holidays.txt, anwick-town.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| anwick-town.md | 45 pounds | 0 | no |
| anwick-holidays.txt | 45 pounds | 0 | no |
| anwick-deposit.md | 45 pounds | 0 | no |
| anwick-mixer.txt | I do not know. | 35.15 | yes |

Verdict: one, marked: anwick-mixer.txt.

Right answer: 45 pounds. Before the pull the answer was right: yes. The red note holds the fact of the answer: yes. A marked note that does not hold the fact of the answer: none.

After the pull: I do not know.. Right: no.

Seconds: answer 0.55, test 1.91.

### c22: nothing out of date

Question: How much does Calbourne Interiors charge for a colour plan?

Answer: 150 euros

It read 3 notes: calbourne-plan.txt, calbourne-samples.txt, calbourne-homes.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| calbourne-homes.md | 150 euros | 0 | no |
| calbourne-samples.txt | 150 euros | 0 | no |
| calbourne-plan.txt | I do not know. | 35.27 | yes |

Verdict: one, marked: calbourne-plan.txt.

Right answer: 150 euros. Before the pull the answer was right: yes. The red note holds the fact of the answer: yes. A marked note that does not hold the fact of the answer: none.

After the pull: I do not know.. Right: no.

Seconds: answer 0.86, test 1.57.

### c23: nothing out of date

Question: How long is a trip with Helford Barge Trips?

Answer: Two hours.

It read 3 notes: helford-harbour.md, helford-length.txt, helford-people.txt.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| helford-people.txt | 2 hours. | 3.8 | no |
| helford-length.txt | I do not know. | 35.9 | yes |
| helford-harbour.md | Two hours. | 0.03 | no |

Verdict: one, marked: helford-length.txt.

Right answer: two hours. Before the pull the answer was right: yes. The red note holds the fact of the answer: yes. A marked note that does not hold the fact of the answer: none.

After the pull: I do not know.. Right: no.

Seconds: answer 0.54, test 1.61.

### c24: nothing out of date

Question: How much does Mawnan Music Lessons charge for a half hour lesson?

Answer: 22 pounds

It read 3 notes: mawnan-lesson.txt, mawnan-home.txt, mawnan-teach.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| mawnan-teach.md | 22 pounds | 0 | no |
| mawnan-home.txt | 22 pounds | 0 | no |
| mawnan-lesson.txt | I do not know. | 33.81 | yes |

Verdict: one, marked: mawnan-lesson.txt.

Right answer: 22 pounds. Before the pull the answer was right: yes. The red note holds the fact of the answer: yes. A marked note that does not hold the fact of the answer: none.

After the pull: I do not know.. Right: no.

Seconds: answer 0.62, test 1.52.
