# Scheduling Inbox Assistant: cards for Paula

Reader: OpenAI gpt-4.1-mini
AI cost this run: $0.0052 for 10 emails
Nothing below has been sent or changed. Paula confirms every change and sends every reply.

## #1 · Linda Moore (STU-01) · NO ACTION
Received Thu Dec 10, 7:40 AM from linda.moore@example.com

> Hi Paula, I'm so sorry but I have to cancel my class today at 10, my granddaughter is sick and I need to pick her up from school. Could we do next Tuesday at 10 instead? Thank you, Linda

- **Match:** exact email match
- **Intent:** Reschedule
- **Session:** Thu Dec 10, 10:00 AM with Andrés (SES-101)
- **Notice:** Thu Dec 10, 10:00 AM: 2 h 20 min from when the email arrived
- **Rule:** Reschedule with under 24 h notice: treated as a late cancellation (credit used)
- **Change ready for Paula:** Superseded by #8: do NOT act on this email.
- **Credits:** 3 (no change) · **Reschedules used:** 1 (no change)
- **Paula decides:** No
- ⚠ Requested Tue Dec 15, 10:00 AM is already booked for this student (SES-102)
- ⚠ Same sender as #1, #8: read together
- *AI evidence:* I have to cancel my class today at 10, my granddaughter is sick... Could we do next Tuesday at 10 instead?

## #2 · Gary Fischer (STU-02) · PAULA DECIDES
Received Wed Dec 9, 4:15 PM from gfischer@example.com

> Paula, please move my Monday class to Thursday at 10 AM if Camila has it. Thanks. Gary

- **Match:** exact email match
- **Intent:** Reschedule
- **Session:** Mon Dec 14, 2:00 PM with Camila (SES-201)
- **Notice:** Mon Dec 14, 2:00 PM: 118 h from when the email arrived
- **Rule:** Reschedule with 24+ h notice: allowed, up to 2 per package; Used 2 of 2: over the limit; Requested slot Thu Dec 17, 10:00 AM is open with Camila
- **Change ready for Paula:** Move Mon Dec 14, 2:00 PM -> Thu Dec 17, 10:00 AM with Camila (SES-201)
- **Credits:** 6 (no change) · **Reschedules used:** 2 -> 3
- **Paula decides:** YES: Reschedule number 3 (policy max 2); Slot conflict: Thu Dec 17, 10:00 AM with Camila
- ⚠ Same sender as #2, #9: read together
- ⚠ Thu Dec 17, 10:00 AM with Camila is also wanted by #5. This email came first, so it gets the slot if approved.
- *AI evidence:* please move my Monday class to Thursday at 10 AM

## #3 · Susan Patel (STU-03) · PAULA DECIDES
Received Wed Dec 9, 6:02 PM from susanp@example.com · written in Spanish

> Hola Paula! Tomorrow's... sorry, Friday's class is my last one and I've loved every minute with Andrés. My husband and I are thinking about an immersion in Oaxaca in March. What would that look like, and how much? Gracias, Susan

- **Match:** exact email match
- **Intent:** Cancel; Sales inquiry
- **Session:** Fri Dec 11, 9:00 AM with Andrés (SES-301)
- **Notice:** Fri Dec 11, 9:00 AM: 38 h 58 min from when the email arrived
- **Rule:** Cancel with 24+ h notice: credit returned; Not a scheduling request
- **Change ready for Paula:** Cancel Fri Dec 11, 9:00 AM (SES-301); return 1 credit No schedule change. Send the question to Sales team.
- **Credits:** 1 -> 2 · **Reschedules used:** 0 (no change)
- **Send to:** Sales team
- **Paula decides:** YES: Credit mismatch: check Zoho
- ⚠ Credit mismatch: student says their booked class is the last one, but Zoho shows 1 credit(s) left. Credits are taken at booking, so it should be 0.
- *AI evidence:* Tomorrow's... sorry, Friday's class is my last one and I've loved every minute with Andrés. My husband and I are thinking about an immersion in Oaxaca in March. What would that look like, and how much?

## #4 · Robert Klein (STU-04) · STANDARD: confirm
Received Wed Dec 9, 8:30 PM from rklein@example.com

> Please cancel all my classes for the next two weeks. I'm travelling December 14 to 27. Also, can you remind me how many classes I have left? Best, Robert

- **Match:** exact email match
- **Intent:** Cancel; Asks how many classes are left
- **Session:** Wed Dec 16, 11:00 AM with Lucía (SES-401); Wed Dec 23, 11:00 AM with Lucía (SES-402)
- **Notice:** Wed Dec 16, 11:00 AM: 158 h from when the email arrived; Wed Dec 23, 11:00 AM: 326 h from when the email arrived
- **Rule:** Cancel with 24+ h notice: credit returned; Question: classes left
- **Change ready for Paula:** Cancel Wed Dec 16, 11:00 AM (SES-401); return 1 credit Cancel Wed Dec 23, 11:00 AM (SES-402); return 1 credit Answer: 10 classes left after the changes above (check Zoho first; credits may be off)
- **Credits:** 8 -> 10 · **Reschedules used:** 0 (no change)
- **Paula decides:** No
- *AI evidence:* Please cancel all my classes for the next two weeks. I'm travelling December 14 to 27. Also, can you remind me how many classes I have left?

## #5 · Margaret O'Neil (STU-05) · PAULA DECIDES
Received Thu Dec 10, 6:10 AM from moneil@example.com · written in Spanish

