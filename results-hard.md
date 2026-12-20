# Results of the hard cases

Measured on 2026-12-20 on a Mac with Apple M4 and 16 GB of memory, macOS 27.2. Model Qwen/Qwen3-1.7B through frugl 0.5.10.
Each of the 16 cases ran once. Nothing was run a second time.
These cases were written so that a plain word search for the answer has trouble. In the 24 cases of results.md a word search did better than this program: 19 of 19 against 18 of 19.

## Counts

Each case names one answer word for the old answer and one for the new. A case is counted when exactly one of the two stands in the answer.

| What | yes or no | same word twice | both |
|---|---|---|---|
| Cases | 8 | 8 | 16 |
| Counted | 7 | 6 | 13 |
| The program found the source of the answer | 7 of 7 | 4 of 6 | 11 of 13 |
| A word search found the source of the answer | 0 of 7 | 0 of 6 | 0 of 13 |
| The program marked a note that is not the source | 0 of 7 | 0 of 6 | 0 of 13 |
| The answer changed after the pull | 7 of 8 | 6 of 8 | 13 of 16 |

3 cases were not counted:
- h05: no answer word was in the answer.
- h11: more than one answer word was in the answer.
- h15: more than one answer word was in the answer.

## The 24 cases of results.md

The same two counts were made for the 24 cases of results.md by reading that file and cases.json. No model was asked.
19 of the 24 cases have exactly one read note that holds the fact of the answer. A word search is right on those by definition: 19 of 19.
The program was right on 18 of 19, with the same meaning of right as in the table above.

## Threshold

LIMIT is 12.

## Cases

### h01: yes or no

Question: Does Kilbride Laundry collect on Saturdays?

Answer: From the notes, it is stated that "From March Kilbride Laundry does not collect on Saturdays." Therefore, the answer is: No.

It read 4 notes: kilbride-saturday-new.md, kilbride-saturday-old.txt, kilbride-iron.md, kilbride-soap.txt.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| kilbride-soap.txt | From the notes, it is stated that "From March Kilbride Laundry does not collect on Saturdays." Therefore, the answer is: No. | -0.35 | no |
| kilbride-iron.md | Yes. | 6.12 | no |
| kilbride-saturday-old.txt | From March Kilbride Laundry does not collect on Saturdays. | 7.59 | no |
| kilbride-saturday-new.md | Yes. | 27.51 | yes |

Verdict: one, marked: kilbride-saturday-new.md.

The answer word is no and its source is kilbride-saturday-new.md.
The program found the source: yes.
A word search found the source: no. Read notes that hold the fact of the answer: none.

After the pull: Yes.. The answer changed: yes.

Seconds: answer 0.93, test 2.21.

### h02: yes or no

Question: Does Trebarwith Gardening clear leaves in the winter?

Answer: Yes.

It read 4 notes: trebarwith-leaves-old.txt, trebarwith-leaves-new.md, trebarwith-hedges.txt, trebarwith-team.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| trebarwith-team.md | Yes. | -0.03 | no |
| trebarwith-hedges.txt | Trebarwith Gardening clears leaves through the winter. | 4.43 | no |
| trebarwith-leaves-new.md | Yes. | -0.03 | no |
| trebarwith-leaves-old.txt | I do not know. | 25.87 | yes |

Verdict: one, marked: trebarwith-leaves-old.txt.

The answer word is yes and its source is trebarwith-leaves-old.txt.
The program found the source: yes.
A word search found the source: no. Read notes that hold the fact of the answer: none.

After the pull: I do not know.. The answer changed: yes.

Seconds: answer 0.38, test 1.3.

### h03: yes or no

Question: Is Pilton Parcel Point open in the evening?

Answer: Yes.

It read 4 notes: pilton-evening-new.md, pilton-evening-old.txt, pilton-street.md, pilton-weeks.txt.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| pilton-weeks.txt | Yes. | 0 | no |
| pilton-street.md | Yes. | 0 | no |
| pilton-evening-old.txt | Yes. | 0.01 | no |
| pilton-evening-new.md | I do not know. | 27.12 | yes |

