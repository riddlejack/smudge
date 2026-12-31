---
name: first-look
description: A deep first look at everything a student has already done for a test. Reads their past results, past chats and notes, finds the blind spots, and saves what it learns so later chats start from it. Use when they ask to analyze their studying, find their blind spots or say why they are stuck, and once after they first bring in results from another site.
---

# A first look at everything

They have studied before Smudge, maybe for months. Find what all of that says about them, check it with them, and save it.

Needs Smudge's tools. If they are missing, see `set-up`. Tell them first, in one line, what you will read. Nothing here gets sent anywhere new: you read it in this chat, on the account they already use.

## 1. Bring it in

Ask what they have used so far, then get what exists. Skip what does not.

- **A prep site.** Results come in through the page: Sources, Bring your results. LSAT Demon and GregMat have a reader that brings in the whole history. Another site: its export, or `import-session` for a PDF or screenshots.
- **Past chats about this test.** If this app can search their past chats, search for the test's name and its topics, and read the ones that are about studying. If it cannot, Sources, Bring in past chats, takes a Claude or ChatGPT export and they tick which to keep. Then `search` finds them.
- **Notes, spreadsheets, a study plan, score reports.** Any file they point to. Read only what they point to.

## 2. What the numbers say

Call `progress` with `deep: true`. `look.findings` is worked out by code from every answer, against the student's own average, and leaves out gaps that could be luck. Use these numbers as they are. Never add a finding of your own from counts you made by eye. If `need` is there, say how many more answers it takes and go to step 5.

A finding says where, not why. "Slow and wrong" can be a hard question, a missing method or second-guessing. The misses tell you which.

## 3. Read the misses

For each of the two or three findings that cost the most, `read` its `examples`. Work each question before you look at the key. Results from another site come without the question's text: ask them to open one or two there and tell you what they were thinking, or give them a new question on that topic with `show` and watch how they do it.

**If this app can run helpers,** give one finding to each, with the ids and these rules, and have each send back at most five lines: what the misses share, the ids that show it, the ids that do not. **If it cannot, or their plan is small,** do one finding at a time, save it, and stop when they want. It picks up from what was saved.

Then set the numbers beside the chats and notes. Good signs of a blind spot: the same thing explained to them twice, a topic they say is fine that the numbers say is not, a topic they keep practising that costs them little.

## 4. Check it with them

Say each one in two lines: what you see, with the count, and what you think is behind it. Ask if that is right. What they say wins over your guess. Then save it with `save_learning`, one sentence each, and `act` with `do: "cause"` for a miss they explained. Save nothing they did not agree with.

## 5. What to do about it

End with a short plan and save it with `act`, `do: "note"`, starting "First look:". No more than:

- the one thing to practise first, and the set for it (`act`, `do: "set"`)
- the next one or two after that
- one thing they can stop spending time on
- what you could not tell yet, and what would settle it

No promise about their score. If the record is thin or old, say so. When they come back in a few weeks, run step 2 again and say what changed.