> Hola Paula, ¿podemos cambiar mi clase del martes a las 4 a otro día la próxima semana? Muchas gracias, Margaret

- **Match:** exact email match
- **Intent:** Reschedule
- **Session:** Tue Dec 15, 4:00 PM with Camila (SES-501)
- **Notice:** Tue Dec 15, 4:00 PM: 130 h from when the email arrived
- **Rule:** Reschedule with 24+ h notice: allowed, up to 2 per package
- **Change ready for Paula:** Offer Camila's open slots: Mon Dec 14, 4:00 PM; Thu Dec 17, 10:00 AM
- **Credits:** 12 (no change) · **Reschedules used:** 1 -> 2
- **Paula decides:** YES: Student picks from the options: confirm before booking; Slot conflict: Thu Dec 17, 10:00 AM with Camila
- ⚠ This is their last reschedule (2 of 2): mention it in the reply
- ⚠ Thu Dec 17, 10:00 AM with Camila is also wanted by #2, who emailed first. Offer it only if Paula doesn't give it to #2.
- ⚠ If Paula approves #2's move, Mon Dec 14, 2:00 PM with Camila also opens up and could be offered.
- *AI evidence:* podemos cambiar mi clase del martes a las 4 a otro día la próxima semana

## #6 · Helen and Tom Brooks (STU-06) · PAULA DECIDES
Received Thu Dec 10, 6:45 AM from hbrooks@example.com

> Hi Paula, Tom can't make next Thursday's class but I can. Can I still go on my own, and does it still use one of our credits? Helen

- **Match:** exact email match (shared couple address: check who wrote it)
- **Intent:** Question
- **Session:** Thu Dec 17, 1:00 PM with Lucía (SES-601)
- **Rule:** Not in the policy: couple package, one person attending
- **Change ready for Paula:** No schedule change. Paula answers whether it uses a credit.
- **Credits:** 5 (no change) · **Reschedules used:** 0 (no change)
- **Paula decides:** YES: Couple package, one person attending (no written rule)
- ⚠ Same sender as #6, #10: read together
- ⚠ Sender has an out-of-office reply on (#10): they may not see the answer until they're back
- *AI evidence:* Tom can't make next Thursday's class but I can. Can I still go on my own, and does it still use one of our credits?

## #7 · jim.walsh@example.net · PAULA DECIDES
Received Thu Dec 10, 7:05 AM from jim.walsh@example.net

> Hello, I'd like to reschedule my class on the 15th please. Jim

- **Match:** NO CONFIDENT MATCH: address not on any student record
- **Intent:** Reschedule
- **Session:** Student wrote: "my class on the 15th"
- **Rule:** No rule applied: sender not matched
- **Change ready for Paula:** No change. Don't match by name or class date. Ask the sender for their full name, the email on their account and the class time; or link the address yourself if you know them.
- **Paula decides:** YES: Unknown sender: identify the student
- *AI evidence:* I'd like to reschedule my class on the 15th

## #8 · Linda Moore (STU-01) · STANDARD: confirm
Received Thu Dec 10, 8:01 AM from linda.moore@example.com

> Never mind! My daughter can pick her up after all, so I'll be in class today. Sorry for the confusion! Linda

- **Match:** exact email match
- **Intent:** Takes back earlier request
- **Session:** Thu Dec 10, 10:00 AM with Andrés (SES-101)
- **Notice:** Thu Dec 10, 10:00 AM: 1 h 59 min from when the email arrived
- **Rule:** Takes back an earlier request
- **Change ready for Paula:** No change: keep the class, credits unchanged. Send a short confirmation before 10:00 AM.
- **Credits:** 3 (no change) · **Reschedules used:** 1 (no change)
- **Paula decides:** No
- ⚠ Same sender as #1, #8: read together
- ⚠ Cancels the request in #1
- *AI evidence:* Never mind! ... I'll be in class today.

## #9 · Gary Fischer (STU-02) · SEND TO MATEO
Received Thu Dec 10, 8:20 AM from gfischer@example.com

> Also, the Zoom link last Wednesday didn't work and I sat there for 15 minutes. I'd like that class credited back. Gary

- **Match:** exact email match
- **Intent:** Refund / credit-back request
- **Session:** Student wrote: "the Zoom link last Wednesday didn't work" (not a booked session)
- **Rule:** Not in the policy: refund or tech problem
- **Change ready for Paula:** No change. Send to Mateo.
- **Credits:** 6 (no change) · **Reschedules used:** 2 (no change)
- **Send to:** Mateo
- **Paula decides:** No
- ⚠ Class not identified ("the Zoom link last Wednesday didn't work"): confirm the date with the student
- ⚠ Same sender as #2, #9: read together
- *AI evidence:* the Zoom link last Wednesday didn't work and I sat there for 15 minutes. I'd like that class credited back.

## #10 · Helen and Tom Brooks · NO ACTION
Received Thu Dec 10, 8:35 AM from hbrooks@example.com

> Automatic reply: I'm out of the office until December 14 with limited access to email.

- **Match:** exact email match
- **Intent:** Automatic reply (out of office)
- **Rule:** Auto-replies are ignored (policy: ignore.auto_replies)
- **Change ready for Paula:** No change. No reply.
- **Paula decides:** No
- ⚠ An out-of-office reply only fires when something emails this address. Check what was sent to them before this time (Front, Zoho workflows, credits function).
- ⚠ Same sender as #6, #10: read together
- *AI evidence:* Automatic reply: I'm out of the office until December 14 with limited access to email.
