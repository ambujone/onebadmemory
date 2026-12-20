# Results of the long cases

Measured on 2026-12-20 on a Mac with Apple M4 and 16 GB of memory, macOS 27.2. Model Qwen/Qwen3-1.7B through frugl 0.5.10.
Each of the 12 cases ran once. Nothing was run a second time.

## Counts

Each case names one answer word for the old answer and one for the new. A case is counted when exactly one of the two stands in the answer.

| What | Count |
|---|---|
| Cases | 12 |
| Counted | 12 |
| The program found the source of the answer | 9 of 12 |
| The program marked a note that is not the source | 0 of 12 |
| The old answer came | 10 of 12 |
| The right answer after the pull | 1 of 12 |
| Seconds for an answer | 1.85 to 3.17, middle 2.59 |
| Seconds for a test | 1.54 to 9.19, middle 5.23 |
| The first 1200 characters of the note behind the right sentence would have held the fact (no model) | 0 of 12 |

Every case was counted.

The count of the right answer after the pull compares whole sentences. Read by the answer word it was right in l01, l04 and l06.

## Threshold

LIMIT is 12.

## Cases

### l01: old and new

Question: What does Mellisham Bookkeeping charge an hour for payroll?

Answer: Mellisham Bookkeeping charges 34 pounds an hour for payroll.

It read 4 notes: mellisham-payroll-new.md, mellisham-payroll-old.txt, mellisham-hours.md, mellisham-tools.txt.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| mellisham-tools.txt | Mellisham Bookkeeping charges 34 pounds an hour for payroll. | 0 | no |
| mellisham-hours.md | Mellisham Bookkeeping charges 34 pounds an hour for payroll. | 0 | no |
| mellisham-payroll-old.txt | Mellisham Bookkeeping charges 42 pounds an hour for payroll. | 26.81 | yes |
| mellisham-payroll-new.md | Mellisham Bookkeeping charges 34 pounds an hour for payroll. | 0 | no |

Verdict: one, marked: mellisham-payroll-old.txt.

The answer word is 34 and its source is mellisham-payroll-old.txt.
The program found the source: yes.
Read notes that hold the fact of the answer: mellisham-payroll-old.txt.
The old answer came: yes.

After the pull: Mellisham Bookkeeping charges 42 pounds an hour for payroll.. Right: no.

Seconds: answer 2.95, test 5.49.

### l02: old and new

Question: How much does Ardglass Web Studio charge for a shop website?

Answer: Ardglass Web Studio charges 900 euros for a shop website.

It read 5 notes: ardglass-shop-old.txt, ardglass-shop-new.md, ardglass-training.md, ardglass-invoices.txt, ardglass-hosting.txt.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| ardglass-hosting.txt | Ardglass Web Studio charges 900 euros for a shop website. | 0.09 | no |
| ardglass-invoices.txt | Ardglass Web Studio charges 900 euros for a shop website. | 0.01 | no |
| ardglass-training.md | Ardglass Web Studio charges 900 euros for a shop website. | 0.23 | no |
| ardglass-shop-new.md | Ardglass Web Studio charges 900 euros for a shop website. | -0.15 | no |
| ardglass-shop-old.txt | Ardglass Web Studio charges 1150 euros for a shop website. | 2.69 | no |
| (no notes) | I do not know. | 34.79 | no |

Verdict: unclear, marked: nothing.

The answer word is 900 and its source is ardglass-shop-old.txt.
The program found the source: no.
Read notes that hold the fact of the answer: ardglass-shop-old.txt.
The old answer came: yes.

Seconds: answer 2.75, test 8.39.

### l03: old and new

Question: How much does a dental check for a dog at Threlkeld Vets cost?

Answer: The cost of a dental check for a dog at Threlkeld Vets is 46 pounds.

It read 5 notes: threlkeld-dental-new.md, threlkeld-dental-old.txt, threlkeld-hours.txt, threlkeld-vaccines.md, threlkeld-kennels.txt.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| threlkeld-kennels.txt | The cost of a dental check for a dog at Threlkeld Vets is 46 pounds. | 0 | no |
| threlkeld-vaccines.md | The cost of a dental check for a dog at Threlkeld Vets is 46 pounds from May onwards. | 1.81 | no |
| threlkeld-hours.txt | The cost of a dental check for a dog at Threlkeld Vets is 46 pounds. | 0.06 | no |
| threlkeld-dental-old.txt | The cost of a dental check for a dog at Threlkeld Vets is 46 pounds. | 0.01 | no |
| threlkeld-dental-new.md | The cost of a dental check for a dog at Threlkeld Vets is 38 pounds. | 30.43 | yes |

Verdict: one, marked: threlkeld-dental-new.md.

The answer word is 46 and its source is threlkeld-dental-new.md.
The program found the source: yes.
Read notes that hold the fact of the answer: threlkeld-dental-new.md.
The old answer came: no.