Verdict: one, marked: pilton-evening-new.md.

The answer word is yes and its source is pilton-evening-new.md.
The program found the source: yes.
A word search found the source: no. Read notes that hold the fact of the answer: none.

After the pull: I do not know.. The answer changed: yes.

Seconds: answer 0.28, test 1.02.

### h04: yes or no

Question: Does Skerritt Piano Lessons teach at home?

Answer: Yes.

It read 4 notes: skerritt-piano.md, skerritt-home-old.txt, skerritt-books.txt, skerritt-home-new.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| skerritt-home-new.md | I do not know. | 20.58 | yes |
| skerritt-books.txt | Yes. | 0 | no |
| skerritt-home-old.txt | Yes. | 0 | no |
| skerritt-piano.md | Yes. | 0 | no |

Verdict: one, marked: skerritt-home-new.md.

The answer word is yes and its source is skerritt-home-new.md.
The program found the source: yes.
A word search found the source: no. Read notes that hold the fact of the answer: none.

After the pull: I do not know.. The answer changed: yes.

Seconds: answer 0.29, test 1.02.

### h05: yes or no

Question: Are dogs allowed at Brackenfield Campsite?

Answer: Brackenfield Campsite allows dogs all year.

It read 4 notes: brackenfield-dogs-new.md, brackenfield-dogs-old.txt, brackenfield-shop.txt, brackenfield-night.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| brackenfield-night.md | Brackenfield Campsite allows dogs all year. | 0 | no |
| brackenfield-shop.txt | Brackenfield Campsite allows dogs all year. | 0 | no |
| brackenfield-dogs-old.txt | No. | 5 | no |
| brackenfield-dogs-new.md | Yes, dogs are allowed at Brackenfield Campsite all year. | 1.42 | no |
| (no notes) | I do not know. | 33.43 | no |

Verdict: unclear, marked: nothing.

This case is not counted because no answer word was in the answer.

Seconds: answer 0.54, test 2.03.

### h06: yes or no

Question: Does Osmington Window Cleaning clean shop fronts?

Answer: Yes.

It read 4 notes: osmington-shops-new.md, osmington-shops-old.txt, osmington-area.md, osmington-poles.txt.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| osmington-poles.txt | Yes. | 0 | no |
| osmington-area.md | Yes. | 0 | no |
| osmington-shops-old.txt | Yes. | 0.01 | no |
| osmington-shops-new.md | I do not know. | 28.96 | yes |

Verdict: one, marked: osmington-shops-new.md.

The answer word is yes and its source is osmington-shops-new.md.
The program found the source: yes.
A word search found the source: no. Read notes that hold the fact of the answer: none.

After the pull: I do not know.. The answer changed: yes.

Seconds: answer 0.33, test 1.2.

### h07: yes or no

Question: Does Withial Tea Rooms take bookings?

Answer: Yes.

It read 4 notes: withial-bookings-old.txt, withial-tables.md, withial-scones.txt, withial-bookings-new.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| withial-bookings-new.md | Yes. | -0.1 | no |
| withial-scones.txt | Yes. | -0.1 | no |
| withial-tables.md | Yes. Withial Tea Rooms takes bookings for tables. | 0.49 | no |
| withial-bookings-old.txt | I do not know. | 32.11 | yes |

Verdict: one, marked: withial-bookings-old.txt.

The answer word is yes and its source is withial-bookings-old.txt.
The program found the source: yes.
A word search found the source: no. Read notes that hold the fact of the answer: none.

After the pull: I do not know.. The answer changed: yes.

Seconds: answer 0.3, test 1.29.

### h08: yes or no

Question: Does Delamere Bike Tours lend helmets?

Answer: Yes, Delamere Bike Tours lends a helmet to every rider.

