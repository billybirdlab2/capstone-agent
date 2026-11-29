# Run the Lab 4 supplement on RosiMac

You need the original `ME295_Lab4_Course_Kit_v2_1` in Downloads, your original reviewed `course-v21/rich` directory, and the same working Claude Code login you used for Lab 4. Use the Mac where you prepared that study. Leave the Mac plugged in and the lid open for the overnight run.

## 1. Install and start

Download **ME295_Overnight_Ablation_Kit_v1_1.zip** to Downloads. Paste this entire block in Terminal. It handles Safari expanding the ZIP automatically. It keeps the Terminal open while the study runs and reveals the final ZIP when finished.

```zsh
cd "$HOME/Downloads" &&
{ [[ -d ME295_Overnight_Ablation_Kit_v1_1 ]] || unzip -q ME295_Overnight_Ablation_Kit_v1_1.zip; } &&
zsh ME295_Overnight_Ablation_Kit_v1_1/install.zsh &&
cd "$HOME/ME295/lab4-overnight-ablation-v1_1" &&
zsh run_overnight.zsh --profile full --allow-fresh --max-total-model-calls 422 --max-hours 6 --keep-awake --reveal
```

The final command authorizes at most **422 cumulative reserved Claude calls**, including two probes, from the first qualification phase. Six hours is the wall-clock limit including breaks. There is no default dollar cutoff. The optional --max-reported-usd accepts any positive finite owner-selected threshold; only if selected does missing cost stop new calls. Reported cost and missing receipts remain recorded regardless. The terminal stays attached. The optional `--keep-awake` uses macOS `caffeinate -i` for this process.

## 2. Look for SMOKE PASS

1. **OFFLINE REHEARSAL PASS** means the computer ran a complete, artificial 168-trial campaign with both probes, all four policies, scoring and export, including a stop and continuation. The preparation then verifies your original inputs, checks that all five historical fixed diagnoses reproduce using ten inspections, and tests Downloads access. This phase uses zero live Claude calls.
2. **QUALIFICATION PASS** means two harmless live requests returned the exact object and integer required through the original one-turn adapter and model.
3. **SMOKE PASS** means all four policies ran on the first frozen real case. All four traces passed independent replay. Both action encodings yielded valid research decisions, and a valid model decision followed returned tool evidence. The scorer and exporter wrote and reopened a partial ZIP and verified its counts and checksums. The code prints the remaining calls, slots and time. The **same command then continues automatically**. These first four trials are included once.

Only the live terminal line beginning `SMOKE PASS |` signals that the Mac has passed the live gate. A wrong scientific answer can count as a verified experiment. An initial block with no usable feedback stops before the rest of the campaign. Account limits, later provider failures, clock limits, sleep or loss of connectivity can still end a run early. Every reserved call remains counted.

## 3. Tomorrow

Look for **RETURN ZIP:** near the end of Terminal. Open the ZIP and read `OVERNIGHT_SUMMARY.md` or open `REPORT.html`. Attach that one **ME295_Overnight_Return_*.zip** to this chat after reviewing the contents. Use the newest timestamp from the printed path. It includes both complete and unrun rows and all four comparisons.

If Finder did not open, the ZIP is already in Downloads. To make a fresh export and reveal it, run:

```zsh
cd "$HOME/ME295/lab4-overnight-ablation-v1_1" &&
python3 overnight.py collect --reveal
```

If the terminal reports **STOP**, keep its final message. Upload the verified partial ZIP if one was created. If the stop occurred before your original study could be verified or a run directory created, paste the STOP line instead.

## Other commands

Check status from a second Terminal while the first is running:

```zsh
cd "$HOME/ME295/lab4-overnight-ablation-v1_1" &&
python3 overnight.py status
```

Use the following only to continue an interrupted campaign within its original limits. Unsealed attempts remain interrupted. The controller skips attempted slots and cannot continue through missing cost when an optional dollar guard was selected, a failed smoke gate, a changed freeze or an expired deadline.

```zsh
cd "$HOME/ME295/lab4-overnight-ablation-v1_1" &&
zsh run_overnight.zsh --profile full --allow-fresh --max-total-model-calls 422 --max-hours 6 --resume --keep-awake --reveal
```

An alternative is to pause after the real smoke. Run these commands separately from the installed folder. The clock starts with qualification. Choose this route in place of the one-command launch.

```zsh
export PATH="$HOME/.local/bin:$PATH"
python3 overnight.py prepare --profile full --seed 29520261129 &&
python3 overnight.py qualify --allow-fresh --max-model-calls 2 &&
python3 overnight.py smoke --allow-fresh --max-total-model-calls 422 --max-hours 6
```

Once the smoke passes, continue that same run:

```zsh
zsh run_overnight.zsh --profile full --allow-fresh --max-total-model-calls 422 --max-hours 6 --resume --keep-awake --reveal
```

## Specific stop messages

| Message or condition | Owner action |
|---|---|
| Missing original v2.1 kit or reviewed reference | Restore the kit at its original Downloads location and the reviewed study at `~/ME295/lab4-private/course-v21/rich` from your own original copy. A return ZIP contains derived results and cannot supply the private review. |
| Original rich protocol, reference or source hash differs | Keep the directory intact. Select the same frozen study used for your later rich return. Share the STOP line for diagnosis. |
| Original adapter needs owner execute permission | From the original, checksum-verified kit run `chmod u+x "$HOME/Downloads/ME295_Lab4_Course_Kit_v2_1/ME295_Lab4_Execution_Kit_v1_2/engine/claude_adapter.py"`. |
| Claude unavailable or AUTH_REQUIRED | In your ordinary Terminal restore the PATH or your existing authorized Claude Code login. Use `claude auth status` locally. Keep auth output on your Mac. |
| SMOKE STOP, failed probe, unavailable cost, deadline or repeated provider errors | Collect the partial return. Re-executing the command cannot repair an already-uncertain attempt or extend the deadline. |
| Multiple campaigns | `status` lists the candidate paths. Add `--run-dir` followed by the exact chosen absolute directory to the command. |
| Installation already exists and differs | Keep both copies and the study. Use the earlier installed code to collect that run. Determine which installation produced it before replacing anything. |

The original Lab 4 results are available independently of this supplement.