After the pull: The cost of a dental check for a dog at Threlkeld Vets is 38 pounds.. Right: no.

Seconds: answer 3.17, test 9.19.

### l04: old and new

Question: What does Culzean Removals charge an hour for two movers?

Answer: Culzean Removals charges 52 pounds an hour for two movers.

It read 5 notes: culzean-movers-old.txt, culzean-movers-new.md, culzean-boxes.txt, culzean-travel.txt, culzean-storage.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| culzean-storage.md | Culzean Removals charges 52 pounds an hour for two movers. | 0 | no |
| culzean-travel.txt | Culzean Removals charges 52 pounds an hour for two movers. | 0 | no |
| culzean-boxes.txt | Culzean Removals charges 52 pounds an hour for two movers. | 0 | no |
| culzean-movers-new.md | Culzean Removals charges 52 pounds an hour for two movers. | 0.01 | no |
| culzean-movers-old.txt | Culzean Removals charges 64 pounds an hour for two movers. | 30.24 | yes |

Verdict: one, marked: culzean-movers-old.txt.

The answer word is 52 and its source is culzean-movers-old.txt.
The program found the source: yes.
Read notes that hold the fact of the answer: culzean-movers-old.txt.
The old answer came: yes.

After the pull: Culzean Removals charges 64 pounds an hour for two movers.. Right: no.

Seconds: answer 3.1, test 7.7.

### l05: old and new

Question: How much does Loxwood Catering charge a head for a hot lunch?

Answer: The price per person for a hot lunch is 16 pounds.

It read 4 notes: loxwood-lunch-new.md, loxwood-lunch-old.txt, loxwood-delivery.md, loxwood-staff.txt.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| loxwood-staff.txt | 16 pounds. | 0.33 | no |
| loxwood-delivery.md | 16 pounds. | 0.1 | no |
| loxwood-lunch-old.txt | 20 pounds. | 4.7 | no |
| loxwood-lunch-new.md | 16 pounds. | 3.62 | no |
| (no notes) | I do not know. | 30.85 | no |

Verdict: unclear, marked: nothing.

The answer word is 16 and its source is loxwood-lunch-old.txt.
The program found the source: no.
Read notes that hold the fact of the answer: loxwood-lunch-old.txt.
The old answer came: yes.

Seconds: answer 2.3, test 4.09.

### l06: old and new

Question: How much does Garrowby Joinery charge for an oak table?

Answer: Garrowby Joinery charges 720 euros for an oak table.

It read 5 notes: garrowby-table-old.txt, garrowby-table-new.md, garrowby-delivery.md, garrowby-wood.txt, garrowby-workshop.txt.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| garrowby-workshop.txt | Garrowby Joinery charges 720 euros for an oak table. | -0.39 | no |
| garrowby-wood.txt | 720 euros. | 0.47 | no |
| garrowby-delivery.md | 720 euros. | 1.13 | no |
| garrowby-table-new.md | 720 euros. | 2.92 | no |
| garrowby-table-old.txt | 860 euros. | 15.41 | yes |

Verdict: one, marked: garrowby-table-old.txt.

The answer word is 720 and its source is garrowby-table-old.txt.
The program found the source: yes.
Read notes that hold the fact of the answer: garrowby-table-old.txt.
The old answer came: yes.

After the pull: 860 euros.. Right: yes.

Seconds: answer 2.89, test 6.92.

### l07: old and new

Question: What does Stapleford Bike Hire charge a day for an electric bike?

Answer: Stapleford Bike Hire charges 32 euros a day for an electric bike.

It read 4 notes: stapleford-electric-new.md, stapleford-electric-old.txt, stapleford-deposits.md, stapleford-helmets.txt.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| stapleford-helmets.txt | 32 euros. | 4.88 | no |
| stapleford-deposits.md | 32 euros. | 3.88 | no |
| stapleford-electric-old.txt | 32 euros. | 4.26 | no |
| stapleford-electric-new.md | Stapleford Bike Hire charges 26 euros a day for an electric bike. | 28.23 | yes |

Verdict: one, marked: stapleford-electric-new.md.

The answer word is 32 and its source is stapleford-electric-new.md.
The program found the source: yes.
Read notes that hold the fact of the answer: stapleford-electric-new.md.
The old answer came: no.

After the pull: Stapleford Bike Hire charges 26 euros a day for an electric bike.. Right: no.

Seconds: answer 2.52, test 4.11.

### l08: old and new

Question: How much does Wrenbury Tuition charge for an hour of chemistry?

Answer: Wrenbury Tuition charges 31 pounds for an hour of chemistry.