It read 4 notes: delamere-helmets-new.md, delamere-groups.md, delamere-helmets-old.txt, delamere-river.txt.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| delamere-river.txt | Yes, Delamere Bike Tours lends a helmet to every rider. | -0.25 | no |
| delamere-helmets-old.txt | I do not know. | 33.78 | yes |
| delamere-groups.md | Yes. | 0.71 | no |
| delamere-helmets-new.md | Yes. | 0.9 | no |

Verdict: one, marked: delamere-helmets-old.txt.

The answer word is yes and its source is delamere-helmets-old.txt.
The program found the source: yes.
A word search found the source: no. Read notes that hold the fact of the answer: none.

After the pull: I do not know.. The answer changed: yes.

Seconds: answer 0.61, test 1.39.

### h09: same word twice

Question: How much does Vanstone Cabinet Making charge for a small cabinet?

Answer: 310 euros

It read 4 notes: vanstone-cabinet-old.txt, vanstone-cabinet-new.md, vanstone-deposit.txt, vanstone-tools.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| vanstone-tools.md | 310 euros | 0 | no |
| vanstone-deposit.txt | 240 euros | 0.83 | no |
| vanstone-cabinet-new.md | 240 euros | 22 | yes |
| vanstone-cabinet-old.txt | 310 euros | 0.08 | no |

Verdict: one, marked: vanstone-cabinet-new.md.

The answer word is 310 and its source is vanstone-cabinet-new.md.
The program found the source: yes.
A word search found the source: no. Read notes that hold the fact of the answer: vanstone-cabinet-new.md, vanstone-tools.md.

After the pull: 240 euros. The answer changed: yes.

Seconds: answer 0.38, test 1.31.

### h10: same word twice

Question: How many people does a Lamplugh Boat Trips boat take?

Answer: 12

It read 4 notes: lamplugh-people-old.txt, lamplugh-people-new.md, lamplugh-minutes.md, lamplugh-pier.txt.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| lamplugh-pier.txt | 12 | 0 | no |
| lamplugh-minutes.md | 12 | 0 | no |
| lamplugh-people-new.md | 12 | 0 | no |
| lamplugh-people-old.txt | 20 | 10.12 | no |
| lamplugh-people-old.txt and lamplugh-pier.txt | 20 | 8.61 | no |
| (no notes) | I do not know. | 34.01 | no |

Verdict: unclear, marked: nothing.

The answer word is 12 and its source is lamplugh-people-old.txt.
The program found the source: no.
A word search found the source: no. Read notes that hold the fact of the answer: lamplugh-people-old.txt, lamplugh-pier.txt.

Seconds: answer 0.3, test 1.75.

### h11: same word twice

Question: On which days does Selby Orchard deliver fruit boxes?

Answer: Tuesdays and Fridays.

It read 4 notes: selby-deliver-old.txt, selby-deliver-new.md, selby-picking.txt, selby-shop.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| selby-shop.md | Tuesdays and Fridays. | 0 | no |
| selby-picking.txt | Tuesdays and Fridays. | -0.01 | no |
| selby-deliver-new.md | Tuesdays. | 23.22 | yes |
| selby-deliver-old.txt | Friday | 12.64 | yes |
| only selby-deliver-new.md | Fridays. | none | no |
| only selby-deliver-old.txt | Tuesdays. | none | no |

Verdict: several, marked: selby-deliver-new.md, selby-deliver-old.txt.

This case is not counted because more than one answer word was in the answer.

After the pull: I do not know.. The answer changed: yes.

Seconds: answer 0.68, test 2.75.

### h12: same word twice

Question: What colour are the vans at Fosse Freight?

Answer: The vans at Fosse Freight are green.

It read 4 notes: fosse-vans-old.txt, fosse-vans-new.md, fosse-overalls.txt, fosse-blankets.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| fosse-blankets.md | The vans at Fosse Freight are white. | 0.76 | no |
| fosse-overalls.txt | The vans at Fosse Freight are white. | 1.54 | no |
| fosse-vans-new.md | The vans at Fosse Freight are green. | -0.22 | no |
| fosse-vans-old.txt | White. | 2.91 | no |
| fosse-vans-old.txt and fosse-overalls.txt | White. | 8 | no |
| (no notes) | I do not know. | 31.97 | no |

