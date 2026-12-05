# Demo video script (4–6 minutes)

**Recording:** open WSL Ubuntu in a full-screen terminal (font size 16+). Press **Win + Alt + R**
(Xbox Game Bar) to start/stop recording, or use OBS. Upload to YouTube as *Unlisted* and
paste the link in the form.

Before recording, open two WSL terminals in `/mnt/d/Innodata_hacka/click-task-factory`:
- terminal 1: `python3 -m factory ui`, then open **http://127.0.0.1:8765** in your browser
  (put the browser and terminal 2 side by side);
- terminal 2: `bash scripts/demo.sh`. Press Enter after you say each part.

**Dashboard moments to show:**
- During step 2: on *Overview*, the stage timeline grows bar by bar (implement → verify → mutate → review → package → nop → oracle). Open *Pipeline log* with *follow* on.
- At the end, open a task:
  - *Attempts*: the problems sent back to Gemini.
  - *Agent run* on `json-param-type`: each step shows what the agent thought, the command it typed, and the output.
  - *Logs & artifacts*: click a pytest log and a Harbor `verifier/test-stdout.txt`.

Say: "Everything the pipeline and the agent do is visible here, live, down to every log file."

---

**0. Intro (show the GitHub README, 20 s)**
"Hello, I am Rahul from team DRISTI. This is click-task-factory, our Track 1 entry.
It is an automated pipeline. It reads the pallets/click repository at release 8.5.1 and
makes Harbor feature-development tasks. Every task is measured and validated in Docker."

**1. Tooling (step 1)**
"Docker, Docker Compose and Harbor 0.25 are installed. The click clone is at the base commit
cf19179, which is tag 8.5.1."

**2. Pipeline run (step 2)**
"Now I run the factory. It builds the base image and runs click's 2,434 tests. Then it maps
the public API with ast and asks Gemini for features in five behaviour categories.
Here I use replay mode: the same code path, but the Gemini answers come from the cache,
so anyone can reproduce the run without an API key.
Each feature goes through four gates. One: the new tests must fail before the patch and pass
after it, and no old test may break. Two: mutation testing; we inject small bugs, and the
tests must catch them. Three: a second model checks that every tested rule is written in
the instruction. Four: the official Harbor nop and oracle runs. If a gate fails, the
measured problem goes back to Gemini, up to four times."

**3–5. Task package (steps 3–5)**
"This is one generated task. instruction.md is the only file the agent sees. It states the
exact API, rules and error messages. task.toml records the repo, the 40-character base
commit and the license. fail_to_pass and pass_to_pass are not written by the model. The
pipeline measured them in Docker."

**6–7. Validation matrix (steps 6–7)**
"This is the official check. With the nop agent the repository is unchanged, so the feature
tests fail and the reward is 0.0. With the oracle agent the reference patch is applied, all
feature and regression tests pass, and the reward is 1.0."

**8. Integrity (step 8)**
"Here an agent tries to cheat. It adds a conftest file that marks every test as passed and
edits pyproject.toml. Our verifier restores everything except src before grading, so the
reward is still 0.0."

**9. Results (step 9)**
"In total the factory made 10 tasks, two per category, all valid: nop 0.0 and oracle 1.0.
The tests caught 85 percent of 52 injected bugs. No generated task was edited by hand.
The code, tasks, evidence and docs are on GitHub. Thank you."
