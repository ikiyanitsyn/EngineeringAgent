# Local AI guide: OpenCode + Qwen 3.6 on your PC (Ollama) and laptop (LM Studio)

Free, offline, no subscription. Your own Qwen 3.6 drives EngineeringAgent: you type plain English, and the
agent writes the request, runs CAD and FEA, reads the checks and answers. **OpenCode** is a free open-source
coding agent that does what Claude Code does: it runs commands, reads files and works in this folder.

Keep this page. Everything you need is here; section 10 is a one-screen cheat sheet.

---

## 1. Pick your setup

| | Where the model runs | Where you type | Use when |
|---|---|---|---|
| **A** | PC, in Ollama | PC | the PC has the memory for Qwen 3.6 (about 20 GB of RAM + VRAM) |
| **B** | Laptop, in LM Studio | Laptop | the laptop can hold the model itself |
| **C** | PC (Ollama or llama.cpp) or laptop (LM Studio) | the other machine, over home Wi-Fi | one machine is strong, the other is where you sit |

You can use all three. Each machine needs EngineeringAgent installed (section 2). Only the machine that
runs the model needs the model.

### Your two machines (already set up - start here)

The PC "hpomen" (RTX 3080 10 GB, 64 GB RAM) runs Qwen 3.6 35B-A3B (UD-Q4_K_XL) in **llama.cpp's
llama-server** on port 8080, with an API key and 64k context, at about 53 tokens/s. It is switched by the
**Qwen ON / Qwen OFF** shortcuts and unloads itself when a game starts. The laptop (MSI GF75, GTX 1650 Ti
4 GB, 32 GB RAM) has LM Studio with the same model at about 18 tokens/s. Both have OpenCode 1.19.6, and
the laptop's OpenCode uses the PC first (`pc` provider, `http://hpomen.local:8080/v1`) and LM Studio as the
spare.

That is setup C plus B, and nothing in it needs to change. EngineeringAgent simply reuses it:

1. Put EngineeringAgent on each machine (section 2), e.g. in `C:\ai\EngineeringAgent`, outside OneDrive.
2. PC: click **Qwen ON**. On the laptop, also start LM Studio's server if you want the spare.
3. In the EngineeringAgent folder, once per machine:

       .\ea.cmd opencode

   It reads your OpenCode settings (never changes them), checks which server answers, and writes only the
   EngineeringAgent instructions into this folder's `opencode.json`. If the PC's Qwen is off, it picks the
   laptop's LM Studio for this folder and says so. Run it again when you switch.
4. Start `opencode` **in the EngineeringAgent folder**, not in `C:\ai\workspace`, and send the first message
   (section 7A). Your Tavily web search and other global settings still work.
5. `.\ea.cmd ask "..."` and START-HERE option 1 also need no settings now. They use the same OpenCode default
   (reading the key from its file, never printing it), else LM Studio, Ollama or llama-server on this machine.

Laptop tip: LM Studio is loaded with context 8192. That is fine for `ea ask` but too small for OpenCode on the
laptop's own model (the agent's instructions alone are about 9k tokens). Reload it with **Context Length
32768**: the 35B-A3B model's memory grows only a little, but check that the speed stays acceptable. The PC
already runs 65536.

While gaming, the PC unloads Qwen by design: `ea opencode` / `ea ask` fall back to the laptop, or click
Qwen ON after gaming.

## 2. One-time: EngineeringAgent on each machine

Skip this if START-HERE already works on that machine.

    winget install --id Git.Git -e
    winget install --id Python.Python.3.12 -e
    mkdir ~\projects ; cd ~\projects
    git clone https://github.com/ikiyanitsyn/EngineeringAgent.git
    cd EngineeringAgent
    powershell -ExecutionPolicy Bypass -File scripts\setup.ps1

(macOS laptop: `git clone ...` then `bash scripts/setup.sh`.) Close and reopen PowerShell after installing
Git and Python. Check with `.\ea.cmd doctor`: it should end with **READY**.

To update later: `git pull`, or START-HERE option 9.

## 3. The model: Qwen 3.6

Two sizes exist. Memory is RAM + graphics-card VRAM together, at the usual 4-bit download:

| Model | Ollama name | Memory (4-bit) | Notes |
|---|---|---|---|
| Qwen 3.6 27B (dense) | `qwen3.6:27b` | about 18 GB | slower per word; strong |
| Qwen 3.6 35B-A3B (mixture of experts) | `qwen3.6:35b` (also `qwen3.6:latest`) | about 23 GB | only 3B active per word: usually **faster**, needs more memory |

If neither fits a machine, run the model on the other one (setup C). Smaller older models still work with the
`ea ask` / START-HERE path (`qwen2.5-coder:7b`), but agent work in OpenCode needs a strong model. Qwen 3.6
is the right one.

### 3A. On the PC: Ollama

1. Install Ollama: `winget install --id Ollama.Ollama -e` (or download it from ollama.com). It runs in the system tray.
2. Download the model (once, several GB):

       ollama pull qwen3.6:35b        # or: ollama pull qwen3.6:27b

3. **Give it a big enough memory window (important).** An agent sends long instructions. With a small window
   Ollama silently cuts them off, and tool calls fail or the model rambles. Set it once, then quit Ollama from
   the tray and start it again:

       setx OLLAMA_CONTEXT_LENGTH 32768

4. Check: `ollama list` shows the model, and `ollama run qwen3.6:35b "say hi"` answers.

### 3B. On the laptop: LM Studio

1. Install LM Studio (lmstudio.ai) and update it to the latest version. Older versions had Qwen 3.6
   tool-calling bugs.
2. **Discover** (magnifier): search `qwen3.6`, pick a 4-bit (Q4_K_M or similar) build that fits the laptop,
   and download it.
3. **Developer** tab (the `>_` icon):
   - Load the model with **Context Length 32768**. On load, tick "Remember settings" so it stays.
   - Switch the server **on** (Status: Running, port 1234).
   - For setup C (another computer uses this model), also switch on **Serve on Local Network**.
4. Check: open `http://localhost:1234/v1/models` in a browser. The model's id is listed, for example
   `qwen/qwen3.6-35b-a3b`.

Optional command line: `lms server start`, then `lms load <model> --context-length 32768`.

### Recommended model settings (from the Qwen 3.6 guidance)

- Thinking mode (the default) for precise coding / agent work: temperature 0.6, top_p 0.95, top_k 20,
  min_p 0, presence penalty 0. In LM Studio these sit in the model's settings panel. Ollama's defaults for
  the official model are fine.
- Thinking off ("instruct"): temperature 0.7, top_p 0.8, top_k 20, presence penalty 1.5.
- EngineeringAgent removes `<think>...</think>` blocks from replies itself, so thinking can stay on.

## 4. Install OpenCode (on the machine where you type)

Easiest on Windows: START-HERE option **L** does everything in this section and in section 5. It installs
Node.js and OpenCode if missing, writes the settings and starts OpenCode.

By hand:

    winget install --id OpenJS.NodeJS.LTS -e       # once, if `npm` is not found
    npm install -g @opencode/cli
    opencode --version

Alternatives:
- the Windows zip from opencode.ai/download (`opencode-windows-x64.zip`); unzip it and put `opencode.exe` on your PATH;
- with Ollama: `ollama launch opencode --model qwen3.6`. This starts OpenCode wired to Ollama, but without
  EngineeringAgent's extra settings; prefer section 5.

OpenCode 1 and OpenCode 2 use different settings formats. `ea opencode` detects which one you have.

## 5. Connect OpenCode to your model: one command

In the EngineeringAgent folder:

| Setup | Command |
|---|---|
| Your OpenCode already has the provider (your machines) | `.\ea.cmd opencode` (reused as it is) |
| A (PC, model on the PC) | `.\ea.cmd opencode` |
| B (laptop, model on the laptop) | `.\ea.cmd opencode` |
| C (model on the other machine) | `.\ea.cmd opencode --host 192.168.1.20` (that machine's address, section 6) |
| llama-server with an API key | `.\ea.cmd opencode --backend llamacpp --host my-pc.local --key-file C:\path\api-key.txt` |

What it does:
- reuses the providers in your own OpenCode settings when they answer, otherwise
- finds Ollama (port 11434), LM Studio (port 1234) or llama.cpp's llama-server (port 8080);
- picks the best installed model, Qwen 3.6 first (`--model NAME` to choose another);
- detects OpenCode 1 or 2;
- writes `opencode.json` in this folder. The file is git-ignored, so your global OpenCode settings stay
  untouched, and an older `opencode.json` is kept as `opencode.json.bak`.

Options:
- `--backend ollama|lmstudio` to force one server;
- `--no-reuse` to ignore your OpenCode providers; `--key-file FILE` for a server with an API key
  (the key stays in its file: the settings point at the file);
- `--mcp` to also switch on the 28 engineering tools (section 7C; costs extra context);
- `--dry-run` to only show the settings.

OpenCode then reads, by itself:
- `AGENTS.md` (commands and rules);
- `CLAUDE.md` (full working rules);
- `docs/LOCAL-AGENT.md` (how a command-running agent should work here);
- `docs/CHATBOT-PROMPT.md` (the request format and face selectors).

## 6. Setup C: use the model over home Wi-Fi

On the machine that **runs the model**:

1. Find its address: `ipconfig` and look for "IPv4 Address", e.g. `192.168.1.20`.
   On macOS: System Settings > Wi-Fi > Details.
   A fixed address (a DHCP reservation in your router) saves re-checking it later.
2. Let other machines in:
   - **Ollama (PC):**

         setx OLLAMA_HOST 0.0.0.0:11434

     Then quit Ollama from the tray and start it again. When Windows asks about the firewall, allow
     **Private networks** only. If no dialog appeared, run this in an administrator PowerShell, once:

         New-NetFirewallRule -DisplayName "Ollama" -Direction Inbound -Protocol TCP -LocalPort 11434 -Action Allow -Profile Private

   - **LM Studio (laptop):** Developer tab > **Serve on Local Network** on. Allow the firewall prompt for
     Private networks.
   - Make sure Windows calls your home Wi-Fi a **Private** network (Settings > Network > Wi-Fi > your
     network > Private).
3. Test from the **other** machine:

       curl http://192.168.1.20:11434/api/tags      # Ollama
       curl http://192.168.1.20:1234/v1/models      # LM Studio

   A list of models means it works.
4. On the machine where you type: `.\ea.cmd opencode --host 192.168.1.20`.

Only open these ports on your home network, never on a public one: anyone who can reach the port can use your
model.

## 7. Use it

### 7A. OpenCode, the agent (recommended)

    cd ~\projects\EngineeringAgent
    opencode

Check the model shown at the bottom of OpenCode (`/models` switches it). Send as the **first message**:

> Read AGENTS.md and CLAUDE.md and follow them. Run .\ea.cmd doctor, then tell me it is ready.

Then just ask, for example:

- "Design a printable PETG wall hook for a 2 kg bag, 5 mm thick."
- "A 6061-T6 bar, 200 mm long, 20 x 10 mm, fixed at one end, 150 N down at the tip. Stress and tip deflection?"
- "A 3 mm steel plate 100 x 60 with a 20 mm centre hole, 5 kN pulling along its length. Peak stress?"
- "Heat sink: aluminium plate 80 x 60 x 5, 15 W into the bottom, still air at 25 C. Hottest temperature?"

The agent writes `jobs/request-*.txt`, runs `.\ea.cmd request ...`, reads the verdict and answers. Results are
in `jobs\NN-name\`: `report.pdf`, `viewer.html`, and the STL for printing.

OpenCode asks before running commands or editing files. Approve the `ea` commands. If it wants to edit
`engagent\` or install packages, say no: it should not need to.

Tips for local models:
- One request per message. Say the material, the supports and the load explicitly.
- If it stalls or loops, type: "Write the request file and run it with .\ea.cmd request".
- Start a new session (`/new`) for each new part. Long sessions fill the model's memory window.

### 7B. No agent: `ea ask` and START-HERE

The same model also powers the simpler one-shot path. It needs no OpenCode.
- **Model on this machine:** nothing to set. A running Ollama, or LM Studio with its server on, is found
  automatically, and Qwen 3.6 is preferred.
- **Model on the other machine:** START-HERE option **7**, then **4**, and type the address. Or set it once:

      setx ENGAGENT_LLM_URL http://192.168.1.20:11434/v1/chat/completions
      setx ENGAGENT_LLM_MODEL qwen3.6:35b

  For LM Studio use port 1234 and its model id. `ea opencode --host ...` prints these lines for you.

Then use START-HERE option **1**, or type `.\ea.cmd ask "printable PETG box 100x70x40, 2.4 mm walls"`.
Add `--dry-run` to see the request without running it.

### 7C. LM Studio's own chat with the engineering tools (MCP)

LM Studio can call EngineeringAgent's 28 tools directly from its chat window. Open the **Program** tab,
then **Install > Edit mcp.json**, and add the following, with your user name in place of `YOU`:

    {
      "mcpServers": {
        "engineering-agent": {
          "command": "C:\\Users\\YOU\\projects\\EngineeringAgent\\.venv\\Scripts\\engagent-mcp.exe",
          "args": [],
          "env": {"ENGAGENT_ROOT": "C:\\Users\\YOU\\projects\\EngineeringAgent"}
        }
      }
    }

Enable the tools in the chat, and start with: "Call chatbot_prompt and read it. Then make / analyze what I
ask. Never invent loads or materials." Give folders as full paths.

### 7D. How good is my model? (score it)

    .\ea.cmd bench --model-only --quick

This runs six textbook cases (structures, thermal, 3D print) through your model alone, with the built-in
rules off. It writes `benchmarks\SCOREBOARD-model-<name>.md`. START-HERE option **T** does the same.
The full set: `.\ea.cmd bench --model-only` (hours on a local model).

## 8. Manual settings (if `ea opencode` cannot run)

Make `opencode.json` in the EngineeringAgent folder.

**OpenCode 2** (`opencode --version` shows 2.x). The model is found automatically; `baseURL` is only needed
for another computer or port:

    {
      "$schema": "https://opencode.ai/config.json",
      "model": "ollama/qwen3.6:35b",
      "instructions": ["docs/LOCAL-AGENT.md", "docs/CHATBOT-PROMPT.md"],
      "providers": {
        "ollama":   { "settings": { "baseURL": "http://localhost:11434/v1" } },
        "lmstudio": { "settings": { "baseURL": "http://localhost:1234/v1" } }
      }
    }

For LM Studio use `"model": "lmstudio/<model id>"`, for example `lmstudio/qwen/qwen3.6-35b-a3b`.

**OpenCode 1** (1.x):

    {
      "$schema": "https://opencode.ai/config.json",
      "model": "ollama/qwen3.6:35b",
      "instructions": ["docs/LOCAL-AGENT.md", "docs/CHATBOT-PROMPT.md"],
      "provider": {
        "ollama": {
          "npm": "@ai-sdk/openai-compatible",
          "name": "Ollama",
          "options": { "baseURL": "http://localhost:11434/v1" },
          "models": { "qwen3.6:35b": { "name": "Qwen 3.6 35B", "limit": { "context": 32768, "output": 8192 } } }
        }
      }
    }

For LM Studio, replace `ollama` with `lmstudio`, use port 1234, and use its model id as the key under `models`.

Optional engineering tools (MCP), with your own path:
- OpenCode 2: `"mcp": {"servers": {"engineering-agent": {"type": "local", "command": ["C:\\...\\engagent-mcp.exe"], "environment": {"ENGAGENT_ROOT": "C:\\...\\EngineeringAgent"}}}}`
- OpenCode 1: `"mcp": {"engineering-agent": {"type": "local", "command": ["C:\\...\\engagent-mcp.exe"], "enabled": true, "environment": {...}}}`

## 9. Troubleshooting

| Symptom | Fix |
|---|---|
| `ea opencode`: "No local model server found" | Ollama: start the app (tray icon). LM Studio: Developer tab > server on. Other machine: section 6, steps 2-3. |
| `does not support tools` (Ollama) | Update Ollama (`winget upgrade Ollama.Ollama`) and re-pull the model. If it persists, run Qwen 3.6 in LM Studio instead. |
| The model writes tool calls as text or inside its thinking (LM Studio) | Update LM Studio. Use the official Qwen 3.6 build from Discover. Reload with context 32768. |
| It forgets instructions, loops, or replies with nonsense | The memory window is too small. Ollama: `setx OLLAMA_CONTEXT_LENGTH 32768`, then restart Ollama. LM Studio: reload with Context Length 32768. Start a new session (`/new`). |
| Very slow | Use the 35B-A3B model (faster per word). Close other GPU programs. Or run the model on the stronger machine (setup C). |
| `401 Unauthorized` (llama-server) | The API key file is missing or differs between the machines. Check the file the provider points to (`{file:...}` in your OpenCode settings). Never paste the key into a chat. |
| `curl` from the other machine times out | Firewall or network type. Wi-Fi must be **Private**; allow the port (section 6). Check the address with `ipconfig` again. |
| OpenCode ignores `opencode.json` | Start OpenCode **inside** the EngineeringAgent folder. Check `opencode --version`; if `ea opencode` guessed the wrong version, use `--format 1` or `--format 2`. |
| `opencode` not found after installing | Close and reopen PowerShell. Check `npm -v`. |
| A result FAILs its hand check | Usually a support or load on the wrong face. Ask the agent to run `.\ea.cmd cad faces jobs\NN\part.step` and check. Never accept a FAIL as a result. |

## 10. Cheat sheet

    # your PC + laptop: Qwen ON, then in the EngineeringAgent folder
    .\ea.cmd opencode ; opencode

    # model machine (once)
    ollama pull qwen3.6:35b ; setx OLLAMA_CONTEXT_LENGTH 32768     # PC / Ollama
    # LM Studio: Discover > qwen3.6 > Developer > load (context 32768) > server ON (+ Serve on Local Network)

    # network sharing (model machine, once)
    setx OLLAMA_HOST 0.0.0.0:11434                                  # then restart Ollama; Wi-Fi = Private

    # typing machine (once)
    npm install -g @opencode/cli
    cd ~\projects\EngineeringAgent
    .\ea.cmd opencode                       # model here
    .\ea.cmd opencode --host 192.168.1.20   # model on the other machine

    # every time
    cd ~\projects\EngineeringAgent ; opencode
    > Read AGENTS.md and CLAUDE.md and follow them. Run .\ea.cmd doctor, then tell me it is ready.

    # score the model
    .\ea.cmd bench --model-only --quick

## 11. Concept shapes on your own GPU (optional): Hunyuan3D-2

`ea make image:sketch.png` can use a free, private image-to-3D model on the PC instead of Meshy's paid cloud
service. Tencent's Hunyuan3D-2 (mini, 0.6B) makes a shape from one picture (a sketch or a photo on a plain
background) in about a minute and needs about **6 GB of graphics memory** for the shape alone.

- **It cannot run at the same time as Qwen.** Qwen uses ~8.7 GB of the RTX 3080's 10 GB. Click **Qwen OFF**
  first (or add a "3D mode" to the Qwen launcher that does the same).
- Pictures only: its server has no text-to-3D. For words, use Meshy (`MESHY_API_KEY`, paid credits).
- Licence: Tencent Hunyuan **non-commercial** - do not sell prints of its shapes.

Setup (once, in PowerShell, about 10 GB of downloads; needs Git, Python 3.10-3.12 and the NVIDIA driver):

    cd C:\ai
    git clone https://github.com/Tencent/Hunyuan3D-2.git
    cd Hunyuan3D-2
    python -m venv .venv ; .\.venv\Scripts\activate
    pip install torch --index-url https://download.pytorch.org/whl/cu124
    pip install -r requirements.txt ; pip install -e .

Every time (Qwen OFF first):

    cd C:\ai\Hunyuan3D-2 ; .\.venv\Scripts\activate
    python api_server.py --host 127.0.0.1 --port 8081

Then, in another window, once: `setx ENGAGENT_TEXT3D_URL http://127.0.0.1:8081`, and use it:

    .\ea.cmd make image:C:\path\to\sketch.png --size 60 --flat-base 1

Check the Hunyuan3D-2 README for its current install steps; they change more often than this guide.

## 12. Existing designs: Thingiverse

`ea find "phone stand"` lists matching designs; `ea make thing:<id> --size 80` downloads the main STL, repairs
and scales it, and saves its licence and author in `ATTRIBUTION.txt`. Needs a free app token: on
thingiverse.com/developers create an app and copy its **App Token**, then `setx THINGIVERSE_TOKEN <token>`
(never paste it into a chat). Your OpenCode / Qwen agent can do the whole search -> pick -> adapt loop:
"find a cable clip for 6 mm cables on Thingiverse and add a 4 mm screw hole".

Results are engineering assistance, not sign-off. Anything safety-critical needs review by a qualified engineer.