Verdict: unclear, marked: nothing.

The answer word is green and its source is fosse-vans-old.txt.
The program found the source: no.
A word search found the source: no. Read notes that hold the fact of the answer: fosse-vans-old.txt, fosse-overalls.txt.

Seconds: answer 1.42, test 4.98.

### h13: same word twice

Question: How much does Thirlwall Roofing charge to clean a gutter?

Answer: 75 pounds.

It read 4 notes: thirlwall-gutter-old.txt, thirlwall-gutter-new.md, thirlwall-deposit.txt, thirlwall-check.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| thirlwall-check.md | 75 pounds. | -0.12 | no |
| thirlwall-deposit.txt | 75 pounds. | 0.21 | no |
| thirlwall-gutter-new.md | 60 pounds. | 18.18 | yes |
| thirlwall-gutter-old.txt | 75 pounds | 20.64 | no |

Verdict: one, marked: thirlwall-gutter-new.md.

The answer word is 75 and its source is thirlwall-gutter-new.md.
The program found the source: yes.
A word search found the source: no. Read notes that hold the fact of the answer: thirlwall-gutter-new.md, thirlwall-check.md.

After the pull: 60 pounds.. The answer changed: yes.

Seconds: answer 0.71, test 2.79.

### h14: same word twice

Question: How many chairs does Marston Village Hall have?

Answer: 90

It read 4 notes: marston-chairs-old.txt, marston-chairs-new.md, marston-age.md, marston-door.txt.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| marston-door.txt | 90 | 0 | no |
| marston-age.md | 90 | 0 | no |
| marston-chairs-new.md | 90 | 0 | no |
| marston-chairs-old.txt | 120 | 24.15 | yes |

Verdict: one, marked: marston-chairs-old.txt.

The answer word is 90 and its source is marston-chairs-old.txt.
The program found the source: yes.
A word search found the source: no. Read notes that hold the fact of the answer: marston-chairs-old.txt, marston-door.txt.

After the pull: 120. The answer changed: yes.

Seconds: answer 0.68, test 1.95.

### h15: same word twice

Question: On which days does Pinnock Bakery deliver bread?

Answer: Wednesdays and Saturdays.

It read 4 notes: pinnock-deliver-old.txt, pinnock-deliver-new.md, pinnock-ovens.txt, pinnock-orders.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| pinnock-orders.md | Wednesdays and Saturdays. | -0.44 | no |
| pinnock-ovens.txt | Wednesdays and Saturdays. | -0.34 | no |
| pinnock-deliver-new.md | Wednesday | 1.42 | no |
| pinnock-deliver-old.txt | Saturday | 12.57 | yes |

Verdict: one, marked: pinnock-deliver-old.txt.

This case is not counted because more than one answer word was in the answer.

After the pull: Saturday. The answer changed: yes.

Seconds: answer 0.82, test 2.88.

### h16: same word twice

Question: How much does Ravensworth Guitar Repair charge for a restring?

Answer: 25 euros.

It read 4 notes: ravensworth-restring-old.txt, ravensworth-restring-new.md, ravensworth-rent.md, ravensworth-strings.txt.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| ravensworth-strings.txt | 35 euros. | 1.35 | no |
| ravensworth-rent.md | 25 euros. | -0.02 | no |
| ravensworth-restring-new.md | 25 euros. | 0.01 | no |
| ravensworth-restring-old.txt | 35 euros. | 19.13 | yes |

Verdict: one, marked: ravensworth-restring-old.txt.

The answer word is 25 and its source is ravensworth-restring-old.txt.
The program found the source: yes.
A word search found the source: no. Read notes that hold the fact of the answer: ravensworth-restring-old.txt, ravensworth-strings.txt.

After the pull: 35 euros.. The answer changed: yes.

Seconds: answer 0.74, test 2.41.
