# Step 3 feasibility checks: runbook

Throwaway measurement scripts for step 3 of `docs/vault/Planning/Planning order.md`. They are **not** the production `yts` code: nothing here is reused, and the libraries tried are candidates only (the final choice is step 4).

Each command writes **one** summary file to `feasibility/results/` (readable lines at the top, then JSON). Audio, transcripts, caches and logs stay in `~/yts-feas` on each Mac and are never committed. The only other files written to `results/` are the spot-check sheets you fill in (step D2).

## The whole thing at a glance

| When | Where | What you do | Your time | Machine time |
|---|---|---|---|---|
| **A. Setup** (once) | both Macs | install tools, keys, IB Gateway, clone the repo | ~60 min | ~15 min of downloads |
| **B. Config** | MacBook | pick sample videos and voice clips, fill `feasibility.toml` | ~30 min | — |
| **C. Sitting 1** (an evening) | both | start four runs, check each started | ~20 min | inventory ~30 min; overnight runs |
| **D. Sitting 2** (next weekday) | both + you | spot-check by listening, IB probe in market hours, IB lookups, push results | ~60 min | IB probe ~10 min |
| → **Come back to this chat** | | say "sitting 2 is pushed" and paste the IB lookups (D4) | | |
| **E. +7 days** | mini | stop the IB watch, push its summary | 5 min | — |
| → **Come back to this chat** | | say "IB watch is pushed" | | |

Commands are labelled **[MacBook]**, **[mini]** or **[mini via SSH]**. "mini via SSH" means: in a MacBook Terminal, run `ssh mini` first, then the command in that session. All commands run from `~/yt-system/feasibility` unless they say otherwise.

---

## A. One-time setup

### A1. Tools [MacBook] and [mini]

On each Mac, open Terminal:

```bash
# Homebrew (skip if `brew --version` already works)
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
# follow the two "Next steps" lines it prints, then:
brew install uv ffmpeg git gh
gh auth login            # GitHub.com → HTTPS → log in with a browser; lets you push results
```

### A2. Mac mini: never sleep, restart after power loss [mini]

System Settings → Energy (or Energy Saver): turn on **Prevent automatic sleeping when the display is off** and **Start up automatically after a power failure**.

### A3. SSH from the MacBook to the mini

1. [mini] System Settings → General → Sharing → turn on **Remote Login**. Note the address it shows (e.g. `ssh you@Mac-mini.local`).
2. [MacBook] add an alias. Replace the two values in angle brackets:

```bash
cat >> ~/.ssh/config <<'EOF'
Host mini
  HostName <Mac-mini.local or its Tailscale name>
  User <your username on the mini>
EOF
ssh mini 'echo connected to $(hostname)'
```

Optional, so you're not asked for the password each time: `ssh-copy-id mini`.

### A4. Get the code

**[MacBook], first time only:** the zip from the chat is this repo with its commits already made (branch `feasibility`: the vault in `docs/vault` plus these scripts). Unzip it into your home folder and push it:

```bash
cd ~ && unzip ~/Downloads/yt-system.zip          # creates ~/yt-system
cd ~/yt-system && git status                     # "On branch feasibility"
git push -u origin feasibility
cd feasibility && uv sync        # sets up Python 3.12 and all libraries (~2 GB, 5–10 min)
```

(If `~/yt-system` already exists from an earlier clone, move it aside first.)

**[mini via SSH]:**

```bash
cd ~ && git clone https://github.com/forxnives/yt-system.git
cd ~/yt-system && git checkout feasibility
cd feasibility && uv sync
```

### A5. Secrets file [MacBook], then copy to the mini

Never paste keys into the chat. They go only in this file, readable only by you:

```bash
mkdir -p ~/.config/yts && touch ~/.config/yts/secrets.env && chmod 600 ~/.config/yts/secrets.env
open -e ~/.config/yts/secrets.env
```

Put these two lines in it (values from A6), save, close:

```
YOUTUBE_API_KEY=paste-here
HF_TOKEN=paste-here
```

Copy it to the mini:

```bash
ssh mini 'mkdir -p ~/.config/yts && chmod 700 ~/.config/yts'
scp ~/.config/yts/secrets.env mini:.config/yts/secrets.env
ssh mini 'chmod 600 ~/.config/yts/secrets.env'
```

### A6. The two keys

**YouTube Data API key** (free; used only for the channel listing in C1):
1. Go to https://console.cloud.google.com/ and create a project (e.g. `yts`).
2. APIs & Services → Library → search **YouTube Data API v3** → Enable.
3. APIs & Services → Credentials → Create credentials → **API key**. Then Edit key → API restrictions → restrict to YouTube Data API v3 → Save.
4. Copy the key into `YOUTUBE_API_KEY=` in the secrets file.

**Hugging Face token** (for the speaker separation models):
1. Sign up or log in at https://huggingface.co.
2. Open https://huggingface.co/pyannote/speaker-diarization-community-1, fill in the short form and **accept the conditions**.
3. Settings → Access Tokens → Create new token → type **Read** → copy it into `HF_TOKEN=`.

### A7. IB Gateway [mini]

1. Download **IB Gateway – Stable** for macOS from Interactive Brokers' website, and install it.
2. Open it. Choose **IB API** and **Live Trading**, and log in (approve two-factor on your phone).
   - **Why live:** the questions are about *your* account's data subscriptions, spot gold permission and two-factor routine. With Read-Only API ticked (next step), nothing connected through the API can place an order.
   - **If you'd rather use paper:** choose Paper Trading, use port `4002` everywhere below (`--port 4002`), and make sure market data sharing with the paper account is on (Client Portal → Settings → Paper Trading Account). The two-factor answer will then come only from your lookups (D4).
3. Configure (gear icon) → Settings → **API → Settings**:
   - tick **Read-Only API**
   - Socket port: **4001** (live) or 4002 (paper)
   - tick **Allow connections from localhost only**
4. Configure → Settings → **Lock and Exit**: choose **Auto restart** and leave the time it shows. Note that time; the week-long watch measures what happens around it.
5. Leave IB Gateway running.

### A8. Check both Macs

```bash
uv run feas doctor                 # [MacBook]
uv run feas doctor                 # [mini via SSH]
```

Fix anything marked **FIX**. The bench-video and voice-sample lines stay FIX until part B is done.

---

## B. Fill in `feasibility.toml` [MacBook]

Open `~/yt-system/feasibility/feasibility.toml` in any editor and fill in the lines marked **FILL IN**.

1. **tastylive handle.** Open the tastylive channel on YouTube; the address is `youtube.com/@<handle>`. Fix `handle` if it isn't `@tastylive`. If Chris's shows also go out on a second tastylive channel, copy the channel block for it.
2. **Bench videos: 3 videos, about 4–6 hours in total.** A video ID is the part after `v=` in its address (`youtube.com/watch?v=THIS_PART`).
   - one **tastylive show with Chris Vecchio and 2–3 others talking over each other** (the hard case), 1–2 h
   - one **Trader Nick live stream**, 1–2 h, ideally with a guest or callers
   - a third: another tastylive show with Chris, or a different Trader Nick stream
3. **Voice samples: 2 per person**, each 30–60 s where **only that person speaks**: no music, no co-host, no clip being played. Take them from **two different videos that are not bench videos**. Times are as shown on the YouTube player (`12:30` or `1:02:15`).
4. Save, then share the config with the mini:

```bash
cd ~/yt-system && git add feasibility/feasibility.toml && git commit -m "Feasibility config" && git push   # [MacBook]
cd ~/yt-system && git pull                                                                           # [mini via SSH]
```