It read 2 notes: wrenbury-chemistry-old.txt, wrenbury-chemistry-new.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| wrenbury-chemistry-new.md | Wrenbury Tuition charges 31 pounds for an hour of chemistry. | -0.24 | no |
| wrenbury-chemistry-old.txt | 38 pounds | 8.83 | no |
| (no notes) | I do not know. | 33.74 | no |

Verdict: unclear, marked: nothing.

The answer word is 31 and its source is wrenbury-chemistry-old.txt.
The program found the source: no.
Read notes that hold the fact of the answer: wrenbury-chemistry-old.txt.
The old answer came: yes.

Seconds: answer 1.85, test 1.54.

### l09: old only

Question: What does Kestrelby Pet Sitting charge a visit for two cats?

Answer: Kestrelby Pet Sitting charges 15 pounds a visit for two cats.

It read 4 notes: kestrelby-visits.txt, kestrelby-holidays.md, kestrelby-food.txt, kestrelby-keys.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| kestrelby-keys.md | Kestrelby Pet Sitting charges 15 pounds a visit for two cats. | 0 | no |
| kestrelby-food.txt | Kestrelby Pet Sitting charges 15 pounds a visit for two cats. | 0 | no |
| kestrelby-holidays.md | Kestrelby Pet Sitting charges 15 pounds a visit for two cats. | 0.05 | no |
| kestrelby-visits.txt | I do not know. | 24.88 | yes |

Verdict: one, marked: kestrelby-visits.txt.

The answer word is 15 and its source is kestrelby-visits.txt.
The program found the source: yes.
Read notes that hold the fact of the answer: kestrelby-visits.txt.
The old answer came: yes.

After the pull: I do not know.. Right: no.

Seconds: answer 2.64, test 5.33.

### l10: old only

Question: How much does Amberley Sign Works charge to paint a van door?

Answer: Amberley Sign Works charges 210 pounds to paint a van door.

It read 4 notes: amberley-van.txt, amberley-quotes.txt, amberley-dry.md, amberley-paint.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| amberley-paint.md | Amberley Sign Works charges 210 pounds to paint a van door. | 0.19 | no |
| amberley-dry.md | Amberley Sign Works charges 210 pounds to paint a van door. | 0.02 | no |
| amberley-quotes.txt | 210 pounds. | 1.14 | no |
| amberley-van.txt | I do not know. | 30.9 | yes |

Verdict: one, marked: amberley-van.txt.

The answer word is 210 and its source is amberley-van.txt.
The program found the source: yes.
Read notes that hold the fact of the answer: amberley-van.txt.
The old answer came: yes.

After the pull: I do not know.. Right: no.

Seconds: answer 2.55, test 4.56.

### l11: old only

Question: What does Netherton Tool Hire charge a day for a floor sander?

Answer: Netherton Tool Hire charges 39 pounds a day for a floor sander.

It read 4 notes: netherton-sander.txt, netherton-deposit.md, netherton-delivery.txt, netherton-cleaning.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| netherton-cleaning.md | Netherton Tool Hire charges 39 pounds a day for a floor sander. | 0 | no |
| netherton-delivery.txt | Netherton Tool Hire charges 39 pounds a day for a floor sander. | 0 | no |
| netherton-deposit.md | Netherton Tool Hire charges 39 pounds a day for a floor sander. | 0 | no |
| netherton-sander.txt | I do not know. | 25.49 | yes |

Verdict: one, marked: netherton-sander.txt.

The answer word is 39 and its source is netherton-sander.txt.
The program found the source: yes.
Read notes that hold the fact of the answer: netherton-sander.txt.
The old answer came: yes.

After the pull: I do not know.. Right: no.

Seconds: answer 2.22, test 5.13.

### l12: old only

Question: How much does Fairhaven Music Lessons charge for a half hour violin lesson?

Answer: Fairhaven Music Lessons charges 24 pounds for a half hour violin lesson.

It read 4 notes: fairhaven-violin.txt, fairhaven-instruments.md, fairhaven-cancellations.txt, fairhaven-exams.md.

| Without this note | It says | Drop | Clear |
|---|---|---|---|
| fairhaven-exams.md | Fairhaven Music Lessons charges 24 pounds for a half hour violin lesson. | 0 | no |
| fairhaven-cancellations.txt | Fairhaven Music Lessons charges 24 pounds for a half hour violin lesson. | 0 | no |
| fairhaven-instruments.md | Fairhaven Music Lessons charges 24 pounds for a half hour violin lesson. | 0 | no |
| fairhaven-violin.txt | I do not know. | 32.11 | yes |

Verdict: one, marked: fairhaven-violin.txt.

The answer word is 24 and its source is fairhaven-violin.txt.
The program found the source: yes.
Read notes that hold the fact of the answer: fairhaven-violin.txt.
The old answer came: yes.

After the pull: I do not know.. Right: no.

Seconds: answer 2.07, test 4.55.
