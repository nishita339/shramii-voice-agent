# Eight independent probes

The eight observed actions matched in both the [Qwen check](ollama.json) and baseline. Each probe starts from the ten original reservations. The caller is V05 with Kabir at 11:00. All three 09:00 bookings are occupied. A hold blocks dispatch without giving the time away. See the `cases` array in [run.json](run.json) for the exact inputs, graph path, flags, reply and expected value.

| # | Input | Observed action | Result |
|---|---|---|---|
| 1 | 7 | invalid_key | PASS. Log the key, repeat valid options, hold for follow-up. |
| 2 | No response | no_answer | PASS. Persist a NULL key, hold for staff, never assume cancellation. |
| 3 | 1 then “Actually, I will not be home” | unavailable | PASS. The later statement overrides the key. Ask a human to arrange a new date. |
| 4 | 1 then “Come sometime after lunch, maybe” | unclear | PASS. No definite time. Request clarification without inventing details. |
| 5 | 3 then “AC leaks, near Clock Tower, 9 am” | slot_full | PASS. All three technicians are occupied. Preserve 11:00 and offer 16:00 for verification. |
| 6 | 1 then a burning smell | urgent | PASS. Advise stopping use and mark the case for urgent staff review. No routine dispatch. |
| 7 | 1 then “How much will the repair cost?” | unknown_faq | PASS. No final price in the index. State uncertainty and escalate without quoting inspection as repair. |
| 8 | 1 then “Do not call me again” | opt_out | PASS. Set dnc=true and request non-phone review. The DB test also verifies suppression on a subsequent run. |

## Normal day

Six original confirmations + one move + two waitlist promotions = nine dispatchable visits. V06 and V09 are protected holds. V04 cancelled. W1 and W3 accept released 11:00 slots. W2 and W4 remain in the queue. One of twelve windows is still free. These counts come from a separate batch, so the probes cannot change the day.

The storage tests insert a conflicting booking for Asha at 09:00 and check that PostgreSQL raises UniqueViolation on schedule_pkey. All 18 tests passed with EXTRACTOR=rules, including an HTTP-stubbed structured model test and two database tests. Local trace diagnostics are separate from the hosted LangSmith deliverable.