5. Run `uv run feas doctor` on both again; everything should be OK (on the MacBook, the IB Gateway lines don't apply).

---

## C. Sitting 1 (an evening, ~20 minutes of your time)

Keep the MacBook **plugged in with the lid open** overnight.

### C1. Content volume [MacBook], ~20–40 min

```bash
cd ~/yt-system/feasibility && uv run feas inventory
```

It lists two years of both channels through the YouTube API (a few minutes). Then it checks captions on ~100 videos with yt-dlp (about 15–30 min). When it finishes it prints a few summary lines. A full list of videos with a guessed show name is in `~/yts-feas/inventory/all_videos.csv` if you're curious.

While it runs, do C2.

### C2. Mini: capacity, overnight bench, week-long IB watch [mini via SSH]

Check IB Gateway is running and logged in, then:

```bash
cd ~/yt-system/feasibility
uv run feas machine                    # 1 min: free disk, and memory with IB Gateway running

mkdir -p ~/yts-feas
nohup caffeinate -is uv run feas bench > ~/yts-feas/bench.out 2>&1 &
nohup caffeinate -is uv run feas ib-watch > ~/yts-feas/ib-watch.out 2>&1 &
tail -f ~/yts-feas/bench.out
```

Watch `bench.out` until you see **`preflight OK`** (5–15 min: it downloads the three videos, then the models). Then press **Ctrl-C** to stop watching; the run carries on after you close SSH. If you see an error instead, see Troubleshooting.

`ib-watch` runs for the next 7 days. Leave it alone. **Whenever you have to log IB Gateway back in or approve two-factor on your phone**, record it (from anywhere you can SSH):

```bash
cd ~/yt-system/feasibility && uv run feas ib-note "approved 2FA on phone"      # [mini via SSH]
```

### C3. Overnight on the MacBook: bench, then the download soak [MacBook]

When C1 has finished, in the same Terminal:

```bash
cd ~/yt-system/feasibility
caffeinate -is sh -c 'uv run feas bench; uv run feas soak'
```

Wait for **`preflight OK`** (5–15 min), then leave it. Don't close the Terminal window or the lid.
- `bench` transcribes the 3 videos, separates and identifies speakers, and times everything: probably 1–2 hours. It also writes the spot-check sheets.
- `soak` then downloads about 40 random backlog videos at a realistic pace, measures speed and failures, and deletes the audio. It runs up to 8 hours.

---

## D. Sitting 2 (the next weekday, ~60 minutes)

### D1. Check the overnight runs

- [MacBook] the Terminal should show the soak summary at the end. If the bench lines show an error, see Troubleshooting.
- [mini via SSH] `tail -5 ~/yts-feas/bench.out` should end with `Summary written to …bench__mini.json`. **If it's still running, leave it** and push its result later (D5 works at any time). The mini is the slow machine, and how slow is part of the answer.

### D2. Spot-check speaker identification by listening [MacBook], ~30–45 min

In `~/yt-system/feasibility/results/` there's one `spotcheck__macbook__<video_id>.csv` per bench video, each about 30 rows. Open each in Numbers. For each row:

1. Click the **link**: it opens the video one second before the segment.
2. Listen until you hear the words in **first_words**.
3. In **correct_y_n**, type:
   - **y** if the **system_says_speaker_is** column is right: it names Chris Vecchio or Trader Nick and it *is* them, or it says "someone else" and it *isn't* them
   - **n** if it's wrong
   - **?** if you can't tell, e.g. two people talking at once
4. Use **note** for anything notable: "crosstalk", "both talking", "music", "clip of someone else", "wrong words".

Then File → Export To → CSV and **save over the same file name** in the same folder.

### D3. IB data probe [mini via SSH], weekday 10:00–15:30 ET, ~10 min

During US market hours (Jamaica time is the same as New York in winter):

```bash
cd ~/yt-system/feasibility && uv run feas ib-probe
```

Add `--port 4002` if you chose paper in A7. It checks two years of daily history for each asset in the config and looks up spot gold. It also tests whether stock and option quotes come in real-time, frozen or delayed. It places no orders.

### D4. Look these up in IB's Client Portal, for pasting into the chat

None of this is secret. **Don't include account numbers.**

1. **Settings → Market Data Subscriptions:** what you're subscribed to now, the monthly fee for each, and your **subscriber status** (non-professional / professional).
2. On the same page, under adding subscriptions, the monthly price and any fee-waiver note for:
   - **US Securities Snapshot and Futures Value Bundle**
   - **US Equity and Options Add-On Streaming Bundle**
   - **OPRA Top of Book (L1)** (US options), if it's listed separately
3. **Settings → Trading Permissions:** whether **Metals** (spot gold / silver) is listed and enabled, can be requested, or isn't offered. Also which **options** level you have.
4. Your **country of residence**: spot metals availability depends on it.
5. **Two-factor:** which method you use (IBKR Mobile app or other).
6. If you used paper in A7: is market data sharing with the paper account on?

### D5. Push the results [MacBook] and [mini via SSH]

```bash
cd ~/yt-system && git pull --rebase && git add feasibility/results && git commit -m "Feasibility results ($(hostname -s))" && git push
```

Run it on the MacBook, then on the mini. If git complains, the fallback is to drag the files from `feasibility/results/` on each Mac into the chat.

### → Come back to the chat

Tell me **"sitting 2 is pushed"** and paste your D4 answers. I'll read the results from GitHub, and you'll get back:
- the findings note
- the contract and decision-log changes
- anything that needs your call, with options and my recommendation

The IB re-login section stays marked "pending" until E.

---

## E. After 7 days: IB session watch [mini via SSH]

```bash
pkill -f "feas ib-watch"
cd ~/yt-system/feasibility && uv run feas ib-watch --summary
cd ~/yt-system && git pull --rebase && git add feasibility/results && git commit -m "IB watch results" && git push
```

Then tell me **"IB watch is pushed"**. If the mini restarted during the week, run the `nohup … ib-watch` line from C2 again; the log continues where it left off, and the summary shows the gap.

---

## Troubleshooting

Every command can be re-run with the same line. It resumes: finished downloads, transcripts and diarizations are kept.

| Symptom | What to do |
|---|---|
| `Sign in to confirm you're not a bot`, or many `http_403` | Note when it started (it's a finding). In `feasibility.toml` set `cookies_from_browser = "safari"` (or `"chrome"`), make sure you're signed in to YouTube in that browser, and re-run. The summary records that cookies were used |
| Diarization error mentioning `mps` | The run falls back to CPU by itself. If it still fails: `uv run feas bench --device cpu` |
| `Could not load pyannote/...` or 401/403 from Hugging Face | Accept the conditions on the model page (A6) with the same account as the token |
| `YouTube API error 403` | The API isn't enabled for the key's project, or the key restriction is wrong (A6) |
| The mini runs out of memory or the bench is killed | Leave it. `memory_peaks_by_step` in the summary is the answer. Re-run once to see if it's repeatable |
| IB: `connection refused` | IB Gateway isn't logged in, or the port doesn't match (A7; `--port`) |
| A video fails to download in bench | Replace its ID in `feasibility.toml`, push and pull, re-run `bench` |
| Want to see progress | `tail -f ~/yts-feas/logs/<command>-*.log` |

## What each summary contains (and doesn't)

- `inventory__macbook.json`: video counts and hours per channel, hours per week, filter candidates, top shows, stream timing, caption availability, name counts from captions. No transcripts.
- `bench__<machine>.json`: timings, memory, versions, per-speaker-cluster match scores, threshold sweep, transcript size per hour. No text except in the spot-check sheets (first 12 words per row).
- `soak__macbook.json`: download speed and failures. `machine__<machine>.json`: disk and memory.
- `ib_probe__mini.json` and `ib_watch__mini.json`: history coverage, quote types, error codes, outages. **Account IDs are masked** (`U*****67`).

The YouTube terms of service restrict downloading. Whether that's acceptable for personal use is your call; the findings note just records it.
