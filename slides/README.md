# Slides

`s3m-tutorial.pptx`: 34 slides with speaker notes (the notes say what to demo, what to stress, what to ask). It follows the
[instructor guide's schedule](../docs/instructor-guide.md#suggested-schedule-4-h-15-min-with-breaks); the slide numbers there match this deck.

| Slides | Block |
|---|---|
| 1-10 | What S3M is (the IRI API and S3M as its OLCF implementation, intro, architecture, feedback loop), **scope** (what is approved), what you will build |
| 11-13 | Lesson 1: tokens |
| 14-16 | Lesson 2: status, JobSpec, first job on Odo |
| 17-20 | Lesson 3: **Lux** (GPU slices), Frontier queues, Lux vs Frontier (jobs only) |
| 21-24 | Streaming: the problem, architecture, cluster (lesson 4), streams |
| 25-26 | Lessons 5-6: hello, producer and consumer |
| 27-28 | Lesson 7: consumer groups, crash, recovery |
| 29-30 | Lesson 8: a consumer in a job on Odo |
| 31-34 | Pitfalls, the expired certificate, data policy, clean up |

The deck uses the **ORNL Overview template** (the one the OLCF-SES decks use) and ORNL's Assertion-Evidence model: each title is one sentence, the details are in the speaker notes.

## The hands-on badge

An orange **`>_ HANDS-ON`** badge in the top-right corner marks the slides where the audience should stop listening and start doing (store a token, first job, Lux and Frontier jobs, cluster, hello, live data, crash and recovery, the job on Odo, clean-up). Those slides' speaker notes start with `[HANDS-ON NOW]`.

## One-hour version

`s3m-tutorial-1h.pptx`: 22 slides picked from the full deck (the notes of each start with its minutes, 60 in all). It is a talk with short live demos, not the hands-on course. It keeps: what S3M is (with a slide on the IRI API), scope, tokens, a job on Odo, **Lux** and Frontier, the streaming architecture, groups, the certificate, the data policy and clean-up.

Before each delivery, re-check the scope and certificate slides: they state facts that change.
