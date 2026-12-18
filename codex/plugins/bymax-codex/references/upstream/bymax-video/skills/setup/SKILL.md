---
name: setup
description: "Prepare a computer for Bymax video editing, check missing local dependencies and guide first use on Mac or Windows. Use doctor for failures in an existing project."
user-invocable: true
argument-hint: "[project folder] [recording | animation | audio | inspect]"
allowed-tools:
  - Read
  - Bash
  - AskUserQuestion
  - Skill
---

# Video setup

Use the user's language. Identify the agent, OS, selected project and first task. Use an
existing folder or offer to create a clean practice folder. Confirm that the agent can see
the video skills. On first launch explain how to open the project and where the result goes.

Use Python 3 from a trusted shell (`py -3` on Windows if available). Run the checker
from the plugin with absolute paths, replacing the examples with actual values.

```text
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-health.py" setup --project PROJECT --engine PROJECT/.claude/video/engine --profile recording
```

Use recording for a Portuguese talking-head Reel, animation for graphics without speech,
audio for a mix or inspect for file inspection. Report the first failing check with the
smallest fix. Never require Whisper for a silent graphic. Only report verified capabilities.
The probe does not run a browser, load a model, validate accounts or test a render.

- On macOS check the existing package manager and PATH. For Windows check Python, the
  FFmpeg bin directory, Node and whisper-cli.exe in the agent's shell. Use an official
  release or a verified package on that OS. Do not paste macOS commands into PowerShell.
- Ask before downloads, installs and changes outside the project. Name the packages,
  destinations, expected cost and rollback. With approval, install only missing items.
  Use the pinned engine and browser procedure in the compose skill's
  [engine reference](../compose/references/hyperframes.md). Respect the active agent's folder.
- For transcription select a multilingual model and set BYMAX_WHISPER_MODEL to its path
  for this session. Rerun the same profile after each fix. If blocked, give one concrete
  next action and state what still works.
- When asked to prepare a project, keep inputs separate from outputs and use the video
  skill's project initialization. Use a supplied sample for an optional read-only probe.
  Only produce test media if requested. Finish with a short first prompt the learner can
  copy. Never consult a provider, send files, spend credits or publish as part of setup.
